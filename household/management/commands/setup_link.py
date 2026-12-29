from django.conf import settings
from django.core.management.base import BaseCommand

from household.links import absolute_url, setup_code
from household.models import Household


class Command(BaseCommand):
    help = "Show the link that creates the household. Prints a note once it exists."

    def handle(self, *args, **options):
        if Household.objects.exists():
            self.stdout.write("StockMyFood is set up.")
        elif settings.SETUP == "browser":
            self.stdout.write("Open StockMyFood in the browser to set it up.")
        else:
            self.stdout.write(f"Set up StockMyFood here: {absolute_url('setup', setup_code())}")
