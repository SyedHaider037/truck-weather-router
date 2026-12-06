"""OpenRouteService (api.heigit.org) client for truck routes (driving-hgv) and geocoding."""

from __future__ import annotations

from dataclasses import dataclass, field

import requests
from django.conf import settings

from .geo import Point, decode_polyline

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
        raise RoutingError(f"{what} returned HTTP {resp.status_code}.", status=resp.status_code, code=code)
    if not isinstance(body, dict):
        raise RoutingError(f"{what} returned invalid JSON.")
    return body


def geocode(text: str) -> Location:
    """Free text to a point in the USA: one Pelias call."""
    features = send(
        "GET", GEOCODE_URL, "Geocoding", params={"text": text, "boundary.country": "USA", "size": 1}
    ).get("features") or []
    coords = ((features[0].get("geometry") or {}).get("coordinates") or []) if features else []
    props = (features[0].get("properties") or {}) if features else {}
    # "fallback": Pelias matched only part of the text, e.g. "Toronto, Canada" -> Toronto, OH. Not the place asked for.
    if len(coords) != 2 or props.get("match_type") == "fallback":
        raise LocationNotFound(f"Could not find {text!r} in the USA.")
    return Location(query=text, lat=float(coords[1]), lng=float(coords[0]))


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
