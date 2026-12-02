"""Process-local admission gate for HTTP requests and background solver jobs."""
from threading import Lock
from starlette.responses import JSONResponse
from fastapi import HTTPException


class ActivityGate:
    def __init__(self):
        self.lock = Lock()
        self.requests = 0
        self.solvers = 0
        self.restoring = False

    def enter(self, restore=False):
        with self.lock:
            if self.restoring or (restore and (self.requests or self.solvers)):
                return False
            self.requests += 1
            self.restoring = restore
            return True

    def leave(self, restore=False):
        with self.lock:
            self.requests -= 1
            if restore:
                self.restoring = False

    def start_solver(self):
        with self.lock:
            if self.restoring:
                raise HTTPException(409, 'Đang phục hồi CSDL. Hãy thử lại sau.')
            if self.solvers:
                raise HTTPException(409, 'Đang có lượt xếp TKB')
            self.solvers += 1

    def finish_solver(self):
        with self.lock:
            self.solvers -= 1


class ExclusiveMiddleware:
    def __init__(self, app, gate):
        self.app, self.gate = app, gate

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        restore = scope['method'] == 'POST' and scope['path'].rstrip('/') == '/api/backup97/restore'
        if not self.gate.enter(restore):
            return await JSONResponse({'detail': 'Đang xếp TKB hoặc có thao tác dữ liệu. Hãy chờ hoàn tất rồi thử lại.'}, status_code=409)(scope, receive, send)
        try:
            await self.app(scope, receive, send)
        finally:
            self.gate.leave(restore)
