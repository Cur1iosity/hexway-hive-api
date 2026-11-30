"""Record what a real Hive answers to every library call, as test fixtures.

``python -m hivecontract snapshot`` (local Hive only):

1. ``unseed`` + ``seed`` (:mod:`hivecontract.seed`) - known data;
2. every public client method is called (:data:`CASES`) through the library's sync
   client, with the transport session tapped to record each request and response;
   async-only methods are recorded with the same request the async client sends;
3. the whole recording is normalized (:mod:`hivecontract.normalize`) and written to
   ``tests/fixtures/hive-<version>/``: one ``<call>.json`` per client method,
   ``index.json`` and ``spec-deviations.json`` (where real answers break the contract);
4. ``unseed``.

The stand must hold nothing but the seed data: a snapshot of a stand with other
projects or users would leak them into the repository, so it refuses to run.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from hexway_hive_api import RestClient
from hivecontract import normalize, schema_check, seed as seed_mod, seed_data as D
from hivecontract import spec as spec_mod
from hivecontract.replay import describe_request
from hivecontract.spec import Operation

FIXTURE_FORMAT = 1


class DirtyStandError(RuntimeError):
    """The stand has data that is not ours."""


@dataclass
class Case:
    """One call of a client method in the snapshot."""

    call: str
    label: str
    args: Callable[[seed_mod.Seeded], Tuple[list, dict]]
    raw: Optional[str] = None  # async-only method: path recorded with a plain GET


# Reads first, writes last (they change the data the reads would see).
CASES: List[Case] = [
    Case('connect', 'login', lambda s: ([], {})),
    Case('get_projects', 'all', lambda s: ([], {})),
    Case('get_projects', 'page-of-2', lambda s: ([], {'offset': 0, 'limit': 2})),
    Case('get_project', 'with-schema-and-data', lambda s: ([s.projects['web']], {})),
    Case('get_project', 'archived', lambda s: ([s.projects['archived']], {})),
    Case('get_issues', 'three-issues', lambda s: ([s.projects['web']], {})),
    Case('get_issues', 'page-of-1', lambda s: ([s.projects['web']], {'offset': 1, 'limit': 1})),
    Case('get_issues', 'project-without-schema', lambda s: ([s.projects['internal']], {})),
    Case('get_users', 'root-only', lambda s: ([], {})),
    Case('get_statuses', 'defaults', lambda s: ([], {})),
    Case('get_file', 'issue-evidence', lambda s: ([s.projects['web'], s.files['sqli']], {})),
    Case('get_project_pages_metadata', 'template-wiki', lambda s: ([s.projects['web']], {}),
         raw='/project/{0}/description'),
    Case('get_project_page_metadata', 'issue-node', lambda s: ([s.projects['web'], s.issues['sqli']['id']], {}),
         raw='/project/{0}/graph/nodes/{1}'),
    Case('update_project', 'rename-and-merge-data',
         lambda s: ([s.projects['web'], {'name': f'{D.PREFIX} Web application pentest (retest)',
                                         'data': {'budget': 15000}}], {})),
    Case('update_project', 'project-without-schema',
         lambda s: ([s.projects['internal'], {'description': 'Internal network, phase 2'}], {})),
    Case('update_issue', 'rename-and-rescore',
         lambda s: ([s.projects['web'], s.issues['sqli']['uuid'],
                     {'name': 'SQL injection in login form (confirmed)', 'criticalityScore': 3}], {})),
    Case('archive_project', 'internal', lambda s: ([s.projects['internal']], {})),
    Case('activate_project', 'internal', lambda s: ([s.projects['internal']], {})),
    Case('disconnect', 'logout', lambda s: ([], {})),
]


class _Tap:
    """Record every request/response of a requests.Session."""

    def __init__(self, session: Any, api_url: str) -> None:
        self.session = session
        self.api_url = api_url
        self.exchanges: List[Dict[str, Any]] = []
        self._original = session.request

    def __enter__(self) -> '_Tap':
        original = self._original

        def request(method: str, url: str, **kwargs: Any) -> Any:
            response = original(method, url, **kwargs)
            self.exchanges.append(self._exchange(method, url, kwargs, response))
            return response

        self.session.request = request  # instance attribute shadows Session.request
        return self

    def __exit__(self, *exc: Any) -> None:
        if 'request' in vars(self.session):
            del self.session.request

    def _exchange(self, method: str, url: str, kwargs: Dict[str, Any], response: Any) -> Dict[str, Any]:
        request = describe_request(self.api_url, method, url, kwargs)
        content_type = response.headers.get('Content-Type', '').split(';')[0].strip()
        answer: Dict[str, Any] = {'status': response.status_code, 'contentType': content_type}
        if content_type == 'application/json':
            answer['json'] = response.json()
        else:
            try:
                answer['text'] = response.content.decode('utf-8')
            except UnicodeDecodeError:
                answer['base64'] = base64.b64encode(response.content).decode()
        return {'request': request, 'response': answer}


def _check_clean(client: RestClient) -> None:
    others = [p['projectName'] for p in client.get_projects(limit=1000).get('items', [])
              if not str(p.get('projectName', '')).startswith(D.PREFIX)]
    users = [u.get('userLogin') or u.get('userEmail') for u in client.get_users()]
    if others or users != [seed_mod.DEFAULT_LOGIN]:
        raise DirtyStandError(
            'the stand holds data that is not seed data '
            f'(projects: {others[:5]}, users: {users[:5]}); start from a fresh stand: '
            '`hivestack down` + `hivestack up`')


def record(server: str, login: str, password: str) -> Tuple[List[Dict[str, Any]], seed_mod.Seeded]:
    """Seed the stand, run every case, return the raw recording and the seeded ids."""
    admin = seed_mod.connect(server, login, password)
    try:
        seed_mod.unseed(admin)
        _check_clean(admin)
        seeded = seed_mod.seed(admin)
    finally:
        admin.disconnect()

    client = RestClient()
    client.api_url = RestClient.make_api_url_from(server)
    recording: List[Dict[str, Any]] = []
    try:
        for case in CASES:
            args, kwargs = case.args(seeded)
            with _Tap(client.http_client.session, client.api_url) as tap:
                if case.call == 'connect':
                    client.connect(server=server, username=login, password=password)
                elif case.raw:
                    client.http_client.get(client.api_url + case.raw.format(*args))
                else:
                    getattr(client, case.call)(*args, **kwargs)
            recording.append({'call': case.call, 'case': case.label, 'args': args, 'kwargs': kwargs,
                              'exchanges': tap.exchanges})
    finally:
        admin = seed_mod.connect(server, login, password)
        try:
            seed_mod.unseed(admin)
        finally:
            admin.disconnect()
    return recording, seeded


def _keep_values() -> List[str]:
    keep = [D.START, D.END]
    keep += [spec['start'] for spec in D.PROJECTS.values()] + [spec['end'] for spec in D.PROJECTS.values()]
    return keep


def build_fixtures(recording: List[Dict[str, Any]], seeded: seed_mod.Seeded, contract: Dict[str, Any],
                   version: str) -> Dict[str, Any]:
    """Normalize the recording and lay it out as files: {relative path: JSON value}."""
    norm = normalize.Normalizer(keep=_keep_values())
    cases: Dict[str, List[Dict[str, Any]]] = {}
    for item in recording:
        exchanges = []
        for exchange in item['exchanges']:
            request = dict(exchange['request'])
            request['path'] = norm.path(request['path'])
            for key in ('query', 'json', 'form'):
                if key in request:
                    request[key] = norm.value(request[key])
            exchanges.append({'request': request, 'response': norm.value(exchange['response'])})
        args = [norm.int_id(a) if isinstance(a, int) and not isinstance(a, bool) else norm.value(a)
                for a in item['args']]
        cases.setdefault(item['call'], []).append({
            'case': item['case'], 'args': args, 'kwargs': norm.value(item['kwargs']), 'exchanges': exchanges})

    deviations: Dict[str, List[Dict[str, str]]] = {}
    for call, call_cases in cases.items():
        for case in call_cases:
            for exchange in case['exchanges']:
                request, response = exchange['request'], exchange['response']
                matched = spec_mod.match_path(contract, request['path'])
                if not matched or 'json' not in response:
                    continue
                operation = Operation(matched[0], request['method'])
                schema = schema_check.response_schema(contract, operation, response['status'])
                if schema is None:
                    continue
                for dev in schema_check.deviations(contract, schema, response['json']):
                    deviations.setdefault(f'{operation} {response["status"]}', [])
                    if dev not in deviations[f'{operation} {response["status"]}']:
                        deviations[f'{operation} {response["status"]}'].append(dev)

    files: Dict[str, Any] = {
        'index.json': {
            'format': FIXTURE_FORMAT,
            'hiveVersion': version,
            'generatedBy': 'python -m hivecontract snapshot (do not edit by hand; see docs/testing.md)',
            'seed': {
                'projects': {k: norm.uuid(v) for k, v in seeded.projects.items()},
                'issues': {k: {'uuid': norm.uuid(v['uuid']), 'id': norm.int_id(v['id'])}
                           for k, v in seeded.issues.items()},
                'files': {k: norm.uuid(v) for k, v in seeded.files.items()},
            },
            'calls': {call: [c['case'] for c in call_cases] for call, call_cases in cases.items()},
        },
        'spec-deviations.json': {key: sorted(devs, key=lambda d: (d['at'], d['rule']))
                                 for key, devs in sorted(deviations.items())},
    }
    for call, call_cases in cases.items():
        files[f'calls/{call}.json'] = {'call': call, 'cases': call_cases}
    return files


def write_fixtures(files: Dict[str, Any], target: Path) -> None:
    if target.exists():
        for old in sorted(target.rglob('*.json')):
            old.unlink()
    for rel, value in files.items():
        path = target / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=False) + '\n',
                        encoding='utf-8', newline='\n')
