"""Read a backup of this app back, on the same server or on another one."""

import re
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import connection, connections, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.models import Max

from household.models import User

from .backup import DATABASE, server_id
from .images import FILE_NAME, JPEG_START
from .models import (
    Area,
    Favorite,
    Item,
    LabelCounter,
    Lookup,
    Product,
    Shelf,
    ShoppingEntry,
    Withdrawal,
)
from .openfoodfacts import MAX_IMAGE

# In the order in which they refer to each other
MODELS = (Area, Shelf, Product, ShoppingEntry, Favorite, Lookup, Item, Withdrawal)
MAX_DATABASE = 200 * 1024 * 1024
ALIAS = "restore"
LOCK = threading.Lock()


class NewerVersion(Exception):
    """The backup was made by a newer version of this app."""


def read_entry(archive, name, limit):
    with archive.open(name) as file:
        content = file.read(limit + 1)
    if len(content) > limit:
        raise ValueError("file too large")
    return content


@contextmanager
def opened(content):
    """The database from a backup as a second connection, brought up to date."""
    with LOCK, tempfile.TemporaryDirectory(dir=settings.DATA_DIR) as folder:
        path = Path(folder, DATABASE)
        path.write_bytes(content)
        # A new dictionary each time, because other threads may be going through the old one.
        before = connections.settings
        copy = {"NAME": path, "OPTIONS": {"init_command": "PRAGMA trusted_schema = OFF"}}
        connections.settings = before | {ALIAS: before["default"] | copy}
        try:
            check(connections[ALIAS])
            call_command("migrate", database=ALIAS, verbosity=0, interactive=False)
            yield
        finally:
            connections[ALIAS].close()
            del connections[ALIAS]
            connections.settings = before


def check(source):
    with source.cursor() as cursor:
        if cursor.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("damaged database")
    loader = MigrationLoader(source)
    if ("stock", "0001_initial") not in loader.applied_migrations:
        raise ValueError("not a database of this app")
    if set(loader.applied_migrations) - set(loader.disk_migrations):
        raise NewerVersion


def last_number(source, model):
    """The highest number ever given to a row, also when that row is gone."""
    with source.cursor() as cursor:
        cursor.execute("SELECT seq FROM sqlite_sequence WHERE name = %s", [model._meta.db_table])
        row = cursor.fetchone()
    return row[0] if row else 0


def never_below(model, number):
    """Numbers of deleted compartments may still be printed somewhere, so skip them."""
    table = model._meta.db_table
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO sqlite_sequence (name, seq) SELECT %s, 0 "
            "WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = %s)",
            [table, table],
        )
        cursor.execute(
            "UPDATE sqlite_sequence SET seq = max(seq, %s) WHERE name = %s", [number, table]
        )


def delete_stock():
    for model in reversed(MODELS):
        model.objects.all().delete()


def replace_stock(content, server):
    """Runs inside a transaction of the caller."""
    is_same_server = server == server_id()
    people = set(User.objects.values_list("pk", flat=True)) if is_same_server else set()
    # Codes of compartments made after the backup are already glued on, so these stay.
    newer = list(Shelf.objects.all()) if is_same_server else []
    with opened(content):
        source = connections[ALIAS]
        rows = {model: list(model.objects.using(ALIAS)) for model in MODELS}
        shelf_number = last_number(source, Shelf)
        next_label = LabelCounter.objects.using(ALIAS).aggregate(last=Max("next_number"))["last"]
    for item in rows[Item]:
        if item.added_by_id not in people:
            item.added_by_id = None
    for withdrawal in rows[Withdrawal]:
        if withdrawal.taken_by_id not in people:
            withdrawal.taken_by_id = None
    delete_stock()
    for model in MODELS:
        model.objects.bulk_create(rows[model])
    keep_shelves(newer)
    never_below(Shelf, shelf_number)
    LabelCounter.mark_used((next_label or 1) - 1)


def keep_shelves(shelves):
    areas = set(Area.objects.values_list("pk", flat=True))
    known = set(Shelf.objects.values_list("pk", flat=True))
    names = {(shelf.area_id, shelf.name.casefold()) for shelf in Shelf.objects.all()}
    Shelf.objects.bulk_create(
        shelf
        for shelf in shelves
        if shelf.pk not in known
        and shelf.area_id in areas
        and (shelf.area_id, shelf.name.casefold()) not in names
    )


def restore_images(archive, folder):
    """Unpack the pictures from this folder of the archive."""
    settings.IMAGE_DIR.mkdir(exist_ok=True)
    for entry in archive.namelist():
        if match := re.fullmatch(rf"{folder}/({FILE_NAME})", entry):
            content = read_entry(archive, entry, MAX_IMAGE)
            if content.startswith(JPEG_START):
                (settings.IMAGE_DIR / match[1]).write_bytes(content)


@transaction.atomic
def empty(also_products):
    """Storage places, compartments and the numbers of labels stay."""
    Withdrawal.objects.all().delete()
    Item.objects.all().delete()
    if also_products:
        Product.objects.all().delete()
        Favorite.objects.all().delete()
        ShoppingEntry.objects.all().delete()
        Lookup.objects.all().delete()
