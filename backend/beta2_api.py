"""Read-only operational audit endpoint for the readiness workspace."""
import sqlite3
from fastapi import HTTPException
from beta1_audit import read_report


def install(m):
    @m.app.get('/api/audit/operational/{project_id}')
    def operational_audit(project_id: int):
        try:
            return read_report(m.DB, project_id)
        except ValueError as exc:
            raise HTTPException(404, 'Không tìm thấy phương án TKB') from exc
        except (sqlite3.Error, OSError) as exc:
            raise HTTPException(503, 'Chưa đọc được CSDL để kiểm tra. Hãy thử lại.') from exc
