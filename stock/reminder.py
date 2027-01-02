"""The email about food that should be used up. Everyone switches it on for themselves.

Daily it names each product once, as soon as it is due. Weekly it lists everything that is due.
"""

import logging
import threading
import time
from datetime import timedelta

from django.db import connection
from django.utils import timezone, translation
from django.utils.crypto import salted_hmac
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from household import mail
from household.models import DAILY, User
from log import record

from .models import Item
from .templatetags.amounts import amount

logger = logging.getLogger(__name__)

MOST = 20  # entries in one email
DAYS = 7  # before the date, in the daily email
FROZEN_DAYS = 30  # before the date of something frozen, as in list.js
GIVE_UP = 3  # days
AGAIN = 60 * 60  # seconds after a failure
MONTH = 30.44
failed = {}  # number of the person: when it failed last


def start_minute():
    """Between 6 and 10 in the morning, always the same here, but not everywhere at once."""
    digest = salted_hmac("stock.reminder", "start", algorithm="sha256").digest()
    return 6 * 60 + int.from_bytes(digest[:4]) % (4 * 60)


def due(today, daily=False):
    """What runs out before the next email, then what has been frozen for too long."""
    found = []
    items = Item.objects.in_stock().select_related("area", "shelf").order_by("stored_on", "pk")
    for item in items:
        if item.use_by:
            days = FROZEN_DAYS if item.area.is_freezer else max(item.area.soon, 7)
            days = DAYS if daily else days
            if (item.use_by - today).days <= days:
                found.append((0, item.use_by, item))
        elif item.area.is_freezer and item.age != Item.Age.UNKNOWN:
            months = ((today - item.stored_on).days - (91 if item.age_open else 0)) / MONTH
            if months > item.area.soon:
                found.append((1, item.stored_on, item))
    return [item for *_order, item in sorted(found, key=lambda entry: entry[:2])]


def use_until(item):
    """The last good day: the date on the package, for frozen food the end of its time there."""
    if item.use_by:
        return item.use_by
    if not item.area.is_freezer or item.age == Item.Age.UNKNOWN:
        return None
    days = int(item.area.soon * MONTH) + (91 if item.age_open else 0)
    return item.stored_on + timedelta(days=days)


def when(item, today):
    if not item.use_by:
        n = item.area.soon
        return ngettext("frozen for over %(n)s month", "frozen for over %(n)s months", n) % {"n": n}
    day = date_format(item.use_by, "SHORT_DATE_FORMAT")
    if item.use_by < today:
        return _("past its date since %(date)s") % {"date": day}
    return _("best before %(date)s") % {"date": day}


def entry(item, today):
    return {
        "name": item.name,
        "amount": amount(item.quantity, item.unit),
        "place": ", ".join(filter(None, [item.area.name, item.shelf and item.shelf.name])),
        "date": item.use_by.isoformat() if item.use_by else "",
        "when": when(item, today),
    }


def key(item):
    """The same product with the same date is one thing, in several packs or after moving."""
    frozen = "" if item.use_by else f"frozen {item.stored_on}"
    return f"{item.name.casefold()}|{item.use_by or frozen}"


def is_waiting(person, today):
    """Whether the day of this week has come and nothing was sent for it yet."""
    if person.reminder == DAILY:
        return not person.reminder_done or person.reminder_done < today
    days = (today.weekday() - person.reminder) % 7
    day = today - timedelta(days=days)
    return days < GIVE_UP and (not person.reminder_done or person.reminder_done < day)


def send_all(now):
    if not mail.is_available() or now.hour * 60 + now.minute < start_minute():
        return
    today = now.date()
    for person in User.objects.filter(reminder__isnull=False):
        if not is_waiting(person, today):
            continue
        if person.pk in failed and time.monotonic() - failed[person.pk] < AGAIN:
            continue
        items = due(today, person.reminder == DAILY)
        keys = sorted({key(item) for item in due(today, daily=True)})
        if person.reminder == DAILY:
            items = [item for item in items if key(item) not in person.reminder_named]
        if items:
            with translation.override(person.language_of_reminder):
                entries = [entry(item, today) for item in items[:MOST]]
            if not mail.send_reminder(person, entries, max(0, len(items) - MOST)):
                if person.pk not in failed:
                    record.system("reminder_failed", name=person.name)
                failed[person.pk] = time.monotonic()
                continue
            record.system("reminder_sent", name=person.name)
        failed.pop(person.pk, None)
        User.objects.filter(pk=person.pk).update(reminder_done=today, reminder_named=keys)


def run():
    while True:
        try:
            send_all(timezone.localtime())
        except Exception:
            logger.exception("Reminder failed")
        finally:
            connection.close()
        time.sleep(15 * 60)


def start():
    """A thread of the server like the daily backup."""
    threading.Thread(target=run, name="reminder", daemon=True).start()
