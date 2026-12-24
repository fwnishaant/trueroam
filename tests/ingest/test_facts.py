from datetime import UTC, datetime

import httpx
import pytest

from travel_agent.ingest.facts import (
    FactsUnavailable,
    apply_overrides,
    extract_facts,
    fetch_facts,
)
from travel_agent.models import CountryFact

LABELS = {
    "Q1490": "Tokyo", "Q1189121": "Tokyo City", "Q8146": "Japanese yen",
    "Q909085": "UTC+09:00", "Q2807090": "119", "Q25648823": "110",
    "Q6498663": "ambulance", "Q35535": "police", "Q30": "first", "Q31": "preferred",
    "Q11920728": "left",
}  # fmt: skip


def claim(value, rank="normal", **qualifiers):
    if isinstance(value, str) and value.startswith("Q"):
        value = {"id": value}
    return {
        "rank": rank,
        "mainsnak": {"snaktype": "value", "datavalue": {"value": value}},
        "qualifiers": {
            p: [{"snaktype": "value", "datavalue": {"value": {"id": v}}}]
            for p, v in qualifiers.items()
        },
    }


VOLTS = {"amount": "+100", "unit": "http://www.wikidata.org/entity/Q25250"}
JAPAN = {
    "id": "Q17",
    "claims": {
        "P36": [claim("Q1189121", P582="Q0"), claim("Q1490", rank="preferred", P580="Q0")],
        "P38": [claim("Q8146")],
        "P421": [claim("Q909085")],
        "P2884": [claim(VOLTS), claim(VOLTS)],
        "P2852": [claim("Q2807090", P366="Q6498663"), claim("Q25648823", P366="Q35535")],
        "P1622": [claim("Q11920728")],
        "P474": [claim("+81")],
    },
}


def entity(prop, *claims):
    return {"id": "Q1", "claims": {prop: list(claims)}}


def values(item, name):
    return [f.value for f in extract_facts(item, LABELS) if f.name == name]


def test_former_values_are_excluded():
    assert values(JAPAN, "capital") == ["Tokyo"]
    no_preferred = entity("P36", claim("Q1189121", P582="Q0"), claim("Q1490"))
    assert values(no_preferred, "capital") == ["Tokyo"]


def test_preferred_values_replace_normal_ones():
    item = entity("P38", claim("Q30"), claim("Q31", rank="preferred"))
    assert values(item, "currency") == ["preferred"]


def test_deprecated_unknown_and_unlabelled_values_are_excluded():
    unknown = {"rank": "normal", "mainsnak": {"snaktype": "somevalue"}}
    item = entity("P38", claim("Q30", rank="deprecated"), unknown, claim("Q999"))
    assert extract_facts(item, LABELS) == []


def test_emergency_numbers_say_what_they_are_for():
    notes = {f.value: f.note for f in extract_facts(JAPAN, LABELS) if f.name == "emergency_number"}
    assert notes == {"119": "ambulance", "110": "police"}


def test_quantities_are_readable_and_not_repeated():
    assert values(JAPAN, "voltage") == ["100 V"]
    assert values(JAPAN, "calling_code") == ["+81"]


def test_a_voltage_no_home_has_is_excluded():
    odd = [{**VOLTS, "amount": f"+{n}"} for n in (400, 550, 100, 240)]
    assert values(entity("P2884", *map(claim, odd)), "voltage") == ["100 V", "240 V"]


def test_every_fact_links_to_its_source():
    sources = {f.source_url for f in extract_facts(JAPAN, LABELS)}
    assert sources == {"https://www.wikidata.org/wiki/Q17"}


def test_missing_property_creates_no_fact():
    assert extract_facts({"id": "Q1", "claims": {}}, LABELS) == []


def fact(name, value):
    return CountryFact(
        name=name, value=value, source_url="https://w.test", retrieved_at=datetime.now(UTC)
    )


def test_checked_values_replace_all_values_of_that_fact():
    checked = {
        "name": "emergency_number",
        "value": "110",
        "note": "police",
        "source_url": "https://police.test",
        "retrieved_at": "2026-12-15T00:00:00Z",
    }
    old = [fact("capital", "Tokyo"), fact("emergency_number", "1"), fact("emergency_number", "2")]
    result = apply_overrides(old, [checked])
    found = [(f.name, f.value) for f in result]
    assert found == [("capital", "Tokyo"), ("emergency_number", "110")]
    assert result[1].source_url == "https://police.test"


def test_override_needs_a_source():
    with pytest.raises(ValueError):
        apply_overrides([], [{"name": "capital", "value": "X"}])


def test_fetch_gets_labels_for_linked_items():
    def handle(request):
        ids = request.url.params["ids"].split("|")
        assert len(ids) <= 50
        if ids == ["Q17"]:
            return httpx.Response(200, json={"entities": {"Q17": JAPAN}})
        found = {i: {"labels": {"en": {"value": LABELS[i]}}} for i in ids if i in LABELS}
        return httpx.Response(200, json={"entities": found})

    facts = fetch_facts(["Q17"], httpx.Client(transport=httpx.MockTransport(handle)))["Q17"]
    assert ("driving_side", "left") in {(f.name, f.value) for f in facts}


def test_wikidata_error_reply_is_explained():
    reply = httpx.Response(200, json={"error": {"code": "maxlag"}})
    client = httpx.Client(transport=httpx.MockTransport(lambda r: reply))
    with pytest.raises(FactsUnavailable, match="maxlag"):
        fetch_facts(["Q17"], client)


def test_a_wrong_wikidata_id_is_named():
    error = {"code": "no-such-entity", "info": 'Could not find an entity with the ID "Q0".'}
    reply = httpx.Response(200, json={"error": error})
    client = httpx.Client(transport=httpx.MockTransport(lambda r: reply))
    with pytest.raises(FactsUnavailable, match='"Q0"'):
        fetch_facts(["Q17", "Q0"], client)


def test_many_countries_are_asked_for_together():
    asked = []

    def handle(request):
        ids = request.url.params["ids"].split("|")
        asked.append(ids)
        if request.url.params["props"] == "claims":
            return httpx.Response(200, json={"entities": {i: {**JAPAN, "id": i} for i in ids}})
        return httpx.Response(200, json={"entities": {}})

    countries = [f"Q{n}" for n in range(1, 13)]
    client = httpx.Client(transport=httpx.MockTransport(handle))
    facts = fetch_facts(countries, client)
    assert list(facts) == countries
    assert facts["Q12"][0].source_url == "https://www.wikidata.org/wiki/Q12"
    assert [len(ids) for ids in asked[:2]] == [10, 2]  # one country is half a megabyte
    assert len(asked) == 3  # and one request for the names of all linked items


def test_it_waits_as_long_as_wikidata_asks():
    replies = [
        httpx.Response(429, headers={"Retry-After": "43"}),
        httpx.Response(200, json={"entities": {"Q1": entity("P474", claim("+81"))}}),
    ]
    waits = []
    client = httpx.Client(transport=httpx.MockTransport(lambda r: replies.pop(0)))
    assert fetch_facts(["Q1"], client, waits.append)["Q1"][0].value == "+81"
    assert waits == [43]


def test_it_gives_up_when_wikidata_keeps_refusing():
    busy = httpx.MockTransport(lambda r: httpx.Response(429, headers={"Retry-After": "1"}))
    waits = []
    with pytest.raises(httpx.HTTPStatusError):
        fetch_facts(["Q1"], httpx.Client(transport=busy), waits.append)
    assert waits == [1, 1, 1]
