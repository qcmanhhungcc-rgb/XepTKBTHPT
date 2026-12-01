from pathlib import Path
import re, json
ROOT=Path(__file__).resolve().parents[1]
version=(ROOT/'VERSION').read_text().strip()
assert re.fullmatch(r'\d+\.\d+\.\d+(?:-[a-z]+\.\d+)?',version)
for name in ('backend/main.py','backend/launcher99.py','backend/test_regression98.py','frontend/src/apiErrors963.ts','macos991/controller.py','desktop/windows/launcher_win.py'):
 p=ROOT/name; s=p.read_text(); s,n=re.subn(r'0\.9\.9\.[12]\.[34]|1\.0\.0-alpha\.\d+',version,s)
 if not n and version not in s: raise RuntimeError(name)
 p.write_text(s)
print('Version:',version)
