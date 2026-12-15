"""All reads and writes to the SQLite travel database."""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

from pydantic import BaseModel

from travel_agent.models import (
    ClimateMonth,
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
    unknown_templates TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS places_by_country ON places(country);
CREATE TABLE IF NOT EXISTS sections (
    page_id INTEGER NOT NULL REFERENCES places(page_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    heading TEXT NOT NULL, path TEXT NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (page_id, position)
);
CREATE TABLE IF NOT EXISTS listings (
    page_id INTEGER NOT NULL REFERENCES places(page_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    kind TEXT NOT NULL, name TEXT NOT NULL, section_path TEXT NOT NULL,
    description TEXT, address TEXT, hours TEXT, price TEXT, lat REAL, lon REAL,
    url TEXT, phone TEXT, wikidata_id TEXT, last_edited TEXT,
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
CREATE TABLE IF NOT EXISTS ingest_runs (
    id INTEGER PRIMARY KEY, step TEXT NOT NULL, finished_at TEXT NOT NULL,
    source_version TEXT NOT NULL, details TEXT NOT NULL
);
"""

_LISTING_FIELDS = list(Listing.model_fields)


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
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
            self._db.execute("DELETE FROM places WHERE country = ?", (country,))
            for guide in guides:
                self._insert_guide(guide)

    def _insert_guide(self, guide: StoredGuide) -> None:
        row = guide.model_dump(mode="json", exclude={"sections", "listings"})
        row["unknown_templates"] = json.dumps(row["unknown_templates"])
        self._insert("places", row)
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
        if row is None:
            return None
        place = dict(row)
        place["unknown_templates"] = json.loads(place["unknown_templates"])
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
        return PlaceProfile(
            **place,
            sections=[Section(**dict(r)) for r in sections],
            listings=[Listing(**dict(r)) for r in listings],
            facts=self.get_facts(place["country"]),
            climate=self.get_climate(place["page_id"]),
        )

    def list_places(self, country: str) -> list[PlaceSummary]:
        rows = self._db.execute(
            "SELECT title, country, kind, quality, featured FROM places WHERE country = ? "
            "ORDER BY title",
            (country,),
        )
        return [PlaceSummary(**dict(r)) for r in rows]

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

    def replace_climate(self, page_id: int, months: list[ClimateMonth]) -> None:
        with self._db:
            self._db.execute("DELETE FROM climate_months WHERE page_id = ?", (page_id,))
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

    def last_run(self, step: str) -> tuple[str, dict] | None:
        """The source version and details of the latest run of a step."""
        row = self._db.execute(
            "SELECT source_version, details FROM ingest_runs WHERE step = ? "
            "ORDER BY id DESC LIMIT 1",
            (step,),
        ).fetchone()
        return (row["source_version"], json.loads(row["details"])) if row else None
