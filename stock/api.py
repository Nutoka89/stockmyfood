"""JSON for the stock page. Input is checked in services.py."""

import json
from functools import wraps

from django.http import JsonResponse
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from assistant import services as assistant
from assistant.prompts import translated
from household.countries import package_languages
from household.models import Household

from . import openfoodfacts, services, sharing, shopping
from .models import SHELF_CODE, Area, Favorite, Item, Product, Shelf, Unit, is_own_label, plain
from .services import StockError


def json_post(view):
    """Hand the JSON body to the view and turn a StockError into a message."""

    @wraps(view)
    @require_POST
    @never_cache
    def wrapper(request):
        try:
            data = json.loads(request.body)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            return JsonResponse({"error": _("Please reload the page.")}, status=400)
        try:
            return JsonResponse(view(request, data))
        except StockError as error:
            return JsonResponse({"error": str(error)}, status=error.status)

    return wrapper


def item_json(item):
    return {
        "id": item.pk,
        "code": item.code,
        "name": item.name,
        "brand": item.brand,
        "category": translated(item.category),
        "tags": item.tags,
        "image": item.image,
        "quantity": plain(item.quantity),
        "unit": item.unit,
        "area": item.area_id,
        "shelf": item.shelf.name if item.shelf else "",
        "stored_on": item.stored_on,
        "age": item.age,
        "age_open": item.age_open,
        "use_by": item.use_by,
        "note": item.note,
    }


def product_json(product):
    return {
        "name": product.name,
        "brand": product.brand,
        "image": product.image,
        # Answers from Open Food Facts have none of these.
        "category": translated(getattr(product, "category", "")),
        "tags": getattr(product, "tags", ""),
        "unit": getattr(product, "unit", ""),
        "asked": bool(getattr(product, "asked", 0)),
    }


def area_json(area):
    fields = ("id", "name", "kind", "color", "soon")
    return {**{field: getattr(area, field) for field in fields}, "lines": area.lines}


def favorite_json(favorite):
    return {
        **product_json(favorite),
        "id": favorite.pk,
        "code": favorite.code,
        "quantity": plain(favorite.quantity),
        "area": favorite.area_id,
    }


def shopping_json():
    return [
        {
            "code": product.code,
            "name": product.name,
            "unit": product.unit,
            "minimum": plain(product.minimum),
            "missing": plain(product.missing),
        }
        for product in shopping.rules()
    ]


def units_json():
    return {
        unit.value: {"step": unit.step, "measured": unit.is_measured, "whole": unit.is_whole}
        for unit in Unit
    }


def stock_items(**filters):
    items = Item.objects.in_stock().filter(**filters).select_related("area", "shelf")
    return [item_json(item) for item in sorted(items, key=lambda item: item.urgency)]


@require_safe
@never_cache
def state(request):
    return JsonResponse(
        {
            "items": stock_items(),
            "areas": [area_json(area) for area in Area.objects.all()],
            "shelves": list(Shelf.objects.values("name", "area")),
            "categories": sorted(assistant.known_categories(), key=str.casefold),
            "units": units_json(),
            "shopping": shopping_json(),
            "favorites": [
                favorite_json(favorite)
                for favorite in sorted(Favorite.objects.all(), key=lambda f: f.name.casefold())
            ],
            "survey": Household.objects.get().survey,
            "share": sharing.count(),
            "claude": assistant.status(),
        }
    )


@json_post
def scan(request, data):
    code = services.read_code(data)
    if match := SHELF_CODE.fullmatch(code):
        shelf = Shelf.objects.filter(pk=int(match[1])).first()
        if not shelf:
            raise StockError(_("This compartment no longer exists."), 404)
        return {
            "code": code,
            "shelf": shelf.name,
            "area": shelf.area_id,
            "items": stock_items(shelf=shelf),
        }
    result = {
        "code": code,
        "own": is_own_label(code),
        "items": stock_items(code=code),
        "product": None,
        "lookup": "",
    }
    if product := Product.objects.filter(code=code).first():
        result["product"] = product_json(product)
    elif data.get("lookup") and openfoodfacts.is_product_code(code):
        try:
            country = Household.objects.get().country
            languages = package_languages(country, translation.get_language()[:2])
            answer = openfoodfacts.look_up(code, languages)
        except openfoodfacts.LookupFailed:
            result["lookup"] = "failed"
        else:
            result["lookup"] = "found" if answer.found else "missing"
            result["product"] = product_json(answer) if answer.found else None
    return result


@json_post
def add(request, data):
    item = services.add(request.user, data)
    assistant.fill_later(item)
    return {
        "id": item.pk,
        "code": item.code,
        "share": item.code if sharing.can_offer(item.code) else "",
    }


@json_post
def edit(request, data):
    item = services.edit(request.user, data)
    return {"id": item.pk, "code": item.code}


@json_post
def take(request, data):
    withdrawal = services.take(request.user, data)
    item = withdrawal.item
    return {
        "withdrawal": withdrawal.pk,
        "left": plain(item.quantity),
        "short": bool(item.code) and shopping.is_short(item.code),
    }


@json_post
def undo(request, data):
    return {"id": services.undo(request.user, data).pk}


@json_post
def move(request, data):
    return {"id": services.move(request.user, data).pk}


@json_post
def delete(request, data):
    services.delete(request.user, data)
    return {}


@json_post
def favorite(request, data):
    return {"id": services.add_favorite(request.user, data).pk}


@json_post
def favorite_remove(request, data):
    services.remove_favorite(request.user, data)
    return {}
