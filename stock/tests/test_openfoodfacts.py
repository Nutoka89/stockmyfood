import json
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from stock import openfoodfacts
from stock.models import Lookup

CODE = "4001234567890"
IMAGE_URL = "https://images.openfoodfacts.org/images/products/1.jpg"
PRODUCT = {
    "product_name_de": "SALAMI PIZZA MIT KÄSE",
    "brands": "Rossi, Other",
    "quantity": "320 g e",
    "image_front_url": IMAGE_URL,
}


class LookUpTest(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.images = Path(folder.name, "images")
        settings = override_settings(IMAGE_DIR=self.images)
        settings.enable()
        self.addCleanup(settings.disable)

    def look_up(self, *answers):
        with patch.object(openfoodfacts, "fetch", side_effect=answers) as fetch:
            result = openfoodfacts.look_up(CODE, ["de"])
        self.assertEqual(fetch.call_count, len(answers))
        return result

    def test_found_once_and_never_asked_again(self):
        answer = self.look_up(json.dumps({"product": PRODUCT}), b"\xff\xd8\xff picture")
        self.assertEqual(answer.name, "Salami Pizza mit Käse, 320 g")
        self.assertEqual((answer.brand, answer.image), ("Rossi", f"{CODE}.jpg"))
        self.assertTrue((self.images / answer.image).exists())
        self.assertEqual(self.look_up().name, answer.name)

    def test_name_in_the_first_language_it_has(self):
        product = {"product_name": "Hartkäse", "product_name_fr": "Gruyère"}
        for languages, name in ((["fr", "de"], "Gruyère"), (["it"], "Hartkäse")):
            self.assertEqual(openfoodfacts.full_name(product, languages), name)

    def test_picture_that_is_no_jpeg_is_dropped(self):
        answer = self.look_up(json.dumps({"product": PRODUCT}), b"<svg onload=alert(1)>")
        self.assertTrue(answer.found)
        self.assertEqual(answer.image, "")
        self.assertFalse(self.images.exists())

    def test_missing_is_asked_again_after_a_week(self):
        missing = HTTPError("", 404, "", {}, None)
        self.assertFalse(self.look_up(missing).found)
        self.assertFalse(self.look_up().found)
        Lookup.objects.update(fetched_at=timezone.now() - timedelta(days=8))
        self.assertTrue(self.look_up(json.dumps({"product": {"product_name": "Soup"}}), b"").found)

    def test_failures_are_not_remembered(self):
        for failure in (URLError("down"), HTTPError("", 429, "", {}, None), b"not json"):
            with self.subTest(failure), self.assertRaises(openfoodfacts.LookupFailed):
                self.look_up(failure)
        self.assertFalse(Lookup.objects.exists())

    def test_strange_answers_count_as_missing(self):
        for answer in (b"[]", b"{}", b'{"product": 5}', b'{"product": {"brands": "x"}}'):
            with self.subTest(answer):
                Lookup.objects.all().delete()
                self.assertFalse(self.look_up(answer).found)


class AddressTest(SimpleTestCase):
    def test_only_open_food_facts(self):
        self.assertTrue(openfoodfacts.is_allowed(IMAGE_URL))
        for url in (
            "http://images.openfoodfacts.org/1.jpg",
            "https://openfoodfacts.org.evil.example/1.jpg",
            "https://evilopenfoodfacts.org/1.jpg",
            "https://127.0.0.1/1.jpg",
            "file:///etc/passwd",
            "",
        ):
            with self.subTest(url):
                self.assertFalse(openfoodfacts.is_allowed(url))
                with self.assertRaises(ValueError):
                    openfoodfacts.fetch(url, 10)

    def test_redirect_to_another_site_is_refused(self):
        with self.assertRaises(URLError):
            openfoodfacts.StayOnSite().redirect_request(None, None, 302, "", {}, "http://10.0.0.1/")
