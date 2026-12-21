"""Day plans and country routes, grouped by map distance in code. No travel times are given."""

from itertools import zip_longest
from math import asin, cos, radians, sin, sqrt

from pydantic import BaseModel

from travel_agent.models import Listing
from travel_agent.store import Store

DAY_KM = 2.0  # sights in one day are at most this far from the day's first sight
PER_DAY = 4
MAX_SIGHTS = 20
PLAN_DAYS = (1, 3, 5)


class DayPlan(BaseModel):
    days: int
    groups: list[list[str]]  # sight names, one list a day


def sights_of(title: str, store: Store) -> list[Listing]:
    """Sights from the place and each district in turn, so no district fills every day."""
    places = [p for t in [title, *store.children(title)] if (p := store.get_place(t))]
    lists = [[x for x in p.listings if x.kind in ("see", "do")] for p in places]
    turns = zip_longest(*lists)
    return [sight for turn in turns for sight in turn if sight is not None]


def day_plans(sights: list[Listing]) -> list[DayPlan] | None:
    located = [
        s for s in sights if s.kind in ("see", "do") and s.lat is not None and s.lon is not None
    ]
    located = located[:MAX_SIGHTS]
    if len(located) < 2:
        return None
    groups, left = [], list(located)
    while left:
        first = left.pop(0)
        near = sorted((s for s in left if _km(first, s) <= DAY_KM), key=lambda s: _km(first, s))
        near = near[: PER_DAY - 1]
        left = [s for s in left if s not in near]
        groups.append([first.name, *(s.name for s in near)])
    groups.sort(key=len, reverse=True)  # stable: guide order breaks ties
    plans: list[DayPlan] = []
    for days in PLAN_DAYS:
        used = groups[:days]
        if not plans or len(used) > plans[-1].days:
            plans.append(DayPlan(days=len(used), groups=used))
    return plans


def country_route(capital: str, places: list[tuple[str, float, float]]) -> list[str] | None:
    """From the capital, always on to the nearest place not yet visited."""
    if len(places) < 2:
        return None
    left = sorted(places, key=lambda p: p[0] != capital)  # the capital first, if it is listed
    route = [left.pop(0)]
    while left:
        nearest = min(left, key=lambda p: _distance(route[-1][1:], p[1:]))
        left.remove(nearest)
        route.append(nearest)
    return [name for name, *_ in route]


def route_for(capital: str, featured: list[str], store: Store) -> list[str] | None:
    """A country's route through its featured places, from the one nearest the capital."""
    places = [(p.title, p.lat, p.lon) for t in featured if (p := store.get_place(t)) and p.lat]
    home = store.get_place(capital)
    if home and home.lat is not None and places:
        capital = min(places, key=lambda p: _distance((home.lat, home.lon), p[1:]))[0]
    return country_route(capital, places)


def _km(a: Listing, b: Listing) -> float:
    return _distance((a.lat, a.lon), (b.lat, b.lon))


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in km."""
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))
