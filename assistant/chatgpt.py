"""The only module that talks to OpenAI. It offers the same as claude.py."""

import logging
import os
import urllib.error
from datetime import date

from django.utils.translation import gettext as _

from stock.services import StockError

from . import chat
from .claude import Answer

logger = logging.getLogger(__name__)

# US dollars per million tokens (in, out), from developers.openai.com/api/docs/models
PRICES_FROM = date(2026, 12, 28)
PRICES = {
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.2-sol": (2, 10),
    "gpt-6.3-astra": (8, 40),
}
NAMES = {
    "gpt-6-luna": "GPT-6 Luna",
    "gpt-6.2-sol": "GPT-6.2 Sol",
    "gpt-6.3-astra": "GPT-6.3 Astra",
}


def explain(status, code):
    if status == 401:
        return _("The OpenAI key is not accepted.")
    if status == 403:
        return _("The OpenAI key may not use this model.")
    if status == 404:
        return _("This ChatGPT model is not available for the key.")
    if code == "insufficient_quota":
        return _("There is no credit left at OpenAI.")
    if status == 429:
        return _("The AI service takes no more requests right now. Please try again later.")
    if status >= 500:
        return _("The AI service has a disruption right now. Please try again later.")
    return _("OpenAI refused the request.")


def call(key, path, body, timeout, retries):
    """Run a request and translate its errors. The key appears in no message."""
    url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1") + path
    for left in range(retries, -1, -1):
        try:
            return chat.request(url, body, timeout, key)
        except urllib.error.HTTPError as error:
            with error:
                code, _said = chat.error_of(error)
            if left and error.code >= 500:
                continue
            logger.warning("OpenAI answered with status %s %s", error.code, code)
            message = explain(error.code, code)
        except (OSError, ValueError) as error:
            if left:
                continue
            logger.warning("OpenAI did not answer: %s", type(error).__name__)
            message = _("The AI service cannot be reached.")
        raise StockError(message, 502)


def check(key, model):
    """Free of charge. Raises StockError when the key does not work with the model."""
    call(key, f"/models/{model}", None, timeout=20, retries=1)


def ask(key, model, parts, schema, *, max_tokens, timeout, retries=0):
    body = {
        "model": model,
        "reasoning_effort": "low",
        "max_completion_tokens": max_tokens,
        "store": False,
        **chat.question(parts, schema),
    }
    text, *tokens = chat.read(call(key, "/chat/completions", body, timeout, retries))
    return Answer(chat.parse(text), *tokens)
