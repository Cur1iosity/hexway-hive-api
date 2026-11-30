"""AsyncRestClient: configuration, TLS options and the session lifecycle.

Lifecycle tests run a real aiohttp session against tests/fake_hive.py on 127.0.0.1.
"""

import asyncio
import gc
import ssl
import warnings

import aiohttp
import pytest

from fake_hive import running
from hexway_hive_api import AsyncRestClient
from hexway_hive_api.rest import exceptions
from hexway_hive_api.rest.enums import ClientState

AUTH = {'username': 'user', 'password': 'pw'}


class DummyCookie:
    def __init__(self, value: str = "cookie") -> None:
        self.value = value


class CapturingSession:
    """Stands in for the aiohttp session to see the arguments of the login request."""

    def __init__(self) -> None:
        self.headers = {}
        self.captured = None
        self.closed = False

    def request(self, method, url, **kwargs):
        self.captured = kwargs.get("ssl")

        class Response:
            status = 200
            content_type = 'application/json'
            cookies = {"BSESSIONID": DummyCookie()}

            async def read(self):
                return b'{}'

            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc):
                return None
        return Response()

    async def close(self):
        self.closed = True


def test_make_api_url_from() -> None:
    """Ensure API URL is built correctly from server string."""
    url = AsyncRestClient.make_api_url_from('https://hive.local')
    assert url == 'https://hive.local:443/api'


def test_proxies_property() -> None:
    client = AsyncRestClient()
    client.proxies = {"http": "http://proxy"}
    assert client.proxies.get("http") == "http://proxy"


def test_constructor_needs_no_event_loop() -> None:
    """Creating a client opens nothing: no session, no loop, no network."""
    client = AsyncRestClient(server='https://hive.invalid', **AUTH)
    assert client.http_client.session is None
    assert client.state is ClientState.NOT_CONNECTED


def test_connect_respects_verify_false() -> None:
    """SSL context should disable verification when verify is False."""
    async def run() -> None:
        client = AsyncRestClient()
        client.http_client.session = CapturingSession()
        await client.connect(server="https://hive.local", api_url="https://hive.local/api",
                             username="u", password="p", verify=False)
        context = client.http_client.session.captured
        assert isinstance(context, ssl.SSLContext)
        assert context.verify_mode == ssl.CERT_NONE

    asyncio.run(run())


def test_connect_uses_ssl_context(monkeypatch) -> None:
    """SSL context from ``cert`` parameter should be passed to the login request."""
    monkeypatch.setattr(AsyncRestClient, "_make_ssl_context", staticmethod(lambda cert: ssl.create_default_context()))

    async def run() -> None:
        client = AsyncRestClient(cert="path/to/cert.pem")
        client.http_client.session = CapturingSession()
        await client.connect(server="https://hive.local", api_url="https://hive.local/api", username="u", password="p")
        assert isinstance(client.http_client.session.captured, ssl.SSLContext)

    asyncio.run(run())


def test_requests_reuse_one_session() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            client = AsyncRestClient(server=url, **AUTH)
            await client.connect()
            session = client.http_client.session
            first = await client.get_project('p-1')
            more = await asyncio.gather(*(client.get_project(f'p-{i}') for i in range(2, 5)))
            assert client.http_client.session is session
            assert first == {'projectId': 'p-1', 'user': 'user@ro.ot'}
            assert [p['projectId'] for p in more] == ['p-2', 'p-3', 'p-4']
            assert len({r['cookie'] for r in hive.requests if r['method'] == 'GET'}) == 1
            await client.disconnect()

    asyncio.run(run())


def test_clients_have_their_own_cookie_jars() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            one = AsyncRestClient(server=url, **AUTH)
            two = AsyncRestClient(server=url, username='other', password='pw')
            await one.connect()
            await two.connect()
            assert one.http_client.session is not two.http_client.session
            assert (await one.get_project('p'))['user'] == 'user@ro.ot'
            assert (await two.get_project('p'))['user'] == 'other@ro.ot'
            await one.disconnect()
            await two.disconnect()

    asyncio.run(run())


def test_failed_login_closes_the_session() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            client = AsyncRestClient(server=url, username='user', password='wrong')
            with pytest.raises(exceptions.RestConnectionError):
                await client.connect()
            assert client.http_client.session is None
            assert client.state is not ClientState.CONNECTED
            with pytest.raises(exceptions.ClientNotConnected):
                await client.get_project('p')

    asyncio.run(run())


def test_connection_failure_closes_the_session() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            pass  # the server is gone: nothing listens on that port any more
        client = AsyncRestClient(server=url, **AUTH)
        with pytest.raises(exceptions.RestConnectionError):
            await client.connect()
        assert client.http_client.session is None

    asyncio.run(run())


def test_requests_outside_a_session_raise_client_not_connected() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            client = AsyncRestClient(server=url, **AUTH)
            with pytest.raises(exceptions.ClientNotConnected):
                await client.get_project('p')
            await client.connect()
            await client.disconnect()
            with pytest.raises(exceptions.ClientNotConnected):
                await client.get_project('p')
            assert [r['method'] for r in hive.requests] == ['POST', 'DELETE']

    asyncio.run(run())


def test_disconnect_is_safe_to_repeat() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            client = AsyncRestClient(server=url, **AUTH)
            assert await client.disconnect() is True  # before connect: nothing is sent
            await client.connect()
            assert await client.disconnect() is True
            assert await client.disconnect() is True
            assert client.state is ClientState.DISCONNECTED
            assert client.http_client.session is None
            assert [r['method'] for r in hive.requests] == ['POST', 'DELETE']

    asyncio.run(run())


def test_disconnect_closes_the_session_when_logout_fails() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            client = AsyncRestClient(server=url, **AUTH)
            await client.connect()
            session = client.http_client.session
            hive.sessions.clear()  # the server already forgot the session: logout answers 401
            await client.disconnect()
            assert session.closed and client.http_client.session is None

    asyncio.run(run())


def test_reconnect() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            client = AsyncRestClient(server=url, **AUTH)
            await client.connect()
            first = client.http_client.session
            await client.connect()  # again while connected: the old session is dropped first
            second = client.http_client.session
            assert first.closed and not second.closed
            await client.disconnect()
            await client.connect()  # after disconnect: a new session
            assert client.http_client.session not in (first, second)
            assert (await client.get_project('p'))['user'] == 'user@ro.ot'
            await client.disconnect()

    asyncio.run(run())


def test_connection_closes_on_error_and_cancellation() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            client = AsyncRestClient(server=url)
            with pytest.raises(KeyError):
                async with client.connection(**AUTH):
                    raise KeyError('user code')
            assert client.http_client.session is None

            async def slow_job() -> None:
                async with client.connection(**AUTH):
                    await client.http_client.get(f'{url}/api/slow')

            task = asyncio.create_task(slow_job())
            while not any(r['path'] == '/api/slow' for r in hive.requests):
                await asyncio.sleep(0.01)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert client.http_client.session is None
            assert hive.requests[-1]['method'] == 'DELETE'

    asyncio.run(run())


def test_no_unclosed_session_warnings() -> None:
    async def run() -> None:
        async with running() as (hive, url):
            async with AsyncRestClient().connection(server=url, **AUTH) as client:
                await client.get_project('p')
            failed = AsyncRestClient(server=url, username='user', password='wrong')
            with pytest.raises(exceptions.RestConnectionError):
                await failed.connect()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        asyncio.run(run())
        gc.collect()
    assert not [w for w in caught if issubclass(w.category, ResourceWarning)]


@pytest.mark.parametrize('username, error, status', [
    ('user', None, None),
    ('wrong-password', exceptions.AuthenticationError, 401),
    ('blocked', exceptions.AuthenticationError, 403),
    ('mfa', exceptions.MfaRequiredError, 204),
    ('odd', exceptions.AuthenticationError, 200),
])
def test_login_outcomes(username, error, status):
    """Success, refused (401/403/no cookie) and MFA-required are told apart."""
    async def run():
        async with running() as (hive, url):
            client = AsyncRestClient(server=url, username=username.replace('wrong-password', 'user'),
                                     password='bad' if username == 'wrong-password' else 'pw')
            if error is None:
                await client.connect()
                assert client.state is ClientState.CONNECTED
                await client.disconnect()
                return
            with pytest.raises(error) as info:
                await client.connect()
            assert isinstance(info.value, exceptions.RestConnectionError)  # old catch path
            assert info.value.status_code == status
            assert client.state is not ClientState.CONNECTED and client.http_client.session is None
            assert [r['method'] for r in hive.requests] == ['POST']  # tried once, never repeated

    asyncio.run(run())


@pytest.mark.parametrize('credentials', [{}, {'username': 'user'}, {'password': 'pw'}, {'username': '', 'password': 'pw'}])
def test_both_credentials_are_required(credentials):
    async def run():
        client = AsyncRestClient(server='https://hive.invalid', **credentials)
        with pytest.raises(exceptions.RestConnectionError, match='username and password'):
            await client.connect()
        assert client.http_client.session is None  # nothing was opened or sent

    asyncio.run(run())


def test_connection_failure_is_a_connection_error_with_the_transport_cause():
    async def run():
        async with running() as (hive, url):
            pass
        client = AsyncRestClient(server=url, **AUTH)
        with pytest.raises(exceptions.RestConnectionError) as info:
            await client.connect()
        assert isinstance(info.value.__cause__, exceptions.TransportError)
        assert not isinstance(info.value, exceptions.AuthenticationError)

    asyncio.run(run())
