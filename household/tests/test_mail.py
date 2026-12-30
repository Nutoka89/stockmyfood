import re
from unittest.mock import patch

from django.core import mail
from django.test import override_settings
from django.urls import reverse

from household.models import User

from .test_permissions import HouseholdTestCase


class Now:
    """In place of a thread: does the work at once."""

    def __init__(self, target, args, name):
        self.start = lambda: target(*args)


@override_settings(EMAIL_HOST="mail.example.com", PUBLIC_URLS=["https://food.example.com"])
@patch("household.mail.threading.Thread", Now)
class ForgottenPasswordTest(HouseholdTestCase):
    def ask(self, email="member@example.com", **extra):
        return self.client.post(reverse("forgotten_password"), {"email": email}, **extra)

    def test_only_with_a_mail_server(self):
        self.assertContains(self.client.get(reverse("login")), reverse("forgotten_password"))
        with override_settings(EMAIL_HOST=""):
            self.assertNotContains(self.client.get(reverse("login")), "Forgot")
            self.assertEqual(self.ask().status_code, 404)

    def test_link_in_the_mail_sets_a_new_password(self):
        self.ask(" Member@Example.com ")
        (message,) = mail.outbox
        self.assertEqual(message.to, ["member@example.com"])
        path = re.search(r"https://food\.example\.com(/reset/\S+)", message.body)[1]
        page = self.client.get(path, follow=True)
        new = "a completely new one"
        data = {"new_password1": new, "new_password2": new}
        self.client.post(page.redirect_chain[-1][0], data)
        self.assertTrue(User.objects.get(pk=self.member.pk).check_password(new))
        self.assertNotIn("new_password1", self.client_class().get(path).content.decode())

    def test_same_answer_for_an_unknown_address(self):
        pages = []
        for email in ("member@example.com", "nobody@example.com"):
            text = self.ask(email).content.decode()
            pages.append(re.sub(r'csrfmiddlewaretoken" value="\w+"', "", text))
        self.assertEqual(*pages)
        self.assertEqual(len(mail.outbox), 1)

    def test_link_never_uses_the_address_of_the_request(self):
        self.ask(headers={"host": "192.168.1.66"})
        self.assertIn("https://food.example.com/", mail.outbox[0].body)
        self.assertNotIn("192.168.1.66", mail.outbox[0].body)

    def test_nobody_can_flood_a_mailbox(self):
        for n in range(8):
            self.ask(REMOTE_ADDR=f"192.0.2.{n}")
        self.assertEqual(len(mail.outbox), 3)

    def test_too_many_from_one_address(self):
        for n in range(50):
            self.ask(f"{n}@example.com")
        self.assertContains(self.ask(), "Too many attempts")
        self.assertEqual(mail.outbox, [])

    def test_language_of_the_person(self):
        User.objects.filter(pk=self.member.pk).update(language="de")
        self.ask()
        self.assertEqual(mail.outbox[0].subject, "Neues Passwort für StockMyFood")

    def test_broken_mail_server_changes_nothing(self):
        with (
            patch("household.mail.EmailMessage.send", side_effect=ConnectionRefusedError),
            self.assertLogs("household.mail", "ERROR") as log,
        ):
            self.assertContains(self.ask(), "on its way")
        self.assertNotIn("member@example.com", "".join(log.output))
