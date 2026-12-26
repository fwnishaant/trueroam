import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { REPO } from "../api";
import { getAnswers, type Recorded as Saved } from "../demo";
import { Answer } from "../parts/Answer";
import { STEPS } from "./Ask";

/** Takes the place of Ask in the recorded demo. */
export function Recorded() {
  const { n } = useParams();
  const [answers, setAnswers] = useState<Saved[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getAnswers().then(setAnswers, (e) => setError(String(e.message ?? e)));
  }, []);
  if (error || !answers)
    return <main><h1>Recorded answers</h1><p role={error ? "alert" : "status"}>{error || "Loading…"}</p></main>;
  if (n) return <One saved={answers[Number(n) - 1]} />;
  const run = "run it on your computer";
  return (
    <main>
      <h1>Recorded answers</h1>
      <p>
        We chose these {answers.length} questions to show what the agent does. For how often it is right, see <Link to="/results">Results</Link>.
        To ask your own question, {REPO ? <a href={`${REPO}#readme`}>{run}</a> : run}.
      </p>
      <ol>
        {answers.map((a, i) => <li key={a.question}><Link to={`/answers/${i + 1}`}>{a.question}</Link></li>)}
      </ol>
    </main>
  );
}

function One({ saved }: { saved?: Saved }) {
  useEffect(() => {
    window.scrollTo(0, 0); // in braces: what it returns is not a clean-up
  }, []);
  return (
    <main>
      <h1>{saved?.question ?? "Recorded answers"}</h1>
      <p><Link to="/">All questions</Link></p>
      {!saved && <p role="alert">This answer is not in the demo.</p>}
      {saved && (
        <>
          <p className="when">Recorded on {saved.recorded_on}. It took {Math.round(saved.answer.trace.seconds * 10) / 10} seconds then.</p>
          <ol className="steps">{saved.steps.map((s, i) => <li key={i}>{STEPS[s] ?? s}</li>)}</ol>
          <Answer answer={saved.answer} />
        </>
      )}
    </main>
  );
}
