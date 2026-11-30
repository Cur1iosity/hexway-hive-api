"""Enums: the connection state of a client, and the unused Guard."""

from enum import Enum


class _StrEnum(str, Enum):
    """``str`` enum whose ``str()`` is its value, like ``enum.StrEnum``."""

    def __str__(self) -> str:
        return self.value


class ClientState(_StrEnum):
    """Connection state of a client."""

    NOT_CONNECTED = 'not_connected'
    CONNECTED = 'connected'
    DISCONNECTED = 'disconnected'


class Guard(_StrEnum):
    """Guard names. The library does not use them."""

    # ClientControl = auto()
    # USER_INPUT = auto()
    SERVER_PROVIDING = 'server_providing'  # Whether server address was provided by the user
    CONNECTION = 'connection'  # Indicates if the client is connected
