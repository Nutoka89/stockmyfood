from django.db import models


class Usage(models.Model):
    """Requests and tokens of one day. Failed requests do not count."""

    day = models.DateField()
    model = models.CharField(max_length=60)
    requests = models.PositiveIntegerField(default=0)
    tokens_in = models.PositiveBigIntegerField(default=0)
    tokens_out = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["day", "model"], name="one_usage_per_day_and_model")
        ]

    def __str__(self):
        return f"{self.day}, {self.model}: {self.requests}"
