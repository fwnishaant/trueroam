"""Typical monthly weather, worked out from ten years of Open-Meteo history."""

import time
from calendar import monthrange
from collections import defaultdict
from datetime import date
from statistics import fmean

import httpx
from pydantic import BaseModel

from travel_agent.ingest.download import USER_AGENT
from travel_agent.models import ClimateMonth
from travel_agent.store import Store

API = "https://archive-api.open-meteo.com/v1/archive"
FIRST_DAY, LAST_DAY = "2016-01-01", "2025-12-31"
RAINY_DAY_MM = 1.0
MIN_DAYS_PRESENT = 0.9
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


def ensure_climate(place: str, store: Store, client: httpx.Client) -> list[ClimateMonth]:
    """Saved climate if we have it; otherwise fetch, check and save it."""
    profile = store.get_place(place)
    if profile is None:
        raise ClimateUnavailable(f"{place} is not in the database")
    if profile.climate:
        return profile.climate
    if profile.lat is None or profile.lon is None:
        raise ClimateUnavailable(f"{place} has no coordinates")
    response = client.get(
        API,
        params={
            "latitude": profile.lat,
            "longitude": profile.lon,
            "start_date": FIRST_DAY,
            "end_date": LAST_DAY,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "auto",
        },
        headers={"User-Agent": USER_AGENT},
    )
    if response.status_code == 429:
        raise RateLimited
    response.raise_for_status()
    months = monthly_climate(DailyWeather(**response.json()["daily"]))
    if len(months) != 12:
        raise ClimateUnavailable(f"{place} has data for only {len(months)} months")
    store.replace_climate(profile.page_id, months)
    return months


def ingest_climate(
    places: list[str],
    store: Store,
    client: httpx.Client,
    *,
    pause_s: float = PAUSE_S,
    max_places: int = MAX_PLACES_PER_RUN,
) -> ClimateRun:
    """Fetch what is missing, slowly. Run again to continue after a limit or interruption."""
    run = ClimateRun()
    todo = [p for p in places if (found := store.get_place(p)) is None or not found.climate]
    for number, place in enumerate(todo):
        if len(run.saved) >= max_places:
            run.remaining = todo[number:]
            break
        if run.saved:
            time.sleep(pause_s)
        try:
            ensure_climate(place, store, client)
        except ClimateUnavailable as error:
            run.unavailable[place] = str(error)
        except (RateLimited, httpx.HTTPError):
            run.remaining = todo[number:]
            break
        else:
            run.saved.append(place)
            print(f"  saved {place}", flush=True)
    return run
