const STEPS = [
  ["Plan", "It splits your question into parts and decides where to look for each one."],
  ["Search", "It reads 19,781 travel guides, stored country facts, ten years of weather and official websites."],
  ["Write", "Prices, dates and numbers come from a source. Sums and comparisons are done in code, not by the AI."],
  ["Check", "A second AI model compares every claim with its source. What it cannot verify is taken out and listed."],
];

export function How() {
  return (
    <section className="how">
      <h2>One question, <i>start to finish</i></h2>
      <ol>
        {STEPS.map(([name, text]) => <li key={name}><h3>{name}</h3><p>{text}</p></li>)}
      </ol>
    </section>
  );
}
