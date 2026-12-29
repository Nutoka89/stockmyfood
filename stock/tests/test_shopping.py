from decimal import Decimal

from django.test import SimpleTestCase
from django.urls import reverse

from stock import shopping
from stock.models import Product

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
        self.assertContains(self.client.get(page), "No product has a minimum yet")
        self.add(code=BARCODE, quantity="1", minimum="3")
        self.assertContains(self.client.get(page), "buy 2 bags")
        self.assertContains(self.change("1"), "Nothing to buy")
        self.assertContains(self.change("0"), "No product has a minimum yet")
        self.assertEqual(self.change("2").status_code, 404)

    def test_page_refuses_nonsense(self):
        self.add(code=BARCODE, minimum="3")
        self.assertContains(self.change("-1"), "more than 0")
        self.assertEqual(Product.objects.get().minimum, 3)
