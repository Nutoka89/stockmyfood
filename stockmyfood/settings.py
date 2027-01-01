"""One installation serves exactly one household, with its own database and its own secret key.

Everything that differs between installations comes from environment variables, see docs/install.md.
"""

import ipaddress
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("STOCKMYFOOD_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEBUG = os.environ.get("STOCKMYFOOD_DEBUG") == "1"


def load_secret_key():
    """Create the key on first start. It never leaves the data directory."""
    path = DATA_DIR / "secret_key"
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        key = path.read_text().strip()
        if not key:
            raise ImproperlyConfigured(f"{path} is empty. Delete it to create a new key.") from None
        return key
    with os.fdopen(descriptor, "w") as file:
        key = get_random_secret_key()
        file.write(key)
    return key


def split_list(name, default=""):
    return [part.strip() for part in os.environ.get(name, default).split(",") if part.strip()]


SECRET_KEY = load_secret_key()

# Every address the app is opened under, for example "https://food.example.com".
PUBLIC_URLS = [url.rstrip("/") for url in split_list("STOCKMYFOOD_URL", "http://localhost:8000")]
for _url in PUBLIC_URLS:
    if urlsplit(_url).scheme not in ("http", "https") or not urlsplit(_url).hostname:
        raise ImproperlyConfigured(f"STOCKMYFOOD_URL: {_url!r} must start with http:// or https://")
if not PUBLIC_URLS:
    raise ImproperlyConfigured("STOCKMYFOOD_URL is empty.")

ALLOWED_HOSTS = [
    # Django wants IPv6 addresses in brackets.
    f"[{host}]" if ":" in host else host
    for host in {urlsplit(url).hostname for url in PUBLIC_URLS} | {"localhost", "127.0.0.1"}
]
HTTPS_ONLY = all(url.startswith("https://") for url in PUBLIC_URLS)
if not HTTPS_ONLY:
    # At home nobody has to configure the address of the machine. "household.middleware.known_hosts"
    # narrows this down to the names above and plain addresses from the home network.
    ALLOWED_HOSTS.append("*")
CSRF_TRUSTED_ORIGINS = PUBLIC_URLS

# "browser": whoever opens the app first creates the household. "link": only with the link from the
# server, for installations that strangers can reach.
SETUP = os.environ.get("STOCKMYFOOD_SETUP") or "link"
if SETUP not in ("browser", "link"):
    raise ImproperlyConfigured('STOCKMYFOOD_SETUP must be "browser" or "link".')

# X-Forwarded-For is only believed when the request comes from one of these addresses or networks.
TRUSTED_PROXIES = [ipaddress.ip_network(p) for p in split_list("STOCKMYFOOD_TRUSTED_PROXIES")]

# The household enters its AI key in the app. With "server", a Claude key and the limit come from
# here instead, for the whole household, and the app has no page for them.
ASSISTANT_FROM_SERVER = None
if os.environ.get("STOCKMYFOOD_ASSISTANT") == "server":
    ASSISTANT_FROM_SERVER = {
        "key": os.environ.get("STOCKMYFOOD_CLAUDE_KEY", ""),
        "limit": int(os.environ.get("STOCKMYFOOD_CLAUDE_LIMIT", "5")),
    }

# Products that Open Food Facts does not know can be added there, see stock/sharing.py. Households
# enter their account in the app, unless it is set here.
FOOD_FACTS_ACCOUNT = (
    os.environ.get("STOCKMYFOOD_FOOD_FACTS_USER", ""),
    os.environ.get("STOCKMYFOOD_FOOD_FACTS_PASSWORD", ""),
)
if not any(FOOD_FACTS_ACCOUNT):
    FOOD_FACTS_ACCOUNT = None
elif not all(FOOD_FACTS_ACCOUNT):
    raise ImproperlyConfigured("STOCKMYFOOD_FOOD_FACTS_USER and _PASSWORD belong together.")
# Their test server instead of the real one, for looking up and for adding.
FOOD_FACTS_TEST = os.environ.get("STOCKMYFOOD_FOOD_FACTS_TEST") == "1"

# Only the packages of a release have this file, see package.sh.
VERSION_FILE = BASE_DIR / "VERSION"
VERSION = VERSION_FILE.read_text().strip() if VERSION_FILE.exists() else ""

SOURCE_URL = os.environ.get("STOCKMYFOOD_SOURCE_URL", "https://github.com/nutoka89/stockmyfood")

INSTALLED_APPS = [
    "household",
    "stock",
    "assistant",
    "log",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "household.middleware.known_hosts",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "log.record.middleware",
    "household.middleware.content_security_policy",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "household.access.LoginMiddleware",
    "household.middleware.own_language",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "stockmyfood.urls"
WSGI_APPLICATION = "stockmyfood.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "household.context_processors.app",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "stockmyfood.sqlite3",
        "OPTIONS": {
            # IMMEDIATE makes concurrent writers wait instead of failing half way.
            "transaction_mode": "IMMEDIATE",
            "timeout": 10,
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
        },
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "household.User"
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {"user_attributes": ("email", "name")},
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"
PASSWORD_RESET_TIMEOUT = 24 * 60 * 60

# With a mail server, people who forgot their password get a link by email. Without one, the login
# page does not offer it.
EMAIL_HOST = os.environ.get("STOCKMYFOOD_MAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("STOCKMYFOOD_MAIL_PORT") or 465)
EMAIL_HOST_USER = os.environ.get("STOCKMYFOOD_MAIL_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("STOCKMYFOOD_MAIL_PASSWORD", "")
EMAIL_USE_SSL = EMAIL_PORT == 465
EMAIL_USE_TLS = not EMAIL_USE_SSL
EMAIL_TIMEOUT = 20
DEFAULT_FROM_EMAIL = os.environ.get("STOCKMYFOOD_MAIL_FROM") or EMAIL_HOST_USER

# "1" asks for a code by email when an account logs in on a new device. Needs the mail server above.
LOGIN_CODE = os.environ.get("STOCKMYFOOD_LOGIN_CODE", "") == "1"

# Phones stay signed in for a year so that scanning starts right away.
SESSION_COOKIE_AGE = 365 * 24 * 60 * 60
SESSION_COOKIE_NAME = "stockmyfood_session"
CSRF_COOKIE_NAME = "stockmyfood_csrf"
DEVICE_COOKIE_NAME = "stockmyfood_device"
if HTTPS_ONLY:
    # "__Host-" keeps a neighbouring subdomain from planting its own cookies here.
    SESSION_COOKIE_NAME = f"__Host-{SESSION_COOKIE_NAME}"
    CSRF_COOKIE_NAME = f"__Host-{CSRF_COOKIE_NAME}"
    DEVICE_COOKIE_NAME = f"__Host-{DEVICE_COOKIE_NAME}"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_FAILURE_VIEW = "household.views.csrf_failure"
X_FRAME_OPTIONS = "DENY"

# Photos from phones, already made smaller by the app.
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
# Uploaded backups may be large, and /tmp of the container is in memory.
FILE_UPLOAD_TEMP_DIR = DATA_DIR

LANGUAGE_CODE = "en"
LANGUAGES = [("de", "Deutsch"), ("en", "English"), ("fr", "Français")]
# Pictures of products. They sit behind the login like everything else.
IMAGE_DIR = DATA_DIR / "images"

LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True
USE_TZ = True
TIME_ZONE = os.environ.get("TZ") or "Europe/Berlin"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
if "collectstatic" in sys.argv or (STATIC_ROOT / "staticfiles.json").exists():
    # In the Docker image. Every file has a checksum in its name there, so that after an update no
    # browser mixes new files with old ones from its cache.
    STORAGES["staticfiles"]["BACKEND"] = "whitenoise.storage.CompressedManifestStaticFilesStorage"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    # Refused requests are normal. Their paths may contain links that belong in no log.
    "loggers": {"django.request": {"level": "ERROR"}},
}
