"""A whole search with routing (OSRM fallback, no ORS key) and Open-Meteo mocked at the HTTP level."""

from datetime import UTC, datetime, timedelta
from unittest import mock

import pytest

from trips import routing, weather
from trips.search import DepartureOutOfRange, SamePlace, forecast_end, search

from .helpers import encode_polyline, open_meteo_reply, reply

NOW = datetime(2026, 12, 7, 15, 20, tzinfo=UTC)
DEPARTURE = datetime(2026, 12, 8, 18, 0, tzinfo=UTC)  # noon in Dallas
DALLAS, HOUSTON = (32.793333, -96.766513), (29.785743, -95.388806)  # the local table's points
OSRM_BODY = {"code": "Ok", "routes": [
    {"geometry": encode_polyline([DALLAS, (31.3, -96.3), HOUSTON]), "distance": 385_000, "duration": 4 * 3600},
    {"geometry": encode_polyline([DALLAS, (31.4, -95.2), HOUSTON]), "distance": 420_000, "duration": 4.5 * 3600},
]}


def windy_east(lat, lng, hour):
    """40 mph east of -95.8 (High, or Severe with a load over 40,000 lb), calm elsewhere."""
    return (40.0 if lng > -95.8 else 10.0, 0.0, 0.0, 0.0)


def run(load_lb=45_000, interval=25, departure=DEPARTURE):
    with (
        mock.patch.object(routing.requests, "request", return_value=reply(body=OSRM_BODY)),
        mock.patch.object(weather.requests, "post", side_effect=lambda url, data, timeout: open_meteo_reply(data, windy_east)) as post,
    ):
        result = search("Dallas, TX", "Houston, TX", departure, load_lb, interval, now=NOW)
    return result, post


def test_the_response_shape():
    result, post = run()
    assert post.call_count == 1  # one weather request for everything
    summary = result["summary"]
    assert summary["route_provider"] == "osrm-demo"
    assert summary["route_count"] == 2
    assert summary["notices"] == ["Only 2 distinct routes found.",
                                  "Fallback router: car route, may have fewer than 3 routes."]
    direct, alternative = result["routes"]
    assert (direct["id"], direct["label"], alternative["id"]) == ("direct", "Direct", "alternative-1")
    assert direct["distance_miles"] == 239.2 and direct["duration_hours"] == 4.0
    assert direct["arrival_utc"] == "2026-12-08T22:00:00Z"
    assert direct["geometry"] == OSRM_BODY["routes"][0]["geometry"]
    first = direct["checkpoints"][0]
    assert first == {"mile": 0.0, "lat": 32.79333, "lng": -96.76651, "stretch_miles": 12.5,  # polyline precision
                     "eta_utc": "2026-12-08T18:00:00Z", "forecast_hour_utc": "2026-12-08T18:00:00Z",
                     "wind_mph": 10.0, "rain_in_hr": 0.0, "snow_in_hr": 0.0, "level": 0}
    for route in result["routes"]:
        assert sum(route["miles_by_level"].values()) == pytest.approx(route["distance_miles"], abs=0.3)
        assert sum(c["stretch_miles"] for c in route["checkpoints"]) == pytest.approx(route["distance_miles"], abs=0.1)


def test_the_load_and_the_weather_decide_the_recommendation():
    heavy, _ = run(load_lb=45_000)
    by_id = {r["id"]: r for r in heavy["routes"]}
    assert by_id["alternative-1"]["miles_by_level"]["severe"] > 0  # 40 mph east with 45,000 lb
    assert heavy["summary"]["recommended_route_id"] == "direct"
    assert (by_id["direct"]["rank"], by_id["alternative-1"]["rank"]) == (1, 2)
    light, _ = run(load_lb=20_000)
    assert {r["id"]: r for r in light["routes"]}["alternative-1"]["miles_by_level"]["severe"] == 0


def test_the_weather_window_runs_from_the_departure_hour_to_48_hours_later():
    _, post = run(departure=DEPARTURE + timedelta(minutes=40))
    sent = post.call_args.kwargs["data"]
    assert (sent["start_hour"], sent["end_hour"]) == ("2026-12-08T18:00", "2026-12-10T18:00")


def test_a_checkpoint_uses_the_hour_nearest_its_eta():
    result, _ = run(departure=DEPARTURE + timedelta(minutes=40))
    assert result["routes"][0]["checkpoints"][0]["forecast_hour_utc"] == "2026-12-08T19:00:00Z"


def test_the_same_place_twice_is_refused():
    with pytest.raises(SamePlace):
        search("Dallas, TX", "dallas,tx", DEPARTURE, 1000, 25, now=NOW)


def test_a_trip_past_the_forecast_end_is_refused():
    late = forecast_end(NOW) - timedelta(hours=47)  # departure + 48 h is past the end
    with mock.patch.object(routing.requests, "request", return_value=reply(body=OSRM_BODY)), pytest.raises(DepartureOutOfRange):
        search("Dallas, TX", "Houston, TX", late, 1000, 25, now=NOW)


def test_forecast_end_is_today_plus_16_days_minus_an_hour():
    assert forecast_end(NOW) == datetime(2026, 12, 22, 23, 0, tzinfo=UTC)
