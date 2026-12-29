"""Symbols for storage places. Each is a list of SVG path data, drawn as lines on 24 by 24."""

import re

from django.utils.translation import gettext_lazy as _

DRAWN = "eigen"  # the lines are stored with the storage place
# The names are part of imported data.
ICONS = {
    "schrank": (
        _("Upright freezer"),
        [
            "M6 3h12v18H6z",
            "M6 9h12M9 5.500v1.500M9 12v3",
            "M14.500 12v6M12 13.500l5 3M17 13.500l-5 3",
        ],
    ),
    "truhe": (
        _("Chest freezer"),
        ["M3 10h18v9H3z", "M3 10l2-4.500h14l2 4.500M10 13h4M5 19v2M19 19v2"],
    ),
    "flocke": (
        _("Snowflake"),
        [
            "M12 3v18M4.200 7.500l15.600 9M19.800 7.500l-15.600 9",
            "M9.500 4.500 12 7l2.500-2.500M9.500 19.500 12 17l2.500 2.500",
        ],
    ),
    "kuehlschrank": (
        _("Fridge"),
        [
            "M8 3h8a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z",
            "M6 10h12M9 6v1.500M9 13v3",
        ],
    ),
    "regal": (
        _("Shelf"),
        ["M4 3v18M20 3v18M4 9h16M4 15h16M4 20h16", "M7 9V5h3v4M13 9V6h4v3M8 15v-3h5v3M15 20v-3"],
    ),
    "kueche": (_("Kitchen cupboard"), ["M4 4h16v16H4z", "M12 4v16M9.500 11v2M14.500 11v2"]),
    "schublade": (
        _("Drawer"),
        ["M4 4h16v16H4z", "M4 9.300h16M4 14.700h16M10 6.700h4M10 12h4M10 17.300h4"],
    ),
    "kiste": (_("Crate"), ["M3 8h18v12H3z", "M3 14h18M8 8v12M16 8v12M6 8V5h12v3"]),
    "korb": (_("Basket"), ["M3 10h18l-2 10H5z", "M7 10l4-6M17 10l-4-6M9 13v4M12 13v4M15 13v4"]),
    "glas": (
        _("Storage jar"),
        [
            "M7 4h10v3H7z",
            "M8 7c-2 1-2 2-2 4v7a3 3 0 0 0 3 3h6a3 3 0 0 0 3-3v-7c0-2 0-3-2-4M6 13h12",
        ],
    ),
    "flasche": (_("Bottle"), ["M10 2h4v5l2 4v10H8V11l2-4z", "M8 14h8"]),
    "haus": (
        _("House or garage"),
        ["M3 11l9-7 9 7", "M5 9.500V20h14V9.500", "M9 20v-7h6v7M9 16.500h6"],
    ),
    "treppe": (_("Cellar"), ["M3 5h5v5h5v5h5v5h3", "M14 4v6M11.500 7.500 14 10l2.500-2.500"]),
    "putz": (_("Household goods"), ["M9 9h7v12H8V11z", "M10 9V5h7l2 3M13 5v4"]),
}
BY_KIND = {"freezer": "schrank", "fridge": "kuehlschrank", "pantry": "regal"}

LINE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9 ,.\-]{3,500}")


def lines(area):
    if area.icon == DRAWN and area.drawing:
        return area.drawing
    name = area.icon if area.icon in ICONS else BY_KIND.get(area.kind, "kiste")
    return ICONS[name][1]


def clean_drawing(value):
    """Return the drawing if it is nothing but a few lines inside the frame, otherwise []."""
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        return []
    for line in value:
        if not isinstance(line, str) or not LINE.fullmatch(line) or line[0] not in "Mm":
            return []
        if any(float(number) > 48 for number in re.findall(r"\d*\.?\d+", line)):
            return []
    return value
