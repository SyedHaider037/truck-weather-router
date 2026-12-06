"""Choosing up to 3 distinct routes: native alternatives or via points, with the detour and overlap filters."""

from itertools import pairwise
from unittest import mock

import pytest

from trips import routing
from trips.geo import haversine_miles
from trips.routing import Location, NoRoute, Route, RoutingError, find_routes

from .helpers import encode_polyline

DALLAS, HOUSTON = Location("Dallas, TX", 32.7767, -96.7970), Location("Houston, TX", 29.7604, -95.3698)
EAST, WEST = Location("A", 30.0, -95.0), Location("B", 30.0, -100.0)  # an east-west trip, ~299 mi
NEAR_A, NEAR_B = Location("A", 32.78, -96.80), Location("B", 32.75, -97.33)  # ~31 mi apart


def route(points, miles=None, label="Direct"):
    miles = miles if miles is not None else sum(haversine_miles(a, b) for a, b in pairwise(points))
    return Route(geometry=encode_polyline(points), distance_miles=miles, duration_hours=miles / 50, label=label,
                 points=list(points))


def straight(points, alternatives=False):
    """A fake ORS: the route is the straight line through the asked points."""
    return [route(points)]


def test_a_short_trip_uses_native_alternatives_in_one_call():
    a, b = NEAR_A.point, NEAR_B.point
    native = [route([a, b]), route([a, (32.9, -97.05), b]), route([a, (32.62, -97.05), b])]
    with mock.patch.object(routing, "ors_routes", return_value=native) as ors:
        result = find_routes(NEAR_A, NEAR_B)
    ors.assert_called_once_with([a, b], alternatives=True)
    assert [r.label for r in result.routes] == ["Direct", "Alternative 1", "Alternative 2"]
    assert result.notices == [] and result.provider == "openrouteservice"


def test_ors_refusing_alternatives_switches_to_via_points():
    calls = []

    def ors(points, alternatives=False):
        calls.append((len(points), alternatives))
        if alternatives:
            raise NoRoute("limit", status=400, code=2004)
        return straight(points)

    with mock.patch.object(routing, "ors_routes", side_effect=ors):
        result = find_routes(NEAR_A, NEAR_B)
    assert calls == [(2, True), (2, False), (3, False), (3, False)]
    assert len(result.routes) == 3


def test_other_no_route_answers_are_not_retried():
    with (
        mock.patch.object(routing, "ors_routes", side_effect=NoRoute("none", code=2009)) as ors,
        pytest.raises(NoRoute),
    ):
        find_routes(NEAR_A, NEAR_B)
    assert ors.call_count == 1


def test_a_native_direct_route_over_100_km_is_kept_and_via_routes_are_added():
    a, b = NEAR_A.point, NEAR_B.point
    long_direct = route([a, b], miles=70)  # 112.7 km by road although the straight line is shorter
    with mock.patch.object(routing, "ors_routes", side_effect=[[long_direct, route([a, (33.0, -97.0), b])],
                                                                straight([a, (0, 0), b]), straight([a, (0, 0), b])]):
        result = find_routes(NEAR_A, NEAR_B)
    assert result.routes[0] is not None and result.routes[0].distance_miles == 70
    assert not any(r.label.startswith("Alternative") for r in result.routes)


def test_a_long_trip_gets_direct_plus_two_via_routes_at_10_percent():
    asked = []

    def ors(points, alternatives=False):
        asked.append(points)
        return straight(points)

    with mock.patch.object(routing, "ors_routes", side_effect=ors):
        result = find_routes(EAST, WEST)
    assert [r.label for r in result.routes] == ["Direct", "Via south", "Via north"]  # left of a westward trip is south
    direct_miles = result.routes[0].distance_miles
    midpoint = (30.0, -97.5)
    for points in asked[1:]:
        assert haversine_miles(points[1], midpoint) == pytest.approx(0.10 * direct_miles, rel=0.01)
    assert result.notices == []


def test_a_failed_via_point_is_retried_once_at_5_percent():
    asked = []

    def ors(points, alternatives=False):
        asked.append(points)
        if len(points) == 3 and len(asked) == 2:  # the first via call fails
            raise RoutingError("cannot snap", status=404)
        return straight(points)

    with mock.patch.object(routing, "ors_routes", side_effect=ors):
        result = find_routes(EAST, WEST)
    first, retry = asked[1][1], asked[2][1]
    midpoint = (30.0, -97.5)
    assert haversine_miles(retry, midpoint) == pytest.approx(haversine_miles(first, midpoint) / 2, rel=0.01)
    assert len(result.routes) == 3


def test_a_via_point_that_fails_twice_is_dropped_with_a_notice():
    def ors(points, alternatives=False):
        if len(points) == 3 and points[1][0] > 30:  # every northern via point fails
            raise RoutingError("cannot snap", status=404)
        return straight(points)

    with mock.patch.object(routing, "ors_routes", side_effect=ors) as calls:
        result = find_routes(EAST, WEST)
    assert calls.call_count == 1 + 2 + 1  # direct, north at 10 % and 5 %, south at 10 %
    assert [r.label for r in result.routes] == ["Direct", "Via south"]
    assert result.notices == ["Only 2 distinct routes found."]


def test_a_detour_over_1_4x_the_direct_route_is_dropped():
    def ors(points, alternatives=False):
        [r] = straight(points)
        if len(points) == 3 and points[1][0] > 30:
            return [route(points, miles=r.distance_miles * 5)]  # far longer than the line through the via point
        return [r]

    with mock.patch.object(routing, "ors_routes", side_effect=ors):
        result = find_routes(EAST, WEST)
    assert [r.label for r in result.routes] == ["Direct", "Via south"]


def test_a_via_route_on_the_same_road_is_dropped():
    def ors(points, alternatives=False):
        return [route([EAST.point, WEST.point])]  # ORS ignored the via point: the same road again

    with mock.patch.object(routing, "ors_routes", side_effect=ors):
        result = find_routes(EAST, WEST)
    assert [r.label for r in result.routes] == ["Direct"]
    assert result.notices == ["Only 1 distinct route found."]


def test_a_north_south_trip_is_labelled_east_and_west():
    with mock.patch.object(routing, "ors_routes", side_effect=straight):
        result = find_routes(Location("S", 30.0, -95.0), Location("N", 35.0, -95.0))
    assert [r.label for r in result.routes] == ["Direct", "Via west", "Via east"]


def out_and_back(points):
    """A fake route that drives out to the via point and back to the direct line before going on."""
    a, via, b = points
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return [route([a, mid, via, mid, b])]


def test_a_via_route_that_doubles_back_is_retried_at_5_percent():
    asked = []

    def ors(points, alternatives=False):
        asked.append(points)
        if len(points) == 3 and len(asked) == 2:  # the first via route drives out and back
            return out_and_back(points)
        return straight(points)

    with mock.patch.object(routing, "ors_routes", side_effect=ors):
        result = find_routes(EAST, WEST)
    assert len(asked) == 4 and len(result.routes) == 3


def test_a_via_route_that_doubles_back_twice_is_dropped():
    def ors(points, alternatives=False):
        if len(points) == 3 and points[1][0] > 30:  # every northern via route drives out and back
            return out_and_back(points)
        return straight(points)

    with mock.patch.object(routing, "ors_routes", side_effect=ors):
        result = find_routes(EAST, WEST)
    assert [r.label for r in result.routes] == ["Direct", "Via south"]
    assert result.notices == ["Only 2 distinct routes found."]
