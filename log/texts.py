"""The sentence for every event, in the language of whoever reads the log."""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from assistant.prompts import translated
from stock.templatetags.amounts import amount

from .models import Level

CHANGE, VISIT, DETAIL = Level.CHANGES, Level.VISITS, Level.ALL

EVENTS = {
    # The stock
    "stored": (CHANGE, gettext_lazy("Stored: %(amount)s %(name)s, %(place)s")),
    "edited": (CHANGE, gettext_lazy("Edited: %(name)s (%(changes)s)")),
    "taken": (CHANGE, gettext_lazy("Taken out: %(amount)s %(name)s")),
    "taken_some": (CHANGE, gettext_lazy("Taken out: %(amount)s %(name)s, %(left)s left")),
    "wasted": (CHANGE, gettext_lazy("Thrown away: %(amount)s %(name)s")),
    "not_wasted": (CHANGE, gettext_lazy("Not thrown away after all: %(amount)s %(name)s")),
    "put_back": (CHANGE, gettext_lazy("Put back: %(amount)s %(name)s")),
    "moved": (CHANGE, gettext_lazy("Moved: %(amount)s %(name)s to %(place)s")),
    "deleted": (CHANGE, gettext_lazy("Entry deleted: %(amount)s %(name)s")),
    "favorite_added": (CHANGE, gettext_lazy("Favorite added: %(name)s")),
    "favorite_removed": (CHANGE, gettext_lazy("Favorite removed: %(name)s")),
    "minimum": (CHANGE, gettext_lazy("Minimum of %(name)s: %(amount)s")),
    "minimum_removed": (CHANGE, gettext_lazy("%(name)s taken off the shopping list")),
    "shopping_added": (CHANGE, gettext_lazy("On the shopping list: %(name)s")),
    "shopping_changed": (CHANGE, gettext_lazy("Changed on the shopping list: %(name)s")),
    "shopping_removed": (CHANGE, gettext_lazy("Deleted from the shopping list: %(name)s")),
    "shopping_done": (CHANGE, gettext_lazy("Ticked off the shopping list: %(name)s")),
    "shopping_open": (CHANGE, gettext_lazy("Back on the shopping list: %(name)s")),
    "scanned": (VISIT, gettext_lazy("Scanned: %(code)s (%(name)s)")),
    "scanned_unknown": (VISIT, gettext_lazy("Scanned: %(code)s (unknown)")),
    # Storage places and labels
    "areas_first": (CHANGE, gettext_lazy("First storage places created")),
    "area_added": (CHANGE, gettext_lazy("Storage place “%(name)s” added")),
    "area_changed": (CHANGE, gettext_lazy("Storage place “%(name)s” changed")),
    "area_renamed": (CHANGE, gettext_lazy("Storage place “%(old)s” renamed to “%(name)s”")),
    "area_deleted": (CHANGE, gettext_lazy("Storage place “%(name)s” deleted")),
    "area_order": (CHANGE, gettext_lazy("Order of the storage places changed")),
    "shelf_added": (CHANGE, gettext_lazy("Compartment “%(name)s” added in “%(area)s”")),
    "shelf_renamed": (CHANGE, gettext_lazy("Compartment “%(old)s” renamed to “%(name)s”")),
    "shelf_deleted": (CHANGE, gettext_lazy("Compartment “%(name)s” deleted")),
    "labels": (CHANGE, gettext_lazy("Labels printed: %(first)s to %(last)s")),
    "shelf_labels": (VISIT, gettext_lazy("Codes for compartments printed")),
    "survey_on": (CHANGE, gettext_lazy("First stocktaking switched on")),
    "survey_off": (CHANGE, gettext_lazy("First stocktaking switched off")),
    # Backups
    "backup_daily": (VISIT, gettext_lazy("Backup saved automatically")),
    "backup_made": (CHANGE, gettext_lazy("Backup saved by hand")),
    "backup_downloaded": (CHANGE, gettext_lazy("Backup downloaded: %(name)s")),
    "backup_restored": (CHANGE, gettext_lazy("Backup restored: %(name)s")),
    "backup_deleted": (CHANGE, gettext_lazy("Backup deleted: %(name)s")),
    "imported": (CHANGE, gettext_lazy("Data from another server imported")),
    "emptied": (CHANGE, gettext_lazy("Stock emptied")),
    "exported": (VISIT, gettext_lazy("Stock downloaded as a table")),
    # Open Food Facts
    "share_sent": (CHANGE, gettext_lazy("Sent to Open Food Facts: %(name)s")),
    "share_failed": (CHANGE, gettext_lazy("Not sent to Open Food Facts: %(name)s")),
    "share_on": (CHANGE, gettext_lazy("Sharing with Open Food Facts switched on")),
    "share_off": (CHANGE, gettext_lazy("Sharing with Open Food Facts switched off")),
    # AI
    "ai_photo": (VISIT, gettext_lazy("Asked the AI about a photo")),
    "ai_date": (VISIT, gettext_lazy("Asked the AI for the date in a photo")),
    "ai_suggest": (DETAIL, gettext_lazy("Asked the AI for details")),
    "ai_recipes": (VISIT, gettext_lazy("Asked for recipe ideas")),
    "ai_drawing": (VISIT, gettext_lazy("Had symbols drawn")),
    "ai_checked": (CHANGE, gettext_lazy("Details checked by the AI, products: %(count)s")),
    "ai_gap": (CHANGE, gettext_lazy("Ticked off: %(name)s")),
    "ai_accepted": (CHANGE, gettext_lazy("Proposal of the AI accepted: %(name)s")),
    "ai_rejected": (CHANGE, gettext_lazy("Proposal of the AI rejected: %(name)s")),
    "ai_all_rejected": (CHANGE, gettext_lazy("All proposals of the AI rejected")),
    "ai_key": (CHANGE, gettext_lazy("Key for %(name)s changed")),
    "ai_key_removed": (CHANGE, gettext_lazy("Key for %(name)s removed")),
    "ai_model": (CHANGE, gettext_lazy("AI model set to %(name)s")),
    "ai_used": (CHANGE, gettext_lazy("AI switched to %(name)s")),
    "ai_off": (CHANGE, gettext_lazy("AI switched off")),
    "ai_options": (CHANGE, gettext_lazy("AI settings changed, at most %(limit)s requests per day")),
    # People and household
    "setup": (CHANGE, gettext_lazy("Household set up")),
    "login": (CHANGE, gettext_lazy("Logged in")),
    "login_failed": (CHANGE, gettext_lazy("Login refused")),
    "logout": (CHANGE, gettext_lazy("Logged out")),
    "joined": (CHANGE, gettext_lazy("Joined the household")),
    "account_changed": (CHANGE, gettext_lazy("Own account changed")),
    "account_deleted": (CHANGE, gettext_lazy("Own account deleted")),
    "reminder_on": (CHANGE, gettext_lazy("Reminder by email switched on")),
    "reminder_off": (CHANGE, gettext_lazy("Reminder by email switched off")),
    "reminder_on_for": (CHANGE, gettext_lazy("Reminder by email switched on for %(name)s")),
    "reminder_off_for": (CHANGE, gettext_lazy("Reminder by email switched off for %(name)s")),
    "reminder_off_link": (
        CHANGE,
        gettext_lazy("Reminder by email switched off with the link: %(name)s"),
    ),
    "reminder_sent": (VISIT, gettext_lazy("Reminder sent to %(name)s")),
    "reminder_failed": (CHANGE, gettext_lazy("Reminder to %(name)s could not be sent")),
    "password_changed": (CHANGE, gettext_lazy("Password changed")),
    "password_reset": (CHANGE, gettext_lazy("Password set with a link")),
    "reset_mail": (CHANGE, gettext_lazy("Link for a new password requested by email")),
    "invited": (CHANGE, gettext_lazy("Invitation created")),
    "invitation_withdrawn": (CHANGE, gettext_lazy("Invitation withdrawn")),
    "role_changed": (CHANGE, gettext_lazy("Role of %(name)s changed")),
    "reset_link": (CHANGE, gettext_lazy("Link for a new password created for %(name)s")),
    "access_key_added": (CHANGE, gettext_lazy("Access created for %(name)s")),
    "access_key_deleted": (CHANGE, gettext_lazy("Access deleted for %(name)s")),
    "member_removed": (CHANGE, gettext_lazy("%(name)s removed from the household")),
    "household_changed": (CHANGE, gettext_lazy("Household changed")),
    "open_access_on": (CHANGE, gettext_lazy("Login switched off")),
    "open_access_off": (CHANGE, gettext_lazy("Login switched on")),
    # This log and the app itself
    "log_changed": (CHANGE, gettext_lazy("Log settings changed")),
    "log_read": (DETAIL, gettext_lazy("Read the log")),
    "log_cleared": (CHANGE, gettext_lazy("Log cleared")),
    "started": (VISIT, gettext_lazy("Started")),
    "started_version": (VISIT, gettext_lazy("Started, version %(version)s")),
    # Pages
    "opened": (VISIT, gettext_lazy("Opened StockMyFood")),
    "returned": (VISIT, gettext_lazy("Came back to StockMyFood")),
    "page": (VISIT, gettext_lazy("Opened: %(page)s")),
    "loaded": (DETAIL, gettext_lazy("Loaded the stock")),
    "request": (DETAIL, gettext_lazy("Request")),
    # What went wrong
    "refused": (CHANGE, gettext_lazy("Did not work: %(message)s")),
    "not_found": (VISIT, gettext_lazy("Page not found")),
    "not_allowed": (CHANGE, gettext_lazy("Not allowed")),
    "error": (CHANGE, gettext_lazy("Error in the app")),
}

# Pages by the name of their address. The titles are the same as on the pages.
PAGES = {
    "access_keys": "Home Assistant",
    "account": gettext_lazy("Your account"),
    "ai": gettext_lazy("AI account"),
    "areas": gettext_lazy("Storage places"),
    "backups": gettext_lazy("Backups"),
    "details": gettext_lazy("Add missing details"),
    "history": gettext_lazy("Recently taken out"),
    "phone_app": gettext_lazy("As an app on your phone"),
    "import": gettext_lazy("Import data from another server"),
    "manage": gettext_lazy("Management and settings"),
    "number_labels": gettext_lazy("Print labels"),
    "recipes": gettext_lazy("Recipe ideas"),
    "reminder": gettext_lazy("Reminder by email"),
    "review": gettext_lazy("Year in review"),
    "share_list": gettext_lazy("Share with Open Food Facts"),
    "shelves": gettext_lazy("Compartments"),
    "shopping": gettext_lazy("Shopping list"),
    "tutorial": gettext_lazy("Tutorial"),
}

FIELDS = {
    "amount": gettext_lazy("Amount"),
    "name": gettext_lazy("Name"),
    "brand": gettext_lazy("Brand"),
    "category": gettext_lazy("Category"),
    "shelf": gettext_lazy("Compartment"),
    "stored_on": gettext_lazy("Stored on"),
    "use_by": gettext_lazy("Best before"),
    "tags": gettext_lazy("Tags"),
    "note": gettext_lazy("Note"),
    "image": gettext_lazy("Picture"),
    "code": gettext_lazy("Label"),
}


def quantity_text(quantity, unit):
    try:
        return amount(Decimal(quantity), unit)
    except (InvalidOperation, TypeError, ValueError):
        return ""


def value_text(field, value):
    if not value:
        return _("empty")
    if field == "amount":
        return quantity_text(*value)
    if field in ("stored_on", "use_by"):
        return date_format(date.fromisoformat(value), "SHORT_DATE_FORMAT")
    return translated(value) if field == "category" else value


def changes_text(changes):
    parts = []
    for field, *values in changes:
        label = str(FIELDS.get(field, field))
        if values:
            old, new = (value_text(field, value) for value in values)
            label = _("%(field)s: %(new)s instead of %(old)s") % {
                "field": label,
                "new": new,
                "old": old,
            }
        parts.append(label)
    return ", ".join(parts) or _("nothing changed")


def entry_text(event, details):
    if event not in EVENTS:
        return event
    values = dict(details)
    if "quantity" in values:
        values["amount"] = quantity_text(values["quantity"], values.get("unit"))
    if "left" in values:
        values["left"] = quantity_text(values["left"], values.get("unit"))
    if "changes" in values:
        values["changes"] = changes_text(values["changes"])
    if "page" in values:
        values["page"] = PAGES.get(values["page"], values["page"])
    values["place"] = ", ".join(filter(None, [values.get("area"), values.get("shelf")]))
    try:
        return str(EVENTS[event][1]) % values
    except KeyError:
        return str(EVENTS[event][1])
