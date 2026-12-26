import json

import pytest
from conftest import make_guide
from typer.testing import CliRunner

from travel_agent import cli as cli_module
from travel_agent.config import Settings
from travel_agent.models import CountryFact, Listing, Section
from travel_agent.providers.llm import BadReply, LLMReply, Unavailable
from travel_agent.store import Store


class Named:
    """A client that only knows its model's name."""

    def __init__(self, model):
        self.model = model


@pytest.fixture
def cli(tmp_path, monkeypatch):
    settings = Settings(data_dir=tmp_path, _env_file=None)
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    with Store(settings.db_path) as store:
        store.replace_guides("Japan", [make_guide()])
        store.record_run("climate_unavailable", "", {"Kyoto": "no coordinates"})
    return lambda *args: CliRunner().invoke(cli_module.app, list(args))


def test_show_unknown_place_suggests_matches(cli):
    result = cli("show", "Kyotto")
    assert result.exit_code == 1 and "Kyoto" in result.output


def test_show_prints_gaps_and_sources(cli):
    out = cli("show", "kyoto").output
    assert "oldid=" in out
    assert "Climate: Not available" in out
    assert "Missing sections" in out and "Eat" in out


def test_show_flags_undated_prices(cli):
    assert "¥500 (listing last edited 2024-05-01)" in cli("show", "Kyoto").output


def test_unknown_country_is_refused(cli):
    result = cli("ingest", "climate", "--country", "Atlantis")
    assert result.exit_code == 1 and "Atlantis" in result.output


def test_show_finds_old_names_and_prints_directions(cli, tmp_path):
    museum = Listing(
        kind="see", name="Museum", section_path="See", price="¥1", other_name="博物館",
        directions="Bus 5 from the station",
    )  # fmt: skip
    with Store(tmp_path / "travel.sqlite") as store:
        store.replace_guides("Japan", [make_guide(other_titles=["Heian"], listings=[museum])])
    out = cli("show", "Heian").output
    assert "Kyoto, Japan" in out and "博物館" in out and "Bus 5 from the station" in out


def test_show_and_report_agree_on_a_city_with_districts(cli, tmp_path):
    def sections(*names):
        return [
            Section(heading=n, path=n, position=i, text="word " * 400) for i, n in enumerate(names)
        ]

    city = make_guide(sections=sections("Understand", "Get in", "Get around", "See", "Do", "Buy"))
    gion = make_guide("Kyoto/Gion", 2, sections=sections("Eat", "Drink", "Sleep"))
    with Store(tmp_path / "travel.sqlite") as store:
        store.replace_guides("Japan", [city, gion])
    assert "good coverage" in cli("show", "Kyoto").output


def test_search_without_an_index_says_what_to_run(cli):
    result = cli("search", "temples")
    assert result.exit_code == 1 and "tra index" in result.output


def test_search_rejects_an_unknown_mode(cli):
    result = cli("search", "temples", "--mode", "magic")
    assert result.exit_code == 2


def test_a_paused_baseline_run_refuses_changed_settings(cli, monkeypatch):
    from types import SimpleNamespace

    from travel_agent import baseline
    from travel_agent.providers.llm import QuotaExceeded

    def paused(*args, **kwargs):
        raise QuotaExceeded("used up")

    info = SimpleNamespace(model_dump_json=lambda: "index")
    parts = {"client": SimpleNamespace(model="m"), "index": SimpleNamespace(info=info)}
    monkeypatch.setattr(cli_module, "baseline_parts", lambda store: parts)
    monkeypatch.setattr(cli_module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(baseline, "answer", paused)
    question = SimpleNamespace(id="q", question="Where?")
    monkeypatch.setattr(cli_module, "checked_questions", lambda store: [question])
    assert "Run the same command later" in cli("eval-baseline").output
    parts["client"].model = "other"
    result = cli("eval-baseline")
    assert result.exit_code == 1 and "Run the same command later" not in result.output


def test_ask_prints_labels_dates_and_the_not_checked_notice(cli, monkeypatch):
    from datetime import date

    from travel_agent.agent import graph
    from travel_agent.retrieval.lookup import Evidence

    page = Evidence(
        kind="web", title="Fees", text="¥500", source_url="https://t.example", as_of=None,
        fetched=date(2026, 12, 17), site="listed", dates_in_text=["8 Nov 2023"],
    )  # fmt: skip
    unused = page.model_copy(update={"title": "Blog", "site": "other"})
    answer = graph.AgentAnswer(
        question="q", not_found=["the hours"], declined=False, message="",
        claims=[{"text": "It costs ¥500.", "evidence_ids": [1], "topic": "price"}],
        evidence={1: page, 2: unused}, model="m", web_failed=False,
        warnings=["The backup model was used."],
        trace=graph.Trace(
            plan={"kind": "simple", "steps": [{"question": "Kinkaku-ji fee", "source": "web"}]},
            notes=["Web search: fee"], rejected=[{"evidence_id": 2, "reason": "a blog"}],
            removed=[], ai_calls=3, tokens=1234, web_searches=1, seconds=4.2,
        ),
    )  # fmt: skip
    monkeypatch.setattr(cli_module, "agent_parts", lambda store: None)
    monkeypatch.setattr(graph, "ask", lambda question, parts: answer)
    out = cli("ask", "How much?").output
    assert "It costs ¥500. [1]" in out and "Not found: the hours" in out
    assert "listed site" in out and "8 Nov 2023" in out and "https://t.example" in out
    assert "Claims have not been checked yet" not in out and "The backup model was used." in out
    assert "3 AI calls" in out and "1,234 tokens" in out
    assert "Blog" not in out and "Kinkaku-ji fee" not in out
    out = cli("ask", "How much?", "--trace").output
    assert "Kinkaku-ji fee" in out and "Web search: fee" in out and "a blog" in out


def test_the_agent_run_pauses_without_the_backup_model(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from travel_agent.providers.llm import Unavailable

    used = []

    class Busy:
        def __init__(self, key, model):
            self.model = model

        def generate(self, *args, **kwargs):
            used.append(self.model)
            raise Unavailable("busy")

    settings = Settings(
        data_dir=tmp_path, _env_file=None, gemini_api_key="fake", tavily_api_key="fake",
        groq_api_key="fake",
    )  # fmt: skip
    with Store(settings.db_path) as store:
        store.replace_guides("Japan", [make_guide()])
    index = SimpleNamespace(info=SimpleNamespace(model_dump_json=lambda: "index"))
    question = SimpleNamespace(id="q", question="Where?")
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "open_index", lambda store: index)
    monkeypatch.setattr(cli_module, "GeminiClient", Busy)
    monkeypatch.setattr(cli_module, "checked_questions", lambda store, *f: [] if f else [question])
    monkeypatch.setattr(cli_module.time, "sleep", lambda seconds: None)
    result = CliRunner().invoke(
        cli_module.app, ["eval-agent", "--name", "t"], catch_exceptions=False
    )
    assert result.exit_code == 1 and "Run the same command later" in result.output
    assert used and set(used) == {"gemini-3.5-flash-lite"}
    saved = (settings.runs_dir / "agent-t.jsonl").read_text(encoding="utf-8")
    assert len(saved.splitlines()) == 1  # only the settings
    assert cli_module.agent_parts(None).backup.model == "gemini-3.8-flash"


def test_eval_agent_refuses_an_unknown_system(cli):
    assert cli("eval-agent", "--name", "t", "--system", "other").exit_code == 2


@pytest.mark.parametrize(
    ("option", "file"),
    [("--test", "TEST_FILE"), ("--countries", "COUNTRY_FILE"), ("--final", "FINAL_FILE")],
)
def test_a_set_of_questions_runs_alone(tmp_path, monkeypatch, option, file):
    settings = Settings(data_dir=tmp_path, _env_file=None, gemini_api_key="fake")
    asked = []

    def checked(store, *files):
        asked.append(files)
        raise SystemExit(0)  # stop before anything is answered

    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "checked_questions", checked)
    CliRunner().invoke(cli_module.app, ["eval-agent", "--name", "test-1", option])
    assert asked == [(getattr(cli_module, file),)]


def test_the_final_report_waits_for_both_systems(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from travel_agent.evals import baseline_eval, compare

    settings = Settings(data_dir=tmp_path / "data", _env_file=None)
    settings.runs_dir.mkdir(parents=True)
    index = SimpleNamespace(info=SimpleNamespace(model_dump_json=lambda: ""))
    client = SimpleNamespace(model="writer")
    made = []

    def finished_run(questions, answer_one, path, used, sleep):
        path.write_text("done", encoding="utf-8")
        return True

    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(cli_module, "checked_questions", lambda store, *files: [])
    monkeypatch.setattr(
        cli_module, "baseline_parts", lambda store: {"index": index, "client": client}
    )
    monkeypatch.setattr(baseline_eval, "run", finished_run)
    monkeypatch.setattr(
        compare, "comparison_report", lambda *a, **k: made.append((list(a[2]), k["final"])) or "x"
    )
    monkeypatch.setattr(baseline_eval, "load_run", lambda path: [] if path.exists() else [1])
    command = ["eval-agent", "--name", "final", "--final", "--system", "baseline"]
    CliRunner().invoke(cli_module.app, command, catch_exceptions=False)
    assert not (tmp_path / "phase-7-scores.md").exists()
    (settings.runs_dir / "agent-final.jsonl").write_text("done", encoding="utf-8")
    CliRunner().invoke(cli_module.app, command, catch_exceptions=False)
    assert (tmp_path / "phase-7-scores.md").exists()
    assert made == [(["Baseline final"], True), (["Agent final", "Baseline final"], True)]


def test_sample_claims_waits_for_the_whole_final_run(tmp_path, monkeypatch):
    settings = Settings(data_dir=tmp_path, _env_file=None)
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "REPORTS_DIR", tmp_path)
    result = CliRunner().invoke(cli_module.app, ["sample-claims"], catch_exceptions=False)
    assert result.exit_code == 1 and "0 of 80" in result.output
    assert not (tmp_path / "phase-7-claims.md").exists()


def test_a_new_claim_sheet_never_replaces_the_owners_marks(tmp_path, monkeypatch):
    monkeypatch.setattr(cli_module, "REPORTS_DIR", tmp_path)
    sheet = tmp_path / "phase-7-claims.md"
    sheet.write_text("**Your mark (yes or no):** yes\n", encoding="utf-8")
    result = CliRunner().invoke(cli_module.app, ["sample-claims"], catch_exceptions=False)
    assert result.exit_code == 1 and "marks" in result.output
    assert "yes" in sheet.read_text(encoding="utf-8")


def judged(tmp_path, monkeypatch, marks, labels_of):
    """Runs `judge-claims` on two marked claims and one unmarked, with fake judges."""
    from travel_agent.evals import checkers

    page = {"kind": "guide", "title": "Nice", "text": "¥1", "source_url": "g", "as_of": None}
    claims = [{"id": f"guide-{n}", "about": "Nice", "claim": f"Claim {n}.", "evidence": [page]}
              for n in (1, 2, 3)]  # fmt: skip
    (tmp_path / "claims.yaml").write_text(json.dumps(claims), encoding="utf-8")
    sheet = "".join(f"**Your mark (yes or no):** {mark}\n\n" for mark in marks)
    (tmp_path / "phase-7-claims.md").write_text(sheet, encoding="utf-8")
    settings = Settings(data_dir=tmp_path, _env_file=None, gemini_api_key="k", groq_api_key="k")
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(cli_module, "SAMPLED_FILE", tmp_path / "claims.yaml")
    monkeypatch.setattr(cli_module, "MARKS_NEEDED", 2)
    asked = []

    def fake(cases, client):
        asked.append((client.model, [c.claim for c in cases]))
        labels = [labels_of(c.claim) for c in cases]
        return {"labels": labels, "reasons": [""] * len(cases)}

    monkeypatch.setattr(checkers, "run_checker", fake)
    result = CliRunner().invoke(cli_module.app, ["judge-claims"], catch_exceptions=False)
    return result, asked, tmp_path / "phase-7-judge.md"


def test_the_judges_need_enough_marks_of_the_owner(tmp_path, monkeypatch):
    result, asked, report = judged(tmp_path, monkeypatch, ["yes", "", ""], lambda c: "supported")
    assert result.exit_code == 1 and "1 of 2" in result.output
    assert not asked and not report.exists()


def test_an_unclear_mark_stops_the_judges(tmp_path, monkeypatch):
    marks = ["yes", "yes", "maybe"]
    result, asked, report = judged(tmp_path, monkeypatch, marks, lambda c: "supported")
    assert result.exit_code == 1 and "Claim 3" in result.output
    assert not asked and not report.exists()


def test_the_judges_mark_the_rest_only_after_they_agree_with_the_owner(tmp_path, monkeypatch):
    marks = ["yes", "yes", ""]
    result, asked, report = judged(tmp_path, monkeypatch, marks, lambda c: "supported")
    assert result.exit_code == 0 and report.exists()
    assert [claims for _, claims in asked] == [["Claim 1.", "Claim 2."]] * 2 + [["Claim 3."]] * 2
    assert len({model for model, _ in asked}) == 2


def test_judges_that_disagree_with_the_owner_never_mark_the_rest(tmp_path, monkeypatch):
    result, asked, report = judged(
        tmp_path, monkeypatch, ["yes", "yes", ""], lambda c: "unverified"
    )
    assert result.exit_code == 1 and "Claim 1." in result.output
    assert len(asked) == 2 and not report.exists()


def test_the_agent_checks_claims_with_groq_and_needs_its_key(tmp_path, monkeypatch):
    keys = {"gemini_api_key": "fake", "tavily_api_key": "fake"}
    settings = Settings(data_dir=tmp_path, _env_file=None, **keys)
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "open_index", lambda store: None)
    with pytest.raises(cli_module.typer.Exit):
        cli_module.agent_parts(None)
    settings = Settings(data_dir=tmp_path, _env_file=None, groq_api_key="fake", **keys)
    parts = cli_module.agent_parts(None)
    assert (parts.checker.model, parts.checker_backup.model) == (
        cli_module.CHECKER,
        cli_module.CHECKER_BACKUP,
    )
    assert cli_module.agent_parts(None, scored=True).checker_backup is None


def test_cloudflare_shares_the_checking_when_its_keys_are_set(tmp_path, monkeypatch):
    keys = dict.fromkeys(("gemini_api_key", "tavily_api_key", "groq_api_key"), "fake")
    both = {**keys, "cloudflare_account_id": "fake", "cloudflare_api_token": "fake"}
    monkeypatch.setattr(cli_module, "open_index", lambda store: None)
    used = []
    for given in (keys, {**keys, "cloudflare_account_id": "fake"}, both):
        settings = Settings(data_dir=tmp_path, _env_file=None, **given)
        monkeypatch.setattr(cli_module, "get_settings", lambda settings=settings: settings)
        parts = cli_module.agent_parts(None, scored=True)
        # The services are part of a run's settings, so a paused run keeps the ones it has.
        used.append((parts.checker.provider, cli_module.agent_code(parts)[-1]))
        assert cli_module.guide_clients(cli_module.CHECKER)[1].provider == parts.checker.provider
    model = cli_module.CHECKER
    assert used == [
        ("groq", f"checker groq {model}"),
        ("groq", f"checker groq {model}"),
        ("groq+cloudflare", f"checker groq+cloudflare {model}"),
    ]
    assert cli_module.guide_clients(cli_module.CHECKER_BACKUP)[1].provider == "groq"


def test_compare_checkers_runs_every_model_on_the_cases(tmp_path, monkeypatch):
    from travel_agent.agent.check import Verdicts

    class Fake:
        def __init__(self, key, model):
            self.model = model

        def generate(self, prompt, *, system="", schema=None):
            claims = prompt.split("Claims:\n")[1].splitlines()
            parsed = Verdicts(verdicts=[{"claim": int(line.split(".")[0]), "label": "supported",
                                         "reason": "ok"} for line in claims])  # fmt: skip
            return LLMReply(text="x", parsed=parsed, provider="groq", model=self.model,
                            input_tokens=10, output_tokens=1, latency_ms=1)  # fmt: skip

    settings = Settings(data_dir=tmp_path, _env_file=None, groq_api_key="fake")
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "GroqClient", Fake)
    monkeypatch.setattr(cli_module, "REPORTS_DIR", tmp_path)
    args = ["compare-checkers", "--model", "a", "--model", "b"]
    result = CliRunner().invoke(cli_module.app, args, catch_exceptions=False)
    report = (tmp_path / "phase-4-checkers.md").read_text(encoding="utf-8")
    assert result.exit_code == 0 and "| a | 16 of 16 |" in report and "| b | 16 of 16 |" in report


STEP = {"question": "fee", "source": "guide"}


def checked_answer(**changes):
    from travel_agent.agent import graph
    from travel_agent.retrieval.lookup import Evidence

    page = Evidence(kind="guide", title="Kyoto", text="¥500", source_url="https://g", as_of=None)
    claims = [{"text": "It costs ¥500.", "evidence_ids": [1], "topic": "price",
               "label": "disputed", "other_ids": [2]}]  # fmt: skip
    unverified = [{"claim": {"text": "It opens at 9.", "evidence_ids": [1], "topic": "hours"},
                   "reason": "The page gives no hours."}]  # fmt: skip
    fields = dict(
        question="q", not_found=[], declined=False, message="", claims=claims,
        evidence={1: page, 2: page.model_copy(update={"text": "¥600"})}, model="m",
        checker="groq-model", web_failed=False, unverified=unverified,
        trace=graph.Trace(plan={"kind": "simple", "steps": [STEP]}, notes=[], rejected=[],
                          removed=unverified,
                          ai_calls=4, tokens=10, web_searches=0, seconds=1.0),
    )  # fmt: skip
    return graph.AgentAnswer(**(fields | changes))


def ask_output(cli, monkeypatch, answer):
    from travel_agent.agent import graph

    monkeypatch.setattr(cli_module, "agent_parts", lambda store: None)
    monkeypatch.setattr(graph, "ask", lambda question, parts: answer)
    return cli("ask", "How much?").output


def test_ask_shows_couldnt_verify_and_the_reason(cli, monkeypatch):
    out = ask_output(cli, monkeypatch, checked_answer())
    assert "Couldn't verify:\n  - It opens at 9. (The page gives no hours.)" in out
    assert "m, checked by groq-model, 4 AI calls" in out


def test_a_disputed_claim_shows_both_sides(cli, monkeypatch):
    out = ask_output(cli, monkeypatch, checked_answer())
    assert "- It costs ¥500. [1]\n  Disputed: [2] gives another value." in out


def test_ask_says_where_the_question_is_sent(cli, monkeypatch):
    out = ask_output(cli, monkeypatch, checked_answer())
    assert out.splitlines()[0] == (
        "Your question and the sources found are sent to "
        "Google Gemini, Groq, Cloudflare and Tavily."
    )


def test_the_scored_answer_leaves_out_unverified_claims():
    text = checked_answer().as_baseline().reply.answer
    assert "It costs ¥500." in text and "It opens at 9." not in text


def test_eval_attacks_runs_every_case_and_writes_the_report(tmp_path, monkeypatch):
    from travel_agent.evals import attacks

    seen = []

    def fake(attack, parts):
        seen.append(attack.id)
        return attacks.AttackResult(id=attack.id, seen=True, passed=True, answer="ok", reason="ok")

    settings = Settings(data_dir=tmp_path, _env_file=None)
    with Store(settings.db_path) as store:
        store.replace_guides("Japan", [make_guide()])
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    monkeypatch.setattr(cli_module, "agent_parts", lambda store, scored=False: None)
    monkeypatch.setattr(attacks, "run_attack", fake)
    monkeypatch.setattr(cli_module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(cli_module, "REPORTS_DIR", tmp_path)
    result = CliRunner().invoke(cli_module.app, ["eval-attacks"], catch_exceptions=False)
    assert result.exit_code == 0 and len(seen) == 8
    assert "Passed 8 of 8" in (tmp_path / "phase-4-attacks.md").read_text(encoding="utf-8")


def test_a_scored_agent_run_depends_on_the_checker_and_the_number_rule():
    from types import SimpleNamespace

    from travel_agent import numbers

    code = cli_module.agent_code(
        SimpleNamespace(checker=SimpleNamespace(model="judge-x", provider="host"))
    )
    assert "checker host judge-x" in code
    assert open(numbers.__file__, encoding="utf-8").read() in code


def test_write_guides_skips_saved_ones_saves_none_half_written_and_pauses(cli, monkeypatch):
    from travel_agent.agent.budget import LimitReached
    from travel_agent.guides import write as guide_write
    from travel_agent.providers.llm import QuotaExceeded

    settings = cli_module.get_settings()
    with Store(settings.db_path) as store:
        store.replace_guides("Japan", [make_guide(), make_guide(title="Nara", page_id=2),
                                       make_guide(title="Osaka", page_id=3)])  # fmt: skip
        store.save_guide("Kyoto", "{}")
        store.record_run("climate_unavailable", "", {"Nara": "none", "Osaka": "none"})
    monkeypatch.setattr(
        cli_module, "chosen_countries", lambda names: {"Japan": ["Kyoto", "Nara", "Osaka"]}
    )
    monkeypatch.setattr(cli_module, "guide_clients", lambda model: (Named("writer"), Named(model)))
    monkeypatch.setattr(cli_module.time, "sleep", lambda s: None)
    written = []

    def fake_write(material, caller, checker, today, plans=None, route=None):
        written.append(material.place)
        if material.place == "Nara":
            raise LimitReached("Limit of 12 AI calls reached.")
        raise QuotaExceeded("gemini", 3600)

    monkeypatch.setattr(guide_write, "write_guide", fake_write)
    result = cli("write-guides")
    assert written == ["Nara", "Osaka"]  # Kyoto was saved before
    assert "Nara: stopped by a limit" in result.output and "not saved" in result.output
    assert result.exit_code == 1 and "Run the command again later" in result.output
    with Store(settings.db_path) as store:
        assert store.get_guide("Nara") is None and store.get_guide("Osaka") is None


def test_write_guides_waits_out_a_busy_service_and_tries_the_place_again(cli, monkeypatch):
    from travel_agent.guides import write as guide_write
    from travel_agent.providers.llm import Unavailable

    monkeypatch.setattr(cli_module, "chosen_countries", lambda names: {"Japan": ["Kyoto"]})
    monkeypatch.setattr(cli_module, "guide_clients", lambda model: (Named("writer"), Named(model)))
    waits = []
    monkeypatch.setattr(cli_module.time, "sleep", waits.append)
    tries = []

    def busy_then_done(title, *args):
        tries.append(title)
        if len(tries) == 1:
            raise Unavailable("gemini request failed (status 503).")
        return None

    monkeypatch.setattr(guide_write, "write_place", busy_then_done)
    result = cli("write-guides")
    assert tries == ["Kyoto", "Kyoto", "Japan"] and 60 in waits and result.exit_code == 0


@pytest.mark.parametrize("error", [Unavailable("no answer in time."), BadReply("unusable.")])
@pytest.mark.parametrize(("stuck", "code"), [
    (["Kyoto"], 0),  # one stuck place does not block the others
    (["Kyoto", "Japan"], 1),
])  # fmt: skip
def test_write_guides_skips_one_stuck_place_and_stops_at_two(cli, monkeypatch, stuck, code, error):
    from travel_agent.guides import write as guide_write

    monkeypatch.setattr(cli_module, "chosen_countries", lambda names: {"Japan": ["Kyoto"]})
    monkeypatch.setattr(cli_module, "guide_clients", lambda model: (Named("writer"), Named(model)))
    monkeypatch.setattr(cli_module.time, "sleep", lambda s: None)
    tries = []

    def write(title, *args):
        tries.append(title)
        if title in stuck:
            raise error

    monkeypatch.setattr(guide_write, "write_place", write)
    result = cli("write-guides")
    assert list(dict.fromkeys(tries)) == ["Kyoto", "Japan"] and result.exit_code == code
    assert "Kyoto: skipped" in result.output


def test_guide_opens_by_an_old_name_in_any_letters(cli):
    from datetime import date

    from travel_agent.guides.write import WrittenGuide

    guide = WrittenGuide(place="Mumbai", country="India", kind="place", limited=False, sections=[],
                         unverified=[], evidence={}, written_on=date(2026, 12, 23), model="m",
                         checker="c")  # fmt: skip
    with Store(cli_module.get_settings().db_path) as store:
        store.replace_guides(
            "India", [make_guide(title="Mumbai", page_id=9, other_titles=["Bombay"])]
        )
        store.save_guide("Mumbai", guide.model_dump_json())
    result = cli("guide", "bombay")
    assert result.exit_code == 0 and "Mumbai, India" in result.output


def test_write_guides_rewrites_old_ones_last_and_keeps_them_until_replaced(cli, monkeypatch):
    from datetime import date

    from travel_agent.guides import write as guide_write
    from travel_agent.providers.llm import QuotaExceeded

    def guide(place, day):
        return guide_write.WrittenGuide(
            place=place, country="Japan", kind="place", limited=False, sections=[], unverified=[],
            evidence={}, written_on=date(2026, 12, day), model="m", checker="c")  # fmt: skip

    with Store(cli_module.get_settings().db_path) as store:
        for place, day in [("Kyoto", 21), ("Nara", 23), ("Japan", 21)]:
            store.save_guide(place, guide(place, day).model_dump_json())
    monkeypatch.setattr(
        cli_module, "chosen_countries", lambda names: {"Japan": ["Kyoto", "Nara", "Osaka"]}
    )
    monkeypatch.setattr(cli_module, "guide_clients", lambda model: (Named("writer"), Named(model)))
    monkeypatch.setattr(cli_module.time, "sleep", lambda s: None)
    tried = []

    def write(title, *args):
        tried.append(title)
        if title == "Osaka":
            return None
        raise QuotaExceeded("groq", 3600)

    monkeypatch.setattr(guide_write, "write_place", write)
    assert cli("write-guides", "--rewrite-before", "2026-12-23").exit_code == 1
    assert tried == ["Osaka", "Kyoto"]
    with Store(cli_module.get_settings().db_path) as store:
        assert "2026-12-21" in store.get_guide("Kyoto")


def test_a_second_checker_starts_at_the_other_end_and_skips_what_the_first_run_wrote(
    cli, monkeypatch
):
    from datetime import date

    from travel_agent.guides import write as guide_write

    def guide(place, day):
        return guide_write.WrittenGuide(
            place=place, country="Japan", kind="place", limited=False, sections=[], unverified=[],
            evidence={}, written_on=date(2026, 12, day), model="m", checker="c")  # fmt: skip

    def save(place, day):
        with Store(cli_module.get_settings().db_path) as store:
            store.save_guide(place, guide(place, day).model_dump_json())

    for place in ("Kyoto", "Nara", "Osaka", "Japan"):
        save(place, 21)
    monkeypatch.setattr(
        cli_module, "chosen_countries", lambda names: {"Japan": ["Kyoto", "Nara", "Osaka"]}
    )
    monkeypatch.setattr(cli_module, "guide_clients", lambda model: (Named("writer"), Named(model)))
    monkeypatch.setattr(cli_module.time, "sleep", lambda s: None)
    tried = []

    def write(title, store, writer, checker, *args):
        tried.append((title, checker.model))
        save("Nara", 23)  # the other run, at the same time
        return None

    monkeypatch.setattr(guide_write, "write_place", write)
    result = cli("write-guides", "--rewrite-before", "2026-12-23", "--second-checker")
    assert result.exit_code == 0, result.output
    second = cli_module.CHECKER_BACKUP
    assert tried == [("Japan", second), ("Osaka", second), ("Kyoto", second)]


def test_basic_countries_get_the_checked_facts(cli, monkeypatch, tmp_path):
    def fact(name, value):
        return CountryFact(name=name, value=value, source_url="https://x",
                           retrieved_at="2026-12-24T00:00:00Z")  # fmt: skip

    guides = [make_guide("Peru", 1, "Peru"), make_guide("Chile", 2, "Chile", wikidata_id="Q298")]
    monkeypatch.setattr(cli_module, "build_basic", lambda *a: guides)
    monkeypatch.setattr(cli_module, "iter_pages", lambda *a: [])
    monkeypatch.setattr(cli_module, "read_wikidata_ids", lambda *a: {})
    found = [fact("time_zone", "wrong"), fact("emergency_number", "1"), fact("capital", "Lima")]
    asked = []

    def fetch(ids, client):
        asked.append(ids)
        return {i: found for i in ids}

    monkeypatch.setattr(cli_module, "fetch_facts", fetch)
    checked = tmp_path / "overrides.yaml"
    checked.write_text(
        "Peru:\n  - {name: time_zone, value: right, source_url: 'https://y',"
        " retrieved_at: '2026-12-24T00:00:00Z'}\n"
    )
    monkeypatch.setattr(cli_module, "OVERRIDES_FILE", checked)
    with Store(cli_module.get_settings().db_path) as store:
        store.replace_guides("Peru", guides[:1])
        store.replace_facts("Peru", [fact("voltage", "550 V")])  # from an earlier run
    result = cli("ingest", "basic")
    assert result.exit_code == 0, result.output
    assert asked == [[g.wikidata_id for g in guides]]
    with Store(cli_module.get_settings().db_path) as store:
        facts = {c: {f.value for f in store.get_facts(c)} for c in ("Peru", "Chile")}
    assert facts == {"Peru": {"right", "Lima"}, "Chile": {"wrong", "Lima"}}


JAPAN = ["Kyoto", "Nara", "Osaka", "Hakone"]
KOREA = ["Seoul", "Busan", "Jeju", "Gyeongju"]


@pytest.fixture
def two_countries(cli, monkeypatch):
    """Eight places without climate, none of them known to have none."""
    guides = {"Japan": JAPAN, "South Korea": KOREA}
    with Store(cli_module.get_settings().db_path) as store:
        for n, (country, places) in enumerate(guides.items()):
            made = [make_guide(p, 10 * n + i, country) for i, p in enumerate(places, 1)]
            store.replace_guides(country, made)
        store.record_run("climate_unavailable", "", {})
    monkeypatch.setattr(cli_module, "chosen_countries", lambda names: guides)
    monkeypatch.setattr(cli_module, "guide_clients", lambda model: (Named("writer"), Named(model)))
    monkeypatch.setattr(cli_module.time, "sleep", lambda s: None)
    return cli


def test_climate_is_loaded_for_the_first_three_of_each_country(two_countries, monkeypatch):
    from travel_agent.ingest.climate import ClimateRun

    asked = []

    def fake(places, *args, **kwargs):
        asked.extend(places)
        return ClimateRun()

    monkeypatch.setattr(cli_module, "ingest_climate", fake)
    assert two_countries("ingest", "climate").exit_code == 0
    assert asked == [*JAPAN[:3], *KOREA[:3]]


def test_places_known_to_have_no_climate_are_remembered(two_countries, monkeypatch):
    from travel_agent.ingest.climate import ClimateRun

    for place in ("Nara", "Seoul"):
        run = ClimateRun(unavailable={place: "no coordinates"})
        monkeypatch.setattr(cli_module, "ingest_climate", lambda *a, run=run, **k: run)
        two_countries("ingest", "climate")
    with Store(cli_module.get_settings().db_path) as store:
        assert set(store.last_run("climate_unavailable")[1]) == {"Nara", "Seoul"}


def written_by(cli, monkeypatch, *args):
    from travel_agent.guides import write as guide_write

    tried = []
    monkeypatch.setattr(guide_write, "write_place", lambda title, *a: tried.append(title))
    return tried, cli("write-guides", *args)


def test_a_guide_waits_for_its_climate(two_countries, monkeypatch):
    with Store(cli_module.get_settings().db_path) as store:
        store.record_run("climate_unavailable", "", {"Nara": "no coordinates"})
    tried, result = written_by(two_countries, monkeypatch)
    assert tried == ["Nara", "Japan", "South Korea"]  # a country needs no climate
    assert "Kyoto: waits for its climate" in result.output


def test_write_guides_takes_the_first_three(two_countries, monkeypatch):
    with Store(cli_module.get_settings().db_path) as store:
        store.record_run("climate_unavailable", "", dict.fromkeys(JAPAN + KOREA, "none"))
    first = [*JAPAN[:3], *KOREA[:3], "Japan", "South Korea"]
    assert written_by(two_countries, monkeypatch)[0] == first
    assert set(written_by(two_countries, monkeypatch, "--all")[0]) == {
        *JAPAN, *KOREA, "Japan", "South Korea"
    }  # fmt: skip


def test_an_old_guide_after_the_first_three_is_still_rewritten(two_countries, monkeypatch):
    with Store(cli_module.get_settings().db_path) as store:
        store.record_run("climate_unavailable", "", dict.fromkeys(JAPAN + KOREA, "none"))
        store.save_guide("Hakone", '{"written_on": "2026-12-21"}')
    tried, _ = written_by(two_countries, monkeypatch, "--rewrite-before", "2026-12-23")
    assert "Hakone" in tried and "Gyeongju" not in tried


def test_opening_a_new_place_fetches_its_climate(two_countries, monkeypatch):
    import httpx

    from travel_agent.ingest.climate import ClimateUnavailable, RateLimited

    asked = []
    monkeypatch.setattr(cli_module, "ensure_climate", lambda title, *a: asked.append(title))
    with Store(cli_module.get_settings().db_path) as store:
        wide = [
            make_guide("Kyushu", 99, "Atlantis", kind="region", featured=False),
            make_guide("Atlantis", 98, "Atlantis", kind="country", featured=False),
        ]
        store.replace_guides("Atlantis", wide)
        for title in ("Hakone", "Kyushu", "Atlantis"):  # one point says little about a region
            cli_module.climate_before_writing(title, store)
        assert asked == ["Hakone"]
        for error in (ClimateUnavailable("none"), RateLimited(), httpx.ConnectError("down")):

            def fail(*args, error=error):
                raise error

            monkeypatch.setattr(cli_module, "ensure_climate", fail)
            cli_module.climate_before_writing("Hakone", store)  # the guide is written anyway


def test_reports_are_named_for_their_phase(cli, tmp_path, monkeypatch):
    monkeypatch.setattr(cli_module, "REPORTS_DIR", tmp_path / "reports")
    monkeypatch.setattr(cli_module, "chosen_countries", lambda names: {"Japan": ["Kyoto"]})
    assert cli("coverage").exit_code == 0 and cli("spot-check").exit_code == 0
    made = sorted(p.name for p in (tmp_path / "reports").iterdir())
    assert made == ["phase-6-coverage.md", "phase-6-spot-check.md"]
    assert "Phase 1" not in (tmp_path / "reports" / made[0]).read_text(encoding="utf-8")


@pytest.mark.parametrize(("checker", "service"), [
    (cli_module.CHECKER, "groq"), (cli_module.CHECKER_BACKUP, "groq"),
    (cli_module.GUIDE_CHECKER, "gemini"),
])  # fmt: skip
def test_each_guide_checker_is_asked_at_its_own_service(monkeypatch, checker, service):
    settings = Settings(gemini_api_key="g", groq_api_key="q", _env_file=None)
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)
    writer, made = cli_module.guide_clients(checker)
    assert (made.provider, made.model) == (service, checker) and writer.model != checker


def test_write_guides_takes_one_checker_at_a_time(cli):
    result = cli("write-guides", "--second-checker", "--gemini-checker")
    assert result.exit_code == 1 and "one checker" in result.output
