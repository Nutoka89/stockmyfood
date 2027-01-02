"""First stocktaking, favorites, the year in review and the table for spreadsheets."""

import csv
from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone

from stock.models import Favorite, Item, Withdrawal

from .base import StockTestCase

BARCODE = "4001234567890"


class SurveyTest(StockTestCase):
    def test_on_and_off_for_everyone(self):
        self.assertFalse(self.state()["survey"])
        self.client.post(reverse("survey"), {"on": "1"})
        self.client.force_login(self.owner)
        self.assertTrue(self.state()["survey"])
        self.assertContains(self.client.get(reverse("survey")), "Stop the first stocktaking")
        self.client.post(reverse("survey"))
        self.assertFalse(self.state()["survey"])


class FavoriteTest(StockTestCase):
    def favorites(self):
        return self.state()["favorites"]

    def test_remember_and_remove(self):
        peas = self.add(code=BARCODE, brand="Green")
        self.call("favorite", id=peas.pk)
        self.call("favorite", id=peas.pk)  # twice makes no second one
        (favorite,) = self.favorites()
        wanted = {"name": "Peas", "brand": "Green", "code": BARCODE, "quantity": 3, "unit": "bag"}
        self.assertEqual({key: favorite[key] for key in wanted}, wanted)
        self.client.post(
            reverse("api_favorite_remove"), {"id": favorite["id"]}, content_type="application/json"
        )
        self.assertEqual(self.favorites(), [])

    def test_a_label_is_not_remembered(self):
        self.call("favorite", id=self.add(name="Soup", label="new").pk)
        self.assertEqual(self.favorites()[0]["code"], "")

    def test_picture_comes_along(self):
        favorite = Favorite.objects.create(
            name="Rolls", image="12345678.jpg", quantity=4, area=self.freezer
        )
        self.assertEqual(self.add(name="Rolls", favorite=favorite.pk).image, "12345678.jpg")
        labelled = self.add(name="Rolls", favorite=favorite.pk, label="new")
        self.assertEqual(labelled.image, "12345678.jpg")


class ReviewTest(StockTestCase):
    def take(self, item, day, quantity=1, **data):
        return Withdrawal.objects.create(
            item=item, quantity=quantity, unit=item.unit, taken_on=day, **data
        )

    def page(self, **query):
        return self.client.get(reverse("review"), query).context

    def test_numbers(self):
        peas = self.add(stored_on="2025-01-01")
        flour = self.add(name="Flour", unit="g", quantity="900", area=self.pantry.pk)
        soup = self.add(name="Soup", age="unknown")
        Item.objects.filter(pk=flour.pk).update(stored_on=date(2025, 5, 1), age="estimated")
        self.take(peas, date(2025, 1, 11), 2)
        self.take(peas, date(2025, 1, 31))
        self.take(peas, date(2025, 3, 1), undone=True)
        self.take(peas, date(2024, 3, 1))
        self.take(flour, date(2025, 5, 3), 500)
        self.take(soup, date(2025, 6, 1))
        page = self.page(year=2025)
        self.assertEqual(page["years"], [timezone.localdate().year, 2025, 2024])
        self.assertEqual((page["times"], page["products"], page["average"]), (4, 3, 14))
        self.assertTrue(page["estimated"])
        self.assertEqual([entry["name"] for entry in page["top"]], ["Peas", "Flour", "Soup"])
        self.assertEqual(page["top"][0]["amounts"], [(3, "bag")])
        self.assertEqual([stay["days"] for stay in page["longest"]], [30, 2])
        self.assertEqual(self.page(year=2025, area=self.pantry.pk)["times"], 1)

    def test_moving_the_rest_changes_nothing_in_the_past(self):
        today = timezone.localdate()
        peas = self.add(stored_on=str(today - timedelta(days=30)))
        self.call("take", id=peas.pk, quantity=1)
        self.call("move", id=peas.pk, quantity=2, area=self.pantry.pk)
        moved = Item.objects.in_stock().get()
        self.assertEqual((moved.quantity, moved.area), (2, self.pantry))
        self.call("take", id=moved.pk, quantity=2)
        for area, days in ((self.freezer, [30]), (self.pantry, [0])):
            page = self.page(area=area.pk)
            self.assertEqual([stay["days"] for stay in page["longest"]], days)
        self.assertEqual(self.page()["times"], 2)

    def test_now(self):
        for query in ({}, {"year": "x", "area": "²"}, {"year": "1999"}):
            self.assertEqual(self.page(**query)["year"], timezone.localdate().year)
        old = self.add(name="Old", stored_on="2020-01-01")
        self.add(name="Unknown", age="unknown")
        self.assertEqual(list(self.page()["waiting"]), [old])


class ExportTest(StockTestCase):
    def rows(self, language, delimiter):
        response = self.client.get(reverse("export"), headers={"accept-language": language})
        text = response.content.decode("utf-8-sig")
        return list(csv.DictReader(text.splitlines(), delimiter=delimiter))

    def test_table(self):
        self.add(name="=1+1", quantity="0.5", shelf="Drawer 1", age="unknown", use_by="2027-01-02")
        self.take_all = self.add(name="Gone", quantity="1")
        self.call("take", id=self.take_all.pk, quantity="1")
        (row,) = self.rows("en", ",")
        self.assertEqual((row["Name"], row["Amount"], row["Unit"]), ("'=1+1", "0.5", "Bag"))
        self.assertEqual((row["In stock since"], row["Best before"]), ("", "2027-01-02"))
        (row,) = self.rows("de", ";")
        self.assertEqual((row["Menge"], row["Fach"]), ("0,5", "Drawer 1"))
