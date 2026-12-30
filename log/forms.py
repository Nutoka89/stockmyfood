from django import forms
from django.utils.translation import gettext_lazy as _

from .models import LogSettings


class SettingsForm(forms.ModelForm):
    days = forms.TypedChoiceField(
        label=_("Keep for"),
        coerce=int,
        choices=[(7, _("7 days")), (30, _("30 days")), (90, _("90 days")), (365, _("1 year"))],
    )

    class Meta:
        model = LogSettings
        fields = ["level", "days"]
        labels = {"level": _("What is recorded")}


class ClearForm(forms.Form):
    sure = forms.BooleanField(label=_("Yes, delete all entries of the log"))
