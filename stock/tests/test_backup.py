import io
import json
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse

from household.models import Household, Role, User
from log.models import Entry
from stock import backup, services
from stock.models import Area, Item, LabelCounter, Product, Shelf, Withdrawal
from stock.restore import ALIAS

JPEG = b"\xff\xd8\xff picture"
CODE = "4001234567890"


class BackupTest(TransactionTestCase):
    """SQLite cannot copy a database inside the transaction of a TestCase."""

    def setUp(self):
        # Backups are read through a second connection that only exists meanwhile.
        databases = patch.object(type(self), "databases", {"default", ALIAS})
        databases.start()
        self.addCleanup(databases.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        settings = override_settings(DATA_DIR=self.data, IMAGE_DIR=self.data / "images")
        settings.enable()
        self.addCleanup(settings.disable)

        Household.objects.create(name="Secret household")
        self.owner = User.objects.create_user(
            "owner@example.com", "Olli", "correct horse battery", Role.OWNER
        )
        self.client.force_login(self.owner)
        self.freezer = Area.objects.create(name="Freezer", kind="freezer", soon=9)
        self.image = self.data / "images" / f"{CODE}.jpg"
        self.image.parent.mkdir()
        self.image.write_bytes(JPEG)
        self.peas = self.add(code=CODE, shelf="Drawer", minimum="2", use_by="2027-01-02")
        self.soup = self.add(name="Soup", label="new", age="6+", unit="can", quantity="0.5")
        Product.objects.filter(code=CODE).update(image=self.image.name)
        services.take(self.owner, {"id": self.peas.pk, "quantity": "1"})

    def add(self, **data):
        defaults = {"name": "Peas", "quantity": "3", "unit": "bag", "area": self.freezer.pk}
        return services.add(self.owner, defaults | data)

    def everything(self):
        models = (Area, Shelf, Product, Item, Withdrawal)
        return [list(model.objects.order_by("pk").values()) for model in models]

    def restore(self, name):
        return self.client.post(reverse("backup", args=[name]))

    def upload(self, content):
        file = SimpleUploadedFile("backup.zip", content)
        return self.client.post(reverse("import"), {"backup": file, "replace": "on"})

    def test_restoring_brings_everything_back(self):
        before = self.everything()
        name = backup.make("manual").name
        services.delete(self.owner, {"id": self.peas.pk})
        Product.objects.all().delete()
        self.image.unlink()
        self.add(name="Later")
        self.assertRedirects(self.restore(name), reverse("home"), fetch_redirect_response=False)
        self.assertEqual(self.everything(), before)
        self.assertEqual(self.image.read_bytes(), JPEG)
        self.assertCountEqual([b.kind for b in backup.saved()], ["before-restore", "manual"])
        # Accounts are not touched, so everybody stays logged in.
        self.assertEqual(self.client.get(reverse("backups")).status_code, 200)

    def test_printed_codes_stay_unique(self):
        name = backup.make("manual").name
        later = services.read_shelf({"shelf": "Later"}, self.freezer)
        gone = services.read_shelf({"shelf": "Gone"}, self.freezer)
        number = gone.pk
        gone.delete()
        LabelCounter.take(24)
        self.restore(name)
        self.assertEqual(Shelf.objects.get(name="Later").pk, later.pk)
        self.assertGreater(Shelf.objects.create(area=self.freezer, name="New").pk, number)
        self.assertEqual(LabelCounter.take_next(), "GT-0026")

    def test_no_people_and_no_secrets_inside(self):
        with zipfile.ZipFile(backup.make("manual")) as archive:
            names = set(archive.namelist())
            content = b"".join(archive.read(name) for name in names)
        self.assertEqual(names, {"info.json", backup.DATABASE, f"images/{CODE}.jpg"})
        session = self.client.session.session_key.encode()
        for secret in (b"owner@example.com", b"Olli", b"pbkdf2", b"Secret household", session):
            self.assertNotIn(secret, content)

    def test_the_log_stays_out(self):
        self.client.get(reverse("backups"))
        path = backup.make("manual")
        with zipfile.ZipFile(path) as archive:
            copy = self.data / "copy.sqlite3"
            copy.write_bytes(archive.read("stockmyfood.sqlite3"))
        with closing(sqlite3.connect(copy)) as database:
            self.assertEqual(database.execute("SELECT count(*) FROM log_entry").fetchone()[0], 0)
        self.assertTrue(Entry.objects.exists())
        self.restore(path.name)
        self.assertEqual(Entry.objects.latest("pk").event, "backup_restored")

    def test_on_another_server(self):
        content = backup.make("manual").read_bytes()
        for model in (Withdrawal, Item, Product, Shelf, Area):
            model.objects.all().delete()
        with patch("stock.restore.server_id", return_value="another"):
            response = self.upload(content)
        self.assertTemplateUsed(response, "stock/import_done.html")
        peas = Item.objects.get(pk=self.peas.pk)
        self.assertEqual((peas.quantity, peas.shelf.name), (2, "Drawer"))
        # The person with this number is somebody else there.
        self.assertIsNone(peas.added_by)
        self.assertIsNone(Withdrawal.objects.get().taken_by)

    def changed(self, sql):
        """A backup whose database has been changed."""
        with zipfile.ZipFile(backup.make("manual")) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        path = self.data / "changed.sqlite3"
        path.write_bytes(files[backup.DATABASE])
        with closing(sqlite3.connect(path)) as database:
            database.executescript(sql)
        files[backup.DATABASE] = path.read_bytes()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return buffer.getvalue()

    def test_unusable_files_change_nothing(self):
        before = self.everything()
        future = "INSERT INTO django_migrations (app, name, applied) VALUES ('stock', '9999', '')"
        cases = {
            "newer": (future, "newer version"),
            "other app": ("DELETE FROM django_migrations", "not a usable backup"),
            "no items": ("DROP TABLE stock_item", "not a usable backup"),
            "nowhere": ("DELETE FROM stock_area", "not a usable backup"),
        }
        for name, (sql, message) in cases.items():
            with self.subTest(name):
                self.assertContains(self.upload(self.changed(sql)), message)
                self.assertEqual(self.everything(), before)

    def test_from_an_older_version(self):
        self.addCleanup(call_command, "migrate", verbosity=0)
        call_command("migrate", "stock", "0001", verbosity=0)
        call_command("backup", "--before-update", stdout=io.StringIO())
        call_command("migrate", verbosity=0)
        call_command("backup", "--before-update", stdout=io.StringIO())  # nothing to do
        (saved,) = backup.saved()
        self.assertEqual(saved.kind, "before-update")
        before = self.everything()
        Item.objects.all().delete()
        self.restore(saved.name)
        self.assertEqual(self.everything(), before)

    def test_full_disk_changes_nothing(self):
        name = backup.make("manual").name
        before = self.everything()
        data = {"what": "all", "sure": "on"}
        with patch("stock.backup.os.replace", side_effect=OSError), self.assertLogs(level="ERROR"):
            self.assertRedirects(self.restore(name), reverse("backup", args=[name]))
            response = self.client.post(reverse("empty_stock"), data)
        self.assertContains(response, "nothing was changed")
        self.assertEqual(self.everything(), before)

    def test_emptying(self):
        self.client.post(reverse("empty_stock"), {"what": "all"})  # without the tick
        self.assertEqual(Item.objects.count(), 2)
        self.client.post(reverse("empty_stock"), {"what": "stock", "sure": "on"})
        self.assertFalse(Item.objects.exists() or Withdrawal.objects.exists())
        self.assertTrue(Product.objects.exists() and Shelf.objects.exists())
        self.assertTrue(self.image.exists())
        self.client.post(reverse("empty_stock"), {"what": "all", "sure": "on"})
        self.assertFalse(Product.objects.exists() or self.image.exists())
        self.assertEqual(LabelCounter.take_next(), "GT-0002")
        self.assertEqual({b.kind for b in backup.saved()}, {"before-emptying"})

    def test_pages(self):
        self.client.post(reverse("backups"))
        (saved,) = backup.saved()
        self.assertContains(self.client.get(reverse("backups")), "2 entries")
        self.assertContains(self.client.get(reverse("backup", args=[saved.name])), "By hand")
        response = self.client.get(reverse("backup_download", args=[saved.name]))
        self.assertIn(f"stockmyfood-{saved.name}", response.headers["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(b"".join(response))) as archive:
            self.assertEqual(json.loads(archive.read("info.json"))["entries"], 2)
        for name in ("..", "secret_key", "2026-01-01_000000_manual.zip"):
            self.assertEqual(self.client.get(f"/backups/{name}/download/").status_code, 404)
        self.client.post(reverse("backup_delete", args=[saved.name]))
        self.assertEqual(backup.saved(), [])


class ScheduleTest(SimpleTestCase):
    def test_once_a_day_at_night(self):
        last = date(2026, 5, 10)
        for day, hour, due in ((10, 23, False), (11, 2, False), (11, 3, True), (12, 0, True)):
            with self.subTest(day=day, hour=hour):
                self.assertEqual(backup.is_due(datetime(2026, 5, day, hour), last), due)
        self.assertTrue(backup.is_due(datetime(2026, 5, 10, 1), None))

    def test_automatic_ones_do_not_push_out_the_others(self):
        with tempfile.TemporaryDirectory() as folder, override_settings(DATA_DIR=Path(folder)):
            backup.folder().mkdir()
            for day in range(1, 29):
                (backup.folder() / f"2026-05-{day:02}_030000_daily.zip").touch()
            (backup.folder() / "2026-04-01_120000_manual.zip").touch()
            backup.delete_old()
            names = [saved.name for saved in backup.saved()]
        self.assertEqual(len(names), backup.KEEP_DAILY + 1)
        self.assertEqual(names[0], "2026-05-28_030000_daily.zip")
        self.assertEqual(names[-1], "2026-04-01_120000_manual.zip")
