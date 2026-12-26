import { useState } from "react";
import * as api from "../api";
import { Answer } from "../parts/Answer";

export const PRIVACY = "Your question and the sources found are sent to Google Gemini, Groq, Cloudflare and Tavily.";
export const STEPS: Record<string, string> = {
  waiting: "Waiting for another question or guide to finish", plan: "Planned", search: "Searched", grade: "Graded the evidence", again: "Searched again",
  calculate: "Calculated", write: "Wrote the answer", check: "Checked the claims",
};

export function Ask() {
  const [question, setQuestion] = useState("");
  const [steps, setSteps] = useState<string[]>([]);
  const [answer, setAnswer] = useState<api.AgentAnswer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function send(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setSteps([]);
    setAnswer(null);
    setError("");
    try {
      setAnswer(await api.ask(question.trim(), (step) => setSteps((s) => [...s, STEPS[step] ?? step])));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>Ask</h1>
      <p className="privacy">{PRIVACY}</p>
      <form onSubmit={send}>
        <label htmlFor="question">Question</label>
        <textarea id="question" maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} />
        <button type="submit" disabled={busy || !question.trim()}>Ask</button>
      </form>
      {steps.length > 0 && (
        <ol className="steps">
          {steps.map((s, n) => <li key={n}>{s}</li>)}
        </ol>
      )}
      <p role="status">{busy ? `Working: ${steps.at(-1) ?? "starting"}` : answer ? "Answer ready" : ""}</p>
      {error && <p className="warning" role="alert">{error}</p>}
      {answer && <Answer answer={answer} />}
    </main>
  );
}
