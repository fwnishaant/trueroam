import { render, screen } from "@testing-library/react";
import { Answer } from "./parts/Answer";
import { Claims } from "./parts/Claims";
import { Sources } from "./parts/Sources";
import { Trace } from "./parts/Trace";
import { answer } from "./fixtures";

test("a disputed claim shows the other source, removed claims show their reasons, dates stay", () => {
  render(<Claims claims={answer.claims} unverified={answer.unverified} />);
  expect(screen.getByText("Disputed")).toBeTruthy();
  expect(screen.getByText(/other source: \[2\]/)).toBeTruthy();
  expect(screen.getByText(/Kinkaku-ji costs ¥500\. \(guide edited 2024-05-01\)/)).toBeTruthy();
  expect(screen.getByText("Couldn't verify")).toBeTruthy();
  expect(screen.getByText(/A number is not in its evidence: 8\./)).toBeTruthy();
});

test("an answer credits its sources, with their licences", () => {
  render(<Answer answer={answer} />);
  expect(screen.getByRole("link", { name: "CC BY-SA 4.0" }).getAttribute("href")).toBe("https://creativecommons.org/licenses/by-sa/4.0/");
  expect(screen.getByRole("link", { name: "CC BY 4.0" }).getAttribute("href")).toBe("https://creativecommons.org/licenses/by/4.0/");
  expect(screen.getByText(/shortened or rewritten/)).toBeTruthy();
});

test("a guide's source says when the guide was edited", () => {
  render(<Sources evidence={answer.evidence} />);
  expect(screen.getByText("(guide, edited 2024-05-01)")).toBeTruthy();
});

test("the trace shows the plan, searches, rejected evidence and the cost", () => {
  render(<Trace answer={{ ...answer, trace: { ...answer.trace, seconds: 11.200000000034459 } }} />);
  expect(screen.getByText(/Kinkaku-ji entry fee/)).toBeTruthy();
  expect(screen.getByText("Searched the web: Kinkaku-ji fee")).toBeTruthy();
  expect(screen.getByText(/\[3\] About Nara, not Kyoto\./)).toBeTruthy();
  expect(screen.getByText("Claims: 1 of 2 kept")).toBeTruthy();
  expect(screen.getByText(/4 AI calls, 6,353 tokens, 1 web search, 11\.2 seconds/)).toBeTruthy();
  expect(screen.queryByText(/Stopped early/)).toBeNull();
});

test("a limit that stopped the answer is shown", () => {
  render(<Trace answer={{ ...answer, trace: { ...answer.trace, stopped_early: "Limit of 6 AI calls reached." } }} />);
  expect(screen.getByText("Stopped early: Limit of 6 AI calls reached.")).toBeTruthy();
});
