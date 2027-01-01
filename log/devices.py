"""Device and browser from what the browser says about itself, for example "iPhone, Safari 26"."""

import re

from django.utils.translation import gettext as _

HOME_SCREEN = "home screen"
SYSTEMS = [
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Android"),
    ("Windows", "Windows"),
    ("CrOS", "Chromebook"),
    ("Macintosh", "Mac"),
    ("Linux", "Linux"),
]
# Most browsers also name Chrome or Safari, so the special ones come first.
BROWSERS = [
    (r"Edg(?:e|A|iOS)?/(\d+)", "Edge"),
    (r"(?:OPR|OPT)/(\d+)", "Opera"),
    (r"SamsungBrowser/(\d+)", "Samsung Internet"),
    (r"(?:Firefox|FxiOS)/(\d+)", "Firefox"),
    (r"(?:Chrome|CriOS)/(\d+)", "Chrome"),
    (r"Version/(\d+).*Safari/", "Safari"),
]


def device(agent):
    if agent.startswith("HomeAssistant/"):
        return "Home Assistant"
    if tool := re.match(r"(curl|Wget|Python-urllib|python-requests|okhttp)\b", agent):
        return tool[1]
    system = next((name for mark, name in SYSTEMS if mark in agent), "")
    for pattern, name in BROWSERS:
        if found := re.search(pattern, agent):
            return ", ".join(filter(None, [system, f"{name} {found[1]}"]))
    # Started from the home screen, iOS names no browser.
    if system in ("iPhone", "iPad") and "Mobile/" in agent:
        return f"{system}, {HOME_SCREEN}"
    return system


def device_text(name):
    if not name:
        return _("Unknown device")
    return name.replace(HOME_SCREEN, _("from the home screen"))
