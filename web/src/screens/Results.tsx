import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import * as api from "../api";

export function Results() {
  const [reports, setReports] = useState<{ name: string; markdown: string }[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api.getResults().then((r) => setReports(r.reports), (e) => setError(String(e.message ?? e)));
  }, []);
  return (
    <main>
      <h1>Results</h1>
      <p role="status">{!reports && !error && "Loading…"}</p>
      {error && <p className="warning" role="alert">{error}</p>}
      {reports?.map((r) => (
        <article key={r.name}>
          {/* Raw HTML in the text is shown as text, and unsafe links lose their address. */}
          <Markdown remarkPlugins={[remarkGfm]}>{r.markdown}</Markdown>
        </article>
      ))}
    </main>
  );
}
