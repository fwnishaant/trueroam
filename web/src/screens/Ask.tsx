import { useState } from "react";
import * as api from "../api";
import { Answer } from "../parts/Answer";
import { Hero, PhotoCredits } from "../parts/Hero";
import { How } from "../parts/How";

export const PRIVACY = "Your question and the sources found are sent to Google Gemini, Groq, Cloudflare and Tavily.";
export const STEPS: Record<string, string> = {
  waiting: "Waiting for another question or guide to finish", plan: "Planned", search: "Searched", grade: "Graded the evidence", again: "Searched again",
  calculate: "Calculated", write: "Wrote the answer", check: "Checked the claims",
};
const EXAMPLES = ["What does a 7-day Japan Rail Pass cost?", "Is Phuket or Ko Samui drier in December?", "Which plugs do I need in India?"];

export function Title() {
  return (
    <>
      <h1>Travel answers that show their <i>sources</i></h1>
      <p className="lead">TrueRoam plans the research, searches guides and official sites, and has a second AI model check every claim.</p>
    </>
  );
}

export function Ask() {
  const [question, setQuestion] = useState("");
  const [steps, setSteps] = useState<string[]>([]);
  const [answer, setAnswer] = useState<api.AgentAnswer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const started = busy || answer !== null || error !== "";

  async function send(event: React.SyntheticEvent) {
    event.preventDefault();
    if (busy || !question.trim()) return;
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
    <main className="landing">
      <Hero away={started}>
        <Title />
        <form className="bar" onSubmit={send}>
          <label htmlFor="question">Question</label>
          <textarea
            id="question" rows={1} maxLength={1000} placeholder="Where do you want to go?" value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && send(e)}
          />
          <button type="submit" disabled={busy || !question.trim()}>Ask</button>
        </form>
        {!started && <p className="examples">{EXAMPLES.map((e) => <button key={e} type="button" onClick={() => setQuestion(e)}>{e}</button>)}</p>}
        <p className="privacy">{PRIVACY}</p>
      </Hero>
      <div className="reply">
        {steps.length > 0 && (
          <ol className="steps">
            {steps.map((s, n) => <li key={n}>{s}</li>)}
          </ol>
        )}
        <p role="status">{busy ? `Working: ${steps.at(-1) ?? "starting"}` : answer ? "Answer ready" : ""}</p>
        {error && <p className="warning" role="alert">{error}</p>}
        {answer && <Answer answer={answer} />}
      </div>
      {!started && <How />}
      <PhotoCredits />
    </main>
  );
}
