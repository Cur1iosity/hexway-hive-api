"""Every request carries the User-Agent pypi/hexway-hive-api/<version> (or a custom one)."""

import asyncio

import aiohttp
import pytest

import hexway_hive_api
from hexway_hive_api import AsyncRestClient, RestClient
from hexway_hive_api.rest import exceptions
from hexway_hive_api._meta import USER_AGENT, get_version
from hexway_hive_api.rest.http_client import HTTPClient


def test_default_user_agent_format():
    assert USER_AGENT == f'pypi/hexway-hive-api/{hexway_hive_api.__version__}'
    assert hexway_hive_api.__version__ == get_version()


@pytest.fixture
def reset_sync_session():
    """HTTPClient.session is shared by all sync clients: restore it after the test."""
    yield
    HTTPClient.user_agent = USER_AGENT
    RestClient()


def test_sync_client_sends_the_user_agent(reset_sync_session):
    client = RestClient()
    assert client.http_client.session.headers['User-Agent'] == USER_AGENT
    client.http_client.add_headers({'Cookie': 'BSESSIONID=x'})
    client.http_client.clear_session()  # what disconnect() does
    assert dict(client.http_client.session.headers) == {'User-Agent': USER_AGENT}


def test_sync_client_custom_user_agent(reset_sync_session):
    client = RestClient(user_agent='my-tool/1.0')
    assert client.http_client.session.headers['User-Agent'] == 'my-tool/1.0'
    client.http_client.clear_session()
    assert client.http_client.session.headers['User-Agent'] == 'my-tool/1.0'


def test_async_client_sends_the_user_agent():
    async def run():
        client = AsyncRestClient()
        try:
            assert client.http_client.session.headers['User-Agent'] == USER_AGENT
            await client.http_client.clear_session()
            assert client.http_client.session.headers['User-Agent'] == USER_AGENT
        finally:
            await client.http_client.close()
    asyncio.run(run())


def test_async_client_keeps_a_custom_user_agent_after_reconnect(monkeypatch):
    async def refuse(self, *args, **kwargs):  # no network: fail right where the login would go out
        raise aiohttp.ClientError('offline test')

    monkeypatch.setattr(aiohttp.ClientSession, 'post', refuse)

    async def run():
        client = AsyncRestClient(user_agent='my-tool/1.0')
        try:
            assert client.http_client.session.headers['User-Agent'] == 'my-tool/1.0'
            await client.http_client.close()  # connect() rebuilds a closed HTTP client
            with pytest.raises(exceptions.RestConnectionError):
                await client.connect(server='https://hive.invalid', username='u', password='p')
            assert client.http_client.user_agent == 'my-tool/1.0'
            assert client.http_client.session.headers['User-Agent'] == 'my-tool/1.0'
        finally:
            await client.http_client.close()
    asyncio.run(run())
