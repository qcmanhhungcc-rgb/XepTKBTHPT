"""Run only with backend stopped. Copy/restore SQLite with verified backup."""
import argparse, sqlite3, pathlib, datetime, os, tempfile
from database import connection

def copy(src,dst,replace=False):
 src=pathlib.Path(src).expanduser().resolve();dst=pathlib.Path(dst).expanduser().resolve()
 if not src.is_file() or src==dst: raise ValueError('Nguồn không tồn tại hoặc trùng đích')
 if dst.exists() and not replace: raise ValueError('Đích đã tồn tại; không ghi đè')
 if any(pathlib.Path(str(dst)+x).exists() for x in ('-wal','-shm','-journal')): raise ValueError('CSDL đích còn tệp nhật ký; hãy dừng backend và kiểm tra')
 from backup403 import snapshot
 def safety():
  if dst.exists():
   saved=dst.parent/('before_restore_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.sqlite3');copy(dst,saved);print('Sao lưu trước phục hồi:',saved)
 counts=snapshot(src,dst,replace=replace,before_publish=safety if replace else None)
 print('CSDL:',dst,counts)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('destination');p.add_argument('--restore',action='store_true');a=p.parse_args();copy(a.source,a.destination,a.restore)
