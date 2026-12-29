"""Using the stock without signing in, for installations at home.

Everything an owner decides about still needs the account of an owner.
"""

import ipaddress

from django.conf import settings
from django.contrib.auth.middleware import LoginRequiredMiddleware

from .links import client_address
from .models import Household


def can_be_open():
    """Never where strangers may reach the app, whatever the database says."""
    return settings.SETUP == "browser" and not settings.ASSISTANT_FROM_SERVER


def is_open():
    return can_be_open() and Household.objects.filter(open_access=True).exists()


class Guest:
    """Someone in the household who has not signed in."""

    pk = None
    name = email = language = ""
    is_guest = True
    is_authenticated = is_anonymous = is_active = is_owner = False

    @property
    def created_at(self):
        return Household.objects.get().created_at


def only_with_account(view):
    """For pages about the account itself."""
    view.only_with_account = True
    return view


def is_from_home(request):
    """A second barrier in case the port has been opened to the internet by mistake."""
    try:
        return not ipaddress.ip_address(client_address(request)).is_global
    except ValueError:
        return False


class LoginMiddleware(LoginRequiredMiddleware):
    """Every page needs a login unless its view says otherwise or the household is open."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        refused = super().process_view(request, view_func, view_args, view_kwargs)
        if (
            refused
            and not getattr(view_func, "only_with_account", False)
            and is_from_home(request)
            and is_open()
        ):
            request.user = Guest()
            return None
        return refused
