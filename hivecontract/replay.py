"""Replay recorded Hive traffic (tests/fixtures/hive-<version>/) to the library's clients.

A replay session stands in for ``requests.Session`` / ``aiohttp.ClientSession``.
For every request the library sends it takes the next recorded exchange, checks
that the request matches (method, path, query, JSON body, form fields) and answers
with the recorded response. ``<redacted>`` in a recording matches any value.
"""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlsplit

import aiohttp
import requests

from hivecontract.recorder import _form_from_aiohttp, _form_from_requests_files

REDACTED = '<redacted>'


def describe_request(api_url: str, method: str, url: str, kwargs: Dict[str, Any]) -> Dict[str, Any]:
    """The comparable part of a request, in the fixture format."""
    split = urlsplit(str(url))
    base = f'{split.scheme}://{split.netloc}{split.path}'
    path = base[len(api_url):] if base.startswith(api_url) else base
    query = parse_qs(split.query, keep_blank_values=True)
    for key, value in (kwargs.get('params') or {}).items():
        query.setdefault(key, []).append(str(value))
    request: Dict[str, Any] = {'method': method.upper(), 'path': path}
    if query:
        request['query'] = query
    if 'json' in kwargs:
        request['json'] = kwargs['json']
    if 'files' in kwargs:
        request['form'] = _form_from_requests_files(kwargs['files'])
    elif 'data' in kwargs and kwargs['data'] is not None:
        form = _form_from_aiohttp(kwargs['data'])
        request['form'] = form if form is not None else {'<unsupported data>': type(kwargs['data']).__name__}
    return request


def _comparable(value: Any) -> Any:
    """Parse JSON held in strings (the `data` form field) so key order does not matter."""
    if isinstance(value, dict):
        return {k: _comparable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_comparable(v) for v in value]
    if isinstance(value, str) and value[:1] in '[{':
        try:
            return _comparable(json.loads(value))
        except ValueError:
            return value
    return value


def _matches(expected: Any, actual: Any) -> bool:
    if expected == REDACTED:
        return True
    if isinstance(expected, dict) and isinstance(actual, dict):
        return expected.keys() == actual.keys() and all(_matches(expected[k], actual[k]) for k in expected)
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(_matches(e, a) for e, a in zip(expected, actual))
    return expected == actual


class Script:
    """The recorded exchanges of one case, consumed in order."""

    def __init__(self, exchanges: List[Dict[str, Any]], api_url: str) -> None:
        self.exchanges = list(exchanges)
        self.api_url = api_url
        self.position = 0
        self.problems: List[str] = []

    def answer(self, method: str, url: str, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        actual = describe_request(self.api_url, method, url, kwargs)
        if self.position >= len(self.exchanges):
            self.problems.append(f'unexpected extra request: {actual}')
            return {'status': 500, 'contentType': 'application/json', 'json': {'title': 'not recorded'}}
        exchange = self.exchanges[self.position]
        self.position += 1
        expected = exchange['request']
        for key in sorted(set(expected) | set(actual)):
            if not _matches(_comparable(expected.get(key)), _comparable(actual.get(key))):
                self.problems.append(f'request #{self.position} {key}: expected {expected.get(key)!r}, '
                                     f'got {actual.get(key)!r}')
        return exchange['response']

    @property
    def done(self) -> bool:
        return self.position == len(self.exchanges)


def response_body(response: Dict[str, Any]) -> Any:
    """What the library returns for a recorded response (parsed JSON or bytes)."""
    if 'json' in response:
        return response['json']
    if 'text' in response:
        return response['text'].encode('utf-8')
    return base64.b64decode(response.get('base64', ''))


class _SyncResponse:
    def __init__(self, recorded: Dict[str, Any]) -> None:
        self.status_code = recorded['status']
        self._recorded = recorded
        body = response_body(recorded)
        self.content = json.dumps(body).encode() if 'json' in recorded else body
        self.headers = {'Content-Type': recorded.get('contentType', '')}
        self.cookies = {'BSESSIONID': 'replay-session'}

    def json(self) -> Any:
        if 'json' not in self._recorded:
            raise requests.exceptions.JSONDecodeError('not JSON', '', 0)
        return self._recorded['json']


class SyncReplaySession:
    """Stands in for ``requests.Session`` inside ``HTTPClient``."""

    def __init__(self, script: Script) -> None:
        self.script = script
        self.headers: Dict[str, str] = {}
        self.proxies: Dict[str, str] = {}

    def request(self, method: str, url: str, **kwargs: Any) -> _SyncResponse:
        return _SyncResponse(self.script.answer(method, url, kwargs))

    def post(self, url: str, **kwargs: Any) -> _SyncResponse:
        return self.request('POST', url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> _SyncResponse:
        return self.request('DELETE', url, **kwargs)


class _AsyncResponse:
    def __init__(self, recorded: Dict[str, Any]) -> None:
        self.status = recorded['status']
        self.content_type = recorded.get('contentType', '')
        self._recorded = recorded
        self.cookies = {'BSESSIONID': SimpleNamespace(value='replay-session')}
        self.request_info = SimpleNamespace(headers={}, real_url='replay', method='?', url='replay')

    async def json(self) -> Any:
        if 'json' not in self._recorded:
            raise aiohttp.ContentTypeError(self.request_info, ())  # type: ignore[arg-type]
        return self._recorded['json']

    async def read(self) -> bytes:
        body = response_body(self._recorded)
        return json.dumps(body).encode() if 'json' in self._recorded else body

    async def __aenter__(self) -> '_AsyncResponse':
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None


class AsyncReplaySession:
    """Stands in for ``aiohttp.ClientSession`` inside ``AsyncHTTPClient``."""

    def __init__(self, script: Script) -> None:
        self.script = script
        self.headers: Dict[str, str] = {}
        self.closed = False

    def request(self, method: str, url: str, **kwargs: Any) -> _AsyncResponse:
        return _AsyncResponse(self.script.answer(method, url, kwargs))

    async def post(self, url: str, **kwargs: Any) -> _AsyncResponse:
        return self.request('POST', url, **kwargs)

    async def delete(self, url: str, **kwargs: Any) -> _AsyncResponse:
        return self.request('DELETE', url, **kwargs)

    async def close(self) -> None:
        self.closed = True


def load_fixtures(directory: Any) -> Dict[str, Any]:
    """{'index': ..., 'deviations': ..., 'calls': {call: [case, ...]}} from a fixtures directory."""
    from pathlib import Path

    directory = Path(directory)
    calls = {}
    for path in sorted((directory / 'calls').glob('*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        calls[data['call']] = data['cases']
    return {
        'index': json.loads((directory / 'index.json').read_text(encoding='utf-8')),
        'deviations': json.loads((directory / 'spec-deviations.json').read_text(encoding='utf-8')),
        'calls': calls,
    }


def newest_fixtures_dir(root: Any) -> Optional[Any]:
    from pathlib import Path

    from hivecontract.__main__ import version_key

    dirs = [d for d in Path(root).glob('hive-*') if (d / 'index.json').is_file()]
    return max(dirs, key=lambda d: version_key(d.name[len('hive-'):]), default=None)
