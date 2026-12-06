from unittest import mock

import pytest
from django.test import override_settings

from trips import routing
from trips.routing import Location, find_routes, geocode

from .helpers import encode_polyline, reply
from .test_osrm_fallback import EAST, OSRM_BODY, WEST

FEATURE = {"geometry": {"coordinates": [-101.83, 35.22]}, "properties": {"match_type": "exact"}}


@pytest.fixture(autouse=True)
def api_key():
    with override_settings(ORS_API_KEY="test-key"):
        yield


def ors_line(method, url, **kwargs):
    points = [(p[1], p[0]) for p in kwargs["json"]["coordinates"]]
    return reply(body={"routes": [{"geometry": encode_polyline(points), "summary": {"distance": 4e5, "duration": 2e4}}]})


def test_a_second_search_for_the_same_ends_makes_no_call():
    with mock.patch.object(routing.requests, "request", side_effect=ors_line) as call:
        first = find_routes(EAST, WEST)
        calls = call.call_count
        again = find_routes(Location("same", EAST.lat + 0.00001, EAST.lng), WEST)  # same at 4 decimals
    assert calls == 3 and call.call_count == 3
    assert [r.label for r in again.routes] == [r.label for r in first.routes]


def test_routes_are_kept_a_day_and_osrm_routes_10_minutes():
    with mock.patch.object(routing.cache, "set", wraps=routing.cache.set) as cache_set:
        with mock.patch.object(routing.requests, "request", side_effect=ors_line):
            find_routes(EAST, WEST)
        with override_settings(ORS_API_KEY=""), mock.patch.object(
            routing.requests, "request", return_value=reply(body=OSRM_BODY)
        ):
            find_routes(WEST, EAST)
    assert [c.args[2] for c in cache_set.call_args_list] == [24 * 60 * 60, 10 * 60]


def test_failures_are_not_cached():
    answers = [reply(404, {"error": {"code": 2009}})]  # the first call finds no route; later ones draw lines

    def fake(method, url, **kwargs):
        return answers.pop() if answers else ors_line(method, url, **kwargs)

    with mock.patch.object(routing.requests, "request", side_effect=fake):
        with pytest.raises(routing.NoRoute):
            find_routes(EAST, WEST)
        assert len(find_routes(EAST, WEST).routes) >= 1


def test_geocodes_are_cached_by_normalized_text():
    with mock.patch.object(routing.requests, "request", return_value=reply(body={"features": [FEATURE]})) as call:
        first = geocode("Amarillo  Texas")
        second = geocode("amarillo texas")
    assert call.call_count == 1
    assert (first.lat, first.lng) == (second.lat, second.lng) == (35.22, -101.83)
    assert second.query == "amarillo texas"
