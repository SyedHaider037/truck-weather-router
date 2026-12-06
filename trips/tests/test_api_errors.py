from django.conf import settings
from rest_framework.exceptions import MethodNotAllowed, ParseError, UnsupportedMediaType

from trips.api_errors import exception_handler


def test_the_handler_is_installed():
    assert settings.REST_FRAMEWORK["EXCEPTION_HANDLER"] == "trips.api_errors.exception_handler"


def test_bad_json_is_an_invalid_request():
    response = exception_handler(ParseError("JSON parse error - Expecting value"), {})
    assert response.status_code == 400
    assert response.data == {"error": {"code": "INVALID_REQUEST", "message": "Request body is not valid JSON."}}


def test_a_wrong_media_type_asks_for_json():
    response = exception_handler(UnsupportedMediaType("text/plain"), {})
    assert response.status_code == 415
    assert response.data["error"]["code"] == "INVALID_REQUEST"
    assert "application/json" in response.data["error"]["message"]


def test_other_drf_errors_keep_their_status_in_our_shape():
    response = exception_handler(MethodNotAllowed("GET"), {})
    assert response.status_code == 405
    assert response.data == {"error": {"code": "METHOD_NOT_ALLOWED", "message": 'Method "GET" not allowed.'}}


def test_non_drf_errors_are_left_alone():
    assert exception_handler(ValueError("boom"), {}) is None
