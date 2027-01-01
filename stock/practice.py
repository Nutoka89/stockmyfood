"""Made-up stock for the tutorial. It only lives in the browser, nothing of it is ever saved."""

from datetime import timedelta

from django.templatetags.static import static
from django.utils import timezone
from django.utils.translation import gettext as _

from assistant import prompts

from .api import area_json, item_json, units_json
from .models import Area, Item, Shelf, Unit
from .services import FIRST_AREAS

BARCODE = "4000000000006"


def area(number, icon):
    values = FIRST_AREAS[icon]
    return Area(**values | {"name": str(values["name"])}, pk=number, icon=icon)


def state():
    freezer, pantry = area(1, "schrank"), area(2, "regal")
    drawers = [Shelf(area=freezer, name=_("Drawer %(n)s") % {"n": n}) for n in (1, 2)]
    today = timezone.localdate()
    items = [
        Item(
            pk=1,
            name=_("Vegetable soup"),
            category=_("Ready meals"),
            area=freezer,
            shelf=drawers[1],
            quantity=2,
            unit=Unit.PORTION,
            stored_on=today - timedelta(days=310),
            note=_("Homemade"),
        ),
        Item(
            pk=2,
            name=_("Chopped tomatoes, 400 g"),
            category=_("Canned food"),
            area=pantry,
            quantity=3,
            unit=Unit.CAN,
            stored_on=today - timedelta(days=60),
            use_by=today + timedelta(days=400),
        ),
    ]
    peas = {"name": _("Peas, 450 g"), "brand": "", "category": _("Vegetables"), "tags": ""}
    return {
        "state": {
            "items": [item_json(item) for item in items],
            "areas": [area_json(freezer), area_json(pantry)],
            "shelves": [{"name": shelf.name, "area": freezer.pk} for shelf in drawers],
            "categories": prompts.categories(),
            "units": units_json(),
            "shopping": [],
            "to_buy": [],
            "favorites": [],
            "survey": False,
            "share": 0,
            "claude": {"enabled": False, "left": 0},
        },
        "code": BARCODE,
        "product": {**peas, "unit": Unit.BAG, "image": static("stock/practice-peas.svg")},
    }
