import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { Answer } from "../parts/Answer";
import { Claims, PARTS } from "../parts/Claims";
import { Credit } from "../parts/Credit";
import { PhotoCredits, PHOTOS } from "../parts/Hero";
import { Sources } from "../parts/Sources";

export function Guides() {
  const { title } = useParams();
  return title ? <Guide key={title} title={title} /> : <Search />;
}

function Search() {
  const [q, setQ] = useState("");
  const [places, setPlaces] = useState<api.Places | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!q.trim() && !api.DEMO) return setPlaces(null); // the demo lists all its places
    let current = true; // a slow old reply never replaces a newer one
    const show = (found: api.Places | null, problem = "") => {
      if (!current) return;
      setPlaces(found);
      setError(problem);
    };
    const wait = setTimeout(() => api.findPlaces(q).then((found) => show(found), (e) => show(null, String(e.message ?? e))), 250);
    return () => {
      current = false;
      clearTimeout(wait);
    };
  }, [q]);
  return (
    <main>
      <h1>Guides</h1>
      <div className="bar">
        <label htmlFor="place">Place</label>
        <input id="place" autoComplete="off" placeholder="Kyoto, Lisbon, Nepal" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <p role="status">{places && (places.matches.length === 0 ? "No place found" : places.matches.length === 1 ? "1 place found" : `${places.matches.length} places found`)}</p>
      {error && <p className="warning" role="alert">{error}</p>}
      {places && places.matches.length > 0 && (
        <Countries matches={places.matches} />
      )}
      {places && places.matches.length === 0 && places.suggestions.length > 0 && (
        <ul>
          {places.suggestions.map((s) => <li key={s}><Link to={`/guides/${encodeURIComponent(s)}`}>{s}</Link></li>)}
        </ul>
      )}
      {!places && !error && !q.trim() && !api.DEMO && <Countries matches={PHOTOS.map((p) => ({ title: p.country, country: p.country }))} />}
      <PhotoCredits />
    </main>
  );
}

function Countries({ matches }: { matches: { title: string; country: string }[] }) {
  const countries = [...new Set(matches.map((m) => m.country))].sort();
  const own = (m: { title: string; country: string }) => (m.title === m.country ? 0 : 1); // the guide of the country itself first
  return (
    <ul className="countries">
      {countries.map((country) => (
        <li key={country}>
          <Photo country={country} />
          <h2>{country}</h2>
          <p>
            {matches.filter((m) => m.country === country).sort((a, b) => own(a) - own(b)).map((m) => (
              <Link key={m.title} to={`/guides/${encodeURIComponent(m.title)}`}>{m.title}</Link>
            ))}
          </p>
        </li>
      ))}
    </ul>
  );
}

function Photo({ country }: { country: string }) {
  const photo = PHOTOS.find((p) => p.country === country);
  return photo ? <img src={photo.src} alt={photo.place} /> : null;
}

function Guide({ title }: { title: string }) {
  const [guide, setGuide] = useState<api.WrittenGuide | api.BasicGuide | null>(null);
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
  if (!guide) return <main className="waiting"><p role="status">Loading…</p></main>;
  if ("basic" in guide) return <Basic guide={guide} />;
  return (
    <main className="guide">
      {guide.kind === "country" && <Photo country={guide.place} />}
      <p className="path"><Link to="/guides">All guides</Link></p>
      <h1>{guide.place}{guide.kind === "place" ? `, ${guide.country}` : ""}</h1>
      {guide.limited && <p className="tag">Limited information</p>}
      <button type="button" className="no-print" onClick={() => window.print()}>Print</button>
      {guide.sections.map((s) => (
        <section key={s.part}>
          <h2>{PARTS[s.part] ?? s.part}</h2>
          {s.part === "entry" && <LeftOut count={guide.entry_left_out} />}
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
      <section>
        <h2>Sources</h2>
        <div><Sources evidence={guide.evidence} /><Credit /></div>
      </section>
      <p className="models">Written {guide.written_on} by {guide.model}, checked by {guide.checker}.</p>
    </main>
  );
}

function LeftOut({ count }: { count: number }) {
  return count > 0 ? <p>{count} entry rules in the source guide were left out, as they may be old.</p> : null;
}

/** The source text itself, so each passage shows its date: its prices and hours may be old. */
function Basic({ guide }: { guide: api.BasicGuide }) {
  return (
    <main className="guide">
      <p className="path"><Link to="/guides">All guides</Link></p>
      <h1>{guide.place}</h1>
      <p className="tag">Basic coverage</p>
      <p>Only this country or territory's own guide and key facts are stored. The text below is copied from Wikivoyage and shortened. The facts were not checked by hand.</p>
      <button type="button" className="no-print" onClick={() => window.print()}>Print</button>
      {Object.entries(guide.parts).map(([part, ids]) => (
        <section key={part}>
          <h2>{PARTS[part] ?? part}</h2>
          {part === "entry" && <LeftOut count={guide.entry_left_out} />}
          {part === "entry" ? <Latest title={guide.place} /> : ids.length === 0 && <p>Not available</p>}
          {ids.map((i) => (
            <div key={i}>
              {guide.evidence[i].text.split("\n").map((line, n) => <p key={n}>{line}</p>)}
              <p className="when">[{i}] guide edited {guide.evidence[i].as_of ?? "on an unknown date"}</p>
            </div>
          ))}
        </section>
      ))}
      <section>
        <h2>Sources</h2>
        <div><Sources evidence={guide.evidence} /><Credit /></div>
      </section>
    </main>
  );
}

function Latest({ title }: { title: string }) {
  return api.DEMO ? <p>Entry rules change often, so the agent looks them up live. This demo does not show them.</p> : <CheckLatest title={title} />;
}

function CheckLatest({ title }: { title: string }) {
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
