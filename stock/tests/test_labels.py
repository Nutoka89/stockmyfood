from io import BytesIO

from django.test import SimpleTestCase
from django.urls import reverse
from reportlab.lib.units import mm

from household.models import Household
from stock import labels
from stock.models import LabelCounter

from .base import StockTestCase


class SheetTest(SimpleTestCase):
    def test_every_label_is_on_the_page(self):
        for key, sheet in labels.SHEETS.items():
            with self.subTest(key):
                left, bottom = sheet.corner(sheet.count - 1)
                self.assertGreaterEqual(bottom, -0.1)
                self.assertLessEqual(left + sheet.width, sheet.page[0] + 0.1)
                self.assertGreaterEqual(sheet.corner(0)[0], -0.1)
                self.assertLessEqual(sheet.corner(0)[1] + sheet.height, sheet.page[1] + 0.1)

    def test_long_names_fit(self):
        labels.fonts()
        width, height = 20 * mm, 14 * mm
        for name in ("6", "Gefrierschrank Keller, Schublade ganz unten", "W" * 40, "Półka ą"):
            with self.subTest(name):
                size, lines = labels.fit(labels.printable(name), width, height, 20)
                self.assertTrue(all(labels.width_of(line, size) <= width for line in lines))
                self.assertLessEqual(len(lines) * size * 1.15, height)

    def test_letters_the_font_lacks(self):
        self.assertEqual(labels.printable("Käse ąę"), "Käse ae")

    def test_pages(self):
        sheet = labels.SHEETS["a4-24"]
        for first, count, pages in ((1, 24, 1), (1, 25, 2), (24, 1, 1), (24, 2, 2)):
            with self.subTest(first=first, count=count):
                data = labels.pdf(sheet, [("GT-0001", "", "")] * count, first)
                self.assertIn(b"/Count %d" % pages, BytesIO(data).read())


class PrintTest(StockTestCase):
    def post(self, name="number_labels", **data):
        return self.client.post(reverse(name), {"sheet": "a4-24", "start": 1} | data)

    def next_number(self):
        return LabelCounter.objects.get().next_number

    def test_new_numbers_are_reserved(self):
        self.assertEqual(self.post(count=24)["Content-Type"], "application/pdf")
        self.assertEqual(self.next_number(), 25)
        self.post(count=10)
        self.assertEqual(self.next_number(), 35)
        self.assertEqual(self.add(label="new").code, "GT-0035")

    def test_printing_again_never_turns_the_counter_back(self):
        self.post(count=24)
        self.post(count=5, again=3)
        self.assertEqual(self.next_number(), 25)
        self.post(count=5, again=100)
        self.assertEqual(self.next_number(), 105)

    def test_mistakes_reserve_nothing(self):
        for data in ({"count": 0}, {"count": 501}, {"count": 5, "start": 25}, {"count": ""}):
            with self.subTest(data):
                self.assertEqual(self.post(**data)["Content-Type"], "text/html; charset=utf-8")
        self.assertFalse(LabelCounter.objects.exists())

    def test_compartments(self):
        response = self.post("shelf_labels", shelves=[self.drawer.pk])
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertContains(self.post("shelf_labels"), "at least one")

    def test_chosen_beforehand(self):
        url = reverse("shelf_labels")
        self.assertContains(self.client.get(url), " checked")
        self.assertNotContains(self.client.get(url, {"area": self.pantry.pk}), " checked")

    def test_sheet_of_the_country(self):
        Household.objects.update(country="US")
        chosen = '<option value="letter-30" selected>'
        self.assertContains(self.client.get(reverse("number_labels")), chosen)
