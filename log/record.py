"""Writing the log. Views say what has happened with note(), the rest follows from the request.

Keys, passwords, photos and the text of notes never get in here, and neither do addresses that
contain the secret part of a link. A log that cannot be written never stops the app.
"""

import logging
import threading
import time
from decimal import Decimal

from django.db import DatabaseError

from household.links import client_address

from .devices import device
from .models import Entry, Level, LogSettings
from .texts import EVENTS, PAGES

logger = logging.getLogger(__name__)

SILENT = {
    "health",
    "texts",
    "image",
    "api_job",
    "api_shopping",
    "remote_stock",
    "manifest",
    "worker",
    "offline",
    "choose_language",
}  # parts of a page
BREAK = CLEAN_EVERY = 600  # seconds
SEEN = {}  # (address, agent): when this device was last here
SEEN_LOCK = threading.Lock()
last_cleaning = 0


def note(request, event, *, failed=False, **details):
    """Remember what this request has done. It is written once the answer is ready."""
    if not hasattr(request, "log_notes"):
        request.log_notes = []
    person = request.user.name if hasattr(request, "user") and request.user.pk else ""
    request.log_notes.append((event, simple(details), failed, person))


def refuse(request, message):
    """The reason that is shown to the person."""
    request.log_refused = str(message)


def simple(value):
    """Only what JSON knows, and nothing endless."""
    if isinstance(value, dict):
        return {key: simple(part) for key, part in value.items()}
    if isinstance(value, (list, tuple)):
        return [simple(part) for part in value]
    if isinstance(value, Decimal):
        return str(value)
    return value if isinstance(value, int) or value is None else str(value)[:200]


def differences(old, new):
    """What editing an entry has changed. Long and private texts only appear by their name."""
    found = []
    if (old.quantity, old.unit) != (new.quantity, new.unit):
        found.append(("amount", (old.quantity, old.unit), (new.quantity, new.unit)))
    for field in ("name", "brand", "category", "shelf", "stored_on", "use_by"):
        before, after = getattr(old, field), getattr(new, field)
        if before != after:
            found.append((field, before or "", after or ""))
    for field in ("tags", "note", "image", "code"):
        if getattr(old, field) != getattr(new, field):
            found.append((field,))
    return found


def middleware(get_response):
    def record_request(request):
        started = time.monotonic()
        response = get_response(request)
        try:
            write_request(request, response, round((time.monotonic() - started) * 1000))
        except DatabaseError:
            logger.exception("Log not written")
        return response

    return record_request


def write_request(request, response, milliseconds):
    name = request.resolver_match.url_name if request.resolver_match else None
    if name in SILENT and response.status_code < 400 and not hasattr(request, "log_notes"):
        return
    address, agent = client_address(request), request.META.get("HTTP_USER_AGENT", "")[:300]
    returned = is_returning((address, agent))
    notes = getattr(request, "log_notes", None)
    if not notes:
        notes = [what_else(request, response, name, returned)]
    user = getattr(request, "user", None)
    person = user.name if user and user.pk else ""
    route = request.resolver_match.route if request.resolver_match else request.path
    common = {
        "device": device(agent),
        "address": address,
        "agent": agent,
        "path": f"/{route.lstrip('/')}"[:200],
        "status": response.status_code,
        "milliseconds": milliseconds,
    }
    entries = []
    for event, details, failed, noted_person in filter(None, notes):
        level = EVENTS[event][0]
        if response.status_code >= 400 and not is_in_household(user):
            level = Level.ALL  # strangers must not fill the log
        entries.append(
            Entry(
                level=level,
                event=event,
                details=details,
                failed=failed or response.status_code >= 400,
                person=noted_person or person,
                **common,
            )
        )
    write(entries)


def is_in_household(user):
    return bool(user and (user.is_authenticated or getattr(user, "is_guest", False)))


def what_else(request, response, name, returned):
    """The event for a request that no view has said anything about."""
    status = response.status_code
    if status >= 400:
        if message := getattr(request, "log_refused", ""):
            return "refused", {"message": simple(message)}, True, ""
        events = {403: "not_allowed", 404: "not_found"}
        return events.get(status, "error" if status >= 500 else "request"), {}, True, ""
    if name == "api_state":
        return "returned" if returned else "loaded", {}, False, ""
    if request.method == "GET" and status == 200:
        if name == "home":
            return "opened", {}, False, ""
        if name in PAGES:
            return "page", {"page": name}, False, ""
    return "request", {}, False, ""


def is_returning(key):
    """A phone keeps the page open for days. After a break it only asks for the stock again."""
    now = time.monotonic()
    with SEEN_LOCK:
        if len(SEEN) > 500:
            SEEN.clear()
        last, SEEN[key] = SEEN.get(key), now
    return last is None or now - last > BREAK


def write(entries):
    global last_cleaning
    settings = LogSettings.load()
    wanted = [entry for entry in entries if entry.level <= settings.level]
    if not wanted:
        return
    Entry.objects.bulk_create(wanted)
    if time.monotonic() - last_cleaning > CLEAN_EVERY or not last_cleaning:
        last_cleaning = time.monotonic()
        Entry.drop_old(settings.days)


def system(event, **details):
    """For what the app does by itself. Has neither a person nor a device."""
    try:
        write([Entry(level=EVENTS[event][0], event=event, details=simple(details))])
    except DatabaseError:
        logger.exception("Log not written")
