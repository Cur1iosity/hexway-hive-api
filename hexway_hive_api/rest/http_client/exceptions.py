"""HTTP errors; they live in :mod:`hexway_hive_api.rest.exceptions` and are re-exported here."""

from hexway_hive_api.rest.exceptions import (ClientConnectionError, ClientError, HiveRestError, ProtocolError,
                                             SocksProxyError, TransportError)

__all__ = ['ClientError', 'ClientConnectionError', 'SocksProxyError', 'TransportError', 'ProtocolError',
           'HiveRestError']
