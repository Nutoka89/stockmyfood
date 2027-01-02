"""Who may open what. New pages are covered automatically, see AccessTest."""

import re

from django.contrib.auth.tokens import default_token_generator
from django.test import TestCase, override_settings
from django.urls import get_resolver, reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from household.links import setup_code
from household.models import AccessKey, Household, Invitation, Role, User
from stock.models import Area, Item, Shelf

PASSWORD = "correct horse battery"
BACKUP = "2026-01-01_000000_manual.zip"


class HouseholdTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.household = Household.objects.create(name="Home")
        cls.owner = User.objects.create_user("owner@example.com", "Olli", PASSWORD, Role.OWNER)
        cls.member = User.objects.create_user("member@example.com", "Mika", PASSWORD)


class AccessTest(HouseholdTestCase):
    """Every page must be listed in one of these groups. An unlisted page fails the test."""

    PUBLIC = {
        "health",
        "choose_language",
        "setup",
        "setup_in_browser",
        "login",
        "login_code",
        "join",
        "forgotten_password",
        "password_reset_confirm",
        "reminder_off",
        "manifest",
        "worker",
        # These want a key instead, see stock/tests/test_remote.py.
        "remote_stock",
        "remote_add",
        "remote_change",
        "remote_remove",
    }
    EVERYONE = {
        "home",
        "tutorial",
        "more",
        "offline",
        "phone_app",
        "manage",
        "manage_storage",
        "manage_services",
        "manage_device",
        "history",
        "logout",
        "review",
        "survey",
        "share_list",
        "share_product",
        "export",
        "texts",
        "image",
        "areas",
        "shelves",
        "shelf_edit",
        "shelf_delete",
        "number_labels",
        "shopping",
        "shelf_labels",
        "api_state",
        "api_shopping",
        "api_shopping_add",
        "api_shopping_change",
        "api_shopping_remove",
        "api_shopping_tick",
        "api_scan",
        "api_add",
        "api_edit",
        "api_take",
        "api_undo",
        "api_move",
        "api_delete",
        "api_favorite",
        "api_favorite_remove",
        "recipes",
        "details",
        "api_job",
        "api_recognize",
        "api_suggest",
        "api_date",
        "api_recipes",
        "api_details",
        "api_fill",
        "api_fill_done",
        "api_recheck",
        "api_decide",
    }
    PERSONAL = {
        "account",
        "account_delete",
        "manage_account",
        "manage_household",
        "password_change",
        "reminder",
    }
    OWNER = {
        "manage_data",
        "import",
        "backups",
        "backup",
        "backup_download",
        "backup_delete",
        "empty_stock",
        "share_settings",
        "ai",
        "first_ai",
        "first_areas",
        "claude",
        "chatgpt",
        "local",
        "api_draw",
        "area_add",
        "area_edit",
        "area_up",
        "area_delete",
        "household_edit",
        "open_access",
        "access_keys",
        "access_key_delete",
        "invite",
        "invitation_revoke",
        "member",
        "member_reset_link",
        "member_remove",
        "log",
        "log_settings",
    }

    def setUp(self):
        self.invitation, _ = Invitation.issue(self.owner, Role.MEMBER)
        self.key, _ = AccessKey.issue(self.owner, "Home Assistant")
        self.area = Area.objects.create(name="Freezer", kind="freezer", soon=9)
        self.shelf = Shelf.objects.create(area=self.area, name="1")

    def url(self, name):
        arguments = {
            "image": "12345678.jpg",
            "shelves": self.area.pk,
            "shelf_edit": self.shelf.pk,
            "shelf_delete": self.shelf.pk,
            "area_edit": self.area.pk,
            "area_up": self.area.pk,
            "area_delete": self.area.pk,
            "member": self.member.pk,
            "member_reset_link": self.member.pk,
            "member_remove": self.member.pk,
            "invitation_revoke": self.invitation.pk,
            "access_key_delete": self.key.pk,
            "share_product": "4001234567890",
            "backup": BACKUP,
            "backup_download": BACKUP,
            "backup_delete": BACKUP,
        }
        return reverse(name, args=[arguments[name]] if name in arguments else [])

    def test_every_page_has_a_group(self):
        names = [p.name for include in get_resolver().url_patterns for p in include.url_patterns]
        self.assertCountEqual(names, self.PUBLIC | self.EVERYONE | self.PERSONAL | self.OWNER)

    def test_nothing_without_login(self):
        for name in self.EVERYONE | self.PERSONAL | self.OWNER:
            for method in ("get", "post"):
                with self.subTest(name=name, method=method):
                    url = self.url(name)
                    response = getattr(self.client, method)(url)
                    self.assertRedirects(
                        response, f"{reverse('login')}?next={url}", fetch_redirect_response=False
                    )

    def test_members_cannot_use_owner_pages(self):
        self.client.force_login(self.member)
        for name in self.OWNER:
            for method in ("get", "post"):
                with self.subTest(name=name, method=method):
                    response = getattr(self.client, method)(self.url(name), {"role": "owner"})
                    self.assertEqual(response.status_code, 403)
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, Role.MEMBER)
        self.assertEqual(Invitation.objects.count(), 1)
        self.assertEqual(Area.objects.count(), 1)

    def test_owner_can_open_owner_pages(self):
        self.client.force_login(self.owner)
        only_post = {
            "access_key_delete",
            "api_draw",
            "invitation_revoke",
            "member_reset_link",
            "area_up",
            "area_delete",
        }
        # There already is a storage place, there is no such backup, and the login has to stay.
        moves_on = {"first_areas", "open_access", "backup", "backup_download", "backup_delete"}
        for name in self.OWNER - only_post - moves_on:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(self.url(name)).status_code, 200)

    def test_every_entry_is_within_reach(self):
        """Two taps at most, and every page leads back to where it was opened."""
        self.client.force_login(self.owner)
        overview = self.client.get(reverse("manage")).content.decode()
        found = set()
        for name in ("account", "storage", "household", "services", "data", "device"):
            url = reverse(f"manage_{name}")
            self.assertIn(f'href="{url}"', overview)
            page = self.client.get(url).content.decode().split("<main>")[1].split("<nav")[0]
            for link in re.findall(r'href="(/[^"#?]*)"', page):
                found.add(link)
                if link != reverse("export"):
                    answer = self.client.get(link).content.decode()
                    self.assertIn(f'href="{url}"', answer.split("<main>")[0], link)
        pages = ["account", "password_change", "areas", "survey", "number_labels", "household_edit"]
        pages += ["ai", "share_settings", "access_keys", "backups", "import", "export"]
        self.assertLessEqual({reverse(name) for name in [*pages, "log", "phone_app"]}, found)
        self.assertEqual(reverse("invite") in found, not Household.objects.get().open_access)
        history = self.client.get(reverse("history"))
        self.assertContains(history, reverse("review"))

    def test_version_of_a_release(self):
        self.client.force_login(self.member)
        page = reverse("manage")
        self.assertNotContains(self.client.get(page), "Version")
        with override_settings(VERSION="1.2.3"):
            self.assertContains(self.client.get(page), "Version 1.2.3")

    def test_member_sees_no_owner_controls(self):
        self.client.force_login(self.member)
        self.assertNotContains(self.client.get(reverse("manage")), reverse("manage_data"))
        response = self.client.get(reverse("manage_household"))
        self.assertContains(response, "Olli")
        self.assertNotContains(response, reverse("invite"))
        self.assertNotContains(response, reverse("member", args=[self.owner.pk]))
        self.assertNotContains(response, "owner@example.com")


@override_settings(SETUP="browser")
class OpenAccessTest(AccessTest):
    """The same pages in a household that does without a login."""

    def setUp(self):
        super().setUp()
        Household.objects.update(open_access=True)

    def refused(self, response, url):
        self.assertRedirects(
            response, f"{reverse('login')}?next={url}", fetch_redirect_response=False
        )

    def test_nothing_without_login(self):
        """Here: nothing but the stock."""
        for name in self.PERSONAL | self.OWNER:
            for method in ("get", "post"):
                with self.subTest(name=name, method=method):
                    url = self.url(name)
                    self.refused(getattr(self.client, method)(url), url)
        for name in self.EVERYONE - {"logout"}:
            with self.subTest(name=name):
                response = self.client.get(self.url(name))
                self.assertNotIn(reverse("login"), response.headers.get("Location", ""))
                self.assertIn(response.status_code, (200, 302, 404, 405))

    def test_guests_see_no_administration(self):
        response = self.client.get(reverse("manage"))
        for name in ("account", "household", "services", "data"):
            self.assertNotContains(response, f'href="{reverse(f"manage_{name}")}"')

    def test_guests_can_choose_the_usual_packaging(self):
        self.assertContains(self.client.get(reverse("manage_device")), 'data-memory="usual-unit"')

    def test_guests_see_no_people(self):
        response = self.client.get(reverse("manage"))
        self.assertContains(response, reverse("login"))
        for text in ("Olli", "Mika", "@example.com", reverse("backups"), reverse("manage_account")):
            self.assertNotContains(response, text)
        self.assertContains(self.client.get(reverse("login")), "To the stock without a login")

    def test_member_sees_no_owner_controls(self):
        """Here: nor any people, but still their own account."""
        self.client.force_login(self.member)
        page = self.client.get(reverse("manage"))
        self.assertContains(page, reverse("manage_account"))
        self.assertContains(self.client.get(reverse("manage_account")), reverse("account"))
        self.assertRedirects(self.client.get(reverse("manage_household")), reverse("manage"))
        for text in ("Olli", reverse("manage_household"), reverse("manage_data")):
            self.assertNotContains(page, text)

    def test_owner_sees_no_people_either(self):
        self.client.force_login(self.owner)
        people = (reverse("invite"), "Olli", "Mika", "(you)", "owner@example.com")
        overview = self.client.get(reverse("manage"))
        self.assertContains(overview, reverse("manage_data"))
        page = self.client.get(reverse("manage_household"))
        for text in people:
            self.assertNotContains(overview, text)
            self.assertNotContains(page, text)
        account = self.client.get(reverse("manage_account"))
        self.assertContains(account, "Account of the owner")
        for name in ("account", "password_change", "logout"):
            self.assertContains(account, reverse(name))
        Household.objects.update(open_access=False)
        page = self.client.get(reverse("manage_household"))
        for text in people[:-1]:
            self.assertContains(page, text)

    def test_guests_can_store_and_take(self):
        data = {"name": "Peas", "quantity": "2", "unit": "bag", "area": self.area.pk}
        added = self.client.post(reverse("api_add"), data, content_type="application/json").json()
        data = {"id": added["id"], "quantity": 1}
        taken = self.client.post(reverse("api_take"), data, content_type="application/json").json()
        self.assertEqual(taken["left"], 1)
        self.assertIsNone(Item.objects.get().added_by)

    def test_never_where_strangers_may_come(self):
        home = reverse("home")
        self.assertEqual(self.client.get(home).status_code, 200)
        server = {"key": "", "limit": 5}
        for changed in ({"SETUP": "link"}, {"ASSISTANT_FROM_SERVER": server}):
            with self.subTest(changed), override_settings(**changed):
                self.refused(self.client.get(home), home)
                self.client.force_login(self.owner)
                self.assertEqual(self.client.get(reverse("open_access")).status_code, 404)
                self.assertNotContains(
                    self.client.get(reverse("manage_household")), reverse("open_access")
                )
                self.client.logout()
        self.refused(self.client.get(home, REMOTE_ADDR="8.8.8.8"), home)
        self.assertEqual(self.client.get(home, REMOTE_ADDR="192.168.1.7").status_code, 200)

    def test_switching_keeps_accounts(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("open_access")), "works without a login")
        for wanted in ("", "1"):
            self.client.post(reverse("open_access"), {"open": wanted})
            self.assertEqual(Household.objects.get().open_access, bool(wanted))
        self.assertEqual(User.objects.count(), 2)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("home"))


class SetupTest(TestCase):
    data = {
        "household_name": "Home",
        "name": "Olli",
        "email": "Owner@Example.com",
        "password": PASSWORD,
        "password_again": PASSWORD,
    }

    def test_creates_household_and_owner_once(self):
        url = reverse("setup", args=[setup_code()])
        self.assertRedirects(self.client.post(url, self.data), reverse("first_areas"))
        user = User.objects.get()
        self.assertEqual((user.email, user.role), ("owner@example.com", Role.OWNER))
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)
        again = self.client.post(url, self.data | {"email": "second@example.com"})
        self.assertEqual(again.status_code, 404)
        self.assertEqual(User.objects.count(), 1)

    def test_choice_to_do_without_a_login(self):
        url = reverse("setup", args=[setup_code()])
        data = self.data | {"open_access": "1"}
        self.assertNotContains(self.client.get(url), "open_access")
        self.client.post(url, data)
        self.assertFalse(Household.objects.get().open_access)
        self.client.logout()
        User.objects.all().delete()
        Household.objects.all().delete()
        with override_settings(SETUP="browser"):
            self.client.post(url, data)
            self.client.logout()
            self.assertEqual(self.client.get(reverse("home")).status_code, 200)

    def test_country_and_language_are_independent(self):
        url = reverse("setup", args=[setup_code()])
        german = {"accept-language": "de"}
        self.assertContains(self.client.get(url, headers=german), '<option value="DE" selected>')
        self.client.post(reverse("choose_language"), {"language": "de", "next": url})
        self.client.post(url, self.data | {"country": "FR"})
        self.assertEqual(Household.objects.get().country, "FR")
        self.assertEqual(User.objects.get().language, "de")

    def test_first_storage_places_and_ai(self):
        self.client.post(reverse("setup", args=[setup_code()]), self.data)
        self.assertFalse(Area.objects.exists())
        page = reverse("first_areas")
        self.assertContains(self.client.get(page), 'value="kuehlschrank"')
        chosen = {"area": ["regal", "schrank", "nonsense"]}
        self.assertRedirects(self.client.post(page, chosen), reverse("first_ai"))
        areas = [(area.name, area.kind, area.icon) for area in Area.objects.all()]
        expected = [("Freezer", "freezer", "schrank"), ("Pantry", "pantry", "regal")]
        self.assertEqual(areas, expected)
        self.client.post(page, {"area": ["treppe"]})  # only once
        self.assertEqual(Area.objects.count(), 2)
        self.assertRedirects(self.client.post(reverse("first_ai")), reverse("survey"))
        self.assertRedirects(self.client.post(reverse("survey"), {"on": "1"}), reverse("home"))
        self.assertTrue(Household.objects.get().survey)
        self.assertRedirects(self.client.get(page), reverse("home"))  # the setup is over

    def test_without_a_freezer_nothing_is_asked(self):
        self.client.post(reverse("setup", args=[setup_code()]), self.data)
        self.client.post(reverse("first_areas"), {"area": ["regal"]})
        response = self.client.post(reverse("first_ai"), follow=True)
        self.assertEqual(response.redirect_chain[-1][0], reverse("home"))

    def test_storage_places_can_wait(self):
        self.client.post(reverse("setup", args=[setup_code()]), self.data)
        self.assertRedirects(self.client.post(reverse("first_areas")), reverse("first_ai"))
        self.client.post(reverse("first_ai"))
        self.assertContains(self.client.get(reverse("home")), reverse("first_areas"))

    def test_needs_the_right_code(self):
        response = self.client.post(reverse("setup", args=["0" * 32]), self.data)
        self.assertEqual(response.status_code, 404)
        self.assertFalse(User.objects.exists())

    def test_login_page_does_not_show_the_code(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, "setup_link")
        self.assertNotContains(response, setup_code())

    def test_in_browser_only_where_it_is_switched_on(self):
        url = reverse("setup_in_browser")
        self.assertEqual(self.client.post(url, self.data).status_code, 404)
        self.assertFalse(User.objects.exists())
        with override_settings(SETUP="browser"):
            self.assertRedirects(self.client.get(reverse("login")), url)
            self.assertRedirects(self.client.post(url, self.data), reverse("first_areas"))
            self.client.logout()
            again = self.client.post(url, self.data | {"email": "second@example.com"})
            self.assertEqual(again.status_code, 404)
        self.assertEqual(User.objects.get().role, Role.OWNER)


class MemberManagementTest(HouseholdTestCase):
    def setUp(self):
        self.client.force_login(self.owner)

    def test_last_owner_stays(self):
        url = reverse("member", args=[self.owner.pk])
        response = self.client.post(url, {"role": "member"})
        self.assertContains(response, "at least one owner")
        self.client.post(reverse("member_remove", args=[self.owner.pk]))
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.is_owner)

    def test_owner_can_hand_over(self):
        self.client.post(reverse("member", args=[self.member.pk]), {"role": "owner"})
        self.client.post(reverse("member", args=[self.owner.pk]), {"role": "member"})
        self.assertEqual(User.objects.get(role=Role.OWNER), self.member)
        self.assertEqual(self.client.get(reverse("invite")).status_code, 403)

    def test_former_owners_invitations_end(self):
        self.member.change_role(Role.OWNER)
        Invitation.issue(self.owner, Role.OWNER)
        self.owner.change_role(Role.MEMBER)
        self.assertFalse(Invitation.objects.exists())

    def test_removed_member_is_signed_out(self):
        phone = self.client_class()
        phone.force_login(self.member)
        self.assertEqual(phone.get(reverse("home")).status_code, 200)
        self.client.post(reverse("member_remove", args=[self.member.pk]))
        self.assertEqual(phone.get(reverse("home")).status_code, 302)

    def test_unknown_role_is_refused(self):
        self.client.post(reverse("member", args=[self.member.pk]), {"role": "admin"})
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, Role.MEMBER)

    def test_reset_link_only_for_members(self):
        other = User.objects.create_user("other@example.com", "Ona", PASSWORD, Role.OWNER)
        response = self.client.post(reverse("member_reset_link", args=[other.pk]))
        self.assertEqual(response.status_code, 404)

    def test_reset_link_works_once(self):
        response = self.client.post(reverse("member_reset_link", args=[self.member.pk]))
        link = response.context["link"].removeprefix("http://localhost:8000")
        phone = self.client_class()
        form_url = phone.get(link).url
        new = {"new_password1": "a brand new secret", "new_password2": "a brand new secret"}
        self.assertRedirects(phone.post(form_url, new), reverse("login"))
        self.member.refresh_from_db()
        self.assertTrue(self.member.check_password("a brand new secret"))
        self.assertContains(self.client_class().get(link), "no longer valid")

    def test_reset_link_of_one_person_does_not_fit_another(self):
        token = default_token_generator.make_token(self.member)
        uid = urlsafe_base64_encode(force_bytes(self.owner.pk))
        response = self.client_class().get(reverse("password_reset_confirm", args=[uid, token]))
        self.assertContains(response, "no longer valid")


class AccountTest(HouseholdTestCase):
    def setUp(self):
        self.client.force_login(self.member)

    def test_role_cannot_be_smuggled_in(self):
        data = {"name": "Mika", "email": "member@example.com", "role": "owner", "id": "1"}
        self.assertRedirects(self.client.post(reverse("account"), data), reverse("manage_account"))
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, Role.MEMBER)

    def test_own_language_wins_over_the_device(self):
        data = {"name": "Mika", "email": "member@example.com", "language": "fr"}
        german = {"accept-language": "de"}
        response = self.client.post(reverse("account"), data, headers=german, follow=True)
        self.assertContains(response, "Enregistré.")
        self.assertContains(response, '<html lang="fr"')
        self.client.post(reverse("account"), data | {"language": ""})
        self.assertContains(self.client.get(reverse("manage_account"), headers=german), "Abmelden")

    def test_unknown_language_is_refused(self):
        data = {"name": "Mika", "email": "member@example.com", "language": "xx"}
        self.assertEqual(self.client.post(reverse("account"), data).status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual(self.member.language, "")

    def test_new_email_needs_the_password(self):
        data = {"name": "Mika", "email": "new@example.com"}
        self.client.post(reverse("account"), data)
        self.member.refresh_from_db()
        self.assertEqual(self.member.email, "member@example.com")
        self.client.post(reverse("account"), data | {"current_password": PASSWORD})
        self.member.refresh_from_db()
        self.assertEqual(self.member.email, "new@example.com")

    def test_email_is_unique_whatever_the_case(self):
        data = {"name": "M", "email": "OWNER@example.com", "current_password": PASSWORD}
        response = self.client.post(reverse("account"), data)
        self.assertContains(response, "already in use")

    def test_delete_own_account(self):
        url = reverse("account_delete")
        self.assertContains(self.client.post(url, {"password": "wrong"}), "wrong")
        self.assertRedirects(self.client.post(url, {"password": PASSWORD}), reverse("login"))
        self.assertFalse(User.objects.filter(pk=self.member.pk).exists())
        self.client.force_login(self.owner)
        self.assertContains(self.client.post(url, {"password": PASSWORD}), "only owner")
        self.assertTrue(User.objects.filter(pk=self.owner.pk).exists())

    def test_password_change_signs_out_other_devices(self):
        phone = self.client_class()
        phone.force_login(self.member)
        new = "a brand new secret"
        data = {"old_password": PASSWORD, "new_password1": new, "new_password2": new}
        response = self.client.post(reverse("password_change"), data)
        self.assertRedirects(response, reverse("manage_account"))
        self.assertEqual(phone.get(reverse("home")).status_code, 302)
