import asyncio
import json
import ssl

import aiohttp
import pytest

from fake_hive import RAW, running
from hexway_hive_api.rest.exceptions import ClientNotConnected
from hexway_hive_api.rest.http_client.async_http_client import AsyncHTTPClient


class DummyResponse:
    def __init__(self) -> None:
        self.status = 200
        self.content_type = ''
        self.cookies = {}

    async def json(self):
        return {}

    async def read(self):
        return b""

    async def text(self):
        return ""

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        pass


class DummySession:
    def __init__(self) -> None:
        self.headers = {}
        self.kwargs = None
        self.closed = False

    def request(self, *args, **kwargs):
        self.kwargs = kwargs
        return DummyResponse()

    async def close(self):
        self.closed = True


def test_update_params_sets_ssl():
    async def run() -> None:
        client = AsyncHTTPClient()
        context = ssl.create_default_context()
        client.update_params(ssl=context)
        assert client.ssl is context
        await client.close()

    asyncio.run(run())


def test_send_uses_default_ssl():
    async def run() -> None:
        client = AsyncHTTPClient()
        client.session = DummySession()
        context = ssl.create_default_context()
        client.update_params(ssl=context)
        await client.get("http://example.com")
        assert client.session.kwargs.get("ssl") is context
        await client.close()

    asyncio.run(run())


def test_update_params_sets_verify_ssl():
    async def run() -> None:
        client = AsyncHTTPClient()
        client.update_params(verify=False)
        assert client.verify_ssl is False
        await client.close()

    asyncio.run(run())


def test_send_respects_verify_flag():
    async def run() -> None:
        client = AsyncHTTPClient()
        client.session = DummySession()
        await client.get("https://example.com", verify=False)
        context = client.session.kwargs.get("ssl")
        assert isinstance(context, ssl.SSLContext)
        assert context.verify_mode == ssl.CERT_NONE
        await client.close()

    asyncio.run(run())


# --- Against tests/fake_hive.py: a real aiohttp session -----------------------


def _with_client(test, **params):
    async def run():
        async with running() as (hive, url):
            client = AsyncHTTPClient()
            client.update_params(**params)
            await client.open()
            try:
                return await test(client, f'{url}/api', hive)
            finally:
                await client.close()
    return asyncio.run(run())


@pytest.mark.parametrize('kind, expect, result', [
    ('object', 'auto', {'a': 1}),
    ('list', 'auto', [1, 2]),
    ('scalar', 'auto', 'text'),
    ('problem-json', 'auto', {'b': 2}),
    ('empty-json', 'auto', None),
    ('no-content', 'auto', b''),
    ('text', 'auto', 'проверка'.encode()),
    ('binary', 'auto', bytes(range(256))),
    ('json-as-text', 'json', {'c': 3}),
    ('no-content', 'json', None),
    ('json-file', 'bytes', b'{"evidence": true}'),
    ('object', 'bytes', b'{"a": 1}'),
    ('object', 'empty', None),
    ('no-content', 'empty', None),
])
def test_response_modes(kind, expect, result):
    async def test(client, api, hive):
        return await client.get(f'{api}/raw/{kind}', expect=expect)
    assert _with_client(test) == result


def test_unknown_mode_is_rejected():
    async def test(client, api, hive):
        with pytest.raises(ValueError):
            await client.get(f'{api}/raw/object', expect='xml')
        assert hive.requests == []  # nothing was sent
    _with_client(test)


def test_no_request_without_an_open_session():
    async def run():
        client = AsyncHTTPClient()
        with pytest.raises(ClientNotConnected):
            await client.get('http://127.0.0.1:9/api/raw/object')
        await client.open()
        await client.close()
        await client.close()  # twice is fine
        with pytest.raises(ClientNotConnected):
            await client.get('http://127.0.0.1:9/api/raw/object')
    asyncio.run(run())


def test_wire_query_json_and_headers_leave_inputs_untouched():
    async def test(client, api, hive):
        params, body, headers = {'offset': 0, 'limit': 5}, {'name': 'x', 'nested': {'a': [1]}}, {'X-Test': '1'}
        before = json.dumps([params, body, headers])
        answer = await client.post(f'{api}/echo', params=params, json=body, headers=headers)
        assert json.dumps([params, body, headers]) == before
        assert answer['query'] == {'offset': '0', 'limit': '5'}
        assert answer['json'] == body
        assert answer['headers']['X-Test'] == '1'
        assert answer['headers']['User-Agent'] == client.user_agent
    _with_client(test)


def test_multipart_form():
    async def test(client, api, hive):
        form = aiohttp.MultipartWriter('form-data')
        for name, value in {'projectName': 'P', 'data': '{"a": 1}'}.items():
            form.append(value).set_content_disposition('form-data', name=name)
        answer = await client.put(f'{api}/echo', data=form)
        assert answer['method'] == 'PUT' and answer['form'] == {'projectName': 'P', 'data': '{"a": 1}'}
    _with_client(test)


def test_responses_are_released():
    """With a pool of one connection, every request must give it back or the next one hangs."""
    async def test(client, api, hive):
        for kind in list(RAW) * 2:
            try:
                await asyncio.wait_for(client.get(f'{api}/raw/{kind}'), 5)
            except ValueError:
                assert kind == 'malformed-json'
        assert len(hive.requests) == 2 * len(RAW)

    async def run():
        async with running() as (hive, url):
            client = AsyncHTTPClient()
            client.update_params(connector=aiohttp.TCPConnector(limit=1))
            await client.open()
            try:
                await test(client, f'{url}/api', hive)
            finally:
                await client.close()
    asyncio.run(run())
