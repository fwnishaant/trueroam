"""All reads and writes to the SQLite travel database."""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

from pydantic import BaseModel

from travel_agent.models import (
    ClimateMonth,
    ClimateSource,
    CountryFact,
    Listing,
    PlaceProfile,
    PlaceSummary,
    Section,
    StoredGuide,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS places (
    page_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL,
    kind TEXT, quality TEXT, parent TEXT, lat REAL, lon REAL,
    is_disambiguation INTEGER NOT NULL,
    featured INTEGER NOT NULL,
    wikidata_id TEXT,
    revision_id INTEGER NOT NULL,
    revised_at TEXT NOT NULL,
    source_url TEXT NOT NULL,
    unknown_templates TEXT NOT NULL,
    unsaved_fields TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS places_by_country ON places(country);
-- Names that lead to the guide, such as Bombay for Mumbai.
CREATE TABLE IF NOT EXISTS other_titles (
    title TEXT PRIMARY KEY,
    page_id INTEGER NOT NULL REFERENCES places(page_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS other_titles_by_page ON other_titles(page_id);
CREATE TABLE IF NOT EXISTS sections (
    page_id INTEGER NOT NULL REFERENCES places(page_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    heading TEXT NOT NULL, path TEXT NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (page_id, position)
);
CREATE TABLE IF NOT EXISTS listings (
    page_id INTEGER NOT NULL REFERENCES places(page_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    kind TEXT NOT NULL, name TEXT NOT NULL, other_name TEXT, section_path TEXT NOT NULL,
    description TEXT, address TEXT, directions TEXT, hours TEXT, price TEXT,
    check_in TEXT, check_out TEXT, lat REAL, lon REAL,
    url TEXT, phone TEXT, toll_free TEXT, email TEXT, wikidata_id TEXT, last_edited TEXT,
    PRIMARY KEY (page_id, position)
);
CREATE TABLE IF NOT EXISTS country_facts (
    country TEXT NOT NULL, position INTEGER NOT NULL,
    name TEXT NOT NULL, value TEXT NOT NULL, note TEXT,
    source_url TEXT NOT NULL, retrieved_at TEXT NOT NULL,
    PRIMARY KEY (country, position)
);
-- Not linked to places, so reloading guides keeps the slow climate downloads.
CREATE TABLE IF NOT EXISTS climate_months (
    page_id INTEGER NOT NULL, month INTEGER NOT NULL,
    avg_high_c REAL NOT NULL, avg_low_c REAL NOT NULL,
    avg_rain_mm REAL NOT NULL, avg_rainy_days REAL NOT NULL, years INTEGER NOT NULL,
    PRIMARY KEY (page_id, month)
);
CREATE TABLE IF NOT EXISTS climate_sources (
    page_id INTEGER PRIMARY KEY, source_url TEXT NOT NULL,
    first_day TEXT NOT NULL, last_day TEXT NOT NULL,
    lat REAL NOT NULL, lon REAL NOT NULL, retrieved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS written_guides (
    place TEXT PRIMARY KEY,
    guide TEXT NOT NULL  -- JSON of a checked WrittenGuide
);
CREATE TABLE IF NOT EXISTS ingest_runs (
    id INTEGER PRIMARY KEY, step TEXT NOT NULL, finished_at TEXT NOT NULL,
    source_version TEXT NOT NULL, details TEXT NOT NULL
);
"""

_LISTING_FIELDS = list(Listing.model_fields)


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        # timeout: wait for another command to finish. The local server's question thread uses
        # one Store from several threads, one at a time.
        self._db = sqlite3.connect(path, timeout=60, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._db.close()

    def replace_guides(self, country: str, guides: list[StoredGuide]) -> None:
        """Swap all of a country's guides at once. If anything fails, nothing changes."""
        with self._db:
            # Saved together with the guides, so the search index can tell that it is old.
            self._insert(
                "ingest_runs",
                {
                    "step": "guides_changed",
                    "finished_at": datetime.now(UTC).isoformat(),
                    "source_version": "",
                    "details": json.dumps({"country": country}),
                },
            )
            self._db.execute("DELETE FROM places WHERE country = ?", (country,))
            for guide in guides:
                self._insert_guide(guide)

    def _insert_guide(self, guide: StoredGuide) -> None:
        row = guide.model_dump(mode="json", exclude={"sections", "listings", "other_titles"})
        for name in ("unknown_templates", "unsaved_fields"):
            row[name] = json.dumps(row[name])
        self._insert("places", row)
        for title in guide.other_titles:
            self._insert("other_titles", {"title": title, "page_id": guide.page_id})
        for section in guide.sections:
            self._insert("sections", {"page_id": guide.page_id, **section.model_dump()})
        for position, listing in enumerate(guide.listings):
            values = listing.model_dump(mode="json")
            self._insert("listings", {"page_id": guide.page_id, "position": position, **values})

    def _insert(self, table: str, row: dict) -> None:
        columns, marks = ", ".join(row), ", ".join(f":{name}" for name in row)
        self._db.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", row)

    def get_place(self, title: str) -> PlaceProfile | None:
        row = self._db.execute(
            "SELECT * FROM places WHERE title = ? COLLATE NOCASE ORDER BY title = ? DESC",
            (title, title),
        ).fetchone()
        row = (
            row
            or self._db.execute(
                "SELECT places.* FROM other_titles AS o JOIN places USING (page_id) "
                "WHERE o.title = ? COLLATE NOCASE ORDER BY o.title = ? DESC",
                (title, title),
            ).fetchone()
        )
        if row is None:
            return None
        place = dict(row)
        for name in ("unknown_templates", "unsaved_fields"):
            place[name] = json.loads(place[name])
        page = (place["page_id"],)
        sections = self._db.execute(
            "SELECT heading, path, position, text FROM sections WHERE page_id = ? "
            "ORDER BY position",
            page,
        )
        listings = self._db.execute(
            f"SELECT {', '.join(_LISTING_FIELDS)} FROM listings WHERE page_id = ? "
            "ORDER BY position",
            page,
        )
        others = self._db.execute(
            "SELECT title FROM other_titles WHERE page_id = ? ORDER BY title", page
        )
        source = self._db.execute(
            "SELECT source_url, first_day, last_day, lat, lon, retrieved_at "
            "FROM climate_sources WHERE page_id = ?",
            page,
        ).fetchone()
        return PlaceProfile(
            **place,
            other_titles=[r["title"] for r in others],
            sections=[Section(**dict(r)) for r in sections],
            listings=[Listing(**dict(r)) for r in listings],
            facts=self.get_facts(place["country"]),
            # Climate without a recorded source counts as missing, so it is fetched again.
            climate=self.get_climate(place["page_id"]) if source else [],
            climate_source=ClimateSource(**dict(source)) if source else None,
        )

    def all_titles(self) -> dict[str, str]:
        """Every title and other title, with the guide it leads to."""
        rows = self._db.execute(
            "SELECT o.title, p.title FROM other_titles AS o JOIN places AS p USING (page_id) "
            "UNION ALL SELECT title, title FROM places"
        )
        return {title: guide for title, guide in rows}  # real titles come last, so they win

    def save_guide(self, place: str, guide: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO written_guides VALUES (?, ?)", (place, guide))

    def get_guide(self, place: str) -> str | None:
        row = self._db.execute(
            "SELECT guide FROM written_guides WHERE place = ?", (place,)
        ).fetchone()
        return row[0] if row else None

    def all_guides(self) -> list[str]:
        return [g for (g,) in self._db.execute("SELECT guide FROM written_guides ORDER BY place")]

    def children(self, title: str) -> list[str]:
        """Guides whose parent is this one, such as a city's districts."""
        rows = self._db.execute(
            "SELECT title FROM places WHERE parent = ? ORDER BY title", (title,)
        )
        return [row[0] for row in rows]

    def countries(self) -> list[str]:
        rows = self._db.execute("SELECT DISTINCT country FROM places ORDER BY country")
        return [row[0] for row in rows]

    def is_basic(self, country: str) -> bool:
        """Only the country's own guide is stored, with none of its places."""
        return [p.kind for p in self.list_places(country)] == ["country"]

    def list_places(self, country: str) -> list[PlaceSummary]:
        rows = self._db.execute(
            "SELECT title, country, kind, quality, featured FROM places WHERE country = ? "
            "ORDER BY title",
            (country,),
        )
        return [PlaceSummary(**dict(r)) for r in rows]

    def all_places(self) -> dict[str, PlaceSummary]:
        rows = self._db.execute("SELECT title, country, kind, quality, featured FROM places")
        return {r["title"]: PlaceSummary(**dict(r)) for r in rows}

    def replace_facts(self, country: str, facts: list[CountryFact]) -> None:
        with self._db:
            self._db.execute("DELETE FROM country_facts WHERE country = ?", (country,))
            for position, fact in enumerate(facts):
                values = fact.model_dump(mode="json")
                self._insert("country_facts", {"country": country, "position": position, **values})

    def get_facts(self, country: str) -> list[CountryFact]:
        rows = self._db.execute(
            "SELECT name, value, note, source_url, retrieved_at FROM country_facts "
            "WHERE country = ? ORDER BY position",
            (country,),
        )
        return [CountryFact(**dict(r)) for r in rows]

    def replace_climate(
        self, page_id: int, months: list[ClimateMonth], source: ClimateSource
    ) -> None:
        with self._db:
            self._db.execute("DELETE FROM climate_months WHERE page_id = ?", (page_id,))
            self._db.execute("DELETE FROM climate_sources WHERE page_id = ?", (page_id,))
            self._insert("climate_sources", {"page_id": page_id, **source.model_dump(mode="json")})
            for month in months:
                self._insert("climate_months", {"page_id": page_id, **month.model_dump()})

    def get_climate(self, page_id: int) -> list[ClimateMonth]:
        rows = self._db.execute(
            "SELECT month, avg_high_c, avg_low_c, avg_rain_mm, avg_rainy_days, years "
            "FROM climate_months WHERE page_id = ? ORDER BY month",
            (page_id,),
        )
        return [ClimateMonth(**dict(r)) for r in rows]

    def record_run(self, step: str, source_version: str, details: BaseModel | dict) -> None:
        data = details.model_dump(mode="json") if isinstance(details, BaseModel) else details
        with self._db:
            self._insert(
                "ingest_runs",
                {
                    "step": step,
                    "finished_at": datetime.now(UTC).isoformat(),
                    "source_version": source_version,
                    "details": json.dumps(data, ensure_ascii=False),
                },
            )

    def latest_run_id(self, step: str) -> int | None:
        """Changes on every reload, even when the source version stays the same."""
        return self._db.execute(
            "SELECT MAX(id) FROM ingest_runs WHERE step = ?", (step,)
        ).fetchone()[0]

    def last_run(self, step: str) -> tuple[str, dict] | None:
        """The source version and details of the latest run of a step."""
        row = self._db.execute(
            "SELECT source_version, details FROM ingest_runs WHERE step = ? "
            "ORDER BY id DESC LIMIT 1",
            (step,),
        ).fetchone()
        return (row["source_version"], json.loads(row["details"])) if row else None
