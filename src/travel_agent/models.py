"""Data types shared across the project."""

from datetime import date, datetime

from pydantic import BaseModel, Field


class Section(BaseModel):
    heading: str
    path: str
    position: int
    text: str


class Listing(BaseModel):
    """One sight, restaurant, hotel or other entry. Missing values stay None."""

    kind: str
    name: str
    section_path: str
    description: str | None = None
    address: str | None = None
    hours: str | None = None
    price: str | None = None
    lat: float | None = None
    lon: float | None = None
    url: str | None = None
    phone: str | None = None
    wikidata_id: str | None = None
    last_edited: date | None = None


class ParsedGuide(BaseModel):
    page_id: int
    title: str
    revision_id: int
    revised_at: datetime
    kind: str | None = None
    quality: str | None = None
    parent: str | None = None
    lat: float | None = None
    lon: float | None = None
    is_disambiguation: bool = False
    sections: list[Section] = Field(default_factory=list)
    listings: list[Listing] = Field(default_factory=list)
    unknown_templates: list[str] = Field(default_factory=list)
