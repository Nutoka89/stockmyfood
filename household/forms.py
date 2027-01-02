from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import (
    password_validators_help_text_html,
    validate_password,
)
from django.core.exceptions import ValidationError
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from . import countries
from .access import can_be_open
from .links import client_address
from .models import (
    DAILY,
    REMINDER_DAYS,
    AccessKey,
    Household,
    Invitation,
    LoginAttempt,
    Role,
    User,
    Weekday,
)


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": _("Email address or password is wrong."),
        "too_many": _("Too many attempts. Please try again in 15 minutes."),
    }

    def clean(self):
        email = self.cleaned_data.get("username")
        if not email or not self.cleaned_data.get("password"):
            return self.cleaned_data
        address = client_address(self.request)
        if not LoginAttempt.allow(email, address):
            raise ValidationError(self.error_messages["too_many"], code="too_many")
        super().clean()
        LoginAttempt.clear(email, address)
        return self.cleaned_data


class ForgottenPasswordForm(forms.Form):
    email = forms.EmailField(
        label=_("Email address"), widget=forms.EmailInput(attrs={"autocomplete": "username"})
    )


class LoginCodeForm(forms.Form):
    code = forms.CharField(
        label=_("Code from the email"),
        max_length=20,
        widget=forms.TextInput(
            attrs={"autocomplete": "one-time-code", "inputmode": "numeric", "autofocus": True}
        ),
    )

    def clean_code(self):
        return "".join(self.cleaned_data["code"].split())


class NewUserForm(forms.ModelForm):
    """Creates an account. The role never comes from the form, only from the calling view."""

    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=password_validators_help_text_html,
    )
    password_again = forms.CharField(
        label=_("Repeat password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    field_order = ["name", "email", "password", "password_again"]

    class Meta:
        model = User
        fields = ["name", "email"]
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "username"}),
        }

    def clean_email(self):
        return self.cleaned_data["email"].lower()

    def clean_password_again(self):
        again = self.cleaned_data["password_again"]
        if again != self.cleaned_data.get("password", again):
            raise ValidationError(_("The two passwords are not the same."))
        return again

    def _post_clean(self):
        super()._post_clean()
        password = self.cleaned_data.get("password")
        if password:
            try:
                validate_password(password, self.instance)
            except ValidationError as error:
                self.add_error("password", error)

    def create(self, role, language=""):
        self.instance.role = role
        self.instance.language = language
        self.instance.set_password(self.cleaned_data["password"])
        return self.save()


class JoinForm(NewUserForm):
    """Nothing confirms this address, but codes and new passwords go there. So it is asked twice."""

    email_again = forms.EmailField(
        label=_("Repeat email address"), widget=forms.EmailInput(attrs={"autocomplete": "off"})
    )

    field_order = ["name", "email", "email_again", "password", "password_again"]

    def clean_email_again(self):
        again = self.cleaned_data["email_again"].lower()
        if again != self.cleaned_data.get("email", again):
            raise ValidationError(_("The two email addresses are not the same."))
        return again


class CountryField(forms.ChoiceField):
    def __init__(self, **kwargs):
        super().__init__(
            label=_("Where you shop"),
            choices=countries.choices,
            required=False,
            help_text=_(
                "Open Food Facts then gives product names as they are on the packages there."
            ),
            **kwargs,
        )


class SetupForm(NewUserForm):
    household_name = forms.CharField(label=_("Household name"), max_length=60)
    country = CountryField(initial=lambda: countries.USUAL.get(get_language()[:2], ""))

    open_access = forms.ChoiceField(
        label=_("Do you want to sign in to use the stock?"),
        choices=[
            ("", _("Yes, everyone has an account")),
            ("1", _("No, everyone in the home network can use it")),
        ],
        required=False,
        initial="",
        widget=forms.RadioSelect,
        help_text=_(
            "Without signing in, anyone in your network can see and change the stock. Settings, "
            "backups and people always need your account. You can change this later."
        ),
    )

    field_order = [
        "household_name",
        "country",
        "name",
        "email",
        "password",
        "password_again",
        "open_access",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not can_be_open():
            del self.fields["open_access"]


class HouseholdForm(forms.ModelForm):
    country = CountryField()

    class Meta:
        model = Household
        fields = ["name", "country"]


class AccountForm(forms.ModelForm):
    language = forms.ChoiceField(
        label=_("Language"),
        choices=[("", _("As on the device")), *settings.LANGUAGES],
        required=False,
    )
    current_password = forms.CharField(
        label=_("Current password"),
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        help_text=_("Only needed to change the email address."),
    )

    class Meta:
        model = User
        fields = ["name", "language", "email"]

    def clean_email(self):
        return self.cleaned_data["email"].lower()

    def clean(self):
        cleaned = super().clean()
        if "email" in self.changed_data and not self.instance.check_password(
            cleaned.get("current_password", "")
        ):
            self.add_error("current_password", _("Please enter your current password."))
        return cleaned


USUAL_DAY = DAILY


def describe(person):
    """For the choice of who gets the reminder."""
    day = f" ({person.get_reminder_display()})" if person.reminder is not None else ""
    return f"{person.name}, {person.email}{day}"


class ReminderForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["reminder"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reminder"].label = _("For me")
        self.fields["reminder"].choices = [
            ("", _("Never")),
            REMINDER_DAYS[0],
            (_("Once a week everything that is due"), Weekday.choices),
        ]
        # Owners also choose who else gets it, but never against the will of that person.
        others = User.objects.exclude(pk=self.instance.pk).order_by("name", "pk")
        others = list(others) if self.instance.is_owner else []
        self.refused = [person.name for person in others if person.reminder_refused]
        self.others = [person for person in others if not person.reminder_refused]
        if self.others:
            self.fields["people"] = forms.MultipleChoiceField(
                label=_("For others in the household"),
                choices=[(str(person.pk), describe(person)) for person in self.others],
                initial=[str(p.pk) for p in self.others if p.reminder is not None],
                widget=forms.CheckboxSelectMultiple,
                required=False,
                help_text=_(
                    "They get it as often as you, or daily if you do not get it. "
                    "Everyone can change that or switch it off."
                ),
            )

    def save(self, commit=True):
        day, language = self.instance.reminder, get_language()
        self.instance.switch_reminder(day, language)
        self.instance.reminder_refused = day is None
        self.switched_on, self.switched_off = [], []
        for person in self.others:
            wanted = str(person.pk) in self.cleaned_data["people"]
            if wanted == (person.reminder is not None):
                continue
            person.switch_reminder(
                (USUAL_DAY if day is None else day) if wanted else None, language
            )
            person.save()
            (self.switched_on if wanted else self.switched_off).append(person.name)
        return super().save(commit)


class InvitationForm(forms.ModelForm):
    class Meta:
        model = Invitation
        fields = ["role"]
        widgets = {"role": forms.RadioSelect}


class AccessKeyForm(forms.Form):
    name = forms.CharField(label=_("Name"), max_length=40, initial="Home Assistant")

    def clean(self):
        if AccessKey.objects.count() >= AccessKey.MAX_COUNT:
            raise forms.ValidationError(_("Delete an access you no longer need first."))
        return super().clean()


class RoleForm(forms.Form):
    role = forms.ChoiceField(label=_("Role"), choices=Role, widget=forms.RadioSelect)


class DeleteAccountForm(forms.Form):
    password = forms.CharField(
        label=_("Current password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_password(self):
        if not self.user.check_password(self.cleaned_data["password"]):
            raise ValidationError(_("This password is wrong."))
        return self.cleaned_data["password"]
