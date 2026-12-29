"""Pictures of products. Those from Open Food Facts are named after the barcode, own photos after
their content, so that a browser never shows an old one from its cache."""

import base64
import binascii
import hashlib

from django.conf import settings

from .models import Contribution, Favorite, Item, Lookup, Product

JPEG_START = b"\xff\xd8\xff"
FILE_NAME = r"(?:[0-9]{8,14}|[0-9a-f]{64})\.jpg"
USERS = (Item, Product, Favorite, Contribution)


def decode_jpeg(text):
    """Raise ValueError for anything but a JPEG in base64."""
    try:
        content = base64.b64decode(str(text), validate=True)
    except binascii.Error as error:
        raise ValueError from error
    if not content.startswith(JPEG_START):
        raise ValueError
    return content


def without_metadata(content):
    """Drop place, time and camera from a JPEG. Raise ValueError if it cannot be read."""
    result, position = [JPEG_START[:2]], 2
    while content[position : position + 1] == b"\xff":
        marker = content[position + 1 : position + 2]
        if marker == b"\xda":  # the picture itself starts here
            return b"".join([*result, content[position:]])
        end = position + 2 + int.from_bytes(content[position + 2 : position + 4])
        if end < position + 4:
            break
        # APP1 to APP15 and comments. APP0 only says that this is a JPEG.
        if not b"\xe1" <= marker <= b"\xef" and marker != b"\xfe":
            result.append(content[position:end])
        position = end
    raise ValueError("not a complete JPEG")


def store_photo(content):
    name = f"{hashlib.sha256(content).hexdigest()}.jpg"
    settings.IMAGE_DIR.mkdir(exist_ok=True)
    (settings.IMAGE_DIR / name).write_bytes(content)
    return name


def read_image(name):
    try:
        return (settings.IMAGE_DIR / name).read_bytes() if name else b""
    except FileNotFoundError:
        return b""


def drop_unused(name):
    used = any(model.objects.filter(image=name).exists() for model in USERS)
    if name and not used:
        (settings.IMAGE_DIR / name).unlink(missing_ok=True)


def drop_all_unused():
    used = {""}
    for model in (*USERS, Lookup):
        used.update(model.objects.values_list("image", flat=True))
    for image in settings.IMAGE_DIR.glob("*.jpg"):
        if image.name not in used:
            image.unlink(missing_ok=True)
