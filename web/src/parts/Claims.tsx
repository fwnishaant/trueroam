import type { Claim, Removed } from "../api";

export const PARTS: Record<string, string> = {
  overview: "Overview", best_months: "Best months", sights: "Sights", food: "Food", stay: "Where to stay",
  entry: "Entry", arrival: "Getting there", getting_around: "Getting around", money: "Money",
  connect: "Phone and power", customs: "Customs", safety: "Safety", health: "Health",
  emergency: "Emergency", checklist: "Checklist",
};
const marks = (ids: number[]) => ids.map((i) => `[${i}]`).join(" ");

export function Claims({ claims, unverified = [] }: { claims: Claim[]; unverified?: Removed[] }) {
  return (
    <>
      <ul className="claims">
        {claims.map((c, n) => (
          <li key={n} className={c.label}>
            {c.text} <span className="marks">{marks(c.evidence_ids)}</span>
            {c.label === "disputed" && (
              <>
                {" "}
                <strong className="tag">Disputed</strong> <span>other source: {marks(c.other_ids)}</span>
              </>
            )}
          </li>
        ))}
      </ul>
      {unverified.length > 0 && (
        <details className="unverified">
          <summary>Couldn't verify</summary>
          <ul>
            {unverified.map((r, n) => (
              <li key={n}>
                {r.part ? `${PARTS[r.part] ?? r.part}: ` : ""}{r.claim.text} — {r.reason}
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}
