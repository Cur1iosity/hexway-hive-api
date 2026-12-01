"""RestClient: the blocking facade over AsyncRestClient, through the real synchronicity bridge.

Plain blocking code (no event loop of its own) against tests/fake_hive.py, which
runs on 127.0.0.1 in a background thread.
"""

import asyncio

import pytest

from fake_hive import running, running_in_thread
from hexway_hive_api import AsyncRestClient, RestClient
from hexway_hive_api.clients.rest_client import _async_client_of
from hexway_hive_api.rest import exceptions
from hexway_hive_api.rest.enums import ClientState
from hivecontract import recorder

AUTH = {'username': 'user', 'password': 'pw'}


@pytest.fixture(scope='module')
def hive():
    with running_in_thread() as (fake, url):
        yield fake, url


def test_every_async_method_is_blocking_on_the_sync_client():
    assert recorder.public_methods(RestClient) == recorder.public_methods(AsyncRestClient)


def test_blocking_calls_share_one_session(hive):
    fake, url = hive
    client = RestClient(server=url, **AUTH)  # created outside any event loop
    assert client.state is ClientState.NOT_CONNECTED
    client.connect()
    try:
        session = _async_client_of(client).http_client.session
        first = client.get_project('p-1')
        second = client.get_project('p-2')
        assert first == {'projectId': 'p-1', 'user': 'user@ro.ot'} and second['projectId'] == 'p-2'
        assert isinstance(first, dict)  # a value, not a coroutine or future
        assert _async_client_of(client).http_client.session is session
        assert client.state is ClientState.CONNECTED
        assert client.api_url == RestClient.make_api_url_from(url)
    finally:
        client.disconnect()
    assert client.state is ClientState.DISCONNECTED


def test_sync_clients_are_independent(hive):
    fake, url = hive
    one, two = RestClient(server=url, **AUTH), RestClient(server=url, username='other', password='pw')
    one.connect()
    two.connect()
    try:
        assert _async_client_of(one).http_client.session is not _async_client_of(two).http_client.session
        assert one.get_project('p')['user'] == 'user@ro.ot'
        assert two.get_project('p')['user'] == 'other@ro.ot'
    finally:
        one.disconnect()
        two.disconnect()


def test_connection_context_manager(hive):
    fake, url = hive
    with RestClient().connection(server=url, **AUTH) as client:
        assert isinstance(client, RestClient) and client.state is ClientState.CONNECTED
        assert client.get_project('p')['projectId'] == 'p'
    assert client.state is ClientState.DISCONNECTED and _async_client_of(client).http_client.session is None
    with pytest.raises(KeyError):
        with RestClient().connection(server=url, **AUTH) as client:
            raise KeyError('user code')
    assert client.state is ClientState.DISCONNECTED and _async_client_of(client).http_client.session is None


def test_connect_returns_the_client(hive):
    """connect() returns the client itself, so the call can be chained."""
    fake, url = hive
    client = RestClient()
    try:
        assert client.connect(server=url, **AUTH) is client
    finally:
        client.disconnect()
    chained = RestClient(server=url, **AUTH).connect()
    try:
        assert isinstance(chained, RestClient) and chained.get_project('p')['user'] == 'user@ro.ot'
    finally:
        chained.disconnect()

    async def run():
        async with running() as (_fake, async_url):
            native = AsyncRestClient(server=async_url, **AUTH)
            assert await native.connect() is native
            await native.disconnect()

    asyncio.run(run())


def test_reconnect(hive):
    fake, url = hive
    client = RestClient(server=url, **AUTH)
    client.connect()
    client.connect()
    client.disconnect()
    client.disconnect()
    client.connect()
    try:
        assert client.get_project('p')['user'] == 'user@ro.ot'
    finally:
        client.disconnect()


def test_exceptions_are_the_same_classes(hive):
    fake, url = hive
    with pytest.raises(exceptions.ClientNotConnected):
        RestClient(server=url).get_project('p')
    with pytest.raises(exceptions.AuthenticationError) as info:
        RestClient(server=url, username='user', password='wrong').connect()
    assert info.value.status_code == 401
    with pytest.raises(exceptions.MfaRequiredError):
        RestClient(server=url, username='mfa', password='pw').connect()
    with RestClient().connection(server=url, **AUTH) as client:
        client.api_url = f'{url}/api/error/not-found#'
        with pytest.raises(exceptions.HiveRestError) as info:
            client.get_users()
        assert info.value.status_code == 404 and info.value.title == 'Not Found'
        client.api_url = f'{url}/api'


def test_sync_and_async_raise_the_same_error(hive):
    """Same error, same public semantics on both interfaces."""
    fake, url = hive

    def describe(error):
        return type(error), error.status_code, error.path, error.body, str(error)

    with RestClient().connection(server=url, **AUTH) as client:
        client.api_url = f'{url}/api/error/not-found#'
        with pytest.raises(exceptions.HiveRestError) as sync_error:
            client.get_statuses()

    async def run():
        async with running() as (_, async_url):
            async with AsyncRestClient().connection(server=async_url, **AUTH) as client:
                client.api_url = f'{async_url}/api/error/not-found#'
                with pytest.raises(exceptions.HiveRestError) as async_error:
                    await client.get_statuses()
                return async_error.value

    assert describe(sync_error.value) == describe(asyncio.run(run()))


def test_properties(hive):
    fake, url = hive
    client = RestClient(server=url, username='user', proxies={'http': 'http://proxy:3128'})
    assert (client.server, client.username, client.api_url) == (url, 'user', None)
    client.api_url = 'https://hive.invalid:443/api'
    assert client.api_url == 'https://hive.invalid:443/api'
    assert client.proxies == {'http': 'http://proxy:3128'}
    assert RestClient.make_api_url_from('https://hive.local') == 'https://hive.local:443/api'
    with pytest.raises(AttributeError):
        client.http_client  # loop-bound internals do not cross the sync boundary


def test_sync_client_works_from_inside_an_event_loop(hive):
    """Blocking calls from async code still work (they block that loop while they run)."""
    fake, url = hive

    async def run():
        with RestClient().connection(server=url, **AUTH) as client:
            return client.get_project('p')['projectId']

    assert asyncio.run(run()) == 'p'
