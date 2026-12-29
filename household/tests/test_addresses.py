from django.test import Client, override_settings
from django.urls import reverse

from .test_permissions import HouseholdTestCase

NAMES = ["localhost", "127.0.0.1", "food.example.com"]


class AddressTest(HouseholdTestCase):
    def status(self, host):
        return Client(headers={"host": host}).get(reverse("login")).status_code

    @override_settings(ALLOWED_HOSTS=[*NAMES, "*"])
    def test_home_addresses_work_without_https(self):
        for host in ("192.168.1.5:8000", "10.0.0.7", "[fd00::1]:8000", "localhost:8000"):
            with self.subTest(host=host):
                self.assertEqual(self.status(host), 200)
        # A foreign name that points to this machine is an attack, an internet address needs https.
        for host in ("evil.example", "192.168.1.5.evil.example", "8.8.8.8", "nas", "::1"):
            with self.subTest(host=host):
                self.assertEqual(self.status(host), 400)

    @override_settings(ALLOWED_HOSTS=NAMES)
    def test_only_configured_names_with_https(self):
        self.assertEqual(self.status("food.example.com"), 200)
        self.assertEqual(self.status("192.168.1.5:8000"), 400)

    @override_settings(ALLOWED_HOSTS=[*NAMES, "*"], PUBLIC_URLS=["http://localhost:8000"])
    def test_invitation_uses_the_home_address(self):
        for host, link in (
            ("192.168.1.5:8000", "http://192.168.1.5:8000/join/"),
            ("localhost:8000", "http://localhost:8000/join/"),
        ):
            with self.subTest(host=host):
                client = Client(headers={"host": host})
                client.force_login(self.owner)
                response = client.post(reverse("invite"), {"role": "member"})
                self.assertContains(response, link)
