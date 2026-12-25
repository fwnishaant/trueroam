"""Day plans and country routes, grouped by map distance in code. No travel times are given."""

from itertools import zip_longest
from math import asin, cos, radians, sin, sqrt

from pydantic import BaseModel

from travel_agent.models import Listing, PlaceProfile
from travel_agent.store import Store

DAY_KM = 2.0  # sights in one day are at most this far from the day's first sight
PER_DAY = 4
PLAN_DAYS = (1, 3, 5)
MAIN_TEXT = ("Overview", "See", "Do", "See and do", "See & do")
WARNINGS = ("Stay safe",)


class DayPlan(BaseModel):
    days: int
    groups: list[list[str]]  # sight names, one list a day


def sights_of(title: str, store: Store) -> list[Listing]:
    """Sights of the place and all places inside it, the main ones first, each name once."""
    titles = [title]
    for parent in titles:  # grows while it runs: a region's towns can be two levels down
        inside = (c for c in store.children(parent) if "Airport" not in c)
        titles += [c for c in inside if c not in titles]
    places = [p for t in titles if (p := store.get_place(t))]
    turns = zip_longest(*([x for x in p.listings if x.kind in ("see", "do")] for p in places))
    sights: dict[str, Listing] = {}
    for sight in (s for turn in turns for s in turn if s is not None):
        if sight.name not in sights or (sights[sight.name].lat is None and sight.lat is not None):
            sights[sight.name] = sight
    # The main sights are those the place's own See or Do text names (and Stay safe does not),
    # then those described most. Ties keep the turns, so no district fills every day.
    main, warned = (_text(places[0], *top) if places else "" for top in (MAIN_TEXT, WARNINGS))
    return sorted(
        sights.values(),
        key=lambda s: (s.name in main and s.name not in warned, len(s.description or "")),
        reverse=True,
    )


def day_plans(sights: list[Listing]) -> list[DayPlan] | None:
    located = [
        s for s in sights if s.kind in ("see", "do") and s.lat is not None and s.lon is not None
    ]
    if len(located) < 2:
        return None
    groups, left = [], list(located)
    while left:
        first = left.pop(0)
        near = [s for s in left if _km(first, s) <= DAY_KM][: PER_DAY - 1]
        left = [s for s in left if s not in near]
        groups.append([first.name, *(s.name for s in near)])
    groups = [g for g in groups if len(g) > 1] or groups  # one sight is a day only if all are
    groups.sort(key=len, reverse=True)  # stable: the days with the main sights come first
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
    places = [
        (p.title, p.lat, p.lon) for t in featured if (p := store.get_place(t)) and p.lat is not None
    ]
    home = store.get_place(capital)
    if home and home.lat is not None and places:
        capital = min(places, key=lambda p: _distance((home.lat, home.lon), p[1:]))[0]
    return country_route(capital, places)


def _text(place: PlaceProfile, *tops: str) -> str:
    return " ".join(s.text for s in place.sections if s.path.split(" > ")[0] in tops)


def _km(a: Listing, b: Listing) -> float:
    return _distance((a.lat, a.lon), (b.lat, b.lon))


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in km."""
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))
