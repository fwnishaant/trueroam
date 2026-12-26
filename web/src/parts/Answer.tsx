import type { AgentAnswer } from "../api";
import { Credit } from "./Credit";
import { Claims } from "./Claims";
import { Sources } from "./Sources";
import { Trace } from "./Trace";

export function Answer({ answer }: { answer: AgentAnswer }) {
  return (
    <section className="answer">
      {answer.declined ? <p className="declined">{answer.message}</p> : <Claims claims={answer.claims} unverified={answer.unverified} />}
      {!answer.declined && answer.not_found.length > 0 && <p>Not found in the sources: {answer.not_found.join("; ")}</p>}
      {answer.warnings.map((w, n) => <p key={n} className="warning">{w}</p>)}
      {Object.keys(answer.evidence).length > 0 && (
        <>
          <h3>Sources</h3>
          <Sources evidence={answer.evidence} />
          <Credit />
        </>
      )}
      <Trace answer={answer} />
    </section>
  );
}
