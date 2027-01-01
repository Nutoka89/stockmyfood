from django.urls import reverse

from stock.models import Item, Withdrawal

from .base import StockTestCase


class HistoryTest(StockTestCase):
    page = "/history/"

    def test_put_back_from_the_page(self):
        self.assertContains(self.client.get(self.page), "Nothing has been taken out yet")
        item = self.add(name="Peas", quantity="3")
        self.call("take", id=item.pk, quantity="2")
        self.assertContains(self.client.get(self.page), "2 bags Peas")
        data = {"withdrawal": Withdrawal.objects.get().pk}
        self.assertContains(self.client.post(self.page, data, follow=True), "Peas is back in stock")
        self.assertEqual(Item.objects.get().quantity, 3)
        answer = self.client.post(self.page, data, follow=True)
        self.assertContains(answer, "already been put back")
        self.assertEqual(Item.objects.get().quantity, 3)

    def test_nonsense(self):
        for data in ({}, {"withdrawal": "x"}):
            with self.subTest(data):
                self.assertEqual(self.client.post(self.page, data).status_code, 302)


class MoreTest(StockTestCase):
    def test_what_is_missing_is_counted(self):
        page = reverse("more")
        self.assertNotContains(self.client.get(page), "badge")
        self.add(code="4001234567890", quantity="1", minimum="3")
        self.assertContains(self.client.get(page), '<b class="badge">1</b>')


class WasteTest(StockTestCase):
    def take(self, name, quantity="1", **data):
        item = self.add(name=name, quantity="5", **data)
        return self.call("take", id=item.pk, quantity=quantity)["withdrawal"]

    def test_noted_and_taken_back(self):
        number = self.take("Peas")
        self.call("waste", withdrawal=number, wasted=True)
        self.assertTrue(Withdrawal.objects.get().wasted)
        self.assertEqual(Item.objects.get().quantity, 4)
        self.assertContains(self.client.get("/history/"), "· thrown away")
        self.client.post("/history/", {"wasted": number})
        self.assertFalse(Withdrawal.objects.get().wasted)
        self.client.post("/history/", {"wasted": number, "on": "1"})
        self.assertTrue(Withdrawal.objects.get().wasted)
        self.call("undo", withdrawal=number)
        self.call("waste", 409, withdrawal=number, wasted=True)
        self.assertEqual(self.client.post("/history/", {"wasted": "x"}).status_code, 302)

    def test_review(self):
        self.take("Bread", "2")
        self.assertNotContains(self.client.get(reverse("review")), "Thrown away")
        self.call("waste", withdrawal=self.take("Salad", "3"), wasted=True)
        self.call("waste", withdrawal=self.take("Bread"), wasted=True)
        context = self.client.get(reverse("review")).context
        self.assertEqual((context["times"], context["products"], context["wasted"]), (3, 2, 2))
        self.assertEqual([entry["name"] for entry in context["top"]], ["Bread"])
        self.assertEqual(context["top"][0]["amounts"], [(2, "bag")])
        self.assertEqual([entry["name"] for entry in context["thrown"]], ["Bread", "Salad"])
