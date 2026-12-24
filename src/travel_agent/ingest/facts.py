"""Current country facts from Wikidata, with hand-checked corrections."""

import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime

import httpx

from travel_agent.ingest.download import USER_AGENT
from travel_agent.models import CountryFact

API = "https://www.wikidata.org/w/api.php"
PROPERTIES = {
    "capital": "P36",
    "currency": "P38",
    "official_language": "P37",
    "time_zone": "P421",
    "plug_type": "P2853",
    "voltage": "P2884",
    "emergency_number": "P2852",
    "driving_side": "P1622",
    "calling_code": "P474",
}
END_DATE, HAS_USE, VOLT = "P582", "P366", "Q25250"
COUNTRIES_AT_ONCE = 10  # one country is about half a megabyte
WAITS, LONGEST_WAIT_S = 3, 120  # Wikidata allows about 11 requests a minute


class FactsUnavailable(Exception):
    """Wikidata answered, but with an error."""


def extract_facts(entity: dict, labels: Mapping[str, str]) -> list[CountryFact]:
    """Current values only: nothing deprecated, ended, unknown or without an English name."""
    now = datetime.now(UTC)
    facts: list[CountryFact] = []
    for name, prop in PROPERTIES.items():
        claims = [c for c in entity["claims"].get(prop, []) if _is_current(c)]
        preferred = [c for c in claims if c["rank"] == "preferred"]
        seen = set()
        for claim in preferred or claims:
            value = _text(claim["mainsnak"], labels)
            uses = [_text(q, labels) for q in claim.get("qualifiers", {}).get(HAS_USE, [])]
            note = ", ".join(u for u in uses if u) or None
            if value and (value, note) not in seen:
                seen.add((value, note))
                facts.append(
                    CountryFact(
                        name=name,
                        value=value,
                        note=note,
                        source_url=f"https://www.wikidata.org/wiki/{entity['id']}",
                        retrieved_at=now,
                    )
                )
    return facts


def _is_current(claim: dict) -> bool:
    return claim["rank"] != "deprecated" and END_DATE not in claim.get("qualifiers", {})


def _text(snak: dict, labels: Mapping[str, str]) -> str | None:
    if snak["snaktype"] != "value":
        return None
    value = snak["datavalue"]["value"]
    if isinstance(value, str):
        return value
    if "id" in value:
        return labels.get(value["id"])
    if value.get("unit", "").endswith(f"/{VOLT}"):
        volts = value["amount"].lstrip("+")
        return f"{volts} V" if 100 <= float(volts) <= 250 else None  # no home has 400 or 550
    return None


def _linked_items(entity: dict) -> set[str]:
    snaks = [
        snak
        for prop in PROPERTIES.values()
        for claim in entity["claims"].get(prop, [])
        for snak in [claim["mainsnak"], *claim.get("qualifiers", {}).get(HAS_USE, [])]
        if snak["snaktype"] == "value"
    ]
    values = [snak["datavalue"]["value"] for snak in snaks]
    return {v["id"] for v in values if isinstance(v, dict) and "id" in v}


def _get(client: httpx.Client, ids: list[str], props: str, sleep: Callable[[float], None]) -> dict:
    params = {
        "action": "wbgetentities",
        "ids": "|".join(ids),
        "props": props,
        "languages": "en",
        "format": "json",
    }
    for left in range(WAITS, -1, -1):
        response = client.get(API, params=params, headers={"User-Agent": USER_AGENT})
        wait = response.headers.get("Retry-After", "")
        if response.is_success or not left or not wait.isdecimal() or int(wait) > LONGEST_WAIT_S:
            break
        sleep(int(wait))
    response.raise_for_status()
    reply = response.json()
    if "entities" not in reply:
        error = reply.get("error", {})
        reason = f"{error.get('code', 'unknown error')}: {error.get('info', '')}"
        raise FactsUnavailable(f"Wikidata is busy or refused the request ({reason})")
    return reply["entities"]


def fetch_facts(
    wikidata_ids: list[str],
    client: httpx.Client,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, list[CountryFact]]:
    """The facts of each country, by its Wikidata ID."""
    entities: dict[str, dict] = {}
    for start in range(0, len(wikidata_ids), COUNTRIES_AT_ONCE):
        ids = wikidata_ids[start : start + COUNTRIES_AT_ONCE]
        reply = _get(client, ids, "claims", sleep)
        entities |= {i: reply[i] for i in ids}
    items = sorted(set().union(*(_linked_items(e) for e in entities.values())))
    labels: dict[str, str] = {}
    for start in range(0, len(items), 50):  # Wikidata allows 50 at a time
        for item, data in _get(client, items[start : start + 50], "labels", sleep).items():
            if "en" in data.get("labels", {}):
                labels[item] = data["labels"]["en"]["value"]
    return {i: extract_facts(entity, labels) for i, entity in entities.items()}


def apply_overrides(facts: list[CountryFact], overrides: list[dict]) -> list[CountryFact]:
    """Hand-checked facts replace every Wikidata value with the same name."""
    checked = [CountryFact(**item) for item in overrides]
    names = {fact.name for fact in checked}
    return [fact for fact in facts if fact.name not in names] + checked
