"""The local API behind the web pages. It listens only on this computer."""

import asyncio
import json
import queue
import threading
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import date
from difflib import get_close_matches
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from travel_agent.agent.budget import LimitReached
from travel_agent.agent.graph import AgentAnswer
from travel_agent.agent.plan import fold, match_places
from travel_agent.guides.basic import basic_guide
from travel_agent.guides.write import WrittenGuide
from travel_agent.providers.llm import ProviderError
from travel_agent.store import Store

RESULTS_FILES = [
    "phase-7-scores.md",
    "phase-7-failures.md",
    "phase-7-judge.md",
    "phase-4-attacks.md",
    "phase-4-checkers.md",
    "phase-2-search.md",
]
MATCHES, SUGGESTIONS = 10, 5
NOT_WRITTEN = "This guide is not written yet."
WRITE_HINT = f"{NOT_WRITTEN} Press Write it now to write it; this uses AI quota."
BASIC = "Basic coverage: only the country guide and key facts are stored, so none is written."
HOSTS = ["127.0.0.1", "localhost"]  # refuses pages that reach the server under another name


@dataclass
class ApiParts:
    db_path: Path
    answer: Callable[[str, Callable[[str], None]], AgentAnswer]  # question, progress
    write: Callable[[str], WrittenGuide]  # writes one guide; uses AI quota
    reports: Path
    results: list[str]
    site: Path | None = None  # the built web pages (web/dist)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class Confirm(BaseModel):
    """A JSON body, so another site cannot send this request from a plain form."""


class Passport(BaseModel):
    passport: str = Field(min_length=2, max_length=60)


def create_app(parts: ApiParts) -> FastAPI:
    app = FastAPI(title="Travel Research Agent")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=HOSTS)
    one_at_a_time = threading.Lock()  # so the per-minute limits hold

    def found(title: str, store: Store):
        titles = store.all_titles()
        guides = [titles[title]] if title in titles else match_places([title], titles)[0]
        place = store.get_place(guides[0]) if len(guides) == 1 else None
        if place is None:
            raise HTTPException(404, "No place found.")
        return place

    @app.get("/api/places")
    def places(q: str = "") -> dict:
        with Store(parts.db_path) as store:
            titles = store.all_titles()
            exact, _ = match_places([q], titles)
            typed = fold(q.strip())
            starts = [g for t, g in titles.items() if typed and fold(t).startswith(typed)]
            guides = list(dict.fromkeys([*exact, *sorted(starts, key=len)]))[:MATCHES]
            matches = []
            for title in guides:
                place = store.get_place(title)
                matches.append(
                    {"title": title, "country": place.country, "featured": place.featured}
                )
            folded = {fold(t): g for t, g in titles.items()}
            close = get_close_matches(typed, folded, n=SUGGESTIONS * 2) if not matches else []
        suggestions = list(dict.fromkeys(folded[c] for c in close))[:SUGGESTIONS]
        return {"matches": matches, "suggestions": suggestions}

    @app.get("/api/guides/{title:path}")  # district titles have a slash, like Kyoto/East
    def guide(title: str) -> Response:
        with Store(parts.db_path) as store:
            place = found(title, store)
            if store.is_basic(place.country):
                shown = basic_guide(place.title, store, date.today())
                return Response(shown.model_dump_json(), media_type="application/json")
            saved = store.get_guide(place.title)
        if saved is None:  # featured guides are written ahead; others only on a button press
            raise HTTPException(404, NOT_WRITTEN if place.featured else WRITE_HINT)
        return Response(saved, media_type="application/json")

    @app.post("/api/write/{title:path}")
    def write(title: str, body: Confirm) -> Response:
        with Store(parts.db_path) as store:
            place = found(title, store)
            if store.is_basic(place.country):
                raise HTTPException(409, BASIC)
        with one_at_a_time, Store(parts.db_path) as store:
            saved = store.get_guide(place.title)  # another request may have written it
            if saved is None:
                try:
                    saved = parts.write(place.title).model_dump_json()
                except (LimitReached, ProviderError) as error:  # nothing half-written is saved
                    raise HTTPException(503, f"{NOT_WRITTEN} {error}") from None
                store.save_guide(place.title, saved)
        return Response(saved, media_type="application/json")

    @app.post("/api/latest/{title:path}")
    def latest(title: str, body: Passport) -> AgentAnswer:
        with Store(parts.db_path) as store:
            country = found(title, store).country
        passport = body.passport.strip()
        question = f"What are the entry rules for {passport} passport holders visiting {country}?"
        with one_at_a_time:
            try:
                return parts.answer(question, lambda step: None)
            except (LimitReached, ProviderError) as error:
                raise HTTPException(503, str(error)) from None

    @app.post("/api/ask")
    def ask(body: Question) -> StreamingResponse:
        events: queue.Queue = queue.Queue()
        closed = threading.Event()

        def work() -> None:
            if one_at_a_time.locked():
                events.put(("progress", {"step": "waiting"}))
            with one_at_a_time:
                if closed.is_set():
                    return  # the page closed while the question waited: spend nothing
                try:
                    reply = parts.answer(
                        body.question, lambda s: events.put(("progress", {"step": s}))
                    )
                    events.put(("answer", reply.model_dump(mode="json")))
                except Exception as error:  # the page shows it; the server keeps running
                    events.put(("failed", {"detail": str(error) or type(error).__name__}))

        threading.Thread(target=work, daemon=True).start()

        async def stream() -> AsyncIterator[str]:
            # A closed page ends this loop. A question already running finishes inside its limits.
            try:
                while True:
                    try:
                        name, data = events.get_nowait()
                    except queue.Empty:
                        await asyncio.sleep(0.1)
                        continue
                    yield f"event: {name}\ndata: {json.dumps(data)}\n\n"
                    if name != "progress":
                        return
            finally:
                closed.set()

        return StreamingResponse(stream(), media_type="text/event-stream")

    @app.get("/api/results")
    def results() -> dict:
        files = [parts.reports / name for name in parts.results]
        reports = [
            {"name": f.name, "markdown": f.read_text(encoding="utf-8")} for f in files if f.exists()
        ]
        return {"reports": reports}

    if parts.site and (parts.site / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=parts.site / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def page(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(404, "Not found.")
            return FileResponse(parts.site / "index.html")  # the page picks the screen

    return app
