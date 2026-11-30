"""Replay real Hive answers (tests/fixtures/hive-<newest>/) to both clients. No server needed.

The fixtures come from `python -m hivecontract snapshot` against a local Hive
seeded with hivecontract/seed_data.py; see docs/testing.md. Set
HIVE_FIXTURES=tests/fixtures/hive-<version> to use another version.
"""

import asyncio
import json
import os
from pathlib import Path

import pytest

from hexway_hive_api import AsyncRestClient, Issue, Project, RestClient
from hivecontract import recorder, schema_check, spec as spec_mod
from hivecontract.__main__ import CONTRACT, CONTRACTS_DIR
from hivecontract.replay import (AsyncReplaySession, Script, SyncReplaySession, load_fixtures,
                                 newest_fixtures_dir, response_body)
from hivecontract.spec import Operation

pytestmark = pytest.mark.snapshot

ROOT = Path(__file__).resolve().parent
FIXTURES_DIR = Path(os.environ['HIVE_FIXTURES']) if os.environ.get('HIVE_FIXTURES') else newest_fixtures_dir(ROOT / 'fixtures')
assert FIXTURES_DIR is not None, 'no tests/fixtures/hive-*; run `python -m hivecontract snapshot`'
FIXTURES = load_fixtures(FIXTURES_DIR)
VERSION = FIXTURES['index']['hiveVersion']
SEED = FIXTURES['index']['seed']
API_URL = 'https://hive.invalid:443/api'
REGENERATE = 'regenerate with `python -m hivecontract snapshot` on a local Hive (see docs/testing.md)'

CASES = [(client, call, case) for client in ('sync', 'async')
         for call, cases in sorted(FIXTURES['calls'].items())
         for case in cases
         if hasattr(RestClient if client == 'sync' else AsyncRestClient, call)]


def _id(param):
    client, call, case = param
    return f'{client}-{call}-{case["case"]}'


def _run_sync(call, case, script):
    client = RestClient()
    client.http_client.session = SyncReplaySession(script)  # shadows the class-level Session
    if call == 'connect':
        return client.connect(server='https://hive.invalid', username='root@ro.ot', password='replay')
    client.api_url = API_URL
    return getattr(client, call)(*case['args'], **case['kwargs'])


async def _run_async(call, case, script):
    client = AsyncRestClient()
    await client.http_client.session.close()
    client.http_client.session = AsyncReplaySession(script)
    if call == 'connect':
        return await client.connect(server='https://hive.invalid', username='root@ro.ot', password='replay')
    client.api_url = API_URL
    return await getattr(client, call)(*case['args'], **case['kwargs'])


@pytest.mark.parametrize('param', CASES, ids=_id)
def test_replay(param):
    """The client sends the recorded requests and returns what Hive answered."""
    client, call, case = param
    script = Script(case['exchanges'], API_URL)
    if client == 'sync':
        result = _run_sync(call, json.loads(json.dumps(case)), script)
    else:
        result = asyncio.run(_run_async(call, json.loads(json.dumps(case)), script))

    assert not script.problems, f'{call}/{case["case"]} ({FIXTURES_DIR.name}):\n  ' + '\n  '.join(script.problems)
    assert script.done, f'{call}/{case["case"]}: only {script.position} of {len(script.exchanges)} requests sent'
    if call not in ('connect', 'disconnect'):
        assert result == response_body(case['exchanges'][-1]['response'])


def test_every_client_call_has_fixtures():
    expected = set(recorder.SCENARIOS) | {'connect', 'disconnect'}
    missing = expected - set(FIXTURES['calls'])
    assert not missing, f'no recorded answers for {sorted(missing)}; add a Case to hivecontract/snapshot.py and {REGENERATE}'


def _cases(call):
    return {case['case']: case for case in FIXTURES['calls'][call]}


def _answer(call, label):
    return response_body(_cases(call)[label]['exchanges'][-1]['response'])


def test_projects_parse_into_the_model():
    for label in ('with-schema-and-data', 'archived'):
        body = _answer('get_project', label)
        project = Project(**dict(body, id=body['projectId']))
        assert project.name.startswith('hc-seed ')
        assert project.group_id == body['group']['id']
    for item in _answer('get_projects', 'all')['items']:
        Project(**dict(item, id=item['projectId']))


def test_project_with_schema_has_typed_data():
    data = _answer('get_project', 'with-schema-and-data')['data']
    assert data['budget'] == 12000 and data['inScope'] is True and data['kickoff'] == '2026-01-12'
    assert data['environment'] == ['production']  # TEXT_SUGGESTED comes back as a list


def test_update_project_merges_data_on_real_hive():
    put = _cases('update_project')['rename-and-merge-data']['exchanges'][-1]
    sent = json.loads(put['request']['form']['data'])
    assert sent['budget'] == 15000 and sent['customer'] == 'Example Corp'
    assert sent['environment'] == 'production'  # unwrapped before writing back
    answer = response_body(put['response'])
    assert answer['projectName'].endswith('(retest)') and answer['data']['budget'] == 15000


def test_issues_parse_into_the_model():
    page = _answer('get_issues', 'three-issues')
    assert page['totalCount'] == 3 and not page['hasNext']
    issues = [Issue(**item) for item in page['items']]
    assert {i.status for i in issues} == {'verified', 'draft', 'fix_confirmed'}
    sqli = next(i for i in issues if i.name == 'SQL injection in login form')
    assert len(sqli.assets) == 2 and len(sqli.files) == 1 and sqli.weakness_type == 'CWE-89'


def test_pagination_answers():
    assert _answer('get_projects', 'page-of-2')['hasNext'] is True
    page = _answer('get_issues', 'page-of-1')
    assert len(page['items']) == 1 and page['hasNext'] is True


def test_file_download_is_bytes():
    assert _answer('get_file', 'issue-evidence').startswith(b'POST /login HTTP/1.1')


def test_spec_deviations_are_up_to_date():
    """Where real answers break the contract. A change here is worth a look in the diff."""
    contract_path = CONTRACTS_DIR / f'hive-{VERSION}' / CONTRACT
    contract = spec_mod.load(contract_path.read_text(encoding='utf-8'))
    found = {}
    for cases in FIXTURES['calls'].values():
        for case in cases:
            for exchange in case['exchanges']:
                request, response = exchange['request'], exchange['response']
                matched = spec_mod.match_path(contract, request['path'])
                if not matched or 'json' not in response:
                    continue
                operation = Operation(matched[0], request['method'])
                schema = schema_check.response_schema(contract, operation, response['status'])
                if schema is None:
                    continue
                key = f'{operation} {response["status"]}'
                for dev in schema_check.deviations(contract, schema, response['json']):
                    if dev not in found.setdefault(key, []):
                        found[key].append(dev)
    found = {k: sorted(v, key=lambda d: (d['at'], d['rule'])) for k, v in sorted(found.items())}
    assert found == FIXTURES['deviations'], f'spec-deviations.json is out of date; {REGENERATE}'
