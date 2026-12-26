import { readFileSync } from "node:fs";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import * as api from "./api";
import { answer, basic, guide } from "./fixtures";
import { Ask } from "./screens/Ask";
import { Guides } from "./screens/Guides";
import { Results } from "./screens/Results";

afterEach(() => vi.restoreAllMocks());

test("the privacy note shows before the first question, then steps and the answer", async () => {
  vi.spyOn(api, "ask").mockImplementation(async (_q, onStep) => {
    onStep("plan");
    onStep("search");
    return answer;
  });
  render(<MemoryRouter><Ask /></MemoryRouter>);
  expect(screen.getByText("Your question and the sources found are sent to Google Gemini, Groq, Cloudflare and Tavily.")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: "How much is Kinkaku-ji?" } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  await screen.findByText(/Kinkaku-ji costs ¥500/);
  const steps = screen.getAllByRole("listitem").map((li) => li.textContent);
  expect(steps.indexOf("Planned")).toBeLessThan(steps.indexOf("Searched"));
});

test("Enter asks, Shift and Enter does not, and an example fills the box", async () => {
  const ask = vi.spyOn(api, "ask").mockResolvedValue(answer);
  render(<MemoryRouter><Ask /></MemoryRouter>);
  const box = screen.getByLabelText("Question") as HTMLTextAreaElement;
  fireEvent.keyDown(box, { key: "Enter" });
  expect(ask).not.toHaveBeenCalled(); // nothing to ask yet
  fireEvent.click(screen.getAllByRole("button", { name: /\?$/ })[0]);
  expect(box.value).toMatch(/\?$/);
  fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
  expect(ask).not.toHaveBeenCalled();
  fireEvent.keyDown(box, { key: "Enter" });
  expect(ask).toHaveBeenCalledTimes(1);
  fireEvent.keyDown(box, { key: "Enter" });
  expect(ask).toHaveBeenCalledTimes(1); // still busy
  await screen.findByText(/Kinkaku-ji costs ¥500/);
});

test("a declined answer shows its reason", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({ ...answer, claims: [], declined: true, message: "The sources do not answer: the 2027 price." });
  render(<MemoryRouter><Ask /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: "x" } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("The sources do not answer: the 2027 price.")).toBeTruthy();
});

function guidePage() {
  render(
    <MemoryRouter initialEntries={["/guides/Kyoto"]}>
      <Routes><Route path="/guides/:title" element={<Guides />} /></Routes>
    </MemoryRouter>,
  );
}

test("a guide shows missing parts, limited information, Check latest and the credit line", async () => {
  vi.spyOn(api, "getGuide").mockResolvedValue(guide);
  const latest = vi.spyOn(api, "checkLatest").mockResolvedValue(answer);
  guidePage();
  expect(await screen.findByText("Limited information")).toBeTruthy();
  expect(screen.getAllByText("Not available").length).toBe(2);
  expect(screen.getByText("Day plans: Not available")).toBeTruthy();
  expect(screen.getByText("6 entry rules in the source guide were left out, as they may be old.")).toBeTruthy();
  expect(screen.getByRole("link", { name: "CC BY-SA 4.0" }).getAttribute("href")).toBe("https://creativecommons.org/licenses/by-sa/4.0/");
  fireEvent.change(screen.getByLabelText("Passport"), { target: { value: "Indian" } });
  fireEvent.click(screen.getByText("Check latest"));
  await waitFor(() => expect(latest).toHaveBeenCalledWith("Kyoto", "Indian"));
  expect(await screen.findByText(/Kinkaku-ji costs ¥500/)).toBeTruthy();
});

test("an unwritten guide says so", async () => {
  vi.spyOn(api, "getGuide").mockRejectedValue(new api.ApiError("This guide is not written yet."));
  guidePage();
  expect(await screen.findByText("This guide is not written yet.")).toBeTruthy();
});

test("a guide opened after a missing one is shown", async () => {
  vi.spyOn(api, "getGuide").mockImplementation(async (title) => {
    if (title === "Kyoto") throw new api.ApiError("This guide is not written yet.");
    return guide;
  });
  render(
    <MemoryRouter initialEntries={["/guides/Kyoto"]}>
      <Link to="/guides/Nara">next</Link>
      <Routes><Route path="/guides/:title" element={<Guides />} /></Routes>
    </MemoryRouter>,
  );
  await screen.findByText("This guide is not written yet.");
  fireEvent.click(screen.getByText("next"));
  expect(await screen.findByText("Limited information")).toBeTruthy();
});

test("a place search that fails says so", async () => {
  vi.spyOn(api, "findPlaces").mockRejectedValue(new api.ApiError("The server said 404."));
  render(<MemoryRouter><Guides /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Place"), { target: { value: "Kyoto" } });
  expect((await screen.findByRole("alert")).textContent).toBe("The server said 404.");
});

test("an unknown place shows close names", async () => {
  vi.spyOn(api, "findPlaces").mockResolvedValue({ matches: [], suggestions: ["Kyoto", "Kyotango"] });
  render(<MemoryRouter><Guides /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Place"), { target: { value: "Kyotto" } });
  expect(await screen.findByText("No place found")).toBeTruthy();
  expect(screen.getByText("Kyotango")).toBeTruthy();
});

test("the scores on the page are those of the README, with the baseline beside the agent", async () => {
  vi.spyOn(api, "getResults").mockResolvedValue({ reports: [] });
  const { container } = render(<Results />);
  const rows = readFileSync("../README.md", "utf8").replaceAll("*", "").split("\n");
  const shown = [...container.querySelectorAll(".scores tbody tr")].map((tr) => [...tr.children].map((c) => c.textContent));
  expect(shown.length).toBe(5);
  for (const [name, agent, baseline] of shown) expect(rows).toContain(`| ${name} | ${agent} | ${baseline} |`);
  expect(screen.getByText(/The baseline found more facts/)).toBeTruthy();
});

test("a report renders its table, and planted script or links stay text", async () => {
  const markdown = "| Run | Score |\n|---|---|\n| dev | 16/16 |\n\n<script>alert(1)</script>\n\n[click](javascript:alert(1))";
  vi.spyOn(api, "getResults").mockResolvedValue({ reports: [{ name: "phase-4-agent.md", markdown }] });
  const { container } = render(<Results />);
  expect(await screen.findByRole("table")).toBeTruthy();
  expect(container.querySelector("script")).toBeNull();
  expect(screen.getByText("click").getAttribute("href") ?? "").not.toMatch(/^\s*javascript:/i);
  expect(screen.getByText(/<script>alert\(1\)<\/script>/)).toBeTruthy();
});

test("links between reports lead to the public repository, or stay text without one", async () => {
  const markdown = "[a](phase-7-claims.md) [b](../decisions/001.md) [c](https://x.org/y) [d](javascript:alert(1)) [e](//x.org)";
  vi.spyOn(api, "getResults").mockResolvedValue({ reports: [{ name: "r.md", markdown }] });
  const link = (text: string) => screen.getByText(text).getAttribute("href");
  const { unmount } = render(<Results />);
  expect((await screen.findByText("a")).tagName).toBe("SPAN");
  expect(link("c")).toBe("https://x.org/y");
  unmount();
  render(<Results repo="https://github.com/me/agent" />);
  await screen.findByText("a");
  expect(link("a")).toBe("https://github.com/me/agent/blob/main/docs/reports/phase-7-claims.md");
  expect(link("b")).toBe("https://github.com/me/agent/blob/main/docs/decisions/001.md");
  expect(link("c")).toBe("https://x.org/y");
  expect(screen.getByText("d").tagName).toBe("SPAN");
});

test("another place is written only after pressing Write it now", async () => {
  vi.spyOn(api, "getGuide").mockRejectedValue(new api.ApiError(api.WRITE_HINT));
  const write = vi.spyOn(api, "writeGuide").mockResolvedValue(guide);
  guidePage();
  expect(await screen.findByText(api.WRITE_HINT)).toBeTruthy();
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Write it now" }));
  expect(await screen.findByText("Writing this guide… this can take a few minutes.")).toBeTruthy();
  expect(await screen.findByText("Limited information")).toBeTruthy();
  expect(write).toHaveBeenCalledWith("Kyoto");
});

test("a question that waits says so, and errors are announced", async () => {
  let fail = (_: Error) => {};
  vi.spyOn(api, "ask").mockImplementation((_q, onStep) => {
    onStep("waiting");
    return new Promise((_, reject) => { fail = reject; });
  });
  render(<MemoryRouter><Ask /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: "x" } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  await waitFor(() => expect(screen.getByRole("status").textContent).toBe("Working: Waiting for another question or guide to finish"));
  fail(new Error("The limit was reached."));
  expect((await screen.findByRole("alert")).textContent).toBe("The limit was reached.");
  expect(screen.getByRole("status").textContent).toBe("");
});

test("a slow old search never replaces a newer one", async () => {
  const replies: Record<string, (p: api.Places) => void> = {};
  vi.spyOn(api, "findPlaces").mockImplementation((q) => new Promise((done) => { replies[q] = done; }));
  render(<MemoryRouter><Guides /></MemoryRouter>);
  const found = (title: string) => ({ matches: [{ title, country: "Japan", featured: true }], suggestions: [] });
  fireEvent.change(screen.getByLabelText("Place"), { target: { value: "ky" } });
  await waitFor(() => expect(replies.ky).toBeTruthy());
  fireEvent.change(screen.getByLabelText("Place"), { target: { value: "nara" } });
  await waitFor(() => expect(replies.nara).toBeTruthy());
  replies.nara(found("Nara"));
  expect(await screen.findByText("Nara")).toBeTruthy();
  replies.ky(found("Kyoto"));
  await new Promise((r) => setTimeout(r, 20));
  expect(screen.queryByText("Kyoto")).toBeNull();
  expect(screen.getByRole("status").textContent).toBe("1 place found");
});

test("a removed guide claim shows its part, and Check latest says it is working", async () => {
  const claim = { text: "Cards work everywhere.", evidence_ids: [1], topic: "other", label: "supported" as const, other_ids: [] };
  vi.spyOn(api, "getGuide").mockResolvedValue({ ...guide, unverified: [{ claim, reason: "Not stated.", part: "money" }] });
  vi.spyOn(api, "checkLatest").mockReturnValue(new Promise(() => {}));
  guidePage();
  expect(await screen.findByText("Money: Cards work everywhere. — Not stated.")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Passport"), { target: { value: "Indian" } });
  fireEvent.click(screen.getByText("Check latest"));
  expect((await screen.findByText(/Looking up the rules/)).getAttribute("role")).toBe("status");
});

test("a basic country shows its label, sections and facts, and no day plans", async () => {
  vi.spyOn(api, "getGuide").mockResolvedValue(basic);
  guidePage();
  expect(await screen.findByText("Basic coverage")).toBeTruthy();
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Peru");
  expect(screen.getByText(/The Nazca Lines are seen by plane/)).toBeTruthy();
  expect(screen.getByText(/Peru currency: Peruvian sol/)).toBeTruthy();
  expect(screen.getAllByText("Not available").length).toBe(2); // where to stay, and entry rules
  expect(screen.getByText("2 entry rules in the source guide were left out, as they may be old.")).toBeTruthy();
  expect(screen.queryByText(/day plan/i)).toBeNull();
  expect(screen.queryByText("Write it now")).toBeNull();
});
