"""JSON for the pages that use Claude or a local model."""

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from household.views import owner_required
from stock.api import json_post

from . import jobs, services


@json_post
def recognize(request, data):
    return jobs.run(lambda: {"product": services.recognize(data)})


@json_post
def suggest(request, data):
    return jobs.run(lambda: {"product": services.suggest(data)})


@json_post
def recipes(request, data):
    return jobs.run(lambda: services.recipes(data))


@require_safe
@never_cache
def details(request):
    return JsonResponse(services.overview())


@json_post
def fill(request, data):
    return jobs.run(lambda: services.fill(data))


@json_post
def fill_done(request, data):
    services.fill_done(data)
    return {}


@json_post
def recheck(request, data):
    return jobs.run(lambda: services.recheck(data))


@json_post
def decide(request, data):
    services.decide(data)
    return {}


@owner_required
@json_post
def draw(request, data):
    return jobs.run(lambda: services.draw(data))


@json_post
def job(request, data):
    return jobs.answer(data.get("job"))
