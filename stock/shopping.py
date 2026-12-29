"""What to buy again. Products with a barcode can have a minimum, counted in all storage places."""

from decimal import Decimal

from .models import Item, Product, Unit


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
