from django.urls import include, path

urlpatterns = [
    path("", include("stock.urls")),
    path("", include("household.urls")),
    path("assistant/", include("assistant.urls")),
    path("log/", include("log.urls")),
]
