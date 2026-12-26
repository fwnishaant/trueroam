import { act, fireEvent, render, screen } from "@testing-library/react";
import { existsSync, readFileSync, statSync } from "node:fs";
import { MemoryRouter } from "react-router-dom";
import photos from "./photos.json";
import answers from "../demo/demo/answers.json";
import places from "../demo/demo/places.json";
import { Theme } from "./parts/Theme";

/** The page sets its colours in its head, before anything is drawn, so that a dark page never starts white. */
function startTheme() {
  const head = readFileSync("index.html", "utf8").split("</head>")[0];
  new Function(head.match(/<script>([^]*?)<\/script>/)![1])();
}

function motion(reduce: boolean, dark = false) {
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("motion") ? reduce : dark }));
}
async function hero() {
  vi.resetModules(); // the opening plays once for each visit
  const { Hero } = await import("./parts/Hero");
  const { MemoryRouter: Router } = await import("react-router-dom");
  return render(<Router><Hero><input aria-label="Question" /></Hero></Router>).container.querySelector(".hero")!;
}
const phase = (el: Element) => el.getAttribute("data-phase");

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
});

test("each country has a photo with its place, photographer, free licence and page", () => {
  expect(photos.map((p) => p.country)).toEqual([...new Set(places.map((p) => p.country))].sort());
  let size = 0;
  for (const p of photos) {
    expect(p.place && p.artist, p.country).toBeTruthy();
    expect(p.licence, p.country).toMatch(/^(CC0|Public domain|CC BY(-SA)? \d\.\d)/);
    expect(p.page, p.country).toMatch(/^https:\/\/commons\.wikimedia\.org\/wiki\/File:/);
    expect(existsSync(`src/photos/${p.file}`), p.file).toBe(true);
    size += statSync(`src/photos/${p.file}`).size;
  }
  expect(size).toBeLessThan(2_000_000);
});

test("photos sit at equal steps around the ring, the first one at the top", async () => {
  const { around } = await import("./parts/Hero");
  const spots = around(700, 280, [0, 0.25, 0.5, 0.75, 0.05, 0.1]);
  expect(spots.map(([x, y]) => [Math.round(x) + 0, Math.round(y) + 0]).slice(0, 4)).toEqual([[0, -280], [700, 0], [0, 280], [-700, 0]]);
  const step = (i: number, j: number) => Math.hypot(spots[i][0] - spots[j][0], spots[i][1] - spots[j][1]);
  expect(step(0, 4) / step(4, 5)).toBeCloseTo(1, 1); // by length along the ring, not by angle
  expect(around(0, 0, [0.3])[0].every(Number.isFinite)).toBe(true); // before the page has a size
});

test("photos fly in, form a line and a turning ring, and the ring opens around the question box", async () => {
  motion(false);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "requestAnimationFrame", "cancelAnimationFrame", "performance"] });
  const el = await hero();
  const box = el.querySelector(".ask")!;
  const seen: (string | null)[] = [phase(el)];
  for (let i = 0; i < 80; i++) {
    act(() => void vi.advanceTimersByTime(100));
    if (phase(el) === seen.at(-1)) continue;
    seen.push(phase(el));
    expect(box.hasAttribute("inert"), String(phase(el))).toBe(phase(el) !== "open"); // no Tab key into a box that is not there yet
    if (phase(el) === "ring") expect(photos.map((p) => p.country)).toContain(el.querySelector(".name b")!.textContent);
  }
  expect(seen).toEqual(["scatter", "line", "ring", "open"]);
});

test("with an answer on the page there are no photos to wait for, and the question box can be used", async () => {
  motion(false);
  vi.resetModules();
  const { Hero } = await import("./parts/Hero");
  const el = render(<Hero away><input aria-label="Question" /></Hero>).container.querySelector(".hero")!;
  expect(phase(el)).toBe("open");
  expect(el.querySelector(".ask")!.hasAttribute("inert")).toBe(false);
});

test("a page opened in a background tab waits with the opening until it is seen", async () => {
  motion(false);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
  let frame: (t: number) => void = () => {};
  vi.stubGlobal("requestAnimationFrame", (f: (t: number) => void) => ((frame = f), 1)); // a hidden tab draws no frames
  const el = await hero();
  for (let n = 0; n < 20; n++) act(() => void vi.advanceTimersByTime(1000));
  expect(phase(el)).toBe("line");
  for (let n = 0; n < 120; n++) {
    act(() => void vi.advanceTimersByTime(16));
    act(() => frame(performance.now()));
  }
  expect(phase(el)).toBe("ring"); // 1.9 seconds after it is seen
});

test.each(["by itself", "after a skip"])("the photos never jolt from one shape to the next, %s", async (way) => {
  motion(false);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
  let frame: (t: number) => void = () => {};
  vi.stubGlobal("requestAnimationFrame", (f: (t: number) => void) => ((frame = f), 1));
  const el = await hero();
  Object.defineProperties(el, { clientWidth: { value: 1280 }, clientHeight: { value: 700 } });
  fireEvent.resize(window);
  const read = () => [...el.querySelectorAll<HTMLElement>(".cards li")].map((li) => li.style.transform.replace(/translate\(([^,)]+)\)/, "translate($1, 0px)").match(/-?[\d.]+(?=px|deg|\))/g)!.map(Number)); // jsdom leaves out a second 0px
  let before: number[][] | null = null, speed: number[][] | null = null;
  const worst = [0, 0, 0]; // the largest change of speed between two frames: pixels, degrees, size
  for (let n = 0; n < 640; n++) {
    act(() => void vi.advanceTimersByTime(16));
    act(() => frame(performance.now()));
    if (way === "after a skip" && n === 60) fireEvent.keyDown(window, { key: "a" });
    const at = read();
    if (before) {
      const now = at.map((c, i) => c.map((v, k) => (k === 2 ? ((((v - before![i][k]) % 360) + 540) % 360) - 180 : v - before![i][k])));
      speed?.forEach((s, i) => {
        worst[0] = Math.max(worst[0], Math.hypot(now[i][0] - s[0], now[i][1] - s[1]));
        worst[1] = Math.max(worst[1], Math.abs(now[i][2] - s[2]));
        worst[2] = Math.max(worst[2], Math.abs(now[i][3] - s[3]));
      });
      speed = now;
    }
    before = at;
  }
  expect(phase(el)).toBe("open");
  expect(worst[0], "pixels").toBeLessThan(2);
  expect(worst[1], "degrees").toBeLessThan(1);
  expect(worst[2], "size").toBeLessThan(0.004);
});

test("a key press skips the opening", async () => {
  motion(false);
  const el = await hero();
  fireEvent.keyDown(window, { key: "a" });
  expect(phase(el)).toBe("open");
});

test("the photos can be stopped and started again", async () => {
  motion(false);
  const el = await hero();
  fireEvent.keyDown(window, { key: "a" });
  fireEvent.click(screen.getByRole("button", { name: "Stop the photos" }));
  fireEvent.click(screen.getByRole("button", { name: "Turn the photos" }));
  expect(el.querySelector("button")!.getAttribute("aria-label")).toBe("Stop the photos");
});

test("with reduced motion the box and the photos are there at once, and nothing moves", async () => {
  motion(true);
  const next = vi.fn();
  vi.stubGlobal("requestAnimationFrame", next);
  expect(phase(await hero())).toBe("open");
  expect(next).not.toHaveBeenCalled();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.getByRole("link", { name: /^Japan: / }).getAttribute("href")).toBe("/guides/Japan");
  expect(screen.getAllByRole("link").length).toBeGreaterThanOrEqual(30);
});

test.each([[1280, 620, 520, 330], [375, 560, 375, 340], [812, 300, 660, 280], [1920, 980, 860, 380]])("in a window of %i by %i no photo covers the box", async (width, height, boxWidth, boxHeight) => {
  motion(true);
  const el = (await hero()) as HTMLElement;
  const least = () => parseFloat(el.style.minHeight) || 0;
  Object.defineProperties(el, { clientWidth: { value: width }, clientHeight: { get: () => Math.max(height, least()) } });
  Object.defineProperties(el.querySelector(".ask")!, { offsetWidth: { value: boxWidth }, offsetHeight: { value: boxHeight } });
  fireEvent.resize(window);
  const card = parseFloat(el.style.getPropertyValue("--card"));
  expect(card).toBeGreaterThanOrEqual(64);
  for (const li of el.querySelectorAll<HTMLElement>(".cards li")) {
    const [x, y] = li.style.transform.match(/-?[\d.]+(?=px)/g)!.map(Number);
    if (Math.abs(x) < boxWidth * 0.4) expect(Math.abs(y) - card * 0.667 - 5).toBeGreaterThanOrEqual(boxHeight / 2); // 5: how far a photo floats
  }
});

test("a photo reached with the Tab key comes to the top of the ring", async () => {
  motion(true);
  const el = await hero();
  Object.defineProperties(el, { clientWidth: { value: 1200 }, clientHeight: { value: 700 } });
  fireEvent.resize(window);
  fireEvent.keyDown(window, { key: "Tab" });
  const japan = screen.getByRole("link", { name: /^Japan: / });
  japan.focus();
  const [x, y] = japan.closest("li")!.style.transform.match(/-?[\d.]+(?=px)/g)!.map(Number);
  expect(Math.abs(x)).toBeLessThan(2);
  expect(y).toBeLessThan(-200);
});

test("the example of a caught mistake is what the recorded answer says", async () => {
  const { MISTAKE } = await import("./parts/How");
  const saved = answers[MISTAKE.answer - 1].answer;
  expect(saved.unverified[0].reason).toContain(`${MISTAKE.right} for adults, not ${MISTAKE.wrong}`);
  expect(saved.unverified[0].claim.text).toContain("Miyajima guide. (guide edited 2026-10-31)");
  expect(saved.claims.length).toBe(2);
  expect(saved.claims[0].text).toMatch(/¥1000 .* Hiroshima guide\. \(guide edited 2026-11-30/);
  expect(saved.claims[1].text).toMatch(/¥1,000 .* Hiroshima Electric Railway's website/);
});

test("the look follows the computer until the visitor changes it, and the choice is kept", () => {
  motion(true, true);
  startTheme();
  expect(document.documentElement.dataset.theme).toBe("dark");
  render(<MemoryRouter><Theme /></MemoryRouter>);
  fireEvent.click(screen.getByRole("button", { name: "Use light colours" }));
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(screen.getByRole("button", { name: "Use dark colours" })).toBeTruthy();
  startTheme();
  expect(document.documentElement.dataset.theme).toBe("light");
});

test("the browser tab and a phone's home screen show the icon", () => {
  const page = readFileSync("index.html", "utf8");
  for (const kind of ["icon", "apple-touch-icon"]) {
    const file = page.match(new RegExp(`rel="${kind}"[^>]* href="/([^"]+)"`))?.[1];
    expect(file && existsSync(file), kind).toBe(true);
  }
});
