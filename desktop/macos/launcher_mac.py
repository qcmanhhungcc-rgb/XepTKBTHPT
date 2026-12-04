"""Standalone macOS application; no source checkout or external Python needed."""
import os
import socket
import signal
from contextlib import contextmanager
import sys
import threading
import time
import traceback
from pathlib import Path

VERSION = '1.0.0-rc.2'
SERVICE = 'vn.xeptkb.thpt.macos.rc1'


def run(home):
    import uvicorn
    from lifecycle408 import database_owner
    from diagnostics409 import configure_events, log
    from launcher99 import attach
    from security410 import LocalBoundary
    db = home / 'edu.sqlite3'
    db.touch(exist_ok=True)
    os.environ['TKB_DB_PATH'] = str(db.resolve())
    os.environ['TKB_SERVICE_LABEL'] = SERVICE
    with database_owner(db), socket.socket() as sock:
        configure_events(home)
        import main
        if main.app.version != VERSION:
            raise RuntimeError('Phiên bản Backend không khớp.')
        sock.bind(('127.0.0.1', 0))
        sock.listen(128)
        port = sock.getsockname()[1]
        folder = Path(sys._MEIPASS) / 'frontend_dist'
        app = attach(main.app, folder)
        app.add_middleware(LocalBoundary, port=port)
        class LocalServer(uvicorn.Server):
            @contextmanager
            def capture_signals(self):
                if threading.current_thread() is not threading.main_thread():
                    yield
                    return
                previous = signal.signal(signal.SIGTERM, self.handle_exit)
                previous_int = signal.signal(signal.SIGINT, self.handle_exit)
                try:
                    yield
                finally:
                    signal.signal(signal.SIGTERM, previous)
                    signal.signal(signal.SIGINT, previous_int)

            async def shutdown(self, sockets=None):
                import asyncio
                await asyncio.to_thread(main.cancel_solvers)
                await super().shutdown(sockets=sockets)
                await asyncio.to_thread(main.activity_gate.wait_idle)
        server = LocalServer(uvicorn.Config(app, host='127.0.0.1', log_config=None))
        url = f'http://127.0.0.1:{port}'
        log.info('backend_start')
        try:
            if os.environ.get('TKB_NO_BROWSER') == '1':
                def ready():
                    while not server.started and not server.should_exit:
                        time.sleep(.1)
                    if server.started:
                        Path(os.environ['TKB_READY_FILE']).write_text(url, encoding='utf-8')
                threading.Thread(target=ready, daemon=True).start()
                server.run(sockets=[sock])
            else:
                import webview
                worker = threading.Thread(target=server.run, kwargs={'sockets':[sock]})
                worker.start()
                try:
                    deadline = time.monotonic() + 45
                    while not server.started:
                        if not worker.is_alive() or time.monotonic() > deadline:
                            raise RuntimeError('Backend chưa sẵn sàng.')
                        time.sleep(.1)
                    webview.settings['ALLOW_DOWNLOADS'] = True
                    webview.create_window('THỜI KHÓA BIỂU hTKB – '+VERSION, url, width=1360, height=850, min_size=(900,600), confirm_close=True)
                    webview.start(gui='cocoa', private_mode=False, storage_path=str(home/'webview-profile'))
                finally:
                    main.cancel_solvers()
                    server.should_exit = True
                    worker.join()
        finally:
            main.cancel_solvers()
            main.activity_gate.wait_idle()
        log.info('backend_stop')


if __name__ == '__main__':
    # Separate from development databases. Existing files are never replaced.
    home = Path.home() / 'Library' / 'Application Support' / 'hTKB'
    home.mkdir(parents=True, exist_ok=True)
    with (home/'backend.log').open('a', encoding='utf-8', buffering=1) as stream:
        sys.stdout = sys.stderr = stream
        try:
            run(home)
        except Exception as exc:
            traceback.print_exc()
            if os.environ.get('TKB_NO_BROWSER') != '1':
                import subprocess
                subprocess.run(['/usr/bin/osascript','-e','on run argv','-e','display alert "THỜI KHÓA BIỂU hTKB" message (item 1 of argv)','-e','end run',str(exc)], check=False)
            raise SystemExit(1)
