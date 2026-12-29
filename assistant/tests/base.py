import json
import logging
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse

from assistant import claude, config, services
from stock.tests.base import StockTestCase

KEY = "sk-ant-test-1234"
JPEG = b"\xff\xd8\xff picture"


class FakeServer:
    """Plays Claude or a model at home. `requests` holds what arrived."""

    def setUp(self):
        super().setUp()
        self.status, self.reply, self.requests = 200, {}, []
        self.replies, self.unknown = {}, set()  # for single addresses
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                test.requests.append((self.path, self.headers, json.loads(body or "{}")))
                reply = json.dumps(test.replies.get(self.path, test.reply)).encode()
                self.send_response(404 if self.path in test.unknown else test.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)

            do_GET = do_POST

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.address = f"http://127.0.0.1:{server.server_port}"
        logging.disable(logging.WARNING)
        self.addCleanup(logging.disable, logging.NOTSET)


class ClaudeTestCase(StockTestCase):
    """Claude is replaced here. `self.answers` holds what it says next, `self.asked` what it got."""

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        changed = override_settings(DATA_DIR=self.folder, IMAGE_DIR=self.folder / "images")
        changed.enable()
        self.addCleanup(changed.disable)
        self.answers, self.asked = [], []
        self.replace(claude, "ask", self.fake)
        # In the background means right away here.
        self.replace(services.WORKER, "submit", lambda function, *args: function(*args))
        self.backups = []
        self.replace(services.backup, "make", self.backups.append)
        services.SUGGESTIONS.clear()
        config.save(key=KEY)

    def replace(self, target, name, value):
        patcher = patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def fake(self, key, model, parts, schema, **options):
        self.asked.append(parts)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return claude.Answer(answer, 1000, 100)

    def post(self, name, status=200, /, **data):
        url = reverse(name)
        response = self.client.post(url, json.dumps(data), content_type="application/json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()


def details(*products):
    fixed = {"brand": "", "category": "unbekannt", "tags": [], "unit": "unbekannt"}
    return {"products": [fixed | {"number": n} | p for n, p in enumerate(products, 1)]}
