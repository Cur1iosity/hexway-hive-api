"""Create (``seed``) and remove (``unseed``) the test data of :mod:`hivecontract.seed_data`.

Only for a local Hive (localhost / 127.0.0.1 / ::1): seeding writes data, and
``unseed`` deletes everything whose name starts with the seed prefix.
Requests go through the library's own client (``AsyncRestClient`` and its HTTP
client), so seeding also exercises it. The functions are coroutines; the CLI runs
them with ``asyncio.run``.
"""

from __future__ import annotations

import asyncio
import copy
import io
import json
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional
from urllib.parse import urlsplit
from zipfile import ZipFile

from hexway_hive_api import AsyncRestClient
from hexway_hive_api.clients._shared import ISSUE_SCHEMA_FIELDS, make_file_form, project_update_form
from hexway_hive_api.rest.exceptions import ClientError, HiveRestError
from hivecontract import seed_data as D

LOCAL_HOSTS = {'localhost', '127.0.0.1', '::1'}
DEFAULT_LOGIN = 'root@ro.ot'

_FIELD_DEFAULTS = {'required': False, 'hidden': False, 'isList': False, 'allowedValues': [], 'metadata': {}}


class NotLocalError(RuntimeError):
    """The target is not a local Hive."""


def require_local(server: str) -> None:
    host = urlsplit(server).hostname or ''
    if host not in LOCAL_HOSTS:
        raise NotLocalError(f'{server}: seeding and snapshots run only against a local Hive '
                            f'({", ".join(sorted(LOCAL_HOSTS))})')


async def connect(server: str, login: str, password: str) -> AsyncRestClient:
    require_local(server)
    client = AsyncRestClient()
    await client.connect(server=server, username=login, password=password)
    return client


@dataclass
class Seeded:
    """Real ids of the created objects, by the handles used in seed_data."""

    groups: Dict[str, str] = field(default_factory=dict)
    users: Dict[str, str] = field(default_factory=dict)
    me: Optional[str] = None  # the user who seeds (root): owner of everything created
    issue_schema: Optional[str] = None
    template: Optional[str] = None
    projects: Dict[str, str] = field(default_factory=dict)
    issues: Dict[str, Dict[str, Any]] = field(default_factory=dict)  # handle -> {'uuid', 'id'}
    files: Dict[str, str] = field(default_factory=dict)  # issue handle -> file node uuid
    nodes: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)  # project handle -> [{'id', 'uuid'}]
    graph: Dict[str, Dict[str, Any]] = field(default_factory=dict)  # handle -> {'id', 'uuid'} of a port or app node
    wiki_page: Dict[str, Any] = field(default_factory=dict)  # {'uuid', 'id'}
    checklist_root: Optional[str] = None
    project_task: Optional[str] = None
    notification_settings: Dict[str, Any] = field(default_factory=dict)
    created: Dict[str, str] = field(default_factory=dict)  # ids of objects the snapshot cases create
    artifacts: Dict[str, bytes] = field(default_factory=dict)  # exports used by later import cases


def _api(client: AsyncRestClient, path: str) -> str:
    return f'{client.api_url}{path}'


async def unseed(client: AsyncRestClient) -> Dict[str, int]:
    """Delete the seed data: users, groups with every project in them, seed-named projects, templates, issue schemas.

    Also what a failed snapshot may have left: seed-named saved filters, global issue
    statuses, issue and checklist templates, template packs and component settings. Projects go before users: Hive
    does not delete the last owner of a project (403).
    """
    removed = {'users': 0, 'projects': 0, 'templates': 0, 'issue_schemas': 0, 'groups': 0, 'saved_filters': 0,
               'statuses': 0, 'issue_template_packs': 0, 'issue_templates': 0,
               'checklist_templates': 0, 'checklist_status_templates': 0, 'component_settings': 0,
               'report_templates': 0}
    root = await client.http_client.get(_api(client, '/groups/'))
    # Seed groups and every group below them, children before their parent (Hive
    # deletes only empty groups).
    seed_groups_ordered = [g['id'] for top in root.get('children', []) if str(top.get('name', '')).startswith(D.PREFIX)
                           for g in _subtree(top)]
    seed_groups = set(seed_groups_ordered)

    projects = []
    offset = 0
    while True:
        page = await client.get_projects(offset=offset, limit=100)
        items = page.get('items', [])
        projects += items
        if not page.get('hasNext') or not items:
            break
        offset += len(items)
    filter_lists = [await client.get_saved_filters()]
    filter_lists += [await client.get_saved_filters(p['projectId'], library=False, user=False) for p in projects]
    for filters in filter_lists:
        for saved in (f for kind in filters.values() for f in kind):
            if str(saved.get('filterName', '')).startswith(D.PREFIX):
                await client.delete_saved_filter(saved['filterUuid'])
                removed['saved_filters'] += 1

    for pack in await client.get_issue_template_packs():
        if str(pack.get('name', '')).startswith(D.PREFIX):
            await client.delete_issue_template_pack(pack['id'])  # with its templates
            removed['issue_template_packs'] += 1
    for template in await client.get_issue_templates():
        if str(template.get('name', '')).startswith(D.PREFIX):
            await client.delete_issue_template(template['packId'], template['id'])
            removed['issue_templates'] += 1

    for status in await client.get_statuses():
        if str(status.get('name', '')).startswith(D.STATUS_PREFIX):
            await client.delete_status(status['name'])
            removed['statuses'] += 1

    for template in await client.get_checklist_templates():
        if str(template.get('name', '')).startswith(D.PREFIX):
            await client.delete_checklist_template(template['id'])
            removed['checklist_templates'] += 1
    for name in await client.get_report_templates():
        if name.startswith(D.PREFIX):
            await client.delete_report_template(name)
            removed['report_templates'] += 1
    for status in await client.get_checklist_status_templates():
        if not status['system'] and str(status.get('displayName', '')).startswith(D.PREFIX):
            await client.delete_checklist_status_template(status['name'])
            removed['checklist_status_templates'] += 1

    for project in projects:
        in_seed_group = (project.get('group') or {}).get('id') in seed_groups
        if in_seed_group or str(project.get('projectName', '')).startswith(D.PREFIX):
            await client.http_client.delete(_api(client, f'/project/{project["projectId"]}'))
            removed['projects'] += 1

    templates = await client.http_client.get(_api(client, '/project/templates/'), params={'limit': 1000})
    for template in templates.get('items', templates) if isinstance(templates, dict) else templates:
        if str(template.get('name', '')).startswith(D.PREFIX):
            await client.delete_project_template(template['id'])
            removed['templates'] += 1

    for schema in await client.http_client.get(_api(client, '/customization/issues/')):
        if str(schema.get('name', '')).startswith(D.PREFIX):
            await client.http_client.delete(_api(client, f'/customization/issues/{schema["id"]}/'))
            removed['issue_schemas'] += 1

    for settings in await client.get_component_settings():
        if str(settings.get('name', '')).startswith(D.PREFIX):
            for value in await client.get_component_values(settings['id']):
                await client.delete_component_value(settings['id'], value['id'])
            await client.delete_component_settings(settings['id'])
            removed['component_settings'] += 1

    for user in await client.get_users():
        if str(user.get('userName', '')).startswith(D.PREFIX):
            await client.http_client.delete(_api(client, f'/user/{user["userId"]}/'))
            removed['users'] += 1

    for group_id in seed_groups_ordered:
        await client.http_client.delete(_api(client, f'/groups/{group_id}'))
        removed['groups'] += 1
    return removed


def _subtree(group: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The group and all groups below it, children first."""
    return [g for child in group.get('children', []) for g in _subtree(child)] + [group]


def _template_body() -> Dict[str, Any]:
    body = copy.deepcopy({k: v for k, v in D.TEMPLATE.items() if k not in ('name', 'description')})
    for settings in ('predefinedFieldsSettings', 'additionalFieldsSettings'):
        body['projectSchema'][settings] = [dict(_FIELD_DEFAULTS, **f) for f in body['projectSchema'][settings]]
    return body


async def _seed_app(client: AsyncRestClient, pid: str, app: Dict[str, Any], nodes: List[Dict[str, Any]],
                    out: Dict[str, Dict[str, Any]]) -> None:
    """Seed a port on the first host and an application with saved URI and request records."""
    http = client.http_client
    nodes_api = _api(client, f'/project/{pid}/graph/nodes')
    port = (await http.post(nodes_api, json=[
        {'port': app['port'], 'parentId': nodes[0]['id'], 'state': 'open', 'protocol': 'tcp',
         'service': {'name': 'https', 'cpelist': '', 'product': '', 'version': ''}}]))[0]
    out['port'] = {k: port[k] for k in ('id', 'uuid')}
    application = await http.post(_api(client, f'/project/{pid}/graph/apps/'), json={'name': app['name']})
    out['app'] = {k: application[k] for k in ('id', 'uuid')}
    for uri in app['uris']:
        node = (await http.post(_api(client, f'/project/{pid}/graph/apps/{application["id"]}/uris'),
                                json=[{'uri': uri}]))[0]
        requests = [dict(request, nodeId=node['id']) for request in D.APP_REQUESTS.get(uri, [])]
        if requests:
            await http.post(nodes_api, json=requests)


async def seed(client: AsyncRestClient) -> Seeded:
    """Create the seed data (removing leftovers of an earlier seed first)."""
    await unseed(client)
    out = Seeded()
    http = client.http_client
    out.me = (await client.get_me())['userId']

    root = await http.get(_api(client, '/groups/'))
    for key, group in D.GROUPS.items():
        out.groups[key] = (await http.post(_api(client, '/groups/'), json={'name': group['name'], 'parentId': root['id']}))['id']

    for key, user in D.USERS.items():
        created = await http.post(_api(client, '/user/'), json={
            'userName': user['name'], 'userEmail': user['email'], 'userPassword': user['password'], 'role': user['role']})
        out.users[key] = created['userId']
        for group, permission in user['groups'].items():
            await http.post(_api(client, f'/groups/{out.groups[group]}/users/'),
                            json=[{'userId': out.users[key], 'permissionType': permission}])

    template = await client.create_project_template({'name': D.TEMPLATE['name'], 'description': D.TEMPLATE['description']})
    out.template = template['id']
    await client.update_project_template(out.template, _template_body())

    for key, spec in D.PROJECTS.items():
        form = {'projectGroupId': out.groups[spec['group']], 'projectName': spec['name'],
                'projectStartDate': spec['start'], 'projectEndDate': spec['end']}
        if spec.get('description'):
            form['projectDescription'] = spec['description']
        if spec.get('template'):
            form['projectTemplateID'] = out.template
        project = await http.post(_api(client, '/project'), data=AsyncRestClient._make_form(form))
        pid = out.projects[key] = project['projectId']
        if spec.get('data'):
            await client.update_project(pid, {'data': spec['data']})
        if spec.get('nodes'):
            created = await http.post(_api(client, f'/project/{pid}/graph/nodes'), json=spec['nodes'])
            out.nodes[key] = [{k: node[k] for k in ('id', 'uuid')} for node in created]
        if spec.get('app'):
            await _seed_app(client, pid, spec['app'], out.nodes[key], out.graph)

    # Give a template page both a CREATE and an EDIT history entry.
    pid = out.projects['web']
    pages = await client.get_project_pages_metadata(pid)
    page = next(page for page in pages if page['name'] == D.WIKI_PAGE_NAME)
    out.wiki_page = {'uuid': page['uuid'], 'id': page['_id']}
    await http.patch(_api(client, f'/project/{pid}/graph/nodes/{page["_id"]}'), json={'pageText': D.WIKI_PAGE_EDIT})

    default = next(s for s in await http.get(_api(client, '/customization/issues/')) if s.get('isDefault'))
    schema = {key: copy.deepcopy(default[key])
              for key in ('predefinedFieldsSettings', 'additionalFieldsSettings', 'order', 'scoreMethod')}
    schema['additionalFieldsSettings'] += [dict(_FIELD_DEFAULTS, **f) for f in D.ISSUE_SCHEMA['fields']]
    schema['order'] += [f['name'] for f in D.ISSUE_SCHEMA['fields']]
    schema.update(name=D.ISSUE_SCHEMA['name'], description=D.ISSUE_SCHEMA['description'])
    out.issue_schema = (await http.post(_api(client, '/customization/issues/'), json=schema))['id']
    await http.put(_api(client, f'/project/{out.projects[D.ISSUE_SCHEMA["project"]]}/settings/issues/'),
                   json={'id': out.issue_schema})

    for key, spec in D.ISSUES.items():
        pid = out.projects[spec['project']]
        body = {k: v for k, v in spec.items() if k not in ('project', 'assets', 'file')}
        issue = (await http.post(_api(client, f'/project/{pid}/graph/issues'), json=[body]))[0]
        out.issues[key] = {'uuid': issue['uuid'], 'id': issue['id']}
        if spec.get('assets'):
            await http.post(_api(client, f'/project/{pid}/graph/issues/{issue["uuid"]}/assets/'), json=spec['assets'])
        if spec.get('file'):
            f = spec['file']
            node = await http.post(_api(client, f'/project/{pid}/graph/file_node'), data=make_file_form(
                {'filename': f['filename'], 'caption': f['caption'], 'nodeId': str(issue['id'])},
                f['filename'], f['content'].encode(), 'text/plain'))
            out.files[key] = node['uuid']

    for key, spec in D.PROJECTS.items():
        if spec.get('archived'):
            await client.archive_project(out.projects[key])

    # Save one task for the metadata reads. The export only contains fictional seed data.
    task = await client.export_issues(out.projects['web'], [out.issues['sqli']['uuid']])
    out.project_task = task['taskId']
    out.checklist_root = (await client.get_project_checklist(out.projects['web']))[0]['uuid']
    out.notification_settings = await client.get_notification_settings()
    return out


async def seed_project_attachment(client: AsyncRestClient, seeded: Seeded) -> None:
    """Create a project with a FILE field after the other project cases have run."""
    # Free the slot used by the earlier create-project case on the stand's edition.
    await client.delete_project(seeded.created['created_project'])
    key = 'supportingFiles'
    body = _template_body()
    schema = body['projectSchema']
    schema['additionalFieldsSettings'].append(
        dict(_FIELD_DEFAULTS, name=key, displayName='Supporting files', type='FILE', isList=True),
    )
    schema['fieldsOrder'].append(key)
    http = client.http_client
    await client.update_project_template(seeded.template, body)
    project = await client.create_project({
        'name': f'{D.PREFIX} Attachment project', 'group_id': seeded.groups['red'],
        'start_date': D.START, 'end_date': D.END, 'projectTemplateID': seeded.template,
    })
    pid = project['projectId']
    current = await client.get_project(pid)
    fields = project_update_form(current, pid, {'data': {key: [D.PROJECT_ATTACHMENT_NAME]}})
    form = AsyncRestClient._make_form(fields)
    attachment = form.append(D.PROJECT_ATTACHMENT, {'Content-Type': 'application/json'})
    attachment.set_content_disposition('form-data', name='attachments', filename=D.PROJECT_ATTACHMENT_NAME)
    updated = await http.put(_api(client, f'/project/{pid}'), data=form)
    seeded.created['attachment_project'] = pid
    seeded.created['project_attachment'] = updated['data'][key][0]


async def remove_seed_template(client: AsyncRestClient, seeded: Seeded) -> None:
    """Free the stand's custom template slot after the seed template is exported."""
    await client.delete_project_template(seeded.template)


async def add_snapshot_host(client: AsyncRestClient, seeded: Seeded) -> None:
    """Change the seed project's graph between its two snapshots."""
    graph_api = _api(client, f'/project/{seeded.projects["internal"]}/graph')
    await client.http_client.post(f'{graph_api}/nodes', json=[{'ip': D.SNAPSHOT_ADDED_IP}])


async def prepare_issue_move(client: AsyncRestClient, seeded: Seeded) -> None:
    """Reuse the attachment project's slot for a destination with the default issue schema."""
    await client.delete_project(seeded.created['attachment_project'])
    project = await client.create_project({
        'name': f'{D.PREFIX} Move destination', 'group_id': seeded.groups['red'],
        'start_date': D.START, 'end_date': D.END,
    })
    seeded.created['move_target'] = project['projectId']


async def wait_for_issue_move(client: AsyncRestClient, seeded: Seeded) -> None:
    """Wait for the asynchronous move to reach the destination being recorded."""
    async with asyncio.timeout(10):
        while True:
            try:
                await client.get_issue(seeded.created['move_target'], seeded.created['issue_to_move'])
            except HiveRestError as error:
                if error.status_code != 404:
                    raise
                await asyncio.sleep(0.2)
            else:
                return


async def wait_for_inventory_task(client: AsyncRestClient, seeded: Seeded, task: str) -> None:
    await wait_for_task(lambda: client.get_project_task(seeded.created['move_target'], seeded.created[task]),
                        retry_not_found=True)


async def wait_for_app_task(client: AsyncRestClient, seeded: Seeded, task: str) -> None:
    await wait_for_task(lambda: client.get_project_task(seeded.projects['web'], seeded.created[task]),
                        retry_not_found=True)


async def keep_imported_app_uri(client: AsyncRestClient, seeded: Seeded, path: str) -> None:
    """Keep the UUID an import gave a URI: imports create new nodes."""
    page = await client.get_graph_app_uris(seeded.projects['web'], seeded.created['app_uuid'], order='fullPath')
    seeded.created['app_uri_imported'] = next(item['uuid'] for item in page['items'] if item['fullPath'] == path)


async def require_default_system_settings(client: AsyncRestClient, _: Seeded) -> None:
    settings = await client.get_system_settings()
    if settings.get('mfaRequired') or settings.get('maintenanceMode') or settings.get('maintenanceText'):
        raise RuntimeError('the system settings fixture re-applies the defaults on a clean local stand')


async def switch_to_seed_analyst(client: AsyncRestClient, _: Seeded) -> None:
    analyst = D.USERS['analyst']
    await client.disconnect()
    await client.connect(username=analyst['email'], password=analyst['password'])


async def seed_issue_import_schema(client: AsyncRestClient, seeded: Seeded) -> None:
    """Recreate the source definition removed by the earlier issue schema cases."""
    with ZipFile(io.BytesIO(seeded.artifacts['issues'])) as archive:
        schema = json.loads(archive.read('issue_schema.json'))
    fields = {name: schema[name] for name in ISSUE_SCHEMA_FIELDS if name in schema}
    restored = await client.create_issue_schema(fields)
    await client.set_project_issue_schema(seeded.created['attachment_project'], restored['id'])


async def wait_for_task(read_state: Callable[[], Awaitable[dict[str, Any]]], *, expected: str = 'SUCCESS',
                        retry_not_found: bool = False) -> None:
    """Wait for a seed artifact task before recording the result or imported records."""
    async with asyncio.timeout(10):
        while True:
            try:
                task = await read_state()
            except HiveRestError as error:
                if not retry_not_found or error.status_code != 404:
                    raise
                await asyncio.sleep(0.2)
                continue
            state = task['state']
            if state == expected:
                return
            if state in ('SUCCESS', 'FAILED', 'CANCELLED'):
                detail = task.get('exc_message') or task['taskId']
                kind = task.get('taskType', 'artifact')
                raise RuntimeError(f'Seed {kind} task ended in {state}, expected {expected}. {detail}')
            await asyncio.sleep(0.2)


def describe_error(exc: ClientError) -> str:
    lines = str(exc).splitlines()
    return ' | '.join(lines[:2])
