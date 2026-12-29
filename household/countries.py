"""Where the household shops. The names of products then match what the packages say."""

from django.utils.translation import get_language_info
from django.utils.translation import gettext as translate
from django.utils.translation import gettext_lazy as _

# Code: name, languages on packages
COUNTRIES = {
    "AT": (_("Austria"), ["de"]),
    "BE": (_("Belgium"), ["nl", "fr", "de"]),
    "CA": (_("Canada"), ["en", "fr"]),
    "CH": (_("Switzerland"), ["de", "fr", "it"]),
    "CZ": (_("Czechia"), ["cs"]),
    "DE": (_("Germany"), ["de"]),
    "DK": (_("Denmark"), ["da"]),
    "ES": (_("Spain"), ["es"]),
    "FI": (_("Finland"), ["fi", "sv"]),
    "FR": (_("France"), ["fr"]),
    "GB": (_("United Kingdom"), ["en"]),
    "IE": (_("Ireland"), ["en"]),
    "IT": (_("Italy"), ["it"]),
    "LU": (_("Luxembourg"), ["fr", "de"]),
    "NL": (_("Netherlands"), ["nl"]),
    "NO": (_("Norway"), ["no", "nb"]),
    "PL": (_("Poland"), ["pl"]),
    "PT": (_("Portugal"), ["pt"]),
    "SE": (_("Sweden"), ["sv"]),
    "US": (_("United States"), ["en"]),
}
USUAL = {"de": "DE", "fr": "FR"}  # the first guess for a language


def choices():
    listed = [(code, str(name)) for code, (name, _languages) in COUNTRIES.items()]
    return [("", _("Any, names in the language of the app")), *sorted(listed, key=lambda c: c[1])]


def all_languages():
    codes = {code for _name, languages in COUNTRIES.values() for code in languages}
    names = [(code, translate(get_language_info(code)["name"])) for code in codes - {"nb"}]
    return sorted(names, key=lambda language: language[1])


def package_languages(country, own):
    """Languages for product names, the best one first. `own` is the one of the person."""
    _name, languages = COUNTRIES.get(country, ("", [own]))
    return sorted(languages, key=lambda language: language != own)
