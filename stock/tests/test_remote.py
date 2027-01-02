import json
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from household.models import AccessKey, Household, Role
from log.models import Entry
from stock.models import Product, ShoppingEntry

from .base import StockTestCase

AGENT = "HomeAssistant/2026.12.4 aiohttp/3.13.2 Python/3.14"


class RemoteTest(StockTestCase):
    def setUp(self):
        super().setUp()
        self.member.change_role(Role.OWNER)
        self.key, token = AccessKey.issue(self.member, "Home Assistant")
        self.headers = {"authorization": f"Bearer {token}", "user-agent": AGENT}

    def remote(self, name="stock", status=200, /, **data):
        url, client = reverse(f"remote_{name}"), self.client_class(enforce_csrf_checks=True)
        if name == "stock":
            response = client.get(url, headers=self.headers)
        else:
            response = client.post(url, json.dumps(data), "application/json", headers=self.headers)
        self.assertEqual(response.status_code, status)
        return response.json()

    def test_needs_a_key(self):
        Household.objects.update(open_access=True)
        for name in ("stock", "add", "change", "remove"):
            for value in ("", "Bearer", "Bearer ", "Bearer smf_wrong", "Basic abc"):
                with self.subTest(name=name, value=value):
                    self.headers["authorization"] = value
                    self.remote(name, 401)
                    url = reverse(f"remote_{name}")
                    # Neither does the cookie of somebody who is logged in count.
                    self.assertEqual(self.client.get(url).status_code, 401)

    def test_the_key_opens_nothing_else(self):
        for name in ("api_state", "manage", "access_keys", "export"):
            response = self.client_class().get(reverse(name), headers=self.headers)
            self.assertIn(reverse("login"), response.headers["Location"])

    def test_ends_with_its_owner(self):
        self.remote()
        other = type(self.member).objects.create_user("x@example.com", "X", "x", Role.OWNER)
        self.member.change_role(Role.MEMBER)
        self.remote("stock", 401)
        _key, token = AccessKey.issue(other, "Home Assistant")
        self.headers["authorization"] = f"Bearer {token}"
        self.remote()
        self.member.change_role(Role.OWNER)
        other.remove()
        self.remote("stock", 401)

    def test_stock(self):
        today = timezone.localdate()
        self.add(name="Peas", stored_on=str(today - timedelta(days=400)))
        self.add(name="Rice", area=self.pantry.pk, use_by=str(today + timedelta(days=300)))
        self.add(name="Milk", area=self.pantry.pk, use_by=str(today - timedelta(days=1)))
        data = self.remote()
        items = {item["name"]: item for item in data["items"]}
        self.assertEqual({area["name"] for area in data["areas"]}, {"Freezer", "Pantry"})
        self.assertEqual(data["soon"], [items["Milk"]["id"], items["Peas"]["id"]])
        self.assertEqual(items["Rice"]["use_until"], str(today + timedelta(days=300)))
        self.assertFalse(items["Rice"]["soon"])
        frozen_until = today - timedelta(days=400) + timedelta(days=int(self.freezer.soon * 30.44))
        self.assertEqual(items["Peas"]["use_until"], str(frozen_until))
        self.assertIsNone(items["Peas"]["use_by"])
        self.assertIn("frozen", items["Peas"]["when"])

    def test_texts_in_the_language_of_home_assistant(self):
        self.add(name="Peas", quantity="2", unit="bag")
        self.headers["accept-language"] = "de"
        self.assertEqual(self.remote()["items"][0]["amount"], "2 Beutel")

    def test_unchanged_stock_is_not_sent_again(self):
        url = reverse("remote_stock")
        tag = self.client.get(url, headers=self.headers).headers["ETag"]
        again = self.client.get(url, headers=self.headers | {"if-none-match": tag})
        self.assertEqual(again.status_code, 304)
        self.add(name="Peas")
        again = self.client.get(url, headers=self.headers | {"if-none-match": tag})
        self.assertEqual(again.status_code, 200)

    def test_shopping_list(self):
        answer = self.remote("add", name="Butter")
        key = answer["id"]
        self.assertEqual(
            answer["shopping"], [{"id": key, "name": "Butter", "done": False, "details": ""}]
        )
        entry = self.remote("change", id=key, name="Salted butter", done=True)["shopping"][0]
        self.assertEqual((entry["name"], entry["done"]), ("Salted butter", True))
        self.assertEqual(self.remote("remove", id=key)["shopping"], [])
        self.assertFalse(ShoppingEntry.objects.exists())
        self.remote("remove", id=key)
        self.remote("add", 400, name="")
        self.remote("change", 400, id="x1", done=True)
        self.remote("change", 400, id=key, name="")

    def test_products_are_only_ticked_off(self):
        self.add(code="4001234567890", quantity="1", minimum="4")
        entry = self.remote()["shopping"][0]
        self.assertTrue(self.remote("remove", id=entry["id"])["shopping"][0]["done"])
        self.assertTrue(Product.objects.exists())
        self.assertFalse(self.remote("change", id=entry["id"], done=False)["shopping"][0]["done"])
        self.remote("change", 400, id=entry["id"], name="Other")
        self.remote("remove", id=entry["id"])
        self.assertEqual(self.remote("remove", id=entry["id"])["shopping"], [])

    def test_log_names_the_device_and_skips_the_asking(self):
        Entry.objects.all().delete()
        self.remote()
        self.assertFalse(Entry.objects.exists())
        self.remote("add", name="Butter")
        entry = Entry.objects.get()
        self.assertEqual((entry.event, entry.device), ("shopping_added", "Home Assistant"))


class AccessKeyPageTest(StockTestCase):
    def test_create_and_delete(self):
        self.member.change_role(Role.OWNER)
        page = reverse("access_keys")
        response = self.client.post(page, {"name": "Cellar"})
        self.assertContains(response, "smf_")
        self.assertContains(response, 'value="http://localhost:8000"')
        key = AccessKey.objects.get()
        self.assertNotIn(key.token_hash, response.text)
        self.assertContains(self.client.get(page), "Cellar")
        self.assertNotContains(self.client.get(page), "smf_")
        self.client.post(reverse("access_key_delete", args=[key.pk]))
        self.assertFalse(AccessKey.objects.exists())

    def test_not_endlessly_many(self):
        self.member.change_role(Role.OWNER)
        for number in range(AccessKey.MAX_COUNT):
            AccessKey.issue(self.member, str(number))
        self.client.post(reverse("access_keys"), {"name": "One more"})
        self.assertEqual(AccessKey.objects.count(), AccessKey.MAX_COUNT)
