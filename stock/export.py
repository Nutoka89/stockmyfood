"""The stock as a table for a spreadsheet."""

import csv
import io

from django.utils.translation import get_language
from django.utils.translation import gettext as _

from assistant.prompts import translated

from .models import Item, Unit, plain


def safe(value):
    """Spreadsheets must not run a name as a formula."""
    value = str(value)
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t")) else value


def stock_csv():
    # Excel only splits the columns when separator and decimal sign fit the language.
    english = get_language().startswith("en")
    out = io.StringIO()
    writer = csv.writer(out, delimiter="," if english else ";")
    writer.writerow(
        [
            _("Name"),
            _("Brand"),
            _("Category"),
            _("Tags"),
            _("Amount"),
            _("Unit"),
            _("Storage place"),
            _("Compartment"),
            _("In stock since"),
            _("Date is"),
            _("Best before"),
            _("Note"),
            _("Code"),
        ]
    )
    items = Item.objects.in_stock().select_related("area", "shelf")
    for item in sorted(items, key=lambda item: item.urgency):
        quantity = str(plain(item.quantity))
        texts = [item.name, item.brand, translated(item.category), item.tags]
        writer.writerow(
            [
                *map(safe, texts),
                quantity if english else quantity.replace(".", ","),
                Unit(item.unit).label,
                safe(item.area),
                safe(item.shelf or ""),
                "" if item.age == Item.Age.UNKNOWN else item.stored_on,
                item.get_age_display(),
                item.use_by or "",
                safe(item.note),
                item.code,
            ]
        )
    return out.getvalue().encode("utf-8-sig")
