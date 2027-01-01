import json
import re

from django.urls import reverse

from household.models import Household

from .test_permissions import HouseholdTestCase


class PhoneAppTest(HouseholdTestCase):
    def test_manifest(self):
        response = self.client.get(reverse("manifest"), headers={"accept-language": "de"})
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        data = response.json()
        self.assertEqual((data["start_url"], data["display"]), ("/", "standalone"))
        self.assertIn({"name": "Einkaufsliste", "url": "/shopping/"}, data["shortcuts"])

    def test_worker(self):
        response = self.client.get(reverse("worker"))
        self.assertEqual(response["Content-Type"], "text/javascript")
        settings = json.loads(re.search(r"^const OWN = (.*);$", response.content.decode(), re.M)[1])
        self.assertEqual(settings["pages"], ["/", "/shopping/"])

    def test_only_for_those_who_may_see_the_lists(self):
        mark = f'data-worker="{reverse("worker")}"'
        self.assertNotContains(self.client.get(reverse("login")), mark)
        self.client.force_login(self.member)
        for name in ("home", "shopping", "offline"):
            self.assertContains(self.client.get(reverse(name)), mark)

    def test_also_without_a_login_at_home(self):
        Household.objects.update(open_access=True)
        with self.settings(SETUP="browser"):
            self.assertContains(self.client.get(reverse("offline")), "data-worker")

    def test_colors_are_known_before_the_page_appears(self):
        self.client.force_login(self.member)
        page = self.client.get(reverse("manage_device")).content.decode()
        self.assertIn('<select id="theme" data-memory="theme">', page)
        script = re.search(r"<script src=[^>]*household/theme[^>]*>", page)
        self.assertNotIn("defer", script[0])
        self.assertLess(script.start(), page.index("<body>"))
