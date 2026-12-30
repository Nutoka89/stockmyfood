from datetime import timedelta

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Level(models.IntegerChoices):
    """What is recorded. Every level includes the ones before it."""

    OFF = 0, _("Nothing")
    CHANGES = 1, _("Only changes")
    VISITS = 2, _("Visits and changes")
    ALL = 3, _("Everything, also single requests")


class LogSettings(models.Model):
    ONLY_ID = 1

    id = models.PositiveSmallIntegerField(primary_key=True, default=ONLY_ID, editable=False)
    level = models.PositiveSmallIntegerField(choices=Level, default=Level.VISITS)
    days = models.PositiveSmallIntegerField(default=30)

    def __str__(self):
        return f"{self.get_level_display()}, {self.days}"

    @classmethod
    def load(cls):
        return cls.objects.first() or cls()


class Entry(models.Model):
    """One thing that happened. The sentence for it is only made when somebody reads it.

    Backups leave this table out, see COPIED in stock/backup.py, and restoring does not touch it.
    """

    MAX_COUNT = 20_000

    at = models.DateTimeField(default=timezone.now)
    level = models.PositiveSmallIntegerField(choices=Level)
    event = models.CharField(max_length=30)
    details = models.JSONField(default=dict)
    failed = models.BooleanField(default=False)
    # A name and not a link to the account, so that it survives when somebody leaves.
    person = models.CharField(max_length=60, blank=True)
    device = models.CharField(max_length=60, blank=True)
    address = models.CharField(max_length=45, blank=True)
    path = models.CharField(max_length=200, blank=True)
    status = models.PositiveSmallIntegerField(default=0)
    milliseconds = models.PositiveIntegerField(default=0)
    agent = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return f"{self.event}, {self.at:%Y-%m-%d %H:%M}"

    @classmethod
    def drop_old(cls, days):
        cls.objects.filter(at__lt=timezone.now() - timedelta(days=days)).delete()
        if last := cls.objects.order_by("-pk").values_list("pk", flat=True).first():
            cls.objects.filter(pk__lte=last - cls.MAX_COUNT).delete()
