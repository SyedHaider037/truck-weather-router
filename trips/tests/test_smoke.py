from django.apps import apps
from django.urls import get_resolver


def test_trips_app_is_installed():
    assert apps.is_installed("trips")


def test_url_conf_loads():
    assert get_resolver().url_patterns is not None
