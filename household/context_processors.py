from django.conf import settings

from .models import Household


def app(request):
    return {
        "household": Household.objects.first(),
        "languages": settings.LANGUAGES,
        "version": settings.VERSION,
        "source_url": settings.SOURCE_URL,
    }
