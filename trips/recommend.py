"""Per-route risk totals and the ranking: fewest No Travel, Severe, High miles, lowest average risk, fastest."""

from __future__ import annotations

from .checkpoints import Checkpoint
from .risk import HIGH, NO_TRAVEL, SEVERE

LEVEL_KEYS = ("low", "moderate", "high", "severe", "no_travel")  # index = level
NO_TRAVEL_WARNING = "The recommended route still has No Travel miles."


def route_risk(checkpoints: list[Checkpoint]) -> dict:
    """Miles at each level (the checkpoints' stretches) and the mile-weighted average of the level values (0-4)."""
    miles = [0.0] * len(LEVEL_KEYS)
    for c in checkpoints:
        miles[c.level] += c.stretch_miles
    total = sum(miles)
    return {
        "miles_by_level": dict(zip(LEVEL_KEYS, miles, strict=True)),
        "average_risk": sum(level * m for level, m in enumerate(miles)) / total if total else 0.0,
    }


def ranking_key(risk: dict, duration_hours: float) -> tuple:
    """No Travel miles first (any beats none), then Severe, High, average risk and drive time. Miles are compared
    at 0.1 mile and the average at 0.01, so rounding noise does not decide."""
    miles = risk["miles_by_level"]
    return (
        round(miles[LEVEL_KEYS[NO_TRAVEL]], 1),
        round(miles[LEVEL_KEYS[SEVERE]], 1),
        round(miles[LEVEL_KEYS[HIGH]], 1),
        round(risk["average_risk"], 2),
        duration_hours,
    )


def rank(entries: list[tuple[dict, float]]) -> list[int]:
    """The 1-based rank of each (risk, duration_hours) entry, in the given order. Full ties keep the given order."""
    order = sorted(range(len(entries)), key=lambda i: ranking_key(*entries[i]))
    ranks = [0] * len(entries)
    for position, i in enumerate(order, start=1):
        ranks[i] = position
    return ranks


def warnings(best: dict) -> list[str]:
    return [NO_TRAVEL_WARNING] if best["miles_by_level"]["no_travel"] > 0 else []
