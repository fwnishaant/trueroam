from pathlib import Path
from types import SimpleNamespace

from travel_agent.agent.check import Verdict, Verdicts
from travel_agent.evals.checkers import ClaimCase, checker_report, load_cases, run_checker
from travel_agent.providers.llm import LLMReply
from travel_agent.retrieval.lookup import Evidence

CASES = Path(__file__).parents[2] / "evals" / "claim_checks.yaml"


def case(n, label):
    page = Evidence(kind="guide", title="Kyoto", text="¥500", source_url="g", as_of=None)
    return ClaimCase(id=f"c{n}", question="How much?", claim="It costs ¥500.", evidence=[page],
                     cited=[1], label=label)  # fmt: skip


def test_every_case_has_its_cited_evidence_and_a_label():
    cases = load_cases(CASES)
    assert len(cases) == 40 and len({c.id for c in cases}) == 40
    assert [c.label for c in cases].count("supported") == 20
    assert [c.label for c in cases].count("disputed") == 4
    for c in cases:
        assert c.cited and all(1 <= i <= len(c.evidence) for i in c.cited)
        assert not c.source.startswith("t")  # never from the new test questions


def test_the_report_counts_wrong_claims_kept_apart_from_right_claims_removed():
    cases = [case(1, "supported"), case(2, "unverified"), case(3, "disputed")]
    results = {"model-a": {"labels": ["unverified", "supported", "disputed"], "requests": 1,
                           "tokens": 900, "seconds": 1.5}}  # fmt: skip
    text = checker_report(results, cases)
    assert "| model-a | 1 of 1 | 1 of 2 | 1 of 1 | 1 | 900 | 1.5 |" in text
    assert "c1" in text and "c2" in text  # every mistake is listed


def test_a_refused_claim_keeps_the_checkers_reason():
    first = Verdict(claim=1, label="supported", reason="Stated.")
    second = Verdict(claim=2, label="unverified", reason="Other price.")
    verdicts = Verdicts(verdicts=[first, second])
    answer = LLMReply(text="", parsed=verdicts, provider="p", model="m", input_tokens=1,
                      output_tokens=1, latency_ms=1)  # fmt: skip
    client = SimpleNamespace(model="m", provider="p", generate=lambda *a, **k: answer)
    cases = [case(1, "supported"), case(2, "unverified").model_copy(update={"claim": "It is ¥9."})]
    result = run_checker(cases, client)
    assert result["labels"] == ["supported", "unverified"]
    assert result["reasons"] == ["", "Other price."]
