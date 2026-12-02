"""Explicit database selection for the source-tree macOS launcher."""
from pathlib import Path


def database_path(root):
    config = Path(root) / 'macos991' / 'database-path.local'
    if not config.is_file():
        raise RuntimeError('Chưa cấu hình CSDL. Hãy chạy TaoUngDungMac.command với đường dẫn CSDL.')
    value = config.read_text(encoding='utf-8').strip()
    if not value or not Path(value).is_absolute():
        raise RuntimeError('Đường dẫn CSDL phải là đường dẫn tuyệt đối.')
    db = Path(value).resolve()
    if not db.is_file():
        raise RuntimeError('Không tìm thấy CSDL: ' + str(db))
    return db


def matches(info, version, db, label):
    return isinstance(info, dict) and info.get('version') == version and info.get('db') == str(db) and info.get('service') == label
