"""Build a Windows-only staging copy, leaving the Mac source and database intact."""
import os, sys, shutil, subprocess, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT/'VERSION').read_text().strip()
assert VERSION == '1.0.0-alpha.5-final.2'
def call(args, cwd): subprocess.run(args, cwd=cwd, check=True)
def build():
    if sys.platform != 'win32' or sys.maxsize <= 2**32: raise SystemExit('Run on 64-bit Windows with 64-bit Python.')
    if not shutil.which('npm.cmd'): raise SystemExit('Install Node.js LTS first.')
    with tempfile.TemporaryDirectory(prefix='tkb992_') as tmp:
        stage=Path(tmp)
        for name in ('backend','frontend'):
            shutil.copytree(ROOT/name,stage/name,ignore=shutil.ignore_patterns('data','.venv','venv','node_modules','dist','__pycache__','.git','*.sqlite3','*.sqlite3-*','*.db*','*.sqlite3*','*.log','backups'))
        b,f=stage/'backend',stage/'frontend'
        for p in (b/'main.py',f/'src/apiErrors963.ts',b/'test_regression98.py',ROOT/'desktop/windows/launcher_win.py'):
            if VERSION not in p.read_text(encoding='utf-8'): raise RuntimeError('Version mismatch: '+str(p))
        if not (f/'vite.config.mjs').is_file(): raise RuntimeError('Missing shared Vite configuration')
        shutil.copy2(ROOT/'desktop/windows/launcher_win.py',b/'launcher_win.py')
        call(['cmd.exe','/d','/c','npm','ci'],f)
        call(['cmd.exe','/d','/c','npm','run','build'],f)
        bundles=list((f/'dist/assets').glob('*.js'))
        copies=sum(p.read_text(encoding='utf-8').count('ReactCurrentDispatcher:') for p in bundles)
        if copies != 1: raise RuntimeError(f'Expected one React dispatcher, found {copies}')
        call([sys.executable,'-m','venv',str(stage/'venv')],stage)
        py=str(stage/'venv/Scripts/python.exe')
        call([py,'-m','pip','install','-r',str(b/'requirements.txt'),'pyinstaller>=6.12,<7','pywebview>=5.4,<7'],b)
        call([py,'-m','PyInstaller','--noconfirm','--onedir','--windowed','--icon',str(ROOT/'desktop/windows/tkb.ico'),'--name','XepTKBTHPTAlpha','--collect-all','ortools','--collect-all','webview','--hidden-import','clr','--hidden-import','uvicorn.logging','--hidden-import','uvicorn.loops.auto','--hidden-import','uvicorn.protocols.http.auto','--hidden-import','uvicorn.protocols.websockets.auto','--hidden-import','uvicorn.lifespan.on','--add-data',str(f/'dist')+':frontend_dist','--add-data',str(b/'export82_styles.xlsx')+':.','launcher_win.py'],b)
        out=b/'dist/XepTKBTHPTAlpha'
        shutil.copy2(ROOT/'desktop/windows/HUONG_DAN.txt',out/'HUONG_DAN.txt')
        target=ROOT/'XepTKBTHPT_alpha3_Windows_x64.zip'
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for p in out.rglob('*'):
                if p.is_file(): z.write(p,Path('XepTKBTHPTAlpha')/p.relative_to(out))
        print('Created:',target)
if __name__=='__main__': build()
