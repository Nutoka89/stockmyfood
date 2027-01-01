"""Links that people open on another device, and the address a request really came from."""

import ipaddress
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.http.request import split_domain_port
from django.urls import reverse
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def is_home_address(host):
    """True for 192.168.1.5 and the like, never for a name or an address on the internet."""
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return not address.is_global and not address.is_loopback


def absolute_url(name, *args, request=None):
    """Use the configured address that matches the request, otherwise the first one."""
    base = settings.PUBLIC_URLS[0]
    if request:
        host = request.get_host()
        if is_home_address(split_domain_port(host)[0]):
            base = f"{request.scheme}://{host}"
        base = next((url for url in settings.PUBLIC_URLS if urlsplit(url).netloc == host), base)
    return base + reverse(name, args=args)


def setup_code():
    """Derived from the secret key, so only someone with access to the server knows it."""
    return salted_hmac("household.setup", "code", algorithm="sha256").hexdigest()[:32]


def is_setup_code(code):
    return constant_time_compare(code, setup_code())


def reset_url(user, request=None):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return absolute_url("password_reset_confirm", uid, token, request=request)


def reminder_code(user):
    """For switching the reminder off without logging in. It can do nothing else."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return uid, salted_hmac(
        "household.reminder", f"{user.pk} {user.email}", algorithm="sha256"
    ).hexdigest()


def client_address(request):
    """The sender's address. IPv6 is cut to /64, because one line owns that whole range."""
    try:
        address = ipaddress.ip_address(request.META.get("REMOTE_ADDR", ""))
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")
        # Walk back through our own proxies. Anything further left could be made up.
        while forwarded and any(address in network for network in settings.TRUSTED_PROXIES):
            address = ipaddress.ip_address(forwarded.pop().strip())
    except ValueError:
        return "unknown"
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    if address.version == 6:
        address = ipaddress.ip_network((address, 64), strict=False).network_address
    return str(address)
