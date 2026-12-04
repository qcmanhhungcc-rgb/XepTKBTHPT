"""Write SHA-256 sidecars for explicit release files; never scan data directories."""
import hashlib
import sys
from pathlib import Path


def write_checksum(path):
    path = Path(path)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    sidecar = path.with_name(path.name + '.sha256')
    sidecar.write_text(f'{digest}  {path.name}\n', encoding='utf-8')
    return sidecar


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('Usage: release_checksums.py FILE [FILE ...]')
    for name in sys.argv[1:]:
        print(write_checksum(name))
