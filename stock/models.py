import re
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from . import icons


class Kind(models.TextChoices):
    FREEZER = "freezer", _("Frozen")
    FRIDGE = "fridge", _("Chilled")
    PANTRY = "pantry", _("Unchilled")


class Color(models.TextChoices):
    BLUE = "", _("Blue")
    TEAL = "teal", _("Teal")
    GREEN = "green", _("Green")
    YELLOW = "yellow", _("Yellow")
    ORANGE = "orange", _("Orange")
    RED = "red", _("Red")
    PINK = "pink", _("Pink")
    PURPLE = "purple", _("Purple")
    GRAY = "gray", _("Gray")


class Unit(models.TextChoices):
    PIECE = "piece", _("Piece")
    BAG = "bag", _("Bag")
    PACK = "pack", _("Pack")
    PORTION = "portion", _("Portion")
    CAN = "can", _("Can")
    JAR = "jar", _("Jar")
    CUP = "cup", _("Cup")
    GRAM = "g", "g"
    KILOGRAM = "kg", "kg"
    LITER = "l", "l"

    @property
    def is_measured(self):
        """Weighed or poured instead of counted."""
        return self in (Unit.GRAM, Unit.KILOGRAM, Unit.LITER)

    @property
    def is_whole(self):
        """Never taken in fractions. A bag can be half empty, a piece cannot."""
        return self in (Unit.PIECE, Unit.PORTION)

    @property
    def step(self):
        return {Unit.GRAM: 100, Unit.KILOGRAM: 0.5, Unit.LITER: 0.5}.get(self, 1)


class Area(models.Model):
    """A freezer, a pantry, a shelf in the garage."""

    MAX_COUNT = 20

    name = models.CharField(_("Name"), max_length=24)
    kind = models.CharField(_("Temperature"), max_length=10, choices=Kind)
    color = models.CharField(_("Color"), max_length=10, choices=Color, default="", blank=True)
    soon = models.PositiveSmallIntegerField(
        _("Point out after"),
        help_text=_("Frozen: months in storage. Otherwise: days before the best-before date."),
    )
    position = models.PositiveSmallIntegerField(default=0)
    icon = models.CharField(max_length=20, blank=True)
    # Lines drawn by Claude, used when icon is icons.DRAWN
    drawing = models.JSONField(default=list, blank=True)
    note = models.CharField(_("Location or note"), max_length=100, blank=True)
    in_recipes = models.BooleanField(_("Use for recipe ideas"), default=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="unique_area_name",
                violation_error_message=_("There already is a storage place with this name."),
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def is_freezer(self):
        return self.kind == Kind.FREEZER

    @property
    def lines(self):
        return icons.lines(self)


class Shelf(models.Model):
    """A compartment inside an area. Printed codes contain its number, which is never reused."""

    area = models.ForeignKey(Area, on_delete=models.CASCADE, related_name="shelves")
    name = models.CharField(_("Name"), max_length=40)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                "area",
                Lower("name"),
                name="unique_shelf_name",
                violation_error_message=_("This compartment already exists here."),
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def code(self):
        return f"FACH-{self.pk:04d}"


class Asked(models.IntegerChoices):
    """Whether Claude has been asked for a missing brand, category or tag."""

    DONE = -1, "done"  # someone decided that the gap is fine
    NO = 0, "no"
    YES = 1, "yes"


class Description(models.Model):
    """What is written on the package."""

    name = models.CharField(max_length=120)
    brand = models.CharField(max_length=80, blank=True)
    category = models.CharField(max_length=40, blank=True)
    tags = models.CharField(max_length=300, blank=True)
    image = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=10, choices=Unit, default=Unit.PIECE)

    class Meta:
        abstract = True

    def __str__(self):
        return self.name

    @property
    def is_packaged(self):
        """Has a barcode from the shop, so all entries with this code are the same product."""
        return bool(self.code) and not is_own_label(self.code)


class Product(Description):
    """What the household knows about a barcode or label, kept after the last piece is gone."""

    code = models.CharField(max_length=80, primary_key=True)
    # Buy again when there is less than this, see shopping.py.
    minimum = models.DecimalField(max_digits=8, decimal_places=3, default=0)
    minimum_area = models.ForeignKey(
        Area, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    asked = models.SmallIntegerField(choices=Asked, default=Asked.NO)


class ShoppingEntry(models.Model):
    """Something to buy that was typed in, or the tick on a product below its minimum.

    A tick without a name has been removed from the basket. It hides the product for as long as
    the tick would have stayed.
    """

    name = models.CharField(max_length=120)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    done_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.name


class Favorite(Description):
    """A template for storing the same thing again. "code" is only set for barcodes."""

    code = models.CharField(max_length=80, blank=True)
    quantity = models.DecimalField(max_digits=8, decimal_places=3)
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, related_name="+")


class Sharing(models.TextChoices):
    OPEN = "", "open"
    DONE = "done", "done"
    SKIPPED = "skipped", "skipped"


class Lookup(models.Model):
    """Answers from Open Food Facts (ODbL), kept apart from what the household enters itself."""

    code = models.CharField(max_length=14, primary_key=True)
    found = models.BooleanField()
    name = models.CharField(max_length=120, blank=True)
    brand = models.CharField(max_length=80, blank=True)
    image = models.CharField(max_length=80, blank=True)
    fetched_at = models.DateTimeField(auto_now=True)
    # Whether the household has added the missing product there, see sharing.py.
    sharing = models.CharField(max_length=10, choices=Sharing, default=Sharing.OPEN, blank=True)

    def __str__(self):
        return self.code


class Contribution(models.Model):
    """One product on its way to Open Food Facts, as somebody has confirmed it."""

    class Status(models.TextChoices):
        READY = "ready", "ready"
        SENT = "sent", "sent"
        FAILED = "failed", "failed"  # the product is offered again

    status = models.CharField(max_length=10, choices=Status, default=Status.READY)
    code = models.CharField(max_length=14)
    language = models.CharField(max_length=5)
    name = models.CharField(max_length=120)
    brand = models.CharField(max_length=80, blank=True)
    size = models.CharField(max_length=40, blank=True)
    image = models.CharField(max_length=80, blank=True)  # only until it is sent
    details_sent = models.BooleanField(default=False)
    person = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.code}, {self.status}"


class ItemQuerySet(models.QuerySet):
    def in_stock(self):
        return self.filter(quantity__gt=0)


class Item(Description):
    """One entry in stock. At quantity 0 it only serves the history and "undo"."""

    class Age(models.TextChoices):
        EXACT = "", _("Exact date")
        ESTIMATED = "estimated", _("Estimated")
        UNKNOWN = "unknown", _("Unknown")

    code = models.CharField(max_length=80, blank=True, db_index=True)
    quantity = models.DecimalField(max_digits=8, decimal_places=3)
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, related_name="items")
    shelf = models.ForeignKey(
        Shelf, on_delete=models.SET_NULL, null=True, blank=True, related_name="items"
    )
    stored_on = models.DateField()
    age = models.CharField(max_length=10, choices=Age, default=Age.EXACT, blank=True)
    # "More than 6 months": certain is only that it is 91 days younger than stored_on says.
    age_open = models.BooleanField(default=False)
    use_by = models.DateField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)
    asked = models.SmallIntegerField(choices=Asked, default=Asked.NO)
    recheck = models.BooleanField(default=False)
    # What Claude sees differently: {"brand": ["now", "proposed"]}
    proposal = models.JSONField(default=dict, blank=True)

    objects = ItemQuerySet.as_manager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0), name="quantity_not_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity=0) | models.Q(area__isnull=False),
                name="stock_has_an_area",
            ),
        ]

    @property
    def urgency(self):
        """Sort key: what should be used first. Frozen food by age, the rest by its date."""
        unknown_first = self.age != self.Age.UNKNOWN
        if self.area.is_freezer:
            return (self.area.position, self.area_id, 0, "", unknown_first, self.stored_on, self.pk)
        return (
            self.area.position,
            self.area_id,
            self.use_by is None,
            str(self.use_by or ""),
            unknown_first,
            self.stored_on,
            self.pk,
        )


class Withdrawal(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="withdrawals")
    quantity = models.DecimalField(max_digits=8, decimal_places=3)
    unit = models.CharField(max_length=10, choices=Unit)
    taken_on = models.DateField()
    taken_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    undone = models.BooleanField(default=False)
    wasted = models.BooleanField(default=False)  # thrown away instead of used

    def __str__(self):
        return f"{self.quantity} {self.unit}, {self.taken_on}"


OWN_LABEL = re.compile(r"GT-?0*(\d{1,6})", re.IGNORECASE | re.ASCII)
SHELF_CODE = re.compile(r"FACH-?0*(\d{1,6})", re.IGNORECASE | re.ASCII)


class LabelCounter(models.Model):
    """The next free label number. It only ever grows, because sheets are printed ahead."""

    next_number = models.PositiveIntegerField(default=1)

    def __str__(self):
        return str(self.next_number)

    @classmethod
    def take(cls, count):
        """Reserve numbers in a row and return the first one."""
        counter, _created = cls.objects.get_or_create(pk=1)
        cls.mark_used(counter.next_number + count - 1)
        return counter.next_number

    @classmethod
    def take_next(cls):
        return f"GT-{cls.take(1):04d}"

    @classmethod
    def mark_used(cls, number):
        cls.objects.get_or_create(pk=1)
        cls.objects.filter(pk=1, next_number__lte=number).update(next_number=number + 1)


def clean_code(raw):
    """Bring scanned and typed codes into one form. Raises ValueError for anything unusable."""
    code = str(raw or "").strip()
    if not code or len(code) > 80 or not code.isprintable():
        raise ValueError
    if match := OWN_LABEL.fullmatch(code):
        return f"GT-{int(match[1]):04d}"
    if match := SHELF_CODE.fullmatch(code):
        return f"FACH-{int(match[1]):04d}"
    if re.fullmatch(r"[0-9]{12}", code):  # UPC-A is an EAN-13 with a leading zero
        return "0" + code
    return code


def is_own_label(code):
    return bool(OWN_LABEL.fullmatch(code))


def plain(quantity):
    """2.000 becomes 2, for JSON and messages."""
    quantity = Decimal(quantity)
    return int(quantity) if quantity == quantity.to_integral_value() else float(quantity)
