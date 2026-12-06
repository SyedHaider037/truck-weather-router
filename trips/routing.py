"""
OpenRouteService (api.heigit.org) client for truck routes (driving-hgv) and geocoding, and the choice of up to
3 distinct routes: ORS native alternatives when the direct route is 100 km or less, otherwise the direct route
plus one route through a via point on each side of it. When ORS is down, the public OSRM demo server answers.
"""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace

import requests
from django.conf import settings
from django.core.cache import cache

from .geo import (
    Point,
    decode_polyline,
    doubled_back_share,
    haversine_miles,
    overlap_share,
    side_label,
    via_point,
)

ORS_API_BASE = "https://api.heigit.org"
GEOCODE_URL = f"{ORS_API_BASE}/pelias/v1/search"
DIRECTIONS_URL = f"{ORS_API_BASE}/openrouteservice/v2/directions/driving-hgv/json"

METERS_PER_MILE = 1609.344
# ORS codes that mean "no route for these points" rather than a service failure: 2004 a limit is exceeded (route
# over 6,000 km, or over 100 km when alternatives are asked for), 2009 no route found, 2010 a point too far from
# any road.
NO_ROUTE_CODES = {2004, 2009, 2010}
END_RADIUS_METERS = 5_000  # town centres can sit a few km from a truck road
VIA_RADIUS_METERS = 25_000  # a via point is only a nudge: snap it to whatever road is near
ALTERNATIVES = {"target_count": 3, "weight_factor": 1.4, "share_factor": 0.6}
PROVIDER_ORS = "openrouteservice"
CACHE_SECONDS = 24 * 60 * 60  # successful answers only; failures are never cached
FALLBACK_CACHE_SECONDS = 10 * 60  # short, so a brief ORS outage does not pin a car route for a day

NATIVE_LIMIT_MILES = 100_000 / METERS_PER_MILE  # ORS gives native alternatives only up to 100 km
# Via points to try on each side, in order: (where along the straight line, offset as a share of the direct route
# length). A side that already has a route waits until the other side has used all its tries.
VIA_TRIES = ((0.5, 0.10), (0.5, 0.05), (0.5, 0.15), (0.5, 0.20), (0.4, 0.10), (0.6, 0.10))
MAX_ORS_CALLS = 8  # per search, the direct call included
MAX_DETOUR = 1.4  # a candidate longer than 1.4x the direct route is a silly detour
MAX_OVERLAP = 0.9  # a candidate with more than 90 % of its points within 1 km of a kept route is the same road
# A via point that snaps to a dead end gives a route that drives out and back the same way. More than 5 % of it
# doubling back counts as a failed via point: retry closer, else drop it.
MAX_DOUBLED_BACK = 0.05
DIRECT, ALTERNATIVE = "Direct", "Alternative"

# Fallback for routing only, when there is no ORS key or ORS times out, is over quota or fails with a 5xx. It is the
# public OSRM demo server: a car profile, no uptime promise, fair use only (about 1 request a second).
OSRM_ROUTE_URL = "https://router.project-osrm.org/route/v1/driving"
OSRM_NO_ROUTE_CODES = {"NoRoute", "NoSegment"}
PROVIDER_OSRM = "osrm-demo"
OSRM_NOTICE = "Fallback router: car route, may have fewer than 3 routes."


class RoutingError(RuntimeError):
    """The service failed or answered with something unusable."""

    def __init__(self, message: str, status: int | None = None, code: int | None = None):
        super().__init__(message)
        self.status = status
        self.code = code


class RoutingConfigError(RoutingError):
    """Our side is misconfigured (no API key)."""


class RoutingTimeout(RoutingError):
    pass


class NoRoute(RoutingError):
    """ORS answered, but there is no truck route between the points."""


class LocationNotFound(RoutingError):
    pass


@dataclass(frozen=True)
class Location:
    query: str
    lat: float
    lng: float

    @property
    def point(self) -> Point:
        return (self.lat, self.lng)


@dataclass(frozen=True)
class Route:
    geometry: str  # encoded polyline, precision 5, sent to the browser as is
    distance_miles: float
    duration_hours: float
    label: str = "Direct"
    provider: str = PROVIDER_ORS
    points: list[Point] = field(default_factory=list, repr=False, compare=False)  # the decoded geometry


def _api_key() -> str:
    if not settings.ORS_API_KEY:
        raise RoutingConfigError("ORS_API_KEY is not set.")
    return settings.ORS_API_KEY


def send(method: str, url: str, what: str, *, auth: bool = True, **kwargs) -> dict:
    """One HTTP call; returns the JSON body. The ORS key is only ever in the Authorization header."""
    headers = {"Authorization": _api_key()} if auth else {}
    try:
        resp = requests.request(method, url, headers=headers, timeout=settings.ORS_TIMEOUT_SECONDS, **kwargs)
    except requests.Timeout as exc:
        raise RoutingTimeout(f"{what} timed out.") from exc
    except requests.RequestException as exc:
        raise RoutingError(f"{what} request failed: {exc.__class__.__name__}.") from exc
    try:
        body = resp.json()
    except ValueError:
        body = None
    if resp.status_code != 200:
        error = body.get("error") if isinstance(body, dict) else None  # a dict with a code, or plain text
        code = error.get("code") if isinstance(error, dict) else None
        if url == DIRECTIONS_URL and (resp.status_code == 404 or code in NO_ROUTE_CODES):
            raise NoRoute("No truck route between these locations.", status=resp.status_code, code=code)
        if url.startswith(OSRM_ROUTE_URL) and isinstance(body, dict) and body.get("code") in OSRM_NO_ROUTE_CODES:
            raise NoRoute("No route between these locations.", status=resp.status_code)
        raise RoutingError(f"{what} returned HTTP {resp.status_code}.", status=resp.status_code, code=code)
    if not isinstance(body, dict):
        raise RoutingError(f"{what} returned invalid JSON.")
    return body


def _cache_key(kind: str, value: str) -> str:
    return f"ors:{kind}:" + hashlib.sha256(value.encode()).hexdigest()


def geocode(text: str) -> Location:
    """Free text to a point in the USA: one Pelias call, or none if cached."""
    key = _cache_key("geocode", " ".join(text.lower().split()))
    if (point := cache.get(key)) is None:
        point = _geocode(text)
        cache.set(key, point, CACHE_SECONDS)
    return Location(query=text, lat=point[0], lng=point[1])


def _geocode(text: str) -> tuple[float, float]:
    features = send(
        "GET", GEOCODE_URL, "Geocoding", params={"text": text, "boundary.country": "USA", "size": 1}
    ).get("features") or []
    coords = ((features[0].get("geometry") or {}).get("coordinates") or []) if features else []
    props = (features[0].get("properties") or {}) if features else {}
    # "fallback": Pelias matched only part of the text, e.g. "Toronto, Canada" -> Toronto, OH. Not the place asked for.
    if len(coords) != 2 or props.get("match_type") == "fallback":
        raise LocationNotFound(f"Could not find {text!r} in the USA.")
    return float(coords[1]), float(coords[0])


def ors_routes(points: list[Point], *, alternatives: bool = False) -> list[Route]:
    """
    Truck routes through `points` (start, optional via, finish): one ORS call. With `alternatives`, ORS may return
    up to 3 routes (only for routes up to 100 km; longer ones raise NoRoute with code 2004).
    """
    radiuses = [END_RADIUS_METERS] + [VIA_RADIUS_METERS] * (len(points) - 2) + [END_RADIUS_METERS]
    body = {"coordinates": [[lng, lat] for lat, lng in points], "instructions": False, "radiuses": radiuses}
    if alternatives:
        body["alternative_routes"] = ALTERNATIVES
    answer = send("POST", DIRECTIONS_URL, "Directions", json=body)
    try:
        routes = [_route(r["geometry"], r["summary"]["distance"], r["summary"]["duration"]) for r in answer["routes"]]
    except (KeyError, IndexError, TypeError, ValueError) as exc:  # IndexError: a cut-off polyline
        raise RoutingError("Directions response is missing the route.") from exc
    if not routes:
        raise RoutingError("Directions response has no route.")
    return routes


def _route(geometry: str, meters, seconds, **kwargs) -> Route:
    points = decode_polyline(geometry)
    if len(points) < 2:
        raise ValueError("a route line needs two points")
    return Route(
        geometry=geometry, distance_miles=float(meters) / METERS_PER_MILE, duration_hours=float(seconds) / 3600,
        points=points, **kwargs,
    )


@dataclass(frozen=True)
class RouteSet:
    routes: list[Route]  # the direct route first
    provider: str
    notices: list[str]


def find_routes(start: Location, finish: Location) -> RouteSet:
    """
    Up to 3 distinct truck routes. Fewer are returned (with a notice) rather than a made-up one. No call when the
    same ends were asked for recently: routes do not depend on the departure time.
    """
    key = _cache_key("routes", f"{start.lat:.4f},{start.lng:.4f};{finish.lat:.4f},{finish.lng:.4f}")
    if (found := cache.get(key)) is None:
        found = _find_routes(start, finish)
        cache.set(key, found, CACHE_SECONDS if found.provider == PROVIDER_ORS else FALLBACK_CACHE_SECONDS)
    return found


def _find_routes(start: Location, finish: Location) -> RouteSet:
    provider, notices = PROVIDER_ORS, []
    try:
        candidates = _ors_candidates(start.point, finish.point)
    except RoutingError as exc:
        if not _ors_down(exc):
            raise
        provider, notices = PROVIDER_OSRM, [OSRM_NOTICE]
        candidates = osrm_routes(start.point, finish.point)
    routes = _distinct(candidates)
    return RouteSet(routes=_numbered(routes), provider=provider, notices=_count_notice(routes) + notices)


def _ors_down(exc: RoutingError) -> bool:
    """No key, a timeout, no answer, over quota (429) or a 5xx. "No route" and other 4xx are real answers."""
    return not isinstance(exc, NoRoute) and (exc.status is None or exc.status == 429 or exc.status >= 500)


def osrm_routes(a: Point, b: Point) -> list[Route]:
    """Car routes from the OSRM demo server: one call, the fastest first, then up to 2 alternatives."""
    url = f"{OSRM_ROUTE_URL}/{a[1]},{a[0]};{b[1]},{b[0]}"
    body = send("GET", url, "OSRM route", auth=False,
                params={"alternatives": 3, "overview": "full", "geometries": "polyline"})
    if body.get("code") != "Ok":
        raise RoutingError(f"OSRM route answered {body.get('code')!r}.")
    try:
        routes = [
            _route(r["geometry"], r["distance"], r["duration"], label=DIRECT if i == 0 else ALTERNATIVE,
                   provider=PROVIDER_OSRM)
            for i, r in enumerate(body["routes"])
        ]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RoutingError("OSRM response is missing the route.") from exc
    if not routes:
        raise RoutingError("OSRM response has no route.")
    return routes


def _ors_candidates(a: Point, b: Point) -> list[Route]:
    direct, calls = None, 0
    if haversine_miles(a, b) <= NATIVE_LIMIT_MILES:  # the straight line only saves a refused call on long trips
        calls += 1  # the alternatives call counts toward the cap, refused or not
        try:
            native = ors_routes([a, b], alternatives=True)
        except NoRoute as exc:
            if exc.code != 2004:  # 2004 here: ORS thinks the route is over 100 km, so use via points instead
                raise
        else:
            if native[0].distance_miles <= NATIVE_LIMIT_MILES:
                return [replace(r, label=DIRECT if i == 0 else ALTERNATIVE) for i, r in enumerate(native)]
            direct = native[0]  # over 100 km by road: keep it as the direct route, add via routes
    if direct is None:
        direct = ors_routes([a, b])[0]
        calls += 1
    return [direct] + _via_routes(a, b, direct, MAX_ORS_CALLS - calls)


def _via_routes(a: Point, b: Point, direct: Route, budget: int) -> list[Route]:
    """
    Up to 2 routes through via points left and right of the straight line, tried in VIA_TRIES order within
    `budget` ORS calls. Each wave asks two via points in parallel: the next one for each side still without a
    route, else that side's next two. Answers are judged in that order, so the result does not depend on which
    call returns first. A route is kept only if it passes the same rules as before: at most 1.4x the direct
    length, at most 5 % doubled back, at most 90 % on a kept road.
    """
    kept, sides_done = [direct], set()
    tries = [(side, along, share) for along, share in VIA_TRIES for side in (1, -1)]
    while tries and budget > 0 and len(kept) < 3:
        waiting = [t for t in tries if t[0] not in sides_done] or tries
        wave = [t for i, t in enumerate(waiting) if t[0] not in {w[0] for w in waiting[:i]}]  # one per side
        wave = (wave + [t for t in waiting if t not in wave])[: min(2, budget)]
        budget -= len(wave)
        for t in wave:
            tries.remove(t)
        vias = [via_point(a, b, share * direct.distance_miles, side, along) for side, along, share in wave]
        with ThreadPoolExecutor(max_workers=2) as pool:
            routes = list(pool.map(lambda via: _try_via(a, via, b), vias))
        for (side, _, _), via, route in zip(wave, vias, routes, strict=True):
            if route and len(kept) < 3 and _acceptable(route, direct, kept):
                kept.append(replace(route, label=_unique(side_label(a, b, via), kept)))
                sides_done.add(side)
    return kept[1:]


def _try_via(a: Point, via: Point, b: Point) -> Route | None:
    try:
        return ors_routes([a, via, b])[0]
    except RoutingError:  # no road near the via point, or a failed call: only this candidate is lost
        return None


def _acceptable(route: Route, direct: Route, kept: list[Route]) -> bool:
    return (
        route.distance_miles <= MAX_DETOUR * direct.distance_miles
        and doubled_back_share(route.points) <= MAX_DOUBLED_BACK
        and not any(overlap_share(route.points, k.points) > MAX_OVERLAP for k in kept)
    )


def _unique(label: str, kept: list[Route]) -> str:
    """A second route on the same side is "Via south 2", so route ids stay unique."""
    return f"{label} 2" if any(k.label == label for k in kept) else label


def _distinct(candidates: list[Route]) -> list[Route]:
    direct, kept = candidates[0], candidates[:1]
    for route in candidates[1:]:
        if route.distance_miles > MAX_DETOUR * direct.distance_miles:
            continue
        if any(overlap_share(route.points, k.points) > MAX_OVERLAP for k in kept):
            continue
        kept.append(route)
    return kept[:3]


def _numbered(routes: list[Route]) -> list[Route]:
    """Native alternatives are numbered after filtering, so the labels have no gaps."""
    numbers = iter(range(1, len(routes)))
    return [replace(r, label=f"{ALTERNATIVE} {next(numbers)}") if r.label == ALTERNATIVE else r for r in routes]


def _count_notice(routes: list[Route]) -> list[str]:
    if len(routes) >= 3:
        return []
    return [f"Only {len(routes)} distinct route{'s' if len(routes) != 1 else ''} found."]
