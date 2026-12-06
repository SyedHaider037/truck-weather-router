from datetime import timedelta
from unittest import mock

from django.core.cache import cache

from trips import weather
from trips.weather import get_weather

from .helpers import reply
from .test_weather_fetch import CELLS, END, START, location


def test_cached_cells_are_not_requested_again():
    with mock.patch.object(weather.requests, "post", return_value=reply(body=[location(), location()])) as post:
        first = get_weather(CELLS, 0.1, START, END)
        second = get_weather(CELLS, 0.1, START, END + timedelta(hours=-1))  # a shorter window is covered too
    assert post.call_count == 1
    assert second[CELLS[0]] == first[CELLS[0]]


def test_only_uncached_cells_are_requested():
    with mock.patch.object(weather.requests, "post", return_value=reply(body=location())):
        get_weather(CELLS[:1], 0.1, START, END)
    with mock.patch.object(weather.requests, "post", return_value=reply(body=location())) as post:
        result = get_weather(CELLS, 0.1, START, END)
    assert post.call_args.kwargs["data"]["latitude"] == "29.8"
    assert set(result) == set(CELLS)


def test_a_cell_whose_series_is_too_short_is_fetched_again():
    with mock.patch.object(weather.requests, "post", return_value=reply(body=[location(), location()])):
        get_weather(CELLS, 0.1, START, END)
    longer = location(wind=(1, 2, 3, 4), rain=(0,) * 4, showers=(0,) * 4, snow=(0,) * 4)
    longer["hourly"]["time"].append("2026-12-08T15:00")
    with mock.patch.object(weather.requests, "post", return_value=reply(body=[longer, longer])) as post:
        result = get_weather(CELLS, 0.1, START, END + timedelta(hours=1))  # one hour more than stored
    post.assert_called_once()
    assert len(result[CELLS[0]]) == 4


def test_the_grid_step_is_part_of_the_key_and_entries_last_30_minutes():
    with (
        mock.patch.object(weather.requests, "post", return_value=reply(body=[location(), location()])),
        mock.patch.object(weather.cache, "set_many", wraps=cache.set_many) as set_many,
    ):
        get_weather(CELLS, 0.25, START, END)
    keys = sorted(set_many.call_args.args[0])
    assert keys == ["wx:0.25:29.8:-95.4", "wx:0.25:32.8:-96.8"]
    assert set_many.call_args.args[1] == 30 * 60
