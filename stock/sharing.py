"""Add products to Open Food Facts that are missing there.

Off until an owner turns it on. Even then nothing leaves the house by itself: someone looks at each
product and sends it. What they send is public from then on.

A confirmed product first becomes a Contribution. It is sent right away, and again later when Open
Food Facts does not answer. A review before sending would fit in between as another status.
"""

import logging
import re
import threading
import time
import urllib.error
from dataclasses import asdict, dataclass
from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext as _

from stockmyfood import private_file

from . import images, openfoodfacts
from .models import Contribution, Lookup, Product, Sharing
from .openfoodfacts import LookupFailed
from .services import StockError

Status = Contribution.Status
logger = logging.getLogger(__name__)
LOCK, SENDING = threading.Lock(), threading.Lock()
GIVE_UP_AFTER = timedelta(days=7)
SIZE = re.compile(r"[,\s]+(\d+(?:[.,]\d+)?\s?(?:kg|g|mg|l|ml|cl|dl))$", re.IGNORECASE)
OWN_PHOTO = re.compile(r"[0-9a-f]{64}\.jpg")
ALREADY_THERE = -3  # their number for a photo they have received before


class AccountRefused(StockError):
    pass


class NoAnswer(StockError):
    """Trying again later may help."""


class Unwanted(StockError):
    """Trying again does not help."""


@dataclass(frozen=True)
class Config:
    enabled: bool = False
    user: str = ""
    password: str = ""

    @property
    def account(self):
        """A hosting provider brings an account for all its households."""
        return settings.FOOD_FACTS_ACCOUNT or (self.user, self.password)

    @property
    def is_on(self):
        return self.enabled and all(self.account)


def path():
    return settings.DATA_DIR / "openfoodfacts.json"


def load():
    return Config(**private_file.read(path()))


def save(config):
    with LOCK:
        private_file.write(path(), asdict(config))


# Products


def missing():
    """What the household has named itself because Open Food Facts did not know it."""
    codes = Lookup.objects.filter(found=False, sharing=Sharing.OPEN).values("code")
    return Product.objects.filter(code__in=codes).order_by("name")


def count():
    return missing().count() if load().is_on else 0


def can_offer(code):
    return bool(code) and load().is_on and missing().filter(code=code).exists()


def mark(codes, state):
    Lookup.objects.filter(code__in=codes).update(sharing=state)


def own_photo(product):
    """Pictures named after a barcode come from Open Food Facts already."""
    return images.read_image(product.image) if OWN_PHOTO.fullmatch(product.image) else b""


def suggestion(product):
    """They keep the size apart from the name."""
    size = SIZE.search(product.name)
    return {
        "name": product.name[: size.start()] if size else product.name,
        "brand": product.brand,
        "size": size[1] if size else "",
    }


# Sending


def sign_in(user, password):
    """Raise AccountRefused when they do not know this account."""
    fields = {"user_id": user, "password": password, "body": "1"}
    if send("/cgi/auth.pl", fields).get("status") != 1:
        raise AccountRefused(_("Open Food Facts does not accept this user name and password."))


def send(path, fields, photo_field="", photo=b""):
    try:
        return openfoodfacts.post(path, fields, photo_field, photo)
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise AccountRefused(
                _("Open Food Facts does not accept this user name and password.")
            ) from error
        raise no_answer() from error
    except (OSError, ValueError) as error:
        raise no_answer() from error


def no_answer():
    return NoAnswer(_("Open Food Facts did not answer. Please try again later."), 502)


def confirm(person, product, with_photo, **details):
    """Put a product in the queue, exactly as it was shown."""
    contribution = Contribution.objects.create(
        code=product.code,
        image=product.image if with_photo else "",
        person_id=person.pk,
        **details,
    )
    mark([product.code], Sharing.DONE)
    return contribution


def deliver(contribution):
    """Return a message for the person. Afterwards the status says how it went."""
    with SENDING:
        contribution.refresh_from_db()
        if contribution.status != Status.READY:
            return ""
        try:
            message = send_details(contribution) + send_photo(contribution)
        except NoAnswer:
            if contribution.created_at > timezone.now() - GIVE_UP_AFTER:
                return _("Open Food Facts does not answer. The app tries again by itself.")
            return finish(contribution, Status.FAILED)
        except StockError as error:
            finish(contribution, Status.FAILED)
            return str(error)
        finish(contribution, Status.SENT)
        return message or _("Sent. Thank you for helping!")


def finish(contribution, status):
    image = contribution.image
    contribution.status, contribution.image = status, ""
    contribution.save()
    images.drop_unused(image)
    if status == Status.FAILED and not contribution.details_sent:
        mark([contribution.code], Sharing.OPEN)
    return ""


def common_fields(contribution):
    user, password = load().account
    return {
        "user_id": user,
        "password": password,
        "code": contribution.code,
        "app_name": "StockMyFood",
        "app_version": openfoodfacts.VERSION,
        # Lets their moderators block one person instead of everyone who uses this account.
        "app_uuid": salted_hmac("stock.sharing", str(contribution.person_id)).hexdigest()[:32],
    }


def send_details(contribution):
    if contribution.details_sent:
        return ""
    language = contribution.language
    try:
        known = openfoodfacts.ask(contribution.code, [language])
    except LookupFailed as error:
        raise no_answer() from error
    if openfoodfacts.full_name(known, [language]):
        contribution.image = ""
        return _("Someone else has added it in the meantime, so nothing was sent.")
    details = {
        "lc": language,
        "lang": language,
        f"product_name_{language}": contribution.name,
        "brands": contribution.brand,
        "quantity": contribution.size,
    }
    fields = common_fields(contribution) | {key: value for key, value in details.items() if value}
    if send("/cgi/product_jqm2.pl", fields).get("status") != 1:
        raise Unwanted(_("Open Food Facts did not accept the product."), 502)
    contribution.details_sent = True
    contribution.save(update_fields=["details_sent"])
    return ""


def send_photo(contribution):
    photo = images.read_image(contribution.image)
    if not photo:
        return ""
    field = f"front_{contribution.language}"
    fields = common_fields(contribution) | {"imagefield": field}
    try:
        photo = images.without_metadata(photo)
    except ValueError:
        return _("The details have arrived, but Open Food Facts did not take the photo.")
    answer = send("/cgi/product_image_upload.pl", fields, f"imgupload_{field}", photo)
    if answer.get("status") != "status ok" and answer.get("imgid") != ALREADY_THERE:
        return _("The details have arrived, but Open Food Facts did not take the photo.")
    return ""


# The queue


def take_back_all():
    """Nothing is sent any more once sharing is off."""
    for contribution in Contribution.objects.filter(status=Status.READY):
        finish(contribution, Status.FAILED)


def deliver_waiting():
    if load().is_on:
        for contribution in Contribution.objects.filter(status=Status.READY):
            deliver(contribution)


def run():
    while True:
        time.sleep(15 * 60)
        try:
            deliver_waiting()
        except Exception:
            logger.exception("Sending to Open Food Facts failed")
        finally:
            connection.close()


def start():
    threading.Thread(target=run, name="sharing", daemon=True).start()
