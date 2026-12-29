from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from household.countries import all_languages

from . import icons, labels
from .models import SHELF_CODE, Area, Item, Kind, Shelf


class AreaForm(forms.ModelForm):
    class Meta:
        model = Area
        fields = ["name", "kind", "soon", "color", "note", "in_recipes", "icon", "drawing"]
        widgets = {
            "kind": forms.RadioSelect,
            "icon": forms.HiddenInput,  # the page has buttons for them
            "drawing": forms.HiddenInput,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = Kind.choices  # without the empty choice

    def clean(self):
        cleaned = super().clean()
        highest = 60 if cleaned.get("kind") == Kind.FREEZER else 365
        if cleaned.get("soon") is not None and not 1 <= cleaned["soon"] <= highest:
            self.add_error(
                "soon",
                _("Please enter a number from 1 to %(highest)s.") % {"highest": highest},
            )
        if cleaned.get("icon") == icons.DRAWN and not cleaned.get("drawing"):
            cleaned["icon"] = ""
        return cleaned

    def clean_icon(self):
        icon = self.cleaned_data["icon"]
        return icon if icon in icons.ICONS or icon == icons.DRAWN else ""

    def clean_drawing(self):
        return icons.clean_drawing(self.cleaned_data["drawing"])


class ShelfForm(forms.ModelForm):
    class Meta:
        model = Shelf
        fields = ["name"]

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if SHELF_CODE.fullmatch(name):
            raise ValidationError(_("Please enter a name, for example “Drawer 1”."))
        others = Shelf.objects.filter(area=self.instance.area).exclude(pk=self.instance.pk)
        if name.casefold() in {other.name.casefold() for other in others}:
            raise ValidationError(_("This compartment already exists here."))
        return name


class SheetForm(forms.Form):
    """What both kinds of labels have in common."""

    sheet = forms.ChoiceField(
        label=_("Label sheet"), choices=[(key, sheet.label) for key, sheet in labels.SHEETS.items()]
    )
    start = forms.IntegerField(
        label=_("First free label on the sheet"),
        help_text=_("Counted row by row. This way you can use up a sheet you have started."),
        min_value=1,
        initial=1,
    )

    def clean(self):
        cleaned = super().clean()
        sheet = labels.SHEETS.get(cleaned.get("sheet"))
        if sheet and cleaned.get("start", 1) > sheet.count:
            message = _("Please enter a number from 1 to %(highest)s.")
            self.add_error("start", message % {"highest": sheet.count})
        return cleaned


class NumberLabelsForm(SheetForm):
    count = forms.IntegerField(label=_("How many"), min_value=1, max_value=500, initial=24)
    again = forms.IntegerField(
        label=_("Print again from number (optional)"),
        help_text=_("Leave this empty for new numbers. No number is ever given out twice."),
        min_value=1,
        max_value=999_000,
        required=False,
    )
    field_order = ["count", "sheet", "start", "again"]


class ShelfLabelsForm(SheetForm):
    shelves = forms.ModelMultipleChoiceField(
        label=_("Compartments"),
        queryset=Shelf.objects.select_related("area").order_by("area__position", "area_id", "id"),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": _("Please choose at least one compartment.")},
    )
    field_order = ["shelves", "sheet", "start"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["shelves"].label_from_instance = lambda shelf: f"{shelf.area}, {shelf}"


class ImportForm(forms.Form):
    backup = forms.FileField(
        label=_("Backup (ZIP)"),
        widget=forms.FileInput(attrs={"accept": ".zip,application/zip"}),
    )
    replace = forms.BooleanField(
        label=_("Delete the current stock and replace it with the backup"), required=True
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not Item.objects.exists():
            del self.fields["replace"]


class EmptyForm(forms.Form):
    what = forms.ChoiceField(
        label=_("What should be deleted?"),
        choices=[
            ("stock", _("Stock and history")),
            ("all", _("Also favorites and what the app knows about products")),
        ],
        widget=forms.RadioSelect,
        initial="stock",
    )
    sure = forms.BooleanField(label=_("Yes, delete this for everyone in the household"))


class FoodFactsAccountForm(forms.Form):
    plain_text = {"autocomplete": "off", "autocapitalize": "none", "spellcheck": "false"}

    user = forms.CharField(
        label=_("User name"), max_length=100, widget=forms.TextInput(attrs=plain_text)
    )
    password = forms.CharField(
        label=_("Password"),
        max_length=200,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "off"}),
    )

    def clean_user(self):
        user = self.cleaned_data["user"]
        if "@" in user:
            raise forms.ValidationError(_("Please enter the user name, not the email address."))
        return user


class ShareForm(forms.Form):
    """Exactly what is sent, apart from the barcode and the account."""

    name = forms.CharField(label=_("Name on the package"), max_length=120)
    brand = forms.CharField(label=_("Brand"), max_length=80, required=False)
    size = forms.CharField(
        label=_("Contents"),
        max_length=40,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "500 g"}),
    )
    language = forms.ChoiceField(label=_("Language on the package"), choices=all_languages)
    with_photo = forms.BooleanField(
        label=_("Send the photo too. I took it myself, and anyone may use it (CC BY-SA)."),
        required=False,
    )

    def __init__(self, *args, has_photo, **kwargs):
        super().__init__(*args, **kwargs)
        if not has_photo:
            del self.fields["with_photo"]
