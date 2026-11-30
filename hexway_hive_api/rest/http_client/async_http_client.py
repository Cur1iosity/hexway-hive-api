"""Asynchronous HTTP client built on top of :mod:`aiohttp`.

The client owns at most one :class:`aiohttp.ClientSession`. It is not created in
the constructor (that may run outside any event loop) but by :meth:`open`, on the
event loop that then sends the requests; :meth:`close` closes it. Requests while
no session is open raise :class:`~hexway_hive_api.rest.exceptions.ClientNotConnected`.

A session whose owner is dropped without :meth:`close` (a blocking ``RestClient``
that was never disconnected) is closed on its own loop instead of leaving aiohttp's
"Unclosed client session" warnings: when the client is garbage collected
(:func:`_close_dropped`), or at interpreter exit (:func:`close_abandoned_sessions`).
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
    """A successful answer, fully read."""

    status: int
    content_type: str
    body: bytes
    cookies: dict[str, str]


def _decode(body: bytes, content_type: str, expect: str) -> Union[dict, list, bytes, None]:
    """Turn a successful response body into what ``expect`` asks for (see ``AsyncHTTPClient._send``)."""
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
    """Close ``session`` on the running loop (scheduled there by :func:`_close_dropped`)."""
    task = asyncio.get_running_loop().create_task(session.close())
    _closing.add(task)
    task.add_done_callback(_closing.discard)


def _close_dropped(session: aiohttp.ClientSession, loop: asyncio.AbstractEventLoop) -> None:
    """Finalizer of an ``AsyncHTTPClient`` with an open session: close it on its loop if that still runs.

    A ``weakref.finalize`` holds the session, so the session outlives the dropped
    client (also in a garbage cycle) until it is closed; on a stopped loop it is
    left to aiohttp, which warns as usual.
    """
    if session.closed or loop.is_closed() or not loop.is_running():
        return
    try:
        loop.call_soon_threadsafe(_close_on_loop, session)
    except RuntimeError:  # the loop closed in the meantime
        pass


def close_abandoned_sessions(timeout: float = 5.0) -> None:
    """Close the sessions still open on event loops that run in other threads.

    That is where the blocking client's sessions live (synchronicity's loop). The
    blocking client registers this with :mod:`atexit` after synchronicity's own hook,
    so it runs while that loop still runs. Best effort; nothing is sent to Hive (no
    logout, like before 0.4).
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


class AsyncHTTPClient:
    """Asynchronous implementation of the HTTP client."""
    def __init__(self, *, ssl: Optional[ssl.SSLContext] = None, verify_ssl: bool = True,
                 user_agent: Optional[str] = None) -> None:
        """Store the configuration; the ``aiohttp`` session is created later by :meth:`open`.

        Parameters
        ----------
        ssl : :class:`ssl.SSLContext` | None
            Default SSL context applied to all requests.
        verify_ssl : bool, optional
            Flag controlling TLS certificate verification. ``True`` by default.
        user_agent : str | None
            User-Agent header (default ``pypi/hexway-hive-api/<version>``).
        """

        self.user_agent: str = user_agent or USER_AGENT
        self.session: Optional[aiohttp.ClientSession] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None  # the loop the session belongs to
        self._finalizer: Optional[weakref.finalize] = None
        self._session_kwargs: dict[str, Any] = {}
        self._proxies: MutableMapping[str, str] = {}
        self.ssl = ssl
        self.verify_ssl = verify_ssl

    @property
    def is_open(self) -> bool:
        """Whether a session is open."""
        return self.session is not None and not self.session.closed

    async def open(self) -> aiohttp.ClientSession:
        """Create the session on the running event loop, unless one is open already."""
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
        """Close the session (if any). Safe to call more than once."""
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
        """Send a request and return the response body.

        ``expect`` says what the operation returns:

        - ``'auto'`` (default): parsed JSON when the answer is JSON (``None`` for an
          empty JSON body), otherwise the raw bytes;
        - ``'json'``: parsed JSON whatever the content type (``None`` when empty);
        - ``'bytes'``: the raw body, never parsed (file downloads);
        - ``'empty'``: ``None``; the body is read and discarded.

        Other keyword arguments go to :meth:`aiohttp.ClientSession.request`. The
        default SSL context is used unless ``ssl`` is given. The response is always
        read completely and released before this returns.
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
        """Send a request; return status, content type, raw body and the cookies it set.

        Non-2xx answers raise :class:`HiveRestError`, failures without an answer
        :class:`TransportError`. For operations that need more than the body (login).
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
        """The SSL context for a request: ``context`` or the default one, without verification if ``verify`` is false."""
        context = context or self.ssl
        if verify is None:
            verify = self.verify_ssl
        if verify:
            return context
        unverified = ssl.SSLContext(context.protocol) if context is not None else ssl.create_default_context()
        unverified.check_hostname = False
        unverified.verify_mode = ssl.CERT_NONE
        return unverified

    async def clear_session(self) -> bool:
        """Remove all custom headers from the session (the User-Agent is kept)."""
        if self.session is not None:
            self.session.headers.clear()
            self.session.headers["User-Agent"] = self.user_agent
        return True

    async def get(self, *args, **kwargs) -> Union[dict, list, bytes]:
        """Send HTTP ``GET`` request."""

        return await self._send("GET", *args, **kwargs)

    async def post(self, *args, **kwargs) -> Union[dict, list, bytes]:
        """Send HTTP ``POST`` request."""

        return await self._send("POST", *args, **kwargs)

    async def put(self, *args, **kwargs) -> dict:
        """Send HTTP ``PUT`` request."""

        return await self._send("PUT", *args, **kwargs)

    async def patch(self, *args, **kwargs) -> dict:
        """Send HTTP ``PATCH`` request."""

        return await self._send("PATCH", *args, **kwargs)

    async def delete(self, *args, **kwargs) -> dict:
        """Send HTTP ``DELETE`` request."""

        return await self._send("DELETE", *args, **kwargs)

    def update_params(self, **kwargs) -> Self:
        """Update the configuration.

        ``user_agent`` replaces the User-Agent, ``ssl`` the default SSL context,
        ``verify``/``verify_ssl`` turn certificate verification on or off. Other
        keys accepted by :class:`aiohttp.ClientSession` are used when the session
        is created (by the next :meth:`open`); ``None`` values and unknown keys
        are ignored.
        """
        user_agent = kwargs.pop("user_agent", None)
        if user_agent:
            self.user_agent = user_agent
            if self.session is not None:
                self.session.headers["User-Agent"] = user_agent
        if "ssl" in kwargs:
            self.ssl = kwargs.pop("ssl")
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
        """Proxy configuration used for outgoing requests."""

        return self._proxies

    @proxies.setter
    def proxies(self, proxies: Optional[dict]) -> None:
        """Set proxy configuration."""

        if not proxies or not isinstance(proxies, dict):
            proxies = {}
        self._proxies.update(proxies)

    @property
    def params(self) -> MutableMapping[str, Any]:
        """Parameters the session is (or will be) created with."""

        return dict(self._session_kwargs)
