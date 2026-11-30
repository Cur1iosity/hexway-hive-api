"""The type stubs of the blocking client are generated and up to date.

``RestClient`` is created at runtime by synchronicity, so type checkers and IDEs
read ``hexway_hive_api/clients/rest_client.pyi``. Regenerate it after changing
``AsyncRestClient``::

    python -m synchronicity.type_stubs hexway_hive_api.clients.rest_client

with Python 3.11 (the minimum): the generator writes annotations the way the running
Python prints them (3.14 prints ``str | None`` for ``Optional[str]``), so the
stub is generated, and checked for drift, on 3.11 only.
"""

import sys
from pathlib import Path

import pytest

from synchronicity import overload_tracking
from synchronicity.type_stubs import StubEmitter

import hexway_hive_api
from hexway_hive_api.clients import rest_client

PACKAGE = Path(hexway_hive_api.__file__).parent
STUB = PACKAGE / 'clients' / 'rest_client.pyi'
REGENERATE = 'run `python -m synchronicity.type_stubs hexway_hive_api.clients.rest_client` with Python 3.11 and commit the .pyi'


def _lines(text: str) -> list:
    return text.replace('\r\n', '\n').rstrip('\n').split('\n')


STUB_PYTHON = (3, 11)


@pytest.mark.skipif(sys.version_info[:2] != STUB_PYTHON, reason='the stub is generated with Python 3.11')
def test_stub_is_up_to_date():
    with overload_tracking.patched_overload():
        generated = StubEmitter.from_module(rest_client).get_source()
    assert STUB.is_file(), f'no {STUB.name}; {REGENERATE}'
    assert _lines(STUB.read_text(encoding='utf-8')) == _lines(generated), f'{STUB.name} is out of date; {REGENERATE}'


def test_stub_has_every_public_method():
    stub = STUB.read_text(encoding='utf-8')
    public = {name for name in dir(rest_client.RestClient) if not name.startswith('_')}
    missing = {name for name in public if f'def {name}(' not in stub and f'    {name}: ' not in stub}
    assert not missing, f'{STUB.name} lacks {sorted(missing)}; {REGENERATE}'


def test_package_is_marked_typed():
    assert (PACKAGE / 'py.typed').is_file()
