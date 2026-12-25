from datetime import date

import pytest
from test_baseline_eval import question, reply

from travel_agent.evals.baseline_eval import RunRow
from travel_agent.evals.compare import blank_decline, comparison_report, official_cited

SITES = {"Japan": {"sights": ["himejicastle.jp"]}, "India": {"entry": ["mha.gov.in"]}}
MADE_ON = date(2026, 12, 17)


def web_reply(url, text="It costs ¥500 [1].", citations=(1,), site=None, trace=None):
    answer = reply(text, citations)
    page = answer.evidence[0].model_copy(update={"kind": "web", "source_url": url, "site": site})
    return answer.model_copy(update={"evidence": [page], "trace": trace})


def test_official_is_judged_by_the_sites_file_for_both_systems():
    assert official_cited(web_reply("https://www.himejicastle.jp/en/"), SITES)
    # The agent's own label does not count, only the address.
    assert not official_cited(web_reply("https://blog.example/", site="official"), SITES)
    assert not official_cited(web_reply("https://himejicastle.jp.example/"), SITES)
    assert not official_cited(web_reply("https://himejicastle.jp/", "¥500", citations=()), SITES)
    assert not official_cited(web_reply("https://himejicastle.jp/", "¥500 [2]", (2,)), SITES)
    guide = reply()
    guide.evidence[0].source_url = "https://himejicastle.jp/"
    assert not official_cited(guide, SITES)


def test_a_calculation_shows_the_official_page_behind_it():
    answer = web_reply("https://himejicastle.jp/", "Two cost ¥1,000 [2].", (2,))
    total = answer.evidence[0].model_copy(
        update={"kind": "calculation", "source_url": "", "inputs": [1]}
    )
    answer.evidence.append(total)
    assert official_cited(answer, SITES)


def test_a_blank_decline_is_counted_separately():
    assert blank_decline(reply("  ", citations=(), declined=True))
    assert not blank_decline(reply("No data.", citations=(), declined=True))
    assert not blank_decline(reply())
    asked = [question("d1", kind="decline", must_include=[])]
    blank = [RunRow(id="d1", answer=reply("", citations=(), declined=True))]
    said = [RunRow(id="d1", answer=reply("No data.", citations=(), declined=True))]
    text = comparison_report(asked, [], {"A 1": blank, "B 1": said}, SITES, MADE_ON)
    assert "| Right to decline or correct | 1 of 1 | 1 of 1 |" in text
    assert "| Declined with no reason given | 1 | 0 |" in text


def test_the_report_shows_both_runs_and_never_only_the_better_one():
    dev = [question("q1", kind="current"), question("m1", kind="multi")]
    hard = [question("h1", kind="multi")]
    good = [RunRow(id=i, answer=web_reply("https://himejicastle.jp/")) for i in ("q1", "m1", "h1")]
    bad = [
        RunRow(id="q1", answer=reply("It costs ¥700.", citations=())),
        RunRow(id="m1", answer=None, error="bad twice"),
        RunRow(id="h1", answer=reply()),
    ]
    runs = {"Agent 1": good, "Agent 2": bad, "Baseline 1": bad, "Baseline 2": good}
    text = comparison_report(dev, hard, runs, SITES, MADE_ON)
    assert "| Measure | Agent 1 | Agent 2 | Baseline 1 | Baseline 2 |" in text
    assert "| Current facts: all expected facts | 1 of 1 | 0 of 1 | 0 of 1 | 1 of 1 |" in text
    assert "| Multi-source: all expected facts | 1 of 1 | 0 of 1 | 0 of 1 | 1 of 1 |" in text
    assert "| Hard questions: all expected facts | 1 of 1 | 1 of 1 | 1 of 1 | 1 of 1 |" in text
    assert (
        "| Current facts that cite an official site | 1 of 1 | 0 of 1 | 0 of 1 | 1 of 1 |" in text
    )
    assert "| Answers with no citation | 0 | 1 | 1 | 0 |" in text
    assert "| No usable answer | 0 | 1 | 1 | 0 |" in text
    assert "### m1" in text and "Agent 2: No usable answer: bad twice" in text
    with pytest.raises(ValueError, match="Agent 2"):
        comparison_report(dev, hard, runs | {"Agent 2": bad[:2]}, SITES, MADE_ON)


def test_the_final_report_says_that_nothing_was_tuned_and_shows_the_tries():
    asked = [question("f1"), question("f2")]
    rows = [RunRow(id="f1", answer=reply(), tries=3), RunRow(id="f2", answer=reply())]
    text = comparison_report(asked, [], {"Agent": rows}, SITES, MADE_ON, final=True)
    assert text.startswith("# Phase 7: agent and baseline scores on the 80 final questions")
    assert "Nothing was tuned on these questions." in text
    assert "used to tune" not in text and "Hard questions" not in text
    assert "| Tries for each question | 2.0 |" in text


def test_the_report_gives_the_cost_of_both_systems():
    trace = {"ai_calls": 4, "web_searches": 0, "stopped_early": "the limit of 4 AI calls"}
    agent = [RunRow(id="q1", answer=web_reply("https://x", trace=trace))]
    plain = [RunRow(id="q1", answer=reply())]
    text = comparison_report([question("q1")], [], {"A 1": agent, "B 1": plain}, SITES, MADE_ON)
    assert "| AI calls for each question | 4.0 | 1.0 |" in text
    assert "| Web searches for each question | 0.0 | 1.0 |" in text
    assert "| Stopped early by a limit | 1 | 0 |" in text


def test_the_test_questions_report_names_them_and_skips_an_empty_decline_count():
    runs = {"Agent 1": [RunRow(id="t1", answer=reply())]}
    text = comparison_report([], [question("t1", kind="multi")], runs, SITES, MADE_ON, test=True)
    assert text.startswith("# Phase 3b: agent and baseline scores on the new test questions")
    assert "| New test questions: all expected facts |" in text
    assert "Right to decline or correct" not in text and "Hard questions" not in text
    assert "cite an official site" not in text
    assert "The new test questions were not." in text
