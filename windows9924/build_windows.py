"""Build a Windows-only staging copy, leaving the Mac source and database intact."""
import os, sys, shutil, subprocess, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OLD, NEW = '0.9.9.1.3', '0.9.9.2.4'
def call(args, cwd): subprocess.run(args, cwd=cwd, check=True)
def build():
    if sys.platform != 'win32' or sys.maxsize <= 2**32: raise SystemExit('Run on 64-bit Windows with 64-bit Python.')
    if not shutil.which('npm.cmd'): raise SystemExit('Install Node.js LTS first.')
    with tempfile.TemporaryDirectory(prefix='tkb992_') as tmp:
        stage=Path(tmp)
        for name in ('backend','frontend'):
            shutil.copytree(ROOT/name,stage/name,ignore=shutil.ignore_patterns('data','.venv','venv','node_modules','dist','__pycache__','.git','*.sqlite3','*.sqlite3-*','*.db'))
        b,f=stage/'backend',stage/'frontend'
        for p in (b/'main.py',f/'src/apiErrors963.ts',b/'test_regression98.py'):
            s=p.read_text(encoding='utf-8')
            if OLD not in s: raise RuntimeError('Unexpected source version: '+str(p))
            p.write_text(s.replace(OLD,NEW),encoding='utf-8')
        output=f/'src/Output.tsx'
        text=output.read_text(encoding='utf-8')
        old='<label key={k}><input type="checkbox" disabled={!allowed(k)}'
        new='<label key={k} style={{display:"flex",flexDirection:"row",alignItems:"center",justifyContent:"flex-start",gap:8,minWidth:0}}><input type="checkbox" style={{width:16,height:16,minWidth:16,flex:"0 0 16px",margin:0}} disabled={!allowed(k)}'
        if text.count(old)!=1: raise RuntimeError('Unexpected Output.tsx checkbox layout')
        output.write_text(text.replace(old,new),encoding='utf-8')
        shutil.copy2(ROOT/'windows9924/launcher_win.py',b/'launcher_win.py')
        call(['cmd.exe','/d','/c','npm','ci'],f)
        # Force all React imports (including CommonJS dependencies) to one package.
        config=f/'vite.config.mjs'
        if any(f.glob('vite.config.*')): raise RuntimeError('Existing Vite config: merge React dedupe settings explicitly.')
        config.write_text("""import { defineConfig } from 'vite';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
export default defineConfig({resolve:{dedupe:['react','react-dom'],alias:[
 {find:/^react$/,replacement:require.resolve('react')},
 {find:/^react-dom$/,replacement:require.resolve('react-dom')},
 {find:/^react\\/(.+)$/,replacement:require.resolve('react/package.json').replace(/package\\.json$/, '')+'$1'},
 {find:/^react-dom\\/(.+)$/,replacement:require.resolve('react-dom/package.json').replace(/package\\.json$/, '')+'$1'}
]}});
""",encoding='utf-8')
        call(['cmd.exe','/d','/c','npm','run','build'],f)
        bundles=list((f/'dist/assets').glob('*.js'))
        copies=sum(p.read_text(encoding='utf-8').count('ReactCurrentDispatcher:') for p in bundles)
        if copies != 1: raise RuntimeError(f'Expected one React dispatcher, found {copies}')
        call([sys.executable,'-m','venv',str(stage/'venv')],stage)
        py=str(stage/'venv/Scripts/python.exe')
        call([py,'-m','pip','install','-r',str(b/'requirements.txt'),'pyinstaller>=6.12,<7','pywebview>=5.4,<7'],b)
        call([py,'-m','PyInstaller','--noconfirm','--onedir','--windowed','--icon',str(ROOT/'windows9924/tkb.ico'),'--name','XepTKBTHPT','--collect-all','ortools','--collect-all','webview','--hidden-import','clr','--hidden-import','uvicorn.logging','--hidden-import','uvicorn.loops.auto','--hidden-import','uvicorn.protocols.http.auto','--hidden-import','uvicorn.protocols.websockets.auto','--hidden-import','uvicorn.lifespan.on','--add-data',str(f/'dist')+':frontend_dist','--add-data',str(b/'export82_styles.xlsx')+':.','launcher_win.py'],b)
        out=b/'dist/XepTKBTHPT'
        shutil.copy2(ROOT/'windows9924/HUONG_DAN.txt',out/'HUONG_DAN.txt')
        target=ROOT/'XepTKBTHPT_v09924_Windows_x64.zip'
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for p in out.rglob('*'):
                if p.is_file(): z.write(p,Path('XepTKBTHPT')/p.relative_to(out))
        print('Created:',target)
if __name__=='__main__': build()
