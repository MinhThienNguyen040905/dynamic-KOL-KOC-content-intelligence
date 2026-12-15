"""Coordinate local media users with the archive mover across containers."""

import os
from contextlib import contextmanager
from functools import wraps

MEDIA_LOCK = 363007


@contextmanager
def media_use():
    # Standalone development without the archive service needs no database lock.
    if os.getenv("MEDIA_ARCHIVE_ROOT"):
        from kol.db import connect

        with connect() as conn:
            conn.autocommit = True
            conn.execute("SELECT pg_advisory_lock_shared(%s)", (MEDIA_LOCK,))
            try:
                yield
            finally:
                conn.execute("SELECT pg_advisory_unlock_shared(%s)", (MEDIA_LOCK,))
    else:
        yield


def uses_media(function):
    @wraps(function)
    def guarded(*args, **kwargs):
        with media_use():
            return function(*args, **kwargs)

    return guarded
