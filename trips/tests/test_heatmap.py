from datetime import UTC, datetime, timedelta

from trips.heatmap import levels

from .test_search import run

START = datetime(2026, 12, 8, 18, tzinfo=UTC)
CELL = (32.8, -96.8)


def series(wind_at):
    """49 hours of weather where wind_at(h) gives the wind for hour h."""
    return {START + timedelta(hours=h): (wind_at(h), 0.0, 0.0) for h in range(49)}


def test_one_digit_per_hour_from_the_departure_hour():
    weather = {CELL: series(lambda h: 40.0 if h == 0 else 50.0 if h == 48 else 10.0)}
    [row] = levels([CELL], weather, START, load_lb=1_000)
    assert len(row) == 49
    assert row[0] == "2" and row[48] == "3" and set(row[1:48]) == {"0"}


def test_the_load_is_applied():
    weather = {CELL: series(lambda h: 40.0)}
    assert levels([CELL], weather, START, load_lb=40_000) == ["2" * 49]
    assert levels([CELL], weather, START, load_lb=40_001) == ["3" * 49]


def test_the_search_response_carries_the_heatmap_without_another_weather_call():
    result, post = run(load_lb=45_000, departure=START + timedelta(minutes=40))
    assert post.call_count == 1
    heat = result["heatmap"]
    assert heat["start_hour_utc"] == "2026-12-08T18:00:00Z"  # hour 0 = departure rounded down to the hour
    assert heat["grid_step_deg"] == 0.1
    assert len(heat["cells"]) == len(heat["levels"]) and len(heat["cells"]) <= 250
    assert all(len(row) == 49 for row in heat["levels"])
    east = [row for (lat, lng), row in zip(heat["cells"], heat["levels"], strict=True) if lng > -95.8]
    assert east and all(row == "3" * 49 for row in east)  # 40 mph with 45,000 lb is Severe at every hour
