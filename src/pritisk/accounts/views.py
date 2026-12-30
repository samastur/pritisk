from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from pritisk.accounts.forms import ApiTokenForm, LoginCodeForm, TimeZoneForm
from pritisk.accounts.models import ApiToken, User


class LoginView(auth_views.LoginView):
    """Sign in with a login code."""

    authentication_form = LoginCodeForm  # ty: ignore[invalid-assignment]
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


def _signed_in(request: HttpRequest) -> User:
    """Return the user, whom login_required has already vouched for."""
    if not isinstance(request.user, User):
        raise TypeError("This view needs login_required.")
    return request.user


def _render_account(
    request: HttpRequest,
    *,
    time_zone_form: TimeZoneForm | None = None,
    token_form: ApiTokenForm | None = None,
    status: int = 200,
) -> HttpResponse:
    """Render the account page, with whichever form needs correcting."""
    user = _signed_in(request)
    return render(
        request,
        "accounts/account.html",
        {
            "time_zone_form": time_zone_form or TimeZoneForm(instance=user),
            "token_form": token_form or ApiTokenForm(),
            "tokens": ApiToken.objects.filter(user=user),
        },
        status=status,
    )


# never_cache: the page can show a new secret, which must not come back
# from the browser's cache.
@never_cache
@login_required
@require_safe
def account(request: HttpRequest) -> HttpResponse:
    """Show the account's settings, login code and API tokens."""
    return _render_account(request)


@login_required
@require_POST
def set_time_zone(request: HttpRequest) -> HttpResponse:
    """Change the time zone for readings from now on."""
    # A copy, so that a rejected choice does not stick to request.user.
    user = User.objects.get(pk=_signed_in(request).pk)
    form = TimeZoneForm(request.POST, instance=user)
    if not form.is_valid():
        return _render_account(request, time_zone_form=form, status=422)
    form.save()
    messages.success(request, _("Time zone saved."))
    return redirect("account")


@login_required
@require_POST
def replace_login_code(request: HttpRequest) -> HttpResponse:
    """Swap the login code, keeping only this browser signed in."""
    user = _signed_in(request)
    if user.is_staff:
        messages.error(request, _("You sign in with a password, not a code."))
        return redirect("account")
    raw = user.issue_login_code()
    update_session_auth_hash(request, user)
    messages.success(request, raw, extra_tags="secret login-code")
    return redirect("account")


@login_required
@require_POST
def create_token(request: HttpRequest) -> HttpResponse:
    """Make an API token and show it once."""
    form = ApiTokenForm(request.POST)
    if not form.is_valid():
        return _render_account(request, token_form=form, status=422)
    raw = ApiToken.issue(_signed_in(request), form.cleaned_data["name"])[1]
    messages.success(request, raw, extra_tags="secret api-token")
    return redirect("account")


@login_required
@require_POST
def revoke_token(request: HttpRequest, pk: int) -> HttpResponse:
    """Revoke one of the user's own tokens."""
    token = get_object_or_404(ApiToken, pk=pk, user=_signed_in(request))
    token.delete()
    messages.success(
        request, _("The token “%(name)s” no longer works.") % {"name": token.name}
    )
    return redirect("account")
