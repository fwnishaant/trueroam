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

export function Results({ repo = api.REPO }: { repo?: string }) {
  const [components] = useState(() => ({ a: link(repo) }));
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
          <Markdown remarkPlugins={[remarkGfm]} components={components}>{r.markdown}</Markdown>
        </article>
      ))}
    </main>
  );
}
