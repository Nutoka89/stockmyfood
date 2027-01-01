"""Emails. Only sent when the server has been given a mail server."""

import logging
import threading

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import translation
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from .links import absolute_url, reminder_code, reset_url
from .models import LoginAttempt, User

logger = logging.getLogger(__name__)
MAX_PER_ACCOUNT = 3  # within LoginAttempt.WINDOW, so that nobody can flood a mailbox


def is_available():
    return bool(settings.EMAIL_HOST)


def send_reset_link(email, address):
    """Return False after too many requests. Nothing tells whether the account exists."""
    key = f"mail:{email.strip().lower()}"
    if not LoginAttempt.allow(key, address):
        return False
    if LoginAttempt.objects.filter(email=key[:254]).count() > MAX_PER_ACCOUNT:
        return True
    user = User.objects.filter(email=email.strip().lower()).first()
    if user:
        with translation.override(user.language or translation.get_language()):
            message = EmailMessage(
                _("New password for StockMyFood"),
                _(
                    "Hello %(name)s,\n\nwith this link you choose a new password for StockMyFood. "
                    "It is valid for 24 hours and works once:\n\n%(link)s\n\n"
                    "If you did not ask for it, you can ignore this email. Your password stays "
                    "as it is."
                )
                # Always the configured address. The one of the request could be made up.
                % {"name": user.name, "link": reset_url(user)},
                to=[user.email],
            )
        # In the background, otherwise the waiting time would tell that the account exists.
        threading.Thread(target=send, args=[message], name="mail").start()
    return True


def send_code(user, code):
    """Return False if it failed. The password was right, so the time it takes tells nothing."""
    language = user.language or translation.get_language()
    with translation.override(language):
        message = EmailMessage(
            _("%(code)s is your code for StockMyFood") % {"code": code},
            _(
                "Hello %(name)s,\n\nyour code to log in on a new device is:\n\n%(code)s\n\n"
                "It is valid for 10 minutes. If you are not logging in right now, somebody knows "
                "your password. Then choose a new one."
            )
            % {"name": user.name, "code": code},
            to=[user.email],
        )
    return send(message)


def send_reminder(user, entries, more):
    """Food to use up soon, see stock/reminder.py. Return False if it failed."""
    off = absolute_url("reminder_off", *reminder_code(user))
    with translation.override(user.language_of_reminder):
        lines = [
            f"- {entry['amount']} {entry['name']} ({entry['place']}): {entry['when']}"
            for entry in entries
        ]
        if more:
            lines.append(ngettext("and %(n)s more", "and %(n)s more", more) % {"n": more})
        message = EmailMessage(
            _("This should be used up soon"),
            _(
                "Hello %(name)s,\n\nthis should be used up soon:\n\n%(list)s\n\n"
                "To your stock: %(link)s\n\n"
                "You get this email because the weekly reminder is switched on for you. "
                "Switch it off: %(off)s"
            )
            % {
                "name": user.name,
                "list": "\n".join(lines),
                "link": absolute_url("home"),
                "off": off,
            },
            to=[user.email],
            headers={
                "List-Unsubscribe": f"<{off}>",
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            },
        )
    return send(message)


def send(message):
    try:
        message.send()
    except OSError as error:  # includes everything from smtplib
        logger.error("Email not sent: %s", type(error).__name__)
        return False
    return True
