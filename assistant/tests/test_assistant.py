import base64
import stat
from datetime import date, timedelta
from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from assistant import chatgpt, claude, config, services
from assistant.models import Usage
from household.models import Household
from stock.icons import clean_drawing
from stock.models import Asked, Favorite, Item, Product
from stock.services import StockError

from .base import JPEG, KEY, ClaudeTestCase, details

BARCODE = "4001234567890"
PHOTO = base64.b64encode(JPEG).decode()


class SettingsTest(ClaudeTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner)
        config.save(key="")
        self.url = reverse("claude")

    def test_key_is_saved_only_when_claude_accepts_it(self):
        with patch.object(claude, "check", side_effect=StockError("not accepted", 502)):
            response = self.client.post(self.url, {"action": "key", "key": KEY})
        self.assertContains(response, "not accepted")
        self.assertFalse(config.load().enabled)
        with patch.object(claude, "check") as check:
            response = self.client.post(self.url, {"action": "key", "key": KEY}, follow=True)
        check.assert_called_once_with(KEY, "claude-haiku-5-5")
        self.assertEqual(config.load().key, KEY)
        self.assertNotContains(response, KEY)
        self.assertContains(response, "1234")
        self.assertEqual(stat.S_IMODE(config.path().stat().st_mode), 0o600)

    def test_something_else_than_a_key(self):
        with patch.object(claude, "check") as check:
            self.client.post(self.url, {"action": "key", "key": "hello"})
        check.assert_not_called()

    def test_model_limit_and_removing(self):
        config.save(key=KEY)
        with patch.object(claude, "check") as check:
            self.client.post(self.url, {"action": "model", "model": "claude-sonnet-5-6"})
            self.client.post(self.url, {"action": "model", "model": "gpt"})
        check.assert_called_once_with(KEY, "claude-sonnet-5-6")
        self.client.post(reverse("ai"), {"action": "options", "limit": 7})
        self.assertEqual(
            config.load(),
            config.Config(key=KEY, model="claude-sonnet-5-6", limit=7, on_store=False),
        )
        self.client.post(self.url, {"action": "remove"})
        self.assertFalse(config.load().enabled)

    def test_switching_between_providers(self):
        config.save(key=KEY)
        other, chat = "sk-proj-test-5678", reverse("chatgpt")
        with patch.object(chatgpt, "check") as check:
            self.assertContains(self.client.post(chat, {"action": "key", "key": KEY}), "OpenAI")
            check.assert_not_called()
            self.client.post(chat, {"action": "key", "key": other})
            check.assert_called_once_with(other, "gpt-6-luna")
        self.assertEqual((services.status()["name"], config.load().key), ("ChatGPT", KEY))
        self.assertContains(self.client.get(reverse("ai")), "Set up, not in use")
        with patch.object(chatgpt, "ask", return_value=claude.Answer({"a": 1}, 1000, 100)) as ask:
            self.assertEqual(services.ask(["x"], {}), {"a": 1})
        ask.assert_called_once_with(other, "gpt-6-luna", ["x"], {})
        self.assertEqual(Usage.objects.get().model, "gpt-6-luna")
        self.assertAlmostEqual(services.month()["cost"], 0.00015)
        self.client.post(self.url, {"action": "use"})
        self.assertEqual(services.status()["name"], "Claude")
        self.client.post(reverse("ai"), {"action": "off"})
        self.assertFalse(services.status()["enabled"])

    def test_choice_during_the_setup(self):
        session = self.client.session
        session["setting_up"] = True
        session.save()
        with patch.object(claude, "check"):
            response = self.client.post(self.url, {"action": "key", "key": KEY})
        self.assertRedirects(response, reverse("first_ai"))
        self.client.post(reverse("first_ai"), follow=True)
        self.assertRedirects(self.client.post(self.url, {"action": "use"}), self.url)

    def test_a_provider_without_key_cannot_be_used(self):
        config.save(key=KEY)
        self.client.post(reverse("chatgpt"), {"action": "use"})
        self.assertEqual(config.load().provider, "claude")

    def test_settings_of_earlier_versions(self):
        config.path().write_text('{"key": "sk-ant-x", "model": "claude-haiku-5-5", "limit": 9}')
        self.assertEqual((config.load().enabled, config.load().name), (True, "Claude"))

    def test_hosted_installations_have_no_settings(self):
        with override_settings(ASSISTANT_FROM_SERVER={"key": "from-server", "limit": 5}):
            self.assertEqual(self.client.get(self.url).status_code, 404)
            page = self.client.get(reverse("manage_services"))
            self.assertNotContains(page, f'href="{self.url}"')
            status = services.status()
            self.assertEqual((status["enabled"], status["limit"], status["left"]), (True, 5, 5))

    def test_without_a_key(self):
        self.assertFalse(self.state()["claude"]["enabled"])
        for name in ("recognize", "suggest", "recipes", "fill", "recheck", "draw"):
            with self.subTest(name):
                data = {"area": self.freezer.pk, "photo": PHOTO, "code": BARCODE, "name": "x"}
                self.add()
                self.post(f"api_{name}", 409, **data)
        for name in ("recipes", "details"):
            self.assertContains(self.client.get(reverse(name)), "No AI is set up yet")
        self.assertEqual(self.asked, [])


class LimitTest(ClaudeTestCase):
    def recognize(self, status=200):
        return self.post("api_recognize", status, area=self.freezer.pk, photo=PHOTO)

    def test_only_answered_requests_count(self):
        config.save(limit=2)
        self.answers = [{}, StockError("down", 502), {}]
        self.recognize()
        self.recognize(502)
        self.assertEqual(self.state()["claude"]["left"], 1)
        self.recognize()
        self.assertIn("daily limit of 2", self.recognize(429)["error"])
        usage = Usage.objects.get()
        self.assertEqual((usage.requests, usage.tokens_in, usage.tokens_out), (2, 2000, 200))
        self.assertAlmostEqual(services.month()["cost"], 0.0003)
        Usage.objects.update(day=date(2020, 1, 1))
        self.assertEqual(services.status()["left"], 2)

    def test_pages_say_what_no_longer_works_today(self):
        text, area = "are used up", reverse("area_edit", args=[self.freezer.pk])
        pages = [reverse("recipes"), reverse("details"), area]
        self.client.force_login(self.owner)
        self.add()
        config.save(limit=1)
        self.assertFalse(self.state()["claude"]["used_up"])
        for page in pages:
            self.assertNotContains(self.client.get(page), text)
        self.answers = [{}]
        self.recognize()
        self.assertTrue(self.state()["claude"]["used_up"])
        for page in pages:
            self.assertContains(self.client.get(page), "adding details by itself")
        config.save(on_store=False)
        self.assertNotContains(self.client.get(area), "adding details by itself")
        config.save(limit=0)  # switched off on purpose
        self.assertFalse(self.state()["claude"]["used_up"])


class PhotoTest(ClaudeTestCase):
    found = {
        "recognized": True, "label": "", "brand": "Iglo", "name": "Rahmspinat", "size": "450 g",
        "category": "Vegetables", "tags": ["Pfanne", "#grün"], "unit": "Packung",
    }  # fmt: skip

    def recognize(self, **found):
        self.answers = [self.found | found]
        return self.post("api_recognize", area=self.pantry.pk, photo=PHOTO)["product"]

    def test_name_with_brand_and_size(self):
        self.assertEqual(
            self.recognize(),
            {"name": "Iglo Rahmspinat, 450 g", "brand": "Iglo", "category": "Vegetables",
             "tags": "Pfanne, grün", "unit": "pack"},
        )  # fmt: skip
        self.assertEqual(self.asked[0][0], JPEG)
        self.assertIn("Vorratsraums", self.asked[0][1])

    def test_barcode_goes_along(self):
        for code, sent in (("4006381333931", True), ("GT-0001", False), ("Say hello", False)):
            self.answers = [self.found]
            product = self.post("api_recognize", area=self.pantry.pk, photo=PHOTO, code=code)
            self.assertNotIn("code", product["product"])
            self.assertEqual(code in self.asked[-1][1], sent)

    def test_doubtful_answers(self):
        self.assertEqual(self.recognize(name="IGLO Spinat", size="")["name"], "IGLO Spinat")
        self.assertEqual(self.recognize(brand="Toppits")["brand"], "")
        household = self.recognize(brand="Toppits", category="Household goods")
        self.assertEqual(household["brand"], "Toppits")
        self.assertEqual(self.recognize(category="Rockets", unit="unbekannt")["category"], "")
        self.assertIsNone(self.recognize(recognized=False))
        self.assertIsNone(self.recognize(name=" "))

    def test_no_photo(self):
        for photo in ("", "%%", base64.b64encode(b"GIF89a").decode()):
            self.post("api_recognize", 400, area=self.pantry.pk, photo=photo)
        self.assertEqual(self.asked, [])

    def read(self, day, month, year, text=None):
        text = f"EXP {day:02}.{month:02}.{year}" if text is None else text
        self.answers.append({"text": text, "day": day, "month": month, "year": year})
        return self.post("api_date", photo=PHOTO)["date"]

    def test_date(self):
        year = timezone.localdate().year + 1
        for printed, expected in (
            ((5, 1, year), f"{year}-01-05"),
            ((5, 1, year - 2000), f"{year}-01-05"),
            ((0, 11, year), f"{year}-11-30"),
            ((0, 0, year), f"{year}-12-31"),
            ((31, 2, year), ""),
            ((1, 13, year), ""),
            ((0, 13, year), ""),
            ((1, 1, 1999), ""),
            ((0, 0, 0), ""),
        ):
            with self.subTest(printed):
                self.assertEqual(self.read(*printed), expected)
        for guessed in ("", "EXP", "L 4711 B", f"31.01.{year}", "05.01."):
            self.assertEqual(self.read(5, 1, year, text=guessed), "")
        self.assertEqual(self.read(5, 1, year, text=f"5 JAN {year % 100}"), f"{year}-01-05")
        self.assertIn("erst der Tag", self.asked[0][-1])
        Household.objects.update(country="US")
        self.read(5, 1, year)
        self.assertIn("erst der Monat", self.asked[-1][-1])
        self.post("api_date", 400, photo="nonsense")

    def test_date_in_the_photo_of_the_product(self):
        year = timezone.localdate().year + 1
        printed = {"text": f"05.01.{year}", "day": 5, "month": 1, "year": year}
        for best_before, expected in (
            (printed, f"{year}-01-05"),
            (printed | {"text": ""}, ""),
            (None, ""),
        ):
            self.answers = [self.found | {"best_before": best_before}]
            answer = self.post("api_recognize", area=self.pantry.pk, photo=PHOTO)
            self.assertEqual((answer["product"]["brand"], answer["date"]), ("Iglo", expected))
        self.assertIn("erst der Tag", self.asked[0][1])
        self.answers = [{"recognized": False, "best_before": printed}]
        answer = self.post("api_recognize", area=self.pantry.pk, photo=PHOTO)
        self.assertEqual(answer, {"product": None, "date": f"{year}-01-05"})

    def test_second_photo_for_the_date_is_the_same_request(self):
        year = timezone.localdate().year + 1
        printed = {"text": f"05.01.{year}", "day": 5, "month": 1, "year": year}
        self.answers = [self.found | {"best_before": printed}]
        other = JPEG + b"date"
        data = {"area": self.pantry.pk, "photo": PHOTO}
        answer = self.post("api_recognize", date_photo=base64.b64encode(other).decode(), **data)
        self.assertEqual((answer["product"]["brand"], answer["date"]), ("Iglo", f"{year}-01-05"))
        self.assertEqual([part for part in self.asked[0] if isinstance(part, bytes)], [JPEG, other])
        self.assertIn("zwei Fotos", self.asked[0][-1])
        self.assertEqual(Usage.objects.get().requests, 1)
        self.post("api_recognize", 400, date_photo="nonsense", **data)
        self.assertEqual(len(self.asked), 1)

    def test_photo_becomes_the_picture(self):
        item = self.add(photo=PHOTO, ai_seen=True)
        self.assertTrue((self.folder / "images" / item.image).exists())
        self.assertEqual(self.client.get(reverse("image", args=[item.image])).status_code, 200)
        self.assertEqual(item.asked, Asked.YES)
        self.add(400, photo="nonsense")
        self.add(413, photo=base64.b64encode(JPEG + bytes(400 * 1024)).decode())

    def test_replaced_picture_is_deleted_everywhere(self):
        config.save(key="")
        first = self.add(code=BARCODE, photo=PHOTO)
        second = self.add(code=BARCODE)
        self.assertEqual(first.image, second.image)
        with self.captureOnCommitCallbacks(execute=True):
            data = {"name": "Peas", "quantity": 1, "unit": "bag", "id": second.pk}
            self.call("edit", no_photo=True, **data)
        self.assertEqual(set(Item.objects.values_list("image", flat=True)), {""})
        self.assertEqual(Product.objects.get().image, "")
        self.assertFalse((self.folder / "images" / first.image).exists())


class SuggestTest(ClaudeTestCase):
    def suggest(self):
        return self.post("api_suggest", code=BARCODE, name="Peas, 450 g")["product"]

    def test_saving_uses_the_answer_from_the_form(self):
        self.answers = [details({"brand": "Green", "category": "Vegetables", "tags": ["fine"]})]
        self.assertEqual(self.suggest()["brand"], "Green")
        item = self.add(code=BARCODE, name="Peas, 450 g", category="Mine")
        self.assertEqual(len(self.asked), 1)
        self.assertEqual((item.brand, item.category, item.tags), ("Green", "Mine", "fine"))
        product = Product.objects.get()
        self.assertEqual((product.brand, product.category), ("Green", "Mine"))
        self.assertEqual(product.asked, Asked.YES)
        self.add(code=BARCODE)  # known now
        self.assertEqual(len(self.asked), 1)

    def test_own_photos_stay_here(self):
        self.answers = [details({})]
        self.add(code=BARCODE, photo=PHOTO)
        self.assertEqual([type(part) for part in self.asked[0]], [str, str])

    def test_a_third_of_the_limit_is_kept_for_photos(self):
        config.save(limit=3)
        self.answers = [details({}), details({})]
        self.assertIsNotNone(self.suggest())
        services.SUGGESTIONS.clear()
        self.assertIsNotNone(self.suggest())
        services.SUGGESTIONS.clear()
        self.assertIsNone(self.suggest())
        self.assertEqual(len(self.asked), 2)

    def test_storing_asks_nothing_when_switched_off(self):
        config.save(on_store=False)
        self.add(code=BARCODE)
        self.assertEqual(self.asked, [])

    def test_saving_works_while_claude_does_not(self):
        self.answers = [StockError("down", 502)]
        with self.assertLogs("assistant", "WARNING"):
            item = self.add(code=BARCODE)
        self.assertEqual(item.asked, Asked.NO)

    def test_nothing_to_ask(self):
        self.add()  # no barcode
        self.add(code="GT-0001")
        self.add(code=BARCODE, brand="A", category="B", tags="c")
        self.assertEqual(self.asked, [])


class FillTest(ClaudeTestCase):
    def setUp(self):
        super().setUp()
        config.save(key="")
        self.same = [self.add(code=BARCODE), self.add(code=BARCODE)]
        self.soup = self.add(name="Soup", tags="hot")
        self.complete = self.add(name="Bread", category="Bakery", tags="oven")
        Favorite.objects.create(name="Peas", code=BARCODE, quantity=1)
        config.save(key=KEY)

    def test_only_gaps_are_filled(self):
        answer = {"brand": "Green", "category": "Vegetables", "tags": ["fine"]}
        self.answers = [details(answer, answer | {"brand": ""})]
        result = self.post("api_fill")
        self.assertEqual((result["checked"], result["open"]), (2, 0))
        self.assertEqual(len(result["filled"]), 2)
        for item in self.same:
            item.refresh_from_db()
            self.assertEqual(
                (item.brand, item.category, item.tags), ("Green", "Vegetables", "fine")
            )
        self.soup.refresh_from_db()
        self.assertEqual((self.soup.category, self.soup.tags), ("Vegetables", "hot"))
        self.assertEqual(Favorite.objects.get().brand, "Green")
        self.assertEqual(self.backups, ["before-ai"])
        self.assertEqual(self.post("api_fill")["checked"], 0)

    def test_not_found_done_and_again(self):
        self.answers = [details({}, {}), details({})]
        self.assertEqual(self.post("api_fill")["filled"], [])
        view = self.client.get(reverse("api_details")).json()
        self.assertEqual([entry["name"] for entry in view["missing"]], ["Peas", "Peas", "Soup"])
        self.assertEqual(view["missing"][0]["gaps"], ["category", "brand", "tags"])
        self.assertEqual(view["missing"][2]["gaps"], ["category"])
        self.post("api_fill_done", id=self.same[0].pk)
        view = self.client.get(reverse("api_details")).json()
        self.assertEqual([entry["name"] for entry in view["missing"]], ["Soup"])
        self.assertEqual(self.post("api_fill", again=True)["checked"], 1)
        self.assertEqual(Product.objects.get().asked, Asked.DONE)

    def test_small_steps_and_the_limit(self):
        for number in range(8):
            Item.objects.create(
                name=f"New {number}", quantity=1, area=self.freezer, stored_on=date.today()
            )
        config.save(limit=1)
        self.answers = [details()]
        self.assertEqual(self.post("api_fill"), {"filled": [], "checked": 6, "open": 4})
        self.post("api_fill", 429)


class RecheckTest(ClaudeTestCase):
    def setUp(self):
        super().setUp()
        config.save(key="")
        texts = {"brand": "Wrong", "category": "Old", "tags": "one"}
        self.items = [self.add(code=BARCODE, **texts), self.add(code=BARCODE, **texts)]
        config.save(key=KEY)
        self.answers = [details({"brand": "", "category": "Fish", "tags": ["one", "two"]})]
        self.result = self.post("api_recheck", start=True)

    def test_differences_are_only_proposed(self):
        self.assertEqual((self.result["checked"], self.result["silent"]), (1, 0))
        item = Item.objects.first()
        self.assertEqual(item.brand, "Wrong")
        expected = {
            "brand": ["Wrong", ""],
            "category": ["Old", "Fish"],
            "tags": ["one", "one, two"],
        }
        self.assertEqual(item.proposal, expected)
        view = self.client.get(reverse("api_details")).json()
        self.assertEqual([entry["fields"] for entry in view["proposals"]], [expected])
        self.assertFalse(view["rechecking"])

    def test_accept_some_fields_for_all_entries(self):
        self.post("api_decide", id=self.items[0].pk, fields=["brand", "tags"])
        for row in [*Item.objects.all(), Product.objects.get()]:
            self.assertEqual((row.brand, row.category, row.tags), ("", "Old", "one, two"))
            self.assertEqual(row.asked, Asked.DONE)
        self.post("api_decide", 409, id=self.items[1].pk, fields=[])

    def test_later_changes_win(self):
        Item.objects.update(brand="Mine")
        self.post("api_decide", id=self.items[0].pk, fields=["brand"])
        self.assertEqual(Item.objects.first().brand, "Mine")

    def test_keep_all_and_nonsense(self):
        self.post("api_decide", 400, id=self.items[0].pk, fields=["name"])
        self.post("api_decide", 400, all=True, fields=["brand"])
        self.post("api_decide", all=True, fields=[])
        self.assertFalse(Item.objects.exclude(proposal={}).exists())

    def test_no_answer_is_no_proposal(self):
        self.answers = [{}]
        self.assertEqual(self.post("api_recheck", start=True)["silent"], 1)
        self.assertEqual(Item.objects.first().proposal, {})


class RecipesTest(ClaudeTestCase):
    def dish(self, title, *uses):
        return {"title": title, "minutes": 20, "uses": uses, "extra": [], "thaw": "", "steps": []}

    def test_request_contains_what_matters(self):
        old = date.today() - timedelta(days=100)
        peas = self.add(stored_on=str(old))
        self.add(name="Rice", area=self.pantry.pk, unit="kg", quantity="1.5", use_by="2030-01-31")
        self.pantry.in_recipes = False
        self.pantry.save()
        self.add(name="Fish", age="unknown", quantity=1)
        self.answers = [{"recipes": [self.dish("Stew", "Fish"), self.dish("Soup", "Peas")]}]
        data = {"items": [peas.pk], "persons": 2, "minutes": 30, "wish": "mild", "seen": ["soup"]}
        result = self.post("api_recipes", **data)
        self.assertEqual([r["title"] for r in result["recipes"]], ["Stew"])
        self.assertEqual(result["unused"], ["Peas"])
        text = self.asked[0][0]
        self.assertIn(f"- Peas (3 Beutel, eingefroren am {old:%d.%m.%Y})", text)
        self.assertIn("- Fish (1 Beutel, Einfrierdatum unbekannt)", text)
        self.assertNotIn("Rice", text)
        for part in ("Muss weg:\n- Peas", "2 Personen", "30 Minuten", "Wunsch: mild", "- soup"):
            self.assertIn(part, text)
        self.assertIn("Schreib auf Englisch", text)

    def test_german_answers_for_german_browsers(self):
        self.add()
        self.answers = [{"recipes": [self.dish("Eintopf")]}]
        self.client.post(
            reverse("api_recipes"),
            {},
            content_type="application/json",
            headers={"accept-language": "de"},
        )
        self.assertIn("Schreib auf Deutsch", self.asked[0][0])

    def test_refused(self):
        self.post("api_recipes", 409)  # nothing in stock
        item = self.add()
        self.post("api_recipes", 409, items=[item.pk + 1])
        for data in ({"items": ["1"]}, {"items": "1"}, {"persons": 13}, {"seen": [1]}):
            self.post("api_recipes", 400, **data)
        self.answers = [{}, {"recipes": [self.dish("Stew")]}]
        self.post("api_recipes", 502)
        self.post("api_recipes", 502, seen=["STEW"])

    def test_page_lists_food_only(self):
        self.add()
        self.add(name="Soap", category="Household goods")
        response = self.client.get(reverse("recipes"))
        self.assertContains(response, "Peas")
        self.assertNotContains(response, "Soap")


class SymbolTest(ClaudeTestCase):
    def test_only_clean_lines_arrive(self):
        self.client.force_login(self.owner)
        good = ["M5 3h14v18H5z", "M5 9h14"]
        bad = ['M5 3"><script>', "M5 3h99", "L1 2", "M1"]
        self.answers = [{"drawings": [{"lines": good}, *({"lines": [line]} for line in bad)]}]
        drawn = self.post("api_draw", name="Wine", kind="pantry", wish="rack")
        self.assertEqual(drawn, {"drawings": [good]})
        self.assertIn("Lagerort: Wine (ungekühlt)\nWunsch: rack", self.asked[0][0])
        self.answers = [{"drawings": []}]
        self.post("api_draw", 502, name="Wine")
        self.assertEqual(clean_drawing(["M1 2"] * 13), [])

    def test_form_saves_the_drawing(self):
        self.client.force_login(self.owner)
        form = {"name": "Wine", "kind": "pantry", "soon": 30, "color": "", "icon": "eigen"}
        url = reverse("area_edit", args=[self.pantry.pk])
        self.client.post(url, form | {"drawing": '["M5 3h14"]'})
        self.assertEqual(self.state()["areas"][1]["lines"], ["M5 3h14"])
        self.client.post(url, form | {"drawing": '["<script>"]'})
        self.pantry.refresh_from_db()
        self.assertEqual((self.pantry.icon, self.pantry.drawing), ("", []))
        self.assertEqual(len(self.pantry.lines), 2)
