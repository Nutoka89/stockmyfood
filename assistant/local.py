"""The only module that talks to a model running at home.

Ollama gets its own protocol, because only there the app can choose how much text fits in. All
others (LM Studio, llama.cpp, vLLM and so on) understand the one of OpenAI.
"""

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass

from django.utils.translation import gettext as _

from stock.services import StockError

from . import chat
from .claude import Answer

logger = logging.getLogger(__name__)

OLLAMA, OPENAI = "ollama", "openai"
# Without a graphics card an answer takes minutes.
TIMEOUT = 600
# Tokens. Ollama cuts off longer requests without a word, and a change loads the model again.
CONTEXT, CONTEXT_MOST = 8192, 32768
PICTURE = 2500


@dataclass(frozen=True)
class Model:
    name: str
    vision: bool


def request(url, body=None, timeout=10):
    # Never through a proxy, it is in the same network.
    return chat.request(url, body, timeout, handlers=[urllib.request.ProxyHandler({})])


def not_reached(url):
    text = _("The local model cannot be reached at %(url)s.")
    return StockError(text % {"url": url}, 502)


def probe(url, path):
    try:
        return request(url + path)
    except urllib.error.HTTPError as error:
        error.close()
        return {}  # there is a server, but it does not know this address
    except (OSError, ValueError):
        raise not_reached(url) from None


def connect(url):
    """Find out what runs there. Returns the kind of server and its models."""
    if "version" in probe(url, "/api/version"):
        return OLLAMA, ollama_models(url)
    listed = probe(url, "/v1/models").get("data")
    if not isinstance(listed, list):
        text = _("There is a server at %(url)s, but none with a language model.")
        raise StockError(text % {"url": url}, 502)
    names = [str(model["id"]) for model in listed if isinstance(model, dict) and model.get("id")]
    # Nobody tells here whether a model sees pictures.
    return OPENAI, [Model(name, True) for name in sorted(names) if "embed" not in name.lower()]


def ollama_models(url):
    models = []
    for entry in probe(url, "/api/tags").get("models") or []:
        if entry.get("remote_host"):
            continue  # runs on the internet, although Ollama lists it
        try:
            able = request(url + "/api/show", {"model": entry["name"]}).get("capabilities")
        except (OSError, ValueError):
            continue
        if able is None or "completion" in able:
            models.append(Model(entry["name"], able is None or "vision" in able))
    return sorted(models, key=lambda model: model.name)


def fits(value, schema):
    """Not every server keeps to the schema. Knows only what prompts.py uses."""
    kind = schema.get("type")
    if kind == "object":
        return isinstance(value, dict) and all(
            name in value and fits(value[name], part)
            for name, part in schema.get("properties", {}).items()
        )
    if kind == "array":
        return isinstance(value, list) and all(fits(entry, schema["items"]) for entry in value)
    if kind == "integer":
        return type(value) is int
    if kind == "boolean":
        return type(value) is bool
    return isinstance(value, str) and value in schema.get("enum", [value])


def context_for(text, pictures, answer):
    needed = len(text) // 3 + pictures * PICTURE + answer
    size = CONTEXT
    while size < needed and size < CONTEXT_MOST:
        size *= 2
    return size


def ollama(parts, schema, max_tokens):
    text = "\n\n".join(part for part in parts if isinstance(part, str))
    pictures = [chat.encoded(part) for part in parts if isinstance(part, bytes)]
    return {
        "messages": [{"role": "user", "content": text, "images": pictures}],
        "format": schema,
        "stream": False,
        "think": False,
        "options": {
            "num_predict": max_tokens,
            "num_ctx": context_for(text, len(pictures), max_tokens),
        },
    }


def read_ollama(reply):
    text = None
    if reply.get("done_reason", "stop") == "stop":
        text = (reply.get("message") or {}).get("content")
    return text, reply.get("prompt_eval_count") or 0, reply.get("eval_count") or 0


def ask(url, kind, model, vision, parts, schema, *, max_tokens):
    if not vision:
        parts = [part for part in parts if isinstance(part, str)]
    form = json.dumps(schema, ensure_ascii=False)
    parts = [*parts, f"Antworte nur mit JSON nach diesem Schema:\n{form}"]
    if kind == OLLAMA:
        path, body = "/api/chat", ollama(parts, schema, max_tokens)
    else:
        path = "/v1/chat/completions"
        body = chat.question(parts, schema) | {"max_tokens": max_tokens}
    try:
        reply = request(url + path, {"model": model, **body}, TIMEOUT)
    except urllib.error.HTTPError as error:
        with error:
            _code, said = chat.error_of(error)
        said = " ".join(said.split())[:200] or f"HTTP {error.code}"
        logger.warning("The local model answered with status %s: %s", error.code, said)
        text = _("The local model reports an error: %(error)s")
        raise StockError(text % {"error": said}, 502) from None
    except TimeoutError:
        raise StockError(_("The local model took too long to answer."), 502) from None
    except (OSError, ValueError):
        raise not_reached(url) from None
    text, *tokens = read_ollama(reply) if kind == OLLAMA else chat.read(reply)
    content = chat.parse(text)
    if content is not None and not fits(content, schema):
        logger.warning("The local model did not keep to the schema")
        content = None
    return Answer(content, *tokens)
