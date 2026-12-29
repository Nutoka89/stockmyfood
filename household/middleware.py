from django.conf import settings
from django.core.exceptions import DisallowedHost
from django.http.request import split_domain_port, validate_host
from django.utils import translation

from .links import is_home_address

POLICY = "; ".join(
    [
        "default-src 'self'",
        # The barcode reader is WebAssembly. This allows compiling it, not running foreign code.
        "script-src 'self' 'wasm-unsafe-eval'",
        "img-src 'self' data: blob:",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)


def content_security_policy(get_response):
    """Browsers load and run only what this app itself delivers."""

    def middleware(request):
        response = get_response(request)
        response.headers.setdefault("Content-Security-Policy", POLICY)
        return response

    return middleware


def own_language(get_response):
    """The language somebody has chosen for their account counts more than the one of the device."""

    def middleware(request):
        if request.user.is_authenticated and request.user.language:
            translation.activate(request.user.language)
            request.LANGUAGE_CODE = translation.get_language()
        return get_response(request)

    return middleware


def known_hosts(get_response):
    """Without https, also accept plain addresses from the home network.

    Names stay limited to the configured ones. Otherwise a foreign website could point its own name
    to this machine and read along in the browser of someone at home.
    """
    names = [name for name in settings.ALLOWED_HOSTS if name != "*"]

    def middleware(request):
        host = split_domain_port(request.get_host())[0]
        if not validate_host(host, names) and not is_home_address(host):
            raise DisallowedHost(f"Unknown address: {host!r}. Add it to STOCKMYFOOD_URL.")
        return get_response(request)

    return middleware if "*" in settings.ALLOWED_HOSTS else get_response
