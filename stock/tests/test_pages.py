import tempfile
from pathlib import Path

from django.test import override_settings
from django.urls import reverse

from stock.models import Area, Shelf

from .base import StockTestCase


class AreaTest(StockTestCase):
    def setUp(self):
        self.client.force_login(self.owner)

    def post(self, page, /, *args, **data):
        return self.client.post(reverse(page, args=args), data)

    def test_add_at_the_end(self):
        self.post("area_add", name="Fridge", kind="fridge", soon=3, color="teal")
        self.assertEqual([a.name for a in Area.objects.all()], ["Freezer", "Pantry", "Fridge"])

    def test_refused(self):
        for data in ({"name": "freezer"}, {"soon": 61}, {"soon": 0}, {"kind": "oven"}):
            with self.subTest(data):
                form = {"name": "New", "kind": "freezer", "soon": 9, "color": ""} | data
                self.assertEqual(self.post("area_add", **form).status_code, 200)
        self.assertEqual(Area.objects.count(), 2)

    def test_no_more_than_the_limit(self):
        for number in range(Area.MAX_COUNT):
            self.post("area_add", name=f"Place {number}", kind="fridge", soon=3)
        self.assertEqual(Area.objects.count(), Area.MAX_COUNT)

    def test_order(self):
        self.post("area_up", self.pantry.pk)
        order = [self.pantry, self.freezer]
        self.assertEqual(list(Area.objects.all()), order)
        self.assertEqual(list(self.client.get(reverse("areas")).context["areas"]), order)
        self.assertEqual([area["id"] for area in self.state()["areas"]], [a.pk for a in order])

    def test_delete_only_when_empty(self):
        item = self.add()
        self.post("area_delete", self.freezer.pk)
        self.assertTrue(Area.objects.filter(pk=self.freezer.pk).exists())
        self.call("take", id=item.pk, quantity=3)
        self.post("area_delete", self.freezer.pk)
        self.assertFalse(Area.objects.filter(pk=self.freezer.pk).exists())
        self.assertFalse(Shelf.objects.exists())


class ShelfTest(StockTestCase):
    def test_add_rename_delete(self):
        url = reverse("shelves", args=[self.freezer.pk])
        self.client.post(url, {"name": "Drawer 2"})
        shelf = Shelf.objects.get(name="Drawer 2")
        self.client.post(reverse("shelf_edit", args=[shelf.pk]), {"name": "Basket"})
        self.assertContains(self.client.get(url), "Basket")
        self.client.post(reverse("shelf_delete", args=[shelf.pk]))
        self.assertFalse(Shelf.objects.filter(pk=shelf.pk).exists())

    def test_refused(self):
        url = reverse("shelves", args=[self.freezer.pk])
        for name in ("", "drawer 1", "FACH-0001"):
            with self.subTest(name):
                self.assertEqual(self.client.post(url, {"name": name}).status_code, 200)
        self.assertEqual(Shelf.objects.count(), 1)

    def test_not_deleted_while_something_is_inside(self):
        self.add(shelf="Drawer 1")
        self.client.post(reverse("shelf_delete", args=[self.drawer.pk]))
        self.assertTrue(Shelf.objects.exists())

    def test_number_is_never_reused(self):
        number = self.drawer.pk
        self.drawer.delete()
        self.assertGreater(Shelf.objects.create(area=self.freezer, name="New").pk, number)


class ImageTest(StockTestCase):
    def test_only_known_names(self):
        with tempfile.TemporaryDirectory() as folder, override_settings(IMAGE_DIR=Path(folder)):
            Path(folder, "12345678.jpg").write_bytes(b"\xff\xd8\xff")
            Path(folder, "secret_key").write_text("x")
            self.assertEqual(self.client.get("/images/12345678.jpg").status_code, 200)
            for name in ("87654321.jpg", "secret_key", "..%2Fsecret_key", "x.jpg"):
                with self.subTest(name):
                    self.assertEqual(self.client.get(f"/images/{name}").status_code, 404)
