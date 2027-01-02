"""Everything that changes the stock. Each function is one transaction."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from . import images
from .models import (
    OWN_LABEL,
    SHELF_CODE,
    Area,
    Asked,
    Favorite,
    Item,
    Kind,
    LabelCounter,
    Lookup,
    Product,
    Shelf,
    ShoppingEntry,
    Unit,
    Withdrawal,
    clean_code,
    is_own_label,
)

MAX_PHOTO = 400 * 1024
ESTIMATES = {"0-1": 15, "1-3": 61, "3-6": 137, "6+": 274}


class StockError(Exception):
    """Shown to the user as it is."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


# Offered while setting up the household. The name of the symbol identifies them.
FIRST_AREAS = {
    "schrank": {"name": gettext_lazy("Freezer"), "kind": Kind.FREEZER, "color": "blue", "soon": 9},
    "truhe": {
        "name": gettext_lazy("Chest freezer"),
        "kind": Kind.FREEZER,
        "color": "teal",
        "soon": 9,
    },
    "kuehlschrank": {
        "name": gettext_lazy("Fridge"),
        "kind": Kind.FRIDGE,
        "color": "green",
        "soon": 3,
    },
    "regal": {"name": gettext_lazy("Pantry"), "kind": Kind.PANTRY, "color": "orange", "soon": 30},
    "kueche": {
        "name": gettext_lazy("Kitchen cupboard"),
        "kind": Kind.PANTRY,
        "color": "yellow",
        "soon": 30,
    },
    "treppe": {"name": gettext_lazy("Cellar"), "kind": Kind.PANTRY, "color": "gray", "soon": 30},
}


@transaction.atomic
def create_first_areas(chosen):
    """In the language of whoever sets up the household. Does nothing when there are some."""
    if Area.objects.exists():
        return
    wanted = [(icon, area) for icon, area in FIRST_AREAS.items() if icon in chosen]
    for position, (icon, area) in enumerate(wanted):
        name = str(area["name"])
        Area.objects.create(**area | {"name": name}, icon=icon, position=position)


# Reading input


def read_text(data, key, limit):
    value = data.get(key)
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def read_id(data, key):
    value = data.get(key)
    if isinstance(value, bool) or not str(value).isascii() or not str(value).isdigit():
        raise StockError(_("This request is incomplete. Please reload the page."))
    return min(int(value), 2**62)


def read_day(data, key):
    value = data.get(key)
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise StockError(_("This date is not valid.")) from None


def read_code(data):
    try:
        return clean_code(data.get("code"))
    except ValueError:
        raise StockError(_("This code cannot be read.")) from None


def read_tags(data):
    tags = {}
    for part in read_text(data, "tags", 1000).split(","):
        if tag := " ".join(part.replace("#", " ").split())[:24].strip():
            tags.setdefault(tag.lower(), tag)
    return ", ".join(list(tags.values())[:8])


def read_unit(data):
    try:
        return Unit(data.get("unit") or Unit.PIECE)
    except ValueError:
        raise StockError(_("This unit does not exist.")) from None


def read_quantity(data, unit, allow_fraction=False, key="quantity"):
    """Fractions of pieces are only allowed for entries that already have one."""
    try:
        value = Decimal(str(data.get(key)).replace(",", "."))
        if not value.is_finite() or abs(value) > 10**6:
            raise InvalidOperation
        value = value.quantize(Decimal("0.001"))
    except InvalidOperation:
        raise StockError(_("Please enter a number.")) from None
    if unit.is_whole and value != value.to_integral_value() and not allow_fraction:
        raise StockError(_("Pieces and portions need a whole number."))
    highest = 99999 if unit.is_measured else 999
    if not 0 < value <= highest:
        raise StockError(
            _("The amount must be more than 0 and at most %(highest)s.") % {"highest": highest}
        )
    return value


def read_minimum(data, unit):
    """Nothing or 0 means that the product is not on the shopping list."""
    if str(data.get("minimum") or "").strip(" 0.,") == "":
        return Decimal(0)
    return read_quantity(data, unit, key="minimum")


def read_area(data):
    area = Area.objects.filter(pk=read_id(data, "area")).first()
    if not area:
        raise StockError(_("This storage place no longer exists."), 404)
    return area


def read_shelf(data, area):
    """A shelf is never required. An unknown name creates it."""
    name = read_text(data, "shelf", 40)
    if not name:
        return None
    if match := SHELF_CODE.fullmatch(name):
        shelf = Shelf.objects.filter(pk=int(match[1])).select_related("area").first()
        if not shelf:
            raise StockError(_("This compartment no longer exists."), 404)
        if shelf.area != area:
            raise StockError(
                _("The compartment “%(shelf)s” belongs to “%(area)s”.")
                % {"shelf": shelf.name, "area": shelf.area.name},
                409,
            )
        return shelf
    # SQLite only ignores the case of A to Z, so compare here to treat "Käse" and "KÄSE" alike.
    shelves = {shelf.name.casefold(): shelf for shelf in area.shelves.all()}
    # The shelf "6" is shown as "Fach 6". Typing that must not create a second one.
    short = re.sub(r"^(fach|compartment) (?=\d+[a-z]?$)", "", name.casefold())
    return (
        shelves.get(name.casefold())
        or shelves.get(short)
        or Shelf.objects.create(area=area, name=name)
    )


def read_age(data, before=None):
    """The date of storing, or an estimate that stays recognisable as one."""
    today = timezone.localdate()
    age = data.get("age")
    if age == "unknown":
        return {"stored_on": today, "age": Item.Age.UNKNOWN, "age_open": False}
    if age:
        if age not in ESTIMATES:
            raise StockError(_("This age does not exist."))
        return {
            "stored_on": today - timezone.timedelta(days=ESTIMATES[age]),
            "age": Item.Age.ESTIMATED,
            "age_open": age == "6+",
        }
    day = read_day(data, "stored_on")
    if before and (not day or day == before.stored_on):
        return {"stored_on": before.stored_on, "age": before.age, "age_open": before.age_open}
    return {"stored_on": day or today, "age": Item.Age.EXACT, "age_open": False}


def read_description(data):
    name = read_text(data, "name", 120)
    if not name:
        raise StockError(_("Please enter a name."))
    return {
        "name": name,
        "brand": read_text(data, "brand", 80),
        "category": read_text(data, "category", 40),
        "tags": read_tags(data),
        "unit": read_unit(data),
    }


def read_photo(data):
    if not data.get("photo"):
        return None
    try:
        photo = images.decode_jpeg(data["photo"])
    except ValueError:
        raise StockError(_("The photo could not be read.")) from None
    if len(photo) > MAX_PHOTO:
        raise StockError(_("The photo is too large."), 413)
    return photo


def drop_later(image):
    """Delete a picture nobody uses any more, once the change is certain."""
    if image:
        transaction.on_commit(lambda: images.drop_unused(image))


def get_item(data):
    item = Item.objects.in_stock().select_related("area").filter(pk=read_id(data, "id")).first()
    if not item:
        raise StockError(_("This entry is no longer in stock."), 404)
    return item


def set_minimum(code, data, unit, area):
    """The storage place where it was first set only says where the product usually goes."""
    if "minimum" not in data or not code or is_own_label(code):
        return
    product = Product.objects.filter(code=code).first()
    if product:
        product.minimum_area = area if not product.minimum else product.minimum_area
        product.minimum = read_minimum(data, Unit(unit))
        product.save(update_fields=["minimum", "minimum_area"])


def has_fraction(item):
    return item.quantity != item.quantity.to_integral_value()


# Changing the stock


def signed_in(user):
    """Nobody is noted for what is done without signing in."""
    return user if user.pk else None


def assign_label(wanted):
    if wanted == "new":
        return LabelCounter.take_next()
    code = read_code({"code": wanted})
    if not is_own_label(code):
        raise StockError(_("This is not one of your own labels. Their numbers start with GT."))
    if used := Item.objects.in_stock().filter(code=code).first():
        raise StockError(
            _("Label %(code)s is already in use: %(name)s.") % {"code": code, "name": used.name},
            409,
        )
    return code


@transaction.atomic
def add(user, data):
    description = read_description(data)
    quantity = read_quantity(data, description["unit"])
    area = read_area(data)
    code = read_code(data) if data.get("code") else ""
    if SHELF_CODE.fullmatch(code):
        raise StockError(_("This is the code of a compartment, not of a product."))
    if not code and data.get("label"):
        code = assign_label(data["label"])
        # What used to be under this label has nothing to do with the new content.
        old = Product.objects.filter(code=code)
        drop_later(old.values_list("image", flat=True).first())
        old.delete()
    if match := OWN_LABEL.fullmatch(code):
        LabelCounter.mark_used(int(match[1]))
    photo = read_photo(data)
    image, asked = "", Asked.NO
    if code:
        known = Product.objects.filter(code=code).first()
        if known and is_own_label(code) and known.name != description["name"]:
            known.image = ""  # the label has been reused for something else
        found = None if known else Lookup.objects.filter(code=code).first()
        image = known.image if known else found.image if found else ""
        if known and not is_own_label(code):
            asked = known.asked
    if not image and data.get("favorite"):
        favorite = Favorite.objects.filter(pk=read_id(data, "favorite")).first()
        image = favorite.image if favorite else ""
    if photo or data.get("no_photo"):
        image = images.store_photo(photo) if photo else ""
    if data.get("ai_seen"):
        asked = Asked.YES
    if code:
        before = Product.objects.filter(code=code).values_list("image", flat=True).first()
        Product.objects.update_or_create(
            code=code, defaults={**description, "image": image, "asked": asked}
        )
        if before != image:
            drop_later(before)
        set_minimum(code, data, description["unit"], area)
        # If there still is too little, it is a new thing to buy.
        ShoppingEntry.objects.filter(product=code).delete()
    return Item.objects.create(
        **description,
        **read_age(data),
        code=code,
        image=image,
        asked=asked,
        quantity=quantity,
        area=area,
        shelf=read_shelf(data, area),
        use_by=read_day(data, "use_by"),
        note=read_text(data, "note", 300),
        added_by=signed_in(user),
    )


@transaction.atomic
def edit(user, data):
    item = get_item(data)
    description = read_description(data)
    keeps_fraction = has_fraction(item) and item.unit == description["unit"]
    quantity = read_quantity(data, description["unit"], keeps_fraction)
    changes = {
        **description,
        **read_age(data, item),
        "quantity": quantity,
        "shelf": read_shelf(data, item.area),
        "use_by": read_day(data, "use_by"),
        "note": read_text(data, "note", 300),
    }
    if data.get("label"):
        if item.code:
            raise StockError(_("This entry already has a code."), 409)
        item.code = assign_label(data["label"])
        LabelCounter.mark_used(int(OWN_LABEL.fullmatch(item.code)[1]))
        changes["image"] = item.image
        Product.objects.update_or_create(
            code=item.code, defaults={**description, "image": item.image}
        )
    for field, value in changes.items():
        setattr(item, field, value)
    item.proposal = {}
    if data.get("ai_seen"):
        item.asked = Asked.YES
    item.save()
    if item.code:
        Product.objects.filter(code=item.code).update(**description)
        set_minimum(item.code, data, item.unit, item.area)
    photo = read_photo(data)
    if photo or data.get("no_photo"):
        change_image(item, images.store_photo(photo) if photo else "")
    return item


def change_image(item, image):
    before = item.image
    same = {"code": item.code} if item.is_packaged else {"pk": item.pk}
    Item.objects.filter(**same).update(image=image)
    if item.code:
        Product.objects.filter(code=item.code).update(image=image)
    item.image = image
    if before != image:
        drop_later(before)


@transaction.atomic
def take(user, data):
    item = get_item(data)
    quantity = read_quantity(data, Unit(item.unit), has_fraction(item))
    if quantity > item.quantity:
        raise StockError(_("There is not that much left."), 409)
    item.quantity -= quantity
    item.save(update_fields=["quantity"])
    return Withdrawal.objects.create(
        item=item,
        quantity=quantity,
        unit=item.unit,
        taken_on=timezone.localdate(),
        taken_by=signed_in(user),
        wasted=data.get("wasted") is True,
    )


@transaction.atomic
def undo(user, data):
    withdrawal = (
        Withdrawal.objects.select_related("item")
        .filter(pk=read_id(data, "withdrawal"), undone=False)
        .first()
    )
    if not withdrawal:
        raise StockError(_("This has already been put back."), 409)
    item = withdrawal.item
    if withdrawal.unit != item.unit and item.quantity > 0:
        raise StockError(_("The unit has changed since. Please correct the amount yourself."), 409)
    if not item.area_id:
        raise StockError(_("Its storage place no longer exists. Please store it again."), 409)
    item.quantity += withdrawal.quantity
    item.unit = withdrawal.unit
    item.save(update_fields=["quantity", "unit"])
    withdrawal.undone = True
    withdrawal.save(update_fields=["undone"])
    return item


@transaction.atomic
def move(user, data):
    """Move an entry or a part of it. Freezing and thawing start a new storage time."""
    item = get_item(data)
    area = read_area(data)
    shelf = read_shelf(data, area)
    if (item.area, item.shelf_id) == (area, shelf.pk if shelf else None):
        raise StockError(_("It is already there."), 409)
    quantity = read_quantity(data, Unit(item.unit), has_fraction(item))
    if quantity > item.quantity:
        raise StockError(_("There is not that much left."), 409)
    # What was taken out before stays with the old place and its storage time.
    was_used = area != item.area and item.withdrawals.filter(undone=False).exists()
    if quantity < item.quantity or was_used:
        Item.objects.filter(pk=item.pk).update(quantity=item.quantity - quantity)
        item.pk = None
        item._state.adding = True
        item.quantity = quantity
    if area.is_freezer != item.area.is_freezer:
        item.stored_on, item.age, item.age_open = timezone.localdate(), Item.Age.EXACT, False
    item.area, item.shelf = area, shelf
    item.save()
    return item


@transaction.atomic
def delete(user, data):
    """For mistakes. Unlike taking something out, this leaves no trace in the history."""
    item = get_item(data)
    item.delete()
    return item


@transaction.atomic
def add_favorite(user, data):
    item = get_item(data)
    # The next piece gets a label of its own, so only a barcode is worth remembering.
    code = item.code if item.is_packaged else ""
    favorite, _created = Favorite.objects.get_or_create(
        name=item.name,
        code=code,
        area=item.area,
        defaults={
            "brand": item.brand,
            "category": item.category,
            "tags": item.tags,
            "image": item.image,
            "unit": item.unit,
            "quantity": item.quantity,
        },
    )
    return favorite


@transaction.atomic
def remove_favorite(user, data):
    favorite = Favorite.objects.filter(pk=read_id(data, "id")).first()
    if favorite:
        favorite.delete()
        drop_later(favorite.image)
    return favorite


@transaction.atomic
def waste(user, data):
    """Note whether something that was taken out ended up in the bin."""
    withdrawal = Withdrawal.objects.select_related("item").filter(pk=read_id(data, "withdrawal"))
    withdrawal = withdrawal.filter(undone=False).first()
    if not withdrawal:
        raise StockError(_("This has already been put back."), 409)
    withdrawal.wasted = data.get("wasted") is True
    withdrawal.save(update_fields=["wasted"])
    return withdrawal
