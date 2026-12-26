// The recorded demo reads saved files (made by `tra export-demo`) in place of the local server.
import { ApiError, json, type AgentAnswer, type Places, type Reports, type WrittenGuide } from "./api";

export type Recorded = { question: string; recorded_on: string; steps: string[]; answer: AgentAnswer };
type Saved = { title: string; country: string; file: number };

const load = <T>(name: string) => fetch(`demo/${name}.json`).then((r) => json<T>(r));
export const fold = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

export const getAnswers = () => load<Recorded[]>("answers");
export const getResults = () => load<Reports>("results");

export async function findPlaces(q: string): Promise<Places> {
  const places = await load<Saved[]>("places");
  const matches = places.filter((p) => fold(`${p.title}, ${p.country}`).includes(fold(q)));
  return { matches: matches.map(({ title, country }) => ({ title, country, featured: true })), suggestions: [] };
}

export async function getGuide(title: string): Promise<WrittenGuide> {
  const place = (await load<Saved[]>("places")).find((p) => p.title === title);
  if (!place) throw new ApiError("This guide is not in the demo.");
  return load<WrittenGuide>(`guides/${place.file}`);
}
