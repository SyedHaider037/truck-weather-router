"""The heatmap: each corridor cell's risk level for every hour from the departure hour (0) to 48 hours later."""

from __future__ import annotations

from datetime import datetime, timedelta

from .risk import classify
from .weather import Cell, Hourly

HOURS = 48


def levels(cells: list[Cell], weather: dict[Cell, Hourly], start_hour: datetime, load_lb: float) -> list[str]:
    """One string of 49 digits (0 Low ... 4 No Travel) per cell: hour h is the digit at index h. Compact, and the
    browser can switch hours without another request."""
    hours = [start_hour + timedelta(hours=h) for h in range(HOURS + 1)]
    return ["".join(str(classify(*weather[cell][hour], load_lb)) for hour in hours) for cell in cells]
