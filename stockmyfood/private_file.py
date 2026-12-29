"""Files with keys and passwords. They lie next to the database, so none ends up in a backup."""

import json
import os


def read(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}


def write(path, values):
    """Replace the file in one step. Only the app itself may read it."""
    part = path.with_suffix(".new")
    descriptor = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as file:
        json.dump(values, file)
    os.replace(part, path)
