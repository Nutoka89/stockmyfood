import json
import re
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from household.models import User
from stock.models import Area, Item

from .base import StockTestCase


class TutorialTest(StockTestCase):
    def practice(self):
        page = self.client.get(reverse("tutorial")).content.decode()
        return json.loads(re.search(r'<script id="practice"[^>]*>(.*?)</script>', page)[1])

    def test_looks_like_the_real_answers(self):
        self.add(shelf="Drawer 1")
        practice, real = self.practice(), self.state()
        self.assertEqual(practice["state"].keys(), real.keys())
        for part in ("items", "areas", "shelves"):
            self.assertEqual(practice["state"][part][0].keys(), real[part][0].keys(), part)
        self.assertEqual(practice["state"]["units"], real["units"])

    def test_leaves_the_stock_alone(self):
        self.add()
        self.practice()
        self.assertEqual((Item.objects.count(), Area.objects.count()), (1, 2))
        self.assertNotIn("Peas", [item["name"] for item in self.practice()["state"]["items"]])

    def test_offered_to_new_people_only(self):
        self.assertContains(self.client.get(reverse("home")), "tutorial-offer")
        User.objects.update(created_at=timezone.now() - timedelta(days=15))
        self.assertNotContains(self.client.get(reverse("home")), "tutorial-offer")
        self.assertContains(self.client.get(reverse("manage")), reverse("tutorial"))
