"""The risk table, at every boundary in the PRD (lower bound included, upper bound excluded, two exceptions)."""

import pytest

from trips.risk import HIGH, LOW, MODERATE, NO_TRAVEL, SEVERE, classify, rain_level, snow_level, wind_level


@pytest.mark.parametrize("mph, level", [
    (0, LOW), (24.9, LOW),
    (25, MODERATE), (34.9, MODERATE),
    (35, HIGH), (44.9, HIGH),
    (45, SEVERE), (54.9, SEVERE),
    (55, NO_TRAVEL), (80, NO_TRAVEL),
])
def test_wind(mph, level):
    assert wind_level(mph) == level


@pytest.mark.parametrize("inches, level", [
    (0, LOW), (0.09, LOW),
    (0.10, MODERATE), (0.24, MODERATE),
    (0.25, HIGH), (0.49, HIGH),
    (0.50, SEVERE), (0.99, SEVERE),
    (1.00, SEVERE),  # exception: No Travel is > 1.00
    (1.01, NO_TRAVEL), (2.5, NO_TRAVEL),
])
def test_rain(inches, level):
    assert rain_level(inches) == level


@pytest.mark.parametrize("inches, level", [
    (0, LOW), (0.49, LOW),
    (0.5, MODERATE), (0.99, MODERATE),
    (1.0, HIGH), (1.99, HIGH),
    (2.0, SEVERE), (2.99, SEVERE),
    (3.0, SEVERE),  # exception: No Travel is > 3.0
    (3.01, NO_TRAVEL), (5, NO_TRAVEL),
])
def test_snow(inches, level):
    assert snow_level(inches) == level


def test_a_checkpoint_takes_the_worst_of_wind_rain_and_snow():
    assert classify(wind_mph=10, rain_in=0.3, snow_in=0, load_lb=1000) == HIGH
    assert classify(wind_mph=30, rain_in=0, snow_in=2.5, load_lb=1000) == SEVERE
    assert classify(wind_mph=46, rain_in=0.1, snow_in=0.6, load_lb=1000) == SEVERE
    assert classify(wind_mph=0, rain_in=0, snow_in=0, load_lb=1000) == LOW


# Load rules: they only raise a level, and "greater than" a load is strict.
@pytest.mark.parametrize("wind, load, level", [
    (55, 0, NO_TRAVEL), (55, 1, NO_TRAVEL), (60, 80_000, NO_TRAVEL),  # wind >= 55: any load
    (45, 30_000, SEVERE), (45, 30_001, NO_TRAVEL),
    (54.9, 30_000, SEVERE), (54.9, 30_001, NO_TRAVEL),
    (35, 40_000, HIGH), (35, 40_001, SEVERE),
    (44.9, 40_000, HIGH), (44.9, 40_001, SEVERE),
    (44.9, 35_000, HIGH),  # 35-44 mph only rises above 40,000 lb
    (34.9, 80_000, MODERATE),  # below 35 mph the load does not matter
])
def test_load_rules(wind, load, level):
    assert classify(wind_mph=wind, rain_in=0, snow_in=0, load_lb=load) == level


def test_a_load_rule_never_lowers_a_level():
    # Rain already makes this No Travel; the 35-44 mph rule (Severe) must not lower it.
    assert classify(wind_mph=40, rain_in=1.5, snow_in=0, load_lb=45_000) == NO_TRAVEL
    # Snow is Severe; a light load adds nothing and takes nothing away.
    assert classify(wind_mph=40, rain_in=0, snow_in=2.5, load_lb=1_000) == SEVERE
