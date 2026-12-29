"""The providers a household can use with a key of its own."""

from dataclasses import dataclass
from types import ModuleType

from django.utils.translation import gettext_lazy as _

from . import chatgpt, claude


@dataclass(frozen=True)
class Provider:
    name: str
    company: str
    module: ModuleType
    key_field: str  # in config.py
    model_field: str
    key_pattern: str
    key_start: str
    keys_url: str
    billing_url: str
    about: dict  # model: text

    def key(self, config):
        return getattr(config, self.key_field)

    def model(self, config):
        return getattr(config, self.model_field)


PROVIDERS = {
    "claude": Provider(
        name="Claude",
        company="Anthropic",
        module=claude,
        key_field="key",
        model_field="model",
        key_pattern=r"^sk-ant-[A-Za-z0-9_\-]{5,250}$",
        key_start="sk-ant-",
        keys_url="https://platform.claude.com/settings/keys",
        billing_url="https://platform.claude.com/settings/billing",
        about={
            "claude-haiku-5-5": _("fast and cheapest, recommended"),
            "claude-sonnet-5-6": _("stronger, about 20 times the price"),
            "claude-opus-5-6": _(
                "strongest, about 40 times the price, Anthropic keeps requests 30 days"
            ),
        },
    ),
    "openai": Provider(
        name="ChatGPT",
        company="OpenAI",
        module=chatgpt,
        key_field="openai_key",
        model_field="openai_model",
        key_pattern=r"^sk-(?!ant-)[A-Za-z0-9_\-]{5,250}$",
        key_start="sk-",
        keys_url="https://platform.openai.com/api-keys",
        billing_url="https://platform.openai.com/settings/organization/billing",
        about={
            "gpt-6-luna": _("fast and cheapest, recommended"),
            "gpt-6.2-sol": _("stronger, about 20 times the price"),
            "gpt-6.3-astra": _("strongest, about 80 times the price"),
        },
    ),
}


def cost(model, tokens_in, tokens_out):
    """In US dollars. A model that is no longer offered counts as 0."""
    prices = claude.PRICES | chatgpt.PRICES
    price_in, price_out = prices.get(model, (0, 0))
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000
