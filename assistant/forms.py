import re
from urllib.parse import urlsplit

from django import forms
from django.utils.formats import number_format
from django.utils.translation import gettext_lazy as _

from .providers import cost

# Tokens (in, out) of a usual request. A photo of 1568 by 1176 pixels has 56 by 42 parts.
USUAL_TOKENS = {"photo": (3700, 400), "recipe": (2500, 2000)}


class KeyForm(forms.Form):
    key = forms.CharField(
        label=_("API key"),
        max_length=260,
        # Not a password field, otherwise browsers offer to save it or fill in the wrong one.
        widget=forms.TextInput(
            attrs={
                "class": "secret",
                "autocomplete": "off",
                "autocapitalize": "none",
                "spellcheck": "false",
            }
        ),
    )

    def __init__(self, *args, provider, **kwargs):
        super().__init__(*args, **kwargs)
        self.provider = provider
        self.fields["key"].widget.attrs["placeholder"] = f"{provider.key_start}…"

    def clean_key(self):
        key = self.cleaned_data["key"]
        if not re.match(self.provider.key_pattern, key):
            text = _("This does not look like a key from %(company)s. It starts with %(start)s")
            values = {"company": self.provider.company, "start": self.provider.key_start}
            raise forms.ValidationError(text, params=values)
        return key


class ModelForm(forms.Form):
    model = forms.ChoiceField(label=_("Model"), widget=forms.RadioSelect)

    def __init__(self, *args, provider, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["model"].choices = [
            (
                model,
                _("%(name)s: %(about)s. A photo costs about %(photo)s, recipe ideas %(recipe)s.")
                % {
                    "name": provider.module.NAMES[model],
                    "about": about,
                    "photo": cents(cost(model, *USUAL_TOKENS["photo"])),
                    "recipe": cents(cost(model, *USUAL_TOKENS["recipe"])),
                },
            )
            for model, about in provider.about.items()
        ]


class OptionsForm(forms.Form):
    limit = forms.IntegerField(
        label=_("Requests per day at most"),
        min_value=0,
        max_value=9999,
        help_text=_("0 is off. Does not count for a model of your own."),
    )
    on_store = forms.BooleanField(
        label=_("Add missing details when storing"),
        required=False,
        help_text=_(
            "After a scan, brand, category and tags are looked up by themselves. That is one "
            "request for each new product. Taking a photo for it always works."
        ),
    )


class AddressForm(forms.Form):
    url = forms.CharField(
        label=_("Address"),
        max_length=200,
        widget=forms.TextInput(
            attrs={
                "inputmode": "url",
                "autocomplete": "off",
                "autocapitalize": "none",
                "spellcheck": "false",
                "placeholder": "http://192.168.1.10:11434",
            }
        ),
    )

    def clean_url(self):
        """Many programs show their address with /v1 at the end."""
        url = self.cleaned_data["url"]
        if "://" not in url:
            url = f"http://{url}"
        url = re.sub(r"(/(v1|api))?/*$", "", url)
        try:
            parts = urlsplit(url)
            valid = parts.scheme in ("http", "https") and parts.hostname and parts.port != 0
        except ValueError:
            valid = False
        if not valid or parts.query or parts.fragment or parts.username or re.search(r"\s", url):
            raise forms.ValidationError(
                _("This is not an address, for example %(example)s."),
                params={"example": "http://192.168.1.10:11434"},
            )
        if parts.hostname in ("localhost", "127.0.0.1", "::1"):
            raise forms.ValidationError(
                _(
                    "In its container the app only finds itself there. Enter the address of the "
                    "computer in your network."
                )
            )
        return url


class LocalModelForm(forms.Form):
    model = forms.ChoiceField(label=_("Model"), widget=forms.RadioSelect)

    def __init__(self, *args, models, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["model"].choices = [
            (
                m.name,
                m.name if m.vision else _("%(model)s (cannot see pictures)") % {"model": m.name},
            )
            for m in models
        ]


def cents(dollars):
    """Cents of a US dollar."""
    return f"{number_format(100 * dollars, 2 if dollars < 0.1 else 0)} ¢"
