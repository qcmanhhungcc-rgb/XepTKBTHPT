"""Local desktop HTTP boundary; development server remains separate."""
from starlette.responses import JSONResponse
from starlette.datastructures import Headers


class LocalBoundary:
    def __init__(self, app, port):
        self.app = app
        self.hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}
        self.origins = {'http://' + host for host in self.hosts}

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http':
            headers = Headers(scope=scope)
            host = headers.get('host', '').lower()
            origin = headers.get('origin')
            if (host not in self.hosts or
                    (origin is not None and origin not in self.origins) or
                    headers.get('sec-fetch-site') == 'cross-site'):
                return await JSONResponse({'detail': 'Yêu cầu không thuộc phiên ứng dụng nội bộ.'}, status_code=403)(scope, receive, send)
        await self.app(scope, receive, send)
