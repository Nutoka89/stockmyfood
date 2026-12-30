import re
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from household.links import reset_url
from household.models import LoginCode, User

from .test_permissions import PASSWORD, HouseholdTestCase


@override_settings(LOGIN_CODE=True, EMAIL_HOST="mail.example.com")
class LoginCodeTest(HouseholdTestCase):
    def login(self, client=None, password=PASSWORD, target=""):
        data = {"username": "member@example.com", "password": password, "next": target}
        return (client or self.client).post(reverse("login"), data)

    def code(self):
        return re.search(r"\b\d{6}\b", mail.outbox[-1].body)[0]

    def enter(self, code, client=None):
        return (client or self.client).post(reverse("login_code"), {"code": code})

    def wrong(self):
        return f"{(int(self.code()) + 1) % 1_000_000:06}"

    def is_in(self, client=None):
        return "_auth_user_id" in (client or self.client).session

    def test_new_device_needs_the_code_once(self):
        self.assertRedirects(self.login(target="/more/"), reverse("login_code"))
        self.assertFalse(self.is_in())
        self.assertEqual(mail.outbox[0].to, ["member@example.com"])
        code = self.code()
        self.assertRedirects(self.enter(f" {code[:3]} {code[3:]} "), "/more/")
        self.assertTrue(self.is_in())
        self.client.post(reverse("logout"))
        self.assertRedirects(self.login(), reverse("home"))
        self.assertEqual(len(mail.outbox), 1)

    def test_other_device_and_other_account_need_their_own(self):
        self.login()
        self.enter(self.code())
        self.assertRedirects(self.login(Client()), reverse("login_code"))
        self.client.post(reverse("logout"))
        data = {"username": "owner@example.com", "password": PASSWORD}
        self.assertRedirects(self.client.post(reverse("login"), data), reverse("login_code"))
        self.enter(self.code())
        self.client.post(reverse("logout"))
        self.assertRedirects(self.login(), reverse("home"))  # still known next to the other one

    def test_signed_in_before_this_existed(self):
        self.client.force_login(self.member)
        self.client.post(reverse("logout"))
        self.assertRedirects(self.login(), reverse("home"))

    def test_wrong_password_sends_nothing(self):
        self.assertContains(self.login(password="wrong"), "is wrong")
        self.assertEqual(mail.outbox, [])

    def test_wrong_codes_end_it(self):
        self.login()
        right = self.code()
        for _ in range(LoginCode.TRIES - 1):
            self.assertContains(self.enter(self.wrong()), "This code is not right.")
        self.assertRedirects(self.enter(self.wrong()), reverse("login"))
        self.assertRedirects(self.enter(right), reverse("login"))
        self.assertFalse(self.is_in())

    def test_code_works_once_and_only_in_the_same_browser(self):
        self.login()
        other = Client()
        self.assertRedirects(self.enter(self.code(), other), reverse("login"))
        key = self.client.session["login_code"]["key"]
        self.assertEqual(LoginCode.use(key, self.code()), self.member)
        self.assertIsNone(LoginCode.use(key, self.code()))

    def test_code_ends_with_time_and_with_a_new_password(self):
        self.login()
        LoginCode.objects.update(created_at=timezone.now() - timedelta(minutes=11))
        self.assertRedirects(self.enter(self.code()), reverse("login"))
        self.login()
        self.member.set_password("something else entirely")
        self.member.save()
        self.assertContains(self.enter(self.code()), "This code is not right.")

    def test_new_code_replaces_the_old_one(self):
        self.login()
        old = self.client.session["login_code"]["key"]
        self.client.post(reverse("login_code"), {"again": "1"})
        self.assertFalse(LoginCode.open(old).exists())
        self.assertEqual(len(mail.outbox), 2)
        self.enter(self.code())
        self.assertTrue(self.is_in())

    def test_not_too_many_emails(self):
        for _ in range(LoginCode.MAX_PER_ACCOUNT):
            self.login()
        self.assertContains(self.login(), "Too many attempts")
        self.client.get(reverse("login_code"))
        self.client.post(reverse("login_code"), {"again": "1"})
        self.assertEqual(len(mail.outbox), LoginCode.MAX_PER_ACCOUNT)
        # The last code still works.
        self.enter(self.code())
        self.assertTrue(self.is_in())

    def test_new_password_makes_devices_unknown_except_this_one(self):
        self.login()
        self.enter(self.code())
        other = Client()
        self.login(other)
        self.enter(self.code(), other)
        new = "a completely new one"
        data = {"old_password": PASSWORD, "new_password1": new, "new_password2": new}
        self.client.post(reverse("password_change"), data)
        self.client.post(reverse("logout"))
        self.assertRedirects(self.login(password=new), reverse("home"))
        self.assertRedirects(self.login(other, new), reverse("login_code"))

    def test_link_for_a_new_password_is_the_way_out(self):
        path = "/" + reset_url(self.member).split("/", 3)[3]
        page = self.client.get(path, follow=True)
        new = "a completely new one"
        data = {"new_password1": new, "new_password2": new}
        self.client.post(page.redirect_chain[-1][0], data)
        self.assertRedirects(self.login(password=new), reverse("home"))
        self.assertEqual(mail.outbox, [])

    def test_made_up_cookie(self):
        for value in ("x", "WzFd:abc:def", ""):
            self.client.cookies[settings.DEVICE_COOKIE_NAME] = value
            self.assertRedirects(self.login(), reverse("login_code"))

    def test_no_login_without_the_email(self):
        with (
            patch("household.mail.EmailMessage.send", side_effect=ConnectionRefusedError),
            self.assertLogs("household.mail", "ERROR"),
        ):
            self.assertContains(self.login(), "could not be sent")
        self.assertFalse(self.is_in())

    def test_off_without_the_setting_or_a_mail_server(self):
        for changes in ({"LOGIN_CODE": False}, {"EMAIL_HOST": ""}):
            with self.subTest(changes), override_settings(**changes):
                self.assertRedirects(self.login(Client()), reverse("home"))

    def test_never_leads_to_another_site(self):
        self.login(target="https://evil.example/")
        self.assertRedirects(self.enter(self.code()), reverse("home"))

    def test_language_of_the_person(self):
        User.objects.filter(pk=self.member.pk).update(language="de")
        self.login()
        self.assertIn("dein Code", mail.outbox[0].body)
