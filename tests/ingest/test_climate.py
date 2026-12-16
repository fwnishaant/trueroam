from calendar import monthrange
from datetime import date, timedelta

import httpx
import pytest
from conftest import make_guide

from travel_agent.ingest.climate import (
    ClimateUnavailable,
    DailyWeather,
    ensure_climate,
    ingest_climate,
    monthly_climate,
)


def january(rain, high=10, low=0, missing=None):
    """Daily January weather. `rain` is mm a day for each year; `missing` is days without data."""
    days, highs, lows, wet = [], [], [], []
    for year, amount in rain.items():
        for day in range(1, 32):
            gone = day <= (missing or {}).get(year, 0)
            days.append(date(year, 1, day))
            highs.append(None if gone else high)
            lows.append(None if gone else low)
            wet.append(None if gone else amount)
    return DailyWeather(
        time=days, temperature_2m_max=highs, temperature_2m_min=lows, precipitation_sum=wet
    )


def test_rain_is_totalled_per_month_then_averaged():
    [jan] = monthly_climate(january({2016: 2.0, 2017: 0.0}))
    assert (jan.avg_rain_mm, jan.avg_rainy_days, jan.years) == (31.0, 15.5, 2)
    assert (jan.avg_high_c, jan.avg_low_c) == (10, 0)


def test_rainy_day_starts_at_one_millimetre():
    assert monthly_climate(january({2016: 0.9}))[0].avg_rainy_days == 0
    assert monthly_climate(january({2016: 1.0}))[0].avg_rainy_days == 31


def test_year_with_over_ten_percent_missing_days_is_left_out():
    assert monthly_climate(january({2016: 2.0, 2017: 2.0}, missing={2017: 4}))[0].years == 1


def test_a_few_missing_days_do_not_make_the_month_look_drier():
    [jan] = monthly_climate(january({2016: 2.0}, missing={2016: 2}))
    assert jan.avg_rain_mm == 62.0


def full_reply():
    start = date(2016, 1, 1)
    days = [start + timedelta(d) for d in range((date(2025, 12, 31) - start).days + 1)]
    n = len(days)
    return {
        "daily": {
            "time": [d.isoformat() for d in days],
            "temperature_2m_max": [20.0] * n,
            "temperature_2m_min": [10.0] * n,
            "precipitation_sum": [1.0] * n,
        }
    }


def client_replying(*responses):
    queue = list(responses)
    return httpx.Client(transport=httpx.MockTransport(lambda request: queue.pop(0)))


NO_CALLS = httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("made a request")))


@pytest.fixture
def two_places(store):
    store.replace_guides("Japan", [make_guide(), make_guide("Osaka", 2)])
    return store


def test_saved_climate_makes_no_request(two_places):
    ensure_climate("Kyoto", two_places, client_replying(httpx.Response(200, json=full_reply())))
    months = ensure_climate("Kyoto", two_places, NO_CALLS)
    assert [m.month for m in months] == list(range(1, 13))
    assert months[1].avg_rain_mm == pytest.approx(28.3, abs=0.01)  # 3 leap years in 10
    assert all(m.years == 10 for m in months)
    assert months[0].avg_rain_mm == monthrange(2016, 1)[1]


def test_rate_limit_stops_cleanly_and_next_run_continues(two_places):
    limited = client_replying(httpx.Response(200, json=full_reply()), httpx.Response(429))
    first = ingest_climate(["Kyoto", "Osaka"], two_places, limited, pause_s=0)
    assert (first.saved, first.remaining) == (["Kyoto"], ["Osaka"])
    assert two_places.get_place("Osaka").climate == []
    again = client_replying(httpx.Response(200, json=full_reply()))
    second = ingest_climate(["Kyoto", "Osaka"], two_places, again, pause_s=0)
    assert (second.saved, second.remaining) == (["Osaka"], [])


def test_daily_limit_leaves_the_rest_for_later(two_places):
    client = client_replying(httpx.Response(200, json=full_reply()))
    run = ingest_climate(["Kyoto", "Osaka"], two_places, client, pause_s=0, max_places=1)
    assert (run.saved, run.remaining) == (["Kyoto"], ["Osaka"])


def test_place_without_coordinates_is_unavailable_not_guessed(store):
    store.replace_guides("Japan", [make_guide(lat=None, lon=None)])
    with pytest.raises(ClimateUnavailable, match="no coordinates"):
        ensure_climate("Kyoto", store, NO_CALLS)


def test_incomplete_reply_is_not_saved(two_places):
    short = {"daily": {k: v[:31] for k, v in full_reply()["daily"].items()}}
    with pytest.raises(ClimateUnavailable):
        ensure_climate("Kyoto", two_places, client_replying(httpx.Response(200, json=short)))
    assert two_places.get_place("Kyoto").climate == []


def test_climate_survives_reloading_guides(two_places, kyoto):
    ensure_climate("Kyoto", two_places, client_replying(httpx.Response(200, json=full_reply())))
    two_places.replace_guides("Japan", [kyoto])
    assert len(two_places.get_place("Kyoto").climate) == 12


def years(count):
    """A full reply cut down to its first `count` years."""
    days = (date(2016 + count, 1, 1) - date(2016, 1, 1)).days
    return {"daily": {k: v[:days] for k, v in full_reply()["daily"].items()}}


def test_eight_years_are_needed_for_typical_weather(two_places):
    with pytest.raises(ClimateUnavailable, match="7 years"):
        ensure_climate("Kyoto", two_places, client_replying(httpx.Response(200, json=years(7))))
    months = ensure_climate(
        "Kyoto", two_places, client_replying(httpx.Response(200, json=years(8)))
    )
    assert months[0].years == 8


def test_climate_keeps_its_source(two_places):
    ensure_climate("Kyoto", two_places, client_replying(httpx.Response(200, json=full_reply())))
    source = two_places.get_place("Kyoto").climate_source
    assert source.source_url.startswith("https://archive-api.open-meteo.com/")
    assert (source.first_day, source.last_day) == (date(2016, 1, 1), date(2025, 12, 31))
    assert (source.lat, source.lon) == (35.0, 135.7)
    assert source.retrieved_at.tzinfo is not None


def test_climate_is_fetched_again_when_the_place_moves(two_places):
    ensure_climate("Kyoto", two_places, client_replying(httpx.Response(200, json=full_reply())))
    two_places.replace_guides("Japan", [make_guide(lat=36.0)])
    run = ingest_climate(
        ["Kyoto"], two_places, client_replying(httpx.Response(200, json=full_reply())), pause_s=0
    )
    assert run.saved == ["Kyoto"]


@pytest.mark.parametrize(
    "bad",
    [
        httpx.Response(400, json={"error": True, "reason": "Bad latitude"}),
        httpx.Response(200, json={"error": True}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"daily": {"time": ["2016-01-01"]}}),
    ],
)
def test_one_bad_place_does_not_stop_the_rest(two_places, bad):
    client = client_replying(bad, httpx.Response(200, json=full_reply()))
    run = ingest_climate(["Kyoto", "Osaka"], two_places, client, pause_s=0)
    assert (list(run.unavailable), run.saved, run.remaining) == (["Kyoto"], ["Osaka"], [])


def test_server_trouble_stops_the_run_and_says_why(two_places):
    run = ingest_climate(
        ["Kyoto", "Osaka"], two_places, client_replying(httpx.Response(503)), pause_s=0
    )
    assert run.remaining == ["Kyoto", "Osaka"]
    assert "503" in run.stopped


def test_a_checked_weather_point_replaces_the_guide_position(two_places):
    """Ko Samui's guide position is 481 m up in the hills, about 3 °C too cool."""
    asked = []

    def reply(request):
        asked.append((request.url.params["latitude"], request.url.params["longitude"]))
        return httpx.Response(200, json=full_reply())

    client = httpx.Client(transport=httpx.MockTransport(reply))
    ensure_climate("Kyoto", two_places, client)  # saved for the guide position, 35.0, 135.7
    points = {"Kyoto": (35.05, 135.75)}
    run = ingest_climate(["Kyoto"], two_places, client, pause_s=0, points=points)
    assert run.saved == ["Kyoto"]
    assert asked[1] == ("35.05", "135.75")
    assert two_places.get_place("Kyoto").climate_source.lat == 35.05
    assert ingest_climate(["Kyoto"], two_places, NO_CALLS, pause_s=0, points=points).saved == []
