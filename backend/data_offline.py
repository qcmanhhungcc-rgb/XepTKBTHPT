"""Run only with backend stopped. Copy/restore SQLite with verified backup."""
import argparse, sqlite3, pathlib, datetime, os, tempfile
from contextlib import closing

def copy(src,dst,replace=False):
 src=pathlib.Path(src).expanduser().resolve();dst=pathlib.Path(dst).expanduser().resolve()
 if not src.is_file() or src==dst: raise ValueError('Nguồn không tồn tại hoặc trùng đích')
 if dst.exists() and not replace: raise ValueError('Đích đã tồn tại; không ghi đè')
 if any(pathlib.Path(str(dst)+x).exists() for x in ('-wal','-shm','-journal')): raise ValueError('CSDL đích còn tệp nhật ký; hãy dừng backend và kiểm tra')
 dst.parent.mkdir(parents=True,exist_ok=True)
 fd,tmp=tempfile.mkstemp(dir=dst.parent);os.close(fd)
 try:
  with closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as a, closing(sqlite3.connect(tmp)) as b:
   a.backup(b)
   if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or b.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('CSDL không toàn vẹn')
   tables={r[0] for r in b.execute("SELECT name FROM sqlite_master WHERE type='table'")}
   if not {'teachers','classes','slots','plans','assignments','projects'}<=tables: raise ValueError('Không phải CSDL TKB')
   counts={t:b.execute('SELECT COUNT(*) FROM "'+t+'"').fetchone()[0] for t in sorted(tables) if t in {'teachers','classes','slots','plans','assignments','projects'}}
  if dst.exists():
   saved=dst.parent/('before_restore_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.sqlite3');copy(dst,saved);print('Sao lưu trước phục hồi:',saved)
  os.replace(tmp,dst);print('CSDL:',dst,counts)
 finally:
  if os.path.exists(tmp): os.unlink(tmp)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('destination');p.add_argument('--restore',action='store_true');a=p.parse_args();copy(a.source,a.destination,a.restore)
