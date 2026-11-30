"""Blocking client: AsyncRestClient made synchronous with synchronicity.

RestClient has every method of AsyncRestClient with the same arguments. A call
blocks until Hive answers and returns the same value. The async code runs on an
event loop in a background thread that synchronicity owns. Each RestClient has
its own AsyncRestClient and its own HTTP session.

Do not add methods here. Add them to AsyncRestClient, then regenerate the type
stubs of this module (see docs/testing.md).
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
RestClient.__doc__ = """Blocking client for the Hive WebAPI.

    The same constructor, methods, properties and exceptions as AsyncRestClient,
    but every call blocks until Hive answers and returns the value.
    ``with RestClient().connection(...) as client:`` logs in, and logs out when
    the block ends.
    """


def _async_client_of(client: 'RestClient') -> AsyncRestClient:
    """Return the AsyncRestClient behind a RestClient. For tests and dev tooling only.

    Its HTTP session lives on synchronicity's event loop. Do not await its methods
    on another loop.
    """
    return _synchronizer._translate_in(client)


__all__ = ['RestClient']
