"""Build native architecture DMG on macOS, without bundling school data."""
import argparse
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT/'VERSION').read_text().strip()


def build(expected_arch=None):
    if sys.platform != 'darwin':
        raise SystemExit('Build on macOS.')
    arch = platform.machine()
    if arch not in ('arm64', 'x86_64'):
        raise SystemExit('Unsupported architecture.')
    if expected_arch and arch != expected_arch:
        raise SystemExit(f'Expected {expected_arch}, got {arch}')
    with tempfile.TemporaryDirectory(prefix='htkb_mac_') as tmp:
        stage = Path(tmp)
        for name in ('backend','frontend'):
            shutil.copytree(ROOT/name, stage/name, ignore=shutil.ignore_patterns('data','.venv','venv','node_modules','dist','__pycache__','*.sqlite*','*.db*','*.log','backups'))
        b,f = stage/'backend',stage/'frontend'
        shutil.copy2(ROOT/'desktop/macos/launcher_mac.py', b/'launcher_mac.py')
        def call(args, cwd=stage):
            subprocess.run(args, cwd=cwd, check=True)
        call(['npm','ci'],f)
        call(['npm','run','build'],f)
        call([sys.executable,'-m','venv',str(stage/'venv')])
        py = str(stage/'venv/bin/python')
        call([py,'-m','pip','install','-r',str(b/'requirements.txt'),'pyinstaller>=6.12,<7','pywebview>=5.4,<7'])
        call([py,'-m','PyInstaller','--noconfirm','--onedir','--windowed','--name','hTKB','--osx-bundle-identifier','vn.xeptkb.thpt.macos.rc1','--icon',str(ROOT/'macos991/AppIcon.icns'),'--target-architecture',arch,'--collect-all','ortools','--collect-all','webview','--hidden-import','uvicorn.logging','--hidden-import','uvicorn.loops.auto','--hidden-import','uvicorn.protocols.http.auto','--hidden-import','uvicorn.protocols.websockets.auto','--hidden-import','uvicorn.lifespan.on','--add-data',str(f/'dist')+':frontend_dist','--add-data',str(b/'export82_styles.xlsx')+':.','launcher_mac.py'],b)
        payload = stage/'payload'
        payload.mkdir()
        shutil.move(str(b/'dist/hTKB.app'), str(payload/'Thời Khóa Biểu hTKB.app'))
        app = payload/'Thời Khóa Biểu hTKB.app'
        info = app/'Contents/Info.plist'
        with info.open('rb') as stream:
            metadata = plistlib.load(stream)
        metadata.update(CFBundleName='Thời Khóa Biểu hTKB', CFBundleDisplayName='Thời Khóa Biểu hTKB')
        with info.open('wb') as stream:
            plistlib.dump(metadata, stream)
        # Updating Info.plist invalidates the outer ad-hoc signature.
        call(['codesign','--force','--sign','-',str(app)])
        from verify_arch import verify_bundle
        verify_bundle(app, arch)
        call(['codesign','--verify','--deep','--strict',str(app)])
        (payload/'Applications').symlink_to('/Applications')
        out = ROOT/'release_macos'
        out.mkdir(exist_ok=True)
        label = 'Intel' if arch == 'x86_64' else 'AppleSilicon'
        target = out/f'hTKB-{VERSION}-macOS-{label}.dmg'
        call(['hdiutil','create','-ov','-format','UDZO','-volname','hTKB','-srcfolder',str(payload),str(target)])
        print(target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--arch', choices=('arm64', 'x86_64'))
    build(parser.parse_args().arch)
