"""Django settings for the weather-aware truck routing API."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")  # real environment variables win over .env


def env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    raise ImproperlyConfigured(f"{name} must be true or false, got {raw!r}.")


def env_positive_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        value = float("nan")
    if not value > 0:  # also rejects NaN
        raise ImproperlyConfigured(f"{name} must be a positive number, got {raw!r}.")
    return value


DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is required when DJANGO_DEBUG is off.")
    SECRET_KEY = "django-insecure-local-debug-only"

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
if render_host := os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip():  # Render sets it: the app's .onrender.com name
    ALLOWED_HOSTS.append(render_host)

# OpenRouteService. A missing key fails only the requests that need it (routing falls back to OSRM), not startup.
ORS_API_KEY = os.environ.get("ORS_API_KEY", "")
ORS_TIMEOUT_SECONDS = env_positive_float("ORS_TIMEOUT_SECONDS", 15)

# No admin, auth, sessions or models: the API is stateless.
INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "rest_framework",
    "trips",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # the built React app under /static/
    "django.middleware.gzip.GZipMiddleware",  # Chicago to Dallas at 10 mi: 152 KB -> 67 KB
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# The built React app (npm run build in frontend/). GET / returns its index.html; collectstatic copies its files to
# STATIC_ROOT, where WhiteNoise serves them. A fresh clone has no build yet, so the folder is only added once it exists.
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [FRONTEND_DIST] if FRONTEND_DIST.is_dir() else []
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Django's default "same-origin" sends no Referer to other sites, and OpenStreetMap then refuses the map tiles (403).
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DATABASES: dict = {}

REST_FRAMEWORK = {
    # No auth app is installed, so DRF must not try to build a user.
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "trips.api_errors.exception_handler",
    # 6 searches a minute per visitor keep the free weather quota (600 points a minute) for everyone.
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "6/min"},
    # shortcut: the visitor is REMOTE_ADDR, so X-Forwarded-For cannot be spoofed to dodge the limit; behind a
    # reverse proxy every visitor shares the proxy's IP, so set NUM_PROXIES to the number of proxies there.
    "NUM_PROXIES": 0,
}

# The app's own warnings (e.g. an Open-Meteo refusal) go to stdout, where the host's log viewer shows them.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"stdout": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout"}},
    "loggers": {"trips": {"handlers": ["stdout"], "level": "INFO"}},
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True
