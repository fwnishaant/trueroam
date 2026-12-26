import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import * as api from "../api";

/** Reports link to each other by file name. On this page such an address would lead nowhere. */
function link(repo: string) {
  return ({ href = "", children }: React.ComponentProps<"a">) => {
    if (/^https?:\/\//i.test(href)) return <a href={href}>{children}</a>;
    if (!repo || !href) return <span>{children}</span>;
    return <a href={new URL(href, `${repo}/blob/main/docs/reports/`).href}>{children}</a>;
  };
}

// The table of the README. A test compares the two.
const SCORES = [
  ["All expected facts, scored by code", "49 of 64", "58 of 64"],
  ["All expected facts, read by hand", "57 of 64", "60 of 64"],
  ["Current facts that cite an official site", "10 of 12", "3 of 12"],
  ["Declines what it should not answer", "16 of 16", "14 of 16"],
  ["Middle time for an answer", "11.4 s", "5.6 s"],
];

export function Results({ repo = api.REPO }: { repo?: string }) {
  const [components] = useState(() => ({ a: link(repo) }));
  const [reports, setReports] = useState<{ name: string; markdown: string }[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api.getResults().then((r) => setReports(r.reports), (e) => setError(String(e.message ?? e)));
  }, []);
  return (
    <main>
      <h1>Tested, <i>and told straight</i></h1>
      <p className="lead">80 new questions, once, beside a simple baseline: one search, the same AI writer, the same guides and no checking. The baseline found more facts. The agent cited official sites far more often. These scores are from before seven faults were fixed.</p>
      <table className="scores">
        <thead><tr><th scope="col">What was measured</th><th scope="col">Agent</th><th scope="col">Simple baseline</th></tr></thead>
        <tbody>{SCORES.map(([name, agent, baseline]) => <tr key={name}><th scope="row">{name}</th><td>{agent}</td><td>{baseline}</td></tr>)}</tbody>
      </table>
      <h2>All reports</h2>
      <p role="status">{!reports && !error && "Loading…"}</p>
      {error && <p className="warning" role="alert">{error}</p>}
      {reports?.map((r, n) => {
        const title = /^# (.+)\n?/.exec(r.markdown);
        return (
          <article key={r.name}>
            <details open={n === 0}>
              <summary>{title?.[1] ?? r.name}</summary>
              {/* Raw HTML in the text is shown as text, and unsafe links lose their address. */}
              <Markdown remarkPlugins={[remarkGfm]} components={components}>{title ? r.markdown.slice(title[0].length) : r.markdown}</Markdown>
            </details>
          </article>
        );
      })}
    </main>
  );
}
