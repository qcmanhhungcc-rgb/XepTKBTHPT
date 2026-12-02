from pathlib import Path
from contextlib import closing
import shutil, sqlite3, hashlib, sys, subprocess, os
BASE=Path.home()/'Downloads/TKB_v090'
DEST=Path.home()/'Downloads/TKB_v100'
PATCH=Path(__file__).resolve().parents[1]
CHECKS={'backend/main.py': '7df142728e6c699bd634b5b7ea3f7ba3fe966667dc7fcadc1b3f0877ac40c30f', 'backend/launcher99.py': '4d2749f1cad42e61ccb78639e0ecde4dae5e7722f79a4f605861eedecc28848d', 'backend/backup97.py': '1ea4fd2efac427fb0fd34ab18f2331c6017daa92d2093b3b1f16437ef976cde9', 'backend/test_regression98.py': '1ba1cc6ae8abf17b032300181ed751a6d9018df12c950ecbbc2eabc958ec4ba1', 'frontend/src/Output.tsx': '4397b90644aa520d541c20e1ed9bae756625669ff1ecdbd2a210ae385df557b2', 'frontend/src/apiErrors963.ts': 'c3d8313ab9ad9a83854250d008e18fce5009b91a3ddef3eb630b665012e67840', 'frontend/vite.config.mjs': '0108a7b38e42d034ae1e0885cdce3527a7c03accf777cb9184f09657b89f077e', 'macos991/controller.py': 'fad67b1f32d4d68d17c5fec480bc543b6d237a5db099eedc0609bc8c2aba7b8a', 'macos991/StartTKB': '9103415c0f5329c33a1b9333e9dfa8a3b14ac931f7ffd527cf0f7f3758358085', 'TaoUngDungMac.command': '1c5855d54dcca512c3cf3437880241f9548530087699e3ebd41ffe8c7c754850', 'ChayOffline.command': 'a75fec0c349096f765a3a2bf3b1e856eefb2960c54df0a2c1fa64ade01d5f1e6'}
if DEST.exists(): raise SystemExit('Thư mục TKB_v100 đã tồn tại; không ghi đè.')
for n,h in CHECKS.items():
 if hashlib.sha256((BASE/n).read_bytes()).hexdigest()!=h: raise SystemExit('Mã nguồn khác bản nền: '+n)
ignore=shutil.ignore_patterns('data','.venv','venv','node_modules','dist','__pycache__','.git','*.sqlite3*','*.db*','*.log','.DS_Store','backups')
DEST.mkdir()
for n in ('backend','frontend','macos991'):
 shutil.copytree(BASE/n,DEST/n,ignore=ignore)
for n in ('TaoUngDungMac.command','ChayOffline.command'):
 shutil.copy2(BASE/n,DEST/n)
for n in ('VERSION','README.md','.gitignore'):
 shutil.copy2(PATCH/n,DEST/n)
for n in ('scripts','desktop'):
 shutil.copytree(PATCH/n,DEST/n)
(DEST/'backend/data').mkdir()
with closing(sqlite3.connect((BASE/'backend/data/edu.sqlite3').as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(DEST/'backend/data/edu.sqlite3')) as dst:
 src.backup(dst)
 assert dst.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
# isolate alpha service, browser origin, logs and application identifiers
for n in ('backend/launcher99.py','macos991/controller.py'):
 p=DEST/n;s=p.read_text().replace('8765','8766');p.write_text(s)
p=DEST/'macos991/controller.py';s=p.read_text().replace('XepTKBTHPT-local','XepTKBTHPT-alpha1').replace('log("Job already registered; waiting for readiness")','r=ctl("kickstart",target)\n        if r.returncode: raise RuntimeError(r.stderr)\n        log("Existing job: kickstart requested")');p.write_text(s)
p=DEST/'macos991/StartTKB';p.write_text(p.read_text().replace('XepTKBTHPT-local','XepTKBTHPT-alpha1'))
p=DEST/'backend/launcher99.py';s=p.read_text().replace('from fastapi.staticfiles import StaticFiles','from fastapi.staticfiles import StaticFiles\nfrom fastapi.responses import HTMLResponse').replace("    app.mount('/',", "    @app.get('/', response_class=HTMLResponse)\n    def frontend_index():\n        return HTMLResponse((folder/'index.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store'})\n    app.mount('/',");p.write_text(s)
p=DEST/'TaoUngDungMac.command';s=p.read_text().replace('vn.xeptkb.thpt.local','vn.xeptkb.thpt.alpha1').replace('vn.xeptkb.thpt.stop','vn.xeptkb.thpt.alpha1.stop').replace('0.9.9.1.4','1.0.0').replace('Xếp TKB THPT.app','Xếp TKB THPT Alpha.app').replace('Dừng TKB THPT.app','Dừng TKB THPT Alpha.app');p.write_text(s)
subprocess.run([sys.executable,str(DEST/'scripts/sync_version.py')],check=True)
print('Đã tạo mã nguồn thử nghiệm và bản sao CSDL:',DEST)
