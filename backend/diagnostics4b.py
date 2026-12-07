"""Background diagnostics, sharing the existing solver admission gate."""
import os
import threading
import time
import uuid
from fastapi import HTTPException
from diagnostics4a import analyze


def install(m, analyze_fn=analyze):
    jobs = {}
    lock = threading.RLock()
    previous_shutdown = m.cancel_solvers

    def shutdown():
        previous_shutdown()
        with lock:
            for j in jobs.values():
                j['stop'].set()
    m.cancel_solvers = shutdown

    def lookup(jid):
        if jid not in jobs:
            raise HTTPException(404, 'Không tìm thấy lượt chẩn đoán')
        return jobs[jid]

    @m.app.post('/api/diagnostics/jobs/{pid}')
    def start(pid: int, data: dict):
        ids = data.get('class_ids')
        scope = data.get('session_scope', 'both')
        seconds = data.get('seconds', 15)
        workers = data.get('workers', 4)
        budget = data.get('budget', 120)
        if (scope not in ('morning', 'afternoon', 'both') or
            ids is not None and (not isinstance(ids, list) or not ids or any(type(i) is not int or i <= 0 for i in ids)) or
            any(type(v) is not int or not 1 <= v <= limit for v, limit in ((seconds,300),(workers,min(16,os.cpu_count() or 4)),(budget,120)))):
            raise HTTPException(422, 'Tham số chẩn đoán không hợp lệ')
        if data.get('base_run_id') is not None:
            raise HTTPException(422, 'Chỉ hỗ trợ xếp mới')
        with lock:
            m.activity_gate.start_solver()
            jid = uuid.uuid4().hex
            j = dict(phase='running', started=time.monotonic(), stop=threading.Event(), completed=0, budget=budget, project=pid, stale=None)
            jobs[jid] = j
            while len(jobs) > 5:
                jobs.pop(next(iter(jobs)))
        def progress(p):
            with lock:
                j.update(completed=p['completed'], test=p['test'], status=p['status'])
        def work():
            final = {}
            try:
                with m.db() as live:
                    version = live.execute('PRAGMA data_version').fetchone()[0]
                    report = analyze_fn(live, pid, class_ids=ids, session_scope=scope, seconds=seconds, workers=workers, budget=budget, stop=j['stop'], progress=progress)
                    stale = live.execute('PRAGMA data_version').fetchone()[0] != version
                final = dict(phase='cancelled' if j['stop'].is_set() else 'done', result=report, stale=stale)
            except Exception as exc:
                final = dict(phase='error', error=str(getattr(exc,'detail',exc)))
            finally:
                with lock:
                    j.update(final, ended=time.monotonic())
                    m.activity_gate.finish_solver()
        try:
            threading.Thread(target=work, daemon=True).start()
        except BaseException:
            with lock:
                jobs.pop(jid, None)
                m.activity_gate.finish_solver()
            raise
        return {'id':jid}

    @m.app.get('/api/diagnostics/jobs/status/{jid}')
    def status(jid: str):
        with lock:
            j = lookup(jid)
            return dict({k:v for k,v in j.items() if k not in ('stop','started','ended','result')}, elapsed=j.get('ended',time.monotonic())-j['started'], stopping=j['stop'].is_set())

    @m.app.get('/api/diagnostics/jobs/result/{jid}')
    def result(jid: str):
        with lock:
            j = lookup(jid)
            if 'result' not in j:
                raise HTTPException(409, 'Chưa có báo cáo chẩn đoán')
            return {'report':j['result'], 'stale':j['stale'], 'phase':j['phase']}

    @m.app.post('/api/diagnostics/jobs/stop/{jid}')
    def stop(jid: str):
        with lock:
            j = lookup(jid)
            if j['phase'] != 'running':
                return {'ok':False}
            j['stop'].set()
            return {'ok':True}
