import json
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import NON_FIELD_ERRORS, PermissionDenied
from django.db import connection, transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template import loader
from django.templatetags.static import static
from django.urls import reverse, reverse_lazy
from django.utils import translation
from django.utils.crypto import constant_time_compare
from django.utils.decorators import method_decorator
from django.utils.http import urlsafe_base64_decode
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe
from django.views.i18n import set_language

from assistant import services as assistant
from log.record import note
from stock import sharing, shopping
from stock.models import Lookup, Unit

from . import devices, mail
from .access import can_be_open, is_open, only_with_account
from .forms import (
    AccessKeyForm,
    AccountForm,
    DeleteAccountForm,
    ForgottenPasswordForm,
    HouseholdForm,
    InvitationForm,
    JoinForm,
    LoginCodeForm,
    LoginForm,
    ReminderForm,
    RoleForm,
    SetupForm,
)
from .links import absolute_url, client_address, is_setup_code, reminder_code, reset_url
from .models import AccessKey, Household, Invitation, LastOwnerError, LoginCode, Role, User

BACKEND = "django.contrib.auth.backends.ModelBackend"


def owner_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.user.pk is None:
            return redirect_to_login(request.get_full_path())
        if not request.user.is_owner:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


# Without login


@login_not_required
@require_safe
def health(request):
    connection.ensure_connection()
    return HttpResponse("ok", content_type="text/plain")


@login_not_required
@require_safe
def manifest(request):
    """What a phone needs to put the app on its home screen."""
    home, icon = reverse("home"), "household/icon-{}.png".format
    shortcuts = [
        (_("Store"), f"{home}#in"),
        (_("Take out"), f"{home}#out"),
        (_("Shopping list"), reverse("shopping")),
    ]
    data = {
        "id": home,
        "name": "StockMyFood",
        "short_name": "StockMyFood",
        "start_url": home,
        "scope": home,
        "display": "standalone",
        "background_color": "#eef4f6",
        "theme_color": "#eef4f6",
        "icons": [
            {"src": static(icon(192)), "sizes": "192x192", "type": "image/png"},
            {"src": static(icon(512)), "sizes": "512x512", "type": "image/png"},
            {
                "src": static(icon("full")),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
        "shortcuts": [{"name": name, "url": url} for name, url in shortcuts],
    }
    return JsonResponse(data, content_type="application/manifest+json")


@login_not_required
@require_safe
def worker(request):
    """Keeps the lists readable without reception. From here it is in charge of all pages."""
    files = (
        "household/style.css",
        "household/theme.js",
        "household/app.js",
        "stock/stock.css",
        "stock/basics.js",
    )
    files += ("stock/list.js", "stock/stock.js", "stock/shopping.js")
    context = {
        # Changes with every file, so that phones fetch the new ones.
        "version": " ".join(static(name) for name in files) + f" {settings.VERSION}",
        "offline": reverse("offline"),
        "pages": [reverse("home"), reverse("shopping")],
        "lists": [reverse("api_state"), reverse("api_shopping")],
        "texts": reverse("texts"),
        "files": settings.STATIC_URL,
    }
    code = loader.render_to_string("household/worker.js", {"settings": json.dumps(context)})
    return HttpResponse(code, content_type="text/javascript")


@require_safe
def offline(request):
    return render(request, "household/offline.html")


choose_language = login_not_required(set_language)


def chosen_language(request):
    """What was tapped before there was an account, otherwise empty."""
    language = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, "")
    return language if language in dict(settings.LANGUAGES) else ""


@login_not_required
def csrf_failure(request, reason=""):
    return render(request, "household/csrf_failure.html", status=403)


@login_not_required
@never_cache
def setup(request, code=None):
    """Create the household and its first owner. Works once, on servers only with the code."""
    allowed = settings.SETUP == "browser" if code is None else is_setup_code(code)
    if Household.objects.exists() or not allowed:
        raise Http404
    form = SetupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            if Household.objects.exists():
                raise Http404
            Household.objects.create(
                name=form.cleaned_data["household_name"],
                country=form.cleaned_data["country"],
                open_access=bool(form.cleaned_data.get("open_access")),
            )
            user = form.create(Role.OWNER, chosen_language(request))
        login(request, user, backend=BACKEND)
        note(request, "setup")
        request.session["setting_up"] = True
        return redirect("first_areas")
    return render(request, "household/setup.html", {"form": form})


@method_decorator(login_not_required, name="dispatch")
class LoginView(auth_views.LoginView):
    template_name = "household/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            **kwargs, open_access=is_open(), by_mail=mail.is_available()
        )

    def dispatch(self, request, *args, **kwargs):
        if not Household.objects.exists():
            if settings.SETUP == "browser":
                return redirect("setup_in_browser")
            return render(request, "household/setup_needed.html")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        user = form.get_user()
        if devices.is_code_needed(self.request, user):
            if problem := send_login_code(self.request, user, self.get_success_url()):
                form.add_error(None, problem)
                return self.form_invalid(form)
            return redirect("login_code")
        response = super().form_valid(form)
        note(self.request, "login")
        return response

    def form_invalid(self, form):
        # Once there are too many attempts, they no longer fill the log either.
        if form.has_error(NON_FIELD_ERRORS, "invalid_login"):
            note(self.request, "login_failed", failed=True)
        return super().form_invalid(form)


def send_login_code(request, user, target):
    """Return what went wrong, or None."""
    issued = LoginCode.issue(user)
    if issued is None:
        return LoginForm.error_messages["too_many"]
    key, code = issued
    if not mail.send_code(user, code):
        return _("The email with the code could not be sent. Please try again later.")
    request.session["login_code"] = {"key": key, "target": target}
    return None


@login_not_required
@never_cache
def login_code(request):
    """The second step of a login on a device that this account has not used before."""
    if request.user.is_authenticated:
        return redirect("home")
    waiting = request.session.get("login_code") or {"key": "", "target": ""}
    entry = LoginCode.open(waiting["key"]).select_related("user").first()
    if entry is None:
        messages.error(request, _("The code is no longer valid. Please log in again."))
        return redirect("login")
    form = LoginCodeForm(request.POST if "code" in request.POST else None)
    if "again" in request.POST:
        if problem := send_login_code(request, entry.user, waiting["target"]):
            messages.error(request, problem)
        else:
            messages.success(request, _("A new code is on its way. The old one no longer works."))
            LoginCode.objects.filter(pk=entry.pk).update(tries=0)
        return redirect("login_code")
    if form.is_valid():
        if user := LoginCode.use(waiting["key"], form.cleaned_data["code"]):
            del request.session["login_code"]
            login(request, user, backend=BACKEND)
            note(request, "login")
            return devices.remember(request, redirect(waiting["target"]), user)
        note(request, "login_failed", failed=True)
        if not LoginCode.open(waiting["key"]).exists():
            messages.error(request, _("The code is no longer valid. Please log in again."))
            return redirect("login")
        form.add_error("code", _("This code is not right."))
    return render(request, "household/login_code.html", {"form": form, "email": entry.user.email})


class LogoutView(auth_views.LogoutView):
    def post(self, request, *args, **kwargs):
        note(request, "logout")
        user = request.user if request.user.pk else None
        response = super().post(request, *args, **kwargs)
        return devices.remember(request, response, user) if user else response


@login_not_required
@never_cache
def join(request, token):
    """Accept an invitation. The role comes from the invitation, never from the request."""
    if request.user.is_authenticated:
        messages.info(request, _("You already belong to this household."))
        return redirect("home")
    invitations = Invitation.objects.for_token(token)
    if not invitations.exists():
        return render(request, "household/invitation_invalid.html", status=404)
    form = JoinForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            # Read and delete in one transaction, so that a link works only once.
            invitation = invitations.first()
            if invitation is None:
                return render(request, "household/invitation_invalid.html", status=404)
            invitation.delete()
            user = form.create(invitation.role, chosen_language(request))
        login(request, user, backend=BACKEND)
        note(request, "joined")
        return redirect("home")
    return render(request, "household/join.html", {"form": form})


@login_not_required
@never_cache
def forgotten_password(request):
    if not mail.is_available():
        raise Http404
    form = ForgottenPasswordForm(request.POST or None)
    if form.is_valid():
        if mail.send_reset_link(form.cleaned_data["email"], client_address(request)):
            note(request, "reset_mail")
            return render(request, "household/forgotten_password_sent.html")
        form.add_error(None, LoginForm.error_messages["too_many"])
    return render(request, "household/forgotten_password.html", {"form": form})


@method_decorator(login_not_required, name="dispatch")
class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "household/password_reset.html"
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        note(self.request, "password_reset")
        messages.success(self.request, _("Password changed. You can log in now."))
        return devices.remember(self.request, super().form_valid(form), self.user)


# For everyone in the household


@require_safe
def more(request):
    context = {"claude": assistant.status(), "to_buy": len(shopping.to_buy())}
    return render(request, "household/more.html", context)


@require_safe
def phone_app(request):
    return render(request, "household/phone_app.html")


def manage_context(request):
    """What the pages below "Management and settings" have to offer to this person."""
    manages = request.user.is_owner
    claude, sharing_on = assistant.status(), sharing.load().is_on
    context = {
        "manages": manages,
        "claude": claude,
        "claude_settings": manages and not settings.ASSISTANT_FROM_SERVER,
        "sharing_on": sharing_on,
        "open_access": is_open(),
        # A page with a single entry is left out, the entry then is in the overview.
        "sees_household": manages or not is_open(),
        "sees_services": manages or (claude["enabled"] and sharing_on),
        "members": User.objects.order_by("created_at"),
    }
    if manages:
        context["can_be_open"] = can_be_open()
        context["sharing_from_server"] = bool(settings.FOOD_FACTS_ACCOUNT)
        context["sharing_account"] = sharing.load().user
        context["invitations"] = Invitation.objects.valid().select_related("created_by")
    return context


@require_safe
def manage(request):
    context = manage_context(request) | {"has_mail": mail.is_available()}
    return render(request, "household/manage.html", context)


@only_with_account
@require_safe
def manage_account(request):
    context = {"open_access": is_open(), "has_mail": mail.is_available()}
    return render(request, "household/manage_account.html", context)


@require_safe
def manage_storage(request):
    return render(request, "household/manage_storage.html")


@only_with_account
@require_safe
def manage_household(request):
    context = manage_context(request)
    if not context["sees_household"]:
        return redirect("manage")
    return render(request, "household/manage_household.html", context)


@require_safe
def manage_services(request):
    context = manage_context(request)
    if not context["sees_services"]:
        return redirect("manage")
    return render(request, "household/manage_services.html", context)


@owner_required
@require_safe
def manage_data(request):
    return render(request, "household/manage_data.html")


@require_safe
def manage_device(request):
    units = [unit for unit in Unit if not unit.is_measured]
    return render(request, "household/manage_device.html", {"units": units})


@only_with_account
def account(request):
    # A separate copy, so that rejected input does not show up as the signed-in user.
    form = AccountForm(request.POST or None, instance=User.objects.get(pk=request.user.pk))
    if request.method == "POST" and form.is_valid():
        form.save()
        note(request, "account_changed")
        if form.instance.language:
            translation.activate(form.instance.language)  # for the message below
        messages.success(request, _("Saved."))
        return redirect("manage_account")
    return render(request, "household/account.html", {"form": form})


@only_with_account
def reminder(request):
    if not mail.is_available():
        raise Http404
    form = ReminderForm(request.POST or None, instance=User.objects.get(pk=request.user.pk))
    if request.method == "POST" and form.is_valid():
        form.save()
        if "reminder" in form.changed_data:
            note(request, "reminder_off" if form.instance.reminder is None else "reminder_on")
        for name in form.switched_on:
            note(request, "reminder_on_for", name=name)
        for name in form.switched_off:
            note(request, "reminder_off_for", name=name)
        messages.success(request, _("Saved."))
        return redirect("manage_account")
    return render(request, "household/reminder.html", {"form": form})


@csrf_exempt  # mail programs switch it off by themselves, without ever opening the page
@login_not_required
@never_cache
def reminder_off(request, uidb64, code):
    """The link in the email. Opening it changes nothing, because scanners open links too."""
    try:
        person = User.objects.get(pk=int(urlsafe_base64_decode(uidb64)))
    except (ValueError, OverflowError, User.DoesNotExist):
        raise Http404 from None
    if not constant_time_compare(code, reminder_code(person)[1]):
        raise Http404
    done = request.method == "POST"
    if done:
        User.objects.filter(pk=person.pk).update(
            reminder=None, reminder_refused=True, reminder_named=[]
        )
        note(request, "reminder_off_link", name=person.name)
    return render(request, "household/reminder_off.html", {"done": done})


@only_with_account
def account_delete(request):
    form = DeleteAccountForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        person = User.objects.get(pk=request.user.pk)
        try:
            person.remove()
        except LastOwnerError:
            form.add_error(None, _("You are the only owner. Make somebody else an owner first."))
        else:
            note(request, "account_deleted")
            logout(request)
            messages.success(request, _("Your account is deleted."))
            return redirect("login")
    return render(request, "household/account_delete.html", {"form": form})


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "household/password_change.html"
    success_url = reverse_lazy("manage_account")

    def form_valid(self, form):
        note(self.request, "password_changed")
        messages.success(self.request, _("Password changed. Other devices have to log in again."))
        return devices.remember(self.request, super().form_valid(form), form.user)


# Only for owners


@owner_required
def household_edit(request):
    form = HouseholdForm(request.POST or None, instance=Household.objects.get())
    if request.method == "POST" and form.is_valid():
        form.save()
        note(request, "household_changed")
        if "country" in form.changed_data:
            Lookup.objects.filter(found=True).delete()  # ask again for names in the other language
        messages.success(request, _("Saved."))
        return redirect("manage_household")
    return render(request, "household/household_edit.html", {"form": form})


@owner_required
def open_access(request):
    """Whether the stock needs a login. Accounts stay as they are either way."""
    if not can_be_open():
        raise Http404
    if request.method == "POST":
        wanted = request.POST.get("open") == "1"
        Household.objects.update(open_access=wanted)
        note(request, "open_access_on" if wanted else "open_access_off")
        text = _("The stock works without a login now.") if wanted else _("A login is needed now.")
        messages.success(request, text)
        return redirect("manage_household")
    return render(request, "household/open_access.html", {"is_open": is_open()})


@owner_required
@never_cache
def invite(request):
    form = InvitationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        invitation, token = Invitation.issue(request.user, form.cleaned_data["role"])
        note(request, "invited")
        context = {
            "invitation": invitation,
            "link": absolute_url("join", token, request=request),
        }
        return render(request, "household/invite_link.html", context)
    return render(request, "household/invite.html", {"form": form})


@owner_required
@require_POST
def invitation_revoke(request, pk):
    get_object_or_404(Invitation, pk=pk).delete()
    note(request, "invitation_withdrawn")
    messages.success(request, _("Invitation withdrawn."))
    return redirect("manage_household")


@owner_required
@never_cache
def access_keys(request):
    """Keys for Home Assistant. What they open is in stock/remote.py."""
    form = AccessKeyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        key, token = AccessKey.issue(request.user, form.cleaned_data["name"])
        note(request, "access_key_added", name=key.name)
        context = {"key": token, "address": absolute_url("home", request=request).rstrip("/")}
        return render(request, "household/access_key.html", context)
    return render(
        request, "household/access_keys.html", {"form": form, "keys": AccessKey.objects.all()}
    )


@owner_required
@require_POST
def access_key_delete(request, pk):
    key = get_object_or_404(AccessKey, pk=pk)
    key.delete()
    note(request, "access_key_deleted", name=key.name)
    messages.success(request, _("Access deleted."))
    return redirect("access_keys")


@owner_required
def member(request, pk):
    person = get_object_or_404(User, pk=pk)
    form = RoleForm(request.POST or None, initial={"role": person.role})
    if request.method == "POST" and form.is_valid():
        try:
            person.change_role(form.cleaned_data["role"])
        except LastOwnerError:
            form.add_error("role", _("The household needs at least one owner."))
        else:
            note(request, "role_changed", name=person.name)
            messages.success(request, _("Saved."))
            return redirect("manage_household")
    return render(request, "household/member.html", {"person": person, "form": form})


@owner_required
@require_POST
@never_cache
def member_reset_link(request, pk):
    # Owners cannot reset each other, otherwise one could take over the other's account.
    person = get_object_or_404(User, pk=pk, role=Role.MEMBER)
    context = {"person": person, "link": reset_url(person, request)}
    note(request, "reset_link", name=person.name)
    return render(request, "household/reset_link.html", context)


@owner_required
def member_remove(request, pk):
    person = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        name = person.name
        try:
            person.remove()
        except LastOwnerError:
            messages.error(request, _("The household needs at least one owner."))
        else:
            note(request, "member_removed", name=name)
            messages.success(request, _("%(name)s was removed.") % {"name": name})
        return redirect("manage_household")
    return render(request, "household/member_remove.html", {"person": person})
