import * as demo from "./demo";

// Types follow the Python models in src/travel_agent (agent/graph.py, guides/write.py).
export type Evidence = {
  kind: string;
  title: string;
  text: string;
  source_url: string;
  as_of: string | null;
  fetched: string | null;
  site: string | null;
};
export type Claim = { text: string; evidence_ids: number[]; topic: string; label: "supported" | "disputed"; other_ids: number[] };
export type Removed = { claim: Claim; reason: string; part?: string | null };
export type Step = { question: string; source: string; places: string[]; months: number[]; topic: string };
export type Trace = {
  plan: { kind: string; message: string; steps: Step[] };
  notes: string[];
  rejected: { evidence_id: number; reason: string }[];
  removed: Removed[];
  disputed: Claim[];
  stopped_early: string;
  ai_calls: number;
  tokens: number;
  web_searches: number;
  seconds: number;
};
export type AgentAnswer = {
  question: string;
  claims: Claim[];
  not_found: string[];
  declined: boolean;
  message: string;
  evidence: Record<number, Evidence>;
  trace: Trace;
  model: string;
  web_failed: boolean;
  warnings: string[];
  unverified: Removed[];
  checker: string;
};
export type GuideSection = { part: string; claims: (Claim & { part: string })[]; not_available: boolean };
export type DayPlan = { days: number; groups: string[][] };
export type WrittenGuide = {
  place: string;
  country: string;
  kind: "place" | "country";
  limited: boolean;
  sections: GuideSection[];
  plans: DayPlan[] | null;
  route: string[] | null;
  unverified: Removed[];
  entry_left_out: number;
  evidence: Record<number, Evidence>;
  written_on: string;
  model: string;
  checker: string;
};
/** A country of which only its own guide text and key facts are stored: no AI wrote any of it. */
export type BasicGuide = {
  basic: true;
  place: string;
  parts: Record<string, number[]>;
  entry_left_out: number;
  evidence: Record<number, Evidence>;
};
export type Places = { matches: { title: string; country: string; featured: boolean }[]; suggestions: string[] };

/** True in the build that replays saved answers and has no server. */
export const DEMO = import.meta.env.MODE === "demo";
/** The public repository, known only when the site is built for the web. */
export const REPO: string = import.meta.env.VITE_REPO_URL ?? "";

export type Reports = { reports: { name: string; markdown: string }[] };

export class ApiError extends Error {}

// Same text as WRITE_HINT in src/travel_agent/api.py.
export const WRITE_HINT = "This guide is not written yet. Press Write it now to write it; this uses AI quota.";

export async function json<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(typeof body.detail === "string" ? body.detail : `The server said ${response.status}.`);
  return body as T;
}

export const findPlaces = (q: string) => DEMO ? demo.findPlaces(q) : fetch(`/api/places?q=${encodeURIComponent(q)}`).then((r) => json<Places>(r));
export const getGuide = (title: string): Promise<WrittenGuide | BasicGuide> => DEMO ? demo.getGuide(title) : fetch(`/api/guides/${encodeURIComponent(title)}`).then((r) => json<WrittenGuide | BasicGuide>(r));
export const getResults = () => DEMO ? demo.getResults() : fetch("/api/results").then((r) => json<Reports>(r));

export const writeGuide = (title: string) =>
  fetch(`/api/write/${encodeURIComponent(title)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  }).then((r) => json<WrittenGuide>(r));

export const checkLatest = (title: string, passport: string) =>
  fetch(`/api/latest/${encodeURIComponent(title)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport }),
  }).then((r) => json<AgentAnswer>(r));

/** Sends the question; onStep gets each finished step while the answer is made. */
export async function ask(question: string, onStep: (step: string) => void): Promise<AgentAnswer> {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!response.ok || !response.body) return json<AgentAnswer>(response);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) throw new ApiError("The answer stopped before it was finished.");
    buffer += value;
    let end;
    while ((end = buffer.indexOf("\n\n")) >= 0) {
      const lines = Object.fromEntries(buffer.slice(0, end).split("\n").map((l) => [l.slice(0, l.indexOf(": ")), l.slice(l.indexOf(": ") + 2)]));
      buffer = buffer.slice(end + 2);
      const data = JSON.parse(lines.data);
      if (lines.event === "progress") onStep(data.step);
      else if (lines.event === "answer") return data as AgentAnswer;
      else throw new ApiError(data.detail);
    }
  }
}
