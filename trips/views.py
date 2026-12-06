from __future__ import annotations

import logging
import math
from datetime import UTC, datetime, timedelta

from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import APIException
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from .routing import LocationNotFound, NoRoute, RoutingConfigError, RoutingError, RoutingTimeout
from .search import HEATMAP_HOURS, DepartureOutOfRange, SamePlace, forecast_end, search
from .weather import WeatherBusy, WeatherError, WeatherTimeout

logger = logging.getLogger(__name__)

MAX_LOCATION_LENGTH = 200
MAX_LOAD_LB = 80_000
INTERVALS = (10, 25, 50)
DEFAULT_INTERVAL = 25
PAST_GRACE = timedelta(minutes=15)  # the form defaults to "now", which is a little in the past once sent


class InvalidRequest(ValueError):
    pass


def error(http_status: int, code: str, message: str, **headers) -> Response:
    return Response({"error": {"code": code, "message": message}}, status=http_status, headers=headers or None)


def _location(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InvalidRequest(f"'{key}' is required and must be a non-empty string.")
    if len(value) > MAX_LOCATION_LENGTH:
        raise InvalidRequest(f"'{key}' must be at most {MAX_LOCATION_LENGTH} characters.")
    return value.strip()


def _departure(data: dict) -> datetime:
    value = data.get("departure")
    try:
        departure = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        departure = None
    if departure is None or departure.tzinfo is None:
        raise InvalidRequest("'departure' must be an ISO 8601 date and time with an offset, "
                             "e.g. 2026-12-08T12:00:00-06:00.")
    return departure.astimezone(UTC)


def _load(data: dict) -> float:
    value = data.get("load_lb")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not 1 <= value <= MAX_LOAD_LB:
        raise InvalidRequest(f"'load_lb' must be a number from 1 to {MAX_LOAD_LB:,}.")
    return float(value)


def _interval(data: dict) -> int:
    value = data.get("interval_miles", DEFAULT_INTERVAL)
    if isinstance(value, bool) or value not in INTERVALS:
        raise InvalidRequest("'interval_miles' must be 10, 25 or 50.")
    return int(value)


def _check_departure(departure: datetime, now: datetime) -> None:
    """Checked before any API call. search() also checks the trip itself ends within the forecast."""
    if departure < now - PAST_GRACE:
        raise DepartureOutOfRange("The departure is in the past.")
    if departure + timedelta(hours=HEATMAP_HOURS) > forecast_end(now):
        raise DepartureOutOfRange("The departure is too far ahead: the forecast covers 16 days, and the heatmap "
                                  "needs the 48 hours after departure.")


@api_view(["POST"])
@parser_classes([JSONParser])
def search_view(request: Request) -> Response:
    """
    POST /api/search/  {"origin": "Dallas, TX", "destination": "Houston, TX",
                        "departure": "2026-12-08T12:00:00-06:00", "load_lb": 35000, "interval_miles": 25}

    Up to 3 routes with checkpoints, ETAs and risk levels, ranked, the best one recommended.
    """
    try:
        if not isinstance(request.data, dict):
            raise InvalidRequest("Request body must be a JSON object.")
        data = request.data
        origin, destination = _location(data, "origin"), _location(data, "destination")
        departure, load_lb, interval = _departure(data), _load(data), _interval(data)
        now = datetime.now(UTC)
        _check_departure(departure, now)
        return Response(search(origin, destination, departure, load_lb, interval, now=now))
    except (InvalidRequest, SamePlace) as exc:
        return error(status.HTTP_400_BAD_REQUEST, "INVALID_REQUEST", str(exc))
    except LocationNotFound as exc:
        return error(status.HTTP_422_UNPROCESSABLE_ENTITY, "LOCATION_NOT_FOUND", str(exc))
    except NoRoute as exc:
        return error(status.HTTP_422_UNPROCESSABLE_ENTITY, "NO_ROUTE", str(exc))
    except DepartureOutOfRange as exc:
        return error(status.HTTP_422_UNPROCESSABLE_ENTITY, "DEPARTURE_OUT_OF_RANGE", str(exc))
    except (RoutingTimeout, WeatherTimeout):
        return error(status.HTTP_504_GATEWAY_TIMEOUT, "UPSTREAM_TIMEOUT", "A routing or weather service timed out. "
                     "Try again.")
    except RoutingConfigError:  # routing falls back to OSRM without a key, so only geocoding free text gets here
        logger.warning("ORS_API_KEY is not set; free-text locations cannot be geocoded.")
        return error(status.HTTP_503_SERVICE_UNAVAILABLE, "GEOCODER_UNAVAILABLE",
                     'This server has no geocoder key. Write locations as "City, ST" or "lat,lng".')
    except WeatherBusy as exc:  # the message says whether Open-Meteo's minute or hour/day limit was hit
        return error(status.HTTP_503_SERVICE_UNAVAILABLE, "WEATHER_BUSY", str(exc), **{"Retry-After": "60"})
    except (RoutingError, WeatherError) as exc:
        logger.warning("Upstream service failed: %s", exc)  # never contains the key: it is only sent as a header
        return error(status.HTTP_502_BAD_GATEWAY, "UPSTREAM_ERROR",
                     "A routing or weather service failed or is over its quota. Try again later.")
    except APIException:
        raise  # bad JSON, wrong media type: shaped by trips.api_errors
    except Exception:
        logger.exception("Unexpected error during a search")
        return error(status.HTTP_500_INTERNAL_SERVER_ERROR, "INTERNAL_ERROR", "Unexpected server error.")
