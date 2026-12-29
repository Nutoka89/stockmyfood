"""Requests to a server that plays OpenAI."""

import os
from unittest.mock import patch

from django.test import SimpleTestCase

from assistant import chatgpt
from assistant.claude import Answer
from stock.services import StockError

from .base import JPEG, FakeServer

KEY = "sk-proj-test-1234"


class ChatGPTTest(FakeServer, SimpleTestCase):
    def setUp(self):
        super().setUp()
        address = {"OPENAI_BASE_URL": f"{self.address}/v1", "NO_PROXY": "127.0.0.1"}
        patcher = patch.dict(os.environ, address)
        patcher.start()
        self.addCleanup(patcher.stop)

    def answer(self, text, finish_reason="stop"):
        self.reply = {
            "choices": [{"message": {"content": text}, "finish_reason": finish_reason}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3},
        }

    def ask(self, **options):
        parts = [JPEG, "What?"]
        return chatgpt.ask(KEY, "gpt-6-luna", parts, {}, max_tokens=9, timeout=5, **options)

    def test_request_and_answer(self):
        self.answer('{"a": 1}')
        self.assertEqual(self.ask(), Answer({"a": 1}, 12, 3))
        path, headers, body = self.requests[0]
        self.assertEqual(
            (path, headers["Authorization"]), ("/v1/chat/completions", f"Bearer {KEY}")
        )
        self.assertEqual((body["model"], body["max_completion_tokens"]), ("gpt-6-luna", 9))
        self.assertIs(body["store"], False)
        self.assertTrue(body["response_format"]["json_schema"]["strict"])
        self.assertEqual([p["type"] for p in body["messages"][0]["content"]], ["image_url", "text"])

    def test_unusable_answers_still_count_their_tokens(self):
        for text, reason in ((None, "stop"), ('{"a": 1}', "length"), ("", "content_filter")):
            with self.subTest(reason):
                self.answer(text, reason)
                self.assertEqual(self.ask(), Answer(None, 12, 3))

    def test_errors_are_explained_without_the_key(self):
        for status, code, text in (
            (400, "", "refused"), (401, "", "not accepted"), (403, "", "may not"),
            (404, "", "not available"), (429, "insufficient_quota", "no credit"),
            (429, "", "no more requests"), (500, "", "disruption"),
        ):  # fmt: skip
            self.status = status
            self.reply = {"error": {"message": f"bad {KEY}", "code": code}}
            with self.subTest(status), self.assertRaises(StockError) as caught:
                self.ask()
            self.assertIn(text, str(caught.exception))
            self.assertNotIn(KEY, str(caught.exception))

    def test_only_disruptions_are_tried_again(self):
        for status, times in ((500, 2), (401, 1)):
            self.status, self.requests = status, []
            with self.assertRaises(StockError):
                self.ask(retries=1)
            self.assertEqual(len(self.requests), times)

    def test_check_asks_for_the_model(self):
        chatgpt.check(KEY, "gpt-6-luna")
        self.assertEqual(self.requests[0][0], "/v1/models/gpt-6-luna")
