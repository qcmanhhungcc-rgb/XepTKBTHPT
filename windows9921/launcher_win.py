"""Windows offline entry point; all persistent data is outside the bundle."""
import os, sys, socket, threading, time, json, secrets, hmac, urllib.request, webbrowser, traceback
from pathlib import Path
import ctypes
import uvicorn
from fastapi import HTTPException, Header
from fastapi.staticfiles import StaticFiles

VERSION = '0.9.9.2.1'
SERVICE = 'vn.xeptkb.thpt.windows'
URL = 'http://127.0.0.1:8765'
HOME = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'XepTKBTHPT'
DB = HOME / 'edu.sqlite3'
TOKEN = HOME / 'stop.token'

def message(text):
    if os.environ.get("TKB_NO_BROWSER") == "1":
        print(text); return
    ctypes.windll.user32.MessageBoxW(None, text, 'Xếp TKB THPT', 0x40)

def open_browser():
    if os.environ.get("TKB_NO_BROWSER") != "1": webbrowser.open(URL)

def request(path, **kwargs):
    req = urllib.request.Request(URL + path, **kwargs)
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=2) as response:
        return json.load(response)

def identity():
    try:
        data = request('/api/offline-identity')
        return (data.get('version') == VERSION and data.get('service') == SERVICE
                and os.path.normcase(data.get('db','')) == os.path.normcase(str(DB.resolve())))
    except Exception:
        return False

def stop():
    silent = '--quiet' in sys.argv

    def notify(text):
        print(text, flush=True)
        if not silent:
            message(text)

    def port_closed():
        from ctypes import wintypes

        class TcpRow(ctypes.Structure):
            _fields_ = [
                ("state", wintypes.DWORD),
                ("local_addr", wintypes.DWORD),
                ("local_port", wintypes.DWORD),
                ("remote_addr", wintypes.DWORD),
                ("remote_port", wintypes.DWORD),
                ("pid", wintypes.DWORD),
            ]

        try:
            get_table = ctypes.windll.iphlpapi.GetExtendedTcpTable

            get_table.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(wintypes.DWORD),
                wintypes.BOOL,
                wintypes.ULONG,
                ctypes.c_int,
                wintypes.ULONG,
            ]
            get_table.restype = wintypes.DWORD

            size = wintypes.DWORD(0)

            for _ in range(5):
                buffer = ctypes.create_string_buffer(
                    max(size.value, 4)
                )

                result = get_table(
                    buffer,
                    ctypes.byref(size),
                    False,
                    socket.AF_INET,
                    3,
                    0
                )

                if result == 122:
                    continue

                if result != 0:
                    raise OSError(
                        f'GetExtendedTcpTable error: {result}'
                    )

                count = wintypes.DWORD.from_buffer_copy(
                    buffer, 0
                ).value

                offset = ctypes.sizeof(wintypes.DWORD)
                row_size = ctypes.sizeof(TcpRow)

                if offset + count * row_size > len(buffer):
                    raise RuntimeError('Invalid TCP table size')

                for i in range(count):
                    row = TcpRow.from_buffer_copy(
                        buffer, offset + i * row_size
                    )

                    port = socket.ntohs(
                        row.local_port & 0xFFFF
                    )

                    if port == 8765 and row.state == 2:
                        print(
                            f'[STOP] Port 8765 listener PID: {row.pid}',
                            flush=True
                        )
                        return False

                print(
                    '[STOP] No TCP listener on port 8765.',
                    flush=True
                )
                return True

            raise RuntimeError('TCP table changed repeatedly')

        except Exception as exc:
            print(
                f'[STOP] TCP inspection failed: {exc!r}',
                flush=True
            )
            return False

    print('[STOP] Checking backend...', flush=True)

    if port_closed():
        print('[STOP] Backend is not running.', flush=True)
        return 0

    if not identity():
        notify(
            'Cổng 8765 đang được sử dụng bởi phiên bản '
            'khác hoặc ứng dụng khác. Hãy dừng thủ công.'
        )
        return 2

    try:
        token = TOKEN.read_text().strip()

        if not token:
            raise RuntimeError('Missing stop token')

        print('[STOP] Sending shutdown request.', flush=True)

        response = request(
            '/api/windows-stop',
            data=b'',
            headers={'X-TKB-Token': token}
        )

        if not response.get('ok'):
            raise RuntimeError('Shutdown request rejected')

    except Exception as exc:
        notify('Không thể gửi yêu cầu dừng: ' + str(exc))
        return 2

    deadline = time.monotonic() + 40

    while time.monotonic() < deadline:
        if port_closed():
            print('[STOP] Backend stopped.', flush=True)
            notify('Đã dừng phần mềm.')
            return 0

        time.sleep(0.25)

    notify('Backend chưa dừng sau 40 giây. Hãy thử lại.')
    return 2


def run():
    if '--stop' in sys.argv:
        raise SystemExit(stop())
    if identity():
        open_browser(); return
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        sock.bind(('127.0.0.1',8765)); sock.listen(128)
    except OSError:
        sock.close()
        for _ in range(20):
            if identity(): open_browser(); return
            time.sleep(.5)
        raise RuntimeError('Cổng 8765 đang được sử dụng hoặc Backend chưa sẵn sàng. Không tự động dừng tiến trình khác.')
    try:
        base = Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
        folder = base / 'frontend_dist'
        if not (folder/'index.html').is_file(): raise RuntimeError('Thiếu giao diện đã biên dịch.')
        DB.touch(exist_ok=True)
        os.environ['TKB_DB_PATH'] = str(DB.resolve())
        os.environ['TKB_SERVICE_LABEL'] = SERVICE
        import main
        if main.app.version != VERSION: raise RuntimeError('Phiên bản Backend không khớp.')
        token = secrets.token_urlsafe(32)
        TOKEN.write_text(token, encoding='ascii')
        server = uvicorn.Server(uvicorn.Config(main.app, host='127.0.0.1', log_level='info', log_config=None, timeout_graceful_shutdown=30))
        @main.app.post('/api/windows-stop')
        def stop_route(x_tkb_token: str = Header(default='')):
            if not hmac.compare_digest(x_tkb_token, token): raise HTTPException(403,'Không được phép')
            server.should_exit = True
            return {'ok': True}
        # Register the specific POST route before the generic catalog POST route.
        routes = main.app.router.routes
        stop_index = next(i for i, route in enumerate(routes)
                          if getattr(route, 'path', None) == '/api/windows-stop')
        generic_index = next(i for i, route in enumerate(routes)
                             if getattr(route, 'path', None) == '/api/{t}'
                             and 'POST' in getattr(route, 'methods', set()))
        if stop_index > generic_index:
            routes.insert(generic_index, routes.pop(stop_index))
        main.app.mount('/', StaticFiles(directory=folder, html=True), name='frontend')
        def ready():
            for _ in range(120):
                if server.should_exit: return
                if identity(): open_browser(); return
                time.sleep(.5)
            message('Backend chưa sẵn sàng. Xem backend.log trong thư mục dữ liệu.')
            server.should_exit = True
        threading.Thread(target=ready, daemon=True).start()
        server.run(sockets=[sock])
    finally:
        sock.close()
        TOKEN.unlink(missing_ok=True)

if __name__ == '__main__':
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME/'backend.log').open('a', encoding='utf-8', buffering=1) as log:
        sys.stdout = sys.stderr = log
        try: run()
        except Exception as exc:
            traceback.print_exc(file=log)
            if '--quiet' not in sys.argv: message(str(exc) + '\nNhật ký: ' + str(HOME/'backend.log'))
            raise SystemExit(1)
