"""Top level package for Hexway Hive API wrapper.

This module exposes the synchronous and asynchronous REST clients alongside
Pydantic models used to communicate with the Hive API.
"""

from hexway_hive_api._meta import __version__
from hexway_hive_api.clients.rest_client import RestClient
from hexway_hive_api.clients.async_rest_client import AsyncRestClient
from hexway_hive_api.rest.models.project import Project
from hexway_hive_api.rest.models.issue import Issue


__all__ = [
    '__version__',
    'RestClient',
    'AsyncRestClient',
    'Project',
    'Issue',
    ]
