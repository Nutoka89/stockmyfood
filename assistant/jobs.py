"""Answers that take longer than a reverse proxy waits.

A model at home may need minutes. After a while the browser gets the number of a job instead of
the answer, and asks for it until it is there. The app runs in one process, so memory is enough.
"""

import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait

from django.db import connection
from django.utils import translation
from django.utils.translation import gettext as _

from stock.services import StockError

from . import config

PATIENCE = 20  # seconds
KEEP = 1800
JOBS = {}  # number: (time, Future)
LOCK = threading.Lock()
WORKERS = ThreadPoolExecutor(max_workers=4, thread_name_prefix="job")


def in_thread(work, language):
    try:
        with translation.override(language):
            return work()
    finally:
        connection.close()


def run(work):
    if not config.load().is_local:
        return work()
    future = WORKERS.submit(in_thread, work, translation.get_language())
    number = secrets.token_urlsafe(16)
    with LOCK:
        for old in [n for n, (since, _f) in JOBS.items() if time.time() - since > KEEP]:
            del JOBS[old]
        JOBS[number] = time.time(), future
    return answer(number)


def answer(number):
    with LOCK:
        _since, future = JOBS.get(number, (0, None))
    if not future:
        raise StockError(_("The answer is gone. Please try again."), 404)
    if not wait([future], timeout=PATIENCE).done:
        return {"job": number}
    with LOCK:
        JOBS.pop(number, None)
    return future.result()
