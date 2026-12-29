"""The only module that talks to Claude.

`ask` takes texts and JPEG pictures and returns an Answer, like the one in local.py.
"""

import base64
import json
import logging
from dataclasses import dataclass
from datetime import date

from django.utils.translation import gettext as _

from stock.services import StockError

logger = logging.getLogger(__name__)

# US dollars per million tokens (in, out), from platform.claude.com/docs/en/about-claude/pricing
PRICES_FROM = date(2026, 12, 28)
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2, 10),
    "claude-opus-5-6": (4, 20),
}
NAMES = {
    "claude-haiku-5-5": "Haiku 5.5",
    "claude-sonnet-5-6": "Sonnet 5.6",
    "claude-opus-5-6": "Opus 5.6",
}


@dataclass(frozen=True)
class Answer:
    content: dict | None  # None: nothing usable came back
    tokens_in: int
    tokens_out: int


def call(key, action, timeout, retries):
    """Run a request and translate its errors. The key appears in no message."""
    import anthropic  # takes a while to load and is not needed without a key

    try:
        with anthropic.Anthropic(api_key=key, timeout=timeout, max_retries=retries) as client:
            return action(client)
    except anthropic.AuthenticationError:
        message = _("The Claude key is not accepted.")
    except anthropic.PermissionDeniedError:
        message = _("The Claude key may not use this model.")
    except anthropic.NotFoundError:
        message = _("This Claude model is not available for the key.")
    except anthropic.RateLimitError:
        message = _("Claude takes no more requests right now. Please try again later.")
    except anthropic.APIStatusError as error:
        logger.warning("Claude answered with status %s: %s", error.status_code, error.message)
        if error.status_code >= 500:
            message = _("Claude has a disruption right now. Please try again later.")
        else:
            message = _("Claude refused the request. Is there credit left in the Claude Console?")
    except anthropic.APIError as error:
        logger.warning("Claude did not answer: %s", type(error).__name__)
        message = _("Claude cannot be reached.")
    raise StockError(message, 502)


def check(key, model):
    """Free of charge. Raises StockError when the key does not work with the model."""
    call(key, lambda client: client.models.retrieve(model), timeout=20, retries=1)


def block(part):
    if isinstance(part, str):
        return {"type": "text", "text": part}
    data = base64.b64encode(part).decode()
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": data},
    }


def ask(key, model, parts, schema, *, max_tokens, timeout, retries=0):
    message = call(
        key,
        lambda client: client.messages.create(
            model=model,
            max_tokens=max_tokens,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": [block(part) for part in parts]}],
        ),
        timeout,
        retries,
    )
    content = None
    if message.stop_reason == "end_turn":
        try:
            content = json.loads([b.text for b in message.content if b.type == "text"][-1])
        except (IndexError, ValueError):
            logger.warning("Claude sent no valid JSON")
    else:
        logger.warning("Claude stopped early: %s", message.stop_reason)
    return Answer(
        content if isinstance(content, dict) else None,
        message.usage.input_tokens,
        message.usage.output_tokens,
    )
