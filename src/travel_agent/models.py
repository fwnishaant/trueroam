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
    other_name: str | None = None
    section_path: str
    description: str | None = None
    address: str | None = None
    directions: str | None = None
    hours: str | None = None
    price: str | None = None
    check_in: str | None = None
    check_out: str | None = None
    lat: float | None = None
    lon: float | None = None
    url: str | None = None
    phone: str | None = None
    toll_free: str | None = None
    email: str | None = None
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
    # Filled-in listing fields that we do not save, with how often each appears.
    unsaved_fields: dict[str, int] = Field(default_factory=dict)


class CountryFact(BaseModel):
    name: str
    value: str
    note: str | None = None
    source_url: str
    retrieved_at: datetime


class ClimateMonth(BaseModel):
    month: int
    avg_high_c: float
    avg_low_c: float
    avg_rain_mm: float
    avg_rainy_days: float
    years: int


class ClimateSource(BaseModel):
    source_url: str
    first_day: date
    last_day: date
    lat: float
    lon: float
    retrieved_at: datetime


class StoredGuide(ParsedGuide):
    country: str
    wikidata_id: str | None = None
    featured: bool = False
    source_url: str
    other_titles: list[str] = Field(default_factory=list)


class PlaceProfile(StoredGuide):
    facts: list[CountryFact] = Field(default_factory=list)
    climate: list[ClimateMonth] = Field(default_factory=list)
    climate_source: ClimateSource | None = None


class PlaceSummary(BaseModel):
    title: str
    country: str
    kind: str | None
    quality: str | None
    featured: bool
