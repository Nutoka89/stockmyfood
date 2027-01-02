"""The interface for Home Assistant: everything at a glance, and changes to the shopping list.

Every request brings a key that an owner has made, see AccessKey. The key opens nothing else. The
program on the other side is https://github.com/nutoka89/stockmyfood-homeassistant. It is updated
separately, so what is here may get more fields, but none may change or disappear.
"""

from functools import wraps

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import conditional_page, require_safe

from household.access import Guest
from household.models import AccessKey, Household
from log.record import note

from . import shopping
from .api import json_post, shopping_list
from .models import Area, Item, plain
from .reminder import due, use_until, when
from .templatetags.amounts import amount


def with_key(view):
    """Instead of a login. No cookie counts here, so no other website can make use of one."""

    @csrf_exempt
    @login_not_required
    @wraps(view)
    def wrapper(request):
        kind, _space, token = request.headers.get("Authorization", "").partition(" ")
        if kind.lower() != "bearer" or not AccessKey.find(token.strip()):
            return JsonResponse({"error": "invalid key"}, status=401)
        request.user = Guest()
        return view(request)

    return wrapper


def item_json(item, today, soon):
    until = use_until(item)
    return {
        "id": item.pk,
        "name": item.name,
        "brand": item.brand,
        "amount": amount(item.quantity, item.unit),
        "quantity": plain(item.quantity),
        "unit": item.unit,
        "area": item.area_id,
        "shelf": item.shelf.name if item.shelf else "",
        "stored_on": item.stored_on,
        "use_by": item.use_by,
        # For frozen food without a date on it, the end of the time it should stay frozen
        "use_until": until,
        "soon": item.pk in soon,
        "when": when(item, today) if item.use_by or item.pk in soon else "",
    }


@with_key
@require_safe
@never_cache
@conditional_page
def stock(request):
    today = timezone.localdate()
    soon = [item.pk for item in due(today)]
    items = Item.objects.in_stock().select_related("area", "shelf")
    return JsonResponse(
        {
            "id": salted_hmac("stock.remote", "server").hexdigest()[:32],
            "household": Household.objects.get().name,
            "version": settings.VERSION,
            "areas": list(Area.objects.values("id", "name", "kind", "color")),
            "items": [
                item_json(item, today, soon)
                for item in sorted(items, key=lambda item: item.urgency)
            ],
            "soon": soon,  # the most urgent first
            "shopping": shopping_list()["entries"],
        }
    )


@with_key
@json_post
def add(request, data):
    entry = shopping.add(data)
    note(request, "shopping_added", name=entry.name)
    return {"id": f"e{entry.pk}", "shopping": shopping_list()["entries"]}


@with_key
@json_post
def change(request, data):
    """A new name, ticked or not, or both."""
    if "name" in data and (name := shopping.rename(data)):
        note(request, "shopping_changed", name=name)
    if "done" in data and (name := shopping.tick(data)):
        note(request, "shopping_done" if data["done"] is True else "shopping_open", name=name)
    return {"shopping": shopping_list()["entries"]}


@with_key
@json_post
def remove(request, data):
    """A product below its minimum is ticked off first. Removing it again clears the tick."""
    key = str(data.get("id") or "")
    if key.startswith("p") and (name := shopping.tick({"id": key, "done": True})):
        note(request, "shopping_done", name=name)
    else:
        for name in shopping.remove({"ids": [key]}):
            note(request, "shopping_removed", name=name)
    return {"shopping": shopping_list()["entries"]}
