"""Local production launcher; data stays outside the application bundle."""
import os, sys, socket, threading, webbrowser, time, urllib.request, json
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import uvicorn

def attach(app, folder):
    folder = Path(folder)
    if not (folder / 'index.html').is_file():
        raise RuntimeError('Chưa biên dịch giao diện. Hãy chạy npm run build.')
    @app.get('/', response_class=HTMLResponse)
    def frontend_index():
        return HTMLResponse((folder/'index.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store'})
    app.mount('/', StaticFiles(directory=folder, html=True), name='frontend')
    return app

def run():
    frozen = getattr(sys, 'frozen', False)
    base = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
    if frozen:
        home = (Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'XepTKBTHPT') if sys.platform == 'win32' else Path.home() / 'Library' / 'Application Support' / 'XepTKBTHPT'
        home.mkdir(parents=True, exist_ok=True)
        db = home / 'edu.sqlite3'
        if 'TKB_DB_PATH' not in os.environ:
            db.touch(exist_ok=True)
            os.environ['TKB_DB_PATH'] = str(db)
    db = Path(os.environ.get('TKB_DB_PATH', str(Path(__file__).parent / 'data' / 'edu.sqlite3'))).expanduser().resolve()
    if not db.is_file():
        raise RuntimeError('Không tìm thấy CSDL hiện tại: ' + str(db))
    from lifecycle408 import database_owner
    from diagnostics409 import configure_events, log
    with database_owner(db), socket.socket() as sock:
        if sys.platform != 'win32':
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(('127.0.0.1', 8766))
            sock.listen(128)
        except OSError as exc:
            raise RuntimeError('Cổng 8766 đang được sử dụng. Hãy dừng phiên chạy cũ trước.') from exc
        configure_events(db.parent)
        log.info("backend_start")
        try:
            serve(sock, base, frozen)
        except BaseException:
            log.error("backend_interrupted")
            raise
        else:
            log.info("backend_stop")

def serve(sock, base, frozen):
    import main
    folder = base / 'frontend_dist' if frozen else Path(__file__).resolve().parents[1] / 'frontend' / 'dist'
    app = attach(main.app, folder)
    from security410 import LocalBoundary
    app.add_middleware(LocalBoundary, port=sock.getsockname()[1])
    url = 'http://127.0.0.1:' + str(sock.getsockname()[1])
    def open_ready():
        for _ in range(100):
            try:
                with urllib.request.urlopen(url + '/api/version', timeout=1) as r:
                    if json.load(r).get('version') == '1.0.0-alpha.5-final.2':
                        if os.environ.get('TKB_READY_FILE'):
                            Path(os.environ['TKB_READY_FILE']).write_text(url)
                        if not os.environ.get("TKB_NO_BROWSER"):
                            webbrowser.open(url)
                        return
            except Exception: time.sleep(.2)
    print('THỜI KHÓA BIỂU hTKB v1.0.0-alpha.5-final.2:', url, '\nCSDL:', main.DB, '\nĐóng cửa sổ này để dừng phần mềm.')
    threading.Thread(target=open_ready, daemon=True).start()
    class LocalServer(uvicorn.Server):
        async def shutdown(self, sockets=None):
            import asyncio
            await asyncio.to_thread(main.cancel_solvers)
            await super().shutdown(sockets=sockets)
            await asyncio.to_thread(main.activity_gate.wait_idle)

    try:
        LocalServer(uvicorn.Config(app, host='127.0.0.1', log_level='info')).run(sockets=[sock])
    finally:
        main.cancel_solvers()
        main.activity_gate.wait_idle()

if __name__ == '__main__': run()
