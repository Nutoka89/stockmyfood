"""The protocol of OpenAI, which many programs for models at home understand too."""

import base64
import json
import logging
import urllib.request

logger = logging.getLogger(__name__)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, body=None, timeout=10, key="", handlers=()):
    """Returns the JSON object of the answer, or {} when it is none."""
    data = None if body is None else json.dumps(body).encode()
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    call = urllib.request.Request(url, data, headers)  # noqa: S310
    opener = urllib.request.build_opener(NoRedirect, *handlers)
    with opener.open(call, timeout=timeout) as response:
        try:
            content = json.load(response)
        except ValueError:
            return {}
    return content if isinstance(content, dict) else {}


def error_of(error):
    """The code and the message a server sends with an error."""
    try:
        said = json.load(error)["error"]
    except (ValueError, KeyError, TypeError, OSError):
        return "", ""
    if not isinstance(said, dict):
        return "", str(said)
    return str(said.get("code") or ""), str(said.get("message") or "")


def question(parts, schema):
    """Texts and JPEG pictures in their order, and the format of the answer."""
    content = [
        {"type": "text", "text": part}
        if isinstance(part, str)
        else {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded(part)}"}}
        for part in parts
    ]
    form = {"name": "answer", "strict": True, "schema": schema}
    return {
        "messages": [{"role": "user", "content": content}],
        "response_format": {"type": "json_schema", "json_schema": form},
    }


def encoded(picture):
    return base64.b64encode(picture).decode()


def read(reply):
    """The text of an answer, or None when it is incomplete, and its tokens."""
    choice = (reply.get("choices") or [{}])[0]
    usage = reply.get("usage") or {}
    text = None
    if choice.get("finish_reason") == "stop":
        text = (choice.get("message") or {}).get("content")
    return text, usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0


def parse(text):
    """Some models wrap their JSON in other text."""
    try:
        return json.loads(text[text.index("{") : text.rindex("}") + 1])
    except (AttributeError, TypeError, ValueError):
        logger.warning("The model sent no complete JSON")
        return None
