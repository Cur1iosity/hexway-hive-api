"""The public surface of the library: import paths, method parameters, exceptions.

Pinned on 0.3.1 before the sync client moved onto the async core. A change here
is a change of the public API: keep it compatible or announce it.
"""

import importlib
import inspect

import pytest

from hexway_hive_api import AsyncRestClient, RestClient
from hivecontract import recorder

P = inspect.Parameter

# Parameters (without self) of every public method, as (name, kind, default).
_ID = [('project_id', P.POSITIONAL_OR_KEYWORD, P.empty)]
_AUTH = [('server', P.KEYWORD_ONLY, None), ('api_url', P.KEYWORD_ONLY, None),
         ('username', P.KEYWORD_ONLY, None), ('password', P.KEYWORD_ONLY, None)]
METHODS = {
    'connect': _AUTH + [('other', P.VAR_KEYWORD, P.empty)],
    'disconnect': [],
    'connection': [('kwargs', P.VAR_KEYWORD, P.empty)],
    'make_api_url_from': [('server', P.POSITIONAL_OR_KEYWORD, P.empty),
                          ('port', P.POSITIONAL_OR_KEYWORD, None)],
    'get_project': _ID,
    'get_projects': [('params', P.VAR_KEYWORD, P.empty)],
    'get_file': _ID + [('file_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issues': _ID + [('offset', P.POSITIONAL_OR_KEYWORD, 0), ('limit', P.POSITIONAL_OR_KEYWORD, 100)],
    'get_users': [],
    'update_project': _ID + [('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_issue': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                           ('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'archive_project': _ID,
    'activate_project': _ID,
    'get_statuses': [],
    'get_project_pages_metadata': _ID,
    'get_project_page_metadata': _ID + [('node_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
}
PROPERTIES = {'proxies'}
# Methods the sync client did not have in 0.3.1 (it gets them from the async core).
ASYNC_ONLY_IN_0_3_1 = {'get_project_pages_metadata', 'get_project_page_metadata'}

CONSTRUCTOR = _AUTH + [('proxies', P.KEYWORD_ONLY, None), ('other', P.VAR_KEYWORD, P.empty)]

IMPORTS = {
    'hexway_hive_api': ['RestClient', 'AsyncRestClient', 'Project', 'Issue', '__version__'],
    'hexway_hive_api.clients.rest_client': ['RestClient'],
    'hexway_hive_api.clients.async_rest_client': ['AsyncRestClient'],
    'hexway_hive_api.rest': ['ClientState', 'exceptions'],
    'hexway_hive_api.rest.enums': ['ClientState'],
    'hexway_hive_api.rest.exceptions': ['HiveRestError', 'RestConnectionError', 'ClientNotConnected',
                                        'ServerNotFound', 'IncorrectServerUrl',
                                        'HiveApiError', 'ClientError', 'TransportError', 'ProtocolError'],
    'hexway_hive_api.rest.http_client.exceptions': ['ClientError', 'ClientConnectionError', 'SocksProxyError'],
    'hexway_hive_api.rest.models.project': ['Project'],
    'hexway_hive_api.rest.models.issue': ['Issue'],
}


def _params(func):
    return [(p.name, p.kind, p.default) for p in inspect.signature(func).parameters.values()
            if p.name != 'self']


@pytest.mark.parametrize('module, names', sorted(IMPORTS.items()))
def test_import_paths(module, names):
    loaded = importlib.import_module(module)
    missing = [name for name in names if not hasattr(loaded, name)]
    assert not missing, f'{module} no longer exports {missing}'


@pytest.mark.parametrize('cls', [RestClient, AsyncRestClient], ids=lambda c: c.__name__)
def test_public_members(cls):
    expected = set(METHODS) | PROPERTIES
    if cls is RestClient:
        expected -= ASYNC_ONLY_IN_0_3_1
    missing = expected - recorder.public_methods(cls)
    assert not missing, f'{cls.__name__} lost public members: {sorted(missing)}'


@pytest.mark.parametrize('cls', [RestClient, AsyncRestClient], ids=lambda c: c.__name__)
@pytest.mark.parametrize('name', sorted(METHODS))
def test_method_parameters(cls, name):
    if not hasattr(cls, name):
        pytest.skip(f'{cls.__name__} has no {name}')
    assert _params(getattr(cls, name)) == METHODS[name]


@pytest.mark.parametrize('cls', [RestClient, AsyncRestClient], ids=lambda c: c.__name__)
def test_constructor_parameters(cls):
    assert _params(cls.__init__) == CONSTRUCTOR


def test_exception_hierarchy():
    from hexway_hive_api.rest import exceptions
    from hexway_hive_api.rest.http_client import exceptions as http_exceptions

    for name in ('ClientNotConnected', 'ServerNotFound', 'IncorrectServerUrl'):
        assert issubclass(getattr(exceptions, name), exceptions.RestConnectionError)
    assert issubclass(http_exceptions.ClientConnectionError, http_exceptions.ClientError)
    assert issubclass(http_exceptions.SocksProxyError, http_exceptions.ClientConnectionError)
