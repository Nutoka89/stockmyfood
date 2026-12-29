import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "stockmyfood.settings")

application = get_wsgi_application()

from stock import backup, sharing  # noqa: E402  (needs the line above)

backup.start_daily()
sharing.start()
