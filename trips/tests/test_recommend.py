from datetime import UTC, datetime

import pytest

from trips.checkpoints import Checkpoint
from trips.recommend import rank, route_risk, warnings

NOW = datetime(2026, 12, 8, 12, tzinfo=UTC)


def checkpoints(*pairs):
    """(stretch_miles, level) pairs."""
    return [Checkpoint(mile=0, lat=0, lng=0, stretch_miles=m, eta=NOW, forecast_hour=NOW, level=lv) for m, lv in pairs]


def risk(low=0.0, moderate=0.0, high=0.0, severe=0.0, no_travel=0.0, average=0.0):
    return {"miles_by_level": {"low": low, "moderate": moderate, "high": high, "severe": severe,
                               "no_travel": no_travel}, "average_risk": average}


def test_route_risk_sums_stretches_and_weights_the_average_by_miles():
    result = route_risk(checkpoints((12.5, 0), (25, 2), (25, 4), (7.2, 3)))
    assert result["miles_by_level"] == {"low": 12.5, "moderate": 0, "high": 25, "severe": 7.2, "no_travel": 25}
    assert result["average_risk"] == pytest.approx((25 * 2 + 25 * 4 + 7.2 * 3) / 69.7)


def test_any_no_travel_loses_to_none_whatever_else():
    clean = risk(severe=100, high=100, average=3)
    blocked = risk(no_travel=0.5, average=0.01)
    assert rank([(blocked, 1), (clean, 9)]) == [2, 1]


def test_fewer_no_travel_miles_wins_between_two_blocked_routes():
    assert rank([(risk(no_travel=10), 1), (risk(no_travel=5, severe=50), 2)]) == [2, 1]


def test_severe_miles_decide_next():
    assert rank([(risk(severe=10, high=0), 1), (risk(severe=5, high=100), 2)]) == [2, 1]


def test_high_miles_decide_when_severe_ties():
    assert rank([(risk(severe=5, high=12.5), 1), (risk(severe=5, high=5), 2)]) == [2, 1]


def test_average_risk_decides_when_miles_tie():
    assert rank([(risk(high=5, average=0.40), 1), (risk(high=5, average=0.30), 2)]) == [2, 1]


def test_drive_time_decides_last():
    assert rank([(risk(high=5, average=0.3), 4.6), (risk(high=5, average=0.3), 4.5)]) == [2, 1]


def test_rounding_noise_does_not_decide():
    # 0.04 more High miles and 0.004 more average risk are a tie, so the faster route wins.
    assert rank([(risk(high=5.04, average=0.304), 4.5), (risk(high=5.0, average=0.300), 4.6)]) == [1, 2]


def test_a_warning_when_the_best_route_still_has_no_travel_miles():
    assert warnings(risk(no_travel=0.1)) == ["The recommended route still has No Travel miles."]
    assert warnings(risk(severe=50)) == []
