"""A code by email for logins on devices that an account has not used before.

A device is known by a signed cookie. It stays when somebody logs out, alone it opens nothing, and a
new password makes it worthless. Whoever used a link for a new password is known as well, so that a
link from the server also helps when no email arrives.
"""

from django.conf import settings
from django.core import signing
from django.utils.crypto import constant_time_compare, salted_hmac

from . import mail

MAX_ACCOUNTS = 10  # on one device
SALT = "household.device"


def is_code_needed(request, user):
    return settings.LOGIN_CODE and mail.is_available() and not is_known(request, user)


def mark(user):
    return salted_hmac(SALT, f"{user.pk} {user.password}", algorithm="sha256").hexdigest()[:32]


def marks(request):
    try:
        found = signing.loads(
            request.COOKIES.get(settings.DEVICE_COOKIE_NAME, ""),
            salt=SALT,
            max_age=settings.SESSION_COOKIE_AGE,
        )
    except signing.BadSignature:
        return []
    return [str(entry) for entry in found]


def is_known(request, user):
    return any(constant_time_compare(entry, mark(user)) for entry in marks(request))


def remember(request, response, user):
    if settings.LOGIN_CODE:
        own = mark(user)
        entries = [own, *(entry for entry in marks(request) if entry != own)][:MAX_ACCOUNTS]
        response.set_cookie(
            settings.DEVICE_COOKIE_NAME,
            signing.dumps(entries, salt=SALT),
            max_age=settings.SESSION_COOKIE_AGE,
            secure=settings.SESSION_COOKIE_SECURE,
            httponly=True,
            samesite="Lax",
        )
    return response
