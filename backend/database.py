"""SQLite connection ownership and transaction policy."""
import sqlite3
from contextlib import contextmanager

BUSY_TIMEOUT_MS = 5000

@contextmanager
def connection(path, *, uri=False, timeout_ms=BUSY_TIMEOUT_MS, foreign_keys=False, rows=False):
    """Own a connection; callers of this low-level helper control transactions."""
    c = sqlite3.connect(path, uri=uri, timeout=timeout_ms / 1000)
    try:
        if rows:
            c.row_factory = sqlite3.Row
        if foreign_keys:
            c.execute('PRAGMA foreign_keys=ON')
        yield c
    finally:
        c.close()

@contextmanager
def transaction(path):
    """Preserve legacy implicit transactions and close even on setup/commit failure."""
    with connection(path, foreign_keys=True, rows=True) as c:
        try:
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
