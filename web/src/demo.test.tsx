import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { answer, guide } from "./fixtures";

const recorded = [
  { question: "How much is Kinkaku-ji?", recorded_on: "2026-12-27", steps: ["plan", "search", "write"], answer },
  { question: "Is there a beach in Chiang Mai?", recorded_on: "2026-12-28", steps: ["plan"], answer: { ...answer, claims: [], declined: true, message: "Chiang Mai is not on the sea." } },
];
const places = [
  { title: "Kyoto", country: "Japan", file: 0 },
  { title: "Singapore/Chinatown", country: "Singapore", file: 1 },
  { title: "São Paulo", country: "Brazil", file: 2 },
];
const files: Record<string, unknown> = {
  "demo/answers.json": recorded,
  "demo/places.json": places,
  "demo/guides/1.json": { ...guide, place: "Singapore/Chinatown", country: "Singapore" },
  "demo/results.json": { reports: [{ name: "phase-7-scores.md", markdown: "# Final scores" }] },
};
let asked: string[];

beforeEach(() => {
  asked = [];
  vi.stubGlobal("fetch", async (url: string) => {
    asked.push(url);
    return url in files ? new Response(JSON.stringify(files[url])) : new Response("<h1>Not here</h1>", { status: 404 });
  });
  vi.stubEnv("MODE", "demo");
  vi.stubEnv("VITE_REPO_URL", "https://github.com/me/agent");
  vi.resetModules();
});
afterEach(() => {
  cleanup();
  expect(asked.filter((url) => !url.startsWith("demo/"))).toEqual([]); // no other site, no server
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

async function open(address: string) {
  window.location.hash = address;
  const { App } = await import("./App");
  render(<App />);
}
const NOTE = "Recorded demo. These are real answers and guides, saved earlier. Nothing on this site runs live.";

test("a visitor picks a recorded question and sees its steps, answer, sources, date and time", async () => {
  await open("#/");
  fireEvent.click(await screen.findByRole("link", { name: "How much is Kinkaku-ji?" }));
  expect(await screen.findByText(/Kinkaku-ji costs ¥500/)).toBeTruthy();
  expect(screen.getByText("Recorded on 2026-12-27. It took 11.2 seconds then.")).toBeTruthy();
  expect(screen.getAllByRole("listitem").map((li) => li.textContent).slice(0, 3)).toEqual(["Planned", "Searched", "Wrote the answer"]);
  expect(screen.getByRole("link", { name: "Kinkaku-ji official" })).toBeTruthy();
});

test("the first page is there at once, and only its list waits for the answers", async () => {
  let arrive = () => {};
  vi.stubGlobal("fetch", async (url: string) => (asked.push(url), await new Promise<void>((done) => (arrive = done)), new Response(JSON.stringify(files[url]))));
  await open("#/");
  const box = screen.getByLabelText("Question");
  const photo = screen.getByRole("link", { name: /^Japan: / });
  expect(screen.queryByText("Loading…")).toBeNull();
  expect(screen.queryByText("Recorded answers")).toBeNull();
  fireEvent.change(box, { target: { value: "beach" } });
  expect(screen.queryByText(/No recorded question/)).toBeNull(); // not known yet
  arrive();
  await screen.findByRole("heading", { name: "The 2 questions you can open here" });
  expect(screen.getByLabelText("Question")).toBe(box); // the same page, not a new one
  expect(screen.getByRole("link", { name: /^Japan: / })).toBe(photo);
});

test("when the answers do not load, the first page says so", async () => {
  vi.stubGlobal("fetch", async () => new Response("{}", { status: 503 }));
  await open("#/");
  expect((await screen.findByRole("alert")).textContent).toContain("503");
  expect(screen.getByLabelText("Question")).toBeTruthy();
});

test("it says why no own question can be asked, and links to how to run it", async () => {
  await open("#/");
  await screen.findByRole("link", { name: "How much is Kinkaku-ji?" });
  expect(screen.getByText(/We chose them to show what the agent does/)).toBeTruthy();
  expect(screen.getByText("Declined, 11 s")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "The 2 questions you can open here" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "run it on your computer" }).getAttribute("href")).toBe("https://github.com/me/agent#readme");
  expect(screen.getByText("This demo cannot answer new questions. It finds the closest recorded one.")).toBeTruthy();
  expect(screen.queryByText(/are sent to Google Gemini/)).toBeNull();
});

test("the box finds a recorded question, and never pretends to answer a new one", async () => {
  await open("#/");
  await screen.findByRole("link", { name: "How much is Kinkaku-ji?" });
  const box = screen.getByLabelText("Question");
  const found = () => within(screen.getByRole("region", { name: "Matches" }));
  fireEvent.change(box, { target: { value: "beaches near chiang MAI" } });
  expect(found().getAllByRole("link").map((a) => a.textContent)).toEqual(["Is there a beach in Chiang Mai?"]);
  fireEvent.change(box, { target: { value: "How much is a hotel in Paris?" } });
  expect(found().queryByRole("link")).toBeNull();
  expect(found().getByText("No recorded question is close to this. All 2 are below.")).toBeTruthy();
  fireEvent.submit(box.closest("form")!);
  expect(window.location.hash).toBe("#/");
  fireEvent.change(box, { target: { value: "kinkaku" } });
  fireEvent.submit(box.closest("form")!);
  expect(await screen.findByText(/Kinkaku-ji costs ¥500/)).toBeTruthy();
});

test("every example in the demo's box finds one of its real questions", async () => {
  const { closest, EXAMPLES } = await import("./screens/Recorded");
  const questions = JSON.parse(readFileSync("demo/demo/answers.json", "utf8")).map((a: { question: string }) => a.question);
  for (const example of EXAMPLES) expect(closest(example, questions).length, example).toBeGreaterThan(0);
});

test.each(["#/", "#/answers/1", "#/guides", "#/guides/Singapore%2FChinatown", "#/results", "#/nowhere"])("%s says that it is recorded", async (address) => {
  await open(address);
  expect(await screen.findByText(NOTE)).toBeTruthy();
  await waitFor(() => expect(screen.getAllByRole("heading", { level: 1 }).length).toBeGreaterThan(0));
});

test("a shared link opens its answer, and a wrong one says so", async () => {
  await open("#/answers/2");
  expect(await screen.findByText("Chiang Mai is not on the sea.")).toBeTruthy();
  cleanup();
  await open("#/answers/9");
  expect(await screen.findByText("This answer is not in the demo.")).toBeTruthy();
});

test("a visitor can leave an answer again", async () => {
  vi.stubGlobal("scrollTo", () => Promise.resolve()); // as in new versions of Chrome
  await open("#/answers/2");
  fireEvent.click(await screen.findByRole("link", { name: "All questions" }));
  expect(await screen.findByRole("link", { name: "How much is Kinkaku-ji?" })).toBeTruthy();
});

test("all places are listed, and an accent is not needed to find one", async () => {
  await open("#/guides");
  expect(await screen.findByRole("link", { name: "Kyoto" })).toBeTruthy();
  expect(screen.getByText("3 places found")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Place"), { target: { value: "sao PAULO" } });
  await waitFor(() => expect(screen.getByText("1 place found")).toBeTruthy());
  expect(screen.getByRole("link", { name: "São Paulo" })).toBeTruthy();
});

test("a guide with a slash in its name opens, with nothing that needs the live agent", async () => {
  await open("#/guides/Singapore%2FChinatown");
  expect(await screen.findByRole("heading", { level: 1, name: "Singapore/Chinatown, Singapore" })).toBeTruthy();
  expect(asked).toContain("demo/guides/1.json");
  expect(screen.queryByText("Check latest")).toBeNull();
  expect(screen.queryByText("Write it now")).toBeNull();
  expect(screen.getByText("Entry rules change often, so the agent looks them up live. This demo does not show them.")).toBeTruthy();
});

test("an unknown place and a missing file say so", async () => {
  await open("#/guides/Atlantis");
  expect(await screen.findByText("This guide is not in the demo.")).toBeTruthy();
  cleanup();
  await open("#/guides/Kyoto"); // its file is missing
  expect(await screen.findByText("The server said 404.")).toBeTruthy();
});

test("the results are shown", async () => {
  await open("#/results");
  expect(await screen.findByText("Final scores")).toBeTruthy();
});
