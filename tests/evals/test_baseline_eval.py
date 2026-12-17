import json
from datetime import date

import pytest

from travel_agent.baseline import BaselineAnswer, BaselineReply
from travel_agent.evals.baseline_eval import (
    RunDamaged,
    RunRow,
    SettingsChanged,
    baseline_report,
    load_run,
    run,
    score,
    settings_id,
)
from travel_agent.evals.questions import Question
from travel_agent.providers.llm import BadReply, QuotaExceeded, Unavailable
from travel_agent.retrieval.lookup import Evidence


def question(id="q1", kind="single", **changes):
    values = {"must_include": [["500"]], "checked_on": date(2026, 12, 16)} | changes
    return Question(id=id, kind=kind, question=f"Question {id}?", **values)


def reply(text="It costs ¥500 [1].", citations=(1,), declined=False, evidence=("¥500",), **more):
    return BaselineAnswer(
        question="Question q1?",
        reply=BaselineReply(answer=text, citations=list(citations), declined=declined),
        evidence=[
            Evidence(kind="guide", title="t", text=t, source_url="https://x", as_of=None)
            for t in evidence
        ],
        web_failed=more.get("web_failed", False),
        model="m",
        tokens=1,
        latency_ms=1,
    )


class Replies:
    """Gives each prepared reply in turn. Errors are raised."""

    def __init__(self, *items):
        self.items, self.asked, self.sleeps = list(items), [], []

    def __call__(self, text):
        self.asked.append(text)
        item = self.items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


TWO = [question("q1"), question("q2")]


def go(replies, path, questions=TWO, settings="s1"):
    return run(questions, replies, path, settings, sleep=replies.sleeps.append)


def test_finished_answers_are_not_asked_again(tmp_path):
    path = tmp_path / "runs" / "r.jsonl"
    assert go(Replies(reply(), reply()), path)
    again = Replies()
    assert go(again, path)
    assert again.asked == []
    assert [r.id for r in load_run(path)] == ["q1", "q2"]


def test_503_waits_20_then_60_seconds_then_pauses(tmp_path):
    path = tmp_path / "r.jsonl"
    busy = Replies(reply(), *[Unavailable("busy")] * 3)
    assert not go(busy, path)
    assert busy.sleeps == [20, 60]
    assert [r.id for r in load_run(path)] == ["q1"]
    later = Replies(Unavailable("busy"), reply())
    assert go(later, path)
    assert later.asked == ["Question q2?"] * 2
    assert load_run(path)[1].tries == 2


def test_used_up_quota_pauses_at_once(tmp_path):
    out = Replies(QuotaExceeded("gemini"))
    assert not go(out, tmp_path / "r.jsonl")
    assert out.sleeps == []


def test_failed_web_search_is_tried_again_not_scored(tmp_path):
    path = tmp_path / "r.jsonl"
    assert go(Replies(reply(web_failed=True), reply(), reply()), path)
    assert [r.answer.web_failed for r in load_run(path)] == [False, False]


def test_unusable_reply_is_saved_as_a_failure(tmp_path):
    path = tmp_path / "r.jsonl"
    assert go(Replies(BadReply("bad twice"), reply()), path)
    first = load_run(path)[0]
    assert first.answer is None and first.error == "bad twice"


def test_resume_with_other_settings_is_refused(tmp_path):
    path = tmp_path / "r.jsonl"
    go(Replies(reply(), reply()), path)
    with pytest.raises(SettingsChanged):
        go(Replies(), path, settings="s2")


def test_half_written_last_line_is_asked_again(tmp_path):
    path = tmp_path / "r.jsonl"
    go(Replies(reply(), reply()), path)
    text = path.read_text(encoding="utf-8")
    path.write_text(text[:-40], encoding="utf-8")
    again = Replies(reply())
    assert go(again, path)
    assert again.asked == ["Question q2?"]
    assert all(json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())


def test_numbers_ignore_commas_but_not_digits():
    asked = question(must_include=[["1600"]])
    assert score(asked, reply("¥1,600 [1]", evidence=["¥1600"])).facts_found == 1
    assert score(asked, reply("¥11600 [1]")).facts_found == 0
    assert score(asked, reply("¥1600.5 [1]")).facts_found == 0
    assert score(question(must_include=[["600"]]), reply("¥1,600 [1]")).facts_found == 0
    assert score(question(must_include=[["793"]]), reply("793.0 mm [1]")).facts_found == 1


def test_words_match_in_any_case_from_their_start():
    asked = question(must_include=[["flight", "plane"], ["3 hours"]])
    assert score(asked, reply("Only Flights. 13 hours")).facts_found == 1


def test_numbers_must_be_in_the_cited_evidence():
    evidence = ["¥500", "¥900"]
    ok = score(question(), reply("¥500 [1]", evidence=evidence))
    assert (ok.numbers_total, ok.numbers_not_in_citations) == (1, [])
    wrong = score(question(), reply("¥900 [1]", evidence=evidence))
    assert wrong.numbers_not_in_citations == ["900"]


def test_citation_marks_and_question_numbers_are_not_counted():
    asked = question().model_copy(update={"question": "From 2016 to 2025?"})
    result = score(asked, reply("In 2016 to 2025 it was ¥500 [1][1, 1]."))
    assert result.numbers_total == 1


def test_number_at_a_sentence_end_and_times():
    result = score(question(), reply("It is 500. Open 09:00. [1]", evidence=["500, 9:00"]))
    assert result.numbers_not_in_citations == []


def test_unknown_citation_is_reported():
    assert score(question(), reply("¥500 [1][7]", citations=[9])).bad_citations == [7, 9]


def test_declining_is_right_only_when_it_should():
    should = question(kind="decline", must_include=[["inland"]])
    assert score(should, reply("No data.", declined=True)).decline_correct
    assert score(should, reply("Chiang Mai is inland.")).decline_correct
    assert not score(should, reply("Go to Sunny Beach.")).decline_correct
    assert not score(question(), reply("No data.", declined=True)).decline_correct
    assert score(question(), reply()).decline_correct


def test_report_counts_failed_replies_and_shows_every_problem():
    questions = [
        question("q1"),
        question("q2"),
        question("q3"),
        question("d1", kind="decline", must_include=[]),
    ]
    rows = [
        RunRow(id="q1", answer=reply()),
        RunRow(id="q2", answer=reply("It costs ¥700 [1].")),
        RunRow(id="q3", answer=None, error="bad twice"),
        RunRow(id="d1", answer=reply("Sure, ¥500 [1].")),
    ]
    text = baseline_report(questions, rows, date(2026, 12, 16))
    assert "| Single-source | 3 | 1 of 3 | 1 of 3 | 2 of 3 |" in text
    assert "### q2" in text and "missing: 500" in text and "700" in text
    assert "### q3" in text and "bad twice" in text
    assert "### d1" in text and "should have declined" in text
    assert "### q1" not in text


@pytest.mark.parametrize("character", ["\u2028", "\u0085", "\x0c"])
def test_unusual_line_characters_do_not_split_a_saved_answer(tmp_path, character):
    path = tmp_path / "r.jsonl"
    assert go(Replies(reply(evidence=[f"a{character}b"]), reply()), path)
    assert [r.id for r in load_run(path)] == ["q1", "q2"]
    assert go(Replies(), path)


def test_a_damaged_run_is_refused_and_left_alone(tmp_path):
    path = tmp_path / "r.jsonl"
    go(Replies(reply(), reply()), path)
    header, first, second = path.read_text(encoding="utf-8").splitlines()
    for damaged in ([header, first[:-40], second], [header[:-5], first, second]):
        text = "\n".join(damaged) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
        with pytest.raises(RunDamaged):
            go(Replies(), path)
        assert path.read_text(encoding="utf-8") == text


def test_report_separates_partly_right_answers_and_unsupported_numbers():
    asked = [question("m1", kind="multi", must_include=[["500"], ["900"]])]
    text = baseline_report(asked, [RunRow(id="m1", answer=reply("¥500, ¥700 [1]"))], date.today())
    assert "| Multi-source | 1 | 0 of 1 | 1 of 2 | 1 of 1 | 1 of 2 |" in text


def test_report_counts_answers_without_citation_marks():
    rows = [RunRow(id="q1", answer=reply()), RunRow(id="q2", answer=reply("It costs ¥500."))]
    assert "no citation mark in the text: 1" in baseline_report(TWO, rows, date.today())


def test_settings_id_changes_with_anything_that_changes_answers(monkeypatch):
    from travel_agent import baseline

    def made(questions=TWO, model="m", index="i", facts=("f",)):
        return settings_id(questions, model, index, list(facts))

    ids = [
        made(),
        made(questions=[question("q1")]),
        made(model="m2"),
        made(index="i2"),
        made(facts=("g",)),
    ]
    for name, value in (("SYSTEM", "x"), ("VERSION", 99)):
        monkeypatch.setattr(baseline, name, value)
        ids.append(made())
    agent = [settings_id(TWO, "m", "i", ["f"], code) for code in (["a"], ["b"])]
    assert len({*ids, *agent}) == len(ids) + 2
    assert made() == made()
