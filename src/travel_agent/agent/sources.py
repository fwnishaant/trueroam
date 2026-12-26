"""Carries out one research step: stored guides, country facts, climate or the web."""

import re
from collections import defaultdict
from collections.abc import Callable
from typing import Literal
from urllib.parse import urlsplit

from travel_agent.agent.budget import Budget
from travel_agent.agent.plan import Step, fold, match_places, short_name
from travel_agent.providers.llm import ProviderError
from travel_agent.providers.search import WebResult
from travel_agent.retrieval.index import GuideIndex
from travel_agent.retrieval.lookup import (
    Evidence,
    climate,
    country_facts,
    guide_evidence,
    web_evidence,
)
from travel_agent.store import Store

GUIDE_LIMIT = 6
# The highest cut-off that keeps every expected passage of the development questions. The lowest of
# them scores 0.416. `tra eval-search` shows this number.
MIN_SCORE = 0.41
# Anyone can publish on these, so an address there says nothing about who wrote the page.
SHARED_HOSTS = {
    "facebook.com", "instagram.com", "youtube.com", "twitter.com", "x.com", "tiktok.com",
    "pinterest.com", "linktr.ee", "line.me", "tripadvisor.com", "booking.com", "agoda.com",
    "airbnb.com", "google.com", "goo.gl", "bit.ly", "wikipedia.org", "wikivoyage.org",
    "tumblr.com", "weebly.com", "wixsite.com", "web.archive.org",
}  # fmt: skip
SHARED_NAMES = {"blogspot", "wordpress"}  # blogspot has an address for each country
MONTH = (
    r"(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec|january|february|march|april|"
    r"august|september|october|november|december)\b\.?"
)
_THAI_MONTH = (
    r"ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.|"
    r"มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม"
)
_ENGLISH_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_THAI_NAMES = _THAI_MONTH.replace("\\", "").split("|")
_THAI_SHORT, _THAI_LONG = _THAI_NAMES[:12], _THAI_NAMES[12:]
_DATE = re.compile(
    rf"\b\d{{1,2}}(?:st|nd|rd|th)?(?: of)? {MONTH},? \d{{4}}\b"
    rf"|\b{MONTH} \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}\b"
    r"|\b(?:19|20)\d\d([-/.])\d{1,2}\1\d{1,2}\b"
    r"|\b\d{1,2}([-/.])\d{1,2}\2(?:19|20)\d\d\b"
    rf"|\b{MONTH},? (?:19|20)\d\d\b"
    r"|(?:19|20)\d\d년 ?\d{1,2}월(?: ?\d{1,2}일)?"  # Korean
    r"|(?:(?:19|20)\d\d|令和\d{1,2}|平成\d{1,2})年\d{1,2}月(?:\d{1,2}日)?"
    rf"|\b\d{{1,2}} (?:{_THAI_MONTH}) 2[45]\d\d\b",  # Thai years are 543 higher
    re.IGNORECASE,
)

# Guides often give a sight's own name, and travellers its English one: "Torre dos Clérigos" is
# the "Clérigos Tower".
_ENGLISH = {
    word: english
    for english, words in {
        "tower": "torre tour turm", "museum": "museu museo musee", "bridge": "ponte puente pont",
        "castle": "castelo castillo castello chateau", "church": "igreja iglesia chiesa eglise",
        "palace": "palacio palazzo palais", "market": "mercado mercato marche",
        "park": "parque parco parc", "garden": "jardim jardin giardino",
        "monastery": "mosteiro monasterio monastero", "cathedral": "catedral cattedrale",
    }.items()
    for word in words.split()
}  # fmt: skip
_SMALL_WORDS = set("a as d da das de degli dei del della des di do dos du e el gli i il l la las "
                   "le les lo los o os y of the".split())  # fmt: skip


def named_in(name: str, question: str) -> bool:
    """Whether the question names this sight, also by its English name."""
    name, question = fold(name), fold(question)
    if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", question):
        return True
    words = set(re.findall(r"\w+", name)) - _SMALL_WORDS
    english = {_ENGLISH.get(w, w) for w in words}
    return english != words and len(english) > 1 and english <= set(re.findall(r"\w+", question))


def dates_in(text: str) -> list[str]:
    """Dates as the page writes them, each once."""
    return list(dict.fromkeys(m.group() for m in _DATE.finditer(text)))


def month_of(written: str) -> tuple[int, int]:
    """The year and month of a date that dates_in found."""
    text = written.casefold()
    if era := re.match(r"(令和|平成)(\d+)年(\d+)", text):
        return {"令和": 2018, "平成": 1988}[era[1]] + int(era[2]), int(era[3])
    year = int(re.search(r"(?:19|20|2[45])\d\d", text)[0])
    for names in (_ENGLISH_MONTHS, _THAI_SHORT, _THAI_LONG):
        for number, name in enumerate(names, 1):
            if name in text:
                return year - 543 if names is not _ENGLISH_MONTHS else year, number
    parts = [int(n) for n in re.findall(r"\d+", text)]
    if parts[0] == year:
        return year, parts[1]
    # 31/08/2026 is August. 12/08/2026 is December in the US and August elsewhere, so the older
    # reading is taken and an old page never looks new.
    return year, min(parts[:2])


def _host(url: str) -> str:
    try:
        host = urlsplit(url if "//" in url else f"//{url}").hostname or ""
    except ValueError:
        return ""
    return host.rstrip(".").removeprefix("www.")


def _within(host: str, domains: set[str]) -> bool:
    return any(host == d or host.endswith(f".{d}") for d in domains)


def site_kind(
    url: str, official: set[str], listed: set[str]
) -> Literal["official", "listed", "other"]:
    host = _host(url)
    if _within(host, official):
        return "official"
    return "listed" if _within(host, listed) else "other"


class Sources:
    """One per question. Evidence that was already returned is not returned again."""

    def __init__(
        self,
        index: GuideIndex,
        store: Store,
        web: Callable[[str, list[str]], list[WebResult]],
        official: dict[str, dict[str, list[str]]],
        budget: Budget,
        question: str = "",
    ):
        self.index, self.store, self.web = index, store, web
        # The user's own words, searched once: a step's words can hide a passage ("in feet").
        self._question = question
        self.official, self.budget = official, budget
        self.web_error: ProviderError | None = None
        self.open_web: set[str] = set()  # questions already searched on the whole web
        self._titles, self._guides = store.all_titles(), store.all_places()
        self._seen: set[tuple[str, str]] = set()
        # "Kochi" in India and "Kochi (Shikoku)" in Japan share one name.
        self._same_name = defaultdict(set)
        for title, guide in self._titles.items():
            self._same_name[fold(short_name(title))].add(guide)

    def run(self, step: Step, retry: bool = False) -> tuple[list[Evidence], list[str]]:
        """Evidence, and notes for the trace. A web retry is not limited to official sites."""
        notes = []
        places, unknown = match_places(step.places, self._titles, self._guides)
        countries = {self._guides[p].country for p in places if self._guides[p].kind == "country"}
        for name in filter(None, map(str.strip, step.places)):
            guides = sorted(self._same_name.get(fold(name), ()))
            shared = len({self._guides[g].country for g in guides}) > 1
            # A country in the same step settles which place is meant.
            if shared and (name in unknown or not countries):
                notes.append(f"{name!r} is in more than one country: {', '.join(guides)}.")
            elif name in unknown:
                notes.append(f"No stored guide is named {name!r}.")
        if step.source == "guide":
            hits = self.index.search(step.question, limit=GUIDE_LIMIT)
            if weak := sum(hit.score < MIN_SCORE for hit in hits):
                notes.append(f"{weak} guide passages were too far from {step.question!r}.")
            if self._question:
                hits += self.index.search(self._question, limit=GUIDE_LIMIT)
                self._question = ""
            found = [
                guide_evidence(hit.passage).model_copy(
                    update={"dates_in_text": dates_in(hit.passage.text)}
                )
                for hit in hits
                if hit.score >= MIN_SCORE
            ]
        elif step.source == "facts":
            found = [e for c in self._countries(places) for e in country_facts(c, self.store)]
        elif step.source == "climate":
            found = []
            towns = [p for p in places if self._guides[p].kind != "country"]
            # A country named beside its own town only says which town is meant.
            settled = {self._guides[p].country for p in towns}
            for place in towns + sorted(countries - settled, key=places.index):
                items = self._climate(place, step.months)
                found += items
                if not items:
                    notes.append(f"No climate is stored for {place}.")
                elif place in countries:
                    names = ", ".join(i.title.removesuffix(": climate") for i in items)
                    notes.append(f"Weather is stored for places, not for all of {place}: {names}.")
        else:
            found, more = self._search_web(step, places, retry)
            notes += more
        if not found and not notes:
            notes.append(f"Nothing found in {step.source} for {step.question!r}.")
        new = []
        for item in found:
            # One web page can have several addresses, such as with and without "www".
            page = _host(item.source_url) if item.kind == "web" else item.source_url
            if (key := (page, item.text)) not in self._seen:
                self._seen.add(key)
                new.append(item)
        return new, notes

    def _climate(self, place: str, months: list[int]) -> list[Evidence]:
        """Of a place, or of each featured place of a country that has some."""
        names = [place]
        if self._guides[place].kind == "country":
            names = [p.title for p in self.store.list_places(place) if p.featured]
        found = [climate(self.store.get_place(name), months) for name in names]
        return [item for item in found if item]

    def _countries(self, places: list[str]) -> list[str]:
        return list(dict.fromkeys(self._guides[p].country for p in places))

    def _search_web(
        self, step: Step, places: list[str], retry: bool
    ) -> tuple[list[Evidence], list[str]]:
        countries = self._countries(places)
        # With no place, only the open web is searched, but every official site is recognised.
        topics = [self.official.get(c, {}) for c in countries or self.official]
        official = {site for country in topics for sites in country.values() for site in sites}
        listed = self._listed_sites(step.question, places)
        # Only government sites are searched for rules and warnings.
        rules = step.topic in ("entry", "safety")
        wanted = {
            site
            for country in topics
            for topic, sites in country.items()
            for site in sites
            if countries
            if rules == (topic == "entry") or topic == "advice"
        } | (set() if rules else listed)
        notes, results = [], []
        for domains in ([] if retry else [sorted(wanted)]) + [[]]:
            if domains == [] and wanted and not retry:
                notes.append("Nothing on the official sites, so the open web was searched.")
            self.budget.use_web()
            if not domains:
                self.open_web.add(step.question)
            notes.append(f"Web search: {step.question!r} on {len(domains) or 'all'} sites.")
            try:
                results = self.web(step.question, domains)
            except ProviderError as error:
                self.web_error = error
                return [], [*notes, str(error)]
            if results or not domains:
                break
        evidence = []
        for result in results:
            changes = {
                "site": site_kind(result.url, official, listed),
                "dates_in_text": dates_in(result.content),
            }
            evidence.append(web_evidence(result).model_copy(update=changes))
        return evidence, notes

    def _listed_sites(self, question: str, places: list[str]) -> set[str]:
        """Websites that the guides, or their district guides, give for sights in the question."""
        sites: dict[str, set[str]] = {}
        for place in places:
            guide = self.store.get_place(place)
            names = [p.title for p in self.store.list_places(guide.country)]
            districts = [n for n in names if n.startswith(f"{guide.title}/")]
            for part in [guide, *map(self.store.get_place, districts)]:
                for listing in part.listings:
                    host = _host(listing.url or "")
                    shared = _within(host, SHARED_HOSTS) or SHARED_NAMES & set(host.split("."))
                    if "." in host and not shared and named_in(listing.name, question):
                        sites.setdefault(fold(listing.name), set()).add(host)
        # "Temple" also fits inside "Nishiki Temple", so only the longest names count.
        longest = [n for n in sites if not any(n != m and n in m for m in sites)]
        return {host for name in longest for host in sites[name]}
