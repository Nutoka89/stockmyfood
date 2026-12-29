#!/bin/sh
# Bring the database up to date, show the setup link if needed, then serve.
set -eu
umask 077

python manage.py backup --before-update || echo "Continuing without a backup."
python manage.py migrate --noinput -v0
python manage.py setup_link

# One process with threads fits SQLite and keeps a small household small.
exec gunicorn stockmyfood.wsgi --bind 0.0.0.0:8000 --workers 1 --threads 8 --worker-tmp-dir /dev/shm \
    --no-control-socket
