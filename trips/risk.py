"""
Weather risk for one checkpoint (docs/ARCHITECTURE.md, PRD risk table). Each band includes its lower bound and
excludes its upper bound, except rain 1.00 and snow 3.0, which are still Severe (No Travel is strictly above).
"""

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)
LEVEL_NAMES = ("Low", "Moderate", "High", "Severe", "No Travel")


def wind_level(mph: float) -> int:
    """Sustained wind speed at 10 m, not gusts."""
    if mph >= 55:
        return NO_TRAVEL
    if mph >= 45:
        return SEVERE
    if mph >= 35:
        return HIGH
    if mph >= 25:
        return MODERATE
    return LOW


def rain_level(inches_per_hour: float) -> int:
    if inches_per_hour > 1.00:
        return NO_TRAVEL
    if inches_per_hour >= 0.50:
        return SEVERE
    if inches_per_hour >= 0.25:
        return HIGH
    if inches_per_hour >= 0.10:
        return MODERATE
    return LOW


def snow_level(inches_per_hour: float) -> int:
    if inches_per_hour > 3.0:
        return NO_TRAVEL
    if inches_per_hour >= 2.0:
        return SEVERE
    if inches_per_hour >= 1.0:
        return HIGH
    if inches_per_hour >= 0.5:
        return MODERATE
    return LOW


def classify(wind_mph: float, rain_in: float, snow_in: float, load_lb: float) -> int:
    """The worst of wind, rain and snow, raised (never lowered) by the load rules. Load limits are strict (>)."""
    level = max(wind_level(wind_mph), rain_level(rain_in), snow_level(snow_in))
    if 45 <= wind_mph < 55 and load_lb > 30_000:
        level = max(level, NO_TRAVEL)
    elif 35 <= wind_mph < 45 and load_lb > 40_000:
        level = max(level, SEVERE)
    return level  # wind >= 55 is already No Travel for any load
