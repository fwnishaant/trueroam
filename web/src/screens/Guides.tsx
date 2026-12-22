import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { Answer } from "../parts/Answer";
import { Claims, PARTS } from "../parts/Claims";
import { Sources } from "../parts/Sources";

export const CREDIT = "Text from Wikivoyage (CC BY-SA 4.0), climate from Open-Meteo (CC BY 4.0), facts from Wikidata (CC0).";

export function Guides() {
  const { title } = useParams();
  return title ? <Guide title={title} /> : <Search />;
}

function Search() {
  const [q, setQ] = useState("");
  const [places, setPlaces] = useState<api.Places | null>(null);
  useEffect(() => {
    if (!q.trim()) return setPlaces(null);
    let current = true; // a slow old reply never replaces a newer one
    const show = (found: api.Places | null) => current && setPlaces(found);
    const wait = setTimeout(() => api.findPlaces(q).then(show, () => show(null)), 250);
    return () => {
      current = false;
      clearTimeout(wait);
    };
  }, [q]);
  return (
    <main>
      <h1>Guides</h1>
      <label htmlFor="place">Place</label>
      <input id="place" value={q} onChange={(e) => setQ(e.target.value)} />
      <p role="status">{places && (places.matches.length === 0 ? "No place found" : places.matches.length === 1 ? "1 place found" : `${places.matches.length} places found`)}</p>
      {places && places.matches.length > 0 && (
        <ul>
          {places.matches.map((m) => (
            <li key={m.title}><Link to={`/guides/${encodeURIComponent(m.title)}`}>{m.title}</Link>, {m.country}</li>
          ))}
        </ul>
      )}
      {places && places.matches.length === 0 && places.suggestions.length > 0 && (
        <ul>
          {places.suggestions.map((s) => <li key={s}><Link to={`/guides/${encodeURIComponent(s)}`}>{s}</Link></li>)}
        </ul>
      )}
    </main>
  );
}

function Guide({ title }: { title: string }) {
  const [guide, setGuide] = useState<api.WrittenGuide | null>(null);
  const [error, setError] = useState("");
  const [writing, setWriting] = useState(false);
  const failed = (e: unknown) => setError(e instanceof Error ? e.message : String(e));
  useEffect(() => {
    api.getGuide(title).then(setGuide, failed);
  }, [title]);
  function write() {
    setWriting(true);
    setError("");
    api.writeGuide(title).then(setGuide, failed).finally(() => setWriting(false));
  }
  if (writing) return <main><p role="status">Writing this guide… this can take a few minutes.</p></main>;
  if (error)
    return (
      <main>
        <p role="status">{error}</p>
        {error === api.WRITE_HINT && <button type="button" onClick={write}>Write it now</button>}
      </main>
    );
  if (!guide) return <main><p role="status">Loading…</p></main>;
  return (
    <main className="guide">
      <h1>{guide.place}{guide.kind === "place" ? `, ${guide.country}` : ""}</h1>
      {guide.limited && <p className="tag">Limited information</p>}
      <button type="button" className="no-print" onClick={() => window.print()}>Print</button>
      {guide.sections.map((s) => (
        <section key={s.part}>
          <h2>{PARTS[s.part] ?? s.part}</h2>
          {s.part === "entry" && guide.entry_left_out > 0 && (
            <p>{guide.entry_left_out} entry rules in the source guide were left out, as they may be old.</p>
          )}
          {s.part === "entry" ? <Latest title={guide.place} /> : s.not_available ? <p>Not available</p> : <Claims claims={s.claims} />}
        </section>
      ))}
      {guide.kind === "place" &&
        (guide.plans?.length ? (
          guide.plans.map((p) => (
            <section key={p.days}>
              <h2>{p.days}-day plan</h2>
              <ol>{p.groups.map((g, n) => <li key={n}>{g.join(", ")}</li>)}</ol>
            </section>
          ))
        ) : (
          <p>Day plans: Not available</p>
        ))}
      {guide.route && <section><h2>Route</h2><p>{guide.route.join(" → ")}</p></section>}
      {guide.unverified.length > 0 && <Claims claims={[]} unverified={guide.unverified} />}
      <h2>Sources</h2>
      <Sources evidence={guide.evidence} />
      <p className="credit">{CREDIT}</p>
      <p className="models">Written {guide.written_on} by {guide.model}, checked by {guide.checker}.</p>
    </main>
  );
}

function Latest({ title }: { title: string }) {
  const [passport, setPassport] = useState("");
  const [answer, setAnswer] = useState<api.AgentAnswer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function check() {
    setBusy(true);
    setError("");
    try {
      setAnswer(await api.checkLatest(title, passport.trim()));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="latest">
      <p>Not available</p>
      <p>Entry rules change often, so they are looked up when you ask.</p>
      <label htmlFor="passport">Passport</label>
      <input id="passport" placeholder="Indian" value={passport} onChange={(e) => setPassport(e.target.value)} />
      <button type="button" disabled={busy || passport.trim().length < 2} onClick={check}>Check latest</button>
      <p role="status">{busy && "Looking up the rules… this can take a few minutes if another question is running."}</p>
      {error && <p className="warning" role="alert">{error}</p>}
      {answer && <Answer answer={answer} />}
    </div>
  );
}
