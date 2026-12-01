from pathlib import Path
r=Path(__file__).resolve().parents[1]; v=(r/'VERSION').read_text().strip()
s=''.join(p.read_text() for p in (r/'frontend/dist/assets').glob('*.js'))
assert s.count('ReactCurrentDispatcher:')==1
assert v in s
print('React dispatcher and version: OK')
