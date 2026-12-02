"""Desktop shell; persistent data remains outside the installed bundle."""
import ctypes, json, os, socket, sys, threading, time, traceback, urllib.request, secrets, hmac
from pathlib import Path
import msvcrt
import uvicorn
from fastapi import HTTPException, Header
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
VERSION = '1.0.0-alpha.5-final.2'
SERVICE = 'vn.xeptkb.thpt.windows.alpha1'
HOME = Path(os.environ['LOCALAPPDATA']) / 'XepTKBTHPT-alpha1'
DB = HOME / 'edu.sqlite3'
HEADLESS = os.environ.get('TKB_NO_BROWSER') == '1'
STATE = HOME / 'desktop-session.json'
STORAGE = HOME / 'desktop-settings.json'

def message(text):
    print(text, flush=True)
    if not HEADLESS and '--quiet' not in sys.argv:
        ctypes.windll.user32.MessageBoxW(None, text, 'THỜI KHÓA BIỂU hTKB', 0x40)

def lock():
    f = (HOME / 'desktop.lock').open('a+b')
    if f.seek(0, 2) == 0: f.write(b'0'); f.flush()
    f.seek(0)
    try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError: f.close(); return None
    return f

def read_json(path, default):
    try: return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError): return default

def write_json(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, path)

def request(url):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2) as r:
        return json.load(r)

def reserve():
    # Never close a socket belonging to another application.
    for port in (8766, 0):
        s = socket.socket()
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(('127.0.0.1', port)); s.listen(128)
            return s
        except OSError: s.close()
    raise RuntimeError('Không thể mở cổng nội bộ.')

def legacy_check():
    try: info = request('http://127.0.0.1:8765/api/offline-identity')
    except Exception: return
    if os.path.normcase(info.get('db','')) == os.path.normcase(str(DB.resolve())):
        raise RuntimeError('Phiên bản cũ đang sử dụng CSDL. Hãy đóng phiên bản cũ hoặc khởi động lại Windows.')

def run():
    guard = lock()
    if '--stop' in sys.argv:
        if guard is None:
            message('Hãy đóng cửa sổ THỜI KHÓA BIỂU hTKB trước khi cập nhật hoặc gỡ cài đặt.'); return 2
        guard.close(); return 0
    if guard is None:
        message('THỜI KHÓA BIỂU hTKB đang mở. Hãy sử dụng cửa sổ hiện tại.'); return 0
    from contextlib import ExitStack
    from lifecycle408 import database_owner
    from diagnostics409 import configure_events, log
    owner = ExitStack()
    sock = None; worker = None; server = None; main = None
    try:
        legacy_check()
        sock = reserve(); url = 'http://127.0.0.1:' + str(sock.getsockname()[1])
        folder = Path(getattr(sys,'_MEIPASS',Path(__file__).parent)) / 'frontend_dist'
        index = folder / 'index.html'
        if not index.is_file(): raise RuntimeError('Thiếu giao diện đã biên dịch.')
        DB.touch(exist_ok=True)
        os.environ['TKB_DB_PATH'] = str(DB.resolve()); os.environ['TKB_SERVICE_LABEL'] = SERVICE
        owner.enter_context(database_owner(DB))
        configure_events(HOME)
        log.info("backend_start")
        import main
        if main.app.version != VERSION: raise RuntimeError('Phiên bản Backend không khớp.')
        from security410 import LocalBoundary
        main.app.add_middleware(LocalBoundary, port=sock.getsockname()[1])
        token = secrets.token_urlsafe(32)
        class LocalServer(uvicorn.Server):
            async def shutdown(self, sockets=None):
                import asyncio
                await asyncio.to_thread(main.cancel_solvers)
                await super().shutdown(sockets=sockets)
                await asyncio.to_thread(main.activity_gate.wait_idle)
        server = LocalServer(uvicorn.Config(main.app, host='127.0.0.1', log_config=None, timeout_graceful_shutdown=60))
        @main.app.get('/', response_class=HTMLResponse)
        def desktop_index():
            settings = read_json(STORAGE, {})
            payload = json.dumps(settings, ensure_ascii=True).replace('<', '\\u003c')
            script = '<script>try{const s='+payload+';for(const [k,v] of Object.entries(s))if(localStorage.getItem(k)===null)localStorage.setItem(k,v);let last="";const save=()=>{try{const body=JSON.stringify(Object.fromEntries(Object.entries(localStorage)));if(body!==last){last=body;fetch("/api/desktop-settings",{method:"POST",headers:{"Content-Type":"application/json","X-TKB-Token":'+json.dumps(token)+'},body,keepalive:true}).catch(()=>{last=""})}}catch(e){}};setInterval(save,1000);window.addEventListener("pagehide",save)}catch(e){}</script>'
            return HTMLResponse(index.read_text(encoding='utf-8').replace('<head>', '<head>'+script,1), headers={'Cache-Control':'no-store'})
        @main.app.post('/api/desktop-settings')
        def desktop_settings(values: dict[str, str], x_tkb_token: str = Header(default='')):
            if not hmac.compare_digest(token, x_tkb_token): raise HTTPException(403,'Không được phép')
            with settings_lock:
                write_json(STORAGE, values)
            return {'ok': True}
        settings_lock = threading.Lock()
        settings_route = main.app.router.routes.pop()
        main.app.router.routes.insert(0, settings_route)
        @main.app.post('/api/windows-stop')
        def stop_route(x_tkb_token: str = Header(default='')):
            if not HEADLESS or not hmac.compare_digest(token,x_tkb_token): raise HTTPException(403,'Không được phép')
            server.should_exit=True; return {'ok':True}
        routes=main.app.router.routes
        route=routes.pop(); routes.insert(0,route)
        main.app.mount('/', StaticFiles(directory=folder,html=True),name='frontend')
        worker=threading.Thread(target=server.run,kwargs={'sockets':[sock]}); worker.start()
        deadline=time.monotonic()+45
        while not server.started:
            if not worker.is_alive() or time.monotonic()>deadline: raise RuntimeError('Backend chưa sẵn sàng.')
            time.sleep(.1)
        write_json(STATE, {'url':url,'pid':os.getpid(),'version':VERSION})
        if HEADLESS:
            (HOME/'stop.token').write_text(token,encoding='ascii'); worker.join(); return 0
        import webview
        webview.settings['ALLOW_DOWNLOADS']=True
        window=webview.create_window('THỜI KHÓA BIỂU hTKB – '+VERSION,url,width=1360,height=850,min_size=(900,600),confirm_close=True)
        # Never invoke synchronous WebView JS from the native closing callback.
        # Persist changes while the window is alive, on the page's own event loop.
        webview.start(gui='edgechromium',private_mode=False,storage_path=str(HOME/'webview-profile'))
        return 0
    finally:
        if main: main.cancel_solvers()
        if server: server.should_exit=True
        if worker: worker.join()
        if sock: sock.close()
        STATE.unlink(missing_ok=True)
        if HEADLESS: (HOME/'stop.token').unlink(missing_ok=True)
        if main: main.activity_gate.wait_idle()
        interrupted = sys.exc_info()[0] is not None
        owner.__exit__(*sys.exc_info())
        log.info("backend_interrupted" if interrupted else "backend_stop")
        guard.close()

if __name__=='__main__':
    HOME.mkdir(parents=True,exist_ok=True)
    with (HOME/'backend.log').open('a',encoding='utf-8',buffering=1) as log:
        sys.stdout=sys.stderr=log
        try: raise SystemExit(run())
        except Exception as exc:
            traceback.print_exc(); message(str(exc)+'\nNhật ký: '+str(HOME/'backend.log')); raise SystemExit(1)
