"""Exclusive local launcher ownership and interrupted-session checks."""
import os
import sqlite3
import logging
from pathlib import Path
from contextlib import contextmanager, closing

log = logging.getLogger(__name__)

@contextmanager
def database_owner(path):
    path = Path(path).resolve()
    # Never unlink the lock file: another process may already hold its inode.
    with open(str(path) + '.owner.lock', 'a+b') as lock:
        lock.seek(0, 2)
        if not lock.tell():
            lock.write(b'0'); lock.flush()
        lock.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError('CSDL đang được sử dụng hoặc không thể khóa độc quyền.') from exc
        marker = Path(str(path) + '.session')
        if marker.exists():
            log.warning('Phiên trước bị gián đoạn. Đang kiểm tra CSDL: %s', path)
        # Check before importing main, which initializes the schema.
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as c:
            if c.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise RuntimeError('CSDL không toàn vẹn. Hãy kiểm tra bản sao lưu; không tự động phục hồi.')
        with marker.open('w', encoding='utf-8') as f:
            f.write(str(os.getpid())); f.flush(); os.fsync(f.fileno())
        yield
        marker.unlink()
        # Closing the descriptor releases the OS lock, including on exceptions.
