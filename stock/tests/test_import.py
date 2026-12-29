import io
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse

from stock.models import Area, Favorite, Item, LabelCounter, Product, Shelf, Withdrawal

from .base import StockTestCase

JPEG = b"\xff\xd8\xff picture"
DESCRIPTION = "name TEXT, brand TEXT, category TEXT, image TEXT, unit TEXT, tags TEXT, area TEXT"
TABLES = f"""
CREATE TABLE products (code TEXT PRIMARY KEY, minimum REAL, {DESCRIPTION});
CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT, qty REAL, location TEXT,
  frozen_on TEXT, use_by TEXT, note TEXT, frozen_kind TEXT, frozen_open INTEGER, {DESCRIPTION});
CREATE TABLE history (id INTEGER PRIMARY KEY, item_id INTEGER, qty REAL, taken_on TEXT,
  undone INTEGER, unit TEXT);
CREATE TABLE places (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT COLLATE NOCASE, area TEXT);
CREATE TABLE areas (id TEXT PRIMARY KEY, name TEXT, kind TEXT, icon TEXT, drawing TEXT, color TEXT,
  note TEXT, soon INTEGER, recipes INTEGER, pos INTEGER);
CREATE TABLE favorites (id INTEGER PRIMARY KEY, code TEXT, qty REAL, {DESCRIPTION});
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
"""


def described(name, unit="Stück", area="freezer", **more):
    empty = {"brand": "", "category": "", "image": "", "tags": ""}
    return {"name": name, "unit": unit, "area": area, **empty, **more}


def item(pk, name, qty, **more):
    fixed = {"code": "", "location": "", "frozen_on": "2026-03-04", "use_by": "", "note": ""}
    age = {"frozen_kind": "", "frozen_open": 0}
    return described(name, **({"id": pk, "qty": qty} | fixed | age | more))


CONTENT = {
    "areas": [
        dict(id="pantry", name="Keller", kind="pantry", icon="regal", drawing="", color="red",
             note="links", soon=14, recipes=0, pos=1),
        dict(id="freezer", name="Truhe", kind="freezer", icon="eigen", drawing='["M1 2L3 4"]',
             color="", note="", soon=9, recipes=1, pos=0),
    ],
    "places": [
        {"id": 3, "name": "Korb 1", "area": "freezer"},
        {"id": 7, "name": "Korb 1", "area": "pantry"},
    ],
    "items": [
        item(5, "Erbsen", 2.5, unit="Beutel", code="4001234567890", location="korb 1",
             image="4001234567890.jpg", brand="Grün", category="Gemüse", tags="fein, grün"),
        item(6, "Suppe", 0.5, code="GT-0012", frozen_kind="ca", frozen_open=1, note="scharf"),
        item(9, "Mehl", 750, unit="g", area="pantry", location="Neu", use_by="2027-02-03",
             frozen_kind="unknown"),
        item(11, "Weg", 0, area="gone", location="Alt"),
    ],
    "products": [
        {"code": "4001234567890", "minimum": 2, **described("Erbsen fein", "Beutel")},
    ],
    "history": [
        {"id": 1, "item_id": 11, "qty": 1, "taken_on": "2026-05-06", "undone": 0, "unit": "Stück"},
        {"id": 2, "item_id": 5, "qty": .5, "taken_on": "2026-05-07", "undone": 1, "unit": "Beutel"},
        {"id": 3, "item_id": 99, "qty": 1, "taken_on": "2026-05-07", "undone": 0, "unit": "Stück"},
    ],
    "favorites": [{"id": 1, "code": "", "qty": 4, **described("Brötchen")}],
    "meta": [{"key": "next_label", "value": "41"}],
}  # fmt: skip


def backup(content=CONTENT, images=None, tables=TABLES, last_shelf=20):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "old.db")
        with closing(sqlite3.connect(path)) as database:
            database.executescript(tables)
            for table, rows in content.items():
                for row in rows:
                    names, marks = ", ".join(row), ", ".join("?" * len(row))
                    database.execute(
                        f"INSERT INTO {table} ({names}) VALUES ({marks})", list(row.values())
                    )
            database.execute("UPDATE sqlite_sequence SET seq = ? WHERE name='places'", [last_shelf])
            database.commit()
        return archive({"info.json": b"{}", "gefriertruhe.db": path.read_bytes(), **(images or {})})


def archive(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as target:
        for name, content in files.items():
            target.writestr(name, content)
    return buffer.getvalue()


class ImportTest(StockTestCase):
    def setUp(self):
        self.client.force_login(self.owner)
        # SQLite cannot copy a database inside the transaction of a TestCase, see test_backup.py.
        patcher = patch("stock.backup.make")
        self.make_backup = patcher.start()
        self.addCleanup(patcher.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        settings = override_settings(DATA_DIR=self.data, IMAGE_DIR=self.data / "images")
        settings.enable()
        self.addCleanup(settings.disable)

    def upload(self, content, **data):
        file = SimpleUploadedFile("backup.zip", content)
        return self.client.post(reverse("import"), {"backup": file, **data})

    def assertTaken(self, response):
        self.assertTemplateUsed(response, "stock/import_done.html")

    def assertRefused(self, response):
        self.assertContains(response, "Nothing was changed")
        self.assertEqual(list(Area.objects.all()), [self.freezer, self.pantry])

    def test_everything_arrives_as_it_was(self):
        self.assertTaken(self.upload(backup()))
        peas, soup, flour, gone = Item.objects.order_by("pk")
        self.assertEqual([i.pk for i in (peas, soup, flour, gone)], [5, 6, 9, 11])

        self.assertEqual((peas.quantity, peas.unit), (Decimal("2.5"), "bag"))
        self.assertEqual((peas.name, peas.brand, peas.category), ("Erbsen", "Grün", "Gemüse"))
        self.assertEqual((peas.tags, peas.image), ("fein, grün", "4001234567890.jpg"))
        self.assertEqual((peas.stored_on, peas.age, peas.use_by), (date(2026, 3, 4), "", None))
        self.assertEqual((peas.area.name, peas.shelf.code), ("Truhe", "FACH-0003"))

        # Half a piece is a mistake, but it stays.
        self.assertEqual(
            (soup.quantity, soup.unit, soup.code), (Decimal("0.5"), "piece", "GT-0012")
        )
        self.assertEqual((soup.age, soup.age_open, soup.note), ("estimated", True, "scharf"))

        self.assertEqual((flour.quantity, flour.unit, flour.age), (750, "g", "unknown"))
        self.assertEqual((flour.area.name, flour.use_by), ("Keller", date(2027, 2, 3)))
        self.assertEqual((gone.quantity, gone.area, gone.shelf), (0, None, None))

        product = Product.objects.get()
        self.assertEqual((product.name, product.minimum), ("Erbsen fein", 2))
        self.assertEqual(product.minimum_area.name, "Truhe")
        favorite = Favorite.objects.get()
        self.assertEqual((favorite.name, favorite.quantity), ("Brötchen", 4))
        taken = [(w.item_id, w.quantity, w.undone) for w in Withdrawal.objects.order_by("pk")]
        self.assertEqual(taken, [(11, 1, False), (5, Decimal("0.5"), True)])

    def test_areas_keep_order_and_settings(self):
        self.upload(backup())
        chest, cellar = Area.objects.all()
        self.assertEqual((chest.name, chest.kind, chest.soon), ("Truhe", "freezer", 9))
        self.assertEqual((chest.icon, chest.drawing), ("eigen", ["M1 2L3 4"]))
        self.assertEqual((cellar.color, cellar.note, cellar.in_recipes), ("red", "links", False))

    def test_printed_numbers_are_not_given_out_again(self):
        self.upload(backup(last_shelf=20))
        self.assertEqual(self.call("scan", code="FACH-0007")["shelf"], "Korb 1")
        self.assertEqual(Shelf.objects.get(name="Neu").pk, 21)
        area = Area.objects.first()
        self.assertEqual(self.add(area=area.pk, label="new").code, "GT-0041")

    def test_label_counter_never_goes_back(self):
        LabelCounter.mark_used(99)
        self.upload(backup())
        self.assertEqual(LabelCounter.objects.get().next_number, 100)

    def test_version_before_areas_and_open_estimates(self):
        guess = (date.today() - timedelta(days=280)).isoformat()
        row = {k: v for k, v in item(1, "Alt", 1).items() if k not in ("frozen_open", "area")}
        old = {
            "items": [row | {"frozen_kind": "ca", "frozen_on": guess}],
            "places": [{"id": 2, "name": "6"}],
            "meta": CONTENT["meta"],
        }
        tables = TABLES.replace(" frozen_open INTEGER,", "").replace(", area TEXT", "")
        tables = tables.replace("CREATE TABLE areas", "CREATE TABLE something_else")
        self.assertTaken(self.upload(backup(old, tables=tables)))
        self.assertEqual([a.name for a in Area.objects.all()], ["Gefrierschrank", "Vorratsraum"])
        self.assertTrue(Item.objects.get().age_open)
        self.assertEqual(Shelf.objects.get().area.kind, "freezer")

    def test_images(self):
        images = {
            "bilder/4001234567890.jpg": JPEG,
            "bilder/12345678.jpg": JPEG,  # used nowhere
            "bilder/87654321.jpg": b"<script>",
            "bilder/../../evil.jpg": JPEG,
        }
        self.upload(backup(images=images))
        files = [path.name for path in self.data.rglob("*.jpg")]
        self.assertEqual(files, ["4001234567890.jpg"])

    def test_replacing_needs_a_tick(self):
        self.add(name="Mine")
        response = self.upload(backup())
        self.assertTemplateUsed(response, "stock/import.html")
        self.assertEqual(Item.objects.get().name, "Mine")
        self.make_backup.assert_not_called()
        self.assertTaken(self.upload(backup(), replace="on"))
        self.assertFalse(Item.objects.filter(name="Mine").exists())
        self.make_backup.assert_called_once()

    def test_same_backup_twice_gives_the_same(self):
        self.upload(backup())
        first = self.state()
        self.assertTaken(self.upload(backup(), replace="on"))
        second = self.state()
        for item_json in first["items"] + second["items"]:
            del item_json["area"]
        self.assertEqual(first["items"], second["items"])

    def test_unusable_files_change_nothing(self):
        no_unit = {**CONTENT, "items": [item(1, "X", 1, unit="Fass")]}
        no_date = {**CONTENT, "items": [item(1, "X", 1, frozen_on="gestern")]}
        negative = {**CONTENT, "items": [item(1, "X", -1)]}
        lost = {**CONTENT, "items": [item(1, "X", 1, area="gone")]}
        cases = {
            "no zip": b"hello",
            "no database": archive({"info.json": b"{}"}),
            "no sqlite": archive({"gefriertruhe.db": b"hello" * 500}),
            "other database": backup({}, tables="CREATE TABLE places (id INTEGER PRIMARY KEY "
                                                "AUTOINCREMENT)"),
            "unknown unit": backup(no_unit),
            "bad date": backup(no_date),
            "negative": backup(negative),
            "in stock but nowhere": backup(lost),
        }  # fmt: skip
        for name, content in cases.items():
            with self.subTest(name):
                self.assertRefused(self.upload(content))
