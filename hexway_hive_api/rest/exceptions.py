"""Exceptions raised by the Hive API wrapper.

::

    HiveApiError                      everything the library raises on purpose
    ├── ClientError                   a request did not give a usable answer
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

``ClientError``, ``ClientConnectionError`` and ``SocksProxyError`` are also
importable from ``hexway_hive_api.rest.http_client.exceptions`` (their old home).
Messages never contain credentials, cookies or request headers.
"""

import json
from typing import Any, Mapping, Optional, Union
from urllib.parse import urlsplit

from hexway_hive_api.rest.enums import Guard

#: Longest text/bytes error body kept on an exception.
MAX_ERROR_BODY = 10_000

ErrorBody = Union[dict, list, str, bytes, int, float, bool, None]


class HiveApiError(Exception):
    """Base class of the library's exceptions."""


class ClientError(HiveApiError):
    """A request did not give a usable answer (base of transport, protocol and HTTP errors)."""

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
    """No answer from Hive: connection refused, DNS, TLS, timeout, broken connection.

    The original exception is the ``__cause__``.
    """

    def __init__(self, message: Any = 'Transport error') -> None:
        super().__init__(str(message))


#: Old name of :class:`TransportError`.
ClientConnectionError = TransportError


class SocksProxyError(TransportError):
    """Could not connect through the configured SOCKS proxy."""

    def __init__(self, message: str = "Couldn't connect via provided socks proxy. Check it.") -> None:
        super().__init__(message)


class ProtocolError(ClientError, ValueError):
    """Hive answered, but the answer cannot be read as expected (e.g. malformed JSON).

    It is also a ``ValueError``, which is what such answers raised before.
    """

    def __init__(self, message: str, *, method: Optional[str] = None, url: Optional[str] = None,
                 status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.method = method
        self.path = _safe_path(url)
        self.status_code = status_code


class HiveRestError(ClientError):
    """Hive answered with a non-2xx status.

    Attributes:
        status_code (int): HTTP status (``status`` is the same).
        method (str | None): HTTP method of the request.
        path (str | None): URL path of the request, without query or credentials.
        body: the error body: parsed JSON, else text (cut to ``MAX_ERROR_BODY``).
        detail, title, type, code (str | None): from a JSON error body, when present.
        request_id, retry_after (str | None): from the response headers, when present.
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
        """Same as ``status_code`` (the old attribute name)."""
        return self.status_code

    def _message(self) -> str:
        where = ' '.join(part for part in (self.method, self.path) if part)
        text = ': '.join(str(part) for part in (self.title, self.detail) if part)
        if not text and isinstance(self.body, str):
            text = self.body[:200]
        return f'[{self.status_code}] {where}' + (f' - {text}' if text else '')

    def __str__(self) -> str:
        return self._message()


class RestConnectionError(HiveApiError):
    """Base exception for login and configuration errors."""
    pass


class AuthenticationError(RestConnectionError):
    """Hive refused the login: wrong credentials (401), blocked user (403), no session cookie.

    ``status_code`` is the HTTP status (``None`` when Hive answered 2xx without a
    session cookie); the :class:`HiveRestError` is the ``__cause__`` when there is one.
    """

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class MfaRequiredError(AuthenticationError):
    """Hive wants an MFA token for this user (``POST /session`` answered 204).

    The library has no MFA login flow; use an account without MFA for automation.
    """

    def __init__(self) -> None:
        super().__init__('Hive requires an MFA token for this user; MFA login is not supported.', 204)


class ClientNotConnected(RestConnectionError):
    """Raised when client operations are attempted without authentication."""
    def __init__(self) -> None:
        """Initialize ClientNotConnected."""
        super().__init__('Client is not connected to server. You must authenticate first.')


class ServerNotFound(RestConnectionError):
    """Raised when no server address was supplied."""
    def __init__(self) -> None:
        """Initialize exception instance."""
        super().__init__(f'You must provide server or api_url.')


class IncorrectServerUrl(RestConnectionError):
    """Raised when a server URL cannot be parsed."""
    def __init__(self, message: str = None) -> None:
        """Initialize exception instance."""
        if not message:
            super().__init__('Incorrect server URL.')
        else:
            super().__init__(message)


class GuardError(Exception):
    """Base exception for guard related errors."""
    pass


class GuardIsNotDefined(GuardError):
    """Raised when an undefined guard name is provided."""
    def __init__(self, guard_name: str = None) -> None:
        """Initialize exception instance."""
        super().__init__(f'Control {guard_name} is not defined. You must provide guard from list: {", ".join(Guard)}.')


def _safe_path(url: Optional[str]) -> Optional[str]:
    """The path of ``url``: no scheme, host, user info or query."""
    return urlsplit(str(url)).path or None if url else None


def _bounded(body: ErrorBody) -> ErrorBody:
    if isinstance(body, (str, bytes)) and len(body) > MAX_ERROR_BODY:
        return body[:MAX_ERROR_BODY]
    return body


def error_body(raw: bytes, content_type: str) -> ErrorBody:
    """Readable form of an error body: parsed JSON when it is JSON, else text."""
    if not raw.strip():
        return None
    if 'json' in (content_type or ''):
        try:
            return json.loads(raw)
        except ValueError:
            pass
    return raw[:MAX_ERROR_BODY].decode('utf-8', errors='replace')
