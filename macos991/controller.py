"""Manage a session-scoped launchd job, independent of Finder and browser."""
import re
from launcher_config import database_path, matches as identity_matches
import fcntl, hashlib, json, os, pathlib, plistlib, subprocess, sys, time, urllib.request
root = pathlib.Path(sys.argv[1]).resolve()
state = pathlib.Path.home() / "Library/Application Support/XepTKBTHPT-alpha1"
state.mkdir(parents=True, exist_ok=True)
label = "vn.xeptkb.thpt." + hashlib.sha256(str(root).encode()).hexdigest()[:16]
domain = f"gui/{os.getuid()}"
target = domain + "/" + label
plist = state / (label + ".plist")
db = None
url = "http://127.0.0.1:8766"
version = "1.0.0-alpha.5-final.2"
def log(msg): print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)
def ctl(*args):
    return subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True)
def identity():
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url + "/api/offline-identity", timeout=1) as r:
            return json.load(r)
    except Exception: return None
def matches(info): return identity_matches(info, version, db, label)
def alert(msg):
    log(msg)
    subprocess.run(["/usr/bin/osascript", "-e", "on run argv", "-e", 'display alert "THỜI KHÓA BIỂU hTKB" message (item 1 of argv)', "-e", "end run", msg], check=False)
def manage():
    global db
    if len(sys.argv)>2 and sys.argv[2]=="stop":
        if ctl("print", target).returncode == 0:
            # Request graceful shutdown; never boot out a still-running process.
            r=ctl("kill", "SIGTERM", target)
            if r.returncode and re.search(r"^\s*pid = \d+", ctl("print", target).stdout, re.M):
                raise RuntimeError(r.stderr)
            for _ in range(240):
                status=ctl("print", target)
                if status.returncode == 0 and not re.search(r"^\s*pid = \d+", status.stdout, re.M):
                    r=ctl("bootout", target)
                    if r.returncode: raise RuntimeError(r.stderr)
                    alert("Đã dừng Backend do ứng dụng quản lý.")
                    return
                time.sleep(.5)
            raise RuntimeError("Backend chưa dừng hoàn toàn. Không ép dừng; hãy chờ và thử lại.")
        else: alert("Không có Backend do ứng dụng quản lý. Nếu chạy bằng Terminal, hãy dừng tại Terminal.")
        return
    db = database_path(root)
    if not (root/"frontend/dist/index.html").is_file(): raise RuntimeError("Chưa biên dịch Frontend.")
    if matches(identity()):
        subprocess.run(["/usr/bin/open",url],check=True); return
    if ctl("print",target).returncode == 0:
        # A previous managed job may still be starting. Never kill it automatically.
        r=ctl("kickstart",target)
        if r.returncode: raise RuntimeError(r.stderr)
        log("Existing job: kickstart requested")
    else:
        import socket
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try: sock.bind(("127.0.0.1",8766))
            except OSError: raise RuntimeError("Cổng 8766 đang bận. Dừng phiên cũ đúng cách rồi thử lại.")
        py=sys.executable
        arm=subprocess.run(["/usr/sbin/sysctl","-n","hw.optional.arm64"],capture_output=True,text=True).stdout.strip()=="1"
        cmd=(["/usr/bin/arch","-arm64"] if arm else [])+[py,"-u",str(root/"backend/launcher99.py")]
        spec={"Label":label,"ProgramArguments":cmd,"WorkingDirectory":str(root/"backend"),"RunAtLoad":True,"KeepAlive":False,"ExitTimeOut":120,"StandardOutPath":str(state/"backend.log"),"StandardErrorPath":str(state/"backend.log"),"EnvironmentVariables":{"TKB_DB_PATH":str(db),"TKB_NO_BROWSER":"1","TKB_SERVICE_LABEL":label,"PATH":"/usr/bin:/bin:/usr/sbin:/sbin"}}
        plist.write_bytes(plistlib.dumps(spec)); plist.chmod(0o600)
        r=ctl("bootstrap",domain,str(plist))
        if r.returncode: raise RuntimeError("launchd: "+r.stderr)
    for _ in range(120):
        if matches(identity()):
            log("Backend ready"); subprocess.run(["/usr/bin/open",url],check=True); return
        time.sleep(.5)
    raise RuntimeError("Backend chưa sẵn sàng. Xem backend.log; dùng ứng dụng Dừng TKB THPT trước khi thử lại.")
try:
    with open(state/"lock13","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        manage()
except Exception as exc:
    alert(str(exc)); sys.exit(1)
