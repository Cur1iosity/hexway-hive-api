"""Exceptions of the library.

::

    HiveApiError                      everything the library raises on purpose
    ├── ClientError                   a request got no usable answer
    │   ├── TransportError            no answer: connection, DNS, TLS, timeout
    │   │   └── SocksProxyError       (alias: ClientConnectionError = TransportError)
    │   ├── ProtocolError             an answer that cannot be read (malformed JSON); also a ValueError
    │   └── HiveRestError             Hive answered with a non-2xx status
    └── RestConnectionError           login/configuration problems
        ├── AuthenticationError       login refused (401/403/no cookie)
        │   └── MfaRequiredError      login needs an MFA token (204)
        ├── ClientNotConnected        a request without an open session
        ├── ServerNotFound
        └── IncorrectServerUrl

``ClientError``, ``ClientConnectionError`` and ``SocksProxyError`` can also be
imported from ``hexway_hive_api.rest.http_client.exceptions``, where they were
before 0.4. Messages never contain passwords, cookies or request headers.
"""

import json
from typing import Any, Mapping, Optional, Union
from urllib.parse import urlsplit

from hexway_hive_api.rest.enums import Guard

#: Longest text error body kept on an exception, in characters.
MAX_ERROR_BODY = 10_000

ErrorBody = Union[dict, list, str, bytes, int, float, bool, None]


class HiveApiError(Exception):
    """Base class of all exceptions the library raises."""


class ClientError(HiveApiError):
    """A request got no usable answer.

    Base class of TransportError, ProtocolError and HiveRestError.
    """

    def __init__(self, message: str, content: Optional[Any] = None, details: Optional[dict[str, Any]] = None):
        super().__init__(message)
        self.content = content
        self.details = details

    def __str__(self) -> str:
        base = super().__str__()
        if self.details:
            return f"{base} | Details: {self.details}"
        return base


class TransportError(ClientError):
    """Hive did not answer: connection refused, DNS, TLS, timeout or a broken connection.

    The aiohttp exception is the ``__cause__``.
    """

    def __init__(self, message: Any = 'Transport error') -> None:
        super().__init__(str(message))


#: Old name of :class:`TransportError`.
ClientConnectionError = TransportError


class SocksProxyError(TransportError):
    """Could not connect through a SOCKS proxy.

    Kept for old ``except`` clauses. SOCKS proxies are not supported since 0.4, so
    the library does not raise it.
    """

    def __init__(self, message: str = "Couldn't connect via provided socks proxy. Check it.") -> None:
        super().__init__(message)


class ProtocolError(ClientError, ValueError):
    """Hive answered, but the body cannot be read, e.g. invalid JSON.

    Also a ValueError, which such answers raised before 0.4.
    """

    def __init__(self, message: str, *, method: Optional[str] = None, url: Optional[str] = None,
                 status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.method = method
        self.path = _safe_path(url)
        self.status_code = status_code


class HiveRestError(ClientError):
    """Hive answered with an error status (not 2xx).

    Attributes:
        status_code: HTTP status. ``status`` holds the same value.
        method: HTTP method of the request.
        path: URL path of the request, without the query.
        body: Error body: parsed JSON, or text cut to ``MAX_ERROR_BODY`` characters.
        detail, title, type, code: Fields of a JSON error body, when present.
        request_id, retry_after: The ``X-Request-Id`` and ``Retry-After`` headers,
            when present.
    """

    def __init__(self, status_code: Union[int, Mapping[str, Any], None] = None, *, method: Optional[str] = None,
                 url: Optional[str] = None, body: ErrorBody = None,
                 headers: Optional[Mapping[str, str]] = None) -> None:
        if isinstance(status_code, Mapping):  # old form: HiveRestError({'status': ..., 'title': ...})
            body, status_code = dict(status_code), status_code.get('status')
        self.status_code: Optional[int] = status_code
        self.method = method
        self.path = _safe_path(url)
        self.body: ErrorBody = _bounded(body)
        fields = body if isinstance(body, Mapping) else {}
        self.detail = fields.get('detail')
        self.title = fields.get('title')
        self.type = fields.get('type')
        self.code = fields.get('code')
        headers = headers or {}
        self.request_id = headers.get('X-Request-Id') or headers.get('X-Request-ID')
        self.retry_after = headers.get('Retry-After')
        super().__init__(self._message(), content=self.body,
                         details={'method': method, 'path': self.path, 'status': status_code, 'content': self.body})

    @property
    def status(self) -> Optional[int]:
        """Same as ``status_code``, its old name."""
        return self.status_code

    def _message(self) -> str:
        """Build the message: status, method, path and the error text."""
        where = ' '.join(part for part in (self.method, self.path) if part)
        text = ': '.join(str(part) for part in (self.title, self.detail) if part)
        if not text and isinstance(self.body, str):
            text = self.body[:200]
        return f'[{self.status_code}] {where}' + (f' - {text}' if text else '')

    def __str__(self) -> str:
        return self._message()


class RestConnectionError(HiveApiError):
    """Login or configuration problem."""


class AuthenticationError(RestConnectionError):
    """Hive refused the login.

    ``status_code`` is the status of Hive's answer: 401 for wrong credentials, 403
    for a blocked user, or a 2xx status when Hive set no session cookie. After an
    error answer, the HiveRestError is the ``__cause__``.
    """

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class MfaRequiredError(AuthenticationError):
    """The account needs an MFA code to log in (``POST /session`` answered 204).

    The library cannot log in with MFA. Use an account without MFA for scripts.
    """

    def __init__(self) -> None:
        super().__init__('Hive requires an MFA token for this user; MFA login is not supported.', 204)


class ClientNotConnected(RestConnectionError):
    """A request was made before ``connect`` or after ``disconnect``."""

    def __init__(self) -> None:
        super().__init__('Client is not connected to server. You must authenticate first.')


class ServerNotFound(RestConnectionError):
    """Neither ``server`` nor ``api_url`` is set."""

    def __init__(self) -> None:
        super().__init__(f'You must provide server or api_url.')


class IncorrectServerUrl(RestConnectionError):
    """The server address cannot be parsed."""

    def __init__(self, message: str = None) -> None:
        if not message:
            super().__init__('Incorrect server URL.')
        else:
            super().__init__(message)


class GuardError(Exception):
    """Base class of the guard errors. The library does not use it."""


class GuardIsNotDefined(GuardError):
    """Unknown guard name. The library does not use it."""

    def __init__(self, guard_name: str = None) -> None:
        super().__init__(f'Control {guard_name} is not defined. You must provide guard from list: {", ".join(Guard)}.')


def _safe_path(url: Optional[str]) -> Optional[str]:
    """Return the path of ``url``, without scheme, host, user info and query."""
    return urlsplit(str(url)).path or None if url else None


def _bounded(body: ErrorBody) -> ErrorBody:
    """Cut a text body to ``MAX_ERROR_BODY`` characters."""
    if isinstance(body, (str, bytes)) and len(body) > MAX_ERROR_BODY:
        return body[:MAX_ERROR_BODY]
    return body


def error_body(raw: bytes, content_type: str) -> ErrorBody:
    """Return an error body in readable form: parsed JSON for a JSON body, else text."""
    if not raw.strip():
        return None
    if 'json' in (content_type or ''):
        try:
            return json.loads(raw)
        except ValueError:
            pass
    return raw[:MAX_ERROR_BODY].decode('utf-8', errors='replace')
