"""DRF errors raised outside the view's own handling (bad JSON, wrong method or media type), in our error shape."""

from rest_framework.exceptions import ParseError, Throttled
from rest_framework.views import exception_handler as drf_exception_handler


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)  # also sets the Retry-After header for Throttled
    if response is not None:
        if isinstance(exc, Throttled):
            wait = f" Try again in {int(exc.wait) + 1} seconds." if exc.wait else ""
            code, message = "RATE_LIMITED", f"Too many searches from this address.{wait}"
        elif isinstance(exc, ParseError):
            code, message = "INVALID_REQUEST", "Request body is not valid JSON."
        elif response.status_code == 415:
            code, message = "INVALID_REQUEST", "Send the body as JSON (Content-Type: application/json)."
        else:
            code, message = exc.default_code.upper(), str(getattr(exc, "detail", exc))
        response.data = {"error": {"code": code, "message": message}}
    return response
