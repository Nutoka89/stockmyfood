from django import template
from django.utils.formats import number_format
from django.utils.translation import ngettext

from stock.models import Unit, plain

register = template.Library()


@register.simple_tag
def amount(quantity, unit):
    """The same words as amountText in basics.js: 2 cans, 0.5 kg."""
    n = 1 if quantity <= 1 else 2
    words = {
        Unit.PIECE: ngettext("piece", "pieces", n),
        Unit.BAG: ngettext("bag", "bags", n),
        Unit.PACK: ngettext("pack", "packs", n),
        Unit.PORTION: ngettext("portion", "portions", n),
        Unit.CAN: ngettext("can", "cans", n),
        Unit.JAR: ngettext("jar", "jars", n),
        Unit.CUP: ngettext("cup", "cups", n),
    }
    return f"{number_format(plain(quantity), use_l10n=True)} {words.get(unit, unit)}"
