"""Read-only, privacy-minimized diagnostics and bounded operational events."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sqlite3
import platform
import shutil
from importlib.metadata import version, PackageNotFoundError
from database import connection
from backup403 import verify
from migrations import VERSION, audit

log = logging.getLogger('tkb.operations')

def configure_events(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / 'operations.log', maxBytes=1024*1024, backupCount=3, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    for old in list(log.handlers):
        log.removeHandler(old); old.close()
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


def report(path, gate, app_version):
    path = Path(path).resolve()
    with gate.lock:
        activity = dict(solver_running=bool(gate.solvers), restoring=gate.restoring, closing=gate.closing)
    result = dict(version=app_version, platform=platform.system(), python=platform.python_version(), activity=activity,
                  database={'status':'unavailable','schema_target':VERSION}, backup={'status':'missing'})
    try:
        with connection(path.as_uri()+'?mode=ro', uri=True) as c:
            c.execute('BEGIN')
            r = audit(c)
            result['database'] = dict(status='error' if r['errors'] else 'warning' if r['warnings'] else 'ok', schema_version=r['version'], schema_target=VERSION, errors=len(r['errors']), warnings=len(r['warnings']))
    except (sqlite3.Error, OSError, ValueError):
        result['database']['status'] = 'error'
    try:
        files = sorted((p for p in (path.parent/'backups').glob('*.sqlite3') if p.is_file() and not p.is_symlink()), key=lambda p:p.stat().st_mtime, reverse=True)
        if files:
            result['backup']['status'] = 'error'
            with connection(files[0].resolve().as_uri()+'?mode=ro', uri=True) as c:
                c.execute('BEGIN'); verify(c)
            result['backup']['status'] = 'ok'
        result['disk_free_mib'] = shutil.disk_usage(path.parent).free // (1024*1024)
    except (sqlite3.Error, OSError, ValueError):
        result['backup']['status'] = 'error'
    try:
        result['ortools'] = version('ortools')
    except PackageNotFoundError:
        result['ortools'] = None
    return result


def install(m):
    @m.app.get('/api/system/diagnostics')
    def diagnostics():
        return report(m.DB, m.activity_gate, m.app.version)
