from travel_agent.config import Settings
from travel_agent.providers.check import (
    ClaimVerdict,
    GroundedAnswer,
    SourceChoice,
    check_keys,
    load_cases,
    score,
)


def test_missing_key_is_reported_without_a_request(tmp_path):
    rows = check_keys(Settings(data_dir=tmp_path, _env_file=None))
    assert [(r.provider, r.status) for r in rows] == [
        ("gemini", "missing"),
        ("groq", "missing"),
        ("tavily", "missing"),
    ]


def test_comparison_has_the_planned_mix():
    kinds = [c.kind for c in load_cases()]
    assert (kinds.count("plan"), kinds.count("answer"), kinds.count("claim")) == (3, 3, 4)
    assert sorted(c.expected for c in load_cases() if c.kind == "claim") == [
        "not_supported",
        "not_supported",
        "supported",
        "supported",
    ]


def test_scoring():
    cases = {c.id: c for c in load_cases()}
    assert score(cases["plan-climate"], SourceChoice(source="climate"))
    assert not score(cases["plan-climate"], SourceChoice(source="web"))
    assert score(cases["answer-price"], GroundedAnswer(found=True, answer="It costs 600 yen."))
    assert not score(cases["answer-price"], GroundedAnswer(found=True, answer="1600 yen"))
    assert score(cases["answer-absent"], GroundedAnswer(found=False, answer=""))
    assert not score(cases["answer-absent"], GroundedAnswer(found=True, answer="9 am"))
    assert not score(cases["claim-wrong-number"], ClaimVerdict(supported=True))
