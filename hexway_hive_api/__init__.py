"""Unofficial Python client for the Hexway Hive WebAPI.

RestClient is the blocking client and AsyncRestClient the asyncio one; they have
the same methods. Project and Issue are Pydantic models of Hive's projects and
issues.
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
