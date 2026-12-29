"""Replace the stock with a backup: one of this app, or one of FoodStock, its predecessor.

What is special about the format of FoodStock is in this file, the rest in restore.py.

The stock arrives exactly as it was, small mistakes included. Numbers of compartments and labels
stay the same, because their codes are already glued to drawers and boxes.
"""

import json
import logging
import re
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.db import DatabaseError, transaction
from django.db.migrations.exceptions import BadMigrationError, InconsistentMigrationHistory
from django.utils.translation import gettext as _

from . import backup, images, restore
from .models import (
    Area,
    Asked,
    Favorite,
    Item,
    LabelCounter,
    Product,
    Shelf,
    Unit,
    Withdrawal,
)

logger = logging.getLogger(__name__)

DATABASE = "gefriertruhe.db"
MAX_FILES = 20_000

UNITS = {
    "Stück": Unit.PIECE,
    "Beutel": Unit.BAG,
    "Packung": Unit.PACK,
    "Portion": Unit.PORTION,
    "Dose": Unit.CAN,
    "Glas": Unit.JAR,
    "Becher": Unit.CUP,
    "g": Unit.GRAM,
    "kg": Unit.KILOGRAM,
    "l": Unit.LITER,
}
AGES = {"": Item.Age.EXACT, "ca": Item.Age.ESTIMATED, "unknown": Item.Age.UNKNOWN}

# Versions without configurable areas had exactly these two.
FIRST_AREAS = [
    {"id": "freezer", "name": "Gefrierschrank", "kind": "freezer", "icon": "schrank", "soon": 9},
    {"id": "pantry", "name": "Vorratsraum", "kind": "pantry", "icon": "regal", "soon": 30},
]


class ImportFailed(Exception):
    """Nothing has been changed. The message is shown to the user as it is."""


def read_database(content):
    """Return all tables as lists of dictionaries, with the last number given to a shelf."""
    with tempfile.TemporaryDirectory(dir=settings.DATA_DIR) as folder:
        path = Path(folder, "import.sqlite3")
        path.write_bytes(content)
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as source:
            source.row_factory = sqlite3.Row
            source.execute("PRAGMA trusted_schema = OFF")
            if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("damaged database")
            existing = {
                row[0]
                for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            tables = {}
            for name in ("items", "products", "history", "meta", "places", "areas", "favorites"):
                if name in existing:
                    rows = source.execute(f"SELECT * FROM {name}")  # noqa: S608
                    tables[name] = [dict(row) for row in rows]
                elif name in ("items", "products", "history", "meta"):
                    raise ValueError(f"table {name} is missing")
                else:
                    tables[name] = []
            last = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name = 'places'"
            ).fetchone()
    return tables, last[0] if last else 0


def description(row):
    return {
        "name": row["name"],
        "brand": row["brand"],
        "category": row["category"],
        "tags": row.get("tags", ""),
        "image": row["image"],
        "unit": UNITS[row.get("unit", "Stück")],
    }


def asked(row):
    """The other server keeps the time of the last question to Claude."""
    value = row.get("ai_checked", 0)
    return Asked.YES if value > 0 else Asked.DONE if value < 0 else Asked.NO


def quantity(value):
    return Decimal(str(round(value, 3)))


def is_open_estimate(row):
    """ "More than 6 months". Before version 39 only the age of 274 days gave it away."""
    if "frozen_open" in row:
        return bool(row["frozen_open"])
    age = date.today() - date.fromisoformat(row["frozen_on"])
    return row.get("frozen_kind") == "ca" and timedelta(273) <= age <= timedelta(334)


def lower(text):
    """Ignore the case the way SQLite does, only from A to Z."""
    return re.sub("[A-Z]", lambda letter: letter[0].lower(), text)


class Importer:
    def __init__(self, tables, last_shelf):
        self.tables = tables
        self.last_shelf = last_shelf
        self.areas = {}
        self.shelves = {}

    def run(self):
        restore.delete_stock()
        self.add_areas()
        self.add_shelves()
        self.add_products()
        self.add_items()
        self.add_favorites()
        self.add_withdrawals()
        self.set_next_label()

    def add_areas(self):
        rows = sorted(self.tables["areas"] or FIRST_AREAS, key=lambda row: row.get("pos", 0))
        for position, row in enumerate(rows):
            self.areas[row["id"]] = Area.objects.create(
                name=row["name"],
                kind=row["kind"],
                color=row.get("color", ""),
                soon=row["soon"],
                position=position,
                icon=row.get("icon", ""),
                drawing=json.loads(row.get("drawing") or "[]"),
                note=row.get("note", ""),
                in_recipes=bool(row.get("recipes", 1)),
            )

    def add_shelves(self):
        for row in self.tables["places"]:
            area = self.areas.get(row.get("area", "freezer"))
            if area:
                shelf = Shelf.objects.create(pk=row["id"], area=area, name=row["name"])
                self.shelves[area.pk, lower(shelf.name)] = shelf
        restore.never_below(Shelf, self.last_shelf)

    def shelf_for(self, area, row):
        name = row["location"]
        if not area or not name:
            return None
        shelf = self.shelves.get((area.pk, lower(name)))
        if not shelf and row["qty"] > 0:
            shelf = Shelf.objects.create(area=area, name=name)
            self.shelves[area.pk, lower(name)] = shelf
        return shelf

    def add_products(self):
        Product.objects.bulk_create(
            Product(
                **description(row),
                code=row["code"],
                minimum=quantity(row.get("minimum", 0)),
                minimum_area=self.areas.get(row.get("area", "freezer")),
                asked=asked(row),
            )
            for row in self.tables["products"]
        )

    def add_items(self):
        items = []
        for row in self.tables["items"]:
            area = self.areas.get(row.get("area", "freezer"))
            items.append(
                Item(
                    **description(row),
                    pk=row["id"],
                    code=row["code"],
                    quantity=quantity(row["qty"]),
                    area=area,
                    shelf=self.shelf_for(area, row),
                    stored_on=date.fromisoformat(row["frozen_on"]),
                    age=AGES[row.get("frozen_kind", "")],
                    age_open=is_open_estimate(row),
                    use_by=date.fromisoformat(row["use_by"]) if row["use_by"] else None,
                    note=row["note"],
                    asked=asked(row),
                    recheck=bool(row.get("recheck", 0)),
                    proposal=json.loads(row.get("proposal") or "{}"),
                )
            )
        Item.objects.bulk_create(items)

    def add_favorites(self):
        Favorite.objects.bulk_create(
            Favorite(
                **description(row),
                code=row["code"],
                quantity=quantity(row["qty"]),
                area=self.areas.get(row.get("area", "freezer")),
            )
            for row in self.tables["favorites"]
        )

    def add_withdrawals(self):
        known = {row["id"] for row in self.tables["items"]}
        Withdrawal.objects.bulk_create(
            Withdrawal(
                pk=row["id"],
                item_id=row["item_id"],
                quantity=quantity(row["qty"]),
                unit=UNITS[row.get("unit", "Stück")],
                taken_on=date.fromisoformat(row["taken_on"]),
                undone=bool(row["undone"]),
            )
            for row in self.tables["history"]
            if row["item_id"] in known
        )

    def set_next_label(self):
        """The counter never goes back, not even when an older backup is imported."""
        meta = {row["key"]: row["value"] for row in self.tables["meta"]}
        LabelCounter.mark_used(int(meta.get("next_label", 1)) - 1)


def replace_all(archive):
    """Runs inside a transaction. Backups of this app say so in info.json, the others do not."""
    try:
        info = json.loads(restore.read_entry(archive, "info.json", 10_000))
    except (KeyError, ValueError):
        info = {}
    if isinstance(info, dict) and info.get("format") == backup.FORMAT:
        content = restore.read_entry(archive, backup.DATABASE, restore.MAX_DATABASE)
        restore.replace_stock(content, info.get("server"))
        restore.restore_images(archive, "images")
    else:
        content = restore.read_entry(archive, DATABASE, restore.MAX_DATABASE)
        Importer(*read_database(content)).run()
        restore.restore_images(archive, "bilder")


def import_backup(file, kind="before-import"):
    """Replace the whole stock with the backup, or change nothing and raise ImportFailed."""
    try:
        with zipfile.ZipFile(file) as archive:
            if len(archive.namelist()) > MAX_FILES:
                raise ValueError("too many files")
            backup.make(kind)  # in case the wrong file was chosen
            with transaction.atomic():
                replace_all(archive)
    except restore.NewerVersion as error:
        raise ImportFailed(
            _("This backup comes from a newer version of StockMyFood. Please update first.")
        ) from error
    except (
        zipfile.BadZipFile,
        sqlite3.Error,
        DatabaseError,
        BadMigrationError,
        InconsistentMigrationHistory,
        ArithmeticError,
        AttributeError,
        NotImplementedError,
        LookupError,
        TypeError,
        ValueError,
        RuntimeError,
    ) as error:
        logger.warning("Import failed: %s", error)
        raise ImportFailed(_("This file is not a usable backup. Nothing was changed.")) from error
    images.drop_all_unused()
