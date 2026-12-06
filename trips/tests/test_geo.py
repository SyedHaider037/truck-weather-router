from itertools import pairwise

import pytest

from trips import geo

CHICAGO, DALLAS = (41.8781, -87.6298), (32.7767, -96.7970)


def test_haversine_miles_known_distance():
    assert geo.haversine_miles(CHICAGO, DALLAS) == pytest.approx(804.6, abs=0.1)  # cross-checked with the spherical law of cosines
    assert geo.haversine_miles(CHICAGO, CHICAGO) == 0


def test_decode_polyline_matches_the_reference_example():
    # Google's reference string for (38.5, -120.2), (40.7, -120.95), (43.252, -126.453).
    assert geo.decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@") == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]


def test_cumulative_miles_and_point_at():
    line = [(0.0, 0.0), (0.0, 1.0), (0.0, 2.0)]
    cum = geo.cumulative_miles(line)
    assert cum[0] == 0 and cum[1] == pytest.approx(69.09, abs=0.01) and cum[2] == pytest.approx(2 * cum[1])
    assert geo.point_at(line, cum, cum[1] / 2) == pytest.approx((0.0, 0.5))
    assert geo.point_at(line, cum, cum[1] * 1.5) == pytest.approx((0.0, 1.5))
    assert geo.point_at(line, cum, -5) == (0.0, 0.0)
    assert geo.point_at(line, cum, 10_000) == (0.0, 2.0)


def test_sample_every_is_evenly_spaced_and_keeps_the_end():
    line = [(0.0, 0.0), (0.0, 1.0)]  # 69.09 miles
    points = geo.sample_every(line, 10)
    assert len(points) == 8  # miles 0, 10 ... 60, and the end
    gaps = [geo.haversine_miles(a, b) for a, b in pairwise(points)]
    assert gaps[:-1] == pytest.approx([10] * 6, abs=0.01)
    assert points[-1] == (0.0, 1.0)


def test_sample_n_returns_both_ends():
    points = geo.sample_n([(0.0, 0.0), (0.0, 1.0)], 5)
    assert len(points) == 5 and points[0] == (0.0, 0.0) and points[-1] == pytest.approx((0.0, 1.0))


def test_via_point_on_an_east_west_trip_is_north_and_south_of_the_midpoint():
    start, finish = (30.0, -100.0), (30.0, -90.0)
    north, south = geo.via_point(start, finish, 60, side=1), geo.via_point(start, finish, 60, side=-1)
    for via in (north, south):
        # perpendicular through the midpoint: as far from both ends, 60 miles off the line
        assert geo.haversine_miles(via, start) == pytest.approx(geo.haversine_miles(via, finish), rel=0.01)
        assert geo.haversine_miles(via, (30.0, -95.0)) == pytest.approx(60, rel=0.01)
    assert north[0] > 30 > south[0]
    assert geo.side_label(start, finish, north) == "Via north"
    assert geo.side_label(start, finish, south) == "Via south"


def test_via_point_on_a_north_south_trip_is_east_and_west():
    start, finish = (30.0, -95.0), (40.0, -95.0)
    left, right = geo.via_point(start, finish, 50, side=1), geo.via_point(start, finish, 50, side=-1)
    assert left[1] < -95 < right[1]  # left of a northbound trip is west
    assert geo.haversine_miles(left, (35.0, -95.0)) == pytest.approx(50, rel=0.01)
    assert geo.side_label(start, finish, left) == "Via west"
    assert geo.side_label(start, finish, right) == "Via east"


def test_overlap_share():
    line = [(30.0, -100.0), (30.0, -99.0), (31.0, -98.0)]
    assert geo.overlap_share(line, line) == 1.0
    assert geo.overlap_share(line, [(p[0] + 0.1, p[1]) for p in line]) == 0.0  # ~7 miles apart
    half = [(30.0, -100.0), (30.0, -99.0), (29.0, -98.0)]  # same first leg, then a different road
    assert 0.3 < geo.overlap_share(half, line) < 0.7


def test_doubled_back_share():
    straight = [(30.0, -100.0), (30.0, -98.0)]
    assert geo.doubled_back_share(straight) == 0.0
    # 48 miles east, a 14-mile spur north and back, 48 miles east: 28 of 124 miles (0.22) run twice.
    spur = [(30.0, -100.0), (30.0, -99.2), (30.2, -99.2), (30.0, -99.2), (30.0, -98.4)]
    assert 0.15 < geo.doubled_back_share(spur) < 0.25
    # A wide V through a via point does not double back.
    assert geo.doubled_back_share([(30.0, -100.0), (30.5, -99.0), (30.0, -98.0)]) == 0.0


def test_a_via_point_can_sit_off_another_point_along_the_line():
    start, finish = (30.0, -100.0), (30.0, -90.0)
    via = geo.via_point(start, finish, 60, side=1, along=0.4)
    # on the perpendicular through the point 40 % of the way, 60 miles north of it
    assert geo.haversine_miles(via, (30.0, -96.0)) == pytest.approx(60, rel=0.01)
    assert geo.haversine_miles(via, start) < geo.haversine_miles(via, finish)
    assert geo.side_label(start, finish, via) == "Via north"


def test_the_side_label_holds_for_a_via_point_near_one_end_of_a_diagonal_trip():
    start, finish = (30.0, -100.0), (36.0, -90.0)  # north-east, mostly east-west
    for along in (0.4, 0.6):
        north = geo.via_point(start, finish, 30, side=1, along=along)
        south = geo.via_point(start, finish, 30, side=-1, along=along)
        assert geo.side_label(start, finish, north) == "Via north"
        assert geo.side_label(start, finish, south) == "Via south"
