from unittest import mock

import pytest
from django.test import override_settings

from trips import places, routing
from trips.places import normalize_place, resolve


def test_city_and_state_come_from_the_local_table_without_a_call():
    with mock.patch.object(routing.requests, "request") as call:
        dallas = resolve("  dallas ,  tx ")
        st_louis = resolve("St. Louis, MO, USA")
    call.assert_not_called()
    assert (round(dallas.lat), round(dallas.lng)) == (33, -97)
    assert (round(st_louis.lat), round(st_louis.lng)) == (39, -90)


def test_lat_lng_is_read_as_is():
    place = resolve("32.78, -96.80")
    assert (place.lat, place.lng) == (32.78, -96.8)


@pytest.mark.parametrize("text", ["51.5, -0.12", "-33.9, 151.2"])
def test_coordinates_outside_the_usa_are_refused(text):
    with pytest.raises(routing.LocationNotFound):
        resolve(text)


def test_other_text_goes_to_the_geocoder():
    found = routing.Location("1600 Main St, Dallas", 32.78, -96.79)
    with mock.patch.object(places.routing, "geocode", return_value=found) as geocode:
        assert resolve("1600 Main St, Dallas") is found
        assert resolve("Nowhereville, TX") is found  # a "City, ST" missing from the table is geocoded too
    assert [c.args[0] for c in geocode.call_args_list] == ["1600 Main St, Dallas", "Nowhereville, TX"]


def test_free_text_without_an_ors_key_is_a_config_error():
    with override_settings(ORS_API_KEY=""), pytest.raises(routing.RoutingConfigError):
        resolve("Space Center Houston")


def test_normalize_place():
    assert normalize_place("St. Louis") == normalize_place("Saint Louis") == "saintlouis"
    assert normalize_place("Winston-Salem") == "winstonsalem"
