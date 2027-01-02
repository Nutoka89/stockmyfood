from datetime import timedelta
from decimal import Decimal

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from stock import shopping
from stock.models import Product, ShoppingEntry

from .base import StockTestCase

BARCODE = "4001234567890"


class UnitTest(SimpleTestCase):
    def test_amounts_in_the_unit_of_the_minimum(self):
        for quantity, unit, wanted, expected in (
            (2, "bag", "pack", 2),
            (300, "g", "pack", 1),
            (500, "g", "kg", Decimal("0.5")),
            (2, "kg", "g", 2000),
            (1, "l", "g", 0),
            (3, "can", "g", 0),
        ):
            with self.subTest(unit=unit, wanted=wanted):
                self.assertEqual(shopping.in_unit(Decimal(quantity), unit, wanted), expected)


class ShoppingTest(StockTestCase):
    def missing(self):
        return {rule["name"]: rule["missing"] for rule in self.state()["shopping"]}

    def change(self, minimum, code=BARCODE):
        data = {"code": code, "minimum": minimum}
        return self.client.post(reverse("shopping"), data, follow=True)

    def test_counts_all_storage_places(self):
        self.add(code=BARCODE, quantity="1", minimum="4")
        self.assertEqual(self.missing(), {"Peas": 3})
        self.add(code=BARCODE, quantity="3", area=self.pantry.pk)
        self.assertEqual(self.missing(), {"Peas": 0})

    def test_taking_says_when_it_falls_below(self):
        item = self.add(code=BARCODE, quantity="3", minimum="2")
        self.assertFalse(self.call("take", id=item.pk, quantity=1)["short"])
        self.assertTrue(self.call("take", id=item.pk, quantity=1)["short"])
        self.assertTrue(self.call("take", id=item.pk, quantity=1)["short"])
        self.assertEqual(self.missing(), {"Peas": 2})

    def test_storing_without_the_field_keeps_the_minimum(self):
        self.add(code=BARCODE, minimum="2")
        self.add(code=BARCODE)
        self.assertEqual(Product.objects.get().minimum, 2)
        self.add(code=BARCODE, minimum="")
        self.assertEqual(self.missing(), {})

    def test_edit(self):
        item = self.add(code=BARCODE)
        data = {"id": item.pk, "name": "Peas", "quantity": "3", "unit": "bag"}
        self.call("edit", **data, minimum="5")
        self.assertEqual(self.missing(), {"Peas": 2})
        self.call("edit", 400, **data, minimum="many")
        self.assertEqual(self.missing(), {"Peas": 2})

    def test_only_products_with_a_barcode(self):
        self.add(minimum="5")
        self.add(minimum="5", label="new")
        self.assertEqual(self.missing(), {})

    def test_page(self):
        page = reverse("shopping")
        self.assertContains(self.client.get(page), "how much you always want to have")
        self.add(code=BARCODE, quantity="1", minimum="3")
        self.assertContains(self.client.get(page), "buy 2 bags")
        self.assertNotContains(self.change("1"), "buy ")
        self.assertContains(self.change("0"), "how much you always want to have")
        self.assertEqual(self.change("2").status_code, 404)

    def test_page_refuses_nonsense(self):
        self.add(code=BARCODE, minimum="3")
        self.assertContains(self.change("-1"), "more than 0")
        self.assertEqual(Product.objects.get().minimum, 3)


class ListTest(StockTestCase):
    def listed(self, entries=None):
        if entries is None:
            entries = self.client.get(reverse("api_shopping")).json()["entries"]
        return [(entry["name"], entry["done"]) for entry in entries]

    def write(self, name, status=200):
        return self.call("shopping_add", status, name=name)

    def tick(self, entry, done=True):
        return self.listed(self.call("shopping_tick", id=entry["id"], done=done)["entries"])

    def test_typed_entries_can_be_ticked_and_put_back(self):
        (entry,) = self.write("  Milk   2 l ")["entries"]
        self.assertEqual(self.tick(entry), [("Milk 2 l", True)])
        self.assertEqual(self.state()["to_buy"], [])
        self.assertEqual(self.tick(entry, False), [("Milk 2 l", False)])
        self.assertEqual(self.state()["to_buy"], ["Milk 2 l"])

    def test_the_same_again_is_not_a_second_entry(self):
        (entry,) = self.write("Äpfel")["entries"]
        self.tick(entry)
        self.assertEqual(self.listed(self.write("äpfel")["entries"]), [("Äpfel", False)])

    def test_everyone_sees_the_same(self):
        self.write("Bread")
        self.client.force_login(self.owner)
        self.assertEqual(self.listed(), [("Bread", False)])

    def test_products_below_the_minimum(self):
        self.add(code=BARCODE, quantity="1", minimum="3")
        (entry,) = self.client.get(reverse("api_shopping")).json()["entries"]
        self.assertEqual(entry["details"], "2 bags")
        self.assertEqual(self.tick(entry), [("Peas", True)])
        self.assertEqual(self.tick(entry), [("Peas", True)])
        self.assertEqual(self.tick(entry, False), [("Peas", False)])
        self.tick(entry)
        self.add(code=BARCODE, quantity="1")  # bought too little, so it is open again
        self.assertEqual(self.listed(), [("Peas", False)])
        self.add(code=BARCODE, quantity="1")
        self.assertEqual(self.listed(), [])

    def test_ticked_entries_go_after_a_day(self):
        (entry,) = self.write("Milk")["entries"]
        self.tick(entry)
        old = timezone.now() - timedelta(hours=25)
        ShoppingEntry.objects.update(done_at=old)
        self.assertEqual(self.listed(), [])
        self.write("Bread")
        self.assertEqual(ShoppingEntry.objects.count(), 1)
        self.assertEqual(self.tick(entry, False), [("Bread", False)])  # gone, and that is fine

    def remove(self, *entries):
        ids = [entry["id"] for entry in entries]
        return self.listed(self.call("shopping_remove", ids=ids)["entries"])

    def test_edit(self):
        (entry,) = self.write("Mlik")["entries"]
        answer = self.call("shopping_change", id=entry["id"], name=" Milk  2 l ")
        self.assertEqual(self.listed(answer["entries"]), [("Milk 2 l", False)])
        self.call("shopping_change", 400, id=entry["id"], name=" ")
        self.remove(entry)
        answer = self.call("shopping_change", id=entry["id"], name="Milk")  # gone in the meantime
        self.assertEqual(answer["entries"], [])

    def test_delete(self):
        self.write("Milk")
        self.write("Bread")
        milk, bread, butter = self.write("Butter")["entries"]
        self.tick(milk)
        self.assertEqual(self.remove(milk, butter), [("Bread", False)])
        self.assertEqual(self.remove(milk), [("Bread", False)])

    def test_deleted_products_come_back_if_still_missing(self):
        self.add(code=BARCODE, quantity="1", minimum="5")
        (entry,) = self.client.get(reverse("api_shopping")).json()["entries"]
        self.tick(entry)
        self.assertEqual(self.remove(entry), [])
        self.assertEqual(self.state()["to_buy"], [])
        self.add(code=BARCODE, quantity="1")
        self.assertEqual(self.listed(), [("Peas", False)])
        self.remove(entry)
        ShoppingEntry.objects.update(done_at=timezone.now() - timedelta(hours=25))
        self.assertEqual(self.listed(), [("Peas", False)])

    def test_refuses_nonsense(self):
        self.call("shopping_remove", 400, ids="e1")
        self.call("shopping_remove", 400, ids=["x1"])
        self.write("  ", 400)
        self.call("shopping_tick", 400, id="x1", done=True)
        self.call("shopping_tick", 400, id="e²", done=True)
        self.assertEqual(self.tick({"id": "p123"}), [])
        ShoppingEntry.objects.bulk_create(ShoppingEntry(name=str(n)) for n in range(200))
        self.write("one more", 409)
