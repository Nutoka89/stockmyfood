from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from household.models import DAILY, User
from stock import reminder

from .base import StockTestCase

FRIDAY = date(2026, 5, 15)


def at(day, hour=12):
    return timezone.make_aware(datetime(day.year, day.month, day.day, hour))


@override_settings(EMAIL_HOST="mail.example.com", PUBLIC_URLS=["https://food.example.com"])
class ReminderTest(StockTestCase):
    def setUp(self):
        super().setUp()
        reminder.failed.clear()
        User.objects.filter(pk=self.member.pk).update(reminder=4)

    def store(self, name, days=None, area=None, **data):
        if days is not None:
            data["use_by"] = (FRIDAY + timedelta(days=days)).isoformat()
        return self.add(name=name, area=(area or self.pantry).pk, **data)

    def send(self, day=FRIDAY, hour=12):
        mail.outbox.clear()
        reminder.send_all(at(day, hour))
        return mail.outbox

    def test_once_a_week_on_the_chosen_day(self):
        self.store("Milk", 3)
        self.assertEqual(self.send(FRIDAY - timedelta(days=2)), [])
        self.assertEqual(self.send(hour=5), [])
        (message,) = self.send()
        self.assertEqual(message.to, ["member@example.com"])
        self.assertIn("3 bags Milk (Pantry): best before 05/18/2026", message.body)
        for days in (0, 1, 6):
            self.assertEqual(self.send(FRIDAY + timedelta(days=days)), [])
        self.assertEqual(len(self.send(FRIDAY + timedelta(days=7))), 1)

    def daily(self, after, hour=12):
        """The names in the email so many days after Friday."""
        found = self.send(FRIDAY + timedelta(days=after), hour)
        return [
            line.split(" (")[0][2:]
            for m in found
            for line in m.body.splitlines()
            if "- " in line[:2]
        ]

    def test_daily_names_everything_once_seven_days_before(self):
        User.objects.filter(pk=self.member.pk).update(reminder=DAILY)
        self.pantry.soon = 30
        self.pantry.save()
        self.store("Old", -2)
        milk = self.store("Milk", 8)
        self.store("Rice", 9)
        self.store("Frozen with a date", 10, self.freezer)
        self.assertEqual(self.daily(0, hour=5), [])
        self.assertEqual(self.daily(0), ["3 bags Old"])
        self.assertEqual(self.daily(0), [])
        self.assertEqual(self.daily(1), ["3 bags Milk"])
        self.store("Milk", 8)  # one more pack with the same date
        self.assertEqual(self.daily(3), ["3 bags Rice", "3 bags Frozen with a date"])
        self.assertEqual(self.daily(4), [])
        self.store("Yogurt", 6)  # was late when it was stored
        reminder.Item.objects.filter(pk=milk.pk).update(use_by=FRIDAY + timedelta(days=5))
        self.assertEqual(self.daily(5), ["3 bags Milk", "3 bags Yogurt"])

    def test_daily_after_a_failure_and_after_a_break(self):
        User.objects.filter(pk=self.member.pk).update(reminder=DAILY)
        self.store("Milk", 3)
        with patch("household.mail.EmailMessage.send", side_effect=ConnectionRefusedError):
            with self.assertLogs("household.mail", "ERROR"):
                self.send()
        reminder.failed.clear()
        self.assertEqual(self.daily(1), ["3 bags Milk"])
        with patch("household.models.timezone.localdate", return_value=FRIDAY + timedelta(days=2)):
            self.choose(self.member)
            self.choose(self.member, DAILY)
        self.assertEqual(self.daily(2), ["3 bags Milk"])

    def test_missed_days_are_made_up_for_but_not_for_long(self):
        self.store("Milk", 3)
        self.assertEqual(self.send(FRIDAY + timedelta(days=3)), [])
        self.assertEqual(len(self.send(FRIDAY + timedelta(days=2))), 1)

    def test_what_is_due(self):
        self.pantry.soon = 3
        self.pantry.save()
        self.store("Old", -2)
        self.store("Before the next email", 7)
        self.store("Later", 8)
        self.store("Without a date")
        self.store("Frozen with a date", 30, self.freezer)
        self.store("Frozen long", area=self.freezer, stored_on="2025-06-01")
        self.store("Frozen not so long", area=self.freezer, stored_on="2025-09-01")
        self.store("Frozen at some time", area=self.freezer, age="unknown")
        self.store("Eaten", -1)
        reminder.Item.objects.filter(name="Eaten").update(quantity=0)
        self.assertEqual(
            [item.name for item in reminder.due(FRIDAY)],
            ["Old", "Before the next email", "Frozen with a date", "Frozen long"],
        )
        body = self.send()[0].body
        self.assertIn("past its date since 05/13/2026", body)
        self.assertIn("frozen for over 9 months", body)

    def test_nothing_due_sends_nothing(self):
        self.store("Later", 300)
        self.assertEqual(self.send(), [])

    def test_long_lists_are_cut(self):
        for n in range(23):
            self.store(f"Thing {n}", 3)
        body = self.send()[0].body
        self.assertEqual(body.count("(Pantry)"), 20)
        self.assertIn("and 3 more", body)

    def test_tries_again_after_an_hour(self):
        self.store("Milk", 3)
        with patch("household.mail.EmailMessage.send", side_effect=ConnectionRefusedError) as send:
            with self.assertLogs("household.mail", "ERROR"):
                self.send()
                self.send()
            self.assertEqual(send.call_count, 1)
            reminder.failed[self.member.pk] -= reminder.AGAIN
        self.assertEqual(len(self.send()), 1)

    def test_language_of_the_person(self):
        User.objects.filter(pk=self.member.pk).update(language="de")
        self.store("Milch", 3)
        message = self.send()[0]
        self.assertEqual(message.subject, "Das sollte bald weg")
        self.assertIn("3 Beutel Milch (Pantry): haltbar bis 18.05.2026", message.body)

    def test_otherwise_language_of_the_device(self):
        self.store("Milch", 3)
        german = {"headers": {"accept-language": "de"}}
        with patch("household.models.timezone.localdate", return_value=FRIDAY):
            self.client.post(reverse("reminder"), {"reminder": 4}, **german)
        self.assertEqual(self.send()[0].subject, "Das sollte bald weg")

    def test_not_without_a_mail_server(self):
        self.store("Milk", 3)
        with override_settings(EMAIL_HOST=""):
            self.assertEqual(self.send(), [])
            self.assertEqual(self.client.get(reverse("reminder")).status_code, 404)
            self.assertNotContains(self.client.get(reverse("manage_account")), reverse("reminder"))

    def test_everyone_decides_for_themselves(self):
        self.assertContains(self.client.get(reverse("manage_account")), "Every Friday")
        self.client.post(reverse("reminder"), {"reminder": ""})
        self.member.refresh_from_db()
        self.assertIsNone(self.member.reminder)
        self.client.post(reverse("reminder"), {"reminder": "0"})
        self.member.refresh_from_db()
        self.assertEqual(self.member.reminder, 0)
        self.owner.refresh_from_db()
        self.assertIsNone(self.owner.reminder)

    def choose(self, who, day="", people=()):
        self.client.force_login(who)
        return self.client.post(reverse("reminder"), {"reminder": day, "people": list(people)})

    def test_owners_choose_who_else_gets_it(self):
        anna = User.objects.create_user("anna@example.com", "Anna", "x")
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("reminder")), "anna@example.com")
        self.choose(self.owner, 2, [anna.pk])
        for person, day in ((self.owner, 2), (anna, 2), (self.member, None)):
            person.refresh_from_db()
            self.assertEqual(person.reminder, day)
        self.choose(self.owner, "", [anna.pk, self.member.pk])
        for person, day in ((self.owner, None), (anna, 2), (self.member, DAILY)):
            person.refresh_from_db()
            self.assertEqual(person.reminder, day)

    def test_nobody_gets_it_against_their_will(self):
        link = reminder.mail.absolute_url("reminder_off", *reminder.mail.reminder_code(self.member))
        for switch_off in (lambda: self.choose(self.member), lambda: self.client.post(link)):
            self.choose(self.member, 4)
            switch_off()
            self.choose(self.owner, 2, [self.member.pk])
            page = self.client.get(reverse("reminder"))
            self.assertContains(page, "the only one who can switch it on again")
            self.member.refresh_from_db()
            self.assertIsNone(self.member.reminder)
        self.choose(self.member, 4)
        self.choose(self.owner, 2)  # taken off by an owner, so that can be undone
        self.choose(self.owner, 2, [self.member.pk])
        self.member.refresh_from_db()
        self.assertEqual(self.member.reminder, 2)

    def test_members_choose_only_for_themselves(self):
        self.client.force_login(self.member)
        self.assertNotContains(self.client.get(reverse("reminder")), "owner@example.com")
        self.choose(self.member, 4, [self.owner.pk])
        self.owner.refresh_from_db()
        self.assertIsNone(self.owner.reminder)

    def test_choosing_today_sends_today_but_an_earlier_day_waits(self):
        self.store("Milk", 3)
        for day, count in ((3, 0), (4, 1)):
            with patch("household.models.timezone.localdate", return_value=FRIDAY):
                self.client.post(reverse("reminder"), {"reminder": day})
            self.assertEqual(len(self.send()), count)

    def test_link_in_the_email(self):
        self.store("Milk", 3)
        link = self.send()[0].extra_headers["List-Unsubscribe"].strip("<>")
        path = link.removeprefix("https://food.example.com")
        stranger = self.client_class(enforce_csrf_checks=True)
        self.assertContains(stranger.get(path), "Switch off")
        self.member.refresh_from_db()
        self.assertEqual(self.member.reminder, 4)
        self.assertEqual(stranger.post(path[:-3] + "xx/").status_code, 404)
        stranger.post(path, {"List-Unsubscribe": "One-Click"})
        self.member.refresh_from_db()
        self.assertIsNone(self.member.reminder)
