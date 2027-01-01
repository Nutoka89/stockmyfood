from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from household.models import Invitation, Role, User

from .test_permissions import PASSWORD, HouseholdTestCase


class InvitationTest(HouseholdTestCase):
    data = {
        "name": "Nia",
        "email": "nia@example.com",
        "email_again": "Nia@example.com",
        "password": PASSWORD,
        "password_again": PASSWORD,
    }

    def join(self, token, **extra):
        return self.client_class().post(reverse("join", args=[token]), self.data | extra)

    def test_from_invitation_to_membership(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("invite"), {"role": "member"})
        link = response.context["link"]
        self.assertTrue(link.startswith("http://localhost:8000/join/"))
        guest = self.client_class()
        path = link.removeprefix("http://localhost:8000")
        self.assertRedirects(guest.post(path, self.data), reverse("home"))
        self.assertEqual(User.objects.get(email="nia@example.com").role, Role.MEMBER)

    def test_works_only_once(self):
        _, token = Invitation.issue(self.owner, Role.MEMBER)
        self.assertEqual(self.join(token).status_code, 302)
        self.assertEqual(self.join(token, email="second@example.com").status_code, 404)
        self.assertFalse(User.objects.filter(email="second@example.com").exists())

    def test_role_comes_from_the_invitation(self):
        _, token = Invitation.issue(self.owner, Role.MEMBER)
        self.join(token, role="owner")
        self.assertEqual(User.objects.get(email="nia@example.com").role, Role.MEMBER)

    def test_expired_and_withdrawn_links_fail(self):
        expired, old_token = Invitation.issue(self.owner, Role.MEMBER)
        Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.join(old_token).status_code, 404)
        withdrawn, token = Invitation.issue(self.owner, Role.MEMBER)
        self.assertFalse(Invitation.objects.filter(pk=expired.pk).exists())
        self.client.force_login(self.owner)
        self.client.post(reverse("invitation_revoke", args=[withdrawn.pk]))
        self.assertEqual(self.join(token).status_code, 404)

    def test_rejected_input_keeps_the_invitation(self):
        _, token = Invitation.issue(self.owner, Role.MEMBER)
        self.assertEqual(self.join(token, password="short").status_code, 200)
        taken = "owner@example.com"
        self.assertEqual(self.join(token, email=taken, email_again=taken).status_code, 200)
        page = self.join(token, password_again=PASSWORD + "x", email_again="nja@example.com")
        self.assertContains(page, "The two passwords are not the same.")
        self.assertContains(page, "The two email addresses are not the same.")
        self.assertEqual(self.join(token).status_code, 302)

    def test_token_is_not_stored(self):
        invitation, token = Invitation.issue(self.owner, Role.MEMBER)
        self.assertNotIn(token, str(vars(invitation)))
