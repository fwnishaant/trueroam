"""Typical monthly weather, worked out from ten years of Open-Meteo history."""

import time
from calendar import monthrange
from collections import defaultdict
from collections.abc import Mapping
from datetime import UTC, date, datetime
from statistics import fmean

import httpx
from pydantic import BaseModel

from travel_agent.ingest.download import USER_AGENT
from travel_agent.models import ClimateMonth, ClimateSource, PlaceProfile
from travel_agent.store import Store

API = "https://archive-api.open-meteo.com/v1/archive"
FIRST_DAY, LAST_DAY = "2016-01-01", "2025-12-31"
RAINY_DAY_MM = 1.0
MIN_DAYS_PRESENT = 0.9
MIN_YEARS = 8
MOVED_DEGREES = 0.1  # about 11 km
Points = Mapping[str, tuple[float, float]]  # checked weather positions, by guide title
# shortcut: we estimate 260 of the 10,000 daily calls per place; lower this if 429s appear early.
PAUSE_S = 240
MAX_PLACES_PER_RUN = 35


class ClimateUnavailable(Exception):
    """This place has no usable climate data."""


class RateLimited(Exception):
    """Open-Meteo's free limit was reached."""


class DailyWeather(BaseModel):
    time: list[date]
    temperature_2m_max: list[float | None]
    temperature_2m_min: list[float | None]
    precipitation_sum: list[float | None]


class ClimateRun(BaseModel):
    saved: list[str] = []
    remaining: list[str] = []
    unavailable: dict[str, str] = {}
    stopped: str | None = None


def monthly_climate(daily: DailyWeather) -> list[ClimateMonth]:
    """Average each month over the years, leaving out years with too many missing days."""
    by_month: dict[tuple[int, int], list[tuple[float, float, float]]] = defaultdict(list)
    rows = zip(
        daily.time,
        daily.temperature_2m_max,
        daily.temperature_2m_min,
        daily.precipitation_sum,
        strict=True,
    )
    for day, high, low, rain in rows:
        if None not in (high, low, rain):
            by_month[day.month, day.year].append((high, low, rain))

    yearly: dict[int, list[tuple[float, float, float, float]]] = defaultdict(list)
    for (month, year), days in by_month.items():
        length = monthrange(year, month)[1]
        if len(days) < MIN_DAYS_PRESENT * length:
            continue
        highs, lows, rains = zip(*days, strict=True)
        # Scaled to the whole month, so a missing day does not count as a dry one.
        scale = length / len(days)
        rainy = sum(r >= RAINY_DAY_MM for r in rains)
        yearly[month].append((fmean(highs), fmean(lows), sum(rains) * scale, rainy * scale))

    result = []
    for month, years in sorted(yearly.items()):
        high, low, rain, rainy = (round(fmean(column), 1) for column in zip(*years, strict=True))
        result.append(
            ClimateMonth(
                month=month,
                avg_high_c=high,
                avg_low_c=low,
                avg_rain_mm=rain,
                avg_rainy_days=rainy,
                years=len(years),
            )
        )
    return result


def _has_climate(place: PlaceProfile, points: Points) -> bool:
    """Whether climate is saved, and was saved for where the place is now."""
    source = place.climate_source
    lat, lon = points.get(place.title, (place.lat, place.lon))
    if source is None or lat is None or lon is None:
        return False
    limit = 0.001 if place.title in points else MOVED_DEGREES
    return max(abs(source.lat - lat), abs(source.lon - lon)) < limit


def ensure_climate(
    place: str, store: Store, client: httpx.Client, points: Points | None = None
) -> list[ClimateMonth]:
    """Saved climate if we have it; otherwise fetch, check and save it."""
    profile = store.get_place(place)
    if profile is None:
        raise ClimateUnavailable(f"{place} is not in the database")
    points = points or {}
    if _has_climate(profile, points):
        return profile.climate
    lat, lon = points.get(profile.title, (profile.lat, profile.lon))
    if lat is None or lon is None:
        raise ClimateUnavailable(f"{place} has no coordinates")
    response = client.get(
        API,
        params={
            "latitude": lat,
            "longitude": lon,
            "start_date": FIRST_DAY,
            "end_date": LAST_DAY,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "auto",
        },
        headers={"User-Agent": USER_AGENT},
    )
    if response.status_code == 429:
        raise RateLimited
    if response.is_client_error:
        raise ClimateUnavailable(f"Open-Meteo refused the request ({response.status_code})")
    response.raise_for_status()
    try:
        months = monthly_climate(DailyWeather(**response.json()["daily"]))
    except (ValueError, KeyError, TypeError):
        raise ClimateUnavailable("Open-Meteo sent an unreadable reply") from None
    if len(months) != 12:
        raise ClimateUnavailable(f"{place} has data for only {len(months)} months")
    if (years := min(m.years for m in months)) < MIN_YEARS:
        raise ClimateUnavailable(f"{place} has only {years} years of data")
    source = ClimateSource(
        source_url=str(response.url),
        first_day=FIRST_DAY,
        last_day=LAST_DAY,
        lat=lat,
        lon=lon,
        retrieved_at=datetime.now(UTC),
    )
    store.replace_climate(profile.page_id, months, source)
    return months


def _stop_reason(error: Exception) -> str:
    if isinstance(error, RateLimited):
        return "Open-Meteo's free limit was reached."
    if isinstance(error, httpx.HTTPStatusError):
        return f"Open-Meteo has a problem (status {error.response.status_code})."
    return f"Open-Meteo could not be reached ({type(error).__name__})."


def ingest_climate(
    places: list[str],
    store: Store,
    client: httpx.Client,
    *,
    pause_s: float = PAUSE_S,
    max_places: int = MAX_PLACES_PER_RUN,
    points: Points | None = None,
) -> ClimateRun:
    """Fetch what is missing, slowly. Run again to continue after a limit or interruption."""
    run, points = ClimateRun(), points or {}
    todo = [
        p
        for p in places
        if (found := store.get_place(p)) is None or not _has_climate(found, points)
    ]
    for number, place in enumerate(todo):
        if len(run.saved) >= max_places:
            run.remaining = todo[number:]
            run.stopped = "The limit for one run was reached."
            break
        if run.saved:
            time.sleep(pause_s)
        try:
            ensure_climate(place, store, client, points)
        except ClimateUnavailable as error:
            run.unavailable[place] = str(error)
        except (RateLimited, httpx.HTTPError) as error:
            run.stopped = _stop_reason(error)
            run.remaining = todo[number:]
            break
        else:
            run.saved.append(place)
            print(f"  saved {place}", flush=True)
    return run
