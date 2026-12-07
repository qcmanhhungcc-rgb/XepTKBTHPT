"""Exercise install, replacement, restart and removal with isolated test data."""
import argparse
import platform
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import tempfile
import time
import urllib.request
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def launch(app, home, ready):
    ready.unlink(missing_ok=True)
    env = dict(os.environ, HOME=str(home), TKB_NO_BROWSER='1', TKB_READY_FILE=str(ready))
    p = subprocess.Popen([str(app/'Contents/MacOS/hTKB')], env=env)
    try:
        for _ in range(120):
            if p.poll() is not None:
                raise RuntimeError('Packaged backend exited early')
            if ready.is_file():
                break
            time.sleep(1)
        else:
            raise RuntimeError('Packaged backend not ready')
        base = ready.read_text().strip()
        with urllib.request.urlopen(base+'/api/offline-identity', timeout=5) as response:
            info = json.load(response)
        assert info['version'] == (ROOT/'VERSION').read_text().strip(), info
        assert Path(info['db']).resolve() == (home/'Library/Application Support/hTKB/edu.sqlite3').resolve(), info
        with urllib.request.urlopen(base+'/', timeout=5) as response:
            assert b'<html' in response.read().lower()
        p.send_signal(signal.SIGTERM)
        p.wait(timeout=60)
        assert p.returncode in (0, -signal.SIGTERM), p.returncode
        assert not Path(info['db']+'.session').exists(), 'Session marker not cleared'
    finally:
        if p.poll() is None:
            p.kill(); p.wait()


def smoke(expected_arch=None):
    arch = expected_arch or platform.machine()
    if platform.machine() != arch:
        raise RuntimeError('Smoke test must run on matching architecture')
    label = {'arm64': 'AppleSilicon', 'x86_64': 'Intel'}[arch]
    dmg = ROOT/'release_macos'/f"hTKB-{(ROOT/'VERSION').read_text().strip()}-macOS-{label}.dmg"
    with tempfile.TemporaryDirectory(prefix='htkb-smoke-') as tmp:
        root = Path(tmp)
        mount = root/'mount'
        mount.mkdir()
        subprocess.run(['hdiutil','attach',str(dmg),'-readonly','-nobrowse','-mountpoint',str(mount)],check=True)
        home = root/'home'
        home.mkdir()
        app = root/'Thời Khóa Biểu hTKB.app'
        db = home/'Library/Application Support/hTKB/edu.sqlite3'
        try:
            shutil.copytree(mount/'Thời Khóa Biểu hTKB.app', app, symlinks=True)
            from verify_arch import verify_bundle
            verify_bundle(app, arch)
            subprocess.run(['codesign','--verify','--deep','--strict',str(app)], check=True)
            launch(app, home, root/'ready')
            with closing(sqlite3.connect(db)) as c:
                c.execute('CREATE TABLE rc2_preserve(value TEXT)')
                c.execute('INSERT INTO rc2_preserve VALUES (?)', ('keep',))
                c.commit()
            before = db.read_bytes()
            shutil.rmtree(app)
            shutil.copytree(mount/'Thời Khóa Biểu hTKB.app', app, symlinks=True)
            assert db.read_bytes() == before, 'Database changed during replacement'
            launch(app, home, root/'ready')
            with closing(sqlite3.connect(db)) as c:
                assert c.execute('SELECT value FROM rc2_preserve').fetchall() == [('keep',)]
                assert c.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            before = db.read_bytes()
            shutil.rmtree(app)
            assert db.read_bytes() == before, 'Database changed during removal'
        finally:
            subprocess.run(['hdiutil','detach',str(mount)],check=True)
            log = home/'Library/Application Support/hTKB/backend.log'
            if log.exists():
                print(log.read_text(encoding='utf-8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--arch', choices=('arm64', 'x86_64'))
    smoke(parser.parse_args().arch)
