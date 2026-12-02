"""Publish verified SQLite snapshots; prune only explicitly automatic backups."""
import os
import re
import shutil
import sqlite3
import tempfile
import time
from datetime import datetime
from pathlib import Path
from database import connection

AUTO_KEEP = 30
AUTO_AGE_DAYS = 30
CORE = {'teachers', 'classes', 'slots', 'plans', 'assignments', 'projects'}
AUTO_NAME = re.compile(r'edu_auto_\d{8}_\d{6}_[0-9a-f]{8}\.sqlite3')


def verify(c):
    if [r[0] for r in c.execute('PRAGMA integrity_check')] != ['ok']:
        raise ValueError('CSDL không toàn vẹn')
    if c.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('CSDL có lỗi liên kết dữ liệu')
    if c.execute('PRAGMA user_version').fetchone()[0] not in (0, 1):
        raise ValueError('Phiên bản CSDL chưa được hỗ trợ')
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not CORE <= tables:
        raise ValueError('Không phải CSDL TKB')
    return {t: c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in sorted(CORE)}


def snapshot(source, destination, *, replace=False, before_publish=None):
    source, destination = Path(source).resolve(strict=True), Path(destination).absolute()
    if source == destination.resolve() or destination.is_symlink():
        raise ValueError('Nguồn trùng đích hoặc đích không hợp lệ')
    if destination.exists() and not replace:
        raise ValueError('Đích đã tồn tại; không ghi đè')
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Conservative estimate; not a guarantee against concurrent disk usage.
    required = 2 * (source.stat().st_size + sum(Path(str(source)+s).stat().st_size for s in ('-wal',) if Path(str(source)+s).exists())) + 1024*1024
    if shutil.disk_usage(destination.parent).free < required:
        raise ValueError('Không đủ dung lượng ổ đĩa để sao lưu an toàn')
    fd, name = tempfile.mkstemp(prefix='.tkb-backup-', suffix='.tmp', dir=destination.parent)
    os.close(fd)
    tmp = Path(name)
    deadline = time.monotonic() + 60
    def progress(status, remaining, total):
        if time.monotonic() > deadline:
            raise TimeoutError('Hết thời gian chờ sao lưu CSDL')
    try:
        with connection(source.as_uri()+'?mode=ro', uri=True) as src, connection(tmp) as dst:
            src.backup(dst, pages=128, progress=progress, sleep=.05)
            dst.execute('PRAGMA trusted_schema=OFF')
            dst.execute('PRAGMA journal_mode=DELETE')
            counts = verify(dst)
        # Windows _commit requires a writable file descriptor.
        with tmp.open('r+b') as f:
            os.fsync(f.fileno())
        if before_publish:
            before_publish()
        if replace:
            os.replace(tmp, destination)
        else:
            # Atomic no-overwrite publication on local filesystems supporting hard links.
            os.link(tmp, destination)
        return counts
    finally:
        for suffix in ('', '-journal', '-wal', '-shm'):
            Path(str(tmp)+suffix).unlink(missing_ok=True)


def prune_auto(folder, *, now=None):
    now = now or datetime.now()
    files = sorted((p for p in Path(folder).glob('edu_auto_*.sqlite3') if AUTO_NAME.fullmatch(p.name) and p.is_file() and not p.is_symlink()), key=lambda p:p.name, reverse=True)
    removed = []
    # Never prune the newest verified snapshot, even if a newer file is corrupt.
    protected = None
    for p in files:
        try:
            with connection(p.resolve().as_uri()+'?mode=ro', uri=True) as c:
                verify(c)
            protected = p
            break
        except (OSError, sqlite3.Error, ValueError):
            continue
    if protected is None:
        return removed
    for i, p in enumerate(files):
        if i == 0 or p == protected:
            continue
        try:
            created = datetime.strptime(p.name[9:24], '%Y%m%d_%H%M%S')
        except ValueError:
            continue
        if i >= AUTO_KEEP or (now-created).days >= AUTO_AGE_DAYS:
            p.unlink(missing_ok=True)
            removed.append(p.name)
    return removed
