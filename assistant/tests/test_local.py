"""A model at home: against a server that plays Ollama or one with the OpenAI protocol."""

import base64
import socket
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from assistant import config, jobs, local, services
from assistant.forms import AddressForm
from assistant.models import Usage
from stock.models import Item
from stock.services import StockError

from .base import JPEG, ClaudeTestCase, FakeServer, details

SCHEMA = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"]}


class LocalTest(FakeServer, SimpleTestCase):
    def ollama(self, text, **changes):
        self.reply = {
            "message": {"content": text}, "done_reason": "stop",
            "prompt_eval_count": 12, "eval_count": 3,
        } | changes  # fmt: skip

    def ask(self, kind=local.OLLAMA, vision=True, text="What?"):
        parts = [JPEG, text]
        return local.ask(self.address, kind, "gemma4:e4b", vision, parts, SCHEMA, max_tokens=900)

    def test_ollama(self):
        self.ollama('{"a": 1}')
        self.assertEqual(self.ask(), local.Answer({"a": 1}, 12, 3))
        path, _headers, body = self.requests[0]
        self.assertEqual((path, body["model"]), ("/api/chat", "gemma4:e4b"))
        self.assertEqual((body["format"], body["think"], body["stream"]), (SCHEMA, False, False))
        self.assertEqual(body["options"], {"num_predict": 900, "num_ctx": 8192})
        message = body["messages"][0]
        self.assertEqual([base64.b64decode(p) for p in message["images"]], [JPEG])
        self.assertTrue(message["content"].startswith("What?"))

    def test_long_requests_get_more_room(self):
        self.ollama('{"a": 1}')
        self.ask(text="x" * 30_000)
        self.assertEqual(self.requests[0][2]["options"]["num_ctx"], 16384)

    def test_no_pictures_for_a_model_that_sees_none(self):
        self.ollama('{"a": 1}')
        self.ask(vision=False)
        self.assertEqual(self.requests[0][2]["messages"][0]["images"], [])

    def test_openai_protocol(self):
        self.reply = {
            "choices": [
                {"message": {"content": '```json\n{"a": 1}\n```'}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3},
        }
        self.assertEqual(self.ask(local.OPENAI), local.Answer({"a": 1}, 12, 3))
        path, _headers, body = self.requests[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(body["response_format"]["json_schema"]["schema"], SCHEMA)
        picture = body["messages"][0]["content"][0]["image_url"]["url"]
        self.assertEqual(picture, "data:image/jpeg;base64," + base64.b64encode(JPEG).decode())

    def test_unusable_answers(self):
        for text in ("no JSON", '{"a": "1"}', '{"b": 1}', None):
            with self.subTest(text):
                self.ollama(text)
                self.assertIsNone(self.ask().content)
        self.ollama('{"a": 1}', done_reason="length")
        self.assertIsNone(self.ask().content)
        self.reply = {}
        self.assertEqual(self.ask(), local.Answer(None, 0, 0))

    def test_errors(self):
        self.status = 500
        for reply in ({"error": "needs more memory"}, {"error": {"message": "needs more memory"}}):
            self.reply = reply
            with self.assertRaisesMessage(StockError, "needs more memory"):
                self.ask()
        self.reply = {}
        with self.assertRaisesMessage(StockError, "HTTP 500"):
            self.ask()
        self.address = f"http://127.0.0.1:{free_port()}"
        with self.assertRaisesMessage(StockError, "cannot be reached"):
            self.ask()

    def test_finds_models_of_ollama(self):
        self.replies = {
            "/api/version": {"version": "1"},
            "/api/tags": {
                "models": [{"name": "qwen3-vl:8b"}, {"name": "far", "remote_host": "https://x"}]
            },
        }
        self.reply = {"capabilities": ["completion", "vision"]}
        self.assertEqual(
            local.connect(self.address), (local.OLLAMA, [local.Model("qwen3-vl:8b", True)])
        )
        self.reply = {"capabilities": ["completion"]}
        self.assertEqual(local.connect(self.address)[1], [local.Model("qwen3-vl:8b", False)])
        self.reply = {"capabilities": ["embedding"]}
        self.assertEqual(local.connect(self.address)[1], [])

    def test_finds_models_of_others(self):
        self.unknown = {"/api/version"}
        self.replies = {"/v1/models": {"data": [{"id": "b"}, {"id": "a"}, {"id": "text-embed"}]}}
        models = [local.Model("a", True), local.Model("b", True)]
        self.assertEqual(local.connect(self.address), (local.OPENAI, models))

    def test_another_server(self):
        with self.assertRaisesMessage(StockError, "none with a language model"):
            local.connect(self.address)


class AddressTest(SimpleTestCase):
    def test_addresses(self):
        for given, wanted in {
            "192.168.1.5:11434": "http://192.168.1.5:11434",
            "http://pc:1234/v1/": "http://pc:1234",
            "https://ai.example.com/ollama/api": "https://ai.example.com/ollama",
        }.items():
            form = AddressForm({"url": given})
            self.assertTrue(form.is_valid(), given)
            self.assertEqual(form.cleaned_data["url"], wanted)
        for wrong in ("", "ftp://pc", "http://", "http://pc:x", "http://a:b@pc", "http://a b",
                      "http://pc/?x=1", "localhost:11434", "http://127.0.0.1:1"):  # fmt: skip
            self.assertFalse(AddressForm({"url": wrong}).is_valid(), wrong)


def right_away(_in_thread, work, _language):
    future = Future()
    try:
        future.set_result(work())
    except Exception as error:
        future.set_exception(error)
    return future


class UseLocalTest(ClaudeTestCase):
    """Everything around the model, which is replaced here."""

    def setUp(self):
        super().setUp()
        self.replace(local, "ask", self.fake_local)
        # In a thread of its own the transaction of the test would be invisible.
        self.replace(jobs.WORKERS, "submit", right_away)
        config.save(
            local_url="http://pc:1", local_kind="ollama", local_model="gemma4:e4b", provider="local"
        )

    def fake_local(self, url, kind, model, vision, parts, schema, **options):
        return self.fake("", model, parts, schema)

    def test_needs_no_key_and_has_no_limit(self):
        config.save(key="", limit=0)
        self.answers = [details({"brand": "Iglo"}), details({})]
        self.add(name="Spinat")
        self.add(name="Erbsen")
        self.assertEqual(self.post("api_fill")["open"], 1)  # one at a time
        self.assertEqual(self.post("api_fill")["open"], 0)
        self.assertEqual(Item.objects.get(name="Spinat").brand, "Iglo")
        self.assertFalse(Usage.objects.exists())

    def test_only_the_settings_name_the_model(self):
        self.add()
        self.client.force_login(self.owner)
        for name in ("home", "recipes", "details"):
            self.assertNotContains(self.client.get(reverse(name)), "Gemma")
        self.assertContains(self.client.get(reverse("manage_services")), "Gemma")

    def test_names(self):
        for model, name in {
            "qwen3-vl:8b": "Qwen", "hf.co/org/Llama-3-GGUF:Q4": "Llama", "o1": "o1", "7b": "7b",
        }.items():  # fmt: skip
            self.assertEqual(config.Config(provider="local", local_model=model).name, name)

    def test_photo_needs_a_model_that_sees(self):
        config.save(local_vision=False)
        photo = base64.b64encode(JPEG).decode()
        answer = self.post("api_recognize", 409, photo=photo, area=self.freezer.pk)
        self.assertIn("cannot see pictures", answer["error"])

    def test_second_photo_is_asked_about_on_its_own(self):
        year = timezone.localdate().year + 1
        printed = {"text": f"05.01.{year}", "day": 5, "month": 1, "year": year}
        photo = base64.b64encode(JPEG).decode()
        product = {"recognized": True, "name": "Peas"}
        for second in (printed, StockError("No", 502)):
            self.answers = [product, second]
            answer = self.post("api_recognize", photo=photo, date_photo=photo, area=self.freezer.pk)
            self.assertEqual(answer["product"]["name"], "Peas")
            self.assertEqual(answer["date"], f"{year}-01-05" if second is printed else "")
        self.assertEqual([parts.count(JPEG) for parts in self.asked], [1, 1, 1, 1])

    def test_slow_answers_become_a_job(self):
        ready = threading.Event()
        result = {"recipes": []}
        with (
            ThreadPoolExecutor(1) as pool,
            patch.object(jobs, "WORKERS", pool),
            patch.object(jobs, "PATIENCE", 0.01),
            patch.object(services, "recipes", lambda data: ready.wait(5) and result),
        ):
            number = self.post("api_recipes")["job"]
            self.assertEqual(self.post("api_job", job=number), {"job": number})
            ready.set()
            with patch.object(jobs, "PATIENCE", 5):
                self.assertEqual(self.post("api_job", job=number), result)
        self.post("api_job", 404, job=number)
        self.post("api_job", 404, job=None)

    def test_errors_of_a_job(self):
        with patch.object(services, "recipes", side_effect=StockError("No", 502)):
            self.assertEqual(self.post("api_recipes", 502), {"error": "No"})


class LocalSettingsTest(ClaudeTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner)
        self.models = [local.Model("gemma4:e4b", True), local.Model("phi", False)]
        self.replace(local, "connect", lambda url: (local.OLLAMA, self.models))

    def save(self, name="local", **data):
        return self.client.post(reverse(name), data, follow=True)

    def test_choose_and_go_back(self):
        response = self.save(action="address", url="pc:11434")
        self.assertContains(response, "phi (cannot see pictures)")
        self.assertFalse(config.load().is_local)
        self.assertContains(self.save(action="model", model="gemma4:e4b"), "is in use now")
        self.assertTrue(config.load().is_local)
        self.assertContains(self.client.get(reverse("ai")), "In use")
        self.save("claude", action="use")
        self.assertFalse(config.load().is_local)

    def test_model_must_exist(self):
        self.save(action="address", url="pc:11434")
        self.save(action="model", model="other")
        self.assertFalse(config.load().is_local)

    def test_another_address_needs_a_new_choice(self):
        config.save(local_url="http://pc:1", local_model="phi", provider="local")
        self.save(action="address", url="http://pc:1")
        self.assertTrue(config.load().enabled)
        self.save(action="address", url="http://pc:2")
        self.assertFalse(config.load().enabled)

    def test_unreachable_server_changes_nothing(self):
        config.save(local_url="http://pc:1", local_model="phi", provider="local")
        with patch.object(local, "connect", side_effect=StockError("cannot be reached")):
            response = self.save(action="address", url="http://pc:2")
            self.assertContains(response, "cannot be reached")
            self.assertContains(self.client.get(reverse("local")), "cannot be reached")
        self.assertEqual(config.load().local_url, "http://pc:1")

    def test_not_on_hosted_installations(self):
        with self.settings(ASSISTANT_FROM_SERVER={"key": "x", "limit": 5}):
            self.assertEqual(self.client.get(reverse("local")).status_code, 404)


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]
