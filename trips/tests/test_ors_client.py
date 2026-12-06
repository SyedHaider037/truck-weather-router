"""OpenRouteService client, with HTTP mocked."""

from unittest import mock

import pytest
import requests
from django.test import override_settings

from trips import routing
from trips.geo import decode_polyline
from trips.routing import LocationNotFound, NoRoute, RoutingConfigError, RoutingError, RoutingTimeout

from .helpers import encode_polyline, ors_body, ors_route, reply

DALLAS, HOUSTON = (32.7767, -96.7970), (29.7604, -95.3698)
LINE = [DALLAS, (31.0, -96.0), HOUSTON]


@pytest.fixture(autouse=True)
def api_key():
    with override_settings(ORS_API_KEY="test-key", ORS_TIMEOUT_SECONDS=7):
        yield


def test_direct_route_request_shape_and_result():
    with mock.patch.object(routing.requests, "request", return_value=reply(body=ors_body(ors_route(LINE, 239.4, 4.6)))) as call:
        [route] = routing.ors_routes([DALLAS, HOUSTON])
    method, url = call.call_args.args
    assert (method, url) == ("POST", "https://api.heigit.org/openrouteservice/v2/directions/driving-hgv/json")
    assert call.call_args.kwargs["json"] == {
        "coordinates": [[-96.797, 32.7767], [-95.3698, 29.7604]], "instructions": False, "radiuses": [5000, 5000],
    }
    assert call.call_args.kwargs["headers"] == {"Authorization": "test-key"}
    assert call.call_args.kwargs["timeout"] == 7
    assert route.distance_miles == pytest.approx(239.4)
    assert route.duration_hours == pytest.approx(4.6)
    assert route.points == decode_polyline(route.geometry) == LINE


def test_alternatives_and_a_via_point_change_the_request():
    body = ors_body(ors_route(LINE, 50, 1), ors_route(LINE, 55, 1.1))
    with mock.patch.object(routing.requests, "request", return_value=reply(body=body)) as call:
        routes = routing.ors_routes([DALLAS, (31.0, -96.0), HOUSTON], alternatives=True)
    sent = call.call_args.kwargs["json"]
    assert sent["radiuses"] == [5000, 25000, 5000]
    assert sent["alternative_routes"] == {"target_count": 3, "weight_factor": 1.4, "share_factor": 0.6}
    assert [r.distance_miles for r in routes] == pytest.approx([50, 55])


@pytest.mark.parametrize("status, code", [(400, 2004), (404, 2009), (404, 2010), (404, None)])
def test_no_route_answers(status, code):
    with (
        mock.patch.object(routing.requests, "request", return_value=reply(status, {"error": {"code": code}})),
        pytest.raises(NoRoute) as err,
    ):
        routing.ors_routes([DALLAS, HOUSTON])
    assert err.value.code == code


def test_a_server_error_keeps_its_status():
    with (
        mock.patch.object(routing.requests, "request", return_value=reply(503, bad_json=True)),
        pytest.raises(RoutingError) as err,
    ):
        routing.ors_routes([DALLAS, HOUSTON])
    assert err.value.status == 503 and not isinstance(err.value, NoRoute)


def test_a_timeout_is_its_own_error():
    with (
        mock.patch.object(routing.requests, "request", side_effect=requests.Timeout()),
        pytest.raises(RoutingTimeout),
    ):
        routing.ors_routes([DALLAS, HOUSTON])


@pytest.mark.parametrize("body", [{}, {"routes": []}, {"routes": [{"geometry": "??"}]},
                                  {"routes": [{"geometry": "_p~iF", "summary": {"distance": 1, "duration": 1}}]},
                                  {"routes": [{"geometry": encode_polyline([DALLAS]), "summary": {"distance": 1, "duration": 1}}]}])
def test_an_unusable_answer_is_an_upstream_error(body):
    with mock.patch.object(routing.requests, "request", return_value=reply(body=body)), pytest.raises(RoutingError):
        routing.ors_routes([DALLAS, HOUSTON])


def test_no_key_means_no_call():
    with (
        override_settings(ORS_API_KEY=""),
        mock.patch.object(routing.requests, "request") as call,
        pytest.raises(RoutingConfigError),
    ):
        routing.ors_routes([DALLAS, HOUSTON])
    call.assert_not_called()


def test_geocode_asks_for_one_us_result():
    feature = {"geometry": {"coordinates": [-101.83, 35.22]}, "properties": {"match_type": "exact"}}
    with mock.patch.object(routing.requests, "request", return_value=reply(body={"features": [feature]})) as call:
        place = routing.geocode("Amarillo, Texas")
    assert call.call_args.args == ("GET", "https://api.heigit.org/pelias/v1/search")
    assert call.call_args.kwargs["params"] == {"text": "Amarillo, Texas", "boundary.country": "USA", "size": 1}
    assert (place.lat, place.lng) == (35.22, -101.83)


@pytest.mark.parametrize("features", [[], [{"geometry": {"coordinates": [1, 2]}, "properties": {"match_type": "fallback"}}]])
def test_geocode_rejects_no_match_and_partial_matches(features):
    with (
        mock.patch.object(routing.requests, "request", return_value=reply(body={"features": features})),
        pytest.raises(LocationNotFound),
    ):
        routing.geocode("Toronto, Canada")
