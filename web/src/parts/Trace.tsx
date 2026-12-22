import type { AgentAnswer } from "../api";

const plural = (n: number, word: string) => `${n.toLocaleString("en-US")} ${word}${n === 1 ? "" : "s"}`;

export function Trace({ answer }: { answer: AgentAnswer }) {
  const t = answer.trace;
  const total = answer.claims.length + answer.unverified.length;
  return (
    <details className="trace">
      <summary>How this answer was made</summary>
      <p>Plan: {t.plan.kind}</p>
      <ol>
        {t.plan.steps.map((s, n) => (
          <li key={n}>
            {s.question} ({s.source}
            {s.places.length ? `, ${s.places.join(", ")}` : ""})
          </li>
        ))}
      </ol>
      {t.notes.length > 0 && (
        <ul>
          {t.notes.map((note, n) => <li key={n}>{note}</li>)}
        </ul>
      )}
      {t.rejected.length > 0 && (
        <>
          <p>Evidence not used:</p>
          <ul>
            {t.rejected.map((r, n) => <li key={n}>[{r.evidence_id}] {r.reason}</li>)}
          </ul>
        </>
      )}
      <p>Claims: {answer.claims.length} of {total} kept</p>
      <p>
        {plural(t.ai_calls, "AI call")}, {plural(t.tokens, "token")}, {plural(t.web_searches, "web search").replace("searchs", "searches")}, {Math.round(t.seconds * 10) / 10} seconds
      </p>
      {t.stopped_early && <p className="warning">Stopped early: {t.stopped_early}</p>}
      <p className="models">Written by {answer.model}{answer.checker ? `, checked by ${answer.checker}` : ""}.</p>
    </details>
  );
}
