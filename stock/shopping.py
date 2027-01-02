"""What to buy: products below their minimum and whatever somebody has typed in.

Products with a barcode can have a minimum, counted in all storage places.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import Item, Product, ShoppingEntry, Unit
from .services import StockError, read_text

MOST = 200  # entries that are typed in
MOST_AT_ONCE = 1000  # entries to remove, products included
STAYS = timedelta(days=1)  # so long a ticked entry can still be seen and put back


def in_unit(quantity, unit, wanted):
    """An amount in the unit of the minimum. Bags and packs of the same product count alike."""
    unit, wanted = Unit(unit), Unit(wanted)
    if unit == wanted or not (unit.is_measured or wanted.is_measured):
        return quantity
    if not wanted.is_measured:
        return Decimal(1)  # an opened pack that was weighed is still one pack
    factors = {(Unit.GRAM, Unit.KILOGRAM): Decimal("0.001"), (Unit.KILOGRAM, Unit.GRAM): 1000}
    return quantity * factors.get((unit, wanted), 0)


def rules(**filters):
    """All products with a minimum and how much is there. What is missing comes first."""
    products = list(Product.objects.filter(minimum__gt=0, **filters).select_related("minimum_area"))
    stock = {}
    items = Item.objects.in_stock().filter(code__in=[product.code for product in products])
    for code, quantity, unit in items.values_list("code", "quantity", "unit"):
        stock.setdefault(code, []).append((quantity, unit))
    for product in products:
        amounts = stock.get(product.code, [])
        product.have = sum((in_unit(*amount, product.unit) for amount in amounts), Decimal(0))
        product.missing = max(product.minimum - product.have, Decimal(0))
    return sorted(products, key=lambda product: (not product.missing, product.name.casefold()))


def is_short(code):
    return any(product.missing for product in rules(code=code))


def entries():
    """Everything on the list, with "id", "name" and "done". Products also have what is missing."""
    since = timezone.now() - STAYS
    typed, ticked, hidden = [], set(), set()
    for entry in ShoppingEntry.objects.all():
        if entry.done_at and entry.done_at < since:
            continue
        if entry.product_id is None:
            typed.append({"id": f"e{entry.pk}", "name": entry.name, "done": bool(entry.done_at)})
        else:
            (ticked if entry.name else hidden).add(entry.product_id)
    products = [
        {
            "id": f"p{product.code}",
            "name": product.name,
            "done": product.code in ticked,
            "product": product,
        }
        for product in rules()
        if product.missing and product.code not in hidden
    ]
    return typed + products


def to_buy():
    return [entry["name"] for entry in entries() if not entry["done"]]


def clean():
    ShoppingEntry.objects.filter(done_at__lt=timezone.now() - STAYS).delete()


@transaction.atomic
def add(data):
    name = read_text(data, "name", 120)
    if not name:
        raise StockError(_("Please enter what you want to buy."))
    clean()
    typed = ShoppingEntry.objects.filter(product=None)
    # Compared here, because SQLite ignores upper and lower case only for English letters.
    same = next((entry for entry in typed if entry.name.casefold() == name.casefold()), None)
    if same:
        typed.filter(pk=same.pk).update(done_at=None)
        return same
    if typed.count() >= MOST:
        raise StockError(_("The shopping list is full. Tick something off first."), 409)
    return ShoppingEntry.objects.create(name=name)


def typed_entry(key):
    """The entry with an id like e12, or nothing if it is gone."""
    number = key[1:]
    if not (key.startswith("e") and number.isascii() and number.isdecimal() and len(number) < 18):
        raise StockError(_("This request is incomplete. Please reload the page."))
    return ShoppingEntry.objects.filter(pk=int(number), product=None).first()


@transaction.atomic
def rename(data):
    """Return the new name, or nothing if the entry is gone or already called that."""
    name = read_text(data, "name", 120)
    if not name:
        raise StockError(_("Please enter what you want to buy."))
    entry = typed_entry(str(data.get("id") or ""))
    if not entry or entry.name == name:
        return ""
    ShoppingEntry.objects.filter(pk=entry.pk).update(name=name)
    return name


@transaction.atomic
def remove(data):
    """Take away everything in "ids" and return the names of what was still there.

    Products below their minimum are only hidden. They come back once the tick has run out or
    when something was stored and it still is too little.
    """
    keys = data.get("ids")
    if not isinstance(keys, list) or len(keys) > MOST_AT_ONCE:
        raise StockError(_("This request is incomplete. Please reload the page."))
    clean()
    names = []
    for key in map(str, keys):
        if key.startswith("p"):
            product = Product.objects.filter(pk=key[1:]).first()
            if not product or ShoppingEntry.objects.filter(product=product, name="").exists():
                continue
            ShoppingEntry.objects.update_or_create(
                product=product, defaults={"name": "", "done_at": timezone.now()}
            )
            names.append(product.name)
        elif entry := typed_entry(key):
            entry.delete()
            names.append(entry.name)
    return names


@transaction.atomic
def tick(data):
    """Return the name, or nothing if the entry is gone or already like this."""
    key, done = str(data.get("id") or ""), data.get("done") is True
    clean()
    now = timezone.now() if done else None
    if key.startswith("p"):
        product = Product.objects.filter(pk=key[1:]).first()
        if not product:
            return ""
        ticks = ShoppingEntry.objects.filter(product=product)
        if ticks.exists() == done:
            return ""
        if done:
            ShoppingEntry.objects.create(product=product, name=product.name, done_at=now)
        else:
            ticks.delete()
        return product.name
    entry = typed_entry(key)
    if not entry or bool(entry.done_at) == done:
        return ""
    ShoppingEntry.objects.filter(pk=entry.pk).update(done_at=now)
    return entry.name
