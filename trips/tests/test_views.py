"""POST /api/search/: validation and error codes. search() itself is mocked here (see test_search.py)."""

from datetime import UTC, datetime, timedelta
from unittest import mock

import pytest
from rest_framework.test import APIClient

from trips import views
from trips.routing import LocationNotFound, NoRoute, RoutingConfigError, RoutingError, RoutingTimeout
from trips.search import DepartureOutOfRange, SamePlace
from trips.weather import WeatherBusy, WeatherError, WeatherTimeout

URL = "/api/search/"


def body(**changes):
    departure = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    return {"origin": "Dallas, TX", "destination": "Houston, TX", "departure": departure, "load_lb": 35000,
            "interval_miles": 25, **changes}


def post(data, **kwargs):
    return APIClient().post(URL, data, format="json", **kwargs)


def test_a_valid_search_returns_the_search_result():
    with (
        mock.patch.object(views, "_check_departure"),  # fixed dates below; the range has its own tests
        mock.patch.object(views, "search", return_value={"summary": {}, "routes": []}) as run,
    ):
        response = post(body(departure="2027-03-14T12:00:00-05:00"))  # CDT, the day daylight saving starts
    assert response.status_code == 200 and response.json() == {"summary": {}, "routes": []}
    origin, destination, departure, load, interval = run.call_args.args
    assert (origin, destination, load, interval) == ("Dallas, TX", "Houston, TX", 35000.0, 25)
    assert departure == datetime(2027, 3, 14, 17, 0, tzinfo=UTC)


def test_interval_defaults_to_25_and_z_is_an_offset():
    data = body(departure="2027-01-10T18:00:00Z")
    del data["interval_miles"]
    with mock.patch.object(views, "_check_departure"), mock.patch.object(views, "search", return_value={}) as run:
        assert post(data).status_code == 200
    assert run.call_args.args[2] == datetime(2027, 1, 10, 18, tzinfo=UTC) and run.call_args.args[4] == 25


@pytest.mark.parametrize("changes", [
    {"origin": ""}, {"origin": None}, {"destination": "x" * 201},
    {"departure": "tomorrow"}, {"departure": "2027-01-10T18:00:00"}, {"departure": 1700000000},
    {"load_lb": 0}, {"load_lb": 80_001}, {"load_lb": "35000"}, {"load_lb": True}, {"load_lb": None},
    {"interval_miles": 20}, {"interval_miles": "25"}, {"interval_miles": True},
])
def test_bad_fields_are_invalid_requests(changes):
    with mock.patch.object(views, "search") as run:
        response = post(body(**changes))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    run.assert_not_called()


@pytest.mark.parametrize("load", [1, 80_000, 40_000.5])
def test_load_limits_are_inclusive(load):
    with mock.patch.object(views, "search", return_value={}):
        assert post(body(load_lb=load)).status_code == 200


def test_a_body_that_is_not_an_object_or_not_json():
    assert post([1, 2]).json()["error"]["code"] == "INVALID_REQUEST"
    bad = APIClient().post(URL, "{not json", content_type="application/json")
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "INVALID_REQUEST"


def test_departure_more_than_15_minutes_in_the_past_is_refused_before_any_call():
    with mock.patch.object(views, "search") as run:
        response = post(body(departure=(datetime.now(UTC) - timedelta(minutes=20)).isoformat()))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "DEPARTURE_OUT_OF_RANGE"
    run.assert_not_called()


def test_a_departure_a_few_minutes_ago_is_accepted():
    with mock.patch.object(views, "search", return_value={}):
        assert post(body(departure=(datetime.now(UTC) - timedelta(minutes=10)).isoformat())).status_code == 200


def test_departure_plus_48_hours_past_the_forecast_end_is_refused():
    with mock.patch.object(views, "search") as run:
        response = post(body(departure=(datetime.now(UTC) + timedelta(days=15)).isoformat()))
    assert response.json()["error"]["code"] == "DEPARTURE_OUT_OF_RANGE"
    run.assert_not_called()


@pytest.mark.parametrize("exc, http, code", [
    (SamePlace("same"), 400, "INVALID_REQUEST"),
    (LocationNotFound("nowhere"), 422, "LOCATION_NOT_FOUND"),
    (NoRoute("none"), 422, "NO_ROUTE"),
    (DepartureOutOfRange("late"), 422, "DEPARTURE_OUT_OF_RANGE"),
    (RoutingError("down", status=502), 502, "UPSTREAM_ERROR"),
    (WeatherError("down"), 502, "UPSTREAM_ERROR"),
    (WeatherBusy("busy"), 503, "WEATHER_BUSY"),
    (RoutingConfigError("no key"), 503, "GEOCODER_UNAVAILABLE"),
    (RoutingTimeout("slow"), 504, "UPSTREAM_TIMEOUT"),
    (WeatherTimeout("slow"), 504, "UPSTREAM_TIMEOUT"),
    (KeyError("bug"), 500, "INTERNAL_ERROR"),
])
def test_each_error_code(exc, http, code):
    with mock.patch.object(views, "search", side_effect=exc):
        response = post(body())
    assert response.status_code == http
    assert response.json()["error"]["code"] == code
    assert set(response.json()["error"]) == {"code", "message"}


def test_weather_busy_says_when_to_retry():
    with mock.patch.object(views, "search", side_effect=WeatherBusy("busy")):
        assert post(body())["Retry-After"] == "60"


def test_weather_busy_passes_on_which_limit_was_hit():
    message = "The free weather service has reached its limit for now. Try again later."
    with mock.patch.object(views, "search", side_effect=WeatherBusy(message)):
        response = post(body())
    assert response.status_code == 503 and response.json()["error"] == {"code": "WEATHER_BUSY", "message": message}


def test_only_post_is_allowed():
    response = APIClient().get(URL)
    assert response.status_code == 405 and response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_the_last_allowed_departure_is_48_hours_before_the_forecast_end():
    from trips.search import forecast_end

    last = forecast_end(datetime.now(UTC)) - timedelta(hours=48)
    with mock.patch.object(views, "search", return_value={}):
        assert post(body(departure=last.isoformat())).status_code == 200
        late = post(body(departure=(last + timedelta(minutes=1)).isoformat()))
    assert late.json()["error"]["code"] == "DEPARTURE_OUT_OF_RANGE"


def test_a_big_answer_is_gzipped_when_the_browser_accepts_it():
    big = {"summary": {}, "routes": [{"geometry": "a" * 5000}]}
    with mock.patch.object(views, "_check_departure"), mock.patch.object(views, "search", return_value=big):
        zipped = post(body(), HTTP_ACCEPT_ENCODING="gzip")
        plain = post(body())
    assert zipped.status_code == 200 and zipped["Content-Encoding"] == "gzip"
    assert len(zipped.content) < len(plain.content) / 10
    assert not plain.has_header("Content-Encoding")
