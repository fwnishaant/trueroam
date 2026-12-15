"""Current country facts from Wikidata, with hand-checked corrections."""

from collections.abc import Mapping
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
        return f"{value['amount'].lstrip('+')} V"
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


def _get(client: httpx.Client, ids: list[str], props: str) -> dict:
    response = client.get(
        API,
        params={
            "action": "wbgetentities",
            "ids": "|".join(ids),
            "props": props,
            "languages": "en",
            "format": "json",
        },
        headers={"User-Agent": USER_AGENT},
    )
    response.raise_for_status()
    reply = response.json()
    if "entities" not in reply:
        code = reply.get("error", {}).get("code", "unknown error")
        raise FactsUnavailable(f"Wikidata is busy or refused the request ({code}). Try later.")
    return reply["entities"]


def fetch_facts(wikidata_id: str, client: httpx.Client) -> list[CountryFact]:
    entity = _get(client, [wikidata_id], "claims")[wikidata_id]
    items = sorted(_linked_items(entity))
    labels: dict[str, str] = {}
    for start in range(0, len(items), 50):  # Wikidata allows 50 at a time
        for item, data in _get(client, items[start : start + 50], "labels").items():
            if "en" in data.get("labels", {}):
                labels[item] = data["labels"]["en"]["value"]
    return extract_facts(entity, labels)


def apply_overrides(facts: list[CountryFact], overrides: list[dict]) -> list[CountryFact]:
    """Hand-checked facts replace every Wikidata value with the same name."""
    checked = [CountryFact(**item) for item in overrides]
    names = {fact.name for fact in checked}
    return [fact for fact in facts if fact.name not in names] + checked
