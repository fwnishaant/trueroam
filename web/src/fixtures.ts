import type { AgentAnswer, BasicGuide, WrittenGuide } from "./api";

export const evidence = {
  1: { kind: "guide", title: "Kyoto > See > Kinkaku-ji", text: "Entry ¥500.", source_url: "https://en.wikivoyage.org/wiki/Kyoto", as_of: "2024-05-01", fetched: null, site: null },
  2: { kind: "web", title: "Kinkaku-ji official", text: "Entry ¥600.", source_url: "https://www.shokoku-ji.jp", as_of: null, fetched: "2026-12-20", site: "official" },
} as const;

export const answer: AgentAnswer = {
  question: "How much is Kinkaku-ji?",
  claims: [
    { text: "Kinkaku-ji costs ¥500. (guide edited 2024-05-01)", evidence_ids: [1], topic: "price", label: "disputed", other_ids: [2] },
  ],
  not_found: [],
  declined: false,
  message: "",
  evidence,
  trace: {
    plan: { kind: "simple", message: "", steps: [{ question: "Kinkaku-ji entry fee", source: "guide", places: ["Kyoto"], months: [], topic: "price" }] },
    notes: ["Searched the web: Kinkaku-ji fee"],
    rejected: [{ evidence_id: 3, reason: "About Nara, not Kyoto." }],
    removed: [],
    disputed: [],
    stopped_early: "",
    ai_calls: 4,
    tokens: 6353,
    web_searches: 1,
    seconds: 11.2,
  },
  model: "gemini",
  web_failed: false,
  warnings: [],
  unverified: [
    { claim: { text: "It opens at 8:00.", evidence_ids: [1], topic: "hours", label: "supported", other_ids: [] }, reason: "A number is not in its evidence: 8." },
  ],
  checker: "openai/gpt-oss-120b",
};

export const guide: WrittenGuide = {
  place: "Kyoto",
  country: "Japan",
  kind: "place",
  limited: true,
  sections: [
    { part: "overview", claims: [{ text: "Kyoto was the capital.", evidence_ids: [1], topic: "other", label: "supported", other_ids: [], part: "overview" }], not_available: false },
    { part: "food", claims: [], not_available: true },
    { part: "entry", claims: [], not_available: true },
  ],
  plans: null,
  route: null,
  unverified: [],
  entry_left_out: 6,
  evidence,
  written_on: "2026-12-21",
  model: "gemini",
  checker: "openai/gpt-oss-120b",
};

export const basic: BasicGuide = {
  basic: true,
  place: "Peru",
  parts: { overview: [1], sights: [2], stay: [], entry: [], money: [3] },
  entry_left_out: 2,
  evidence: {
    1: { ...evidence[1], title: "Peru > Overview", text: "Peru is in South America." },
    2: { ...evidence[1], title: "Peru > See", text: "The Nazca Lines are seen by plane.\nCusco is the old capital." },
    3: { ...evidence[1], kind: "fact", title: "Peru: currency", text: "Peru currency: Peruvian sol" },
  },
};
