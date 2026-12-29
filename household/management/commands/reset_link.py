from django.core.management.base import BaseCommand, CommandError

from household.links import reset_url
from household.models import User


class Command(BaseCommand):
    help = "Show a link to choose a new password, for example when an owner is locked out."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, email, **options):
        try:
            user = User.objects.get_by_natural_key(email)
        except User.DoesNotExist as error:
            raise CommandError("There is no account with this email address.") from error
        self.stdout.write(f"Valid for 24 hours: {reset_url(user)}")
