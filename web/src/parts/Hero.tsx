import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router-dom";
import list from "../photos.json";

const files = import.meta.glob<string>("../photos/*.webp", { eager: true, import: "default", query: "?url" });
export const PHOTOS = list.map((p) => ({ ...p, src: files[`../photos/${p.file}`] }));

const PHASES = ["scatter", "line", "circle", "arc", "ready"] as const;
const WAIT = [60, 900, 1300, 1300]; // milliseconds from each phase to the next
const STEP = 360 / PHOTOS.length;
const middle = Math.floor(PHOTOS.length / 2);
let played = false; // the opening plays once for each visit

/** Country photos fly in, form a line and a circle, and open into an arc below the chat box.
 *  The idea is from "Scroll Morph Hero" by Prashant Som; the code is our own. style.css moves the cards. */
export function Hero({ children, away = false }: { children: ReactNode; away?: boolean }) {
  const [still] = useState(() => played || !window.matchMedia || matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [phase, setPhase] = useState(still ? PHASES.length - 1 : 0);
  const [scatter] = useState(() => PHOTOS.map(() => [Math.random(), Math.random(), Math.random()].map((r) => r - 0.5)));
  const root = useRef<HTMLDivElement>(null);
  const turn = (degrees: number) => root.current?.style.setProperty("--turn", `${degrees}deg`);
  function front(degrees: number) {
    turn(degrees);
    requestAnimationFrame(() => root.current?.parentElement?.scrollIntoView()); // the browser scrolls to where the card was before it turned
  }

  useEffect(() => {
    if (phase === PHASES.length - 1) {
      played = true;
      return;
    }
    const next = setTimeout(() => setPhase(phase + 1), WAIT[phase]);
    const skip = () => setPhase(PHASES.length - 1);
    const events = ["keydown", "pointerdown", "wheel", "touchmove"];
    events.forEach((e) => addEventListener(e, skip, { passive: true }));
    return () => {
      clearTimeout(next);
      events.forEach((e) => removeEventListener(e, skip));
    };
  }, [phase]);

  // The page scrolls as always. While the first screen stays in place, scrolling turns the arc once.
  useEffect(() => {
    function scrolled() {
      const track = root.current?.parentElement;
      if (!track || root.current!.querySelector(".cards :focus-visible")) return; // the card of a keyboard user stays in front
      const spare = track.offsetHeight - root.current!.offsetHeight;
      if (spare > 0) turn(-360 * Math.min(1, Math.max(0, (root.current!.offsetTop - track.offsetTop) / spare)));
    }
    addEventListener("scroll", scrolled, { passive: true });
    return () => removeEventListener("scroll", scrolled);
  }, []);

  return (
    <div className={away ? "track away" : "track"}>
      <div className="hero" data-phase={PHASES[phase]} ref={root}>
        <p className="name" aria-hidden="true">TrueRoam</p>
        <div className="ask">{children}</div>
        {!away && (
          <ul className="cards" aria-label="Country guides">
            {PHOTOS.map((p, i) => {
              const [x, y, r] = scatter[i];
              const angle = (i - middle) * STEP;
              return (
                <li key={p.country} style={{ "--n": i - middle, "--a": `${angle}deg`, "--x": x, "--y": y, "--r": `${r * 180}deg` } as CSSProperties}>
                  <Link
                    to={`/guides/${encodeURIComponent(p.country)}`}
                    aria-label={`${p.country}: ${p.place}`}
                    onFocus={(e) => e.currentTarget.matches(":focus-visible") && front(-angle)}
                  >
                    <span className="front"><img src={p.src} alt="" /><b>{p.country}</b></span>
                    <span className="back"><b>{p.country}</b><span>{p.place}</span><em>Open guide</em></span>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}

export function PhotoCredits() {
  return (
    <details className="credits">
      <summary>Photo credits</summary>
      <p>From Wikimedia Commons, cropped and made smaller.</p>
      <ul>
        {PHOTOS.map((p) => (
          <li key={p.country}>
            <a href={p.page}>{p.place}</a> by {p.artist}, {p.licence_url ? <a href={p.licence_url}>{p.licence}</a> : p.licence}
          </li>
        ))}
      </ul>
    </details>
  );
}
