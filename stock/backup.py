"""Backups: one ZIP file each, with the stock, its history and all pictures.

They can leave the house, so they hold no accounts, no passwords and no keys. Reading them back is
in restore.py.
"""

import json
import logging
import os
import re
import sqlite3
import tempfile
import threading
import time
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext_lazy as _

from log import record

logger = logging.getLogger(__name__)

FORMAT = "stockmyfood"
DATABASE = "stockmyfood.sqlite3"
KINDS = {
    "daily": _("Automatic"),
    "manual": _("By hand"),
    "before-update": _("Before an update"),
    "before-restore": _("Before restoring"),
    "before-import": _("Before an import"),
    "before-ai": _("Before the AI made changes"),
    "before-emptying": _("Before emptying"),
}
NAME = re.compile(rf"(\d{{4}}-\d\d-\d\d_\d{{6}})_({'|'.join(KINDS)})\.zip")
KEEP_DAILY, KEEP_OTHER = 7, 10
LOCK = threading.Lock()
# Tables that are copied as they are. From people only the numbers stay, everything else is emptied.
COPIED = ("stock_", "django_migrations", "django_content_type", "auth_permission", "sqlite_")


class BackupFailed(Exception):
    """The backup could not be written, usually because the disk is full."""


@dataclass
class Backup:
    path: Path
    kind: str
    created: datetime

    @property
    def name(self):
        return self.path.name

    @property
    def title(self):
        return KINDS[self.kind]

    @property
    def size(self):
        return self.path.stat().st_size

    @property
    def entries(self):
        try:
            with zipfile.ZipFile(self.path) as archive:
                return json.loads(archive.read("info.json"))["entries"]
        except (zipfile.BadZipFile, KeyError, ValueError):
            return None


def folder():
    return settings.DATA_DIR / "backups"


def saved():
    """All backups, the newest first."""
    found = []
    for path in folder().glob("*.zip"):
        if match := NAME.fullmatch(path.name):
            created = timezone.make_aware(datetime.strptime(match[1], "%Y-%m-%d_%H%M%S"))
            found.append(Backup(path, match[2], created))
    return sorted(found, key=lambda backup: backup.name, reverse=True)


def find(name):
    return next((backup for backup in saved() if backup.name == name), None)


def server_id():
    """Tells whether a backup comes from here, without giving away the secret key."""
    return salted_hmac("stock.backup", "server").hexdigest()


def copy_database(path):
    """Copy the database without anything about people, and return the number of entries."""
    connection.ensure_connection()
    with closing(sqlite3.connect(path, isolation_level=None)) as copy:
        connection.connection.backup(copy)
        copy.execute("PRAGMA journal_mode = DELETE")
        tables = copy.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        for (table,) in tables:
            if table == "household_user":
                copy.execute(
                    "UPDATE household_user SET email = 'user' || id, name = '', password = '!', "
                    "last_login = NULL"
                )
            elif not table.startswith(COPIED):
                copy.execute(f'DELETE FROM "{table}"')  # noqa: S608
        copy.execute("VACUUM")  # deleted rows would otherwise still be in the file
        return copy.execute("SELECT count(*) FROM stock_item WHERE quantity > 0").fetchone()[0]


def make(kind):
    """Write a backup and delete the oldest ones. Call this outside of a transaction."""
    try:
        with LOCK, tempfile.TemporaryDirectory(dir=settings.DATA_DIR) as temporary:
            database, part = Path(temporary, DATABASE), Path(temporary, "part.zip")
            entries = copy_database(database)
            now = timezone.localtime()
            info = {
                "format": FORMAT,
                "created": now.isoformat(timespec="seconds"),
                "entries": entries,
                "server": server_id(),
            }
            with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("info.json", json.dumps(info))
                archive.write(database, DATABASE)
                for image in settings.IMAGE_DIR.glob("*.jpg"):
                    try:
                        archive.write(image, f"images/{image.name}", zipfile.ZIP_STORED)
                    except FileNotFoundError:
                        continue  # its product has just been deleted
            folder().mkdir(mode=0o700, exist_ok=True)
            part.chmod(0o600)
            path = folder() / f"{now:%Y-%m-%d_%H%M%S}_{kind}.zip"
            os.replace(part, path)
            delete_old()
    except (OSError, sqlite3.Error) as error:
        logger.exception("Backup failed")
        raise BackupFailed(str(error)) from error
    return path


def delete_old():
    """Many automatic backups must not push out the ones made for a reason."""
    backups = saved()
    daily = [backup for backup in backups if backup.kind == "daily"]
    other = [backup for backup in backups if backup.kind != "daily"]
    for backup in daily[KEEP_DAILY:] + other[KEEP_OTHER:]:
        backup.path.unlink(missing_ok=True)


def is_due(now, last):
    """At night from 3 o'clock. After a longer break right away."""
    if last is None or now.date() - last > timedelta(days=1):
        return True
    return now.date() != last and now.hour >= 3


def run_daily():
    last = None
    while True:
        try:
            days = [backup.created.date() for backup in saved() if backup.kind == "daily"]
            # Remember the last one, or a deleted backup would be back within minutes.
            last = max([*days, *([last] if last else [])], default=None)
            now = timezone.localtime()
            if is_due(now, last) and has_stock():
                make("daily")
                record.system("backup_daily")
                last = now.date()
        except Exception:
            logger.exception("Daily backup failed")
        finally:
            connection.close()
        time.sleep(15 * 60)


def has_stock():
    from .models import Area

    return Area.objects.exists()


def start_daily():
    """A thread of the server, so that nobody has to set up a timer."""
    threading.Thread(target=run_daily, name="daily-backup", daemon=True).start()
