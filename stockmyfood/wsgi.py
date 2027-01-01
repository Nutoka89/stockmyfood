import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "stockmyfood.settings")

application = get_wsgi_application()

from django.conf import settings  # noqa: E402  (needs the line above)
from django.db import connection  # noqa: E402

from log import record  # noqa: E402
from stock import backup, reminder, sharing  # noqa: E402

backup.start_daily()
sharing.start()
reminder.start()
if settings.VERSION:
    record.system("started_version", version=settings.VERSION)
else:
    record.system("started")
connection.close()  # this thread serves no requests, so nothing else would close it
