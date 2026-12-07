"""HTTP transport on aiohttp.

AsyncHTTPClient owns at most one aiohttp session. ``open`` creates it on the event
loop that sends the requests (the constructor may run outside any loop), ``close``
closes it. A request without an open session raises ClientNotConnected.

When a client is dropped without ``close`` (a RestClient that was never
disconnected), its session is closed on its own loop, so aiohttp does not warn
about an unclosed session: when the client is garbage collected
(``_close_dropped``) or at interpreter exit (``close_abandoned_sessions``).
"""

import asyncio
import inspect
import json
import logging
import re
import ssl
import weakref
from http import HTTPStatus
from typing import Any, MutableMapping, NamedTuple, Optional, Self, Union
from urllib.parse import urlsplit

import aiohttp

from hexway_hive_api._meta import USER_AGENT
from hexway_hive_api.rest.exceptions import (ClientNotConnected, HiveRestError, ProtocolError, TransportError,
                                             error_body)


logger = logging.getLogger("AsyncHTTPClient")
SUCCESSFUL_STATUS_CODES = [status for status in HTTPStatus if 200 <= status < 300]

_EXPECT = frozenset({'auto', 'json', 'bytes', 'empty'})
_JSON_CONTENT_TYPE = re.compile(r'^application/(?:[\w.+-]+?\+)?json$')


class Answer(NamedTuple):
    """A successful answer, read in full."""

    status: int
    content_type: str
    body: bytes
    cookies: dict[str, str]


def _decode(body: bytes, content_type: str, expect: str) -> Union[dict, list, bytes, None]:
    """Decode the body of a successful answer as ``expect`` asks (see ``AsyncHTTPClient._send``)."""
    if expect == 'empty':
        return None
    if expect == 'bytes' or (expect == 'auto' and not _JSON_CONTENT_TYPE.match(content_type or '')):
        return body
    return json.loads(body) if body.strip() else None


# Keyword arguments aiohttp.ClientSession accepts; other ``update_params`` keys are ignored.
_SESSION_KWARGS = frozenset(inspect.signature(aiohttp.ClientSession.__init__).parameters) - {'self', 'loop'}

# Clients with an open session (for close_abandoned_sessions) and closings in flight.
_open_clients: 'weakref.WeakSet[AsyncHTTPClient]' = weakref.WeakSet()
_closing: set['asyncio.Task[None]'] = set()


def _close_on_loop(session: aiohttp.ClientSession) -> None:
    """Close ``session`` on the running loop. Scheduled there by ``_close_dropped``."""
    task = asyncio.get_running_loop().create_task(session.close())
    _closing.add(task)
    task.add_done_callback(_closing.discard)


def _close_dropped(session: aiohttp.ClientSession, loop: asyncio.AbstractEventLoop) -> None:
    """Close the session of a dropped client on its loop, if the loop still runs.

    Called by ``weakref.finalize``, which holds the session, so the session lives
    until it is closed, also when the client was part of a reference cycle. On a
    stopped loop the session is left to aiohttp, which warns as usual.
    """
    if session.closed or loop.is_closed() or not loop.is_running():
        return
    try:
        loop.call_soon_threadsafe(_close_on_loop, session)
    except RuntimeError:  # the loop closed in the meantime
        pass


def close_abandoned_sessions(timeout: float = 5.0) -> None:
    """Close the sessions still open on event loops of other threads.

    The blocking client's sessions live there, on synchronicity's loop.
    rest_client.py registers this with atexit after synchronicity's own hook, so
    it runs while that loop still runs. Best effort; no logout is sent to Hive.

    Args:
        timeout: Seconds to wait for each session to close.
    """
    try:
        current = asyncio.get_running_loop()
    except RuntimeError:
        current = None
    for client in list(_open_clients):
        loop = client._loop
        if loop is None or loop is current or loop.is_closed() or not loop.is_running():
            continue
        try:
            asyncio.run_coroutine_threadsafe(client.close(), loop).result(timeout)
        except Exception:  # noqa: BLE001 - at exit, a session that does not close is not worth an error
            logger.debug('could not close an abandoned session', exc_info=True)


def _make_ssl_context(cert: Optional[Union[str, tuple[str, str]]] = None, verify: bool = True) -> ssl.SSLContext:
    """Make an SSL context with the client certificate (``cert``: a path or a ``(cert, key)`` pair) loaded.

    With ``verify`` false the context does not check certificates.
    """
    context = ssl.create_default_context() if verify else ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if not verify:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    if isinstance(cert, (list, tuple)):
        context.load_cert_chain(cert[0], cert[1])
    elif cert is not None:
        context.load_cert_chain(cert)
    return context


class AsyncHTTPClient:
    """HTTP client that sends requests to Hive and maps failures to the library's exceptions."""

    def __init__(self, *, ssl: Optional[ssl.SSLContext] = None, verify_ssl: bool = True,
                 user_agent: Optional[str] = None,
                 cert: Optional[Union[str, tuple[str, str]]] = None) -> None:
        """Store the settings. The aiohttp session is created later, by ``open``.

        Args:
            ssl: Default SSL context for all requests.
            verify_ssl: Check TLS certificates. On by default.
            user_agent: User-Agent header. Default: ``pypi/hexway-hive-api/<version>``.
            cert: Client certificate for TLS: a path or a ``(cert, key)`` pair.
        """
        self.user_agent: str = user_agent or USER_AGENT
        self.session: Optional[aiohttp.ClientSession] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None  # the loop the session belongs to
        self._finalizer: Optional[weakref.finalize] = None
        self._session_kwargs: dict[str, Any] = {}
        self._proxies: MutableMapping[str, str] = {}
        self.ssl = ssl
        self.verify_ssl = verify_ssl
        self.update_params(cert=cert)

    @property
    def is_open(self) -> bool:
        """``True`` while a session is open."""
        return self.session is not None and not self.session.closed

    async def open(self) -> aiohttp.ClientSession:
        """Create the session on the running event loop, unless one is open, and return it."""
        if not self.is_open:
            kwargs = dict(self._session_kwargs)
            # The default jar drops cookies of servers addressed by IP (https://10.0.0.1),
            # so the session cookie would never come back. The jar belongs to this client only.
            kwargs.setdefault('cookie_jar', aiohttp.CookieJar(unsafe=True))
            self.session = aiohttp.ClientSession(
                **kwargs,
                skip_auto_headers={"Accept-Encoding", "User-Agent"},
                headers={"User-Agent": self.user_agent},
            )
            self._loop = asyncio.get_running_loop()
            _open_clients.add(self)
            self._finalizer = weakref.finalize(self, _close_dropped, self.session, self._loop)
            self._finalizer.atexit = False  # exit is close_abandoned_sessions' job
        return self.session

    async def close(self) -> bool:
        """Close the session, if there is one.

        Safe to call more than once. Returns ``True``.
        """
        session, self.session = self.session, None
        self._loop = None
        _open_clients.discard(self)
        if self._finalizer is not None:
            self._finalizer.detach()
            self._finalizer = None
        if session is not None and not session.closed:
            await session.close()
        return True

    async def _send(self, method: str, url: str, *, expect: str = 'auto', **kwargs) -> Union[dict, list, bytes, None]:
        """Send a request and return the decoded body.

        The answer is read in full and released before this returns.

        Args:
            method: HTTP method.
            url: Full URL.
            expect: What the operation returns. ``'auto'`` (default) parses JSON
                answers and returns other answers as bytes. ``'json'`` parses the
                body whatever its content type. ``'bytes'`` returns the body as
                is (file downloads). ``'empty'`` reads the body and returns
                ``None``. An empty JSON body gives ``None``.
            **kwargs: Arguments of ``aiohttp.ClientSession.request``. The default
                SSL context is used unless ``ssl`` is given.

        Raises:
            ProtocolError: The body is not valid JSON where JSON was expected.
            HiveRestError, TransportError, ClientNotConnected: As in ``exchange``.
        """
        if expect not in _EXPECT:
            raise ValueError(f'expect must be one of {sorted(_EXPECT)}, not {expect!r}')
        answer = await self.exchange(method, url, **kwargs)
        try:
            return _decode(answer.body, answer.content_type, expect)
        except ValueError as e:
            raise ProtocolError(f'{method} {urlsplit(url).path}: the answer is not valid JSON ({e})',
                                method=method, url=url, status_code=answer.status) from e

    async def exchange(self, method: str, url: str, **kwargs) -> 'Answer':
        """Send a request and return the answer: status, content type, body and cookies.

        For operations that need more than the body, such as the login.

        Raises:
            ClientNotConnected: No session is open.
            HiveRestError: Hive answered with an error status.
            TransportError: No answer: connection refused, DNS, TLS, timeout.
        """
        if not self.is_open:
            raise ClientNotConnected()

        proxy = self._proxies.get('https' if url.startswith('https') else 'http')
        if proxy:
            kwargs.setdefault('proxy', proxy)

        headers = dict(kwargs.get("headers", {}))
        if "Accept-Encoding" in headers:
            values = [v.strip() for v in headers["Accept-Encoding"].split(',')]
            headers["Accept-Encoding"] = ", ".join(dict.fromkeys(values))
        kwargs["headers"] = headers

        verify = kwargs.pop("verify", kwargs.pop("verify_ssl", self.verify_ssl))
        kwargs.setdefault("ssl", self.ssl_context(kwargs.get("ssl"), verify))
        try:
            async with self.session.request(method, url, **kwargs) as response:
                body = await response.read()
                if response.status not in SUCCESSFUL_STATUS_CODES:
                    raise HiveRestError(response.status, method=method, url=url,
                                        body=error_body(body, response.content_type),
                                        headers=response.headers)
                cookies = {name: morsel.value for name, morsel in (response.cookies or {}).items()}
                return Answer(response.status, response.content_type, body, cookies)
        except (aiohttp.ClientError, TimeoutError) as e:
            # connection refused, DNS, TLS, timeouts, a connection broken mid-answer
            raise TransportError(f'{method} {urlsplit(url).path}: {type(e).__name__}: {e}') from e

    def ssl_context(self, context: Optional[ssl.SSLContext] = None,
                    verify: Optional[bool] = None) -> Optional[ssl.SSLContext]:
        """Return the SSL context for a request.

        ``context`` if given, else the one made from the client certificate
        (``cert``), else the default one. With ``verify`` false, the context that
        does not check certificates, with the client certificate too.
        """
        context = context or self._verified or self.ssl
        if verify is None:
            verify = self.verify_ssl
        return context if verify else self._unverified

    async def clear_session(self) -> bool:
        """Remove the custom headers of the session.

        The User-Agent stays. Returns ``True``.
        """
        if self.session is not None:
            self.session.headers.clear()
            self.session.headers["User-Agent"] = self.user_agent
        return True

    async def get(self, *args, **kwargs) -> Union[dict, list, bytes]:
        """Send a GET request. Arguments as for ``_send``."""
        return await self._send("GET", *args, **kwargs)

    async def post(self, *args, **kwargs) -> Union[dict, list, bytes]:
        """Send a POST request. Arguments as for ``_send``."""
        return await self._send("POST", *args, **kwargs)

    async def put(self, *args, **kwargs) -> dict:
        """Send a PUT request. Arguments as for ``_send``."""
        return await self._send("PUT", *args, **kwargs)

    async def patch(self, *args, **kwargs) -> dict:
        """Send a PATCH request. Arguments as for ``_send``."""
        return await self._send("PATCH", *args, **kwargs)

    async def delete(self, *args, **kwargs) -> dict:
        """Send a DELETE request. Arguments as for ``_send``."""
        return await self._send("DELETE", *args, **kwargs)

    def update_params(self, **kwargs) -> Self:
        """Change the settings.

        ``user_agent`` replaces the User-Agent, ``ssl`` the default SSL context,
        ``cert`` the client certificate for TLS (the SSL contexts are made from
        it), and ``verify`` (or ``verify_ssl``) turns certificate checks on or
        off. Other arguments of ``aiohttp.ClientSession`` apply to the session
        the next ``open`` creates. ``None`` values and unknown keys are ignored.
        Returns the client.
        """
        user_agent = kwargs.pop("user_agent", None)
        if user_agent:
            self.user_agent = user_agent
            if self.session is not None:
                self.session.headers["User-Agent"] = user_agent
        if "ssl" in kwargs:
            self.ssl = kwargs.pop("ssl")
        if "cert" in kwargs:
            self.cert = kwargs.pop("cert")
            self._verified = _make_ssl_context(self.cert) if self.cert else None
            self._unverified = _make_ssl_context(self.cert, verify=False)
        if "verify" in kwargs or "verify_ssl" in kwargs:
            self.verify_ssl = bool(kwargs.get("verify", kwargs.get("verify_ssl")))
            kwargs.pop("verify", None)
            kwargs.pop("verify_ssl", None)
        for key, value in kwargs.items():
            if value is None:
                continue
            if key in _SESSION_KWARGS and key not in ('headers', 'skip_auto_headers'):
                self._session_kwargs[key] = value
            else:
                logger.debug('ignoring unknown HTTP client parameter %r', key)
        return self

    @property
    def proxies(self) -> MutableMapping[str, str]:
        """HTTP proxies by scheme, e.g. ``{"https": "http://proxy:3128"}``.

        Assigning a dict adds its entries to the current ones.
        """
        return self._proxies

    @proxies.setter
    def proxies(self, proxies: Optional[dict]) -> None:
        if not proxies or not isinstance(proxies, dict):
            proxies = {}
        self._proxies.update(proxies)

    @property
    def params(self) -> MutableMapping[str, Any]:
        """Arguments of ``aiohttp.ClientSession`` the session is created with."""
        return dict(self._session_kwargs)
