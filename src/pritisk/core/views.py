from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.views.decorators.http import require_safe


@require_safe
def robots_txt(request: HttpRequest) -> HttpResponse:
    """Keep crawlers out: nothing here is meant to be found."""
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")
