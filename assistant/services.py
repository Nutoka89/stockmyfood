"""What the app does with a language model: Claude, ChatGPT or one at home.

- Without one, at the daily limit or during a disruption everything else keeps working.
- Own photos are only sent after a deliberate tap.
- What someone typed in is never overwritten. Existing tags always stay.
"""

import logging
import re
import threading
import time
from calendar import monthrange
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date

from django.db import connection, transaction
from django.db.models import Case, F, Sum, Value, When
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from household.models import Household
from stock import backup
from stock.icons import clean_drawing
from stock.images import decode_jpeg, read_image
from stock.models import Asked, Favorite, Item, Product, Unit, is_own_label, plain
from stock.openfoodfacts import is_product_code
from stock.services import (
    StockError,
    get_item,
    read_area,
    read_code,
    read_tags,
    read_text,
)

from . import config, local, prompts
from .models import Usage
from .providers import PROVIDERS, cost

logger = logging.getLogger(__name__)

BATCH = 6
BATCH_LOCAL = 1  # small models mix up several pictures
NO_LIMIT = 1_000_000
FIELDS = ("brand", "category", "tags")

# Asking and counting


def used_today():
    return Usage.objects.filter(day=timezone.localdate()).aggregate(n=Sum("requests"))["n"] or 0


def status():
    """For the pages. A model at home has no daily limit."""
    current = config.load()
    limit = NO_LIMIT if current.is_local else current.limit
    left = 0
    if current.enabled:
        left = limit if current.is_local else max(0, limit - used_today())
    return {
        "enabled": current.enabled,
        "local": current.is_local,
        "name": current.name,
        "company": ""
        if not current.enabled or current.is_local
        else PROVIDERS[current.provider].company,
        "on_store": current.on_store,
        "limit": limit,
        "left": left,
        # A limit of 0 means that nobody wants it, so there is nothing to report.
        "used_up": current.enabled and limit > 0 and left == 0,
    }


def month():
    """Requests and cost of the current month, and the first day that was counted."""
    days = list(Usage.objects.filter(day__gte=timezone.localdate().replace(day=1)).order_by("day"))
    return {
        "requests": sum(day.requests for day in days),
        "cost": sum(cost(day.model, day.tokens_in, day.tokens_out) for day in days),
        "since": days[0].day if days else None,
    }


def require_model():
    current = config.load()
    if not current.enabled:
        raise StockError(_("No AI is set up yet."), 409)
    return current


def limit_reached(limit):
    text = _("The daily limit of %(limit)s requests has been reached.")
    return StockError(text % {"limit": limit}, 429)


def ask(parts, schema, **options):
    """One request. Returns {} when nothing usable came back."""
    current = require_model()
    if current.is_local:
        answer = local.ask(
            current.local_url,
            current.local_kind,
            current.local_model,
            current.local_vision,
            parts,
            schema,
            max_tokens=min(options["max_tokens"], 4000),
        )
        return answer.content or {}
    provider = PROVIDERS[current.provider]
    model = provider.model(current)
    row = {"day": timezone.localdate(), "model": model}
    with transaction.atomic():  # count first, so that parallel requests stay within the limit
        if used_today() >= current.limit:
            raise limit_reached(current.limit)
        Usage.objects.get_or_create(**row)
        Usage.objects.filter(**row).update(requests=F("requests") + 1)
    try:
        answer = provider.module.ask(provider.key(current), model, parts, schema, **options)
    except Exception:
        Usage.objects.filter(**row).update(requests=F("requests") - 1)
        raise
    Usage.objects.filter(**row).update(
        tokens_in=F("tokens_in") + answer.tokens_in, tokens_out=F("tokens_out") + answer.tokens_out
    )
    return answer.content or {}


# Reading answers


def is_household(category):
    return str(category).lower() in prompts.HOUSEHOLD


def brand_of(found):
    """The brand, but never the one of the freezer bag. Household goods may be called that."""
    brand = read_text(found, "brand", 80)
    wrapped = prompts.WRAPPERS.intersection(re.findall(r"\w+", brand.lower()))
    return "" if wrapped and not is_household(found.get("category")) else brand


def tags_of(found):
    tags = found.get("tags")
    return read_tags({"tags": ",".join(map(str, tags))}) if isinstance(tags, list) else ""


def details_of(found, categories):
    category = found.get("category")
    return {
        "brand": brand_of(found),
        "category": category if category in categories else "",
        "tags": tags_of(found),
        "unit": prompts.PACKAGES.get(found.get("unit"), ""),
    }


def by_frequency(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return sorted(counts, key=counts.get, reverse=True)[:40]


def used_tags():
    """Show the tags in use, otherwise "oven" and "baking oven" end up side by side."""
    listed = Item.objects.exclude(tags="").values_list("tags", flat=True)
    known = by_frequency(tag for tags in listed for tag in tags.split(", "))
    return "\n\nSchon benutzte Tags, nimm sie, wo sie passen: " + ", ".join(known) if known else ""


def known_categories():
    """Those in use first, then the suggestions."""
    stored = Item.objects.exclude(category="").values_list("category", flat=True)
    used = by_frequency(map(prompts.translated, stored))
    lower = {name.lower() for name in used}
    return used + [name for name in prompts.categories() if name.lower() not in lower]


# A photo of the product


def photo_to_look_at(data, name="photo"):
    current = require_model()
    if current.is_local and not current.local_vision:
        text = _("%(model)s cannot see pictures. An owner can choose another model.")
        raise StockError(text % {"model": current.local_model}, 409)
    try:
        return decode_jpeg(data.get(name))
    except ValueError:
        raise StockError(_("The photo could not be read.")) from None


def last_day(found):
    """The printed date as text. No day means the end of the month, no month that of the year."""
    if not isinstance(found, dict) or not found.get("text"):
        return ""
    try:
        day, month, year = (int(found.get(key) or 0) for key in ("day", "month", "year"))
        year += 2000 if 0 < year < 100 else 0
        # Numbers that are not in the copied text are guessed. No date is better than a wrong one.
        digits = re.sub(r"\D", "", str(found["text"]))
        if f"{year % 100:02}" not in digits or (day and str(day) not in digits):
            return ""
        month = month or 12
        day = day or monthrange(year, month)[1]
        read = date(year, month, day)
    except (TypeError, ValueError, OverflowError):  # also an impossible month
        return ""
    # Anything else has been misread.
    return read.isoformat() if abs(read.year - timezone.localdate().year) <= 20 else ""


def date_task(task):
    country = Household.objects.get().country
    return task.replace("{order}", prompts.DATE_ORDER.get(country, prompts.USUAL_ORDER))


def read_date(data):
    """The best-before date in a photo. It is only shown, the person still has to save it."""
    photo = photo_to_look_at(data)
    task = date_task(prompts.DATE)
    found = ask([photo, task], prompts.DATE_SCHEMA, max_tokens=4000, timeout=30, retries=1)
    return last_day(found)


def recognize(data):
    """The product in a photo, or nothing, and its best-before date if the photo shows it.

    The date may have a photo of its own. Both together are one request.
    """
    photos = [photo_to_look_at(data)]
    second = data.get("date_photo") and photo_to_look_at(data, "date_photo")
    is_local = config.load().is_local
    if second and not is_local:
        photos = ["Erstes Foto:", *photos, "Zweites Foto:", second]
    area = read_area(data)
    task = prompts.localized(prompts.PHOTO_OF[area.kind] + "\n" + prompts.PHOTO) + used_tags()
    if is_product_code(code := str(data.get("code") or "")):
        task += "\n\n" + prompts.BARCODE.format(code=code)
    task += "\n\n" + date_task(prompts.DATE_TOO)
    if len(photos) > 1:
        task += "\n\n" + prompts.TWO_PHOTOS
    found = ask([*photos, task], prompts.photo_schema(), max_tokens=4000, timeout=30, retries=1)
    day = last_day(found.get("best_before"))
    if second and is_local:  # small models mix up several pictures, and nobody counts requests
        try:
            day = read_date({"photo": data["date_photo"]}) or day
        except StockError as error:
            logger.warning("The second photo was not read: %s", error)
    return {"product": product_in(found), "date": day}


def product_in(found):
    name = read_text(found, "name", 100)
    if found.get("recognized") is not True or not name:
        return None
    details = details_of(found, prompts.categories())
    brand, size = details["brand"], read_text(found, "size", 18)

    def letters(text):
        return re.sub(r"[\W_]", "", text.lower())

    if brand and letters(brand) not in letters(name):
        name = f"{brand} {name}"[:100].strip()
    if size and size.lower() not in name.lower():
        name = f"{name}, {size}"
    return {"name": name, **details}


# Brand, category and tags of what is in stock


def product_key(item):
    return item.code if item.is_packaged else (item.name, item.image)


def batch_size():
    return BATCH_LOCAL if config.load().is_local else BATCH


def group(items):
    """The same product costs only one question."""
    groups = {}
    for item in items:
        groups.setdefault(product_key(item), []).append(item)
    return list(groups.values())


def gaps(item):
    """Homemade and loose things often have no brand, there it is no gap."""
    return [
        field
        for field in ("category", "brand", "tags")
        if not getattr(item, field) and (field != "brand" or item.is_packaged)
    ]


def with_gaps():
    return [item for item in Item.objects.in_stock().order_by("pk") if gaps(item)]


def ask_details(groups, own_photos, check=False):
    """Ask for brand, category and tags. Returns one answer for each group."""
    categories = known_categories()
    parts = []
    for number, (item, *_more) in enumerate(groups, 1):
        labels = {"name": "Name", "brand": "Marke", "category": "Kategorie", "tags": "Tags"}
        facts = [
            f"{label}: {getattr(item, key)}" for key, label in labels.items() if getattr(item, key)
        ]
        parts.append(f"Nummer {number}. " + ", ".join(facts))
        if own_photos or item.image == f"{item.code}.jpg":
            if picture := read_image(item.image):
                parts.append(picture)
    task = prompts.localized(prompts.DETAILS + (prompts.DETAILS_CHECK if check else ""))
    schema = prompts.details_schema(categories)
    answer = ask([*parts, task + used_tags()], schema, max_tokens=8000, timeout=55)
    products = answer.get("products")
    found = {p.get("number"): p for p in products or [] if isinstance(p, dict)}
    return [
        details_of(found.get(number, {}), categories) | {"answered": number in found}
        for number in range(1, len(groups) + 1)
    ]


@transaction.atomic
def fill_gaps(groups, answers):
    """Enter the answers where nothing is. Returns what was added to each product."""
    filled = []
    asked = Case(When(asked=Asked.DONE, then=Value(Asked.DONE)), default=Value(Asked.YES))
    for items, answer in zip(groups, answers, strict=True):
        added = {}
        for item in items:
            # The name counts too, in case the entry has changed in the meantime.
            same = Item.objects.filter(pk=item.pk, name=item.name)
            product = Product.objects.filter(code=item.code, name=item.name)
            code = item.code if item.is_packaged else ""
            favorite = Favorite.objects.filter(code=code, name=item.name)
            same.update(asked=asked)
            product.update(asked=asked)
            for field in FIELDS:
                value = {field: answer[field]}
                if answer[field] and same.filter(**{field: ""}).update(**value):
                    added |= value
                    product.filter(**{field: ""}).update(**value)
                    favorite.filter(**{field: ""}).update(**value)
        if added:
            filled.append({"name": items[0].name, **added})
    return filled


def copy_before_changes():
    """One a day, before the AI works through the stock."""
    today = timezone.localdate()
    if not any(b.kind == "before-ai" and b.created.date() == today for b in backup.saved()):
        try:
            backup.make("before-ai")
        except backup.BackupFailed as error:
            message = _("The backup could not be saved, so nothing was changed. Is the disk full?")
            raise StockError(message, 500) from error


def require_request_left():
    current = require_model()
    if not current.is_local and used_today() >= current.limit:
        raise limit_reached(current.limit)


def fill(data):
    """Go through the stock in small steps. Only "again" repeats what the AI did not find."""
    require_model()
    if data.get("again"):
        again = [item.pk for item in with_gaps() if item.asked == Asked.YES]
        Item.objects.filter(pk__in=again).update(asked=Asked.NO)
    groups = group(item for item in with_gaps() if item.asked == Asked.NO)
    batch = groups[: batch_size()]
    filled = []
    if batch:
        require_request_left()
        copy_before_changes()
        filled = fill_gaps(batch, ask_details(batch, own_photos=True))
    return {"filled": filled, "checked": len(batch), "open": len(groups) - len(batch)}


def fill_done(data):
    """The gap is fine. For a barcode this counts for all its entries."""
    item = get_item(data)
    Item.objects.filter(pk=item.pk).update(asked=Asked.DONE)
    if item.is_packaged:
        Item.objects.filter(code=item.code).update(asked=Asked.DONE)
        Product.objects.filter(code=item.code).update(asked=Asked.DONE)
    return item


# Right after a scan

SUGGESTIONS = {}  # (code, name): (time, Future)
SUGGESTIONS_LOCK = threading.Lock()


def suggestion(item):
    """Ask once per product, even if it is saved while the AI is still thinking.

    None means that the limit is almost used up. A third of it stays for photos made by hand.
    """
    key = item.code, item.name
    with SUGGESTIONS_LOCK:
        for old in [k for k, (since, _f) in SUGGESTIONS.items() if time.time() - since > 600]:
            del SUGGESTIONS[old]
        first = key not in SUGGESTIONS
        _since, future = SUGGESTIONS.setdefault(key, (time.time(), Future()))
    if not first:
        return future.result(timeout=local.TIMEOUT + 20)
    result = None
    try:
        today = status()
        if today["left"] > today["limit"] // 3:
            result = ask_details([[item]], own_photos=False)[0]
        future.set_result(result)
    except Exception as error:
        future.set_exception(error)
        raise
    finally:
        if result is None:  # try again next time
            with SUGGESTIONS_LOCK:
                SUGGESTIONS.pop(key, None)
    return result


def suggest(data):
    """For the open form. Nothing is saved here."""
    require_model()
    code = read_code(data)
    if is_own_label(code):
        raise StockError(_("This code cannot be read."))
    texts = {field: read_text(data, field, 120) for field in ("name", *FIELDS)}
    return suggestion(Item(code=code, image=f"{code}.jpg", **texts))


WORKER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="assistant")


def fill_later(item):
    """Add what is still missing after saving, without anyone waiting for it."""
    current = config.load()
    wanted = current.enabled and current.on_store
    if wanted and item.is_packaged and item.asked == Asked.NO and gaps(item):
        WORKER.submit(fill_in_background, item.pk, translation.get_language())


def fill_in_background(pk, language):
    try:
        with translation.override(language):
            item = Item.objects.in_stock().filter(pk=pk, asked=Asked.NO).first()
            if item and gaps(item) and (answer := suggestion(item)):
                fill_gaps([[item]], [answer])
    except StockError as error:
        logger.warning("Nothing added: %s", error)
    except Exception:
        logger.exception("Nothing added")
    finally:
        connection.close()


# Checking everything again


def more_tags(now, new):
    return read_tags({"tags": f"{now}, {new}"})


def differences(item, answer):
    """What the AI sees differently. Empty fields are filled and need no proposal."""
    found = {}
    if not answer["answered"]:
        return found
    if item.brand and answer["brand"].lower() != item.brand.lower():
        found["brand"] = [item.brand, answer["brand"]]
    if item.category and answer["category"].lower() not in (
        "",
        prompts.translated(item.category).lower(),
    ):
        found["category"] = [item.category, answer["category"]]
    if item.tags and (tags := more_tags(item.tags, answer["tags"])) != item.tags:
        found["tags"] = [item.tags, tags]
    return found


def recheck(data):
    require_request_left()
    if data.get("start"):
        Item.objects.update(recheck=False, proposal={})
        Item.objects.in_stock().update(recheck=True)
    groups = group(Item.objects.in_stock().filter(recheck=True).order_by("pk"))
    batch = groups[: batch_size()]
    if not batch:
        return {"filled": [], "checked": 0, "silent": 0, "open": 0}
    copy_before_changes()
    answers = ask_details(batch, own_photos=True, check=True)
    filled = fill_gaps(batch, answers)
    with transaction.atomic():
        for items, answer in zip(batch, answers, strict=True):
            for item in items:
                now = Item.objects.filter(pk=item.pk, name=item.name).first()
                proposal = {
                    field: pair
                    for field, pair in differences(item, answer).items()
                    if now and getattr(now, field) == pair[0]  # nobody has changed it since
                }
                Item.objects.filter(pk=item.pk).update(recheck=False, proposal=proposal)
    return {
        "filled": filled,
        "checked": len(batch),
        "silent": sum(not answer["answered"] for answer in answers),
        "open": len(groups) - len(batch),
    }


@transaction.atomic
def decide(data):
    """Accept the chosen fields of a proposal and keep the rest as it is."""
    fields = data.get("fields")
    if not isinstance(fields, list) or not all(field in FIELDS for field in fields):
        raise StockError(_("This request is incomplete. Please reload the page."))
    if data.get("all"):
        if fields:
            raise StockError(_("This request is incomplete. Please reload the page."))
        Item.objects.update(proposal={})
        return None
    chosen = get_item(data)
    if not chosen.proposal:
        raise StockError(_("This proposal is no longer there."), 409)
    for item in Item.objects.exclude(proposal={}):
        if product_key(item) != product_key(chosen) or item.proposal != chosen.proposal:
            continue
        Item.objects.filter(pk=item.pk).update(proposal={})
        products = Product.objects.filter(code=item.code)
        for field in fields:
            old, new = item.proposal.get(field, (None, None))
            if old is None or getattr(item, field) != old:
                continue
            Item.objects.filter(pk=item.pk).update(**{field: new})
            products.filter(**{field: old}).update(**{field: new})
            if not new:  # emptied on purpose, so do not ask for it again
                Item.objects.filter(pk=item.pk).update(asked=Asked.DONE)
                products.update(asked=Asked.DONE)
    return chosen


def overview():
    """Everything the page about missing details shows."""
    incomplete = with_gaps()
    stock = list(Item.objects.in_stock().order_by("pk"))
    waiting = [item for item in stock if item.recheck]
    proposals = {}
    for item in stock:
        if item.proposal:
            proposals.setdefault((product_key(item), str(item.proposal)), item)

    def entry(item):
        return {"id": item.pk, "name": item.name, "image": item.image}

    return {
        **status(),
        "unasked": sum(item.asked == Asked.NO for item in incomplete),
        "missing": [
            entry(item) | {"gaps": gaps(item)} for item in incomplete if item.asked == Asked.YES
        ],
        "proposals": [entry(item) | {"fields": item.proposal} for item in proposals.values()],
        "products": len(group(waiting or stock)),
        "rechecking": bool(waiting),
        "batch": batch_size(),
    }


# Recipes


def german(day):
    return f"{day:%d.%m.%Y}"


def frozen_text(item):
    if item.age == Item.Age.UNKNOWN:
        return "Einfrierdatum unbekannt"
    if item.age_open:
        latest = item.stored_on + timezone.timedelta(days=91)
        return f"eingefroren vor {latest:%m/%Y}, genau unbekannt"
    if item.age == Item.Age.ESTIMATED:
        return f"eingefroren etwa {item.stored_on:%m/%Y}, geschätzt"
    return f"eingefroren am {german(item.stored_on)}"


def stock_line(item):
    words = prompts.UNIT_WORDS[Unit(item.unit)]
    amount = str(plain(item.quantity)).replace(".", ",")
    facts = [f"{amount} {words[0] if item.quantity <= 1 else words[1]}"]
    if item.area.is_freezer:
        facts.append(frozen_text(item))
    if item.use_by:
        facts.append(f"haltbar bis {german(item.use_by)}")
    return f"- {item.name} ({', '.join(facts)})"


def ingredients():
    """What may go into a recipe, for each storage place, most urgent first."""
    items = Item.objects.in_stock().filter(area__in_recipes=True).select_related("area", "shelf")
    found = {}
    for item in sorted(items, key=lambda item: item.urgency):
        found.setdefault(item.area, []).append(item)
    return dict(sorted(found.items(), key=lambda pair: (pair[0].position, pair[0].pk)))


def read_choice(data, key, highest):
    value = data.get(key) or 0
    if type(value) is not int or not 0 <= value <= highest:
        raise StockError(_("This request is incomplete. Please reload the page."))
    return value


def read_list(data, key, kind, longest):
    value = data.get(key) or []
    if (
        not isinstance(value, list)
        or len(value) > longest
        or any(type(v) is not kind for v in value)
    ):
        raise StockError(_("This request is incomplete. Please reload the page."))
    return value


def recipes(data):
    wish = read_text(data, "wish", 200)
    persons, minutes = read_choice(data, "persons", 12), read_choice(data, "minutes", 240)
    chosen = set(read_list(data, "items", int, 200))
    seen = [" ".join(title.split())[:300] for title in read_list(data, "seen", str, 100)]
    stock = ingredients()
    must = list(dict.fromkeys(i.name for items in stock.values() for i in items if i.pk in chosen))
    if chosen and not must:
        raise StockError(_("The chosen ingredients are gone. Please choose again."), 409)
    if not stock:
        raise StockError(_("There is nothing in stock for a recipe yet."), 409)

    task = prompts.localized(prompts.RECIPES) + f"\n\nHeute ist der {german(timezone.localdate())}."
    for area, items in stock.items():
        # With a large stock the most urgent things are enough, and everything that was chosen.
        lines = [stock_line(i) for n, i in enumerate(items) if n < 80 or i.pk in chosen]
        kind = prompts.KIND_WORDS[area.kind]
        task += f"\n\nVorräte in „{area.name}“, {kind}:\n" + "\n".join(lines)
    if must:
        task += "\n\nMuss weg:\n" + "\n".join(f"- {name}" for name in must)
    if persons:
        task += f"\n\nMengen für {persons} {'Person' if persons == 1 else 'Personen'}."
    if minutes:
        task += f"\n\nJedes Gericht ist ohne Auftauen in höchstens {minutes} Minuten fertig."
    if wish:
        task += f"\n\nWunsch: {wish}"
    if seen:
        task += (
            "\n\nDiese Gerichte wurden schon vorgeschlagen und passten nicht. Schlage deutlich "
            "andere vor, keine bloßen Abwandlungen davon:\n" + "\n".join(f"- {t}" for t in seen)
        )
    # Stay below 60 seconds, otherwise a reverse proxy gives up first.
    found = ask([task], prompts.RECIPES_SCHEMA, max_tokens=8000, timeout=55).get("recipes")
    if not found:
        raise StockError(_("The AI had no usable idea right now. Please try again."), 502)
    known = {title.casefold() for title in seen}
    new = [r for r in found if " ".join(r["title"].split()).casefold() not in known][:3]
    if not new:
        raise StockError(
            _("The AI has no other idea right now. Change the wish or try again."), 502
        )
    used = " | ".join(use for recipe in new for use in recipe["uses"]).casefold()
    return {"recipes": new, "unused": [name for name in must if name.casefold() not in used]}


# Symbols for storage places


def draw(data):
    """Let the AI propose symbols. The form saves the chosen one."""
    name, wish = read_text(data, "name", 24), read_text(data, "wish", 100)
    if not name:
        raise StockError(_("Please enter a name."))
    kind = prompts.KIND_WORDS.get(data.get("kind"), "ungekühlt")
    task = f"{prompts.SYMBOLS}\n\nLagerort: {name} ({kind})" + (f"\nWunsch: {wish}" if wish else "")
    found = ask([task], prompts.SYMBOLS_SCHEMA, max_tokens=8000, timeout=55).get("drawings") or []
    drawings = [clean_drawing(drawing.get("lines")) for drawing in found]
    drawings = [drawing for drawing in drawings if drawing][:3]
    if not drawings:
        text = _("The AI has not managed a usable symbol. Please try again.")
        raise StockError(text, 502)
    return {"drawings": drawings}
