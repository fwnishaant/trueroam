from datetime import date

import pytest
import yaml
from test_api import answer_to

from travel_agent.agent.budget import LimitReached
from travel_agent.config import PROJECT_ROOT
from travel_agent.demo import record

DAY = date(2026, 12, 27)


def answering(asked, stop_at=None):
    def answer(question, progress):
        if question == stop_at:
            raise LimitReached("Limit reached.")
        asked.append(question)
        progress("plan")
        progress("write")
        return answer_to(question)

    return answer


def test_an_answer_is_saved_with_its_steps_and_date(tmp_path):
    path = tmp_path / "demo.jsonl"
    [made] = record(["São Paulo?"], answering([]), path, DAY)
    assert (made.question, made.recorded_on, made.steps) == ("São Paulo?", DAY, ["plan", "write"])
    assert made.answer.question == "São Paulo?"
    assert record(["São Paulo?"], None, path, DAY) == [made]


def test_a_second_run_asks_only_what_is_missing(tmp_path):
    asked, path = [], tmp_path / "demo.jsonl"
    record(["a", "b"], answering(asked), path, DAY)
    made = record(["b", "c"], answering(asked), path, date(2026, 12, 28))
    assert asked == ["a", "b", "c"]
    assert [(m.question, m.recorded_on.day) for m in made] == [("b", 27), ("c", 28)]


def test_a_limit_stops_and_keeps_what_was_saved(tmp_path):
    asked, path = [], tmp_path / "demo.jsonl"
    with pytest.raises(LimitReached):
        record(["a", "b", "c"], answering(asked, stop_at="b"), path, DAY)
    assert asked == ["a"]
    record(["a", "b", "c"], answering(asked), path, DAY)
    assert asked == ["a", "b", "c"]


def test_the_demo_questions_are_12_different_ones():
    def load(name):
        return yaml.safe_load((PROJECT_ROOT / "evals" / name).read_text(encoding="utf-8"))

    questions = load("demo_questions.yaml")
    assert len(questions) == len(set(questions)) == 12
    known = {q["question"] for f in ("dev_questions.yaml", "hard_questions.yaml") for q in load(f)}
    assert set(questions[1:]) <= known  # their right answers were checked by hand
