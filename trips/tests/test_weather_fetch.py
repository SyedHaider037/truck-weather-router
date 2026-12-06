"""Open-Meteo client, with HTTP mocked."""

from datetime import UTC, datetime
from unittest import mock

import pytest
import requests

from trips import weather
from trips.weather import WeatherBusy, WeatherError, WeatherTimeout, fetch

from .helpers import reply

START, END = datetime(2026, 12, 8, 12, tzinfo=UTC), datetime(2026, 12, 8, 14, tzinfo=UTC)
CELLS = [(32.8, -96.8), (29.8, -95.4)]


def location(wind=(10, 20, 30), rain=(0, 0.07, 0.3), showers=(0, 0.03, 0), snow=(0, 0, 1.2)):
    return {"hourly": {"time": ["2026-12-08T12:00", "2026-12-08T13:00", "2026-12-08T14:00"],
                       "wind_speed_10m": list(wind), "rain": list(rain), "showers": list(showers),
                       "snowfall": list(snow)}}


def test_one_post_with_all_points_units_and_hours():
    with mock.patch.object(weather.requests, "post", return_value=reply(body=[location(), location()])) as post:
        result = fetch(CELLS, START, END)
    post.assert_called_once()
    assert post.call_args.args == ("https://api.open-meteo.com/v1/forecast",)
    assert post.call_args.kwargs["data"] == {
        "latitude": "32.8,29.8", "longitude": "-96.8,-95.4", "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph", "precipitation_unit": "inch", "timezone": "GMT",
        "start_hour": "2026-12-08T12:00", "end_hour": "2026-12-08T14:00",
    }
    assert post.call_args.kwargs["timeout"] == 20
    assert set(result) == set(CELLS)
    assert result[CELLS[0]][datetime(2026, 12, 8, 14, tzinfo=UTC)] == (30.0, 0.3, 1.2)


def test_rain_is_rain_plus_showers_without_float_noise():
    with mock.patch.object(weather.requests, "post", return_value=reply(body=[location(), location()])):
        result = fetch(CELLS, START, END)
    assert result[CELLS[0]][datetime(2026, 12, 8, 13, tzinfo=UTC)][1] == 0.1  # 0.07 + 0.03, not 0.09999999


def test_a_single_location_comes_back_as_an_object():
    with mock.patch.object(weather.requests, "post", return_value=reply(body=location())):
        assert list(fetch(CELLS[:1], START, END)) == CELLS[:1]


@pytest.mark.parametrize("reason, message", [
    ("Minutely API request limit exceeded. Please try again in one minute.",
     "The weather service is busy. Try again in a minute."),
    ("Hourly API request limit exceeded. Please try again in the next hour.",
     "The free weather service has reached its limit for now. Try again later."),
    ("Daily API request limit exceeded. Please try again tomorrow.",
     "The free weather service has reached its limit for now. Try again later."),
    (None, "The weather service is busy. Try again in a minute."),  # no reason: assume the minute limit
])
def test_a_429_says_honestly_when_to_try_again(reason, message):
    with (
        mock.patch.object(weather.requests, "post", return_value=reply(429, {"error": True, "reason": reason})),
        pytest.raises(WeatherBusy) as caught,
    ):
        fetch(CELLS, START, END)
    assert str(caught.value) == message


@pytest.mark.parametrize("status, error", [(429, WeatherBusy), (400, WeatherError), (502, WeatherError)])
def test_a_refusal_is_logged_with_its_status_point_count_and_reason(caplog, status, error):
    reason = "Hourly API request limit exceeded. " + "x" * 300
    with mock.patch.object(weather.requests, "post", return_value=reply(status, {"error": True, "reason": reason})),             pytest.raises(error):
        fetch(CELLS, START, END)
    [record] = [r for r in caplog.records if r.name == "trips.weather"]
    assert record.levelname == "WARNING"
    assert record.getMessage() == f"Open-Meteo answered HTTP {status} for 2 points: {reason[:200]}"


def test_a_refusal_without_a_reason_is_still_logged(caplog):
    with mock.patch.object(weather.requests, "post", return_value=reply(502, bad_json=True)), pytest.raises(WeatherError):
        fetch(CELLS, START, END)
    assert caplog.records[-1].getMessage() == "Open-Meteo answered HTTP 502 for 2 points: no reason given"


def test_a_timeout_is_its_own_error():
    with mock.patch.object(weather.requests, "post", side_effect=requests.Timeout()), pytest.raises(WeatherTimeout):
        fetch(CELLS, START, END)


@pytest.mark.parametrize("answer", [
    reply(400, {"error": True, "reason": "Parameter 'start_hour' is out of allowed range"}),
    reply(502, bad_json=True),
    reply(body=[location()]),  # one location for two cells
    reply(body=[location(wind=(10, None, 30)), location()]),  # a null value
    reply(body=[{"hourly": {"time": ["2026-12-08T12:00"], "wind_speed_10m": [1], "rain": [0], "showers": [0],
                            "snowfall": [0]}}, location()]),  # missing hours
])
def test_unusable_answers_are_weather_errors(answer):
    with mock.patch.object(weather.requests, "post", return_value=answer), pytest.raises(WeatherError):
        fetch(CELLS, START, END)
