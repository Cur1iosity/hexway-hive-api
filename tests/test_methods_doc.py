"""docs/methods.md describes every public client method and every covered Hive operation."""

import json
import re
from pathlib import Path

from hexway_hive_api import AsyncRestClient, RestClient
from hivecontract import recorder

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / 'docs' / 'methods.md').read_text(encoding='utf-8')
SECTIONS = set(re.findall(r'^### `([a-z_]+)`$', DOC, re.M))
# Public for technical reasons, not part of the documented API: connect() builds the
# API URL, proxies are set in the constructor.
INTERNAL = {'make_api_url_from', 'proxies'}


def test_every_public_method_has_a_section():
    public = (recorder.public_methods(RestClient) | recorder.public_methods(AsyncRestClient)) - INTERNAL
    assert not public - SECTIONS, f'docs/methods.md: add a "### `name`" section for {sorted(public - SECTIONS)}'
    assert not SECTIONS - public, f'docs/methods.md documents methods that no longer exist: {sorted(SECTIONS - public)}'


def test_async_only_methods_are_marked():
    for name in sorted(recorder.public_methods(AsyncRestClient) - recorder.public_methods(RestClient)):
        row = next(line for line in DOC.splitlines() if line.startswith(f'| [`{name}`]'))
        assert row.rstrip().endswith('| — | ✅ |'), f'{name} is async-only; mark it so in the table'


def test_every_covered_operation_is_in_the_table():
    covered = json.loads((ROOT / 'api_coverage_info' / 'coverage.json').read_text(encoding='utf-8'))
    for item in covered['coveredOperations']:
        method, path = item['operation'].split(' ', 1)
        assert f'{path}`' in DOC and method in DOC, f'docs/methods.md does not mention {item["operation"]}'


def test_operations_left_out_on_purpose_are_listed():
    """Someone looking for a Hive operation the library leaves out finds why and what to use."""
    from hivecontract.sections import NOT_COUNTED

    section = DOC.split('## Not wrapped on purpose', 1)[1]
    rows = [line for line in section.splitlines() if line.startswith('| `')]
    for operation in NOT_COUNTED:
        method, path = operation.split(' ', 1)
        assert any(f'{path}`' in row and method in row.split('|')[1] for row in rows),             f'docs/methods.md: add {operation} to "Not wrapped on purpose"'
