import { Link } from "react-router-dom";
import { DEMO } from "../api";

/** From the recorded answer about Hiroshima's one-day pass. A test compares it with the recording. */
export const MISTAKE = { answer: 9, wrong: "¥1,000", right: "¥900" };

const STEPS = [
  ["Plan", "It splits the question into parts and decides where to look for each one."],
  ["Search", "It reads 19,781 travel guides, stored country facts, ten years of weather and official websites."],
  ["Write", "Prices, dates and numbers come from a source. Code does the sums and comparisons, not the AI."],
  ["Check", "A second AI model compares every claim with its source. What it cannot verify is taken out and listed."],
];

export function How() {
  return (
    <section className="how">
      <h2>The AI got one price wrong. The check caught it.</h2>
      <div className="split">
        <div>
          <p>
            The question was what Hiroshima's one-day tram and ferry pass costs, in two guides and on the tram company's own website. The first AI
            wrote {MISTAKE.wrong} for all three. The second AI read the sources again, and one of them says {MISTAKE.right}.
          </p>
          {DEMO && <p><Link to={`/answers/${MISTAKE.answer}`}>See the whole answer</Link></p>}
        </div>
        <ul className="receipt">
          <li><span>Hiroshima guide <small>edited 2026-11-30</small></span> <b>{MISTAKE.wrong}</b></li>
          <li><span>Tram company's website <small>read 2026-12-26</small></span> <b>{MISTAKE.wrong}</b></li>
          <li className="out"><span>Miyajima guide <small>edited 2026-10-31</small></span> <b><s>{MISTAKE.wrong}</s></b><em>Taken out: the guide says {MISTAKE.right}</em></li>
        </ul>
      </div>
      <h2>How an answer is made</h2>
      <ol className="making">{STEPS.map(([name, text]) => <li key={name}><h3>{name}</h3><p>{text}</p></li>)}</ol>
    </section>
  );
}
