"""The OSRM demo server answers when ORS is down; a failed via call only drops that route."""

from unittest import mock

import pytest
import requests
from django.test import override_settings

from trips import routing
from trips.routing import Location, NoRoute, RoutingError, find_routes

from .helpers import encode_polyline, ors_body, ors_route, reply

EAST, WEST = Location("A", 30.0, -95.0), Location("B", 30.0, -100.0)
LINE = [EAST.point, (30.0, -97.5), WEST.point]
OSRM_BODY = {"code": "Ok", "routes": [
    {"geometry": encode_polyline(LINE), "distance": 480_000, "duration": 18_000},
    {"geometry": encode_polyline([EAST.point, (30.5, -97.5), WEST.point]), "distance": 500_000, "duration": 19_000},
]}


@pytest.fixture(autouse=True)
def api_key():
    with override_settings(ORS_API_KEY="test-key"):
        yield


def http(ors_answer):
    """requests.request fake: ORS gets `ors_answer` (a reply or an exception), OSRM gets OSRM_BODY."""
    def fake(method, url, **kwargs):
        if url.startswith(routing.OSRM_ROUTE_URL):
            return reply(body=OSRM_BODY)
        if isinstance(ors_answer, Exception):
            raise ors_answer
        return ors_answer
    return fake


@pytest.mark.parametrize("ors_answer", [reply(503, bad_json=True), reply(429, {"error": "quota"}), requests.Timeout(),
                                        requests.ConnectionError()])
def test_ors_down_means_the_osrm_demo_answers(ors_answer):
    with mock.patch.object(routing.requests, "request", side_effect=http(ors_answer)) as call:
        result = find_routes(EAST, WEST)
    assert result.provider == "osrm-demo"
    assert [r.label for r in result.routes] == ["Direct", "Alternative 1"]
    assert result.routes[0].distance_miles == pytest.approx(298.26, abs=0.01)
    assert result.notices == ["Only 2 distinct routes found.", "Fallback router: car route, may have fewer than 3 routes."]
    osrm_call = call.call_args_list[-1]
    assert osrm_call.args[1] == "https://router.project-osrm.org/route/v1/driving/-95.0,30.0;-100.0,30.0"
    assert osrm_call.kwargs["headers"] == {}  # the ORS key never goes to OSRM


def test_no_ors_key_means_the_osrm_demo_answers_without_calling_ors():
    with (
        override_settings(ORS_API_KEY=""),
        mock.patch.object(routing.requests, "request", side_effect=http(reply(200, {}))) as call,
    ):
        result = find_routes(EAST, WEST)
    assert result.provider == "osrm-demo"
    assert call.call_count == 1


@pytest.mark.parametrize("ors_answer", [reply(404, {"error": {"code": 2009}}), reply(403, {"error": "bad key"})])
def test_a_real_ors_answer_is_not_hidden_by_the_fallback(ors_answer):
    with (
        mock.patch.object(routing.requests, "request", side_effect=http(ors_answer)),
        pytest.raises(RoutingError),
    ):
        find_routes(EAST, WEST)


def test_osrm_no_route():
    def fake(method, url, **kwargs):
        if url.startswith(routing.OSRM_ROUTE_URL):
            return reply(400, {"code": "NoRoute"})
        raise requests.Timeout()

    with mock.patch.object(routing.requests, "request", side_effect=fake), pytest.raises(NoRoute):
        find_routes(EAST, WEST)


def test_a_failed_via_call_only_drops_that_route():
    def fake(method, url, **kwargs):
        coordinates = kwargs["json"]["coordinates"]
        if len(coordinates) == 2:
            return reply(body=ors_body(ors_route(LINE, 300, 5)))
        if coordinates[1][1] < 30:  # every southern via call fails with a server error
            return reply(503)
        return reply(body=ors_body(ors_route([EAST.point, (31.0, -97.5), WEST.point], 320, 5.5)))

    with mock.patch.object(routing.requests, "request", side_effect=fake):
        result = find_routes(EAST, WEST)
    assert result.provider == "openrouteservice"
    assert [r.label for r in result.routes] == ["Direct", "Via north"]
    assert result.notices == ["Only 2 distinct routes found."]
