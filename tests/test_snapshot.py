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
from hexway_hive_api.clients.rest_client import _async_client_of
from hexway_hive_api.rest.exceptions import HiveRestError
from hivecontract.replay import AsyncReplaySession, Script, load_fixtures, newest_fixtures_dir, response_body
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
    client = RestClient()  # through the real blocking facade
    _async_client_of(client).http_client.session = AsyncReplaySession(script)
    if call == 'connect':
        return client.connect(server='https://hive.invalid', username='root@ro.ot', password='replay')
    client.api_url = API_URL
    return getattr(client, call)(*case['args'], **case['kwargs'])


async def _run_async(call, case, script):
    client = AsyncRestClient()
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
    answer = case['exchanges'][-1]['response']

    def run():
        if client == 'sync':
            return _run_sync(call, json.loads(json.dumps(case)), script)
        return asyncio.run(_run_async(call, json.loads(json.dumps(case)), script))

    result = None
    if answer['status'] >= 400:  # a recorded error answer: both clients raise it
        with pytest.raises(HiveRestError) as error:
            run()
        assert error.value.status_code == answer['status'] and error.value.body == response_body(answer)
    else:
        result = run()

    assert not script.problems, f'{call}/{case["case"]} ({FIXTURES_DIR.name}):\n  ' + '\n  '.join(script.problems)
    assert script.done, f'{call}/{case["case"]}: only {script.position} of {len(script.exchanges)} requests sent'
    if call not in ('connect', 'disconnect') and answer['status'] < 400:
        assert result == response_body(answer)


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


def _names(call, label):
    answer = _answer(call, label)
    return sorted(p['projectName'] for p in (answer['items'] if isinstance(answer, dict) else answer))


def test_project_filters_on_real_hive():
    assert _names('get_projects', 'search') == ['hc-seed Web application pentest']
    assert _names('get_projects', 'archived-in-group') == ['hc-seed Archived engagement']
    assert _names('get_projects', 'name-and-custom-data') == ['hc-seed Web application pentest']
    assert _names('get_projects', 'started-since') == ['hc-seed Internal network', 'hc-seed Web application pentest']
    sent = _cases('get_projects')['archived-in-group']['exchanges'][-1]['request']['json']
    red_team = _answer('get_project', 'archived')['group']['id']
    assert sent == {'isArchived': True, 'projectGroupIDs': [red_team]}  # wire keys as given


def test_no_match_is_an_empty_answer():
    assert _answer('get_projects', 'no-match') == {'items': [], 'hasNext': False, 'offset': 0, 'totalCount': 0}
    assert _answer('get_editable_projects', 'no-match') == []


def test_unknown_project_is_404():
    answer = _cases('get_project')['not-found']['exchanges'][-1]['response']
    assert answer['status'] == 404 and answer['json']['detail'] == 'A Project with the specified ID was not found.'


def test_editable_projects_are_a_short_list():
    projects = _answer('get_editable_projects', 'all')
    assert len(projects) == 3  # archived projects included
    assert all(set(p) == {'projectId', 'projectName', 'projectPath'} for p in projects)
    web = next(p for p in projects if p['projectId'] == SEED['projects']['web'])
    assert web['projectPath'] == ['default', 'hc-seed Red Team']
    assert _names('get_editable_projects', 'search') == ['hc-seed Web application pentest']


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
