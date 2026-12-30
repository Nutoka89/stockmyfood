from django.contrib import messages
from django.db.models import Max
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from household.views import owner_required

from .devices import device_text
from .forms import ClearForm, SettingsForm
from .models import Entry, Level, LogSettings
from .record import note
from .texts import entry_text

PAGE = 100
KINDS = {
    "changes": {"level": Level.CHANGES},
    "visits": {"level": Level.VISITS},
    "failed": {"failed": True},
}
SENDER = ("person", "device", "address")


def number(text):
    return int(text) if text.isascii() and text.isdecimal() and len(text) < 16 else 0


def who(entry):
    """ "Mika · iPhone, Safari 26 · 192.168.1.5", or the app itself."""
    if not entry["address"]:
        return "StockMyFood"
    parts = [entry["person"], device_text(entry["device"]), entry["address"]]
    return " · ".join(filter(None, parts))


def senders():
    """Everyone in the log, whoever was here last comes first. Known by their newest entry."""
    found = Entry.objects.values(*SENDER).annotate(newest=Max("pk")).order_by("-newest")[:60]
    return [{**sender, "text": who(sender)} for sender in found]


def matching(entries, words, count):
    """The words are looked for in what is on the screen, so this cannot be left to the database."""
    found = []
    for entry in entries.iterator():
        entry.text = entry_text(entry.event, entry.details)
        entry.who = who({field: getattr(entry, field) for field in SENDER})
        text = f"{entry.text} {entry.who} {entry.path}".casefold()
        if all(word in text for word in words):
            found.append(entry)
            if len(found) == count:
                break
    return found


@owner_required
@never_cache
@require_safe
def log(request):
    kind, words = request.GET.get("kind", ""), request.GET.get("q", "")[:100]
    chosen = Entry.objects.filter(pk=number(request.GET.get("who", ""))).values(*SENDER).first()
    entries = Entry.objects.order_by("-pk").filter(**KINDS.get(kind, {}), **(chosen or {}))
    if before := number(request.GET.get("before", "")):
        entries = entries.filter(pk__lt=before)
    found = matching(entries, words.casefold().split()[:8], PAGE + 1)
    for entry in found:
        entry.day = timezone.localdate(entry.at)
    listed = senders()
    for sender in listed:
        sender["chosen"] = bool(chosen) and all(sender[key] == chosen[key] for key in SENDER)
    older = ""
    if len(found) > PAGE:
        query = request.GET.copy()
        query["before"] = found[PAGE - 1].pk
        older = query.urlencode()
    context = {
        "entries": found[:PAGE],
        "older": older,
        "total": Entry.objects.count(),
        "senders": listed,
        "kind": kind,
        "words": words,
        "filtered": bool(kind in KINDS or chosen or words or before),
        "off": LogSettings.load().level == Level.OFF,
    }
    note(request, "log_read")
    return render(request, "log/log.html", context)


@owner_required
@never_cache
def log_settings(request):
    action = request.POST.get("action")
    form = SettingsForm(request.POST if action == "settings" else None, instance=LogSettings.load())
    clear_form = ClearForm(request.POST if action == "clear" else None)
    if form.is_valid():
        form.save()
        Entry.drop_old(form.instance.days)
        note(request, "log_changed")
        messages.success(request, _("Saved."))
        return redirect("log")
    if clear_form.is_valid():
        Entry.objects.all().delete()
        note(request, "log_cleared")
        messages.success(request, _("The log is empty."))
        return redirect("log")
    context = {"form": form, "clear_form": clear_form, "most": Entry.MAX_COUNT}
    return render(request, "log/settings.html", context)
