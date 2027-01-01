"""JSON for the pages that use Claude or a local model."""

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from household.views import owner_required
from log.record import note
from stock.api import json_post

from . import jobs, services


@json_post
def recognize(request, data):
    note(request, "ai_photo")
    return jobs.run(lambda: {"product": services.recognize(data)})


@json_post
def date(request, data):
    note(request, "ai_date")
    return jobs.run(lambda: {"date": services.read_date(data)})


@json_post
def suggest(request, data):
    note(request, "ai_suggest")
    return jobs.run(lambda: {"product": services.suggest(data)})


@json_post
def recipes(request, data):
    note(request, "ai_recipes")
    return jobs.run(lambda: services.recipes(data))


@require_safe
@never_cache
def details(request):
    return JsonResponse(services.overview())


def noted(request, answer):
    """A model at home may answer only when the page asks for the job later."""
    if count := answer.get("checked"):
        note(request, "ai_checked", count=count)
    return answer


@json_post
def fill(request, data):
    return noted(request, jobs.run(lambda: services.fill(data)))


@json_post
def fill_done(request, data):
    item = services.fill_done(data)
    note(request, "ai_gap", name=item.name)
    return {}


@json_post
def recheck(request, data):
    return noted(request, jobs.run(lambda: services.recheck(data)))


@json_post
def decide(request, data):
    chosen = services.decide(data)
    if chosen is None:
        note(request, "ai_all_rejected")
    else:
        event = "ai_accepted" if data["fields"] else "ai_rejected"
        note(request, event, name=chosen.name)
    return {}


@owner_required
@json_post
def draw(request, data):
    note(request, "ai_drawing")
    return jobs.run(lambda: services.draw(data))


@json_post
def job(request, data):
    return noted(request, jobs.answer(data.get("job")))
