"""
Weather along the routes from Open-Meteo. The weather points are the grid cells the routes cross: one cell size
for the whole search, the finest that keeps the count within the free-quota cap (each point counts as one call).
"""

from __future__ import annotations

import math

from .geo import Point, sample_every

GRID_STEPS = (0.1, 0.25, 0.5, 1.0)  # degrees: ~7, ~17, ~35 and ~69 miles of latitude
MAX_POINTS = 250  # Open-Meteo allows 600 calls a minute; this leaves room for 2 searches

Cell = tuple[float, float]  # the cell's centre (lat, lng)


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
