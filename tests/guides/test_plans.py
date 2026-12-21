from conftest import make_guide

from travel_agent.guides.plans import DayPlan, country_route, day_plans, route_for, sights_of
from travel_agent.models import Listing


def sight(name, lat=None, lon=None, kind="see"):
    return Listing(kind=kind, name=name, section_path="See", lat=lat, lon=lon)


# Two groups of three, about 10 km apart; inside a group the sights are about 100 m apart.
EAST = [sight(f"E{n}", 35.0, 135.80 + n * 0.001) for n in range(3)]
WEST = [sight(f"W{n}", 35.0, 135.69 + n * 0.001) for n in range(3)]


def test_nearby_sights_share_a_day():
    plans = day_plans([EAST[0], WEST[0], EAST[1], WEST[1], EAST[2], WEST[2]])
    assert plans == [
        DayPlan(days=1, groups=[["E0", "E1", "E2"]]),
        DayPlan(days=2, groups=[["E0", "E1", "E2"], ["W0", "W1", "W2"]]),
    ]


def test_a_day_holds_at_most_four_sights():
    close = [sight(f"S{n}", 35.0, 135.8 + n * 0.0005) for n in range(9)]
    plans = day_plans(close)
    assert all(len(group) <= 4 for plan in plans for group in plan.groups)
    assert [p.days for p in plans] == [1, 3]  # 9 sights make 3 days, so no 5-day plan


def test_sights_without_coordinates_are_left_out():
    plans = day_plans([*EAST, sight("Nowhere")])
    assert "Nowhere" not in str(plans)


def test_fewer_than_two_located_sights_give_no_plan():
    assert day_plans([sight("A", 35, 135), sight("B")]) is None
    assert day_plans([]) is None


def test_only_sights_and_activities_are_planned():
    plans = day_plans([*EAST, sight("Ramen", 35.0, 135.8, kind="eat")])
    assert "Ramen" not in str(plans)


def test_no_travel_times_are_made_up():
    assert set(DayPlan.model_fields) == {"days", "groups"}


def test_the_country_route_visits_each_place_once_by_nearest_next():
    places = [("Osaka", 34.69, 135.50), ("Tokyo", 35.68, 139.69), ("Kyoto", 35.01, 135.77),
              ("Sapporo", 43.06, 141.35)]  # fmt: skip
    assert country_route("Tokyo", places) == ["Tokyo", "Kyoto", "Osaka", "Sapporo"]
    assert country_route("Tokyo", places[:1]) is None


def test_a_city_plans_from_its_own_and_its_districts_sights(store):
    kyoto = make_guide(listings=[sight("Gion", 35.0, 135.77)])
    east = make_guide(title="Kyoto/East", page_id=2, parent="Kyoto",
                      listings=[sight("Ginkaku-ji", 35.02, 135.79)])  # fmt: skip
    store.replace_guides("Japan", [kyoto, east])
    assert [s.name for s in sights_of("Kyoto", store)] == ["Gion", "Ginkaku-ji"]


def test_sights_are_taken_from_the_city_and_each_district_in_turn(store):
    kyoto = make_guide(listings=[sight(f"A{n}", 35.0, 135.7) for n in range(3)])
    east = make_guide(title="Kyoto/East", page_id=2, parent="Kyoto",
                      listings=[sight("B0", 35, 135.8), sight("Cafe", kind="eat"),
                                sight("B1", 35, 135.8)])  # fmt: skip
    store.replace_guides("Japan", [kyoto, east])
    assert [s.name for s in sights_of("Kyoto", store)] == ["A0", "B0", "A1", "B1", "A2"]


def test_the_route_starts_at_the_featured_place_nearest_the_capital(store):
    points = [("New Delhi", 28.61, 77.21), ("Agra", 27.18, 78.01), ("Delhi", 28.65, 77.23),
              ("Goa", 15.5, 73.8)]  # fmt: skip
    guides = [make_guide(title=t, page_id=n, lat=lat, lon=lon, listings=[])
              for n, (t, lat, lon) in enumerate(points, 1)]  # fmt: skip
    store.replace_guides("India", guides)
    assert route_for("New Delhi", ["Agra", "Goa", "Delhi"], store) == ["Delhi", "Agra", "Goa"]
