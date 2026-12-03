"""Mount the DMG, copy the app and test the frozen backend with isolated HOME."""
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def smoke():
    dmg, = (ROOT/'release_macos').glob('*.dmg')
    with tempfile.TemporaryDirectory(prefix='htkb-smoke-') as tmp:
        root = Path(tmp)
        mount = root/'mount'
        mount.mkdir()
        subprocess.run(['hdiutil','attach',str(dmg),'-readonly','-nobrowse','-mountpoint',str(mount)],check=True)
        try:
            app = root/'hTKB.app'
            shutil.copytree(mount/'hTKB.app',app,symlinks=True)
        finally:
            subprocess.run(['hdiutil','detach',str(mount)],check=True)
        home = root/'home'
        home.mkdir()
        ready = root/'ready'
        env = dict(os.environ, HOME=str(home), TKB_NO_BROWSER='1', TKB_READY_FILE=str(ready))
        p = subprocess.Popen([str(app/'Contents/MacOS/hTKB')],env=env)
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
            with urllib.request.urlopen(base+'/api/offline-identity',timeout=5) as response:
                info = json.load(response)
            assert info['version'] == (ROOT/'VERSION').read_text().strip(), info
            assert Path(info['db']).resolve() == (home/'Library/Application Support/hTKB/edu.sqlite3').resolve(), info
            with urllib.request.urlopen(base+'/',timeout=5) as response:
                assert b'<html' in response.read().lower()
            p.send_signal(signal.SIGTERM)
            p.wait(timeout=60)
            assert p.returncode in (0,-signal.SIGTERM), p.returncode
            assert not Path(info['db']+'.session').exists(), 'Session marker not cleared'
        finally:
            if p.poll() is None:
                p.kill(); p.wait()
            log = home/'Library/Application Support/hTKB/backend.log'
            if log.exists():
                print(log.read_text(encoding='utf-8'))


if __name__ == '__main__':
    smoke()
