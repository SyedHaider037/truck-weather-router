import runpy
from pathlib import Path

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from config.settings import env_bool, env_positive_float


def load_settings():
    """Run config/settings.py afresh (real environment variables win over any .env)."""
    return runpy.run_path(str(Path(settings.BASE_DIR) / "config" / "settings.py"))


def test_tests_use_pinned_values():
    assert settings.DEBUG is False
    assert settings.ORS_API_KEY == ""


@pytest.mark.parametrize("raw, expected", [("", True), ("false", False), ("0", False), ("TRUE", True), ("on", True)])
def test_env_bool(monkeypatch, raw, expected):
    monkeypatch.setenv("X_FLAG", raw)
    assert env_bool("X_FLAG", True) is expected


def test_env_bool_rejects_junk(monkeypatch):
    monkeypatch.setenv("X_FLAG", "maybe")
    with pytest.raises(ImproperlyConfigured):
        env_bool("X_FLAG", True)


@pytest.mark.parametrize("raw", ["0", "-5", "abc", "nan"])
def test_env_positive_float_rejects_bad_values(monkeypatch, raw):
    monkeypatch.setenv("X_NUM", raw)
    with pytest.raises(ImproperlyConfigured):
        env_positive_float("X_NUM", 1)


def test_env_positive_float_reads_value(monkeypatch):
    monkeypatch.setenv("X_NUM", "12.5")
    assert env_positive_float("X_NUM", 1) == 12.5


def test_startup_is_refused_without_a_secret_key_when_debug_is_off(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "")
    monkeypatch.setenv("DJANGO_DEBUG", "false")
    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECRET_KEY"):
        load_settings()


def test_a_bad_ors_timeout_is_refused(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "x")
    monkeypatch.setenv("ORS_TIMEOUT_SECONDS", "soon")
    with pytest.raises(ImproperlyConfigured, match="ORS_TIMEOUT_SECONDS"):
        load_settings()


def test_allowed_hosts_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "x")
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", " example.com , localhost ")
    assert load_settings()["ALLOWED_HOSTS"] == ["example.com", "localhost"]


def test_the_render_host_name_is_allowed(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "x")
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "localhost")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "truck-weather.onrender.com")
    assert load_settings()["ALLOWED_HOSTS"] == ["localhost", "truck-weather.onrender.com"]
