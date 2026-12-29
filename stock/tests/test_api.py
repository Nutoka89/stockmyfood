from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from household.models import Household
from stock.models import Area, Item, LabelCounter, Lookup, Product, Shelf, Withdrawal
from stock.openfoodfacts import LookupFailed

from .base import StockTestCase

BARCODE = "4001234567890"


class StoreTest(StockTestCase):
    def test_only_a_name_and_an_amount(self):
        item = self.add()
        self.assertEqual((item.quantity, item.unit, item.shelf, item.code), (3, "bag", None, ""))
        self.assertEqual(item.stored_on, timezone.localdate())
        self.assertEqual(item.added_by, self.member)
        self.assertEqual(self.state()["items"][0]["quantity"], 3)

    def test_barcode_is_known_the_next_time(self):
        self.add(
            code=BARCODE, name="Spinach", brand="Green", category="Vegetables", tags="a, A, #b"
        )
        result = self.call("scan", code=BARCODE, lookup=True)
        self.assertEqual(result["product"]["name"], "Spinach")
        self.assertEqual(result["product"]["tags"], "a, b")
        self.assertEqual(len(result["items"]), 1)

    def test_shelf_is_found_in_any_spelling_and_created_when_new(self):
        self.assertEqual(self.add(shelf="DRAWER 1").shelf, self.drawer)
        self.assertEqual(self.add(shelf=self.drawer.code).shelf, self.drawer)
        self.assertEqual(self.add(shelf="Käse").shelf, self.add(shelf="KÄSE").shelf)
        six = Shelf.objects.create(area=self.freezer, name="6")
        self.assertEqual(self.add(shelf="Fach 6").shelf, six)
        self.assertEqual(Shelf.objects.count(), 3)

    def test_shelf_of_another_area_is_refused(self):
        error = self.add(409, area=self.pantry.pk, shelf=self.drawer.code)
        self.assertIn("belongs to", error)
        self.assertFalse(Item.objects.exists())

    def test_refused_input(self):
        cases = [
            {"name": " "},
            {"quantity": "0"},
            {"quantity": "-1"},
            {"quantity": "NaN"},
            {"quantity": "Infinity"},
            {"quantity": "1e99"},
            {"quantity": "1000"},
            {"quantity": "x"},
            {"quantity": None},
            {"quantity": "0,5", "unit": "piece"},
            {"unit": "barrel"},
            {"use_by": "2026-02-30"},
            {"age": "7"},
            {"area": "x"},
            {"area": None},
            {"code": "a\nb"},
            {"code": "FACH-0001"},
            {"label": BARCODE},
        ]
        for case in cases:
            with self.subTest(case):
                self.assertTrue(self.add(400, **case))
        self.add(404, area=999)
        self.assertFalse(Item.objects.exists())
        self.assertFalse(Product.objects.exists())

    def test_decimal_comma(self):
        self.assertEqual(self.add(quantity="0,5").quantity, Decimal("0.5"))

    def test_ages(self):
        today = timezone.localdate()
        old = self.add(age="6+")
        self.assertEqual((old.age, old.age_open), ("estimated", True))
        self.assertEqual(old.stored_on, today - timedelta(days=274))
        self.assertEqual(self.add(age="unknown").age, "unknown")

    def test_not_json(self):
        url = reverse("api_add")
        for body in ("", "[]", "{"):
            response = self.client.post(url, body, content_type="application/json")
            self.assertEqual(response.status_code, 400)


class LabelTest(StockTestCase):
    def test_new_numbers_count_up(self):
        self.assertEqual(self.add(label="new").code, "GT-0001")
        self.assertEqual(self.add(label="new").code, "GT-0002")

    def test_numbers_from_a_sheet_are_never_given_out_again(self):
        self.assertEqual(self.add(label="gt-17").code, "GT-0017")
        self.assertEqual(self.add(label="new").code, "GT-0018")
        self.add(label="GT-0003")
        self.assertEqual(LabelCounter.objects.get().next_number, 19)

    def test_label_in_use_is_refused(self):
        self.add(label="GT-0005")
        self.assertIn("Peas", self.add(409, name="Beans", label="GT-0005"))

    def test_free_label_forgets_its_old_content(self):
        item = self.add(label="GT-0005", brand="Old")
        Product.objects.update(image="12345678.jpg")
        self.call("take", id=item.pk, quantity=3)
        again = self.add(name="Beans", label="GT-0005")
        self.assertEqual((again.image, again.brand), ("", ""))
        self.assertEqual(Product.objects.get().name, "Beans")

    def test_label_can_be_added_later_but_not_to_a_barcode(self):
        item, packed = self.add(), self.add(code=BARCODE)
        data = {"name": "Peas", "quantity": 3, "unit": "bag", "label": "GT-0009"}
        self.assertEqual(self.call("edit", id=item.pk, **data)["code"], "GT-0009")
        self.call("edit", 409, id=packed.pk, **(data | {"label": "GT-0010"}))


class TakeTest(StockTestCase):
    def test_take_and_undo(self):
        item = self.add()
        result = self.call("take", id=item.pk, quantity=2)
        self.assertEqual(result["left"], 1)
        self.assertEqual(Withdrawal.objects.get().taken_by, self.member)
        self.call("undo", withdrawal=result["withdrawal"])
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)
        self.call("undo", 409, withdrawal=result["withdrawal"])
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)

    def test_empty_entries_disappear_and_come_back(self):
        item = self.add()
        result = self.call("take", id=item.pk, quantity=3)
        self.assertEqual(self.state()["items"], [])
        self.call("take", 404, id=item.pk, quantity=1)
        self.call("undo", withdrawal=result["withdrawal"])
        self.assertEqual(len(self.state()["items"]), 1)

    def test_not_more_than_there_is(self):
        item = self.add()
        self.call("take", 409, id=item.pk, quantity=4)
        self.assertFalse(Withdrawal.objects.exists())

    def test_fractions_only_from_containers(self):
        bag, piece = self.add(), self.add(unit="piece")
        self.assertEqual(self.call("take", id=bag.pk, quantity=0.25)["left"], 2.75)
        self.call("take", 400, id=piece.pk, quantity=0.5)

    def test_undo_after_the_area_is_gone(self):
        item = self.add(area=self.pantry.pk)
        result = self.call("take", id=item.pk, quantity=3)
        self.pantry.delete()
        self.call("undo", 409, withdrawal=result["withdrawal"])


class MoveTest(StockTestCase):
    def test_part_moves_and_keeps_its_age_between_freezers(self):
        chest = Area.objects.create(name="Chest", kind="freezer", soon=9, position=2)
        item = self.add(stored_on="2026-01-02", label="new", note="spicy")
        self.call("move", id=item.pk, quantity=1, area=chest.pk)
        item.refresh_from_db()
        moved = Item.objects.exclude(pk=item.pk).get()
        self.assertEqual((item.quantity, item.area), (2, self.freezer))
        self.assertEqual((moved.quantity, moved.area), (1, chest))
        self.assertEqual((moved.stored_on, moved.note), (date(2026, 1, 2), "spicy"))
        self.assertEqual(moved.code, item.code)

    def test_thawing_and_freezing_start_again(self):
        item = self.add(age="6+")
        self.call("move", id=item.pk, quantity=3, area=self.pantry.pk)
        moved = Item.objects.get()
        self.assertEqual((moved.pk, moved.area), (item.pk, self.pantry))
        self.assertEqual((moved.stored_on, moved.age), (timezone.localdate(), ""))
        self.assertFalse(moved.age_open)

    def test_refused(self):
        item = self.add(shelf="Drawer 1")
        self.call("move", 409, id=item.pk, quantity=3, area=self.freezer.pk, shelf="Drawer 1")
        self.call("move", 409, id=item.pk, quantity=4, area=self.pantry.pk)


class EditTest(StockTestCase):
    def edit(self, item, status=200, **data):
        defaults = {"name": item.name, "quantity": str(item.quantity), "unit": item.unit}
        self.call("edit", status, id=item.pk, **(defaults | data))
        item.refresh_from_db()

    def test_estimate_survives_other_changes(self):
        item = self.add(age="6+")
        before = item.stored_on
        self.edit(item, note="top", stored_on="")
        self.assertEqual((item.note, item.age, item.age_open), ("top", "estimated", True))
        self.assertEqual(item.stored_on, before)
        self.edit(item, stored_on="2026-03-04")
        self.assertEqual((item.stored_on, item.age), (date(2026, 3, 4), ""))

    def test_fraction_of_a_piece_may_stay(self):
        item = self.add()
        Item.objects.update(unit="piece", quantity=Decimal("0.5"))
        item.refresh_from_db()
        self.edit(item, note="half")
        self.assertEqual(item.quantity, Decimal("0.5"))

    def test_suggested_categories_appear_in_the_own_language(self):
        self.add(category="Gemüse")
        self.add(category="Camping")
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "fr"
        found = self.client.get(reverse("api_state")).json()
        self.assertEqual({i["category"] for i in found["items"]}, {"Légumes", "Camping"})
        self.assertNotIn("Gemüse", found["categories"])
        self.assertEqual(Item.objects.filter(category="Gemüse").count(), 1)

    def test_next_scan_knows_the_correction(self):
        item = self.add(code=BARCODE)
        self.edit(item, name="Fine peas")
        self.assertEqual(self.call("scan", code=BARCODE)["product"]["name"], "Fine peas")

    def test_delete(self):
        item = self.add()
        self.call("delete", id=item.pk)
        self.call("delete", 404, id=item.pk)


class ScanTest(StockTestCase):
    def look_up(self, **options):
        return patch("stock.openfoodfacts.look_up", **options)

    def test_shelf_code_lists_its_content(self):
        self.add(shelf="Drawer 1")
        self.add(name="Elsewhere")
        result = self.call("scan", code=f"fach{self.drawer.pk}")
        self.assertEqual((result["shelf"], result["area"]), ("Drawer 1", self.freezer.pk))
        self.assertEqual([item["name"] for item in result["items"]], ["Peas"])
        self.call("scan", 404, code="FACH-9999")

    def test_only_unknown_product_codes_are_looked_up(self):
        self.add(code=BARCODE)
        with self.look_up() as look_up:
            for code in (BARCODE, "GT-0001", "2001234567893", "hello"):
                self.call("scan", code=code, lookup=True)
            self.call("scan", code="4009876543210")
        look_up.assert_not_called()

    def test_lookup_answers(self):
        found = Lookup(code=BARCODE, found=True, name="Pizza", brand="Rossi")
        with self.look_up(return_value=found):
            result = self.call("scan", code=BARCODE, lookup=True)
        self.assertEqual((result["lookup"], result["product"]["name"]), ("found", "Pizza"))
        with self.look_up(return_value=Lookup(code=BARCODE, found=False)):
            result = self.call("scan", code=BARCODE, lookup=True)
        self.assertEqual((result["lookup"], result["product"]), ("missing", None))
        with self.look_up(side_effect=LookupFailed):
            self.assertEqual(self.call("scan", code=BARCODE, lookup=True)["lookup"], "failed")

    def test_names_follow_the_country_of_the_household(self):
        for country, languages in (("", ["de"]), ("FR", ["fr"]), ("CH", ["de", "fr", "it"])):
            Household.objects.update(country=country)
            with self.subTest(country), self.look_up(side_effect=LookupFailed) as look_up:
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "de"
                self.call("scan", code=BARCODE, lookup=True)
                look_up.assert_called_once_with(BARCODE, languages)

    def test_picture_from_the_lookup_is_kept(self):
        Lookup.objects.create(code=BARCODE, found=True, name="Pizza", image=f"{BARCODE}.jpg")
        self.assertEqual(self.add(code=BARCODE).image, f"{BARCODE}.jpg")


class OrderTest(StockTestCase):
    def test_most_urgent_first(self):
        self.add(name="new")
        self.add(name="old", stored_on="2025-01-01")
        self.add(name="unknown", age="unknown")
        pantry = {"area": self.pantry.pk}
        self.add(name="no date", stored_on="2020-01-01", **pantry)
        self.add(name="late", use_by="2028-01-01", **pantry)
        self.add(name="early", use_by="2027-01-01", **pantry)
        names = [item["name"] for item in self.state()["items"]]
        self.assertEqual(names, ["unknown", "old", "new", "early", "late", "no date"])
