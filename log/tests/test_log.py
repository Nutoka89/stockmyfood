from datetime import timedelta
from unittest.mock import patch

from django.db import DatabaseError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import override

from household.models import Household, Invitation, Role
from household.tests.test_permissions import PASSWORD
from log import record
from log.devices import device
from log.models import Entry, Level, LogSettings
from log.texts import EVENTS, entry_text
from stock.models import Item
from stock.tests.base import StockTestCase

IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"
)


class LogTestCase(StockTestCase):
    def setUp(self):
        super().setUp()
        record.SEEN.clear()

    def texts(self, **filters):
        entries = Entry.objects.filter(**filters).order_by("pk")
        return [entry_text(entry.event, entry.details) for entry in entries]

    def record(self, level):
        LogSettings.objects.update_or_create(pk=1, defaults={"level": level})


class RecordTest(LogTestCase):
    def test_the_way_of_an_entry(self):
        peas = self.add(shelf="Drawer 1")
        self.call(
            "edit", id=peas.pk, name="Fine peas", quantity="4", unit="bag", note="secret", shelf=""
        )
        taken = self.call("take", id=peas.pk, quantity="1")
        self.call("undo", withdrawal=taken["withdrawal"])
        self.call("move", id=peas.pk, quantity="1", area=self.pantry.pk)
        self.call("take", id=peas.pk, quantity="3")
        self.call("delete", id=Item.objects.in_stock().get().pk)
        self.assertEqual(
            self.texts(),
            [
                "Stored: 3 bags Peas, Freezer, Drawer 1",
                "Edited: Fine peas (Amount: 4 bags instead of 3 bags, Name: Fine peas instead of "
                "Peas, Compartment: empty instead of Drawer 1, Note)",
                "Taken out: 1 bag Fine peas, 3 bags left",
                "Put back: 1 bag Fine peas",
                "Moved: 1 bag Fine peas to Pantry",
                "Taken out: 3 bags Fine peas",
                "Entry deleted: 1 bag Fine peas",
            ],
        )
        self.assertNotIn("secret", str(list(Entry.objects.values())))
        self.assertEqual(set(Entry.objects.values_list("person", flat=True)), {"Mika"})

    def test_putting_back_on_the_page(self):
        taken = self.call("take", id=self.add().pk, quantity="1")
        self.client.post(reverse("history"), {"withdrawal": taken["withdrawal"]})
        self.assertEqual(self.texts()[-1], "Put back: 1 bag Peas")

    def test_scans(self):
        self.add(code="4001234567890")
        self.call("scan", code="4001234567890")
        self.call("scan", code="GT-0009")
        self.assertEqual(
            self.texts(event__startswith="scanned"),
            ["Scanned: 4001234567890 (Peas)", "Scanned: GT-0009 (unknown)"],
        )

    def test_what_was_refused(self):
        peas = self.add()
        self.call("take", 409, id=peas.pk, quantity="9")
        entry = Entry.objects.latest("pk")
        self.assertTrue(entry.failed)
        self.assertEqual(self.texts()[-1], "Did not work: There is not that much left.")

    def test_visits_and_coming_back(self):
        self.client.get(reverse("home"))
        self.state()  # part of opening the page
        self.client.get(reverse("shopping"))
        record.SEEN.update({key: seen - 601 for key, seen in record.SEEN.items()})
        self.state()
        self.assertEqual(
            self.texts(),
            ["Opened StockMyFood", "Opened: Shopping list", "Came back to StockMyFood"],
        )

    def test_levels(self):
        self.record(Level.OFF)
        self.add()
        self.assertFalse(Entry.objects.exists())
        self.record(Level.CHANGES)
        self.client.get(reverse("home"))
        self.add()
        self.assertEqual(self.texts(), ["Stored: 3 bags Peas, Freezer"])
        self.record(Level.ALL)
        self.state()
        self.assertEqual(self.texts()[-1], "Loaded the stock")

    def test_login(self):
        self.client.logout()
        login = reverse("login")
        self.client.post(login, {"username": self.member.email, "password": "wrong password"})
        self.client.post(login, {"username": self.member.email, "password": PASSWORD})
        self.client.post(reverse("logout"))
        self.assertEqual(self.texts(), ["Login refused", "Logged in", "Logged out"])
        self.assertEqual(
            list(Entry.objects.order_by("pk").values_list("person", "failed")),
            [("", True), ("Mika", False), ("Mika", False)],
        )
        self.assertNotIn("wrong", str(list(Entry.objects.values())))

    def test_no_secret_part_of_a_link(self):
        self.record(Level.ALL)
        self.client.logout()
        _invitation, token = Invitation.issue(self.owner, Role.MEMBER)
        self.client.get(reverse("join", args=[token]))
        self.client.get(reverse("join", args=["made-up"]))
        paths = set(Entry.objects.values_list("path", flat=True))
        self.assertEqual(paths, {"/join/<str:token>/"})

    def test_strangers_do_not_fill_it(self):
        self.client.logout()
        for path in ("/wp-login.php", "/.env", reverse("join", args=["made-up"])):
            self.client.get(path)
        self.assertFalse(Entry.objects.exists())

    @override_settings(SETUP="browser")
    def test_without_login(self):
        Household.objects.update(open_access=True)
        self.client.logout()
        self.client.post(
            reverse("api_add"),
            {"name": "Peas", "quantity": "1", "unit": "bag", "area": self.freezer.pk},
            content_type="application/json",
            headers={"user-agent": IPHONE},
        )
        entry = Entry.objects.get()
        self.assertEqual(
            (entry.person, entry.device, entry.address), ("", "iPhone, Safari 26", "127.0.0.1")
        )

    def test_never_stops_the_app(self):
        with (
            patch("log.record.Entry.objects.bulk_create", side_effect=DatabaseError),
            self.assertLogs("log.record", "ERROR"),
        ):
            self.add()
        self.assertEqual(Item.objects.count(), 1)

    def test_old_entries_go(self):
        old = Entry.objects.create(level=1, event="login", at=timezone.now() - timedelta(days=31))
        new = Entry.objects.create(level=1, event="login")
        Entry.drop_old(30)
        self.assertEqual(list(Entry.objects.all()), [new])
        self.assertNotEqual(old.pk, new.pk)
        with patch.object(Entry, "MAX_COUNT", 2):
            for _number in range(3):
                Entry.objects.create(level=1, event="login")
            Entry.drop_old(30)
        self.assertEqual(Entry.objects.count(), 2)

    def test_every_sentence_can_be_built(self):
        details = {
            "name": "Peas",
            "old": "Beans",
            "quantity": "0.5",
            "unit": "kg",
            "left": "1",
            "area": "Freezer",
            "shelf": "",
            "changes": [["use_by", "", "2027-01-31"], ["category", "Gemüse", ""], ["note"]],
            "code": "GT-0001",
            "first": "GT-0001",
            "last": "GT-0002",
            "count": 3,
            "limit": 5,
            "version": "1.0",
            "page": "history",
            "message": "No.",
        }
        for language in ("en", "de", "fr"):
            for event in EVENTS:
                with (
                    self.subTest(event=event, language=language),
                    override(language),
                ):
                    self.assertNotIn("%(", entry_text(event, details))

    def test_devices(self):
        app = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605 Mobile/15E"
        edge = "Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/141.0 Safari/537.36 Edg/141.0"
        self.assertEqual(device(IPHONE), "iPhone, Safari 26")
        self.assertEqual(device(app), "iPhone, home screen")
        self.assertEqual(device(edge), "Windows, Edge 141")
        self.assertEqual(device("curl/8.5"), "curl")
        self.assertEqual(device(""), "")


class PageTest(LogTestCase):
    def setUp(self):
        super().setUp()
        self.add()
        self.add(name="Beans", unit="can", area=self.pantry.pk)
        self.client.get(reverse("shopping"))
        self.call("take", 404, id=99, quantity="1")
        self.client.force_login(self.owner)

    def page(self, **filters):
        return self.client.get(reverse("log"), filters)

    def found(self, **filters):
        return [entry.text for entry in self.page(**filters).context["entries"]]

    def test_filters(self):
        beans, peas = "Stored: 3 cans Beans, Pantry", "Stored: 3 bags Peas, Freezer"
        refused = "Did not work: This entry is no longer in stock."
        shopping = "Opened: Shopping list"
        self.assertEqual(self.found(), [refused, shopping, beans, peas])
        self.assertEqual(self.found(kind="failed")[0], refused)
        self.assertEqual(self.found(q="PEAS freezer"), [peas])
        self.assertEqual(self.found(kind="visits"), [shopping])
        senders = self.page().context["senders"]
        mika = next(sender for sender in senders if sender["person"] == "Mika")
        self.assertEqual(self.found(who=mika["newest"], kind="changes"), [refused, beans, peas])
        self.assertEqual(self.page(who="x", before="x", kind="x").status_code, 200)

    def test_all_devices_of_a_person_belong_together(self):
        for agent in (IPHONE, "curl/8.5"):
            self.client.get(reverse("recipes"), headers={"user-agent": agent})
        self.client.logout()
        self.client.post(reverse("login"), {"username": "x@example.com", "password": "wrong"})
        self.client.force_login(self.owner)
        listed = [sender["text"] for sender in self.page().context["senders"]]
        self.assertEqual(len(listed), len(set(listed)))
        self.assertIn("Not logged in", listed)
        self.assertContains(self.page(), "iPhone, Safari 26")  # in the details

    @override_settings(SETUP="browser")
    def test_without_a_login_it_is_by_device(self):
        Household.objects.update(open_access=True)
        self.client.get(reverse("home"), headers={"user-agent": IPHONE})
        listed = " ".join(sender["text"] for sender in self.page().context["senders"])
        self.assertIn("iPhone, Safari 26 · 127.0.0.1", listed)
        self.assertContains(self.page(), "All devices")

    def test_older_entries(self):
        with patch("log.views.PAGE", 2):
            first = self.page(kind="changes")
            self.assertEqual(len(first.context["entries"]), 2)
            second = self.client.get(f"{reverse('log')}?{first.context['older']}")
        self.assertEqual(
            [entry.text for entry in second.context["entries"]], ["Stored: 3 bags Peas, Freezer"]
        )
        self.assertFalse(second.context["older"])

    def test_names_are_shown_as_text(self):
        self.add(name="<b>Peas</b>")
        self.assertContains(self.page(), "&lt;b&gt;Peas&lt;/b&gt;")

    def test_settings(self):
        page = reverse("log_settings")
        self.client.post(page, {"action": "settings", "level": 1, "days": 7})
        settings = LogSettings.objects.get()
        self.assertEqual((settings.level, settings.days), (1, 7))
        self.client.post(page, {"action": "clear"})
        self.assertGreater(Entry.objects.count(), 1)
        self.client.post(page, {"action": "clear", "sure": "on"})
        self.assertEqual(self.texts(), ["Log cleared"])
