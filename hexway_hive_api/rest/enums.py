"""Enumerations describing client states and guard checks."""

from enum import Enum


class _StrEnum(str, Enum):
    """``str`` enum whose ``str()`` is its value (backport of ``enum.StrEnum``)."""

    def __str__(self) -> str:
        return self.value


class ClientState(_StrEnum):
    """Enumeration of states."""
    NOT_CONNECTED = 'not_connected'
    CONNECTED = 'connected'
    DISCONNECTED = 'disconnected'


class Guard(_StrEnum):
    """Enumeration of controls."""
    # ClientControl = auto()
    # USER_INPUT = auto()
    SERVER_PROVIDING = 'server_providing'  # Whether server address was provided by the user
    CONNECTION = 'connection'  # Indicates if the client is connected
