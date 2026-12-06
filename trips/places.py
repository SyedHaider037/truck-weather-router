"""Resolve a typed location to a point: "lat,lng" or "City, ST" from the local Census table (no API call),
anything else through the ORS geocoder."""

from __future__ import annotations

import csv
import re
from functools import cache
from pathlib import Path

from django.conf import settings

from . import routing

US_STATES = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "  # noqa: SIM905
    "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)
# "Chicago, IL" or "Chicago, IL, USA". Anything else (addresses, ZIP codes, "Chicago Illinois") goes to the geocoder.
CITY_STATE = re.compile(r"^\s*([^,]+?)\s*,\s*([A-Za-z]{2})\s*(?:,\s*(?:USA?|United States))?\s*$", re.IGNORECASE)
LAT_LNG = re.compile(r"^\s*([-+]?\d{1,3}(?:\.\d+)?)\s*,\s*([-+]?\d{1,3}(?:\.\d+)?)\s*$")
# Rough box around the 50 states (Hawaii to Maine, Florida Keys to Alaska); finer checks are left to the router.
US_LAT, US_LNG = (18.0, 72.0), (-180.0, -65.0)
_ABBREVIATIONS = {"st": "saint", "ste": "sainte", "ft": "fort", "mt": "mount"}


def normalize_place(name: str) -> str:
    """Matching key for a town name, as in data/us_places.csv: "St. Louis" and "Saint Louis" become "saintlouis"."""
    text = re.sub(r"[-/]", " ", (name or "").lower())
    text = re.sub(r"[^a-z0-9 ]", "", text)
    return "".join(_ABBREVIATIONS.get(word, word) for word in text.split())


@cache
def us_places() -> dict[tuple[str, str], tuple[float, float]]:
    """Census towns (2026 Gazetteer internal points), loaded once per process. Names are already normalized."""
    with open(Path(settings.BASE_DIR) / "data" / "us_places.csv", newline="", encoding="utf-8") as f:
        return {(row["name"], row["state"]): (float(row["lat"]), float(row["lng"])) for row in csv.DictReader(f)}


def resolve(text: str) -> routing.Location:
    query = " ".join(text.split())
    if point := LAT_LNG.match(query):
        lat, lng = float(point.group(1)), float(point.group(2))
        if not (US_LAT[0] <= lat <= US_LAT[1] and US_LNG[0] <= lng <= US_LNG[1]):
            raise routing.LocationNotFound(f"{query!r} is not in the USA. Coordinates are read as 'lat,lng'.")
        return routing.Location(query=query, lat=lat, lng=lng)
    match = CITY_STATE.match(query)
    if match and match.group(2).upper() in US_STATES:
        point = us_places().get((normalize_place(match.group(1)), match.group(2).upper()))
        if point:
            return routing.Location(query=query, lat=point[0], lng=point[1])
    return routing.geocode(query)  # raises RoutingConfigError when there is no ORS key
