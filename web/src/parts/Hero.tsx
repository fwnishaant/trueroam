import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import list from "../photos.json";

const files = import.meta.glob<string>("../photos/*.webp", { eager: true, import: "default", query: "?url" });
export const PHOTOS = list.map((p) => ({ ...p, src: files[`../photos/${p.file}`] }));

const PHASES = ["scatter", "line", "ring", "open"] as const;
const WAIT = [250, 1700, 4600]; // milliseconds from each phase to the next
const SPEED = { ring: 40, open: 4 }; // degrees in a second
const N = PHOTOS.length;
const SMALLEST = 64; // pixels across a photo
const TURN = Math.PI / 180;
const ease = (t: number) => ((t) => t * t * t * (t * (t * 6 - 15) + 10))(Math.min(1, Math.max(0, t)));
const mix = (a: number, b: number, part: number) => a + (b - a) * part;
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
  const root = useRef<HTMLDivElement>(null);
  const cards = useRef<HTMLUListElement>(null);
  const name = useRef<HTMLParagraphElement>(null); // of the photo at the top of the ring
  const now = useRef({ step, stopped, held: false, goal: null as number | null }); // what the loop below reads
  const draw = useRef<(seconds: number) => void>(() => {});
  Object.assign(now.current, { step, stopped });

  useEffect(() => {
    if (step === 3 || away) {
      played = true;
      setStep(3);
      return;
    }
    let gone = false;
    const go = () => !gone && setStep(1);
    const next = step === 0 ? setTimeout(() => {
      // The photos fly in when they are ready to be drawn, or after 2 seconds at the latest.
      const late = [...cards.current!.querySelectorAll("img")].filter((i) => !i.complete && i.decode);
      if (!late.length) return go();
      setTimeout(go, 2000);
      void Promise.allSettled(late.map((i) => i.decode())).then(go);
    }, WAIT[0]) : undefined;
    const skip = () => setStep(3);
    const events = ["keydown", "pointerdown", "wheel", "touchmove"];
    events.forEach((e) => addEventListener(e, skip, { passive: true }));
    return () => {
      gone = true;
      clearTimeout(next);
      events.forEach((e) => removeEventListener(e, skip));
    };
  }, [step, away]);

  // Every photo has a place in each form. It moves from one form to the next on a path that starts and ends slowly.
  useEffect(() => {
    if (away) return;
    const items = [...cards.current!.children] as HTMLElement[];
    const start = items.map(() => ({ x: Math.random() - 0.5, y: Math.random() - 0.5, r: (Math.random() - 0.5) * 120 }));
    const age = [0, 0, 0, 0]; // seconds since each form began
    const laps = items.map(() => 0); // whole turns to take off, so that a photo leans back the short way
    let width = 0, height = 0, card = 0, turn = -180, speed = 0, time = 0, scroll = window.scrollY;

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
      if (step === 3 && age[3] === 0) items.forEach((_, i) => (laps[i] = Math.round((i / N) + turn / 360)));
      for (let s = 1; s <= step; s++) age[s] += seconds;
      // Drawn time and not a clock: a tab in the background draws nothing, and the forms would run into each other.
      if ((step === 1 || step === 2) && age[step] * 1000 >= WAIT[step]) setStep(step + 1);
      const opened = ease(age[3] / 2.6);
      if (goal !== null) turn += ((((goal - turn) % 360) + 540) % 360 - 180) * part(5);
      else if (!still) {
        speed += ((step < 2 || stopped || held ? 0 : mix(SPEED.ring, SPEED.open, opened)) - speed) * part(2.5);
        turn += speed * seconds + (window.scrollY - scroll) * 0.03;
        time += seconds;
      }
      scroll = window.scrollY;
      if (scroll > height) return; // out of sight

      // Open: as wide as the screen or wider, so that the photos do not touch each other. Its middle stays free.
      const round = Math.min(width * 0.4, height * 0.38), tall = height / 2 - card * 0.667 - 14;
      const rx = mix(round, wide(tall), opened), ry = mix(round, tall, opened);
      const length = Math.PI * (3 * (rx + ry) - Math.sqrt((3 * rx + ry) * (rx + 3 * ry)));
      const size = Math.min(1, (length / N / card) * 0.86);
      const spots = around(rx, ry, items.map((_, i) => i / N + turn / 360));
      const small = Math.min(0.6, (width * 0.94) / N / card - 0.04);
      items.forEach((item, i) => {
        const lined = ease((age[1] - (i / N) * 0.4) / 1.4), ringed = ease(age[2] / 1.6);
        const a = i * (360 / N) + turn;
        const x = mix(mix(start[i].x * 1500, ((i + 0.5) / N - 0.5) * width * 0.94, lined), spots[i][0], ringed);
        const y = mix(mix(start[i].y * 1000, 0, lined), spots[i][1] + Math.sin(time * 0.8 + i * 2.4) * 5 * opened, ringed);
        const r = mix(start[i].r * (1 - lined), mix(a - laps[i] * 360, Math.sin(a * TURN) * 9, opened), ringed);
        const s = mix(mix(0.5, small, lined), size, ringed);
        item.style.transform = `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) rotate(${r.toFixed(2)}deg) scale(${s.toFixed(4)})`;
        item.style.opacity = Math.min(1, lined * 2.5).toFixed(2);
      });
      if (step === 2) {
        const top = PHOTOS[((Math.round((-turn / 360) * N) % N) + N) % N];
        const [country, place] = name.current!.children;
        if (country.textContent !== top.country) [country.textContent, place.textContent] = [top.country, top.place]; // not by React, which would go through all photos again
      }
    };

    size();
    document.fonts?.ready.then(() => root.current && size()); // the text changes its height
    addEventListener("resize", size);
    if (still) return () => removeEventListener("resize", size);
    let last = performance.now();
    let frame = requestAnimationFrame(function next(t) {
      draw.current(Math.min(0.1, Math.max(0, t - last) / 1000));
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
      <p className="name" aria-hidden="true" ref={name}><b>{PHOTOS[0].country}</b><span>{PHOTOS[0].place}</span></p>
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
