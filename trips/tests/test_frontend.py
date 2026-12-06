"""Django serves the built React app: GET / is its index.html, and WhiteNoise serves its files under /static/."""

from django.core.management import call_command
from django.test import Client, override_settings


def test_the_index_comes_from_the_built_frontend(tmp_path):
    (tmp_path / "index.html").write_text('<script type="module" src="/static/assets/app-1a2b.js"></script>')
    with override_settings(FRONTEND_DIST=tmp_path):
        response = Client().get("/")
    assert response.status_code == 200 and response["Content-Type"].startswith("text/html")
    assert b"/static/assets/app-1a2b.js" in response.content


def test_without_a_build_the_index_says_how_to_make_one(tmp_path):
    with override_settings(FRONTEND_DIST=tmp_path):
        response = Client().get("/")
    assert response.status_code == 404 and b"npm run build" in response.content


def test_a_built_asset_is_served_after_collectstatic(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "assets" / "app-1a2b.js").write_text("console.log('built')")
    with override_settings(STATICFILES_DIRS=[dist], STATIC_ROOT=tmp_path / "static"):
        call_command("collectstatic", interactive=False, verbosity=0)
        response = Client().get("/static/assets/app-1a2b.js")  # a new client, so WhiteNoise reads the new STATIC_ROOT
        missing = Client().get("/static/assets/other.js")
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"console.log('built')"
    assert missing.status_code == 404


def test_pages_send_the_origin_to_other_sites_so_map_tiles_load(tmp_path):
    # OpenStreetMap refuses tiles (403) when the browser sends no Referer, which "same-origin" causes.
    (tmp_path / "index.html").write_text("<html></html>")
    with override_settings(FRONTEND_DIST=tmp_path):
        response = Client().get("/")
    assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
