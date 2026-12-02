import argparse
import json
from pathlib import Path
from database import connection
from . import audit, migrate

p=argparse.ArgumentParser(description='Kiểm tra và nâng cấp CSDL TKB khi backend đã dừng')
p.add_argument('database',type=Path)
p.add_argument('--apply',action='store_true',help='Nâng cấp phiên bản lược đồ; mặc định chỉ đọc')
a=p.parse_args()
try:
    path=a.database.resolve(strict=True)
    if a.apply:
        report=migrate(path)
    else:
        with connection(path.as_uri()+'?mode=ro',uri=True) as c: report=audit(c)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if report['errors']: raise SystemExit(1)
except (ValueError,OSError) as e:
    p.exit(1,str(e)+'\n')
