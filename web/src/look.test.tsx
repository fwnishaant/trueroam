import { act, fireEvent, render, screen } from "@testing-library/react";
import { existsSync, statSync } from "node:fs";
import { MemoryRouter } from "react-router-dom";
import photos from "./photos.json";
import places from "../demo/demo/places.json";
import { startTheme, Theme } from "./parts/Theme";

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

test("the opening goes from scattered cards to a line, a circle and the arc, by itself", async () => {
  motion(false);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  const el = await hero();
  expect(phase(el)).toBe("scatter");
  const seen = [];
  for (let i = 0; i < 60; i++) {
    act(() => void vi.advanceTimersByTime(100));
    if (seen.at(-1) !== phase(el)) seen.push(phase(el));
  }
  expect(seen).toEqual(["line", "circle", "arc", "ready"]);
});

test("a key press skips the opening", async () => {
  motion(false);
  const el = await hero();
  fireEvent.keyDown(window, { key: "a" });
  expect(phase(el)).toBe("ready");
});

test("with reduced motion the box and the arc are there at once", async () => {
  motion(true);
  expect(phase(await hero())).toBe("ready");
  expect(screen.getByRole("link", { name: /^Japan: / }).getAttribute("href")).toBe("/guides/Japan");
  expect(screen.getAllByRole("link").length).toBeGreaterThanOrEqual(30);
});

test("a card reached with the Tab key comes to the front, and scrolling does not turn it away", async () => {
  motion(true);
  const up = vi.fn();
  vi.stubGlobal("requestAnimationFrame", (f: () => void) => f());
  HTMLElement.prototype.scrollIntoView = up;
  const el = (await hero()) as HTMLElement;
  Object.defineProperty(el.parentElement, "offsetHeight", { value: 1000 });
  fireEvent.keyDown(window, { key: "Tab" });
  screen.getByRole("link", { name: /^Japan: / }).focus();
  const front = el.style.getPropertyValue("--turn");
  expect(parseFloat(front)).toBeGreaterThan(0); // Japan is left of the middle
  expect(up).toHaveBeenCalled();
  fireEvent.scroll(window);
  expect(el.style.getPropertyValue("--turn")).toBe(front);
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
