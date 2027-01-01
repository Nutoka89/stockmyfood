"""Adding products to Open Food Facts. Their server is played by a function here."""

import base64
import json
import tempfile
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from django.core.files.uploadhandler import MemoryFileUploadHandler
from django.http.multipartparser import MultiPartParser
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from stock import images, openfoodfacts, sharing
from stock.models import Contribution, Item, Lookup, Product, Sharing

from .base import StockTestCase

CODE = "4001234567890"
START, REST = b"\xff\xd8", b"\xff\xda\x00\x02picture\xff\xd9"
PLAIN = START + b"\xff\xe0\x00\x04JF" + REST
WITH_PLACE = START + b"\xff\xe0\x00\x04JF" + b"\xff\xe1\x00\x08Exif N" + REST


class Site:
    """In place of openfoodfacts.fetch"""

    def __init__(self, **answers):
        self.sent = []
        self.answers = {
            "product": {"status": 0},
            "auth.pl": {"status": 1},
            "product_jqm2.pl": {"status": 1, "status_verbose": "fields saved"},
            "product_image_upload.pl": {"status": "status ok", "imgid": 1},
        } | {name.replace("_pl", ".pl"): answer for name, answer in answers.items()}

    def __call__(self, url, limit, body=None, content_type="", timeout=8):
        name = "product" if body is None else urlsplit(url).path.rsplit("/", 1)[-1]
        fields = {}
        if content_type.startswith("multipart"):
            meta = {"CONTENT_TYPE": content_type, "CONTENT_LENGTH": len(body)}
            post, files = MultiPartParser(meta, BytesIO(body), [MemoryFileUploadHandler()]).parse()
            fields = post.dict() | {key: file.read() for key, file in files.items()}
        elif body is not None:
            fields = {key: value[0] for key, value in parse_qs(body.decode()).items()}
        self.sent.append((name, fields))
        answer = self.answers[name]
        if isinstance(answer, Exception):
            raise answer
        return json.dumps(answer).encode()

    @property
    def names(self):
        return [name for name, _fields in self.sent]


class SharingTestCase(StockTestCase):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        changed = override_settings(DATA_DIR=Path(folder.name), IMAGE_DIR=Path(folder.name, "i"))
        changed.enable()
        self.addCleanup(changed.disable)

    def visit(self, site, page, /, *args, **data):
        with patch.object(openfoodfacts, "fetch", site):
            return self.client.post(reverse(page, args=args), data, follow=True)


class SettingsTest(SharingTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner)

    def turn_on(self, site, **data):
        account = {"user": "pantry", "password": "secret word"}
        return self.visit(site, "share_settings", action="on", **(account | data))

    def test_off_at_first_and_the_account_is_checked(self):
        self.assertFalse(sharing.load().is_on)
        site = Site()
        response = self.turn_on(site)
        self.assertContains(response, "with the account pantry")
        self.assertNotContains(response, "secret word")
        self.assertEqual(site.names, ["auth.pl"])
        self.assertTrue(sharing.load().is_on)
        self.assertEqual(sharing.path().stat().st_mode & 0o777, 0o600)
        self.visit(Site(), "share_settings", action="off")
        self.assertNotIn("secret", sharing.path().read_text())
        self.assertFalse(sharing.load().is_on)

    def test_refused_accounts_are_not_kept(self):
        refused = "does not accept this user name"
        for answer, text in (
            (HTTPError("", 403, "", {}, None), refused),
            ({"status": 0}, refused),
            (URLError("down"), "did not answer"),
        ):
            with self.subTest(text):
                self.assertContains(self.turn_on(Site(auth_pl=answer)), text)
                self.assertFalse(sharing.path().exists())
        site = Site()
        self.assertContains(self.turn_on(site, user="a@example.com"), "not the email address")
        self.assertEqual(site.sent, [])

    @override_settings(FOOD_FACTS_ACCOUNT=("provider", "their secret"))
    def test_account_of_the_provider_is_never_shown(self):
        self.assertFalse(sharing.load().is_on)
        site = Site()
        response = self.visit(site, "share_settings", action="on")
        self.assertContains(response, "Sharing is on.")
        self.assertNotContains(response, "provider")
        self.assertNotContains(response, 'name="password"')
        self.assertEqual(site.sent, [])
        self.assertNotIn("their secret", sharing.path().read_text())
        self.assertNotContains(self.client.get(reverse("manage_services")), "provider")


class ShareTest(SharingTestCase):
    def setUp(self):
        super().setUp()
        sharing.save(sharing.Config(enabled=True, user="pantry", password="secret word"))
        Lookup.objects.create(code=CODE, found=False)
        photo = base64.b64encode(WITH_PLACE).decode()
        self.add(code=CODE, name="Pea soup, 400 g", brand="Green", photo=photo, note="for Alex")

    def share(self, site, **data):
        values = {"name": "Pea soup", "brand": "Green", "size": "400 g", "language": "de"}
        return self.visit(site, "share_product", CODE, **(values | data))

    def state_of(self):
        return Lookup.objects.get(code=CODE).sharing

    def test_nothing_is_offered_or_sent_while_off(self):
        self.assertEqual(self.state()["share"], 1)
        sharing.save(sharing.Config())
        self.assertEqual(self.state()["share"], 0)
        site = Site()
        self.share(site)
        self.assertEqual(site.sent, [])

    def test_only_what_open_food_facts_does_not_know(self):
        Lookup.objects.create(code="4009999999999", found=True, name="Known")
        self.add(code="4009999999999", name="Known")
        self.add(code="4008888888888", name="Never looked up")
        self.assertEqual([product.code for product in sharing.missing()], [CODE])

    def test_asked_after_storing(self):
        def answer(code):
            data = {"name": "Soup", "quantity": "1", "unit": "can", "area": self.freezer.pk}
            return self.call("add", code=code, **data)["share"]

        self.assertEqual(answer(CODE), CODE)
        self.assertEqual(answer("4008888888888"), "")
        self.assertEqual(answer(""), "")
        sharing.save(sharing.Config())
        self.assertEqual(answer(CODE), "")

    def test_looking_at_it_sends_nothing(self):
        site = Site()
        with patch.object(openfoodfacts, "fetch", site):
            response = self.client.get(reverse("share_product", args=[CODE]))
        self.assertContains(response, 'value="Pea soup"')
        self.assertContains(response, 'value="400 g"')
        self.assertNotContains(response, "checked")
        self.assertEqual(site.sent, [])

    def test_exactly_the_confirmed_details_are_sent(self):
        site = Site()
        self.assertContains(self.share(site, name="Erbsensuppe & mehr"), "Thank you")
        self.assertEqual(site.names, ["product", "product_jqm2.pl"])
        self.assertRegex(site.sent[1][1].pop("app_uuid"), "^[0-9a-f]{32}$")
        self.assertEqual(
            site.sent[1][1],
            {
                "user_id": "pantry",
                "password": "secret word",
                "code": CODE,
                "app_name": "StockMyFood",
                "app_version": openfoodfacts.VERSION,
                "lc": "de",
                "lang": "de",
                "product_name_de": "Erbsensuppe & mehr",
                "brands": "Green",
                "quantity": "400 g",
            },
        )
        self.assertEqual(self.state_of(), Sharing.DONE)
        self.assertEqual(Product.objects.get(code=CODE).name, "Pea soup, 400 g")

    def test_photo_only_on_request_and_without_the_place(self):
        site = Site()
        self.share(site, with_photo="on")
        name, fields = site.sent[2]
        self.assertEqual((name, fields["imagefield"]), ("product_image_upload.pl", "front_de"))
        self.assertEqual(fields["imgupload_front_de"], PLAIN)

    def test_photo_refused(self):
        site = Site(product_image_upload_pl={"status": "status not ok", "imgid": -4})
        self.assertContains(self.share(site, with_photo="on"), "did not take the photo")
        self.assertEqual(self.state_of(), Sharing.DONE)
        self.assertEqual(Contribution.objects.get().status, "sent")

    def test_pictures_from_open_food_facts_are_not_offered(self):
        Product.objects.update(image=f"{CODE}.jpg")
        response = self.client.get(reverse("share_product", args=[CODE]))
        self.assertNotContains(response, "with_photo")

    def test_added_by_someone_else_in_the_meantime(self):
        site = Site(product={"product": {"product_name": "Soup"}})
        self.assertContains(self.share(site), "nothing was sent")
        self.assertEqual(site.names, ["product"])

    def test_refused_products_are_offered_again(self):
        for answer in (HTTPError("", 403, "", {}, None), {"status": 0}):
            with self.subTest(answer):
                response = self.share(Site(product_jqm2_pl=answer))
                self.assertContains(response, "not accept")
                self.assertEqual(self.state_of(), Sharing.OPEN)
        self.assertFalse(Contribution.objects.exclude(status="failed").exists())

    def deliver_waiting(self, site):
        with patch.object(openfoodfacts, "fetch", site):
            sharing.deliver_waiting()

    def test_without_an_answer_it_waits_and_nothing_arrives_twice(self):
        for answers in ({"product": URLError("")}, {"product_jqm2_pl": URLError("")}):
            Contribution.objects.all().delete()
            Lookup.objects.update(sharing=Sharing.OPEN)
            self.assertContains(self.share(Site(**answers), with_photo="on"), "tries again")
            self.assertEqual(self.state()["share"], 0)
        site = Site(product_image_upload_pl=HTTPError("", 503, "", {}, None))
        self.deliver_waiting(site)
        self.assertEqual(site.names, ["product", "product_jqm2.pl", "product_image_upload.pl"])
        site = Site()
        self.deliver_waiting(site)
        self.deliver_waiting(site)
        self.assertEqual(site.names, ["product_image_upload.pl"])
        self.assertEqual(Contribution.objects.get().status, "sent")

    def test_photo_stays_until_it_is_sent(self):
        self.share(Site(product=URLError("")), with_photo="on")
        image = Contribution.objects.get().image
        item = Item.objects.get()
        data = {"id": item.pk, "name": "Pea soup", "quantity": "3", "unit": "bag", "no_photo": True}
        with self.captureOnCommitCallbacks(execute=True):
            self.call("edit", **data)
        self.assertTrue(images.read_image(image))
        self.deliver_waiting(Site())
        self.assertFalse(images.read_image(image))

    def test_gives_up_after_a_week(self):
        self.share(Site(product=URLError("")))
        Contribution.objects.update(created_at=timezone.now() - timedelta(days=8))
        self.deliver_waiting(Site(product=URLError("")))
        self.assertEqual(self.state()["share"], 1)

    def test_turning_it_off_takes_back_what_waits(self):
        self.share(Site(product=URLError("")))
        self.client.force_login(self.owner)
        self.visit(Site(), "share_settings", action="off")
        self.assertEqual(self.state_of(), Sharing.OPEN)
        self.assertEqual(Contribution.objects.get().status, "failed")

    def test_skipping_one_or_all(self):
        self.visit(Site(), "share_product", CODE, action="skip")
        self.assertEqual(self.state()["share"], 0)
        Lookup.objects.update(sharing=Sharing.OPEN)
        self.visit(Site(), "share_list")
        self.assertEqual(self.state()["share"], 0)

    def test_hint_when_an_ai_helped(self):
        hint = "An AI may have filled in"
        url = reverse("share_product", args=[CODE])
        self.assertNotContains(self.client.get(url), hint)
        Product.objects.update(asked=1)
        self.assertContains(self.client.get(url), hint)

    def test_shared_account_tells_people_apart_without_naming_them(self):
        numbers = []
        for person in (self.member, self.owner):
            Lookup.objects.update(sharing=Sharing.OPEN)
            self.client.force_login(person)
            site = Site()
            self.share(site)
            numbers.append(site.sent[1][1]["app_uuid"])
        self.assertNotEqual(*numbers)
        self.assertEqual({len(number) for number in numbers}, {32})


class SmallPartsTest(SimpleTestCase):
    def test_size_is_taken_from_the_name(self):
        for name, expected in (
            ("Milk 1,5 l", ("Milk", "1,5 l")),
            ("Peas, 450g", ("Peas", "450g")),
            ("7 Up", ("7 Up", "")),
            ("500 g", ("500 g", "")),
        ):
            values = sharing.suggestion(Product(name=name))
            self.assertEqual((values["name"], values["size"]), expected)

    def test_broken_photos_are_refused(self):
        self.assertEqual(images.without_metadata(WITH_PLACE), PLAIN)
        for content in (START, PLAIN[:8], START + b"\xff\xe1\x00\x00" + REST):
            with self.subTest(content), self.assertRaises(ValueError):
                images.without_metadata(content)

    @override_settings(FOOD_FACTS_TEST=True)
    def test_the_test_server_replaces_the_real_one(self):
        self.assertTrue(openfoodfacts.is_allowed(openfoodfacts.address("/cgi/auth.pl")))
        self.assertFalse(openfoodfacts.is_allowed("https://world.openfoodfacts.org/"))
