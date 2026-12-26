import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import list from "../photos.json";

const files = import.meta.glob<string>("../photos/*.webp", { eager: true, import: "default", query: "?url" });
export const PHOTOS = list.map((p) => ({ ...p, src: files[`../photos/${p.file}`] }));

const PHASES = ["scatter", "line", "ring", "open"] as const;
const WAIT = [250, 1300, 4200]; // milliseconds from each phase to the next
const SPEED = { ring: 40, open: 4 }; // degrees in a second
const N = PHOTOS.length;
const SMALLEST = 64; // pixels across a photo
const TURN = Math.PI / 180;
let played = false; // the opening plays once for each visit

/** Places on an ellipse at equal steps along its line. A share of 0 is the top, 0.25 the right side. */
export function around(rx: number, ry: number, shares: number[]): [number, number][] {
  const spot = (n: number): [number, number] => [rx * Math.sin((n / 180) * Math.PI), -ry * Math.cos((n / 180) * Math.PI)];
  const far = [0];
  for (let n = 1; n <= 360; n++) far.push(far[n - 1] + Math.hypot(spot(n)[0] - spot(n - 1)[0], spot(n)[1] - spot(n - 1)[1]));
  return shares.map((share) => {
    const wanted = (share - Math.floor(share)) * far[360];
    const n = Math.max(1, far.findIndex((f) => f >= wanted));
    return spot(n - 1 + (wanted - far[n - 1]) / (far[n] - far[n - 1] || 1));
  });
}

/** Country photos fly in, form a line and a turning ring, and the ring opens around the question box.
 *  The idea is from "Scroll Morph Hero" by Prashant Som; the code is our own. */
export function Hero({ children, away = false }: { children: ReactNode; away?: boolean }) {
  const [still] = useState(() => !window.matchMedia || matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [step, setStep] = useState(still || played ? 3 : 0);
  const [stopped, setStopped] = useState(false);
  const [top, setTop] = useState(0); // the photo at the top of the ring, named in the middle
  const root = useRef<HTMLDivElement>(null);
  const cards = useRef<HTMLUListElement>(null);
  const now = useRef({ step, stopped, held: false, goal: null as number | null }); // what the loop below reads
  const draw = useRef<(seconds: number) => void>(() => {});
  Object.assign(now.current, { step, stopped });

  useEffect(() => {
    if (step === 3) {
      played = true;
      return;
    }
    const next = setTimeout(() => setStep(step + 1), WAIT[step]);
    const skip = () => setStep(3);
    const events = ["keydown", "pointerdown", "wheel", "touchmove"];
    events.forEach((e) => addEventListener(e, skip, { passive: true }));
    return () => {
      clearTimeout(next);
      events.forEach((e) => removeEventListener(e, skip));
    };
  }, [step]);

  // Each photo moves a part of the way to its place in every frame, so one form flows into the next.
  useEffect(() => {
    if (away) return;
    const items = [...cards.current!.children] as HTMLElement[];
    const at = items.map(() => ({ x: (Math.random() - 0.5) * 1500, y: (Math.random() - 0.5) * 1000, r: (Math.random() - 0.5) * 180, s: 0.5, o: 0 }));
    let width = 0, height = 0, card = 0, turn = 0, speed = 0, time = 0, scroll = window.scrollY;

    const wide = (ry: number) => Math.max(width * 0.53, (N * card * 1.16) / 4 - ry * 0.4);
    function size() {
      width = root.current!.clientWidth;
      const box = root.current!.querySelector<HTMLElement>(".ask")!;
      // The photos get the height that the box leaves. The ring bends towards the box at its sides, and each photo leans and floats.
      const half = Math.min(0.95, (box.offsetWidth * 0.4 + 40) / Math.max(width * 0.53, 440));
      const bend = (tall: number) => (tall / 2 - 80) * (1 - Math.sqrt(1 - half * half)) + 34;
      root.current!.style.minHeight = `${box.offsetHeight + 2 * (SMALLEST * 1.334 + bend(box.offsetHeight + 230))}px`;
      height = root.current!.clientHeight;
      card = Math.min(148, height * 0.17, Math.max(SMALLEST, ((height - box.offsetHeight) / 2 - bend(height)) / 1.334));
      root.current!.style.setProperty("--card", `${card}px`);
      if (still) draw.current(Infinity);
    }
    draw.current = (seconds) => {
      const { step, stopped, held, goal } = now.current;
      const part = (rate: number) => 1 - Math.exp(-rate * seconds);
      const open = step === 3;
      if (goal !== null) turn += ((((goal - turn) % 360) + 540) % 360 - 180) * part(5);
      else if (!still) {
        speed += ((stopped || held ? 0 : open ? SPEED.open : SPEED.ring) - speed) * part(open ? 1.6 : 4);
        turn += speed * seconds + (window.scrollY - scroll) * 0.03;
        time += seconds;
      }
      scroll = window.scrollY;
      if (scroll > height) return; // out of sight

      // Open: as wide as the screen or wider, so that the photos do not touch each other. Its middle stays free.
      const ry = open ? height / 2 - card * 0.667 - 14 : Math.min(width * 0.4, height * 0.38);
      const rx = open ? wide(ry) : ry;
      const small = open ? 1 : Math.min(1, (ry * 2 * Math.PI) / N / card) * 0.86;
      const spots = around(rx, ry, items.map((_, i) => i / N + turn / 360));
      items.forEach((item, i) => {
        const a = i * (360 / N) + turn;
        const to =
          step === 0 ? at[i]
          : step === 1 ? { x: ((i + 0.5) / N - 0.5) * width * 0.94, y: 0, r: 0, s: Math.min(0.6, (width * 0.94) / N / card - 0.04), o: 1 }
          : { x: spots[i][0], y: spots[i][1] + (open ? Math.sin(time * 0.8 + i * 2.4) * 5 : 0), r: open ? Math.sin(a * TURN) * 9 : a, s: small, o: 1 };
        const c = at[i], go = part(step === 1 ? 5 : open ? 2.4 : 5);
        c.x += (to.x - c.x) * go;
        c.y += (to.y - c.y) * go;
        c.r += (((to.r - c.r) % 360 + 540) % 360 - 180) * go; // the short way round
        c.s += (to.s - c.s) * go;
        c.o += (to.o - c.o) * go;
        item.style.transform = `translate(${c.x.toFixed(2)}px, ${c.y.toFixed(2)}px) rotate(${c.r.toFixed(2)}deg) scale(${c.s.toFixed(3)})`;
        item.style.opacity = c.o.toFixed(2);
      });
      if (step === 2) setTop(((Math.round((-turn / 360) * N) % N) + N) % N);
    };

    size();
    document.fonts?.ready.then(() => root.current && size()); // the text changes its height
    addEventListener("resize", size);
    if (still) return () => removeEventListener("resize", size);
    let last = performance.now();
    let frame = requestAnimationFrame(function next(t) {
      draw.current(Math.min(1, Math.max(0, t - last) / 1000));
      last = t;
      frame = requestAnimationFrame(next);
    });
    return () => {
      cancelAnimationFrame(frame);
      removeEventListener("resize", size);
    };
  }, [away, still]);

  function focus(i: number | null) {
    now.current.goal = i === null ? null : -i * (360 / N);
    if (still && i !== null) draw.current(Infinity);
  }

  const open = step === 3;
  return (
    <div className={away ? "hero away" : "hero"} data-phase={PHASES[step]} ref={root}>
      {step === 2 && <p className="name" aria-hidden="true"><b>{PHOTOS[top].country}</b>{PHOTOS[top].place}</p>}
      <div className="ask" inert={!open}>{children}</div>
      {!away && (
        <ul className="cards" aria-label="Country guides" ref={cards} onPointerEnter={() => (now.current.held = true)} onPointerLeave={() => (now.current.held = false)}>
          {PHOTOS.map((p, i) => (
            <li key={p.country}>
              <Link
                to={`/guides/${encodeURIComponent(p.country)}`}
                aria-label={`${p.country}: ${p.place}`}
                onFocus={(e) => e.currentTarget.matches(":focus-visible") && focus(i)}
                onBlur={() => focus(null)}
              >
                <span className="front"><img src={p.src} alt="" /><b>{p.country}</b></span>
                <span className="back"><b>{p.country}</b><span>{p.place}</span></span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {open && !still && !away && (
        <button type="button" className="stop" aria-label={stopped ? "Turn the photos" : "Stop the photos"} title={stopped ? "Turn the photos" : "Stop the photos"} onClick={() => setStopped(!stopped)}>
          <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" fill="currentColor">{stopped ? <path d="M4 2l10 6-10 6z" /> : <path d="M3 2h3v12H3zM10 2h3v12h-3z" />}</svg>
        </button>
      )}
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
