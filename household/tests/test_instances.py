"""Two real servers side by side, as in the cloud: nothing from one household works in the other."""

import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

from django.conf import settings

PASSWORD = "correct horse battery"
SESSION = "stockmyfood_session"


class Browser:
    def __init__(self, base):
        self.base = base
        self.cookies = CookieJar()
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(self.cookies))

    def open(self, path, data=None):
        """Return status, final path and page. Forms are read first to get their token."""
        if data is not None:
            token = re.search(r'csrfmiddlewaretoken" value="(\w+)"', self.open(path)[2])[1]
            data = urlencode(data | {"csrfmiddlewaretoken": token}).encode()
        request = Request(self.base + path, data, {"Origin": self.base})
        try:
            response = self.opener.open(request, timeout=20)
        except HTTPError as error:
            response = error
        with response:
            return response.status, response.url.removeprefix(self.base), response.read().decode()

    def session(self):
        return next(cookie.value for cookie in self.cookies if cookie.name == SESSION)


class Instance:
    def __init__(self, folder):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            address = f"127.0.0.1:{probe.getsockname()[1]}"
        self.folder = folder
        self.url = f"http://{address}"
        self.env = {
            **os.environ,
            "STOCKMYFOOD_DATA_DIR": str(folder),
            "STOCKMYFOOD_URL": self.url,
        }
        self.manage("migrate", "-v0")
        self.server = subprocess.Popen(
            [sys.executable, "-m", "gunicorn", "stockmyfood.wsgi", "-b", address],
            cwd=settings.BASE_DIR,
            env=self.env,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                Browser(self.url).open("/health/")
                return
            except URLError:
                time.sleep(0.1)
        self.stop()
        raise RuntimeError("Server did not start")

    def manage(self, *args):
        command = [sys.executable, "manage.py", *args]
        return subprocess.run(
            command, cwd=settings.BASE_DIR, env=self.env, check=True, capture_output=True, text=True
        ).stdout

    def set_up(self, name, email):
        """Create the household and return the owner's browser."""
        link = self.manage("setup_link").split()[-1]
        self.setup_path = link.removeprefix(self.url)
        browser = Browser(self.url)
        data = {"household_name": name, "name": "Owner", "email": email}
        data |= {"password": PASSWORD, "password_again": PASSWORD}
        browser.open(self.setup_path, data)
        return browser

    def stop(self):
        self.server.terminate()
        self.server.wait()


class InstanceIsolationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.instances = []
        for name in ("a", "b"):
            path = Path(folder.name, name)
            path.mkdir()
            instance = Instance(path)
            cls.addClassCleanup(instance.stop)
            cls.instances.append(instance)
        cls.a, cls.b = cls.instances
        # B's setup page is still open here: the code of A must not open it.
        cls.browser_a = cls.a.set_up("Household A", "a@example.com")
        cls.code_a_at_b = Browser(cls.b.url).open(cls.a.setup_path)[0]
        cls.browser_b = cls.b.set_up("Household B", "b@example.com")

    def test_each_sees_only_its_own_household(self):
        for browser, own, other in (
            (self.browser_a, "Household A", "Household B"),
            (self.browser_b, "Household B", "Household A"),
        ):
            page = browser.open("/manage/household/")[2]
            self.assertIn(own, page)
            self.assertNotIn(other, page + browser.open("/")[2])

    def test_setup_code_does_not_fit(self):
        self.assertEqual(self.code_a_at_b, 404)

    def test_session_does_not_fit(self):
        for base, expected in ((self.a.url, "/"), (self.b.url, "/login/?next=/")):
            browser = Browser(base)
            browser.opener.addheaders = [("Cookie", f"{SESSION}={self.browser_a.session()}")]
            self.assertEqual(browser.open("/")[1], expected)

    def test_login_does_not_fit(self):
        login = {"username": "a@example.com", "password": PASSWORD}
        self.assertEqual(Browser(self.a.url).open("/login/", login)[1], "/")
        self.assertEqual(Browser(self.b.url).open("/login/", login)[1], "/login/")

    def test_invitation_does_not_fit(self):
        page = self.browser_a.open("/invitations/new/", {"role": "member"})[2]
        path = re.search(r'value="[^"]*(/join/[^"]+)"', page)[1]
        self.assertEqual(Browser(self.a.url).open(path)[0], 200)
        self.assertEqual(Browser(self.b.url).open(path)[0], 404)

    def test_password_link_does_not_fit(self):
        path = self.a.manage("reset_link", "a@example.com").split()[-1].removeprefix(self.a.url)
        self.assertIn("new_password1", Browser(self.a.url).open(path)[2])
        self.assertNotIn("new_password1", Browser(self.b.url).open(path)[2])

    def test_files_do_not_contain_the_other_household(self):
        files = [file for file in self.b.folder.rglob("*") if file.is_file()]
        database = self.b.folder / "stockmyfood.sqlite3"
        self.assertIn(database, files)
        # The running server moves what is in "-wal" into the database and deletes the file. So the
        # database is read last, and it does not matter if one of the two is gone by then.
        for file in sorted(files, key=lambda file: file == database):
            try:
                content = file.read_bytes()
            except FileNotFoundError:
                self.assertIn(file.name, (f"{database.name}-wal", f"{database.name}-shm"))
            else:
                self.assertNotIn(b"a@example.com", content)
        keys = {(instance.folder / "secret_key").read_text() for instance in self.instances}
        self.assertEqual(len(keys), 2)
