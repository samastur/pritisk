from __future__ import annotations

import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST, require_safe

from pritisk.accounts.auth import current_user
from pritisk.readings.forms import ConfirmImportForm, ImportForm
from pritisk.readings.models import Reading
from pritisk.readings.transfer import (
    Kind,
    export_readings,
    plan_import,
    run_import,
)


@login_required
@require_safe
def dashboard(request: HttpRequest) -> HttpResponse:
    """Serve the page; its scripts fetch the readings from the API."""
    return render(request, "readings/dashboard.html")


def _render_data(
    request: HttpRequest, form: ImportForm, status: int = 200
) -> HttpResponse:
    """Render the page for moving readings in and out."""
    count = Reading.objects.filter(user=current_user(request)).count()
    context = {"form": form, "count": count}
    return render(request, "readings/data.html", context, status=status)


@login_required
@require_safe
def data(request: HttpRequest) -> HttpResponse:
    """Offer an import and an export."""
    return _render_data(request, ImportForm())


@login_required
@require_safe
def export_file(request: HttpRequest) -> HttpResponse:
    """Download all of the user's readings."""
    user = current_user(request)
    today = timezone.now().astimezone(user.zone).date()
    return JsonResponse(
        export_readings(user),
        json_dumps_params={"indent": 2},
        headers={
            "Content-Disposition": f'attachment; filename="pritisk-{today}.json"',
            "Cache-Control": "no-store",
        },
    )


@login_required
@require_POST
def preview_import(request: HttpRequest) -> HttpResponse:
    """Show what importing a file would do."""
    form = ImportForm(request.POST, request.FILES)
    if not form.is_valid():
        return _render_data(request, form, status=422)
    entries = form.cleaned_data["file"]
    plan = plan_import(current_user(request), entries)
    payload = json.dumps(
        {"measurements": entries}, ensure_ascii=False, separators=(",", ":")
    )
    return render(
        request,
        "readings/import_preview.html",
        {
            "counts": plan.counts,
            "changed": plan.of(Kind.CHANGED),
            "clashes": plan.of(Kind.CLASH),
            "problems": plan.problems,
            "form": ConfirmImportForm(initial={"entries": payload}),
        },
    )


@login_required
@require_POST
def confirm_import(request: HttpRequest) -> HttpResponse:
    """Import what the preview showed."""
    form = ConfirmImportForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Nothing was imported. Choose the file again."))
        return redirect("data")
    keep_clashes = form.cleaned_data["keep_clashes"]
    counts = run_import(
        current_user(request), form.cleaned_data["entries"], keep_clashes=keep_clashes
    ).counts
    added = counts[Kind.NEW] + (counts[Kind.CLASH] if keep_clashes else 0)
    messages.success(
        request,
        _("Import finished: %(added)s added, %(changed)s corrected.")
        % {"added": added, "changed": counts[Kind.CHANGED]},
    )
    return redirect("dashboard")
