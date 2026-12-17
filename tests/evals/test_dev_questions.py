"""The answer key must accept a right answer and refuse a wrong one."""

import pytest
from evals_helpers import as_answer

from travel_agent.cli import HARD_FILE, QUESTIONS_FILE
from travel_agent.evals.baseline_eval import score
from travel_agent.evals.questions import load_questions

QUESTIONS = load_questions(QUESTIONS_FILE)
HARD = load_questions(HARD_FILE)
ANSWERABLE = [q for q in QUESTIONS + HARD if q.kind != "decline"]


def test_the_set_matches_the_plan():
    kinds = [q.kind for q in QUESTIONS]
    assert [kinds.count(k) for k in ("single", "multi", "current", "decline")] == [6, 7, 3, 4]


def test_the_hard_set_is_separate_and_needs_several_facts():
    assert [q.kind for q in HARD] == ["multi"] * 8
    assert all(len(q.must_include) >= 3 for q in HARD)
    assert not {q.id for q in HARD} & {q.id for q in QUESTIONS}


@pytest.mark.parametrize("question", ANSWERABLE, ids=lambda q: q.id)
def test_right_example_gets_full_marks(question):
    result = score(question, as_answer(question.right_example))
    assert result.facts_found == result.facts_total


@pytest.mark.parametrize("question", ANSWERABLE, ids=lambda q: q.id)
def test_wrong_examples_do_not_get_full_marks(question):
    assert question.wrong_examples
    for wrong in question.wrong_examples:
        result = score(question, as_answer(wrong))
        assert result.facts_found < result.facts_total, wrong
