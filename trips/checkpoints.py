"""Checkpoints along a route: where, how many miles each one stands for, and when the truck gets there."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from .geo import cumulative_miles, point_at
from .routing import Route

END_GAP_MILES = 0.05  # an interval point closer than this to the destination would duplicate it


@dataclass
class Checkpoint:
    mile: float
    lat: float
    lng: float
    stretch_miles: float  # from halfway back to halfway forward, so a route's stretches add up to its length
    eta: datetime
    forecast_hour: datetime  # the forecast hour nearest the ETA
    wind_mph: float | None = None
    rain_in_hr: float | None = None
    snow_in_hr: float | None = None
    level: int | None = None


def nearest_hour(moment: datetime) -> datetime:
    """The nearest whole UTC hour (an offset like +05:30 must not leave a half-hour behind)."""
    return (moment.astimezone(UTC) + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)


def place_checkpoints(route: Route, interval_miles: float, departure: datetime) -> list[Checkpoint]:
    """
    Checkpoints at mile 0, every `interval_miles`, and the destination. ETA = departure + route duration x
    (miles so far / total miles): nonstop driving at the router's average speed.
    """
    total = route.distance_miles
    miles = [k * interval_miles for k in range(int(total // interval_miles) + 1) if k * interval_miles < total - END_GAP_MILES]
    miles.append(total)
    cum = cumulative_miles(route.points)
    scale = cum[-1] / total if total else 0.0  # the drawn line and the router's mileage differ slightly
    checkpoints = []
    for i, mile in enumerate(miles):
        lat, lng = point_at(route.points, cum, mile * scale)
        back = (miles[i - 1] + mile) / 2 if i > 0 else 0.0
        forward = (mile + miles[i + 1]) / 2 if i < len(miles) - 1 else total
        eta = departure + timedelta(hours=route.duration_hours * (mile / total if total else 0.0))
        checkpoints.append(Checkpoint(mile=mile, lat=lat, lng=lng, stretch_miles=forward - back, eta=eta,
                                      forecast_hour=nearest_hour(eta)))
    return checkpoints
