import re
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from assistant import services as assistant
from household.countries import package_languages
from household.models import Household
from household.views import owner_required
from log.record import note

from . import (
    backup,
    export,
    icons,
    images,
    labels,
    openfoodfacts,
    practice,
    services,
    sharing,
    shopping,
)
from .api import note_put_back, note_waste
from .forms import (
    AreaForm,
    EmptyForm,
    FoodFactsAccountForm,
    ImportForm,
    NumberLabelsForm,
    ShareForm,
    ShelfForm,
    ShelfLabelsForm,
)
from .models import (
    Area,
    Asked,
    Contribution,
    Item,
    Kind,
    LabelCounter,
    Product,
    Sharing,
    Shelf,
    Unit,
    Withdrawal,
    plain,
)
from .restore import empty
from .review import review, years
from .transfer import ImportFailed, import_backup

NEW = timedelta(days=14)  # so long the list offers the tutorial
IN_STOCK = Count("items", filter=Q(items__quantity__gt=0))


@require_safe
def home(request):
    context = {
        "units": Unit,
        "claude": assistant.status(),
        "is_new": timezone.now() - request.user.created_at < NEW,
        "may_set_up_ai": request.user.is_owner and not settings.ASSISTANT_FROM_SERVER,
    }
    return render(request, "stock/home.html", context)


@require_safe
def tutorial(request):
    """The page with the stock, but with made-up stock and a guide. See tutorial.js."""
    context = {"units": Unit, "practice": practice.state(), "assistant": assistant.status()}
    return render(request, "stock/tutorial.html", context)


@require_safe
def image(request, name):
    if not re.fullmatch(images.FILE_NAME, name):
        raise Http404
    try:
        file = (settings.IMAGE_DIR / name).open("rb")
    except FileNotFoundError:
        raise Http404 from None
    response = FileResponse(file, content_type="image/jpeg")
    response.headers["Cache-Control"] = "private, max-age=86400"
    return response


# Areas belong to the setup of the household, so only owners change them.


@require_safe
def areas(request):
    # Counting drops the usual order of the model.
    listed = Area.objects.annotate(count=IN_STOCK).order_by("position", "pk")
    return render(request, "stock/areas.html", {"areas": listed})


def symbols():
    return {"icons": icons.ICONS, "by_kind": icons.BY_KIND, "claude": assistant.status()}


@owner_required
def first_areas(request):
    """The second step of the setup, and the way out of an empty household later."""
    if not Area.objects.exists():
        if request.method != "POST":
            choices = [
                {"icon": icon, "lines": icons.ICONS[icon][1], **area}
                for icon, area in services.FIRST_AREAS.items()
            ]
            return render(request, "stock/first_areas.html", {"choices": choices})
        services.create_first_areas(request.POST.getlist("area"))
        note(request, "areas_first")
    return redirect("first_ai" if request.session.get("setting_up") else "home")


@owner_required
def area_add(request):
    form = AreaForm(request.POST or None, initial={"kind": "freezer", "soon": 9})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            count = Area.objects.count()
            if count >= Area.MAX_COUNT:
                messages.error(request, _("More storage places are not possible."))
                return redirect("areas")
            last = Area.objects.last()
            form.instance.position = last.position + 1 if last else 0
            form.save()
        note(request, "area_added", name=form.instance.name)
        return redirect("areas")
    return render(request, "stock/area_form.html", {"form": form, **symbols()})


@owner_required
def area_edit(request, pk):
    area = get_object_or_404(Area, pk=pk)
    form = AreaForm(request.POST or None, instance=Area.objects.get(pk=pk))
    if request.method == "POST" and form.is_valid():
        form.save()
        if "name" in form.changed_data:
            note(request, "area_renamed", name=form.instance.name, old=area.name)
        else:
            note(request, "area_changed", name=area.name)
        messages.success(request, _("Saved."))
        return redirect("areas")
    return render(request, "stock/area_form.html", {"form": form, "area": area, **symbols()})


@owner_required
@require_POST
def area_up(request, pk):
    with transaction.atomic():
        order = list(Area.objects.all())
        index = next((i for i, area in enumerate(order) if area.pk == pk), None)
        if index is None:
            raise Http404
        if index:
            order[index - 1], order[index] = order[index], order[index - 1]
        for position, area in enumerate(order):
            area.position = position
        Area.objects.bulk_update(order, ["position"])
    note(request, "area_order")
    return redirect("areas")


@owner_required
@require_POST
def area_delete(request, pk):
    with transaction.atomic():
        area = get_object_or_404(Area, pk=pk)
        if area.items.in_stock().exists():
            messages.error(request, _("There is still something in here. Move or take it first."))
        else:
            area.delete()
            note(request, "area_deleted", name=area.name)
            messages.success(request, _("Storage place deleted."))
    return redirect("areas")


# Everyone may manage the compartments, because storing also creates new ones.


def shelves(request, area_pk):
    area = get_object_or_404(Area, pk=area_pk)
    form = ShelfForm(request.POST or None, instance=Shelf(area=area))
    if request.method == "POST" and form.is_valid():
        form.save()
        note(request, "shelf_added", name=form.instance.name, area=area.name)
        return redirect("shelves", area.pk)
    # Numbers in names in their natural order: 2 before 10.
    listed = sorted(
        area.shelves.annotate(count=IN_STOCK),
        key=lambda shelf: [
            (0, int(part), "") if part.isdecimal() else (1, 0, part)
            for part in re.split(r"(\d+)", shelf.name.casefold())
        ],
    )
    return render(request, "stock/shelves.html", {"area": area, "shelves": listed, "form": form})


def shelf_edit(request, pk):
    shelf = get_object_or_404(Shelf.objects.select_related("area"), pk=pk)
    old = shelf.name
    form = ShelfForm(request.POST or None, instance=shelf)
    if request.method == "POST" and form.is_valid():
        form.save()
        note(request, "shelf_renamed", name=shelf.name, old=old)
        messages.success(request, _("Saved."))
        return redirect("shelves", shelf.area_id)
    return render(request, "stock/shelf_form.html", {"form": form, "shelf": shelf})


@require_POST
def shelf_delete(request, pk):
    with transaction.atomic():
        shelf = get_object_or_404(Shelf, pk=pk)
        if shelf.items.in_stock().exists():
            messages.error(request, _("There is still something in here. Move or take it first."))
        else:
            shelf.delete()
            note(request, "shelf_deleted", name=shelf.name)
            messages.success(request, _("Compartment deleted."))
    return redirect("shelves", shelf.area_id)


def survey(request):
    """Switch the first stocktaking on or off, for all phones. Also the last step of the setup."""
    if request.method == "POST":
        on = request.POST.get("on") == "1"
        Household.objects.update(survey=on)
        note(request, "survey_on" if on else "survey_off")
        return redirect("home")
    setting_up = request.session.pop("setting_up", False)
    if setting_up and not Area.objects.filter(kind=Kind.FREEZER).exists():
        return redirect("home")
    context = {"setting_up": setting_up, "running": Household.objects.get().survey}
    return render(request, "stock/survey.html", context)


def history(request):
    """What was taken out last, to put it back or to say that it was thrown away."""
    if request.method == "POST" and "wasted" in request.POST:
        data = {"withdrawal": request.POST["wasted"], "wasted": request.POST.get("on") == "1"}
        try:
            note_waste(request, services.waste(request.user, data))
        except services.StockError as error:
            messages.error(request, str(error))
        return redirect("history")
    if request.method == "POST":
        try:
            item = services.undo(request.user, {"withdrawal": request.POST.get("withdrawal")})
        except services.StockError as error:
            messages.error(request, str(error))
        else:
            note_put_back(request, request.POST["withdrawal"])
            messages.success(request, _("%(name)s is back in stock.") % {"name": item.name})
        return redirect("history")
    taken = (
        Withdrawal.objects.filter(undone=False)
        .select_related("item")
        .order_by("-taken_on", "-pk")[:50]
    )
    return render(request, "stock/history.html", {"taken": taken})


def shopping_list(request):
    """The list itself comes from the API. Here are the minimums, set first where it is stored."""
    if request.method == "POST":
        with transaction.atomic():
            product = get_object_or_404(Product, pk=request.POST.get("code", ""), minimum__gt=0)
            try:
                product.minimum = services.read_minimum(request.POST, Unit(product.unit))
            except services.StockError as error:
                messages.error(request, str(error))
            else:
                product.save(update_fields=["minimum"])
                if product.minimum:
                    amounts = {"quantity": product.minimum, "unit": product.unit}
                    note(request, "minimum", name=product.name, **amounts)
                else:
                    note(request, "minimum_removed", name=product.name)
        return redirect(f"{reverse('shopping')}#minimum")
    products = shopping.rules()
    for product in products:
        unit = Unit(product.unit)
        step = Decimal(str(unit.step))
        product.less = plain(max(product.minimum - step, 0))
        product.more = plain(product.minimum + step)
    return render(request, "stock/shopping.html", {"products": products})


def number(text):
    return int(text) if text.isascii() and text.isdecimal() and len(text) < 10 else 0


@require_safe
def year_review(request):
    today = timezone.localdate()
    choices = years(today)
    year = number(request.GET.get("year", ""))
    year = year if year in choices else today.year
    area = Area.objects.filter(pk=number(request.GET.get("area", ""))).first()
    context = {
        "years": choices,
        "year": year,
        "areas": Area.objects.all(),
        "area": area,
        **review(year, today, area),
    }
    return render(request, "stock/review.html", context)


@require_safe
def export_csv(request):
    note(request, "exported")
    response = HttpResponse(export.stock_csv(), content_type="text/csv; charset=utf-8")
    name = f"stockmyfood-{timezone.localdate()}.csv"
    response.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    response.headers["Cache-Control"] = "no-store"
    return response


# Label sheets


def labels_file(form, content):
    data = labels.pdf(
        labels.SHEETS[form.cleaned_data["sheet"]], content, form.cleaned_data["start"]
    )
    response = HttpResponse(data, content_type="application/pdf")
    response.headers["Content-Disposition"] = 'inline; filename="stockmyfood-labels.pdf"'
    response.headers["Cache-Control"] = "no-store"
    return response


def usual_sheet():
    return "letter-30" if Household.objects.get().country in ("CA", "US") else "a4-24"


def number_labels(request):
    """Anyone may print, just as anyone may use up a number while storing."""
    form = NumberLabelsForm(request.POST or None, initial={"sheet": usual_sheet()})
    if request.method == "POST" and form.is_valid():
        count, first = form.cleaned_data["count"], form.cleaned_data["again"]
        with transaction.atomic():
            if first:
                LabelCounter.mark_used(first + count - 1)
            else:
                first = LabelCounter.take(count)
        numbers = range(first, first + count)
        ends = {"first": f"GT-{first:04d}", "last": f"GT-{numbers[-1]:04d}"}
        note(request, "labels", **ends)
        return labels_file(form, [(f"GT-{number:04d}", "", "") for number in numbers])
    return render(request, "stock/number_labels.html", {"form": form})


def shelf_labels(request):
    chosen = Shelf.objects.all()
    if (area := request.GET.get("area", "")).isdecimal():
        chosen = chosen.filter(area=int(area[:9]))
    if (shelf := request.GET.get("shelf", "")).isdecimal():
        chosen = chosen.filter(pk=int(shelf[:9]))
    initial = {"sheet": usual_sheet(), "shelves": list(chosen)}
    form = ShelfLabelsForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        found = form.cleaned_data["shelves"]
        note(request, "shelf_labels")
        return labels_file(form, [(shelf.code, shelf.name, shelf.area.name) for shelf in found])
    context = {"form": form, "has_shelves": Shelf.objects.exists()}
    return render(request, "stock/shelf_labels.html", context)


# Backups


def import_done(request):
    context = {
        "entries": Item.objects.in_stock().count(),
        "areas": Area.objects.count(),
        "shelves": Shelf.objects.count(),
        "products": Product.objects.count(),
        "images": sum(1 for _image in settings.IMAGE_DIR.glob("*.jpg")),
    }
    return render(request, "stock/import_done.html", context)


def no_space():
    return _("The backup could not be saved, so nothing was changed. Is the disk full?")


@owner_required
def import_data(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            import_backup(form.cleaned_data["backup"])
        except ImportFailed as error:
            form.add_error("backup", str(error))
        except backup.BackupFailed:
            form.add_error("backup", no_space())
        else:
            note(request, "imported")
            return import_done(request)
    return render(request, "stock/import.html", {"form": form})


@owner_required
def backups(request):
    if request.method == "POST":
        try:
            backup.make("manual")
        except backup.BackupFailed:
            messages.error(request, no_space())
        else:
            note(request, "backup_made")
            messages.success(request, _("Backup saved."))
        return redirect("backups")
    context = {
        "backups": backup.saved(),
        "keep_daily": backup.KEEP_DAILY,
        "keep_other": backup.KEEP_OTHER,
    }
    return render(request, "stock/backups.html", context)


def find_backup(name):
    if found := backup.find(name):
        return found
    raise Http404


@owner_required
def backup_detail(request, name):
    """Shows one backup. Sending the form brings it back."""
    found = find_backup(name)
    if request.method == "POST":
        try:
            import_backup(found.path, "before-restore")
        except ImportFailed as error:
            messages.error(request, str(error))
        except backup.BackupFailed:
            messages.error(request, no_space())
        else:
            note(request, "backup_restored", name=name)
            messages.success(request, _("Restored. The stock from before is the newest backup."))
            return redirect("home")
        return redirect("backup", name)
    context = {"backup": found, "entries": Item.objects.in_stock().count()}
    return render(request, "stock/backup.html", context)


@owner_required
@require_safe
def backup_download(request, name):
    file = find_backup(name).path.open("rb")
    note(request, "backup_downloaded", name=name)
    return FileResponse(file, as_attachment=True, filename=f"stockmyfood-{name}")


@owner_required
@require_POST
def backup_delete(request, name):
    find_backup(name).path.unlink(missing_ok=True)
    note(request, "backup_deleted", name=name)
    messages.success(request, _("Backup deleted."))
    return redirect("backups")


@owner_required
def empty_stock(request):
    form = EmptyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            backup.make("before-emptying")
        except backup.BackupFailed:
            form.add_error(None, no_space())
        else:
            empty(also_products=form.cleaned_data["what"] == "all")
            images.drop_all_unused()
            note(request, "emptied")
            messages.success(request, _("The stock is empty. There is a backup from before."))
            return redirect("home")
    context = {"form": form, "entries": Item.objects.in_stock().count()}
    return render(request, "stock/empty.html", context)


# Adding products to Open Food Facts


@never_cache
def share_list(request):
    """Everyone may send products once an owner has turned it on."""
    products = sharing.missing()
    if request.method == "POST":
        sharing.mark([product.code for product in products], Sharing.SKIPPED)
        return redirect("home")
    context = {"products": products, "on": sharing.load().is_on}
    return render(request, "stock/share_list.html", context)


@never_cache
def share_product(request, code):
    product = get_object_or_404(sharing.missing(), pk=code)
    if not sharing.load().is_on:
        return redirect("share_list")
    if request.POST.get("action") == "skip":
        sharing.mark([code], Sharing.SKIPPED)
        return after_sharing()
    photo = sharing.own_photo(product)
    usual = package_languages(Household.objects.get().country, get_language()[:2])[0]
    form = ShareForm(
        request.POST or None,
        has_photo=bool(photo),
        initial=sharing.suggestion(product) | {"language": usual},
    )
    if form.is_valid():
        details = {"with_photo": False} | form.cleaned_data
        contribution = sharing.confirm(request.user, product, **details)
        message = sharing.deliver(contribution)
        failed = contribution.status == Contribution.Status.FAILED
        event = "share_failed" if failed else "share_sent"
        note(request, event, failed=failed, name=product.name)
        (messages.error if failed else messages.success)(request, message)
        return after_sharing()
    context = {
        "form": form,
        "product": product,
        "has_photo": bool(photo),
        "by_ai": product.asked != Asked.NO,
    }
    return render(request, "stock/share.html", context)


def after_sharing():
    return redirect("share_list" if sharing.missing().exists() else "home")


@owner_required
@never_cache
def share_settings(request):
    from_server = bool(settings.FOOD_FACTS_ACCOUNT)
    action = request.POST.get("action")
    if action == "off":
        sharing.save(sharing.Config())
        sharing.take_back_all()
        note(request, "share_off")
        messages.success(request, _("Sharing is off."))
        return redirect("share_settings")
    form = FoodFactsAccountForm(request.POST if action == "on" and not from_server else None)
    if action == "on" and (from_server or form.is_valid()):
        try:
            if not from_server:
                sharing.sign_in(**form.cleaned_data)
        except services.StockError as error:
            form.add_error(None, str(error))
        else:
            account = {} if from_server else form.cleaned_data
            sharing.save(sharing.Config(enabled=True, **account))
            note(request, "share_on")
            return redirect("share_settings")
    context = {"form": form, "from_server": from_server, "config": sharing.load()}
    context["account_url"] = openfoodfacts.address("/cgi/user.pl")
    context["test"] = settings.FOOD_FACTS_TEST
    return render(request, "stock/share_settings.html", context)
