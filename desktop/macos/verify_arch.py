"""Reject Mach-O payloads that lack the intended architecture."""
import subprocess
from pathlib import Path


def verify_bundle(app, arch):
    app = Path(app)
    main = app/'Contents/MacOS/hTKB'
    if not main.is_file():
        raise RuntimeError('Missing main executable')
    count = 0
    for path in app.rglob('*'):
        if path.is_symlink() or not path.is_file():
            continue
        kind = subprocess.check_output(['file', '-b', str(path)], text=True)
        if 'Mach-O' not in kind:
            if path == main:
                raise RuntimeError('Main executable is not Mach-O')
            continue
        arches = subprocess.check_output(['lipo', '-archs', str(path)], text=True).split()
        if arch not in arches:
            raise RuntimeError(f'{path}: expected {arch}, found {arches}')
        count += 1
    if not count:
        raise RuntimeError('No Mach-O payload found')
    print(f'Architecture {arch}: verified {count} Mach-O files')
