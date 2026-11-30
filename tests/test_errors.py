"""How failures reach the caller: HiveRestError, TransportError, ProtocolError.

Against tests/fake_hive.py with a real aiohttp session; see rest/exceptions.py.
"""

import asyncio
import logging
from types import SimpleNamespace

import aiohttp
import pytest

import fake_hive
from fake_hive import running
from hexway_hive_api import AsyncRestClient
from hexway_hive_api.rest import exceptions
from hexway_hive_api.rest.exceptions import (MAX_ERROR_BODY, HiveApiError, HiveRestError, ProtocolError,
                                             TransportError)
from hexway_hive_api.rest.http_client.async_http_client import AsyncHTTPClient
from hexway_hive_api.rest.http_client.exceptions import ClientConnectionError, ClientError

PASSWORD = 'secret-password'
AUTH = {'username': 'user', 'password': PASSWORD}


@pytest.fixture(autouse=True)
def secret_password(monkeypatch):
    monkeypatch.setitem(fake_hive.USERS, 'user@ro.ot', PASSWORD)


def _with_hive(test, **client_params):
    async def run():
        async with running() as (hive, url):
            async with AsyncRestClient(server=url, **client_params).connection(**AUTH) as client:
                return await test(client, f'{url}/api', hive)
    return asyncio.run(run())


def _error(kind, method='GET'):
    async def test(client, api, hive):
        with pytest.raises(HiveRestError) as info:
            await client.http_client._send(method, f'{api}/error/{kind}?token=query-secret')
        return info.value, hive
    return _with_hive(test)


def test_json_error_keeps_the_fields_hive_sent():
    error, _ = _error('not-found')
    assert (error.status_code, error.status, error.method, error.path) == (404, 404, 'GET', '/api/error/not-found')
    assert error.body == {'detail': 'Project not found', 'status': 404, 'title': 'Not Found', 'type': 'about:blank'}
    assert (error.title, error.detail, error.type) == ('Not Found', 'Project not found', 'about:blank')
    assert str(error) == '[404] GET /api/error/not-found - Not Found: Project not found'


@pytest.mark.parametrize('kind, status, body', [
    ('validation-list', 400, [{'loc': ['name'], 'msg': 'required'}]),
    ('text', 500, 'Internal Server Error'),
    ('empty', 403, None),
    ('unknown-status', 499, {'title': 'Odd'}),
    ('malformed-json', 500, '{"title": '),
])
def test_every_error_body_shape(kind, status, body):
    error, _ = _error(kind)
    assert error.status_code == status and error.body == body


def test_server_metadata_is_kept():
    error, _ = _error('not-ready')
    assert error.status_code == 425 and error.retry_after == '3'
    error, _ = _error('rate-limited')
    assert (error.status_code, error.code, error.request_id) == (429, 'RATE', 'req-1')


def test_large_bodies_are_cut():
    error, _ = _error('huge-html')
    assert error.status_code == 502 and len(error.body) == MAX_ERROR_BODY
    assert len(str(error)) < 300


def test_errors_do_not_leak_secrets(caplog):
    caplog.set_level(logging.DEBUG)
    error, hive = _error('not-found')
    cookie = hive.requests[-2]['cookie']  # the request that failed carried the session cookie
    assert cookie
    client_logs = ' | '.join(r.getMessage() for r in caplog.records if not r.name.startswith('aiohttp.access'))
    texts = [str(error), repr(error), repr(error.details), repr(error.args), client_logs]
    for text in texts:
        for secret in (PASSWORD, 'query-secret', 'BSESSIONID', cookie, 'Cookie'):
            assert secret not in text, f'{secret!r} leaked: {text[:200]}'


def test_old_catch_paths_still_work():
    error, _ = _error('not-found')
    assert isinstance(error, ClientError) and isinstance(error, HiveApiError)
    assert issubclass(TransportError, ClientError) and ClientConnectionError is TransportError
    assert issubclass(ProtocolError, ValueError) and issubclass(ProtocolError, ClientError)
    assert issubclass(exceptions.RestConnectionError, HiveApiError)
    old_style = HiveRestError({'status': 400, 'title': 'Bad', 'detail': 'd', 'type': 't'})
    assert (old_style.status, old_style.title, old_style.detail, old_style.type) == (400, 'Bad', 'd', 't')


def test_http_errors_of_methods_are_not_turned_into_connection_errors():
    """get_users used to replace any HTTP error with RestConnectionError."""
    async def test(client, api, hive):
        client.api_url = f'{api}/error/not-found#'  # every method URL now ends up on the 404 route
        with pytest.raises(HiveRestError) as info:
            await client.get_users()
        assert info.value.status_code == 404
        assert not isinstance(info.value, exceptions.RestConnectionError)
    _with_hive(test)


def test_malformed_json_is_a_protocol_error():
    async def test(client, api, hive):
        with pytest.raises(ProtocolError) as info:
            await client.http_client.get(f'{api}/raw/malformed-json')
        assert info.value.status_code == 200 and info.value.path == '/api/raw/malformed-json'
        with pytest.raises(ProtocolError):
            await client.http_client.get(f'{api}/raw/text', expect='json')
    _with_hive(test)


def test_connection_refused_is_a_transport_error():
    async def run():
        async with running() as (hive, url):
            pass  # nothing listens there any more
        client = AsyncHTTPClient()
        await client.open()
        try:
            with pytest.raises(TransportError) as info:
                await client.get(f'{url}/api/raw/object')
            assert isinstance(info.value.__cause__, aiohttp.ClientConnectionError)
        finally:
            await client.close()
    asyncio.run(run())


def test_timeout_is_a_transport_error():
    async def test(client, api, hive):
        with pytest.raises(TransportError) as info:
            await client.http_client.get(f'{api}/slow')
        assert isinstance(info.value.__cause__, TimeoutError)
    _with_hive(test, timeout=aiohttp.ClientTimeout(total=0.3))


def _connection_key():
    return SimpleNamespace(ssl=True, host='hive.invalid', port=443, is_ssl=lambda: True)


@pytest.mark.parametrize('failure', [
    aiohttp.ServerDisconnectedError(),
    aiohttp.ClientPayloadError('broken body'),
    aiohttp.ClientConnectorError(_connection_key(), OSError(11001, 'getaddrinfo failed')),  # DNS
    aiohttp.ClientConnectorCertificateError(_connection_key(), ValueError('bad certificate')),  # TLS
], ids=lambda e: type(e).__name__)
def test_aiohttp_failures_become_transport_errors(failure):
    class FailingSession:
        closed = False

        def request(self, *args, **kwargs):
            raise failure

    async def run():
        client = AsyncHTTPClient()
        client.session = FailingSession()
        with pytest.raises(TransportError) as info:
            await client.get('https://hive.invalid/api/user/')
        assert info.value.__cause__ is failure
    asyncio.run(run())


def test_a_failed_write_is_not_repeated():
    async def test(client, api, hive):
        before = len(hive.requests)
        with pytest.raises(HiveRestError):
            await client.http_client.post(f'{api}/error/text', json={'a': 1})
        with pytest.raises(TransportError):
            await client.http_client.post(f'{api}/drop', json={'a': 1})
        assert [r['path'] for r in hive.requests[before:]] == ['/api/error/text', '/api/drop']
    _with_hive(test)


def test_cancellation_is_not_an_http_error():
    async def test(client, api, hive):
        task = asyncio.create_task(client.http_client.get(f'{api}/slow'))
        while not any(r['path'] == '/api/slow' for r in hive.requests):
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    _with_hive(test)
