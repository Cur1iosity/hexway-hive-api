"""Blocking client for the Hive REST API: :class:`AsyncRestClient` made synchronous.

Every method of ``AsyncRestClient`` is available here with the same parameters;
calls block until the answer is there and return the same values (``dict``,
``list``, ``bytes``, ...). The async code runs on one event loop in a background
thread owned by synchronicity; each ``RestClient`` has its own ``AsyncRestClient``
and so its own HTTP session.

Don't add methods here: add them (once) to ``AsyncRestClient``, then regenerate
the type stubs of this module (see docs/testing.md).
"""

import atexit

from synchronicity import Synchronizer

from hexway_hive_api.clients.async_rest_client import AsyncRestClient
from hexway_hive_api.rest.http_client.async_http_client import close_abandoned_sessions

_synchronizer = Synchronizer()
# Synchronizer() registers the atexit hook that stops its event loop; hooks run
# last-registered-first, so this one closes the sessions of clients that were never
# disconnected while that loop still runs (otherwise aiohttp warns at exit).
atexit.register(close_abandoned_sessions)

RestClient = _synchronizer.wrap(AsyncRestClient, name='RestClient', target_module=__name__)
RestClient.__doc__ = """Blocking REST client for Hive: ``AsyncRestClient`` with every method made synchronous.

    Same constructor, methods, properties and exceptions as ``AsyncRestClient``;
    calls block and return the values directly. ``with RestClient().connection(...)``
    connects and disconnects.
    """


def _async_client_of(client: 'RestClient') -> AsyncRestClient:
    """The ``AsyncRestClient`` behind a ``RestClient`` (for tests and dev tooling only).

    Its HTTP session lives on synchronicity's event loop: never await its methods
    on another loop.
    """
    return _synchronizer._translate_in(client)


__all__ = ['RestClient']
