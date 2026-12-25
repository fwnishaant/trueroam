"""The answer key must accept a right answer and refuse a wrong one."""

import pytest
from evals_helpers import as_answer

from travel_agent.cli import COUNTRY_FILE, HARD_FILE, QUESTIONS_FILE, TEST_FILE
from travel_agent.evals.baseline_eval import score
from travel_agent.evals.questions import load_questions

QUESTIONS = load_questions(QUESTIONS_FILE)
HARD = load_questions(HARD_FILE)
TEST = load_questions(TEST_FILE)
COUNTRY = load_questions(COUNTRY_FILE)
ANSWERABLE = [q for q in QUESTIONS + HARD + TEST + COUNTRY if q.kind != "decline"]


def test_the_set_matches_the_plan():
    kinds = [q.kind for q in QUESTIONS]
    assert [kinds.count(k) for k in ("single", "multi", "current", "decline")] == [6, 7, 3, 4]


def test_the_hard_set_is_separate_and_needs_several_facts():
    assert [q.kind for q in HARD] == ["multi"] * 8
    assert all(len(q.must_include) >= 3 for q in HARD)
    assert not {q.id for q in HARD} & {q.id for q in QUESTIONS}


def test_the_new_test_set_is_separate_and_needs_several_facts():
    assert [q.kind for q in TEST] == ["multi"] * 8
    assert all(len(q.must_include) >= 3 for q in TEST)
    assert not {q.id for q in TEST} & {q.id for q in QUESTIONS + HARD}


def test_the_country_checks_are_separate_and_cover_27_countries():
    assert len(COUNTRY) == 27
    assert not {q.id for q in COUNTRY} & {q.id for q in QUESTIONS + HARD + TEST}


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


WORDINGS = {  # question, a right wording, and the same wording with a mistake
    "m2-plugs": (
        "India has 230 V, which is higher than the 100 V in Japan. Japan: NEMA. India: BS 546.",
        "India has 100 V, which is lower than the 230 V in Japan. Japan: NEMA. India: BS 546.",
    ),
    "c1-taj-mahal": (
        "A foreign tourist pays Rs. 1100/-. The extra charge for the mausoleum is Rs. 200/-.",
        "A foreign tourist pays Rs. 200/-. The extra charge for the mausoleum is Rs. 1100/-.",
    ),
    "c2-jr-pass": (
        "It costs 50,000 yen online. An overseas agency charges 53,000 yen.",
        "It costs 53,000 yen online. Another source says 50,000 yen.",
    ),
    "c3-himeji-castle": (
        "Adult admission is 2,500 yen. Admission for people who live in Himeji is 1,000 yen.",
        "Adult admission is 1,000 yen. Admission for people who live in Himeji is 2,500 yen.",
    ),
    "n10-vietnam-thailand-rain": (
        "Hanoi had more with 317.7 mm compared to Bangkok with 207.4 mm, by 110.3 mm.",
        "Bangkok had more with 317.7 mm compared to Hanoi with 207.4 mm, by 110.3 mm.",
    ),
    "n11-nepal-india-cold": (
        "Leh is 18.5 °C colder. The low is -13.5 °C in Leh. The low is 5.0 °C in Kathmandu.",
        "Leh is 18.5 °C warmer. The low is 5.0 °C in Leh. The low is -13.5 °C in Kathmandu.",
    ),
    "n17-malaysia-singapore-fire": (
        "994 reaches the fire service in Malaysia. 995 reaches the fire service in Singapore.",
        "995 reaches the fire service in Malaysia. 994 reaches the fire service in Singapore.",
    ),
}


@pytest.mark.parametrize("name", WORDINGS)
def test_other_right_wordings_count_and_swapped_values_do_not(name):
    question = next(q for q in QUESTIONS + COUNTRY if q.id == name)
    right, swapped = (score(question, as_answer(text)) for text in WORDINGS[name])
    assert right.facts_found == right.facts_total
    assert swapped.facts_found < swapped.facts_total
