from django.urls import path

from . import views

urlpatterns = [
    path("", views.log, name="log"),
    path("settings/", views.log_settings, name="log_settings"),
]
