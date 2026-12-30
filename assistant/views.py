from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from household.views import owner_required
from log.record import note
from stock.services import StockError

from . import config, local, services
from .forms import AddressForm, KeyForm, LocalModelForm, ModelForm, OptionsForm
from .providers import PROVIDERS


def settings_page(view):
    """For owners. Hosted installations have no such pages."""

    @wraps(view)
    @owner_required
    @never_cache
    def wrapper(request, **kwargs):
        if settings.ASSISTANT_FROM_SERVER:
            raise Http404
        action = request.POST.get("action", "") if request.method == "POST" else ""
        return view(request, config.load(), action, **kwargs)

    return wrapper


@owner_required
@never_cache
def first_ai(request):
    """A step of the setup. Nothing has to be chosen here."""
    if request.method == "POST" or settings.ASSISTANT_FROM_SERVER:
        return redirect("survey" if request.session.get("setting_up") else "home")
    current = config.load()
    return render(request, "assistant/first_ai.html", {"current": current, "ready": ready(current)})


def ready(current):
    return [name for name in ("claude", "openai", "local") if current.is_ready(name)]


def after_choice(request, page):
    """Back to the setup when that is where the choice was made."""
    return redirect("first_ai" if request.session.get("setting_up") else page)


@settings_page
def ai_settings(request, current, action):
    if action == "off":
        config.save(provider="none")
        note(request, "ai_off")
        messages.success(request, _("The AI is off."))
        return redirect("ai")
    form = OptionsForm(
        request.POST if action == "options" else None,
        initial={"limit": current.limit, "on_store": current.on_store},
    )
    if form.is_valid():
        config.save(**form.cleaned_data)
        note(request, "ai_options", limit=form.cleaned_data["limit"])
        messages.success(request, _("Saved."))
        return redirect("ai")
    used = services.used_today()
    context = {
        "form": form,
        "current": current,
        "ready": ready(current),
        "used": used,
        "left": max(0, current.limit - used),
        "month": services.month(),
    }
    return render(request, "assistant/settings.html", context)


@settings_page
def key_settings(request, current, action, name):
    """The key and the model of a provider."""
    provider = PROVIDERS[name]
    key, model = provider.key(current), provider.model(current)
    key_form = KeyForm(request.POST if action == "key" else None, provider=provider)
    model_form = ModelForm(
        request.POST if action == "model" else None, initial={"model": model}, provider=provider
    )
    done = ""
    if action == "remove":
        config.save(**{provider.key_field: ""})
        note(request, "ai_key_removed", name=provider.name)
        done = _("The key has been removed.")
    elif action == "use" and key:
        config.save(provider=name)
        note(request, "ai_used", name=provider.name)
        done = _("%(ai)s is in use now.") % {"ai": provider.name}
    try:
        # Whatever is new only counts once the provider has accepted it.
        if key_form.is_valid():
            key = key_form.cleaned_data["key"]
            provider.module.check(key, model)
            config.save(**{provider.key_field: key}, provider=name)
            note(request, "ai_key", name=provider.name)
            done = _("The key works and has been saved.")
        elif model_form.is_valid():
            model = model_form.cleaned_data["model"]
            if key:
                provider.module.check(key, model)
            config.save(**{provider.model_field: model})
            note(request, "ai_model", name=provider.module.NAMES[model])
            done = _("Saved.")
    except StockError as error:
        (key_form if action == "key" else model_form).add_error(None, str(error))
    if done:
        messages.success(request, done)
        return after_choice(request, request.path) if key else redirect(request.path)
    context = {
        "key_form": key_form,
        "model_form": model_form,
        "provider": provider,
        "key_end": key[-4:],
        "in_use": current.provider == name,
        "prices_from": provider.module.PRICES_FROM,
    }
    return render(request, "assistant/key.html", context)


@settings_page
def local_settings(request, current, action):
    """First the address, then one of the models found there."""
    address_form = AddressForm(
        request.POST if action == "address" else None, initial={"url": current.local_url}
    )
    url = current.local_url
    if address_form.is_bound:
        url = address_form.cleaned_data["url"] if address_form.is_valid() else ""
    kind, models = "", []
    if url:
        try:
            kind, models = local.connect(url)
        except StockError as error:
            # Bound, so that the message appears at the address.
            address_form = AddressForm({"url": url})
            address_form.add_error("url", str(error))
        else:
            if action == "address":
                if url != current.local_url:
                    config.save(local_url=url, local_kind=kind, local_model="")
                return redirect("local")
    model_form = LocalModelForm(
        request.POST if action == "model" else None,
        models=models,
        initial={"model": current.local_model},
    )
    if model_form.is_valid():
        chosen = next(m for m in models if m.name == model_form.cleaned_data["model"])
        config.save(
            provider="local",
            local_kind=kind,
            local_model=chosen.name,
            local_vision=chosen.vision,
        )
        note(request, "ai_used", name=chosen.name)
        messages.success(request, _("%(ai)s is in use now.") % {"ai": chosen.name})
        return after_choice(request, "local")
    context = {
        "address_form": address_form,
        "model_form": model_form,
        "models": models,
        "reached": bool(kind),
        "current": current,
    }
    return render(request, "assistant/local.html", context)


@require_safe
def recipes(request):
    areas = []
    for area, items in services.ingredients().items():
        names = {}
        for item in items:
            if not services.is_household(item.category):
                names.setdefault(item.name, []).append(item.pk)
        if names:
            areas.append({"area": area, "names": names})
    context = {
        "areas": areas,
        "persons": range(1, 13),
        "minutes": (15, 30, 45, 60, 90),
        "claude": services.status(),
    }
    return render(request, "assistant/recipes.html", context)


@require_safe
def details(request):
    return render(request, "assistant/details.html", {"claude": services.status()})
