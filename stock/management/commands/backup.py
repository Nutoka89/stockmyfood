from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from stock import backup


class Command(BaseCommand):
    help = "Save a backup in the data directory, the same as the button in the app."

    def add_arguments(self, parser):
        parser.add_argument(
            "--before-update",
            action="store_true",
            help="only when the database is about to be changed by a new version",
        )

    def handle(self, *, before_update, **options):
        if before_update and not self.is_outdated():
            return
        try:
            path = backup.make("before-update" if before_update else "manual")
        except backup.BackupFailed as error:
            raise CommandError(f"The backup could not be saved: {error}") from error
        self.stdout.write(f"Saved {path}")

    def is_outdated(self):
        """False for a database that is up to date or still empty."""
        executor = MigrationExecutor(connection)
        if ("stock", "0001_initial") not in executor.loader.applied_migrations:
            return False
        return bool(executor.migration_plan(executor.loader.graph.leaf_nodes()))
