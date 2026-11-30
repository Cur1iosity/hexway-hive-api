"""Old import location of the HTTP errors. They live in ``hexway_hive_api.rest.exceptions``."""

from hexway_hive_api.rest.exceptions import (ClientConnectionError, ClientError, HiveRestError, ProtocolError,
                                             SocksProxyError, TransportError)

__all__ = ['ClientError', 'ClientConnectionError', 'SocksProxyError', 'TransportError', 'ProtocolError',
           'HiveRestError']
