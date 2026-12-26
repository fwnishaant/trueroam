import json
from datetime import date

import pytest
import yaml
from test_api import answer_to, written

from travel_agent.agent.budget import LimitReached
from travel_agent.config import PROJECT_ROOT
from travel_agent.demo import Recorded, export, record
from travel_agent.retrieval.lookup import Evidence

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


PAGE = Evidence(kind="web", title="Fees", text="Copied text.", source_url="https://x.org",
                as_of=None, fetched=DAY)  # fmt: skip


def exported(tmp_path, places=("Kyoto",), message="None.", secrets=()):
    answer = answer_to("a").model_copy(update={"evidence": {1: PAGE}, "message": message})
    row = Recorded(question="a", recorded_on=DAY, steps=["plan"], answer=answer)
    guides = [written(p).model_copy(update={"evidence": {1: PAGE}}) for p in places]
    (tmp_path / "r.md").write_text("# Scores\n", encoding="utf-8")
    export([row], guides, tmp_path, ["r.md"], tmp_path / "demo", list(secrets))
    return tmp_path / "demo"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_source_text_is_left_out_and_the_rest_is_kept(tmp_path):
    out = exported(tmp_path)
    [row] = read(out / "answers.json")
    assert (row["question"], row["recorded_on"], row["steps"]) == ("a", "2026-12-27", ["plan"])
    for shown in (row["answer"], read(out / "guides" / "0.json")):
        page = shown["evidence"]["1"]
        assert page["text"] == ""
        assert (page["title"], page["source_url"]) == ("Fees", "https://x.org")
        assert page["fetched"] == "2026-12-27"
    assert read(out / "results.json") == {"reports": [{"name": "r.md", "markdown": "# Scores\n"}]}
    assert not any("Copied" in f.read_text(encoding="utf-8") for f in out.rglob("*.json"))


def test_a_title_with_a_slash_or_an_accent_gets_a_plain_file_name(tmp_path):
    out = exported(tmp_path, ["São Paulo", "Singapore/Chinatown"])
    places = read(out / "places.json")
    assert [p["title"] for p in places] == ["Singapore/Chinatown", "São Paulo"]
    for place in places:
        assert read(out / "guides" / f"{place['file']}.json")["place"] == place["title"]


@pytest.mark.parametrize(
    "found",
    [
        "key-123",
        "me@home.org",
        "someone@gmail.com",
        r"D:\data",
        r"d:\data",
        "D:/data",
        r"C:\Users\me",
        "c:/users/me",
        "/d/Projects/x",
    ],
)
def test_no_secret_or_laptop_path_is_exported(tmp_path, found):
    out = exported(tmp_path)
    before = (out / "answers.json").read_bytes()
    with pytest.raises(ValueError) as error:
        exported(tmp_path, message=f"See {found}.", secrets=["key-123", "me@home.org"])
    assert "key-123" not in str(error.value)
    assert (out / "answers.json").read_bytes() == before


def test_an_old_guide_file_is_removed_on_the_next_export(tmp_path):
    exported(tmp_path, ["Kyoto", "Nara"])
    out = exported(tmp_path, ["Kyoto"])
    assert [f.name for f in (out / "guides").iterdir()] == ["0.json"]


def test_the_demo_questions_are_12_different_ones():
    def load(name):
        return yaml.safe_load((PROJECT_ROOT / "evals" / name).read_text(encoding="utf-8"))

    questions = load("demo_questions.yaml")
    assert len(questions) == len(set(questions)) == 12
    known = {q["question"] for f in ("dev_questions.yaml", "hard_questions.yaml") for q in load(f)}
    assert set(questions[1:]) <= known  # their right answers were checked by hand
