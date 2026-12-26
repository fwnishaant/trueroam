import json
import logging
import threading
import time
from datetime import date

import pytest
from conftest import make_guide
from fastapi.testclient import TestClient

from travel_agent import cli as cli_module
from travel_agent.agent.budget import LimitReached
from travel_agent.agent.graph import AgentAnswer, Trace
from travel_agent.agent.plan import Plan
from travel_agent.api import RESULTS_FILES, WRITE_HINT, ApiParts, create_app
from travel_agent.config import PROJECT_ROOT
from travel_agent.guides.write import WrittenGuide
from travel_agent.providers.llm import ProviderError
from travel_agent.store import Store


def answer_to(question):
    trace = Trace(plan=Plan(kind="out_of_scope"), notes=[], rejected=[], removed=[], ai_calls=1,
                  tokens=10, web_searches=0, seconds=1.0)  # fmt: skip
    return AgentAnswer(question=question, claims=[], not_found=[], declined=True, message="None.",
                       evidence={}, trace=trace, model="fake", web_failed=False)  # fmt: skip


def written(place):
    return WrittenGuide(place=place, country="Japan", kind="place", limited=False, sections=[],
                        unverified=[], evidence={}, written_on=date(2026, 12, 21), model="fake",
                        checker="fake")  # fmt: skip


@pytest.fixture
def api(tmp_path):
    path = tmp_path / "travel.sqlite"
    with Store(path) as store:
        store.replace_guides("Japan", [
            make_guide(other_titles=["Heian-kyō"]), make_guide(title="Gujō", page_id=2),
            make_guide(title="Mumbai", page_id=3, country="India", other_titles=["Bombay"]),
            make_guide(title="Nara", page_id=4, featured=False),
            make_guide(title="Kyoto/East", page_id=5, parent="Kyoto")])  # fmt: skip
        store.save_guide("Kyoto", written("Kyoto").model_dump_json())
        store.save_guide("Kyoto/East", written("Kyoto/East").model_dump_json())
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "phase-4-agent.md").write_text("# Scores\n", encoding="utf-8")
    calls = {"asked": [], "steps": 0}

    def answer(question, progress):
        calls["asked"].append(question)
        for step in ("plan", "search", "write"):
            progress(step)
            calls["steps"] += 1
        return answer_to(question)

    def write(place):
        calls.setdefault("written", []).append(place)
        if place == "Gujō":
            raise LimitReached("Limit of 12 AI calls reached.")
        return written(place)

    parts = ApiParts(db_path=path, answer=answer, write=write, reports=reports,
                     results=["phase-4-agent.md", "missing.md"])  # fmt: skip
    return TestClient(create_app(parts), base_url="http://127.0.0.1:8765"), calls


def test_old_names_and_capitals_find_the_place(api):
    client, _ = api
    for typed, title in [("bombay", "Mumbai"), ("KYOTO", "Kyoto"), ("gujo", "Gujō"),
                         ("heian-kyo", "Kyoto")]:  # fmt: skip
        body = client.get("/api/places", params={"q": typed}).json()
        assert body["matches"][0]["title"] == title, typed
    assert client.get("/api/places", params={"q": "Mumbai"}).json()["matches"][0] == {
        "title": "Mumbai", "country": "India", "featured": True}  # fmt: skip


def test_an_unknown_place_gets_close_names(api):
    body = api[0].get("/api/places", params={"q": "Kyotto"}).json()
    assert body["matches"] == [] and "Kyoto" in body["suggestions"]
    assert len(body["suggestions"]) <= 5


def test_a_saved_guide_is_served(api):
    response = api[0].get("/api/guides/kyoto")
    assert response.status_code == 200 and response.json()["place"] == "Kyoto"


def test_an_unwritten_featured_guide_says_so(api):
    response = api[0].get("/api/guides/Mumbai")
    assert response.status_code == 404
    assert response.json() == {"detail": "This guide is not written yet."}
    assert api[0].get("/api/guides/Atlantis").json() == {"detail": "No place found."}


def test_a_district_guide_opens_by_its_title_with_a_slash(api):
    client, calls = api
    assert client.get("/api/guides/Kyoto%2FEast").json()["place"] == "Kyoto/East"
    client.post("/api/latest/Kyoto%2FEast", json={"passport": "Indian"})
    assert calls["asked"] == [
        "What are the entry rules for Indian passport holders visiting Japan?"
    ]


def test_opening_a_page_never_spends_quota(api):
    client, calls = api
    response = client.get("/api/guides/Nara")
    assert response.status_code == 404 and response.json() == {"detail": WRITE_HINT}
    assert "written" not in calls


def test_another_site_cannot_reach_the_server(api):
    client, calls = api
    assert client.get("/api/places", headers={"host": "evil.example"}).status_code == 400
    assert client.post("/api/write/Nara", content="x").status_code == 422  # a plain form is refused
    assert "written" not in calls


def test_a_guide_stopped_by_a_limit_is_not_saved_and_says_so(api, tmp_path):
    response = api[0].post("/api/write/Gujō", json={})
    assert response.status_code == 503
    assert response.json()["detail"].startswith("This guide is not written yet.")
    with Store(tmp_path / "travel.sqlite") as store:
        assert store.get_guide("Gujō") is None


def test_another_place_is_written_once_and_saved(api, tmp_path):
    client, _ = api
    assert client.post("/api/write/Nara", json={}).json()["place"] == "Nara"
    with Store(tmp_path / "travel.sqlite") as store:
        assert store.get_guide("Nara") is not None


def test_check_latest_asks_the_entry_question(api):
    client, calls = api
    response = client.post("/api/latest/Kyoto", json={"passport": "Indian"})
    assert response.json()["question"] == calls["asked"][0]
    assert calls["asked"] == [
        "What are the entry rules for Indian passport holders visiting Japan?"
    ]


def events(text):
    found = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        found.append((lines["event"], json.loads(lines["data"])))
    return found


def test_ask_streams_each_step_then_the_answer(api):
    response = api[0].post("/api/ask", json={"question": "Is Kyoto nice?"})
    assert response.headers["content-type"].startswith("text/event-stream")
    got = events(response.text)
    assert got[:3] == [("progress", {"step": s}) for s in ("plan", "search", "write")]
    assert got[3][0] == "answer" and got[3][1]["question"] == "Is Kyoto nice?"


def test_a_closed_stream_does_not_crash_and_keeps_the_limits(api, caplog):
    client, calls = api
    with caplog.at_level(logging.ERROR):
        with client.stream("POST", "/api/ask", json={"question": "x"}) as response:
            next(response.iter_lines())  # the browser closes after the first event
        assert client.post("/api/ask", json={"question": "y"}).status_code == 200
    assert calls["asked"] == ["x", "y"] and calls["steps"] == 6  # the first one still finished
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def waits_for(check):
    for _ in range(200):
        if check():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def busy(tmp_path):
    """A real server whose first question runs until `go` is set."""
    import uvicorn

    asked, go = [], threading.Event()

    def answer(question, progress):
        asked.append(question)
        if question == "first":
            go.wait(10)
        progress("plan")
        return answer_to(question)

    parts = ApiParts(db_path=tmp_path / "t.sqlite", answer=answer, write=None, reports=tmp_path,
                     results=[])  # fmt: skip
    config = uvicorn.Config(create_app(parts), host="127.0.0.1", port=0, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run)
    thread.start()
    assert waits_for(lambda: server.started)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}/api/ask", asked, go
    go.set()
    server.should_exit = True
    thread.join(10)


def test_a_waiting_question_says_so_and_is_dropped_when_its_page_closes(busy):
    import httpx

    url, asked, go = busy
    with httpx.Client(timeout=10) as web, web.stream("POST", url, json={"question": "first"}):
        assert waits_for(lambda: asked == ["first"])
        with web.stream("POST", url, json={"question": "closed"}) as closed:
            lines = closed.iter_lines()
            assert [next(lines), next(lines)] == [
                "event: progress", 'data: {"step": "waiting"}']  # fmt: skip
        time.sleep(0.5)  # the server notices the closed page
        go.set()
        third = web.post(url, json={"question": "third"})
    assert events(third.text)[-1][0] == "answer"
    assert asked == ["first", "third"]


def test_check_latest_says_why_it_could_not_answer(tmp_path):
    def answer(question, progress):
        raise ProviderError("groq is busy.")

    path = tmp_path / "travel.sqlite"
    with Store(path) as store:
        store.replace_guides("Japan", [make_guide()])
    parts = ApiParts(db_path=path, answer=answer, write=None, reports=tmp_path, results=[])
    client = TestClient(create_app(parts), base_url="http://127.0.0.1:8765")
    response = client.post("/api/latest/Kyoto", json={"passport": "Indian"})
    assert response.status_code == 503 and response.json() == {"detail": "groq is busy."}


def test_a_long_question_is_refused(api):
    assert api[0].post("/api/ask", json={"question": "a" * 1001}).status_code == 422


def test_results_serves_the_reports(api):
    assert api[0].get("/api/results").json() == {
        "reports": [{"name": "phase-4-agent.md", "markdown": "# Scores\n"}]}  # fmt: skip


def test_every_results_file_exists_and_the_final_scores_come_first():
    assert RESULTS_FILES[0] == "phase-7-scores.md"
    assert [f for f in RESULTS_FILES if not (PROJECT_ROOT / "docs/reports" / f).exists()] == []


def test_the_server_listens_only_on_this_computer(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(cli_module, "api_parts", lambda: None)
    monkeypatch.setattr(cli_module, "create_app", lambda parts: "app")
    monkeypatch.setattr(cli_module.uvicorn, "run", lambda app, **opts: seen.update(opts))
    from typer.testing import CliRunner

    assert CliRunner().invoke(cli_module.app, ["serve"]).exit_code == 0
    assert seen == {"host": "127.0.0.1", "port": 8765}


def test_the_web_pages_are_served_and_any_page_address_opens_them(tmp_path):
    site = tmp_path / "dist"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<div id=root></div>", encoding="utf-8")
    (site / "assets" / "app.js").write_text("run()", encoding="utf-8")
    parts = ApiParts(db_path=tmp_path / "t.sqlite", answer=None, write=None, reports=tmp_path,
                     results=[], site=site)  # fmt: skip
    client = TestClient(create_app(parts), base_url="http://127.0.0.1:8765")
    assert client.get("/").text == "<div id=root></div>"
    assert client.get("/guides/Kyoto").text == "<div id=root></div>"  # the page picks the screen
    assert client.get("/assets/app.js").text == "run()"
    assert client.get("/api/nothing").status_code == 404


@pytest.fixture
def peru(api, tmp_path):
    from datetime import UTC, datetime

    from travel_agent.models import CountryFact, Section

    texts = {
        "Overview": "Peru is in South America.",
        "See": "Machu Picchu is closed until June 2025.\nThe Nazca Lines are seen by plane.",
        "Get in": "Most people need no visa.\nBuses run from Ecuador.",
        "Get in > Entry requirements": "A yellow card is asked for.",
    }
    sections = [
        Section(heading=path, path=path, position=n, text=text)
        for n, (path, text) in enumerate(texts.items())
    ]
    guide = make_guide("Peru", 50, "Peru", kind="country", featured=False, sections=sections,
                       listings=[])  # fmt: skip
    sol = CountryFact(name="currency", value="Peruvian sol", source_url="https://w.example",
                      retrieved_at=datetime(2026, 12, 24, tzinfo=UTC))  # fmt: skip
    with Store(tmp_path / "travel.sqlite") as store:
        store.replace_guides("Peru", [guide])
        store.replace_facts("Peru", [sol])
    return api


def test_a_basic_country_shows_its_source_sections(peru):
    client, calls = peru
    body = client.get("/api/guides/peru").json()
    assert (body["basic"], body["place"]) == (True, "Peru") and "plans" not in body
    shown = {part: [body["evidence"][str(i)]["text"] for i in ids]
             for part, ids in body["parts"].items()}  # fmt: skip
    assert shown["overview"] == ["Peru is in South America."]
    assert shown["sights"] == ["The Nazca Lines are seen by plane."]  # the old notice is gone
    assert shown["money"] == ["Peru currency: Peruvian sol"]
    assert shown["stay"] == []  # the page says "Not available"
    response = client.post("/api/write/Peru", json={"confirm": True})
    assert response.status_code == 409 and "Basic coverage" in response.json()["detail"]
    assert "written" not in calls


def test_old_entry_rules_are_not_shown_for_a_basic_country(peru):
    response = peru[0].get("/api/guides/Peru")
    body = response.json()
    [arrival] = body["parts"]["arrival"]
    assert body["evidence"][str(arrival)]["text"] == "Buses run from Ecuador."
    assert "visa" not in response.text and "yellow card" not in response.text
    assert body["entry_left_out"] == 2


@pytest.mark.parametrize(("line", "border"), [
    ("Citizens of the following countries can stay for up to 6 months: Chad, Peru.", True),
    ("You will need a yellow fever vaccination in order to enter the country by air.", True),
    ("Yellow fever is the only compulsory vaccination needed to enter the country.", True),
    ("Tourist cards are valid for three months for US citizens.", True),
    ("All visitors must have a return ticket.", True),
    ("A return ticket on the ferry costs 20 euros.", False),
    ("Vaccination against typhoid is a good idea.", False),
    ("Citizens are proud of their food.", False),
    ("Stay in the old town for its cafes.", False),
])  # fmt: skip
def test_border_rules_without_the_word_visa_are_known_on_basic_pages(line, border):
    from travel_agent.guides.basic import is_border_line

    assert is_border_line(line) == border
