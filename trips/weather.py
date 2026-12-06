"""
Weather along the routes from Open-Meteo. The weather points are the grid cells the routes cross: one cell size
for the whole search, the finest that keeps the count within the free-quota cap (each point counts as one call).
"""

from __future__ import annotations

import logging
import math
from datetime import UTC, datetime, timedelta

import requests
from django.core.cache import cache

from .geo import Point, sample_every

logger = logging.getLogger(__name__)

GRID_STEPS = (0.1, 0.25, 0.5, 1.0)  # degrees: ~7, ~17, ~35 and ~69 miles of latitude
MAX_POINTS = 250  # Open-Meteo allows 600 calls a minute; this leaves room for 2 searches

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 20  # one request for up to 250 points takes a few seconds
HOUR_FORMAT = "%Y-%m-%dT%H:%M"
CACHE_SECONDS = 30 * 60
BUSY_MINUTE = "The weather service is busy. Try again in a minute."
BUSY_LONGER = "The free weather service has reached its limit for now. Try again later."

Cell = tuple[float, float]  # the cell's centre (lat, lng)
Hourly = dict[datetime, tuple[float, float, float]]  # UTC hour -> (wind mph, rain in/hr, snow in/hr)


class WeatherError(RuntimeError):
    pass


class WeatherBusy(WeatherError):
    """Open-Meteo answered 429: its minute, hour or day limit is used up."""


class WeatherTimeout(WeatherError):
    pass


def cell_of(point: Point, step: float) -> Cell:
    """The centre of the grid cell holding `point` (floor(x + 0.5) rounds -96.65 the same way as 96.65)."""
    return tuple(round(math.floor(v / step + 0.5) * step, 4) for v in point)


def corridor_cells(lines: list[list[Point]], points: list[Point]) -> tuple[float, list[Cell]]:
    """
    The grid step and the cells crossed by `lines` (sampled every mile) or holding one of `points` (checkpoints),
    at the finest step with at most MAX_POINTS cells.
    """
    samples = [p for line in lines for p in sample_every(line, 1.0)] + list(points)
    for step in GRID_STEPS:
        cells = sorted({cell_of(p, step) for p in samples})
        if len(cells) <= MAX_POINTS:
            break
    # shortcut: at 1.0 degree even 3 coast-to-coast routes stay near 200 cells; a bigger step if that ever fails
    return step, cells


def get_weather(cells: list[Cell], step: float, start_hour: datetime, end_hour: datetime) -> dict[Cell, Hourly]:
    """
    Hourly forecast for every cell, from the cache where a cell's stored series covers all the hours, and from one
    Open-Meteo request for the rest (none if all are cached). Each fetched series is kept for 30 minutes.
    """
    hours = int((end_hour - start_hour) / timedelta(hours=1)) + 1
    needed = [start_hour + timedelta(hours=h) for h in range(hours)]
    keys = {cell: f"wx:{step:g}:{cell[0]:g}:{cell[1]:g}" for cell in cells}
    cached = cache.get_many(list(keys.values()))
    result = {cell: cached[key] for cell, key in keys.items() if key in cached and all(h in cached[key] for h in needed)}
    missing = [cell for cell in cells if cell not in result]
    if missing:
        fetched = fetch(missing, start_hour, end_hour)
        cache.set_many({keys[cell]: series for cell, series in fetched.items()}, CACHE_SECONDS)
        result.update(fetched)
    return result


def fetch(cells: list[Cell], start_hour: datetime, end_hour: datetime) -> dict[Cell, Hourly]:
    """
    Hourly forecast for every cell from `start_hour` to `end_hour` (UTC, both included), in ONE request. POST,
    because a GET URL for a few hundred points is refused (414).
    """
    params = {
        "latitude": ",".join(f"{lat:g}" for lat, _ in cells),
        "longitude": ",".join(f"{lng:g}" for _, lng in cells),
        "hourly": "wind_speed_10m,rain,showers,snowfall",  # sustained wind at 10 m, not gusts
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",  # rain and snowfall both in inches (snowfall would be cm otherwise)
        "timezone": "GMT",
        "start_hour": start_hour.astimezone(UTC).strftime(HOUR_FORMAT),
        "end_hour": end_hour.astimezone(UTC).strftime(HOUR_FORMAT),
    }
    try:
        resp = requests.post(OPEN_METEO_URL, data=params, timeout=TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise WeatherTimeout("The weather service timed out.") from exc
    except requests.RequestException as exc:
        raise WeatherError(f"Weather request failed: {exc.__class__.__name__}.") from exc
    try:
        body = resp.json()
    except ValueError:
        body = None
    if resp.status_code != 200:
        reason = str(body.get("reason") or "")[:200] if isinstance(body, dict) else ""
        # Which Open-Meteo limit (minute, hour or day) was hit shows only in this reason; no key is ever sent there.
        logger.warning("Open-Meteo answered HTTP %s for %d points: %s", resp.status_code, len(cells),
                       reason or "no reason given")
        if resp.status_code == 429:  # Open-Meteo's reasons: "Minutely ...", "Hourly ..." or "Daily API request limit"
            longer = any(word in reason.lower() for word in ("hour", "daily"))
            raise WeatherBusy(BUSY_LONGER if longer else BUSY_MINUTE)
        raise WeatherError(f"Weather service returned HTTP {resp.status_code}: {reason or 'no reason given'}.")
    locations = body if isinstance(body, list) else [body]  # one location comes back as a plain object
    if len(locations) != len(cells):
        raise WeatherError("Weather response has the wrong number of locations.")
    hours = int((end_hour - start_hour) / timedelta(hours=1)) + 1
    return {cell: _hourly(location, hours) for cell, location in zip(cells, locations, strict=True)}


def _hourly(location, hours: int) -> Hourly:
    try:
        h = location["hourly"]
        rows = zip(h["time"], h["wind_speed_10m"], h["rain"], h["showers"], h["snowfall"], strict=True)
        series = {
            datetime.strptime(t, HOUR_FORMAT).replace(tzinfo=UTC): (float(w), round(float(r) + float(sh), 3), float(sn))
            for t, w, r, sh, sn in rows  # rain rate = rain + convective showers, rounded to the data's precision
        }
    except (KeyError, TypeError, ValueError) as exc:  # TypeError: a null value
        raise WeatherError("Weather response is missing hourly values.") from exc
    if len(series) != hours:
        raise WeatherError("Weather response is missing hours.")
    return series
