from unittest import mock

from django.conf import settings
from rest_framework.test import APIClient

from trips import views

from .test_views import URL, body


def test_the_seventh_search_in_a_minute_is_refused_in_our_shape():
    assert settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] == {"anon": "6/min"}
    client = APIClient()
    with mock.patch.object(views, "search", return_value={}):
        codes = [client.post(URL, body(), format="json").status_code for _ in range(7)]
        refused = client.post(URL, body(), format="json")
    assert codes == [200] * 6 + [429]
    assert refused.json()["error"]["code"] == "RATE_LIMITED"
    assert refused.json()["error"]["message"].startswith("Too many searches from this address. Try again in")
    assert int(refused["Retry-After"]) > 0


def test_another_address_is_not_refused():
    with mock.patch.object(views, "search", return_value={}):
        for _ in range(6):
            APIClient().post(URL, body(), format="json", REMOTE_ADDR="10.0.0.1")
        assert APIClient().post(URL, body(), format="json", REMOTE_ADDR="10.0.0.2").status_code == 200
