from datetime import date

import pytest
from pydantic import ValidationError

from travel_agent.evals.questions import Gold, Question, check_gold, load_questions
from travel_agent.evals.search_eval import score_search
from travel_agent.retrieval.index import Hit
from travel_agent.retrieval.passages import build_passages


def question(**changes):
    values = {
        "id": "q1",
        "kind": "single",
        "question": "How much is Kinkaku-ji?",
        "must_include": [["500"]],
        "gold": [Gold(place="Kyoto", section="See", listing="Kinkaku-ji", contains="¥500")],
        "source_urls": ["https://x"],
        "checked_on": date(2026, 12, 16),
        "note": "",
    }
    return Question(**(values | changes))


def test_gold_in_the_database_is_accepted(store, kyoto):
    store.replace_guides("Japan", [kyoto])
    assert check_gold([question()], store) == []


@pytest.mark.parametrize(
    "gold",
    [
        Gold(place="Kyoto", section="See", listing="Kinkaku-ji", contains="¥999"),
        Gold(place="Kyoto", section="Eat", listing=None, contains="Temples"),
        Gold(place="Atlantis", section="See", listing=None, contains="Temples"),
    ],
)
def test_gold_missing_from_the_database_is_reported(store, kyoto, gold):
    store.replace_guides("Japan", [kyoto])
    (problem,) = check_gold([question(gold=[gold])], store)
    assert "q1" in problem and gold.place in problem


def test_an_answerable_question_needs_an_expected_answer():
    with pytest.raises(ValidationError, match="must_include"):
        question(must_include=[])
    question(kind="decline", must_include=[], gold=[])


def test_repeated_ids_are_refused(tmp_path):
    path = tmp_path / "q.yaml"
    row = question().model_dump_json()
    path.write_text(f"[{row}, {row}]", encoding="utf-8")
    with pytest.raises(ValueError, match="q1"):
        load_questions(path)


class FakeIndex:
    def __init__(self, passages):
        self.passages = passages

    def search(self, question, *, mode, limit):
        return [Hit(passage=p, score=1) for p in self.passages[:limit]]


def test_score_counts_found_passages_and_their_rank(kyoto):
    passages = {p.listing or p.section: p for p in build_passages(kyoto)}
    index = FakeIndex([passages["Overview"], passages["Kinkaku-ji"]])
    missing = Gold(place="Kyoto", section="See", listing=None, contains="Temples")
    asked = question(gold=[*question().gold, missing])
    result = score_search(index, [asked, question(id="q2", kind="decline", gold=[])], "hybrid")
    assert (result.found, result.total) == (1, 2)
    assert result.mean_reciprocal_rank == 0.25
    assert result.missed == ["q1: Kyoto > See"]
    assert result.lowest_score == 1
