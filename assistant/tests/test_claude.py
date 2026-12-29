"""The real SDK against a server that plays Claude."""

import base64
import os
from unittest.mock import patch

from django.test import SimpleTestCase

from assistant import claude
from stock.services import StockError

from .base import FakeServer

KEY = "sk-ant-test-1234"


class ClaudeTest(FakeServer, SimpleTestCase):
    def setUp(self):
        super().setUp()
        address = {"ANTHROPIC_BASE_URL": self.address}
        patcher = patch.dict(os.environ, address | {"NO_PROXY": "127.0.0.1"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def message(self, text, stop_reason="end_turn"):
        self.reply = {
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
            "content": [
                {"type": "thinking", "thinking": "", "signature": "x"},
                {"type": "text", "text": text},
            ],
            "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 12, "output_tokens": 3},
        }  # fmt: skip

    def ask(self):
        schema = {"type": "object"}
        return claude.ask(
            KEY, "claude-haiku-5-5", [b"\xff\xd8\xff", "What?"], schema, max_tokens=9, timeout=5
        )

    def test_request_and_answer(self):
        self.message('{"a": 1}')
        self.assertEqual(self.ask(), claude.Answer({"a": 1}, 12, 3))
        path, headers, body = self.requests[0]
        self.assertEqual((path, headers["Authorization"]), ("/v1/messages", f"Bearer {KEY}"))
        self.assertEqual(body["model"], "claude-haiku-5-5")
        self.assertEqual(
            body["output_config"],
            {"effort": "low", "format": {"type": "json_schema", "schema": {"type": "object"}}},
        )
        picture, text = body["messages"][0]["content"]
        self.assertEqual(base64.b64decode(picture["source"]["data"]), b"\xff\xd8\xff")
        self.assertEqual(text, {"type": "text", "text": "What?"})

    def test_unusable_answers_still_count_their_tokens(self):
        cases = [("no JSON", "end_turn"), ("[1]", "end_turn"), ('{"a": 1}', "max_tokens")]
        for text, stop_reason in [*cases, ('{"a": 1}', "refusal")]:
            with self.subTest(text=text, stop_reason=stop_reason):
                self.message(text, stop_reason)
                self.assertEqual(self.ask(), claude.Answer(None, 12, 3))

    def test_errors_are_explained_without_the_key(self):
        self.reply = {"type": "error", "error": {"type": "x", "message": f"bad {KEY}"}}
        for status, text in {
            400: "refused", 401: "not accepted", 403: "may not", 404: "not available",
            402: "credit", 429: "no more requests", 500: "disruption", 529: "disruption",
        }.items():  # fmt: skip
            self.status = status
            with self.subTest(status), self.assertRaises(StockError) as caught:
                self.ask()
            self.assertIn(text, str(caught.exception))
            self.assertNotIn(KEY, str(caught.exception))

    def test_check_asks_for_the_model(self):
        self.reply = {"id": "claude-haiku-5-5", "type": "model"}
        claude.check(KEY, "claude-haiku-5-5")
        self.assertEqual(self.requests[0][0], "/v1/models/claude-haiku-5-5")
