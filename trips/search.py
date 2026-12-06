"""One search: places, routes, checkpoints, one weather request, risk levels and the ranking, as the API answer."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from . import heatmap, routing
from .checkpoints import Checkpoint, place_checkpoints
from .geo import haversine_miles
from .places import resolve
from .recommend import rank, route_risk, warnings
from .risk import classify
from .weather import cell_of, corridor_cells, get_weather

HEATMAP_HOURS = heatmap.HOURS
FORECAST_DAYS = 16


class SamePlace(ValueError):
    pass


class DepartureOutOfRange(ValueError):
    pass


def forecast_end(now: datetime) -> datetime:
    """The last forecast hour Open-Meteo has: today 00:00 UTC + 16 days - 1 hour."""
    today = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return today + timedelta(days=FORECAST_DAYS, hours=-1)


def hour_floor(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def hour_ceil(moment: datetime) -> datetime:
    floor = hour_floor(moment)
    return floor if floor == moment else floor + timedelta(hours=1)


def search(origin: str, destination: str, departure: datetime, load_lb: float, interval_miles: int,
           now: datetime | None = None) -> dict:
    start, finish = resolve(origin), resolve(destination)
    if haversine_miles(start.point, finish.point) < 0.1:
        raise SamePlace("Origin and destination are the same place.")
    found = routing.find_routes(start, finish)

    start_hour = hour_floor(departure)
    arrival = departure + timedelta(hours=max(r.duration_hours for r in found.routes))
    end_hour = hour_ceil(max(arrival, start_hour + timedelta(hours=HEATMAP_HOURS)))
    if end_hour > forecast_end(now or datetime.now(UTC)):
        raise DepartureOutOfRange("This trip ends after the end of the weather forecast. Choose an earlier departure.")

    per_route = [place_checkpoints(route, interval_miles, departure) for route in found.routes]
    step, cells = corridor_cells([r.points for r in found.routes], [(c.lat, c.lng) for cps in per_route for c in cps])
    weather = get_weather(cells, step, start_hour, end_hour)
    for checkpoint in (c for cps in per_route for c in cps):
        wind, rain, snow = weather[cell_of((checkpoint.lat, checkpoint.lng), step)][checkpoint.forecast_hour]
        checkpoint.wind_mph, checkpoint.rain_in_hr, checkpoint.snow_in_hr = wind, rain, snow
        checkpoint.level = classify(wind, rain, snow, load_lb)

    risks = [route_risk(cps) for cps in per_route]
    ranks = rank([(risk, route.duration_hours) for risk, route in zip(risks, found.routes, strict=True)])
    routes = [
        _route_json(route, risk, position, cps, departure)
        for route, risk, position, cps in zip(found.routes, risks, ranks, per_route, strict=True)
    ]
    best = ranks.index(1)
    return {
        "summary": {
            "recommended_route_id": routes[best]["id"],
            "route_count": len(routes),
            "notices": found.notices + warnings(risks[best]),
            "route_provider": found.provider,
        },
        "routes": routes,
        "heatmap": {
            "grid_step_deg": step,
            "start_hour_utc": utc_text(start_hour),
            "cells": [list(cell) for cell in cells],
            "levels": heatmap.levels(cells, weather, start_hour, load_lb),
        },
    }


def utc_text(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _route_json(route: routing.Route, risk: dict, position: int, cps: list[Checkpoint], departure: datetime) -> dict:
    return {
        "id": route.label.lower().replace(" ", "-"),
        "label": route.label,
        "rank": position,
        "distance_miles": round(route.distance_miles, 1),
        "duration_hours": round(route.duration_hours, 2),
        "arrival_utc": utc_text(departure + timedelta(hours=route.duration_hours)),
        "miles_by_level": {level: round(m, 1) for level, m in risk["miles_by_level"].items()},
        "average_risk": round(risk["average_risk"], 2),
        "geometry": route.geometry,
        "checkpoints": [
            {
                "mile": round(c.mile, 1),
                "lat": round(c.lat, 5),
                "lng": round(c.lng, 5),
                "stretch_miles": round(c.stretch_miles, 2),
                "eta_utc": utc_text(c.eta),
                "forecast_hour_utc": utc_text(c.forecast_hour),
                "wind_mph": c.wind_mph,
                "rain_in_hr": c.rain_in_hr,
                "snow_in_hr": c.snow_in_hr,
                "level": c.level,
            }
            for c in cps
        ],
    }
