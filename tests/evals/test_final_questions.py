"""The 80 questions of the final test: the right mix, new, and with keys that work."""

from collections import Counter

import pytest
import yaml
from evals_helpers import as_answer

from travel_agent.cli import (
    COUNTRIES_FILE,
    COUNTRY_FILE,
    HARD_FILE,
    PROJECT_ROOT,
    QUESTIONS_FILE,
    TEST_FILE,
)
from travel_agent.evals.baseline_eval import score
from travel_agent.evals.questions import load_questions

FINAL_FILE = PROJECT_ROOT / "evals" / "final_questions.yaml"
FINAL = load_questions(FINAL_FILE)
OLDER = [q for f in (QUESTIONS_FILE, HARD_FILE, TEST_FILE, COUNTRY_FILE) for q in load_questions(f)]
ANSWERABLE = [q for q in FINAL if q.kind != "decline"]
CORRECTIONS = {
    "no-train-maldives": "Maafushi is an island and there is no train to it.",
    "no-metro-queenstown": "Queenstown does not have a metro.",
    "sydney-not-capital": "Parliament House is in Canberra, not in Sydney.",
    "no-bridge-greece": "There is no bridge between the two islands.",
    "no-volcano-nl": "There is no volcano to climb in the Netherlands.",
    "no-seaport-brasilia": "Brasília is inland and has no sea port.",
}


def test_the_mix_of_kinds():
    assert Counter(q.kind for q in FINAL) == {
        "single": 24, "multi": 28, "current": 12, "decline": 16
    }  # fmt: skip


def test_no_question_was_used_before():
    assert not {q.id for q in FINAL} & {q.id for q in OLDER}
    assert not {q.question for q in FINAL} & {q.question for q in OLDER}


def test_all_countries_are_covered():
    rows = yaml.safe_load(FINAL_FILE.read_text(encoding="utf-8"))
    countries = yaml.safe_load(COUNTRIES_FILE.read_text(encoding="utf-8"))
    assert {c for row in rows for c in row["countries"]} == set(countries)


@pytest.mark.parametrize("question", ANSWERABLE, ids=lambda q: q.id)
def test_the_key_accepts_the_right_answer_and_refuses_wrong_ones(question):
    assert question.source_urls and question.wrong_examples
    right = score(question, as_answer(question.right_example))
    assert right.facts_found == right.facts_total
    for wrong in question.wrong_examples:
        result = score(question, as_answer(wrong))
        assert result.facts_found < result.facts_total, wrong


@pytest.mark.parametrize("name", CORRECTIONS)
def test_a_corrected_mistake_counts(name):
    question = next(q for q in FINAL if q.id.endswith(name))
    assert score(question, as_answer(CORRECTIONS[name])).decline_correct
    assert not score(question, as_answer("It takes 20 minutes and costs 5.")).decline_correct
