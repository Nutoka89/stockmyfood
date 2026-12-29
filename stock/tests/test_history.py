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
