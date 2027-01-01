from django.urls import path

from . import api, views

urlpatterns = [
    path("", views.ai_settings, name="ai"),
    path("start/", views.first_ai, name="first_ai"),
    path("claude/", views.key_settings, {"name": "claude"}, name="claude"),
    path("chatgpt/", views.key_settings, {"name": "openai"}, name="chatgpt"),
    path("local/", views.local_settings, name="local"),
    path("recipes/", views.recipes, name="recipes"),
    path("details/", views.details, name="details"),
    path("api/job/", api.job, name="api_job"),
    path("api/recognize/", api.recognize, name="api_recognize"),
    path("api/date/", api.date, name="api_date"),
    path("api/suggest/", api.suggest, name="api_suggest"),
    path("api/recipes/", api.recipes, name="api_recipes"),
    path("api/details/", api.details, name="api_details"),
    path("api/fill/", api.fill, name="api_fill"),
    path("api/fill-done/", api.fill_done, name="api_fill_done"),
    path("api/recheck/", api.recheck, name="api_recheck"),
    path("api/decide/", api.decide, name="api_decide"),
    path("api/draw/", api.draw, name="api_draw"),
]
