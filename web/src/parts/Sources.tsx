import type { Evidence } from "../api";

const when = (e: Evidence) => (e.as_of ? `${e.kind === "guide" ? "guide edited" : "as of"} ${e.as_of}` : e.fetched ? `fetched ${e.fetched}` : "date not known");
// Only web addresses become links, so a planted "javascript:" address stays text.
const safe = (url: string) => /^https?:\/\//i.test(url);

export function Sources({ evidence }: { evidence: Record<number, Evidence> }) {
  return (
    <ol className="sources">
      {Object.entries(evidence).map(([n, e]) => (
        <li key={n} value={Number(n)}>
          {safe(e.source_url) ? <a href={e.source_url} target="_blank" rel="noreferrer">{e.title}</a> : e.title}{" "}
          <span className="when">({e.kind}{e.site ? `, ${e.site} site` : ""}, {when(e)})</span>
        </li>
      ))}
    </ol>
  );
}
