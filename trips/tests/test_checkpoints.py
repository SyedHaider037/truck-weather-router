from datetime import UTC, datetime, timedelta, timezone

import pytest

from trips.checkpoints import nearest_hour, place_checkpoints
from trips.geo import haversine_miles
from trips.routing import Route

from .helpers import encode_polyline

DEPARTURE = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


def straight_route(miles, hours):
    """A line due north from (30, -95) whose router mileage is `miles`."""
    end = (30.0 + miles / 69.09, -95.0)
    points = [(30.0, -95.0), end]
    return Route(geometry=encode_polyline(points), distance_miles=miles, duration_hours=hours, points=points)


def test_a_239_4_mile_route_at_25_miles():
    checkpoints = place_checkpoints(straight_route(239.4, 4.6), 25, DEPARTURE)
    assert [c.mile for c in checkpoints] == pytest.approx([0, 25, 50, 75, 100, 125, 150, 175, 200, 225, 239.4])
    assert checkpoints[0].stretch_miles == pytest.approx(12.5)
    assert checkpoints[5].stretch_miles == pytest.approx(25)
    assert checkpoints[-2].stretch_miles == pytest.approx(19.7)  # 212.5 to 232.2
    assert checkpoints[-1].stretch_miles == pytest.approx(7.2)  # 232.2 to 239.4
    assert sum(c.stretch_miles for c in checkpoints) == pytest.approx(239.4)


def test_no_duplicate_checkpoint_when_the_length_is_a_multiple_of_the_interval():
    checkpoints = place_checkpoints(straight_route(250, 5), 25, DEPARTURE)
    assert [c.mile for c in checkpoints][-2:] == [225, 250]
    assert sum(c.stretch_miles for c in checkpoints) == pytest.approx(250)
    assert all(c.stretch_miles > 0 for c in checkpoints)


@pytest.mark.parametrize("interval, count", [(10, 25), (25, 11), (50, 6)])
def test_each_interval(interval, count):
    checkpoints = place_checkpoints(straight_route(239.4, 4.6), interval, DEPARTURE)
    assert len(checkpoints) == count
    assert sum(c.stretch_miles for c in checkpoints) == pytest.approx(239.4)


def test_eta_is_departure_plus_duration_times_the_share_of_miles():
    checkpoints = place_checkpoints(straight_route(239.4, 4.6), 25, DEPARTURE)
    assert checkpoints[0].eta == DEPARTURE
    assert checkpoints[1].eta == DEPARTURE + timedelta(hours=4.6 * 25 / 239.4)  # 12:28:49
    assert checkpoints[1].forecast_hour == datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    assert checkpoints[-1].eta == DEPARTURE + timedelta(hours=4.6)  # 16:36
    assert checkpoints[-1].forecast_hour == datetime(2026, 12, 8, 17, 0, tzinfo=UTC)


def test_checkpoints_sit_on_the_line_at_their_mile():
    route = straight_route(100, 2)
    route.points[1:1] = [(30.0 + 50 / 69.09, -95.0)]  # a middle vertex must not shift positions
    checkpoints = place_checkpoints(route, 25, DEPARTURE)
    assert haversine_miles(route.points[0], (checkpoints[2].lat, checkpoints[2].lng)) == pytest.approx(50, rel=0.001)


@pytest.mark.parametrize("minute, hour", [(0, 12), (29, 12), (30, 13), (59, 13)])
def test_nearest_hour(minute, hour):
    assert nearest_hour(datetime(2026, 12, 8, 12, minute, 40, tzinfo=UTC)).hour == hour


def test_nearest_hour_is_a_utc_hour_for_any_offset():
    india = timezone(timedelta(hours=5, minutes=30))
    assert nearest_hour(datetime(2026, 12, 8, 17, 50, tzinfo=india)) == datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
