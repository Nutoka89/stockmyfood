import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models, transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.translation import gettext_lazy as _


class LastOwnerError(Exception):
    """The change would leave the household without an owner."""


class Household(models.Model):
    """The one household of this installation. A second row is refused by the database."""

    ONLY_ID = 1

    id = models.PositiveSmallIntegerField(primary_key=True, default=ONLY_ID, editable=False)
    name = models.CharField(_("Household name"), max_length=60)
    country = models.CharField(_("Where you shop"), max_length=2, blank=True)
    # While the household enters what is already frozen, storing asks for the age.
    survey = models.BooleanField(default=False)
    # The stock can be used without signing in, see access.py.
    open_access = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="only_one_household"),
        ]

    def __str__(self):
        return self.name


class Role(models.TextChoices):
    OWNER = "owner", _("Owner")
    MEMBER = "member", _("Member")


class Weekday(models.IntegerChoices):
    """Numbered like date.weekday()."""

    MONDAY = 0, _("Every Monday")
    TUESDAY = 1, _("Every Tuesday")
    WEDNESDAY = 2, _("Every Wednesday")
    THURSDAY = 3, _("Every Thursday")
    FRIDAY = 4, _("Every Friday")
    SATURDAY = 5, _("Every Saturday")
    SUNDAY = 6, _("Every Sunday")


DAILY = 7  # instead of a weekday: looked at every day, sent when something new is due
REMINDER_DAYS = [(DAILY, _("Every day, if something new is due")), *Weekday.choices]


class UserManager(BaseUserManager):
    def get_by_natural_key(self, email):
        return self.get(email=email.strip().lower())

    def create_user(self, email, name, password, role=Role.MEMBER):
        user = self.model(email=email, name=name, role=role)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    email = models.EmailField(
        _("Email address"),
        unique=True,
        error_messages={"unique": _("This email address is already in use.")},
    )
    name = models.CharField(_("Name"), max_length=60)
    role = models.CharField(_("Role"), max_length=10, choices=Role, default=Role.MEMBER)
    language = models.CharField(_("Language"), max_length=5, blank=True)  # empty: of the device
    # The day for the email about food that runs out, see stock/reminder.py. Nothing means never.
    reminder = models.PositiveSmallIntegerField(
        _("Reminder by email"), choices=REMINDER_DAYS, null=True, blank=True
    )
    # Of the device where it was switched on. An email cannot ask the device.
    reminder_language = models.CharField(max_length=5, blank=True, editable=False)
    # Switched off by the person. Then owners cannot switch it on again.
    reminder_refused = models.BooleanField(default=False, editable=False)
    reminder_done = models.DateField(null=True, editable=False)  # up to here nothing is due
    # What the emails have already named and is still due, so that the daily one names it once.
    reminder_named = models.JSONField(default=list, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=Role.values), name="known_role"),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def switch_reminder(self, day, language):
        """Nothing as the day switches it off. The caller saves."""
        self.reminder, self.reminder_language = day, language[:5]
        # Without this, a day earlier in this week would count as missed.
        yesterday = timezone.localdate() - timedelta(days=1)
        self.reminder_done = max(self.reminder_done or yesterday, yesterday)
        if day is None:
            self.reminder_named = []  # starts with everything when it is switched on again

    @property
    def language_of_reminder(self):
        return self.language or self.reminder_language or settings.LANGUAGE_CODE

    @property
    def is_owner(self):
        return self.role == Role.OWNER

    def _ensure_other_owner(self):
        if not User.objects.filter(role=Role.OWNER).exclude(pk=self.pk).exists():
            raise LastOwnerError

    @transaction.atomic
    def change_role(self, role):
        self.refresh_from_db()
        if self.is_owner and role != Role.OWNER:
            self._ensure_other_owner()
            self.invitations.all().delete()
            self.access_keys.all().delete()
        self.role = role
        self.save(update_fields=["role"])

    @transaction.atomic
    def remove(self):
        self.refresh_from_db()
        if self.is_owner:
            self._ensure_other_owner()
        self.delete()


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


class InvitationQuerySet(models.QuerySet):
    def valid(self):
        return self.filter(expires_at__gt=timezone.now())

    def for_token(self, token):
        return self.valid().filter(token_hash=hash_token(token))


class Invitation(models.Model):
    """A link that lets one person join. Only a hash is stored, using it deletes the row."""

    LIFETIME = timedelta(days=7)

    token_hash = models.CharField(max_length=64, unique=True)
    role = models.CharField(_("Role"), max_length=10, choices=Role, default=Role.MEMBER)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invitations")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    objects = InvitationQuerySet.as_manager()

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.role}, {self.expires_at:%Y-%m-%d}"

    @classmethod
    def issue(cls, created_by, role):
        """Return the new invitation and its token. The token cannot be shown again later."""
        cls.objects.filter(expires_at__lte=timezone.now()).delete()
        token = secrets.token_urlsafe(32)
        invitation = cls.objects.create(
            token_hash=hash_token(token),
            role=role,
            created_by=created_by,
            expires_at=timezone.now() + cls.LIFETIME,
        )
        return invitation, token


class LoginAttempt(models.Model):
    """Recent failed logins, kept only as long as they count towards the limit."""

    WINDOW = timedelta(minutes=15)
    MAX_PER_ACCOUNT = 10  # same account from the same address
    MAX_PER_ADDRESS = 50

    email = models.CharField(max_length=254)
    address = models.CharField(max_length=45)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"{self.address}, {self.created_at:%H:%M}"

    @classmethod
    @transaction.atomic
    def allow(cls, email, address):
        """Count this attempt before the password is checked. False means: too many."""
        email = email.strip().lower()[:254]
        cls.objects.filter(created_at__lte=timezone.now() - cls.WINDOW).delete()
        from_address = cls.objects.filter(address=address)
        if (
            from_address.count() >= cls.MAX_PER_ADDRESS
            or from_address.filter(email=email).count() >= cls.MAX_PER_ACCOUNT
        ):
            return False
        cls.objects.create(email=email, address=address)
        return True

    @classmethod
    def clear(cls, email, address):
        cls.objects.filter(email=email.strip().lower(), address=address).delete()


class LoginCode(models.Model):
    """A code that was sent by email. The browser that asked for it holds the key."""

    LIFETIME = timedelta(minutes=10)
    WINDOW = timedelta(minutes=15)
    MAX_PER_ACCOUNT = 5  # within WINDOW
    TRIES = 5

    key = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="login_codes")
    code_hash = models.CharField(max_length=64)
    tries = models.PositiveSmallIntegerField(default=TRIES)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user_id}, {self.created_at:%H:%M}"

    @staticmethod
    def hash(user, key, code):
        # With the password in it, so that a new password also ends open codes.
        value = f"{key} {code} {user.password}"
        return salted_hmac("household.code", value, algorithm="sha256").hexdigest()

    @classmethod
    @transaction.atomic
    def issue(cls, user):
        """Return the key and the code, or None after too many."""
        cls.objects.filter(created_at__lte=timezone.now() - cls.WINDOW).delete()
        if cls.objects.filter(user=user).count() >= cls.MAX_PER_ACCOUNT:
            return None
        key, code = secrets.token_urlsafe(32), f"{secrets.randbelow(1_000_000):06}"
        cls.objects.create(key=key, user=user, code_hash=cls.hash(user, key, code))
        return key, code

    @classmethod
    def open(cls, key):
        """Still waiting for the right code"""
        since = timezone.now() - cls.LIFETIME
        return cls.objects.filter(key=key, tries__gt=0, created_at__gt=since)

    @classmethod
    def use(cls, key, code):
        """Return the user if the code is right. Counted first, so that many at once do not help."""
        if not cls.open(key).update(tries=models.F("tries") - 1):
            return None
        entry = cls.objects.select_related("user").get(key=key)
        if not constant_time_compare(entry.code_hash, cls.hash(entry.user, key, code)):
            return None
        # The row stays until the end of WINDOW, because it counts towards MAX_PER_ACCOUNT.
        return (
            entry.user if cls.objects.filter(key=key, tries=entry.tries).update(tries=0) else None
        )


class AccessKey(models.Model):
    """Lets a program such as Home Assistant read the stock and work on the shopping list.

    Only a hash is stored. The key goes together with the owner who has made it.
    """

    MAX_COUNT = 10
    USED_EVERY = timedelta(minutes=10)  # not every request has to write

    name = models.CharField(_("Name"), max_length=40)
    token_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="access_keys")
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.name

    @classmethod
    def issue(cls, created_by, name):
        """Return the new key and its text. The text cannot be shown again later."""
        token = f"smf_{secrets.token_urlsafe(32)}"
        return cls.objects.create(
            name=name, created_by=created_by, token_hash=hash_token(token)
        ), token

    @classmethod
    def find(cls, token):
        key = cls.objects.filter(token_hash=hash_token(token)).first()
        now = timezone.now()
        if key and (not key.used_at or now - key.used_at > cls.USED_EVERY):
            cls.objects.filter(pk=key.pk).update(used_at=now)
        return key
