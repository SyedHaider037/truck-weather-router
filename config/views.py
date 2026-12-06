"""GET /: the built React app's index.html. Its scripts and styles are served by WhiteNoise under /static/."""

from django.conf import settings
from django.http import HttpResponse, HttpResponseNotFound
from django.views.decorators.http import require_GET


@require_GET
def index(request):
    page = settings.FRONTEND_DIST / "index.html"
    if not page.is_file():
        return HttpResponseNotFound("The frontend is not built: run npm run build in frontend/.", content_type="text/plain")
    return HttpResponse(page.read_bytes(), content_type="text/html; charset=utf-8")
