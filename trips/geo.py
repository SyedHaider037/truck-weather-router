"""Small geometry helpers. Points are (lat, lng) tuples in degrees; distances are miles."""

from __future__ import annotations

import math
from bisect import bisect_left
from itertools import pairwise

EARTH_RADIUS_MILES = 3958.7613
MILES_PER_DEGREE = math.pi * EARTH_RADIUS_MILES / 180  # ~69.09, one degree of latitude
ONE_KM_IN_MILES = 0.621371

Point = tuple[float, float]


def haversine_miles(a: Point, b: Point) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(h)))


def decode_polyline(encoded: str, precision: int = 5) -> list[Point]:
    """Google encoded polyline (what ORS and OSRM return) to points."""
    points, index, lat, lng, factor = [], 0, 0, 0, 10**precision
    while index < len(encoded):
        for axis in (0, 1):
            shift = result = 0
            while True:
                byte = ord(encoded[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if axis == 0:
                lat += delta
            else:
                lng += delta
        points.append((lat / factor, lng / factor))
    return points


def cumulative_miles(points: list[Point]) -> list[float]:
    cum = [0.0]
    for a, b in pairwise(points):
        cum.append(cum[-1] + haversine_miles(a, b))
    return cum


def point_at(points: list[Point], cum: list[float], mile: float) -> Point:
    """The point `mile` miles along the line (clamped to its ends), interpolated within a segment."""
    if mile <= 0:
        return points[0]
    if mile >= cum[-1]:
        return points[-1]
    i = bisect_left(cum, mile)
    seg = cum[i] - cum[i - 1]
    t = (mile - cum[i - 1]) / seg if seg else 0.0
    (lat1, lng1), (lat2, lng2) = points[i - 1], points[i]
    return (lat1 + (lat2 - lat1) * t, lng1 + (lng2 - lng1) * t)


def sample_every(points: list[Point], step_miles: float) -> list[Point]:
    """Points every `step_miles` along the line, starting at its start and always ending at its end."""
    cum = cumulative_miles(points)
    count = int(cum[-1] // step_miles)
    samples = [point_at(points, cum, k * step_miles) for k in range(count + 1)]
    if cum[-1] - count * step_miles > 1e-9:
        samples.append(points[-1])
    return samples


def sample_n(points: list[Point], n: int) -> list[Point]:
    """n evenly spaced points from the start to the end of the line."""
    cum = cumulative_miles(points)
    return [point_at(points, cum, cum[-1] * k / (n - 1)) for k in range(n)]


def _projection(start: Point, finish: Point):
    """A flat x/y in miles around the midpoint, so right angles and offsets hold on the ground."""
    lat0 = (start[0] + finish[0]) / 2
    k = math.cos(math.radians(lat0))

    def to_xy(p: Point) -> tuple[float, float]:
        return p[1] * k * MILES_PER_DEGREE, p[0] * MILES_PER_DEGREE

    def to_point(x: float, y: float) -> Point:
        return y / MILES_PER_DEGREE, x / (k * MILES_PER_DEGREE)

    return to_xy, to_point


def via_point(start: Point, finish: Point, offset_miles: float, side: int, along: float = 0.5) -> Point:
    """
    The point `offset_miles` off the straight start-finish line, on the perpendicular through the point `along` of
    the way (0.5: the midpoint). side=1 is left of the direction of travel, side=-1 right.
    """
    to_xy, to_point = _projection(start, finish)
    (xa, ya), (xb, yb) = to_xy(start), to_xy(finish)
    length = math.hypot(xb - xa, yb - ya)
    ux, uy = (xb - xa) / length, (yb - ya) / length
    bx, by = xa + along * (xb - xa), ya + along * (yb - ya)
    return to_point(bx - side * uy * offset_miles, by + side * ux * offset_miles)


def side_label(start: Point, finish: Point, via: Point) -> str:
    """
    "Via north"/"Via south" on a mostly east-west trip, "Via east"/"Via west" on a mostly north-south one, from the
    side of the line the via point is on (so it holds wherever along the line the via point sits).
    """
    to_xy, _ = _projection(start, finish)
    (xa, ya), (xb, yb), (xv, yv) = to_xy(start), to_xy(finish), to_xy(via)
    left = (xb - xa) * (yv - ya) - (yb - ya) * (xv - xa) > 0
    if abs(xb - xa) >= abs(yb - ya):
        return "Via north" if left == (xb > xa) else "Via south"
    return "Via west" if left == (yb > ya) else "Via east"


def _near_index(points: list[Point]) -> dict[tuple[int, int], list[tuple[Point, float]]]:
    """
    The line sampled every 0.25 mile (at most 0.125 mile off its true course), each sample with its mile, bucketed
    by 0.05 degree so a "within 1 km" check only looks at nearby samples.
    """
    buckets: dict[tuple[int, int], list[tuple[Point, float]]] = {}
    for k, p in enumerate(sample_every(points, 0.25)):
        buckets.setdefault(_bucket(p), []).append((p, k * 0.25))
    return buckets


def _bucket(p: Point) -> tuple[int, int]:
    cell = 0.05  # > 1 km in longitude up to ~79 degrees north
    return math.floor(p[0] / cell), math.floor(p[1] / cell)


def _near(p: Point, index, mile_ok=lambda mile: True) -> bool:
    i, j = _bucket(p)
    return any(
        haversine_miles(p, q) <= ONE_KM_IN_MILES and mile_ok(mile)
        for di in (-1, 0, 1) for dj in (-1, 0, 1) for q, mile in index.get((i + di, j + dj), ())
    )


def overlap_share(candidate: list[Point], other: list[Point], samples: int = 100) -> float:
    """Share of `samples` evenly spaced candidate points that lie within 1 km of the other line."""
    index = _near_index(other)
    points = sample_n(candidate, samples)
    return sum(_near(p, index) for p in points) / len(points)


def doubled_back_share(points: list[Point], samples: int = 100, gap_miles: float = 2.0) -> float:
    """
    Share of `samples` evenly spaced points that lie within 1 km of a part of the same line more than `gap_miles`
    further along or back: a route that drives out to a point and returns the same way.
    """
    index = _near_index(points)
    total = cumulative_miles(points)[-1]
    probes = sample_n(points, samples)
    hits = 0
    for k, p in enumerate(probes):
        at = total * k / (samples - 1)
        hits += _near(p, index, lambda mile, at=at: abs(mile - at) > gap_miles)
    return hits / samples
