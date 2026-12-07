"""A tiny in-process stand-in for Hive's login and a few endpoints, on 127.0.0.1.

It lets the lifecycle tests use a real ``aiohttp.ClientSession`` (cookie jar,
connection pool, closing) instead of a dummy session. It is not a model of Hive:
only what the tests need. Users: ``user@ro.ot`` / ``other@ro.ot``, password ``pw``.
"""

import asyncio
import contextlib
import inspect
import itertools
import ssl
import threading
from typing import Any, AsyncIterator, Dict, Iterator, List, Optional

from aiohttp import web
from aiohttp.test_utils import TestServer

USERS = {'user@ro.ot': 'pw', 'other@ro.ot': 'pw', 'blocked@ro.ot': 'pw', 'mfa@ro.ot': 'pw', 'odd@ro.ot': 'pw'}
BLOCKED = {'blocked@ro.ot'}  # login answers 403
MFA = {'mfa@ro.ot'}  # login answers 204: MFA token required
NO_COOKIE = {'odd@ro.ot'}  # login answers 200 without a session cookie

# aiohttp called a site's SSL context ``ssl`` before 3.11.
_SITE_SSL = 'ssl_context' if 'ssl_context' in inspect.signature(web.TCPSite.__init__).parameters else 'ssl'


# kind -> (status, content type, body)
RAW = {
    'object': (200, 'application/json', b'{"a": 1}'),
    'list': (200, 'application/json', b'[1, 2]'),
    'scalar': (200, 'application/json', b'"text"'),
    'problem-json': (200, 'application/problem+json', b'{"b": 2}'),
    'empty-json': (200, 'application/json', b''),
    'no-content': (204, 'application/octet-stream', b''),
    'text': (200, 'text/plain', 'проверка'.encode()),
    'json-as-text': (200, 'text/plain', b'{"c": 3}'),
    'binary': (200, 'application/octet-stream', bytes(range(256))),
    'json-file': (200, 'application/json', b'{"evidence": true}'),
    'malformed-json': (200, 'application/json', b'{"a": '),
}

# kind -> (status, content type, body, headers)
ERRORS = {
    'not-found': (404, 'application/json',
                  b'{"detail": "Project not found", "status": 404, "title": "Not Found", "type": "about:blank"}', {}),
    'validation-list': (400, 'application/json', b'[{"loc": ["name"], "msg": "required"}]', {}),
    'text': (500, 'text/plain', b'Internal Server Error', {}),
    'empty': (403, 'application/octet-stream', b'', {}),
    'unknown-status': (499, 'application/json', b'{"title": "Odd"}', {}),
    'not-ready': (425, 'application/json', b'{"title": "Too Early"}', {'Retry-After': '3'}),
    'rate-limited': (429, 'application/json', b'{"title": "Slow down", "code": "RATE"}', {'X-Request-Id': 'req-1'}),
    'huge-html': (502, 'text/html', b'<html>' + b'x' * 50_000 + b'</html>', {}),
    'malformed-json': (500, 'application/json', b'{"title": ', {}),
}


class FakeHive:
    def __init__(self) -> None:
        self.sessions: Dict[str, str] = {}  # BSESSIONID -> login
        self.requests: List[Dict[str, Any]] = []
        self._ids = itertools.count(1)
        self.app = web.Application()
        self.app.add_routes([
            web.post('/api/session', self.login),
            web.delete('/api/session', self.logout),
            web.get('/api/project/{project_id}', self.get_project),
            web.get('/api/slow', self.slow),
            web.route('*', '/api/echo', self.echo),
            web.get('/api/raw/{kind}', self.raw),
            web.route('*', '/api/error/{kind}', self.error),
            web.route('*', '/api/drop', self.drop),
        ])

    def _log(self, request: web.Request) -> None:
        subject = (request.transport.get_extra_info('peercert') or {}).get('subject', ())
        self.requests.append({'method': request.method, 'path': request.path,
                              'cookie': request.cookies.get('BSESSIONID'),
                              'user_agent': request.headers.get('User-Agent'),
                              'peer': dict(name for rdn in subject for name in rdn).get('commonName'),
                              'connection': id(request.transport)})

    def _user(self, request: web.Request) -> str:
        login = self.sessions.get(request.cookies.get('BSESSIONID', ''))
        if login is None:
            raise web.HTTPUnauthorized(text='{"status": 401, "title": "Unauthorized"}',
                                       content_type='application/json')
        return login

    async def login(self, request: web.Request) -> web.Response:
        self._log(request)
        body = await request.json()
        if USERS.get(body.get('userLogin')) != body.get('userPassword'):
            return web.json_response({'status': 401, 'title': 'Wrong credentials'}, status=401)
        if body['userLogin'] in BLOCKED:
            return web.json_response({'status': 403, 'title': 'User is blocked'}, status=403)
        if body['userLogin'] in MFA:
            return web.Response(status=204)  # "Authentication requires user MFA token."
        if body['userLogin'] in NO_COOKIE:
            return web.json_response({'userLogin': body['userLogin']})
        cookie =f'session-{next(self._ids)}'
        self.sessions[cookie] = body['userLogin']
        response = web.json_response({'userLogin': body['userLogin']})
        response.set_cookie('BSESSIONID', cookie)
        return response

    async def logout(self, request: web.Request) -> web.Response:
        self._log(request)
        login = self._user(request)
        # Hive ends every session of the user
        self.sessions = {k: v for k, v in self.sessions.items() if v != login}
        return web.json_response({})

    async def get_project(self, request: web.Request) -> web.Response:
        self._log(request)
        return web.json_response({'projectId': request.match_info['project_id'], 'user': self._user(request)})

    async def echo(self, request: web.Request) -> web.Response:
        """Answer with what was sent: method, query, headers, JSON body or form fields."""
        self._log(request)
        answer: Dict[str, Any] = {'method': request.method, 'query': dict(request.query),
                                  'headers': dict(request.headers)}
        if request.content_type == 'application/json':
            answer['json'] = await request.json()
        elif request.content_type == 'multipart/form-data':
            answer['form'] = {k: str(v) for k, v in (await request.post()).items()}
        return web.json_response(answer)

    async def raw(self, request: web.Request) -> web.Response:
        """Fixed answers of every shape: ``/api/raw/<kind>``, see RAW."""
        self._log(request)
        status, content_type, body = RAW[request.match_info['kind']]
        return web.Response(status=status, body=body, content_type=content_type)

    async def error(self, request: web.Request) -> web.Response:
        """Error answers: ``/api/error/<kind>``, see ERRORS."""
        self._log(request)
        status, content_type, body, headers = ERRORS[request.match_info['kind']]
        return web.Response(status=status, body=body, content_type=content_type, headers=headers)

    async def drop(self, request: web.Request) -> web.Response:
        """Close the connection without an answer."""
        self._log(request)
        request.transport.close()
        await asyncio.sleep(1)
        return web.json_response({})

    async def slow(self, request: web.Request) -> web.Response:
        self._log(request)
        await asyncio.sleep(10)
        return web.json_response({})


@contextlib.asynccontextmanager
async def running(tls: Optional[ssl.SSLContext] = None) -> AsyncIterator[tuple]:
    """``async with running() as (hive, server_url)`` on the current event loop.

    With ``tls``, the server's SSL context, it speaks HTTPS.
    """
    hive = FakeHive()
    if tls is None:
        server = TestServer(hive.app, host='127.0.0.1')
        await server.start_server()
        url, close = str(server.make_url('')).rstrip('/'), server.close
    else:
        # TestServer takes its SSL context differently in each aiohttp version: the site is started directly.
        runner = web.AppRunner(hive.app)
        await runner.setup()
        await web.TCPSite(runner, '127.0.0.1', 0, **{_SITE_SSL: tls}).start()
        url, close = f'https://127.0.0.1:{runner.addresses[0][1]}', runner.cleanup
    try:
        yield hive, url
    finally:
        await close()


@contextlib.contextmanager
def running_in_thread(tls: Optional[ssl.SSLContext] = None) -> Iterator[tuple]:
    """The same for blocking code: the server runs on its own loop in a thread."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    manager = running(tls)
    try:
        yield asyncio.run_coroutine_threadsafe(manager.__aenter__(), loop).result(10)
    finally:
        asyncio.run_coroutine_threadsafe(manager.__aexit__(None, None, None), loop).result(10)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(10)
        loop.close()
