FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Uses a throwaway data directory, the real one is only mounted later.
RUN STOCKMYFOOD_DATA_DIR=/tmp/build python manage.py collectstatic --noinput -v0 \
    && rm -r /tmp/build \
    && useradd --uid 1000 --no-create-home stockmyfood \
    && install -d -o stockmyfood -m 700 /data

ENV STOCKMYFOOD_DATA_DIR=/data
USER stockmyfood
VOLUME /data
EXPOSE 8000

HEALTHCHECK --start-period=30s --start-interval=2s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/', timeout=5)"]
CMD ["sh", "docker-start.sh"]
