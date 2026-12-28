"""Replay live Hive answers and the synthetic license cases to both clients.

The fixtures come from `python -m hivecontract snapshot` against a local Hive
seeded with hivecontract/seed_data.py; see docs/testing.md. Set
HIVE_FIXTURES=tests/fixtures/hive-<version> to use another version.
"""

import asyncio
import base64
import csv
import hashlib
import io
import inspect
import json
import os
from pathlib import Path
from zipfile import ZipFile

import pytest

from hexway_hive_api import AsyncRestClient, Issue, Project, RestClient
from hivecontract import recorder, schema_check, seed_data, spec as spec_mod
from hivecontract.__main__ import CONTRACT, CONTRACTS_DIR
from hivecontract.normalize import Normalizer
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

# The two license mutations use synthetic replay so the stand keeps its installed license.
OFFLINE_CALLS = {
    'upload_license': [{
        'case': 'synthetic-license-upload',
        'args': ['fixture.license', {'$bytes': 'Zml4dHVyZQ=='}],
        'kwargs': {},
        'exchanges': [{
            'request': {'method': 'POST', 'path': '/license/', 'form': {
                'license': {'filename': 'fixture.license', 'contentType': 'application/octet-stream',
                            'base64': 'Zml4dHVyZQ=='},
            }},
            'response': {'status': 200, 'contentType': 'text/plain', 'text': 'OK'},
        }],
    }],
    'delete_license': [{
        'case': 'synthetic-license-deletion',
        'args': [],
        'kwargs': {},
        'exchanges': [{
            'request': {'method': 'DELETE', 'path': '/license/'},
            'response': {'status': 200, 'contentType': 'text/plain', 'text': 'OK'},
        }],
    }],
}
REPLAY_CALLS = FIXTURES['calls'] | OFFLINE_CALLS
CASES = [(client, call, case) for client in ('sync', 'async')
         for call, cases in sorted(REPLAY_CALLS.items())
         for case in cases
         if hasattr(RestClient if client == 'sync' else AsyncRestClient, call)]


def _id(param):
    client, call, case = param
    return f'{client}-{call}-{case["case"]}'


def _case_args(case):
    return [base64.b64decode(arg['$bytes']) if isinstance(arg, dict) and arg.keys() == {'$bytes'} else arg
            for arg in case['args']]


def _run_sync(call, case, script):
    client = RestClient()  # through the real blocking facade
    _async_client_of(client).http_client.session = AsyncReplaySession(script)
    if call == 'connect':
        return client.connect(server='https://hive.invalid', username='root@ro.ot', password='replay')
    client.api_url = API_URL
    return getattr(client, call)(*_case_args(case), **case['kwargs'])


async def _run_async(call, case, script):
    client = AsyncRestClient()
    client.http_client.session = AsyncReplaySession(script)
    if call == 'connect':
        return await client.connect(server='https://hive.invalid', username='root@ro.ot', password='replay')
    client.api_url = API_URL
    return await getattr(client, call)(*_case_args(case), **case['kwargs'])


def _returns_nothing(call):
    """Methods annotated ``-> None`` drop Hive's answer (e.g. a plain ``OK``)."""
    return inspect.signature(getattr(AsyncRestClient, call)).return_annotation in (None, 'None')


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
        expected_error = answer.get('json', answer.get('text') or None)
        assert error.value.status_code == answer['status'] and error.value.body == expected_error
    else:
        result = run()

    assert not script.problems, f'{call}/{case["case"]} ({FIXTURES_DIR.name}):\n  ' + '\n  '.join(script.problems)
    assert script.done, f'{call}/{case["case"]}: only {script.position} of {len(script.exchanges)} requests sent'
    if _returns_nothing(call):
        assert result is None
    elif call not in ('connect', 'disconnect') and answer['status'] < 400:
        expected = response_body(answer)
        assert result == (expected[0] if call == 'create_issue' else expected)  # create_issue: one of a list


def test_every_client_call_has_fixtures():
    expected = set(recorder.SCENARIOS) | {'connect', 'disconnect'}
    missing = expected - set(REPLAY_CALLS)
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
    assert _answer('get_users', 'unconfirmed') == []


@pytest.mark.parametrize('call, label, detail', [
    ('get_project', 'not-found', 'A Project with the specified ID was not found.'),
    ('get_user', 'not-found', 'A User with the specified ID was not found.'),
    ('get_group', 'not-found', 'No project group with such id found'),
    ('get_project_template', 'not-found', "ProjectTemplate with '{id}' was not found."),
    ('delete_project', 'not-found', 'A Project with the specified ID was not found.'),
    ('get_issues', 'unknown-project', 'A Project with the specified ID was not found.'),
    ('get_issue_uuids', 'unknown-project', 'No project with such id found'),
    ('get_issue_ids', 'unknown-project', 'No project with such id found'),
    ('get_issue_schema', 'not-found', 'No customization with such id found'),
    ('delete_issue_schema', 'not-found', 'No customization with such id found'),
    ('create_issues', 'unknown-project', 'No project with such id found'),
    ('get_group_users', 'not-found', 'No project group with such id found'),
    ('update_group', 'not-found', 'No project group with such id found'),
    ('delete_group', 'not-found', 'No project group with such id found'),
    ('get_project_users', 'unknown-project', 'A Project with the specified ID was not found.'),
    ('update_user', 'not-found', 'No user with such id found'),
    ('delete_user', 'not-found', 'No user with such id found'),
    ('confirm_user', 'not-found', 'A User with the specified ID was not found.'),
    ('get_user_projects', 'not-found', "UserDB with '{id}' was not found."),
])
def test_unknown_id_is_404(call, label, detail):
    case = _cases(call)[label]
    answer = case['exchanges'][-1]['response']
    assert answer['status'] == 404 and answer['json']['detail'] == detail.format(id=case['args'][0])


def test_project_templates_on_real_hive():
    page = _answer('get_project_templates', 'all')
    assert {t['name']: t['isDefault'] for t in page['items']} == {'Default template': True,
                                                                 'hc-seed Pentest template': False}
    assert [t['name'] for t in _answer('get_project_templates', 'search')['items']] == ['hc-seed Pentest template']
    assert _answer('get_project_templates', 'page-of-1')['hasNext'] is True
    assert _answer('get_project_templates', 'no-match')['items'] == []
    template = _answer('get_project_template', 'with-schema')
    assert template['id'] == SEED['template']
    assert {k: v for k, v in template.items() if k in page['items'][0]} in page['items']  # list item = detail subset
    schema = template['projectSchema']
    assert schema['fieldsOrder'] == ['customer', 'budget', 'inScope', 'kickoff', 'environment', 'notes']
    project_schema = _answer('get_project', 'with-schema-and-data')['projectSchema']
    assert project_schema['id'] == schema['id']  # created from the template, which was not edited since


def test_project_fields_are_the_template_fields():
    fields = {f['name']: f for f in _answer('get_project_fields', 'seed-template')}
    schema = _answer('get_project_template', 'with-schema')['projectSchema']
    assert set(fields) == {f['name'] for f in schema['additionalFieldsSettings']}
    assert fields['environment']['allowedValues'] == [{'value': 'production'}, {'value': 'staging'}]


def _issue_names(call, label):
    return [i['name'] for i in _answer(call, label)['items']]


def test_issue_filters_on_real_hive():
    assert _issue_names('get_issues', 'by-status') == ['Reflected XSS in search', 'SQL injection in login form']
    assert _issue_names('get_issues', 'find-and-order') == ['Reflected XSS in search', 'SQL injection in login form']
    assert len(_issue_names('get_issues', 'by-asset-ip')) == 2
    assert _answer('get_issues', 'no-match')['items'] == [] and _answer('get_issues', 'no-match')['totalCount'] == 0
    request = _cases('get_issues')['find-and-order']['exchanges'][-1]['request']
    assert request['query']['order'] == ['status', 'name'] and request['json'] == {'findFilter': 'cwe'}  # query vs body


def test_issue_by_uuid_not_by_graph_id():
    by_uuid = _answer('get_issue', 'by-uuid')
    assert by_uuid['uuid'] == SEED['issues']['sqli']['uuid'] and by_uuid['id'] == SEED['issues']['sqli']['id']
    assert 'checkmarks' in by_uuid  # the detail has the checkmarks, the list only their count
    refused = _cases('get_issue')['by-graph-id']['exchanges'][-1]['response']
    assert refused['status'] == 404 and refused['json']['detail'] == 'A issue with the specified ID was not found.'


def test_issue_uuids_are_those_of_the_issues():
    uuids = _answer('get_issue_uuids', 'three-issues')
    assert sorted(uuids) == sorted(i['uuid'] for i in _answer('get_issues', 'three-issues')['items'])
    assert _answer('get_issue_uuids', 'no-issues') == []


def test_issue_ids_are_those_of_the_issues():
    ids = _answer('get_issue_ids', 'three-issues')
    assert sorted(ids) == sorted(i['id'] for i in _answer('get_issues', 'three-issues')['items'])
    assert _answer('get_issue_ids', 'no-issues') == []


def test_graph_fixture_relationships_reference_normalized_nodes():
    graph = _answer('get_graph_node_neighbors', 'host-with-neighbors')
    node_ids = {node['id'] for node in graph['nodes']}
    assert graph['relationships']
    assert all({rel['start'], rel['end']} <= node_ids for rel in graph['relationships'])


def test_graph_node_lookup_by_uuid_matches_lookup_by_id():
    assert _answer('get_graph_node_by_uuid', 'issue') == _answer('get_project_page_metadata', 'issue-node')


def test_graph_node_counts_keep_the_ip_node_id():
    hosts = _answer('get_graph_hosts', 'ip-and-hostname')['items']
    ip = next(host for host in hosts if host['ip'])
    assert _answer('get_graph_node_counts', 'ips-with-node-ids') == [
        {'label': ip['ip'], 'count': 1, 'id': ip['id']},
    ]
    assert _answer('get_graph_node_counts', 'ports') == [{'label': 443, 'count': 1}]
    assert _answer('get_graph_node_counts', 'no-closed-ports') == []


def test_project_template_patch_keeps_the_other_fields_and_delete_removes_it():
    created = _answer('create_project_template', 'draft')
    updated = _answer('update_project_template', 'edit-description')
    assert updated == dict(created, description='Updated description')
    assert _answer('get_project_template', 'updated-draft') == updated
    assert _cases('get_project_template')['deleted-draft']['exchanges'][-1]['response']['status'] == 404


def test_project_snapshot_detail_and_comparisons_use_the_saved_states():
    assert _answer('get_project_snapshots', 'empty') == []
    listed = _answer('get_project_snapshots', 'saved-snapshots')
    baseline = _answer('get_project_snapshot', 'baseline')
    metadata = next(snapshot for snapshot in listed if snapshot['id'] == baseline['id'])
    assert {key: value for key, value in baseline.items() if key != 'snapshotData'} == metadata
    ips = baseline['snapshotData']['ips']
    assert ips and all(key == f'{node["ip"]}_{node["id"]}' for key, node in ips.items())

    saved = _answer('compare_project_snapshots', 'saved-states')
    assert saved == _answer('compare_project_snapshots', 'current-graph')
    changes = {row['ip']: row['compareState'] for row in saved['ips']}
    assert changes == {'192.168.56.20': 'unchanged', seed_data.SNAPSHOT_ADDED_IP: 'added'}


def test_project_snapshot_lifecycle_restores_the_graph_and_preserves_other_snapshots():
    baseline = _answer('create_project_snapshot', 'baseline')
    updated = _answer('update_project_snapshot', 'edit-description')
    assert updated == dict(baseline, description='Reviewed baseline')
    assert _answer('restore_project_snapshot', 'baseline')['taskId']
    assert _answer('compare_project_snapshots', 'after-restore')['compareState'] == 'unchanged'
    assert _answer('delete_project_snapshot', 'retest') == _answer('create_project_snapshot', 'retest')
    assert _answer('get_project_snapshots', 'after-delete') == [updated]


def test_server_metadata_reports_supported_protocols_and_readiness():
    assert _answer('ping', 'server') == 'pong'
    assert _answer('get_server_health', 'server')['graphStorageReady'] is True
    assert 'tcp' in _answer('get_transport_protocols', 'server')
    assert _answer('calculate_cvss', 'v3.1')['cvssScore'] == 5.3


def test_asset_update_replaces_omitted_fields():
    created = _answer('create_issue_assets', 'stored-hostname')[0]
    assert _answer('get_issue_asset', 'stored-hostname') == created
    updated = _answer('update_issue_asset', 'replace-fields')
    assert updated['uuid'] == created['uuid'] and updated['path'] == '/index' and updated['hostname'] is None
    assert _answer('delete_issue_asset', 'stored-hostname') == updated


def test_component_file_keeps_its_id_and_bytes_when_linked():
    uploaded = _answer('upload_component_file', 'binary')
    linked = _answer('link_component_file_to_value', 'attach')
    assert linked['id'] == uploaded['id'] and linked['componentSettingsValueId']
    assert _answer('get_component_file', 'binary') == seed_data.RAW_FILE


def test_moved_issue_keeps_its_uuid_and_leaves_the_origin():
    assert _answer('check_issue_move', 'compatible-projects') == ['Create the issue schema']
    assert _answer('move_issues', 'one-issue')['taskId']
    assert _answer('get_issue', 'moved-issue')['uuid'] == _answer('create_issue', 'for-project-move')[0]['uuid']
    assert _cases('get_issue')['moved-from-project']['exchanges'][-1]['response']['status'] == 404


def test_graph_checklist_link_tracks_completion_until_unlinked():
    updated = _answer('update_checklist_node_link', 'complete')
    link, = updated['connectedIps']
    assert link['connectionDone'] == 'done' and link['connectionResolution'] == 'Reviewed'
    assert _answer('unlink_checklist_node', 'host')['connectedIps'] == []


def test_graph_inventory_is_imported_and_cleared_on_the_seed_project():
    hosts = _answer('get_graph_hosts', 'imported-inventory')['items']
    assert {host['ip'] for host in hosts} == {'192.0.2.71', '192.0.2.72', '192.0.2.73', '192.0.2.74'}
    assert _answer('get_graph_hosts', 'after-clear')['items'] == []
    assert _answer('update_graph_node', 'edit-note')['text'] == 'Reviewed note'
    assert _answer('get_file_by_id', 'file-node-by-uuid') == seed_data.GRAPH_FILE


def test_credential_import_preview_keeps_the_stored_records():
    assert _answer('get_graph_credentials', 'empty') == []
    created, = _answer('create_graph_credentials', 'stored-artifact')
    preview, = _answer('parse_graph_credentials', 'preview')
    listed, = _answer('get_graph_credentials', 'after-preview')
    assert listed['uuid'] == created['uuid']
    assert listed['value'] == created['value'] == seed_data.GRAPH_CREDENTIAL['value']
    assert preview['login'] == 'draft-account' and preview['value'] == 'fixture-placeholder'


def test_new_graph_id_is_stable_when_hive_recycles_an_old_integer():
    def import_ids(datasource_id):
        norm = Normalizer()
        norm.int_id(21)
        norm.new_int_id(datasource_id)
        norm.new_int_id(23)
        return [norm.int_id(value) for value in (datasource_id, 23, 24)]

    assert import_ids(21) == import_ids(22) == [1002, 1003, 1004]


def test_issues_of_all_projects():
    page = _answer('get_all_issues', 'all')
    assert [i['name'] for i in page['items']] == ['Outdated TLS configuration', 'Reflected XSS in search',
                                                  'SMB signing not required', 'SQL injection in login form']
    assert page['totalProjects'] == 2 and all('project' in i for i in page['items'])
    assert _issue_names('get_all_issues', 'by-status') == ['SQL injection in login form']
    assert _answer('get_all_issues', 'page-of-2')['hasNext'] is True


def test_issue_schema_fields_reach_the_issues():
    schema = _answer('get_issue_schema', 'seed')
    assert [f['name'] for f in schema['additionalFieldsSettings']][-2:] == ['environment', 'effort']
    assert schema['order'][-2:] == ['environment', 'effort'] and schema['isDefault'] is False
    linked = _answer('get_project_issue_schema', 'seed-schema')
    assert linked['id'] == SEED['issueSchema'] and linked['name'] == 'hc-seed Pentest issues'
    assert _answer('get_project_issue_schema', 'default')['isDefault'] is True
    issues = {i['uuid']: i for i in _answer('get_issues', 'three-issues')['items']}
    sqli = issues[SEED['issues']['sqli']['uuid']]['additionalFields']
    assert sqli['environment'] == 'production' and sqli['effort'] == 6
    assert all(set(i['additionalFields']) >= {'environment', 'effort'} for i in issues.values())  # null when not set
    assert 'effort' not in _answer('get_issues', 'project-without-schema')['items'][0]['additionalFields']
    fields = {f['name']: f for f in _answer('get_issue_fields', 'all-schemas')}
    assert fields['effort']['type'] == 'INTEGER' and 'generalDescription' in fields
    assert sorted(s['isDefault'] for s in _answer('get_issue_schemas', 'default-and-seed')) == [False, True]
    assert [s['name'] for s in _answer('get_project_statuses', 'defaults')] == [
        s['name'] for s in _answer('get_statuses', 'defaults')]


def test_issue_schema_management_on_real_hive():
    refused = _cases('set_project_issue_schema')['project-with-issues']['exchanges'][-1]['response']
    assert refused['status'] == 403 and 'issues already exist' in refused['json']['detail']
    assert _answer('set_project_issue_schema', 'project-without-issues')['id'] == SEED['issueSchema']
    put = _cases('update_issue_schema')['rename']['exchanges'][-1]
    assert put['request']['method'] == 'PUT' and not {'id', 'userId', 'timestamp', 'isDefault'} & set(put['request']['json'])
    assert put['request']['json']['additionalFieldsSettings'][-1]['name'] == 'effort'  # the rest sent as read
    assert response_body(put['response'])['description'] == 'Changed by the snapshot'
    created = _answer('create_issue_schema', 'minimal')
    assert len(created['predefinedFieldsSettings']) == 16  # Hive fills in the default predefined fields
    assert _answer('delete_issue_schema', 'seed')['id'] == SEED['issueSchema']


def test_project_lifecycle_on_real_hive():
    created = _answer('create_project', 'from-template-with-data')
    assert created['projectName'] == 'hc-seed Created project' and created['projectScope'] == '10.0.0.0/24'
    assert created['data'] == {'customer': 'Example Corp', 'budget': 5000}
    assert 'projectTemplateID' not in created  # Hive does not return it
    sent = _cases('create_project')['from-template-with-data']['exchanges'][-1]['request']['form']
    assert sent['projectName'] == 'hc-seed Created project' and 'name' not in sent  # model names mapped
    refused = _cases('create_project')['data-without-template']['exchanges'][-1]['response']
    assert refused['status'] == 400 and refused['json']['detail'] == 'Not allowed data without ProjectSchema'

    assert _answer('delete_project', 'archived')['projectName'] == 'hc-seed Archived engagement'

    moved = _cases('move_projects')['internal-to-red']['exchanges'][-1]
    assert moved['request']['json'] == {'idList': [SEED['projects']['internal']], 'groupID': SEED['groups']['red']}
    assert moved['response']['status'] == 200
    unknown = _cases('move_projects')['unknown-project']['exchanges'][-1]['response']
    assert unknown['status'] == 400 and unknown['json']['detail'].startswith('Not all projects are found')


def test_update_project_keeps_what_it_does_not_send():
    """PUT keeps the fields it does not get (scope here), but replaces data: update_project merges it."""
    put = _cases('update_project')['set-scope']['exchanges'][-1]
    assert put['request']['form']['projectScope'] == 'app.example.com'
    answer = response_body(put['response'])
    assert answer['projectScope'] == 'app.example.com' and answer['data']['budget'] == 15000


def test_user_filters_on_real_hive():
    assert [u['userName'] for u in _answer('get_users', 'all')] == ['hc-seed Analyst', 'root@ro.ot']
    assert [u['userName'] for u in _answer('get_users', 'search')] == ['hc-seed Analyst']
    assert [u['userLogin'] for u in _answer('get_users', 'admins')] == ['root@ro.ot']
    assert _cases('get_users')['unconfirmed']['exchanges'][-1]['request']['query'] == {'confirmed': ['false']}


def test_user_by_id_and_me():
    analyst = _answer('get_user', 'seed-user')
    assert analyst['userId'] == SEED['users']['analyst'] and analyst['role'] == 'EDITOR'
    assert analyst['userIsAdmin'] is False and analyst['lastLoginDate'] is None  # never logged in
    me = _answer('get_me', 'root')
    assert me['userLogin'] == 'root@ro.ot' and me['userIsAdmin'] is True and me['permissions'] == ['ALL']


def test_permissions_are_recorded_sorted():
    # Hive keeps them as a set: their order changes when it restarts.
    permissions = _answer('get_user', 'seed-user')['permissions']
    assert len(permissions) > 1 and permissions == sorted(permissions)


def test_project_users_are_recorded_sorted():
    # Hive keeps them as a set: `update_project_user` answers in another order now and then.
    users = _answer('update_project_user', 'to-owner')['projectUsers']
    assert len(users) > 1 and users == sorted(users, key=lambda user: user['userEmail'])


def test_graph_snapshot_filesize_is_normalized():
    # The size of the snapshot file follows the graph ids of the stand, so it is a placeholder.
    record = {'checksum': 'sha256:' + 'a' * 64, 'filesize': 234.0, 'id': 'uuid'}
    placeholder = {'checksum': 'sha256:' + '0' * 63 + '1', 'filesize': 0.0, 'id': 'uuid'}
    assert Normalizer().graph_snapshot(record) == placeholder


def test_saved_request_id_is_not_shared_with_a_recycled_graph_id():
    # Hive hands the graph id of a deleted request to the next new node: each gets its own number.
    norm = Normalizer()
    assert norm.value({'id': '7'}) == {'id': '1001'}
    node = norm.value({'id': 7, 'uuid': '00000000-0000-4000-8000-0000000000cd'})
    assert node['id'] == 1002 and norm.value({'id': '7'}) == {'id': '1001'}


def test_recording_day_is_normalized():
    norm = Normalizer()
    norm.today = '2026-12-28'
    answer = norm.value({'projectStartDate': '2026-01-12', 'projectUpdateDate': '2026-12-28T10:11:12.000Z',
                         'date': '2026-12-28', 'filename': 'pentest_2026-12-28_issues.zip'})
    assert answer == {'projectStartDate': '2026-01-12', 'projectUpdateDate': '2026-01-01T00:00:00.000Z',
                      'date': '2026-01-01', 'filename': 'pentest_2026-01-01_issues.zip'}


def test_group_tree_and_detail():
    root = _answer('get_groups', 'tree')
    assert root['name'] == 'default' and root['parentId'] is None
    children = {g['name']: g for g in root['children']}
    assert set(children) == {'hc-seed Red Team', 'hc-seed Blue Team', 'hc-seed Spare Team'}
    red = _answer('get_group', 'with-member')
    assert red['id'] == SEED['groups']['red'] == children['hc-seed Red Team']['id']
    assert red['parentId'] == root['id']
    members = {u['userId']: u['permissionType'] for u in red['users']}
    assert members[SEED['users']['analyst']] == 'READONLY'


def _error(call, label):
    return _cases(call)[label]['exchanges'][-1]['response']


def _members(users):
    return {u['userId']: u['permissionType'] for u in users}


def test_create_issues_on_real_hive():
    created = _answer('create_issues', 'two-with-fields')
    assert [i['name'] for i in created] == ['Open redirect in logout', 'Missing security headers']  # order kept
    assert all(i['status'] == 'draft' and i['issueSourceType'] == 'Manual' for i in created)
    fields = created[0]['additionalFields']
    assert (fields['generalDescription'], fields['environment'], fields['effort']) == ('Redirects to any URL', 'staging', 1)
    assert _answer('create_issues', 'source-type')[0]['issueSourceType'] == 'Nessus'
    assert 'effort' not in _answer('create_issue', 'field-not-in-schema')[0]['additionalFields']  # not in its schema
    assert _error('create_issues', 'missing-name')['status'] == 500  # 400 on Hive 2026.11.1, which still required `name`


def test_update_issue_changes_only_what_it_sends():
    renamed = _answer('update_issue', 'rename-and-rescore')
    described = _answer('update_issue', 'status-and-description')
    assert described['status'] == 'ready' and described['name'] == renamed['name']
    description = described['additionalFields']['generalDescription']  # a top-level key, stored here
    assert description.startswith('The login form')
    fields = _answer('update_issue', 'one-custom-field')['additionalFields']
    assert (fields['effort'], fields['environment'], fields['generalDescription']) == (8, 'production', description)
    assert [c['newValue'] for c in _answer('get_issue_status_changes', 'after-status-change')] == ['ready', 'verified']
    assert [c['newValue'] for c in _answer('get_issue_status_changes', 'created-verified')] == ['verified']
    assert _answer('get_issue_status_changes', 'unknown-issue') == []


def test_bulk_issue_update_is_not_atomic():
    first, second = _answer('update_issues', 'two-issues')
    assert first['status'] == 'verified' and second['criticalityScore'] == 2
    assert _error('update_issues', 'stops-at-unknown-uuid')['status'] == 404
    assert _answer('get_issue', 'after-failed-bulk-update')['name'] == 'Reflected XSS in search (bulk)'


def test_issue_deletes_by_uuid_and_by_graph_id():
    assert _answer('delete_issue', 'by-uuid')['uuid'] == SEED['issues']['tls']['uuid']
    assert _error('delete_issue', 'by-graph-id')['status'] == 404
    mass = _cases('delete_issues')['by-graph-id']['exchanges'][-1]
    assert mass['request']['json'] == {'idList': [SEED['issues']['xss']['id']]} and mass['response']['status'] == 204
    assert _error('delete_issues', 'uuid-instead-of-id')['status'] == 400
    left = [i['name'] for i in _answer('get_issues', 'after-deletes')['items']]
    assert 'Outdated TLS configuration' not in left and not any(n.startswith('Reflected XSS') for n in left)
    other = [i['name'] for i in _answer('get_issues', 'other-project-kept')['items']]
    assert 'SMB signing not required' in other  # its id was skipped by the web project's mass delete


def test_group_lifecycle_on_real_hive():
    sub = _answer('create_group', 'subgroup')
    assert sub['parentId'] == SEED['groups']['red'] and sub['slug'] == 'hc-seed-red-team-web'
    assert _members(sub['users']) == {SEED['me']: 'OWNER'}
    assert _error('create_group', 'unknown-parent')['status'] == 500
    renamed = _answer('update_group', 'rename-and-describe')
    assert renamed['name'] == 'hc-seed Blue Team (internal)' and renamed['slug'] == 'hc-seed-blue-team'
    assert _answer('update_group', 'move')['parentId'] == SEED['groups']['blue']
    assert _answer('delete_group', 'empty')['id'] == SEED['groups']['spare']
    refused = _error('delete_group', 'with-projects')
    assert refused['status'] == 403 and 'existing projects or child groups' in refused['json']['detail']


def test_group_members_on_real_hive():
    analyst, me = SEED['users']['analyst'], SEED['me']
    assert _members(_answer('get_group_users', 'with-member')) == {analyst: 'READONLY', me: 'OWNER'}
    sent = _cases('add_group_users')['edit-becomes-readonly']['exchanges'][-1]['request']['json']
    added = _answer('add_group_users', 'edit-becomes-readonly')
    assert sent[0]['permissionType'] == 'EDIT' and _members(added['users'])[analyst] == 'READONLY'
    assert _members(_answer('update_group_user', 'to-edit')['users'])[analyst] == 'EDIT'
    assert analyst not in _members(_answer('remove_group_user', 'member')['users'])
    for call in ('update_group_user', 'remove_group_user'):
        error = _error(call, 'not-a-member')
        assert error['status'] == 404 and error['json']['detail'] == 'No relationship between group and user found'


def test_project_members_are_separate_from_group_members():
    analyst, me = SEED['users']['analyst'], SEED['me']
    # The analyst is a member of the web project's group, not of the project.
    assert _members(_answer('get_project_users', 'group-member-not-listed')) == {me: 'OWNER'}
    group_only = _error('remove_project_user', 'group-member-only')
    assert group_only['status'] == 404 and group_only['json']['detail'].startswith('No relationship between project')
    assert _answer('add_project_users', 'analyst-edit')['projectId'] == SEED['projects']['internal']
    assert _members(_answer('get_project_users', 'with-added-member')) == {analyst: 'EDIT', me: 'OWNER'}
    assert _answer('update_project_user', 'to-owner')['projectId'] == SEED['projects']['internal']
    assert _answer('remove_project_user', 'member')['projectId'] == SEED['projects']['internal']
    assert _error('add_project_users', 'bad-permission')['status'] == 400
    assert _error('remove_project_user', 'last-owner')['status'] == 409


def _projects_in(node):
    for child in node['children']:
        yield from ([child] if 'projectId' in child else _projects_in(child))


def test_permissions_of_a_user_in_projects():
    analyst, me, projects = SEED['users']['analyst'], SEED['me'], SEED['projects']
    sent = _cases('add_user_to_projects')['analyst-to-two']['exchanges'][-1]['request']['json']
    assert sent == {'projects': [projects['web'], projects['internal']], 'permissionType': 'EDIT'}
    assert {p['projectId'] for p in _answer('add_user_to_projects', 'analyst-to-two')} == {projects['web'], projects['internal']}
    assert _error('add_user_to_projects', 'unknown-project')['status'] == 404
    levels = {p['projectId']: p['userTeamLevel'] for p in _projects_in(_answer('get_user_projects', 'member-of-two'))}
    # OWNER after the second call: a member gets the new permission
    assert levels.pop(projects['web']) == 'OWNER' and levels.pop(projects['internal']) == 'EDIT'
    assert levels and set(levels.values()) == {None}  # the other projects: not a member
    assert [p['projectId'] for p in _answer('remove_user_from_projects', 'from-internal')] == [projects['internal']]
    assert _answer('remove_user_from_projects', 'not-a-member') == []
    sent = _cases('add_users_to_projects')['two-users']['exchanges'][-1]['request']['json']
    assert sent == {'users': [analyst, me], 'projects': [projects['internal']], 'permissionType': 'OWNER'}
    assert _error('add_users_to_projects', 'unknown-user')['status'] == 404
    # unlike remove_project_user (409), the last owner goes too
    assert _answer('remove_user_from_projects', 'last-owner')[0]['projectId'] == projects['web']
    assert _answer('get_project_users', 'no-members-left') == []


def test_user_management_on_real_hive():
    created = _answer('create_user', 'without-role')
    assert created['role'] == 'EDITOR' and created['userIsConfirmed'] and created['userLogin'] == 'hc-seed.contractor'
    sent = _cases('create_user')['without-role']['exchanges'][-1]['request']['json']
    assert sent['userPassword'] == '<redacted>'  # never stored in the fixtures
    limit = _error('create_user', 'edition-limit')
    assert limit['status'] == 500 and limit['json']['detail'].startswith('LimitExceededError')
    assert _error('create_user', 'bad-email')['status'] == 400
    changed = _answer('update_user', 'rename-and-role')
    assert (changed['userName'], changed['role'], changed['additionalInfo']) == (
        'hc-seed Contractor (read only)', 'READONLY', 'External contractor')
    assert changed['userId'] == created['userId'] and changed['userEmail'] == created['userEmail']
    assert _error('update_user', 'unknown-field')['json']['detail'] == "{'login': ['Unknown field.']}"
    assert _error('update_user', 'email-taken')['status'] == 400
    assert _answer('confirm_user', 'revoke')['userIsConfirmed'] is False
    assert _answer('confirm_user', 'confirm')['userIsConfirmed'] is True
    assert [u['userId'] for u in _answer('block_users', 'one')] == [created['userId']]
    assert _answer('get_user', 'blocked')['userIsConfirmed'] is False  # blocking clears the confirmation
    assert _error('block_users', 'already-blocked')['status'] == 400
    assert _answer('unblock_users', 'one')[0]['userIsConfirmed'] is True
    assert _error('unblock_users', 'already-active')['status'] == 400
    assert _error('block_users', 'unknown-user')['status'] == 404
    assert _answer('delete_user', 'created')['userId'] == created['userId']


def test_saved_filters_on_real_hive():
    assert _answer('get_saved_filters', 'none-yet') == {'libraryFilters': [], 'userFilters': []}
    user = _answer('create_saved_filter', 'user')
    assert list(user) == ['userFilter'] and user['userFilter']['filterText'] == 'ip == "10.20.0.10"'
    both = _answer('create_saved_filter', 'library-and-project')
    assert sorted(both) == ['libraryFilter', 'projectFilter']
    assert both['libraryFilter']['filterUuid'] != both['projectFilter']['filterUuid']  # one filter per kind
    assert _answer('create_saved_filter', 'no-kind') == {}
    assert _error('create_saved_filter', 'project-without-id')['status'] == 400
    assert _error('create_saved_filter', 'unknown-project')['status'] == 404
    assert _error('create_saved_filter', 'without-name')['status'] == 400

    # Without a project the library asks for no project filters (Hive needs a project for them).
    sent = _cases('get_saved_filters')['library-and-user']['exchanges'][-1]['request']
    assert sent['query'] == {'project': ['false']}
    listed = _answer('get_saved_filters', 'library-and-user')
    assert listed == {'libraryFilters': [both['libraryFilter']], 'userFilters': [user['userFilter']]}
    assert _answer('get_saved_filters', 'with-project')['projectFilters'] == [both['projectFilter']]
    assert _answer('get_saved_filters', 'project-only') == {'projectFilters': [both['projectFilter']]}
    assert _answer('get_saved_filters', 'other-project') == {'projectFilters': []}
    assert _error('get_saved_filters', 'project-kind-without-project')['status'] == 400

    assert _answer('get_saved_filter', 'user') == user['userFilter']
    assert _answer('get_saved_filter', 'project') == both['projectFilter']
    assert _error('get_saved_filter', 'not-found')['json']['detail'] == 'A filter with the specified ID was not found.'
    assert _answer('update_saved_filter', 'rename') == dict(user['userFilter'], filterName='hc-seed Web')
    assert _answer('update_saved_filter', 'text')['filterText'] == 'port == 443 or port == 8443'
    assert _answer('update_saved_filter', 'unknown-key') == both['projectFilter']  # ignored
    assert _error('update_saved_filter', 'not-found')['status'] == 404
    assert _error('delete_saved_filter', 'not-found')['status'] == 404
    assert _answer('get_saved_filters', 'after-deletes') == {'libraryFilters': [], 'userFilters': [],
                                                             'projectFilters': []}


def test_issue_statuses_on_real_hive():
    names = [s['name'] for s in _answer('get_statuses', 'defaults')]
    created = _answer('create_status', 'custom')
    assert created['name'] == 'hc_seed_waiting_vendor' and created['author'] == 'root@ro.ot'
    assert created['system'] is False
    assert [s['name'] for s in _answer('get_statuses', 'with-custom')] == names + ['hc_seed_waiting_vendor']
    # A project keeps the copy of the global statuses it got when it was created.
    assert [s['name'] for s in _answer('get_project_statuses', 'project-created-before')] == names
    assert _error('create_status', 'name-taken')['status'] == 403
    assert _error('create_status', 'bad-values')['status'] == 400
    assert _error('create_status', 'without-name')['json']['detail'] == "'name' is a required property"
    changed = _answer('update_status', 'rename-and-move')
    assert (changed['displayName'], changed['listOrder']) == ('Waiting for the vendor', 7)
    assert _answer('update_status', 'system')['system'] is True  # system statuses can be changed
    assert _error('update_status', 'not-found')['status'] == 404
    assert _answer('delete_status', 'custom')['name'] == 'hc_seed_waiting_vendor'
    assert _error('delete_status', 'system')['status'] == 403
    assert _error('delete_status', 'not-found')['status'] == 403

    project_status = _answer('create_project_status', 'custom')
    assert project_status['name'] == 'hc_seed_accepted_risk'
    assert _error('create_project_status', 'name-taken')['status'] == 403
    assert _error('create_project_status', 'unknown-project')['status'] == 500
    assert [s['name'] for s in _answer('get_project_statuses', 'with-custom')] == names + ['hc_seed_accepted_risk']
    assert [s['name'] for s in _answer('get_project_statuses', 'other-project')] == names
    assert _answer('update_project_status', 'recolor')['color'] == '#6D4C41'
    assert _error('update_project_status', 'not-found')['status'] == 403
    assert _answer('update_issue', 'project-status')['status'] == 'hc_seed_accepted_risk'
    assert _error('update_issue', 'status-not-in-project')['status'] == 403
    in_use = _error('delete_project_status', 'in-use')
    assert in_use['status'] == 403 and 'There are issues with status' in in_use['json']['detail']
    assert _answer('delete_project_status', 'custom')['name'] == 'hc_seed_accepted_risk'
    assert _error('delete_project_status', 'system')['status'] == 403


def test_issue_templates_on_real_hive():
    default_pack, = _answer('get_issue_template_packs', 'default-only')
    assert default_pack['name'] == 'default'
    assert _answer('get_issue_templates', 'none-yet') == []
    pack = _answer('create_issue_template_pack', 'minimal')
    assert (pack['version'], pack['locale'], pack['packType']) == ('1.0.0', 'unk', 'SYSTEM_WIDE')
    assert _answer('create_issue_template_pack', 'name-taken')['name'] == 'hc-seed Web findings1'
    assert _answer('create_issue_template_pack', 'with-details')['author'] == 'Blue Team'
    assert _error('create_issue_template_pack', 'without-name')['status'] == 400
    assert _answer('get_issue_template_pack', 'created') == pack
    assert _error('get_issue_template_pack', 'not-found')['status'] == 404
    renamed = _answer('update_issue_template_pack', 'rename-and-version')
    assert (renamed['name'], renamed['version'], renamed['id']) == ('hc-seed Web application findings', '1.1.0',
                                                                    pack['id'])

    template = _answer('create_pack_issue_template', 'with-custom-field')
    assert template['packId'] == pack['id'] and template['edited'] is False
    assert template['templateFields']['effort'] == 8
    assert template['templateSchema']['effort']['type'] == 'INTEGER'  # Hive fills in the other keys
    assert 'missing from a template' in _error('create_pack_issue_template', 'schema-field-without-value')['json'][
        'detail']
    assert _error('create_pack_issue_template', 'bad-field-type')['status'] == 400
    assert _error('create_pack_issue_template', 'unknown-pack')['status'] == 404
    in_default = _answer('create_issue_template', 'default-pack')
    assert in_default['packId'] == default_pack['id'] and in_default['keyWords'] is None
    assert _error('create_issue_template', 'without-fields')['status'] == 400
    assert sorted(t['id'] for t in _answer('get_issue_templates', 'two-packs')) == sorted(
        [template['id'], in_default['id']])
    assert [t['id'] for t in _answer('get_pack_issue_templates', 'created-pack')] == [template['id']]
    assert _answer('get_pack_issue_templates', 'empty-pack') == []
    assert _answer('get_issue_template', 'in-pack')['templateFields'] == template['templateFields']
    assert _error('get_issue_template', 'other-pack')['status'] == 404
    assert {f['name'] for f in _answer('get_issue_template_fields', 'custom-field')} == {'effort'}

    # update_issue_template reads the template and PUTs it whole, with the changes.
    exchanges = _cases('update_issue_template')['rename-and-keywords']['exchanges']
    assert [e['request']['method'] for e in exchanges] == ['GET', 'PUT']
    assert sorted(exchanges[1]['request']['json']) == ['keyWords', 'name', 'templateFields', 'templateSchema']
    changed = _answer('update_issue_template', 'rename-and-keywords')
    assert (changed['keyWords'], changed['edited']) == ('sqli,web,auth', True)
    assert changed['templateFields'] == template['templateFields']  # kept
    cleared = _cases('update_issue_template')['clear-keywords']['exchanges']
    assert 'keyWords' not in cleared[1]['request']['json']
    assert _answer('update_issue_template', 'clear-keywords')['keyWords'] is None
    assert _error('update_issue_template', 'not-found')['status'] == 404
    assert _answer('delete_issue_template', 'default-pack')['id'] == in_default['id']
    assert _error('delete_issue_template', 'not-found')['status'] == 404
    assert _answer('delete_issue_template_pack', 'with-template')['id'] == pack['id']
    assert _error('get_issue_template', 'pack-deleted')['status'] == 404  # its templates went with it
    assert _error('delete_issue_template_pack', 'default')['status'] == 403
    assert _error('delete_issue_template_pack', 'not-found')['status'] == 404


def test_issue_history_on_real_hive():
    history = _answer('get_issue_history', 'all')
    # The stand's edition shows only part of the history; the rest is counted.
    assert history['totalCount'] == len(history['items']) < history['countForTheHighestLicense']
    newest, before, oldest = history['items']
    assert newest['actionType'] == 'EDIT' and newest['nodeUuid'] == SEED['issues']['sqli']['uuid']
    assert newest['fieldsChanges'] == [{'fieldLabel': 'status', 'previousValue': 'hc_seed_accepted_risk',
                                        'nextValue': 'ready'}]
    assert before['fieldsChanges'][0]['nextValue'] == 'hc_seed_accepted_risk'
    # update_issue of additionalFields only: listed with its change (without it on Hive 2026.11.1)
    assert oldest['fieldsChanges'] == [{'fieldLabel': 'effort', 'previousValue': 6, 'nextValue': 8}]
    page = _answer('get_issue_history', 'page-of-2')
    assert page['offset'] == 1 and page['items'] == [before, oldest]
    assert _answer('get_issue_history', 'with-changes')['items'] == [newest, before, oldest]
    assert _answer('get_issue_history', 'without-changes')['items'] == []
    assert _answer('get_issue_history', 'created')['countForTheHighestLicense'] == 1
    assert _error('get_issue_history', 'unknown-action')['status'] == 400
    assert _error('get_issue_history', 'unknown-issue')['status'] == 404
    assert _error('get_issue_history', 'unknown-project')['status'] == 404


def test_wiki_page_search_on_real_hive():
    first = _answer('get_project_pages', 'first-page')
    second = _answer('get_project_pages', 'second-page')
    assert first['offset'] == 0 and second['offset'] == 1
    assert first['totalCount'] == second['totalCount'] == 3 and first['hasNext']
    first_page, = first['items']
    second_page, = second['items']
    assert first_page['_id'] != second_page['_id']
    text_match, = _answer('get_project_pages', 'by-page-text')['items']
    assert text_match['_id'] == first_page['_id']
    parent, = _answer('get_project_pages', 'by-child-name')['items']
    assert parent['_id'] == first_page['_id'] and parent['havedesc'][0]['name'] == 'Contacts'
    assert _answer('get_project_pages', 'no-match')['items'] == []
    assert _error('get_project_pages', 'unknown-project')['status'] == 404


def test_wiki_page_detail_and_history_on_real_hive():
    metadata, = _answer('get_project_pages', 'first-page')['items']
    detail = _answer('get_project_page_metadata', 'wiki-page')
    assert detail['id'] == metadata['_id'] and detail['uuid'] == metadata['uuid']

    first = _answer('get_wiki_page_history', 'first-page')
    second = _answer('get_wiki_page_history', 'second-page')
    assert first['offset'] == 0 and first['hasNext']
    assert second['offset'] == 1 and not second['hasNext']
    edited, = first['items']
    created, = second['items']
    assert edited['nodeUuid'] == created['nodeUuid'] == detail['uuid']
    assert edited['actionType'] == 'EDIT' and created['actionType'] == 'CREATE'
    text_change, = edited['fieldsChanges']
    assert text_change['fieldLabel'] == 'pageText' and text_change['nextValue'] == detail['pageText']
    assert _answer('get_wiki_page_history', 'created')['items'] == [created]
    assert _answer('get_wiki_page_history', 'without-changes')['items'] == []
    assert _error('get_wiki_page_history', 'unknown-page')['status'] == 404


def test_project_and_user_activity_on_real_hive():
    issue_uuid = SEED['issues']['sqli']['uuid']
    first = _answer('get_project_feed', 'issue-activity')
    second = _answer('get_project_feed', 'second-page')
    assert 0 < len(first) <= 2 and len(second) <= 2
    assert all(event['entityUuid'] == issue_uuid for event in first + second)
    assert {event['id'] for event in first}.isdisjoint(event['id'] for event in second)
    assert _answer('get_project_feed', 'unknown-project') == []

    page = _answer('get_user_feed', 'filtered-page')
    assert page['offset'] == 0 and len(page['items']) == 1
    assert page['items'][0]['entityUuid'] == issue_uuid
    assert _answer('get_user_feed', 'no-match')['items'] == []
    timeline = _answer('get_project_users_timeline', 'membership-events')
    assert SEED['me'] in timeline
    assert all('latestActivity' in user and isinstance(user['permissions'], list) for user in timeline.values())
    assert _answer('get_project_users_timeline', 'no-members') == {}


def test_saved_project_tasks_and_notification_settings_on_real_hive():
    record, = _answer('get_project_tasks', 'saved-task')
    task = _answer('get_project_task', 'saved-task')
    assert task['taskId'] == record['taskId'] and task['projectId'] == SEED['projects']['web']
    assert _answer('get_project_tasks', 'no-tasks') == []
    assert _error('get_project_task', 'unknown-task')['status'] == 404

    assert _answer('get_notifications', 'empty') == []
    assert _error('mark_notification_read', 'unknown-notification')['status'] == 404
    assert _answer('update_notification_settings', 'keep-current-enabled') == (
        _answer('get_notification_settings', 'current')
    )


def test_file_download_is_bytes():
    assert _answer('get_file', 'issue-evidence').startswith(b'POST /login HTTP/1.1')
    assert _answer('get_file', 'uploaded-json') == seed_data.GRAPH_FILE
    assert _answer('get_project_attachment', 'from-file-field') == seed_data.PROJECT_ATTACHMENT
    assert _error('get_project_attachment', 'missing-attachment')['status'] == 404


def test_file_uploads_on_real_hive():
    raw = _answer('upload_file', 'raw-bytes')
    assert raw['filesize'] == len(seed_data.RAW_FILE)
    assert raw['controlSum'] == 'sha256:' + hashlib.sha256(seed_data.RAW_FILE).hexdigest()

    node = _answer('upload_file_node', 'json-file')
    assert node['filename'] == seed_data.GRAPH_FILE_NAME and node['filesize'] == len(seed_data.GRAPH_FILE)
    assert node['parentId'] == SEED['issues']['sqli']['id']
    assert node['uuid'] == _cases('get_file')['uploaded-json']['args'][1]


def test_file_not_ready_surfaces_hive_425():
    # Synthetic response for the documented state where Hive still has to write the file.
    case = {'args': ['p', 'f'], 'kwargs': {}}
    script = Script([{'request': {'method': 'GET', 'path': '/project/p/graph/file/f'},
                      'response': {'status': 425, 'contentType': 'text/plain', 'text': 'Try again later'}}], API_URL)
    with pytest.raises(HiveRestError) as error:
        asyncio.run(_run_async('get_file', case, script))
    assert error.value.status_code == 425 and script.done and not script.problems


def test_report_and_project_templates_on_real_hive():
    assert seed_data.REPORT_TEMPLATE_NAME in _answer('get_report_templates', 'with-uploaded-template')
    assert _answer('get_report_template', 'fictional-docx') == seed_data.report_template()
    assert _error('get_report_template', 'missing-template')['status'] == 404

    content = _answer('export_project_template', 'seed-template')
    with ZipFile(io.BytesIO(content)) as archive:
        template = json.loads(archive.read('project_template.json'))['projectTemplate']
    imported = _answer('import_project_template', 'round-trip')
    assert imported['name'] == template['name'] == seed_data.TEMPLATE['name']
    assert imported['wikiPages'] == template['wikiPages']


def test_issue_csv_and_archives_on_real_hive():
    metadata = _answer('get_issues_csv_metadata', 'dialects')
    assert 'UTF-8' in metadata['supportedEncodings']
    assert 'EXCEL' in {dialect['dialect'] for dialect in metadata['dialectsSettings']}
    content = _answer('export_issues_csv', 'one-issue')
    row, = csv.DictReader(io.StringIO(content.decode('utf-8-sig')))
    assert row['Title'] == 'SQL injection in login form (confirmed)'

    content = _answer('get_project_task_result', 'issue-archive')
    with ZipFile(io.BytesIO(content)) as archive:
        assert {'issues_data.json', 'issue_schema.json', 'manifest.json'} <= set(archive.namelist())
    assert _error('get_project_task_result', 'missing-task')['status'] == 404
    issues = _answer('get_issues', 'after-artifact-import')['items']
    assert any(item['name'] == seed_data.ISSUES['sqli']['name'] for item in issues)
    rejected = _answer('get_project_task', 'different-existing-schema')
    assert rejected['state'] == 'FAILED' and rejected['exc_type'] == 'IssuesImportError'


def test_checklist_and_template_pack_round_trips_on_real_hive():
    content = _answer('export_checklist_items', 'seed-tree')
    with ZipFile(io.BytesIO(content)) as archive:
        assert 'checklists.json' in archive.namelist()
    root, = _answer('get_project_checklist', 'after-artifact-import')
    assert root['name'] == 'Recon'
    assert {node['name'] for node in root['children']} == {'Subdomain enumeration', 'Port scan'}

    content = _answer('export_issue_template_pack', 'one-template')
    with ZipFile(io.BytesIO(content)) as archive:
        assert {'manifest.json', 'data.json'} <= set(archive.namelist())
    assert _answer('import_issue_template_pack', 'round-trip') == {'isUpdated': True, 'numberUploaded': 1}


def test_component_artifact_round_trips_on_real_hive():
    task = _answer('get_component_task', 'value-export')
    assert task['state'] == 'SUCCESS' and task['filename'].endswith('.zip')
    content = _answer('get_component_task_result', 'value-archive')
    with ZipFile(io.BytesIO(content)) as archive:
        assert {'component_settings_schemas.json', 'component_settings_values.json'} <= set(archive.namelist())
    assert _error('get_component_task_result', 'missing-task')['status'] == 404
    restored, = _answer('get_component_values', 'after-artifact-import')
    assert restored['fieldsValue'] == seed_data.COMPONENT_VALUE['fieldsValue']

    exported, = json.loads(_answer('export_component_settings', 'one-definition'))
    imported, = _answer('import_component_settings', 'round-trip')
    assert imported['technicalName'] == exported['technicalName'] == seed_data.COMPONENT_SETTINGS['technicalName']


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
