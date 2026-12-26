import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { REPO } from "../api";
import { fold, getAnswers, type Recorded as Saved } from "../demo";
import { Answer } from "../parts/Answer";
import { Hero, PhotoCredits } from "../parts/Hero";
import { How } from "../parts/How";
import { STEPS, Title } from "./Ask";

export const EXAMPLES = ["Rail Pass price", "Rain in Phuket", "Beach in Chiang Mai", "Hiroshima trams"];
const COMMON = new Set("the and for are how what which when where who why does can you with from much many best near this that there have has into its".split(" "));
const words = (text: string) => fold(text).split(/[^\p{L}\p{N}]+/u).filter((w) => w.length > 2 && !COMMON.has(w));

/** The numbers of the questions that share at least half of the words typed, the closest first. */
export function closest(typed: string, questions: string[]): number[] {
  const wanted = [...new Set(words(typed))];
  const same = (a: string, b: string) => a === b || (Math.min(a.length, b.length) > 3 && (a.startsWith(b) || b.startsWith(a)));
  return questions
    .map((q, n) => ({ n, hits: wanted.filter((w) => words(q).some((other) => same(w, other))).length }))
    .filter(({ hits }) => hits > 0 && hits >= wanted.length / 2)
    .sort((a, b) => b.hits - a.hits)
    .slice(0, 3)
    .map(({ n }) => n);
}

/** Takes the place of Ask in the recorded demo. */
export function Recorded() {
  const { n } = useParams();
  const [answers, setAnswers] = useState<Saved[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getAnswers().then(setAnswers, (e) => setError(String(e.message ?? e)));
  }, []);
  if (n && !answers) return <main className="waiting">{error ? <p role="alert">{error}</p> : <p role="status">Loading…</p>}</main>;
  if (n && answers) return <One saved={answers[Number(n) - 1]} />;
  const run = "run it on your computer";
  return (
    <main className="landing">
      <Hero><Title /><Find questions={answers?.map((a) => a.question)} /></Hero>
      <How />
      {error && <section className="questions"><p role="alert">{error}</p></section>}
      {answers && <section className="questions">
        <h2>The {answers.length} questions you can open here</h2>
        <p>
          We chose them to show what the agent does. For how often it is right, see <Link to="/results">Results</Link>.
          To ask your own question, {REPO ? <a href={`${REPO}#readme`}>{run}</a> : run}.
        </p>
        <ol>
          {answers.map((a, i) => (
            <li key={a.question}>
              <Link to={`/answers/${i + 1}`}>{a.question}</Link>
              <span>{a.answer.declined ? "Declined" : `${a.answer.claims.length} ${a.answer.claims.length === 1 ? "claim" : "claims"}`}, {Math.round(a.answer.trace.seconds)} s</span>
            </li>
          ))}
        </ol>
      </section>}
      <PhotoCredits />
    </main>
  );
}

function Find({ questions = [] }: { questions?: string[] }) {
  const [typed, setTyped] = useState("");
  const open = useNavigate();
  const found = closest(typed, questions);
  function send(event: React.FormEvent) {
    event.preventDefault();
    if (found.length) open(`/answers/${found[0] + 1}`);
  }
  return (
    <>
      <form className="bar" onSubmit={send}>
        <label htmlFor="question">Question</label>
        <input id="question" autoComplete="off" placeholder="Find a recorded question" value={typed} onChange={(e) => setTyped(e.target.value)} />
        <button type="submit" disabled={!found.length}>Open</button>
        {words(typed).length > 0 && questions.length > 0 && (
          <div className="matches" role="region" aria-label="Matches" aria-live="polite">
            {found.map((n) => <Link key={n} to={`/answers/${n + 1}`}>{questions[n]}</Link>)}
            {!found.length && <p>No recorded question is close to this. All {questions.length} are below.</p>}
          </div>
        )}
      </form>
      <p className="examples">Try {EXAMPLES.map((e) => <button key={e} type="button" onClick={() => setTyped(e)}>{e}</button>)}</p>
      <p className="privacy">This demo cannot answer new questions. It finds the closest recorded one.</p>
    </>
  );
}

function One({ saved }: { saved?: Saved }) {
  useEffect(() => {
    window.scrollTo(0, 0); // in braces: what it returns is not a clean-up
  }, []);
  return (
    <main className="one">
      <p className="path"><Link to="/">All questions</Link></p>
      <h1 className="long">{saved?.question ?? "Recorded answers"}</h1>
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
