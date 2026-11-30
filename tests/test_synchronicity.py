"""What the sync client relies on from synchronicity, checked on a small stand-in class.

RestClient is going to be ``Synchronizer().wrap(AsyncRestClient)``. These tests pin
the behavior of the pinned synchronicity version that this needs, so an upgrade
that changes it fails here and not in users' scripts.
"""

import asyncio
import inspect
import threading
from typing import AsyncGenerator, Optional, Self

import pytest
from synchronicity import Synchronizer
from synchronicity.async_wrap import asynccontextmanager


class Failed(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f'status {status}')
        self.status = status


class _Impl:
    """Stand-in for AsyncRestClient."""

    def __init__(self, *, server: Optional[str] = None, **other) -> None:
        self._server = server
        self._loop: Optional[asyncio.AbstractEventLoop] = None  # created lazily, like the HTTP session
        self.hidden = 'instance attribute'

    @property
    def server(self) -> Optional[str]:
        return self._server

    @server.setter
    def server(self, value: Optional[str]) -> None:
        self._server = value

    @property
    def connected(self) -> bool:
        return self._loop is not None

    async def connect(self, *, server: Optional[str] = None, **other) -> None:
        self._loop = asyncio.get_running_loop()

    async def disconnect(self) -> bool:
        self._loop = None
        return True

    @asynccontextmanager
    async def connection(self, **kwargs) -> AsyncGenerator[Self, None]:
        await self.connect(**kwargs)
        try:
            yield self
        finally:
            await self.disconnect()

    @staticmethod
    def make_api_url_from(server: str, port: Optional[int] = None) -> str:
        return f'{server}:{port}/api'

    async def get_thing(self, thing_id: str, offset: int = 0, *, limit: int = 100) -> dict:
        """Get a thing."""
        assert asyncio.get_running_loop() is self._loop, 'not on the loop the client connected on'
        return {'id': thing_id, 'offset': offset, 'limit': limit, 'thread': threading.current_thread().name}

    async def get_bytes(self) -> bytes:
        return b'raw'

    async def fail(self, status: int) -> None:
        raise Failed(status)


Client = Synchronizer().wrap(_Impl, name='Client', target_module=__name__)


def test_calls_block_and_return_plain_values():
    client = Client()
    client.connect()
    first = client.get_thing('a', 1, limit=5)
    second = client.get_thing('b')
    assert first == {'id': 'a', 'offset': 1, 'limit': 5, 'thread': first['thread']}
    assert first['thread'] == second['thread'] != threading.current_thread().name  # one loop thread
    assert client.get_bytes() == b'raw'
    assert client.disconnect() is True


def test_signatures_and_docs_are_kept():
    assert str(inspect.signature(Client.get_thing)) == str(inspect.signature(_Impl.get_thing))
    assert str(inspect.signature(Client.__init__)) == str(inspect.signature(_Impl.__init__))
    assert Client.get_thing.__doc__ == 'Get a thing.'
    assert Client.__doc__ == _Impl.__doc__


def test_properties_and_static_methods():
    client = Client(server='https://a')
    assert client.server == 'https://a'
    client.server = 'https://b'
    assert client.server == 'https://b'
    assert Client.make_api_url_from('https://h', 1) == 'https://h:1/api'


def test_instance_attributes_are_not_reachable():
    """Anything public on the sync client must be a property or a method."""
    with pytest.raises(AttributeError):
        Client().hidden


def test_exceptions_keep_their_class():
    with pytest.raises(Failed) as info:
        Client().fail(404)
    assert info.value.status == 404


def test_connection_is_a_sync_context_manager():
    with Client().connection() as client:
        assert isinstance(client, Client) and client.connected
    assert not client.connected
    with pytest.raises(KeyError):
        with Client().connection() as client:
            raise KeyError('user code')
    assert not client.connected


def test_instances_are_independent():
    one, two = Client(), Client()
    one.connect()
    assert one.connected and not two.connected


def test_construction_inside_a_running_loop():
    async def run():
        client = Client()  # a sync client created from async code still works (it blocks)
        client.connect()
        return client.get_thing('x')['id']

    assert asyncio.run(run()) == 'x'
