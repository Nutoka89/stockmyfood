"""Which model answers: Claude or ChatGPT with a key and a daily limit, or one running at home.

The settings live in a file of their own next to the database, so no key ends up in a backup. On
hosted installations the server brings them along and the app has no page for them.
"""

import re
import threading
from dataclasses import asdict, dataclass

from django.conf import settings

from stockmyfood import private_file

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_LIMIT = 30
LOCK = threading.Lock()


@dataclass(frozen=True)
class Config:
    # "claude", "openai", "local" or "none"
    provider: str = "claude"
    key: str = ""
    model: str = DEFAULT_MODEL
    openai_key: str = ""
    openai_model: str = "gpt-6-luna"
    local_url: str = ""
    local_kind: str = ""
    local_model: str = ""
    local_vision: bool = True
    limit: int = DEFAULT_LIMIT
    on_store: bool = True  # look by itself whenever something is stored

    @property
    def is_local(self):
        return self.provider == "local"

    def is_ready(self, provider):
        ready = {"claude": self.key, "openai": self.openai_key, "local": self.local_model}
        return bool(ready.get(provider))

    @property
    def enabled(self):
        return self.is_ready(self.provider)

    @property
    def name(self):
        """What the app calls the model: "Claude", "ChatGPT", or "Gemma" for gemma4:e4b."""
        if not self.is_local:
            return "ChatGPT" if self.provider == "openai" else "Claude"
        word = re.match(r"[^\W\d_]*", self.local_model.rsplit("/", 1)[-1])[0]
        return word.capitalize() if len(word) > 2 else self.local_model


def path():
    return settings.DATA_DIR / "assistant.json"


def load():
    if settings.ASSISTANT_FROM_SERVER:
        return Config(**settings.ASSISTANT_FROM_SERVER)
    saved = private_file.read(path())
    return Config(**{name: saved[name] for name in Config.__annotations__ if name in saved})


def save(**changes):
    with LOCK:
        private_file.write(path(), asdict(load()) | changes)
