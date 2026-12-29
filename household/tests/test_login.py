import ipaddress
from datetime import timedelta

from django.test import Client, RequestFactory, SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from household.links import client_address
from household.models import LoginAttempt

from .test_permissions import PASSWORD, HouseholdTestCase


class LoginTest(HouseholdTestCase):
    def login(self, password=PASSWORD, email="owner@example.com", address="192.0.2.1", **extra):
        data = {"username": email, "password": password}
        return self.client.post(reverse("login"), data, REMOTE_ADDR=address, **extra)

    def test_email_in_any_case(self):
        self.assertRedirects(self.login(email="Owner@Example.COM"), reverse("home"))

    def test_same_answer_for_unknown_account_and_wrong_password(self):
        for email in ("owner@example.com", "nobody@example.com"):
            with self.subTest(email=email):
                self.assertContains(
                    self.login("wrong", email), "Email address or password is wrong."
                )

    def test_too_many_attempts_lock_even_the_right_password(self):
        for _ in range(LoginAttempt.MAX_PER_ACCOUNT):
            self.login("wrong")
        self.assertContains(self.login(), "Too many attempts")
        # Someone else guessing must not lock out the real person at home.
        self.assertRedirects(self.login(address="192.0.2.2"), reverse("home"))

    def test_lock_ends(self):
        for _ in range(LoginAttempt.MAX_PER_ACCOUNT):
            self.login("wrong")
        LoginAttempt.objects.update(created_at=timezone.now() - timedelta(minutes=16))
        self.assertRedirects(self.login(), reverse("home"))

    def test_many_accounts_from_one_address(self):
        attempts = [
            LoginAttempt(email=f"{n}@example.com", address="192.0.2.1")
            for n in range(LoginAttempt.MAX_PER_ADDRESS)
        ]
        LoginAttempt.objects.bulk_create(attempts)
        self.assertContains(self.login(), "Too many attempts")

    def test_success_clears_the_count(self):
        self.login("wrong")
        self.login()
        self.assertFalse(LoginAttempt.objects.exists())

    def test_never_redirects_to_another_site(self):
        response = self.client.post(
            reverse("login") + "?next=https://evil.example/",
            {"username": "owner@example.com", "password": PASSWORD},
        )
        self.assertRedirects(response, reverse("home"))

    def test_forms_need_a_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("login"), {"username": "x", "password": "y"})
        self.assertContains(response, "Please try again", status_code=403)

    def test_german_browser_gets_german(self):
        response = self.client.get(reverse("login"), headers={"accept-language": "de-DE,de;q=0.9"})
        self.assertContains(response, "Anmelden")

    def test_french_browser_gets_french(self):
        response = self.client.get(reverse("login"), headers={"accept-language": "fr-CH,fr;q=0.9"})
        self.assertContains(response, "Se connecter")

    def test_language_can_be_changed_before_the_login(self):
        login = reverse("login")
        self.client.post(reverse("choose_language"), {"language": "fr", "next": login})
        self.assertContains(self.client.get(login), "Se connecter")

    def test_only_own_scripts_may_run(self):
        policy = self.client.get(reverse("login")).headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", policy)


class ClientAddressTest(SimpleTestCase):
    def address(self, remote, forwarded=None):
        headers = {"HTTP_X_FORWARDED_FOR": forwarded} if forwarded else {}
        return client_address(RequestFactory().get("/", REMOTE_ADDR=remote, **headers))

    def test_forwarded_address_is_ignored_by_default(self):
        self.assertEqual(self.address("192.0.2.1", "203.0.113.9"), "192.0.2.1")

    @override_settings(TRUSTED_PROXIES=[ipaddress.ip_network("10.0.0.0/8")])
    def test_trusted_proxy(self):
        self.assertEqual(self.address("10.0.0.1", "203.0.113.9"), "203.0.113.9")
        self.assertEqual(self.address("10.0.0.1", "1.1.1.1, 203.0.113.9"), "203.0.113.9")
        self.assertEqual(self.address("10.0.0.1", "203.0.113.9, 10.0.0.2"), "203.0.113.9")
        self.assertEqual(self.address("192.0.2.1", "203.0.113.9"), "192.0.2.1")
        self.assertEqual(self.address("10.0.0.1", "nonsense"), "unknown")

    def test_ipv6_counts_per_line(self):
        self.assertEqual(self.address("2001:db8:1:2:3::4"), "2001:db8:1:2::")
        self.assertEqual(self.address("::ffff:192.0.2.1"), "192.0.2.1")
