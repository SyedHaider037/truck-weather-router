"""Settings for pytest: the real settings plus a throwaway secret key."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-not-a-secret")

from config.settings import *

# Pin what tests rely on, whatever a developer's .env says, and never use a real ORS key.
DEBUG = False
ORS_API_KEY = ""
ORS_TIMEOUT_SECONDS = 15
STATIC_ROOT = None  # no collected build in tests (the serving test collects into its own folder)
