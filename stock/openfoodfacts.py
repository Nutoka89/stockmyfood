"""Look up barcodes at Open Food Facts. Only the barcode leaves the house, and only once.

Adding products there is a matter of its own and off at first, see sharing.py.
"""

import base64
import json
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from .images import JPEG_START
from .models import Lookup

PRODUCT = "/api/v2/product/{code}.json?lc={language}&fields={fields}"
VERSION = "0.1"
USER_AGENT = f"StockMyFood/{VERSION} (self-hosted food inventory)"
ASK_AGAIN_AFTER = timedelta(days=7)
MAX_JSON = 2 * 1024 * 1024
MAX_IMAGE = 3 * 1024 * 1024
SMALL_WORDS = {"MIT", "UND", "IN", "AUS", "VOM", "DER", "DIE", "DAS", "AND", "WITH", "OF"}


class LookupFailed(Exception):
    """No answer. Unlike "not found", asking again soon may help."""


def domain():
    """Their test server has products and accounts of its own."""
    return "openfoodfacts.net" if settings.FOOD_FACTS_TEST else "openfoodfacts.org"


def address(path):
    return f"https://world.{domain()}{path}"


def is_allowed(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and (host == domain() or host.endswith(f".{domain()}"))


class StayOnSite(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        if not is_allowed(new_url):
            raise urllib.error.URLError("redirect to another site")
        return super().redirect_request(request, file, code, message, headers, new_url)


def fetch(url, limit, body=None, content_type="", timeout=8):
    if not is_allowed(url):
        raise ValueError("not an Open Food Facts address")
    headers = {"User-Agent": USER_AGENT}
    if body is not None:
        headers["Content-Type"] = content_type
    if settings.FOOD_FACTS_TEST:  # open to everyone, this only keeps search engines out
        headers["Authorization"] = "Basic " + base64.b64encode(b"off:off").decode()
    request = urllib.request.Request(url, body, headers)  # noqa: S310
    with urllib.request.build_opener(StayOnSite).open(request, timeout=timeout) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("answer too large")
    return body


def post(path, fields, photo_field="", photo=b""):
    """Send a form, with a JPEG if there is one, and return their JSON."""
    if photo:
        boundary = secrets.token_hex(16)
        parts = [
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
            for name, value in fields.items()
        ]
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{photo_field}"; '
            'filename="photo.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'
        )
        body = "".join(parts).encode() + photo + f"\r\n--{boundary}--\r\n".encode()
        content_type = f"multipart/form-data; boundary={boundary}"
    else:
        body = urllib.parse.urlencode(fields).encode()
        content_type = "application/x-www-form-urlencoded"
    answer = json.loads(fetch(address(path), MAX_JSON, body, content_type, timeout=30))
    if not isinstance(answer, dict):
        raise ValueError("unexpected answer")
    return answer


def is_product_code(code):
    """EAN-8, EAN-13 or ITF-14. Shops assign 13 digits starting with 2 themselves."""
    return bool(re.fullmatch(r"[0-9]{8}|[0-9]{13,14}", code)) and not (
        len(code) == 13 and code.startswith("2")
    )


def tidy_name(name):
    """Fix names in all capitals or all lower case and drop a pointless "1 pcs"."""
    name = " ".join(name.split())
    name = re.sub(r"(?i),?\s*\b1\s*(?:pcs?|pieces?)\b\.?", "", name).strip(" ,") or name
    if name.isupper() and len(name) > 4:
        return " ".join(
            word.capitalize() if len(word) > 3 else word.lower() if word in SMALL_WORDS else word
            for word in name.split()
        )
    return name[:1].upper() + name[1:] if name.islower() else name


def tidy_size(size):
    size = re.sub(r"\s*[e℮]$", "", size.strip())  # the estimated sign on EU packages
    return "" if re.fullmatch(r"(?i)1\s*(pcs?|pieces?|units?|stk|stück)?\.?", size) else size


def name_fields(languages):
    """Where a name may be, the best place first."""
    names = [f"product_name_{language}" for language in languages]
    return [*names, "product_name", *(f"generic_name_{language}" for language in languages)]


def full_name(product, languages):
    name = next(filter(None, map(product.get, name_fields(languages))), "")
    if not name:
        return ""
    name, size = tidy_name(str(name)), tidy_size(str(product.get("quantity") or ""))
    if size and size.lower() not in name.lower():
        name = f"{name}, {size}"
    return name[:120]


def save_image(code, url):
    """A missing picture never stands in the way of storing something."""
    try:
        body = fetch(url, MAX_IMAGE)
    except (OSError, ValueError):
        return ""
    if not body.startswith(JPEG_START):
        return ""
    settings.IMAGE_DIR.mkdir(exist_ok=True)
    (settings.IMAGE_DIR / f"{code}.jpg").write_bytes(body)
    return f"{code}.jpg"


def ask(code, languages):
    """What they know about a product, nothing if they do not know it."""
    fields = ",".join([*name_fields(languages), "brands", "quantity", "image_front_url"])
    path = PRODUCT.format(code=code, language=languages[0], fields=fields)
    try:
        answer = json.loads(fetch(address(path), MAX_JSON))
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise LookupFailed from error
        answer = {}
    except (OSError, ValueError) as error:
        raise LookupFailed from error
    product = answer.get("product") if isinstance(answer, dict) else None
    return product if isinstance(product, dict) else {}


def look_up(code, languages):
    """Return the stored or fresh answer, with the name in the first of the languages it has.

    Raises LookupFailed when there is none.
    """
    known = Lookup.objects.filter(code=code).first()
    if known and (known.found or known.fetched_at > timezone.now() - ASK_AGAIN_AFTER):
        return known
    product = ask(code, languages)
    name = full_name(product, languages)
    values = {"found": bool(name), "name": name, "brand": "", "image": ""}
    if name:
        values["brand"] = str(product.get("brands") or "").split(",")[0].strip()[:80]
        values["image"] = save_image(code, str(product.get("image_front_url") or ""))
    return Lookup.objects.update_or_create(code=code, defaults=values)[0]
