from django.urls import reverse

from household.tests.test_permissions import HouseholdTestCase
from stock.models import Area, Item, Shelf


class StockTestCase(HouseholdTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.freezer = Area.objects.create(name="Freezer", kind="freezer", soon=9, position=0)
        cls.pantry = Area.objects.create(name="Pantry", kind="pantry", soon=30, position=1)
        cls.drawer = Shelf.objects.create(area=cls.freezer, name="Drawer 1")

    def setUp(self):
        self.client.force_login(self.member)

    def call(self, action, status=200, /, **data):
        response = self.client.post(reverse(f"api_{action}"), data, content_type="application/json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def add(self, status=200, /, **data):
        defaults = {"name": "Peas", "quantity": "3", "unit": "bag", "area": self.freezer.pk}
        result = self.call("add", status, **(defaults | data))
        return Item.objects.get(pk=result["id"]) if status == 200 else result["error"]

    def state(self):
        return self.client.get(reverse("api_state")).json()
