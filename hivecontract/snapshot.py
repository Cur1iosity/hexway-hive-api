"""Record live Hive answers as test fixtures.

``python -m hivecontract snapshot`` (local Hive only):

1. ``unseed`` + ``seed`` (:mod:`hivecontract.seed`) - known data;
2. the live scenarios (:data:`CASES`) run through the library's client
   (``AsyncRestClient``, the implementation behind both interfaces), with its HTTP
   client tapped to record each request and response;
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
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from hexway_hive_api import AsyncRestClient
from hexway_hive_api.rest.exceptions import HiveRestError
from hivecontract import normalize, schema_check, seed as seed_mod, seed_data as D
from hivecontract import spec as spec_mod
from hivecontract.replay import describe_request
from hivecontract.spec import Operation

FIXTURE_FORMAT = 1
MISSING_ID = '00000000-0000-4000-8000-000000000000'  # no project, template, user or group has this id
ZIP_ARTIFACTS = frozenset({
    'get_project_task_result', 'export_project_template', 'import_project_template', 'import_issues',
    'export_issue_template_pack', 'import_issue_template_pack', 'export_checklist_items', 'import_checklist_items',
    'get_component_task_result', 'import_component_values', 'import_graph_app_uris',
})
JSON_ARTIFACTS = frozenset({'export_component_settings', 'import_component_settings'})
BYTE_RESPONSES = ZIP_ARTIFACTS - {
    'import_project_template', 'import_issues', 'import_issue_template_pack', 'import_checklist_items',
    'import_component_values', 'import_graph_app_uris',
} | {'get_file', 'get_project_attachment', 'get_report_template', 'export_issues_csv', 'export_component_settings',
     'get_component_file', 'get_file_by_id'}


class DirtyStandError(RuntimeError):
    """The stand has data that is not ours."""


@dataclass
class Case:
    """One call of a client method in the snapshot."""

    call: str
    label: str
    args: Callable[[seed_mod.Seeded], Tuple[list, dict]]
    fails: bool = False  # Hive answers with an error status (recorded, replayed as HiveRestError)
    # Ids of the objects the call creates, kept for later cases: answer -> {handle in
    # ``Seeded.created``: id}.
    keep: Optional[Callable[[Any], Dict[str, str]]] = None
    prepare: Optional[Callable[[AsyncRestClient, seed_mod.Seeded], Awaitable[None]]] = None
    store_artifact: Optional[str] = None  # save a binary export for a later import case


# Reads first, writes last (they change the data the reads would see).
# Hive returns projects in no stable order unless ``order`` is given; the
# normalizer numbers ids by first appearance, so list cases sort by name.
CASES: List[Case] = [
    Case('connect', 'login', lambda s: ([], {})),
    Case('get_projects', 'all', lambda s: ([], {'order': 'projectName'})),
    Case('get_projects', 'page-of-2', lambda s: ([], {'offset': 0, 'limit': 2, 'order': 'projectName'})),
    Case('get_projects', 'search', lambda s: ([{'search': 'web'}], {})),
    Case('get_projects', 'archived-in-group',
         lambda s: ([{'isArchived': True, 'projectGroupIDs': [s.groups['red']]}], {})),
    Case('get_projects', 'name-and-custom-data',
         lambda s: ([{'projectName': {'ilike': 'pentest'}, 'data': {'budget': {'comparison': {'gte': 10000}}}}], {})),
    Case('get_projects', 'started-since', lambda s: ([{'projectStartDate': {'gte': D.START}}], {'order': 'projectName'})),
    Case('get_projects', 'no-match', lambda s: ([{'search': 'no such project'}], {})),
    Case('get_project', 'with-schema-and-data', lambda s: ([s.projects['web']], {})),
    Case('get_project', 'archived', lambda s: ([s.projects['archived']], {})),
    Case('get_project', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('ping', 'server', lambda s: ([], {})),
    Case('get_server_health', 'server', lambda s: ([], {})),
    Case('get_service_info', 'server', lambda s: ([], {})),
    Case('get_user_roles', 'server', lambda s: ([], {})),
    Case('get_transport_protocols', 'server', lambda s: ([], {})),
    Case('get_system_settings', 'server', lambda s: ([], {})),
    Case('get_license_info', 'server', lambda s: ([], {})),
    Case('get_license_counters', 'server', lambda s: ([], {})),
    Case('calculate_cvss', 'v3.1', lambda s: (['CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N'], {})),
    Case('calculate_cvss', 'invalid-vector', lambda s: (['not a CVSS vector'], {}), fails=True),
    Case('get_issues', 'three-issues', lambda s: ([s.projects['web']], {})),
    Case('get_issues', 'page-of-1', lambda s: ([s.projects['web']], {'offset': 1, 'limit': 1})),
    Case('get_issues', 'project-without-schema', lambda s: ([s.projects['internal']], {})),
    Case('get_issues', 'by-status', lambda s: ([s.projects['web']], {'filters': {'status': ['verified', 'draft']},
                                                                      'order': 'name'})),
    Case('get_issues', 'find-and-order', lambda s: ([s.projects['web']], {'filters': {'findFilter': 'cwe'},
                                                                           'order': ['status', 'name']})),
    Case('get_issues', 'by-asset-ip', lambda s: ([s.projects['web']], {'filters': {'ips': ['10.20.0.10']},
                                                                        'order': 'name'})),
    Case('get_issues', 'no-match', lambda s: ([s.projects['web']], {'filters': {'findFilter': 'no such issue'}})),
    Case('get_issues', 'unknown-project', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_issue', 'by-uuid', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']], {})),
    Case('get_issue', 'by-graph-id', lambda s: ([s.projects['web'], s.issues['sqli']['id']], {}), fails=True),
    Case('get_issue_uuids', 'three-issues', lambda s: ([s.projects['web']], {})),
    Case('get_issue_uuids', 'no-issues', lambda s: ([s.projects['archived']], {})),
    Case('get_issue_uuids', 'unknown-project', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_issue_ids', 'three-issues', lambda s: ([s.projects['web']], {})),
    Case('get_issue_ids', 'no-issues', lambda s: ([s.projects['archived']], {})),
    Case('get_issue_ids', 'unknown-project', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_issue_schemas', 'default-and-seed', lambda s: ([], {})),
    Case('get_issue_schema', 'seed', lambda s: ([s.issue_schema], {})),
    Case('get_issue_schema', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_issue_fields', 'all-schemas', lambda s: ([], {})),
    Case('get_project_issue_schema', 'seed-schema', lambda s: ([s.projects['web']], {})),
    Case('get_project_issue_schema', 'default', lambda s: ([s.projects['internal']], {})),
    Case('get_project_statuses', 'defaults', lambda s: ([s.projects['web']], {})),
    Case('get_all_issues', 'all', lambda s: ([], {'order': 'name'})),
    Case('get_all_issues', 'by-status', lambda s: ([], {'filters': {'status': ['verified']}})),
    Case('get_all_issues', 'page-of-2', lambda s: ([], {'limit': 2, 'order': 'name'})),
    Case('get_users', 'all', lambda s: ([], {'order': 'userName'})),
    Case('get_users', 'search', lambda s: ([], {'search': 'analyst'})),
    Case('get_users', 'admins', lambda s: ([], {'role': 'ADMIN'})),
    Case('get_users', 'unconfirmed', lambda s: ([], {'confirmed': False})),
    Case('get_user', 'seed-user', lambda s: ([s.users['analyst']], {})),
    Case('get_user', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_me', 'root', lambda s: ([], {})),
    Case('get_project_templates', 'all', lambda s: ([], {})),
    Case('get_project_templates', 'search', lambda s: ([], {'search': 'PROJECT Schema'})),
    Case('get_project_templates', 'page-of-1', lambda s: ([], {'limit': 1})),
    Case('get_project_templates', 'no-match', lambda s: ([], {'search': 'no such template'})),
    Case('get_project_template', 'with-schema', lambda s: ([s.template], {})),
    Case('get_project_template', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_project_fields', 'seed-template', lambda s: ([], {})),
    Case('get_groups', 'tree', lambda s: ([], {})),
    Case('get_group', 'with-member', lambda s: ([s.groups['red']], {})),
    Case('get_group', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_group_users', 'with-member', lambda s: ([s.groups['red']], {})),
    Case('get_group_users', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    # The analyst is a member of the web project's group, not of the project.
    Case('get_project_users', 'group-member-not-listed', lambda s: ([s.projects['web']], {})),
    Case('get_project_users', 'unknown-project', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_issue_status_changes', 'created-verified', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']], {})),
    Case('get_issue_status_changes', 'unknown-issue', lambda s: ([s.projects['web'], MISSING_ID], {})),
    Case('get_statuses', 'defaults', lambda s: ([], {})),
    Case('get_file', 'issue-evidence', lambda s: ([s.projects['web'], s.files['sqli']], {})),
    Case('get_project_pages_metadata', 'template-wiki', lambda s: ([s.projects['web']], {})),
    Case('get_project_page_metadata', 'issue-node', lambda s: ([s.projects['web'], s.issues['sqli']['id']], {})),
    Case('get_graph_hosts', 'ip-and-hostname', lambda s: ([s.projects['web']], {'start': 0, 'number': 20})),
    Case('get_graph_hosts', 'first-host', lambda s: ([s.projects['web']], {'start': 0, 'number': 1})),
    Case('get_graph_hosts', 'empty-project', lambda s: ([s.projects['archived']], {})),
    Case('search_graph_hosts', 'network-and-port',
         lambda s: ([s.projects['web'], 'ip == 10.20.0.0/24 and port == 443'], {'start': 0, 'number': 10})),
    Case('search_graph_hosts', 'no-match', lambda s: ([s.projects['web'], 'port == 8443'], {})),
    Case('search_graph_hosts', 'invalid-syntax', lambda s: ([s.projects['web'], 'port =='], {}), fails=True),
    Case('get_graph_nodes', 'mixed-node-types',
         lambda s: ([s.projects['web'], [s.graph['app']['id'], s.nodes['web'][1]['id'],
                                         s.graph['port']['id'], s.nodes['web'][0]['id']]], {})),
    Case('get_graph_nodes', 'empty-list', lambda s: ([s.projects['web'], []], {}), fails=True),
    Case('get_graph_nodes', 'unknown-node', lambda s: ([s.projects['web'], [2147483647]], {}), fails=True),
    Case('get_graph_node_neighbors', 'host-with-neighbors',
         lambda s: ([s.projects['web'], s.nodes['web'][0]['uuid']], {'depth': 1})),
    Case('get_graph_node_neighbors', 'host-only',
         lambda s: ([s.projects['web'], s.nodes['web'][0]['uuid']], {'depth': 0})),
    Case('get_graph_node_neighbors', 'unsupported-app-node',
         lambda s: ([s.projects['web'], s.graph['app']['uuid']], {'depth': 1}), fails=True),
    Case('get_graph_apps', 'one-app', lambda s: ([s.projects['web']], {})),
    Case('get_graph_apps', 'no-apps', lambda s: ([s.projects['internal']], {})),
    Case('get_graph_app_requests', 'uri-with-and-without-requests',
         lambda s: ([s.projects['web'], s.graph['app']['id']], {})),
    Case('get_graph_node_by_uuid', 'issue', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']], {})),
    Case('get_graph_node_by_uuid', 'application', lambda s: ([s.projects['web'], s.graph['app']['uuid']], {})),
    Case('get_graph_node_by_uuid', 'unknown-node', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_graph_node_counts', 'ports', lambda s: ([s.projects['web'], 'port'], {})),
    Case('get_graph_node_counts', 'ips-with-node-ids', lambda s: ([s.projects['web'], 'ip'], {})),
    Case('get_graph_node_counts', 'no-closed-ports', lambda s: ([s.projects['web'], 'closedPort'], {})),
    Case('get_graph_node_counts', 'unknown-label', lambda s: ([s.projects['web'], 'unknown'], {}), fails=True),
    Case('get_checklist_templates', 'empty', lambda s: ([], {})),
    Case('create_checklist_template', 'with-children', lambda s: ([D.CHECKLIST_TEMPLATE], {}),
         keep=lambda result: {'checklist_template': result['id']}),
    Case('get_checklist_templates', 'one-template', lambda s: ([], {})),
    Case('get_checklist_template', 'with-children', lambda s: ([s.created['checklist_template']], {})),
    Case('get_checklist_template', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('update_checklist_template', 'edit-description',
         lambda s: ([s.created['checklist_template'], {'description': 'Updated description'}], {})),
    Case('delete_checklist_template', 'created', lambda s: ([s.created['checklist_template']], {})),
    Case('get_checklist_status_templates', 'defaults', lambda s: ([], {})),
    Case('create_checklist_status_template', 'custom', lambda s: ([D.CHECKLIST_STATUS], {}),
         keep=lambda result: {'checklist_status_template': result['name']}),
    Case('update_checklist_status_template', 'rename',
         lambda s: ([s.created['checklist_status_template'], {'displayName': f'{D.PREFIX} Verified'}], {})),
    Case('get_checklist_status_templates', 'with-custom', lambda s: ([], {})),
    Case('delete_checklist_status_template', 'custom', lambda s: ([s.created['checklist_status_template']], {})),
    Case('get_project_checklist_statuses', 'defaults', lambda s: ([s.projects['web']], {})),
    Case('create_project_checklist_status', 'custom', lambda s: ([s.projects['web'], D.CHECKLIST_STATUS], {}),
         keep=lambda result: {'project_checklist_status': result['name']}),
    Case('update_project_checklist_status', 'rename',
         lambda s: ([s.projects['web'], s.created['project_checklist_status'],
                     {'displayName': f'{D.PREFIX} Verified'}], {})),
    Case('get_project_checklist_statuses', 'with-custom', lambda s: ([s.projects['web']], {})),
    Case('get_project_checklist', 'empty-project', lambda s: ([s.projects['internal']], {})),
    Case('get_project_checklist', 'object-view', lambda s: ([s.projects['web']], {'objView': True})),
    Case('create_checklist_items', 'two-items', lambda s: ([s.projects['web'], D.CHECKLIST_ITEMS], {}),
         keep=lambda items: {'checklist_item': str(items[0]['id']), 'checklist_uuid': items[0]['uuid'],
                             'checklist_other_item': str(items[1]['id'])}),
    Case('update_checklist_item', 'custom-status',
         lambda s: ([s.projects['web'], int(s.created['checklist_item']),
                     {'status': s.created['project_checklist_status']}], {})),
    Case('get_project_checklist_status_statistics', 'with-assigned-status', lambda s: ([s.projects['web']], {})),
    Case('update_checklist_item', 'complete',
         lambda s: ([s.projects['web'], int(s.created['checklist_item']), {'status': 'done', 'done': 'done'}], {})),
    Case('update_checklist_items', 'edit-description',
         lambda s: ([s.projects['web'], [{'id': int(s.created['checklist_item']),
                                         'checkmarkDescription': 'Scope confirmed'}]], {})),
    Case('link_checklist_issues', 'one-issue',
         lambda s: ([s.projects['web'], [s.created['checklist_uuid']], [s.issues['sqli']['uuid']]], {})),
    Case('get_project_checklist', 'with-issue-link', lambda s: ([s.projects['web']], {})),
    Case('unlink_checklist_issue', 'one-issue',
         lambda s: ([s.projects['web'], s.created['checklist_uuid'], s.issues['sqli']['uuid']], {})),
    Case('assign_checklist_items', 'to-owner',
         lambda s: ([s.projects['web'], [int(s.created['checklist_item'])], s.me], {})),
    Case('unassign_checklist_items', 'from-owner',
         lambda s: ([s.projects['web'], [int(s.created['checklist_item'])]], {})),
    Case('get_checklist_history', 'page-of-two',
         lambda s: ([s.projects['web'], s.created['checklist_uuid']], {'limit': 2, 'offset': 0})),
    Case('get_checklist_history', 'not-found', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_checklist_dashboard', 'fixed-period',
         lambda s: ([s.projects['web']], {'endDate': '2020-06-15', 'dayNumber': 2})),
    Case('delete_checklist_item', 'created', lambda s: ([s.projects['web'], int(s.created['checklist_item'])], {})),
    Case('delete_checklist_items', 'created',
         lambda s: ([s.projects['web'], [int(s.created['checklist_other_item'])]], {})),
    Case('delete_project_checklist_status', 'custom',
         lambda s: ([s.projects['web'], s.created['project_checklist_status']], {})),
    Case('update_project', 'rename-and-merge-data',
         lambda s: ([s.projects['web'], {'name': f'{D.PREFIX} Web application pentest (retest)',
                                         'data': {'budget': 15000}}], {})),
    Case('update_project', 'project-without-schema',
         lambda s: ([s.projects['internal'], {'description': 'Internal network, phase 2'}], {})),
    Case('update_issue', 'rename-and-rescore',
         lambda s: ([s.projects['web'], s.issues['sqli']['uuid'],
                     {'name': 'SQL injection in login form (confirmed)', 'criticalityScore': 3}], {})),
    Case('update_issue', 'status-and-description',
         lambda s: ([s.projects['web'], s.issues['sqli']['uuid'],
                     {'status': 'ready', 'generalDescription': 'The login form builds SQL from user input.'}], {})),
    Case('update_issue', 'one-custom-field',
         lambda s: ([s.projects['web'], s.issues['sqli']['uuid'], {'additionalFields': {'effort': 8}}], {})),
    Case('get_issue_status_changes', 'after-status-change',
         lambda s: ([s.projects['web'], s.issues['sqli']['uuid']], {})),
    Case('update_issues', 'two-issues',
         lambda s: ([s.projects['web'], [{'uuid': s.issues['xss']['uuid'], 'status': 'verified'},
                                         {'uuid': s.issues['tls']['uuid'], 'criticalityScore': 2}]], {})),
    # Not atomic: the first item is applied before Hive stops at the unknown one.
    Case('update_issues', 'stops-at-unknown-uuid',
         lambda s: ([s.projects['web'], [{'uuid': s.issues['xss']['uuid'], 'name': 'Reflected XSS in search (bulk)'},
                                         {'uuid': MISSING_ID, 'name': 'No such issue'}]], {}), fails=True),
    Case('get_issue', 'after-failed-bulk-update', lambda s: ([s.projects['web'], s.issues['xss']['uuid']], {})),
    Case('create_issues', 'two-with-fields',
         lambda s: ([s.projects['web'], [
             {'name': 'Open redirect in logout', 'status': 'draft', 'criticalityScore': 2, 'probabilityScore': 2,
              'weaknessType': 'CWE-601', 'hostnames': ['app.example.test'],
              'additionalFields': {'generalDescription': 'Redirects to any URL', 'environment': 'staging',
                                   'effort': 1}},
             {'name': 'Missing security headers'}]], {})),
    Case('create_issues', 'source-type', lambda s: ([s.projects['web'], [{'name': 'Imported finding'}]],
                                                    {'sourceType': 'Nessus'})),
    Case('create_issues', 'missing-name', lambda s: ([s.projects['web'], [{'status': 'draft'}]], {}), fails=True),
    Case('create_issues', 'unknown-project', lambda s: ([MISSING_ID, [{'name': 'Lost issue'}]], {}), fails=True),
    # The internal project has the default issue schema: Hive drops `effort`.
    Case('create_issue', 'field-not-in-schema',
         lambda s: ([s.projects['internal'], {'name': 'Weak password policy', 'additionalFields': {'effort': 3}}], {})),
    Case('delete_issue', 'by-uuid', lambda s: ([s.projects['web'], s.issues['tls']['uuid']], {})),
    Case('delete_issue', 'by-graph-id', lambda s: ([s.projects['web'], s.issues['xss']['id']], {}), fails=True),
    Case('delete_issues', 'by-graph-id', lambda s: ([s.projects['web'], [s.issues['xss']['id']]], {})),
    Case('delete_issues', 'uuid-instead-of-id', lambda s: ([s.projects['web'], [s.issues['sqli']['uuid']]], {}),
         fails=True),
    Case('delete_issues', 'issue-of-another-project', lambda s: ([s.projects['web'], [s.issues['smb']['id']]], {})),
    Case('get_issues', 'after-deletes', lambda s: ([s.projects['web']], {'order': 'name'})),
    Case('get_issues', 'other-project-kept', lambda s: ([s.projects['internal']], {'order': 'name'})),
    Case('update_project', 'set-scope', lambda s: ([s.projects['web'], {'projectScope': 'app.example.com'}], {})),
    Case('archive_project', 'internal', lambda s: ([s.projects['internal']], {})),
    Case('activate_project', 'internal', lambda s: ([s.projects['internal']], {})),
    Case('set_project_issue_schema', 'project-with-issues', lambda s: ([s.projects['web'], s.issue_schema], {}),
         fails=True),
    Case('set_project_issue_schema', 'project-without-issues',
         lambda s: ([s.projects['archived'], s.issue_schema], {})),
    Case('update_issue_schema', 'rename', lambda s: ([s.issue_schema, {'name': f'{D.PREFIX} Pentest issues v2',
                                                                       'description': 'Changed by the snapshot'}], {})),
    Case('create_issue_schema', 'minimal',
         lambda s: ([{'name': f'{D.PREFIX} Created schema', 'description': '', 'order': ['effort'],
                      'predefinedFieldsSettings': [],
                      'additionalFieldsSettings': [{'name': 'effort', 'displayName': 'Effort', 'type': 'INTEGER'}]}],
                    {})),
    Case('delete_issue_schema', 'seed', lambda s: ([s.issue_schema], {})),
    Case('delete_issue_schema', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('create_group', 'subgroup',
         lambda s: ([{'name': f'{D.PREFIX} Red Team web', 'parentId': s.groups['red'], 'description': 'Web testers'}],
                    {})),
    Case('create_group', 'unknown-parent', lambda s: ([{'name': f'{D.PREFIX} Lost', 'parentId': MISSING_ID}], {}),
         fails=True),
    Case('update_group', 'rename-and-describe',
         lambda s: ([s.groups['blue'], {'name': f'{D.PREFIX} Blue Team (internal)', 'description': 'Internal tests'}],
                    {})),
    Case('update_group', 'move', lambda s: ([s.groups['spare'], {'parentId': s.groups['blue']}], {})),
    Case('update_group', 'not-found', lambda s: ([MISSING_ID, {'name': 'No such group'}], {}), fails=True),
    Case('delete_group', 'empty', lambda s: ([s.groups['spare']], {})),
    Case('delete_group', 'with-projects', lambda s: ([s.groups['red']], {}), fails=True),
    Case('delete_group', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('add_group_users', 'edit-becomes-readonly',
         lambda s: ([s.groups['blue'], [{'userId': s.users['analyst'], 'permissionType': 'EDIT'}]], {})),
    Case('add_group_users', 'unknown-user',
         lambda s: ([s.groups['blue'], [{'userId': MISSING_ID, 'permissionType': 'READONLY'}]], {}), fails=True),
    Case('update_group_user', 'to-edit', lambda s: ([s.groups['blue'], s.users['analyst'], 'EDIT'], {})),
    Case('update_group_user', 'not-a-member', lambda s: ([s.groups['blue'], MISSING_ID, 'EDIT'], {}), fails=True),
    Case('remove_group_user', 'member', lambda s: ([s.groups['blue'], s.users['analyst']], {})),
    Case('remove_group_user', 'not-a-member', lambda s: ([s.groups['blue'], s.users['analyst']], {}), fails=True),
    Case('add_project_users', 'analyst-edit',
         lambda s: ([s.projects['internal'], [{'userId': s.users['analyst'], 'permissionType': 'EDIT'}]], {})),
    Case('add_project_users', 'bad-permission',
         lambda s: ([s.projects['internal'], [{'userId': s.users['analyst'], 'permissionType': 'ADMIN'}]], {}),
         fails=True),
    Case('get_project_users', 'with-added-member', lambda s: ([s.projects['internal']], {})),
    Case('update_project_user', 'to-owner', lambda s: ([s.projects['internal'], s.users['analyst'], 'OWNER'], {})),
    Case('remove_project_user', 'member', lambda s: ([s.projects['internal'], s.users['analyst']], {})),
    Case('remove_project_user', 'group-member-only', lambda s: ([s.projects['web'], s.users['analyst']], {}),
         fails=True),
    Case('remove_project_user', 'last-owner', lambda s: ([s.projects['web'], s.me], {}), fails=True),
    Case('move_projects', 'internal-to-red', lambda s: ([[s.projects['internal']], s.groups['red']], {})),
    Case('move_projects', 'unknown-project', lambda s: ([[MISSING_ID], s.groups['red']], {}), fails=True),
    # The stand's Hive edition allows 3 projects and the seed has 3: delete one before creating.
    Case('delete_project', 'archived', lambda s: ([s.projects['archived']], {})),
    Case('delete_project', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('create_project', 'data-without-template',
         lambda s: ([{'name': f'{D.PREFIX} No template', 'group_id': s.groups['blue'], 'data': {'budget': 1}}], {}),
         fails=True),
    Case('create_project', 'from-template-with-data',
         lambda s: ([{'name': f'{D.PREFIX} Created project', 'group_id': s.groups['blue'], 'start_date': D.START,
                      'end_date': D.END, 'description': 'Created by the snapshot', 'projectScope': '10.0.0.0/24',
                      'projectTemplateID': s.template, 'data': {'customer': 'Example Corp', 'budget': 5000}}], {}),
         keep=lambda project: {'created_project': project['projectId']}),
    # Permissions of a user in several projects (admin endpoints). Last: they leave the web
    # project without members.
    Case('add_user_to_projects', 'analyst-to-two',
         lambda s: ([s.users['analyst'], [s.projects['web'], s.projects['internal']], 'EDIT'], {})),
    Case('add_user_to_projects', 'changes-permission', lambda s: ([s.users['analyst'], [s.projects['web']], 'OWNER'], {})),
    Case('add_user_to_projects', 'unknown-project',
         lambda s: ([s.users['analyst'], [s.projects['internal'], MISSING_ID], 'READONLY'], {}), fails=True),
    Case('get_user_projects', 'member-of-two', lambda s: ([s.users['analyst']], {})),
    Case('get_user_projects', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('remove_user_from_projects', 'from-internal', lambda s: ([s.users['analyst'], [s.projects['internal']]], {})),
    Case('remove_user_from_projects', 'not-a-member', lambda s: ([s.users['analyst'], [s.projects['internal']]], {})),
    Case('add_users_to_projects', 'two-users',
         lambda s: ([[s.users['analyst'], s.me], [s.projects['internal']], 'OWNER'], {})),
    Case('add_users_to_projects', 'unknown-user',
         lambda s: ([[s.users['analyst'], MISSING_ID], [s.projects['web']], 'READONLY'], {}), fails=True),
    # Unlike remove_project_user, this removes the last owner: the web project ends with no members.
    Case('remove_user_from_projects', 'owner', lambda s: ([s.users['analyst'], [s.projects['web']]], {})),
    Case('remove_user_from_projects', 'last-owner', lambda s: ([s.me, [s.projects['web']]], {})),
    Case('get_project_users', 'no-members-left', lambda s: ([s.projects['web']], {})),
    # Users (admin). The stand's edition allows 3 users: root, the analyst and one more.
    Case('create_user', 'without-role',
         lambda s: ([{'userName': f'{D.PREFIX} Contractor', 'userEmail': f'{D.PREFIX}.contractor@example.invalid',
                      'userPassword': 'Seed-Contractor-Passw0rd!'}], {}),
         keep=lambda user: {'user': user['userId']}),
    Case('create_user', 'edition-limit',
         lambda s: ([{'userName': f'{D.PREFIX} One too many', 'userEmail': f'{D.PREFIX}.extra@example.invalid',
                      'userPassword': 'Seed-Extra-Passw0rd!'}], {}), fails=True),
    Case('create_user', 'bad-email',
         lambda s: ([{'userName': f'{D.PREFIX} Bad', 'userEmail': 'not-an-email', 'userPassword': 'Seed-Bad-Passw0rd!'}],
                    {}), fails=True),
    Case('update_user', 'rename-and-role',
         lambda s: ([s.created['user'], {'userName': f'{D.PREFIX} Contractor (read only)', 'role': 'READONLY',
                                        'additionalInfo': 'External contractor'}], {})),
    Case('update_user', 'email-taken',
         lambda s: ([s.created['user'], {'userEmail': D.USERS['analyst']['email']}], {}), fails=True),
    Case('update_user', 'unknown-field', lambda s: ([s.created['user'], {'login': 'contractor'}], {}), fails=True),
    Case('update_user', 'not-found', lambda s: ([MISSING_ID, {'userName': 'No such user'}], {}), fails=True),
    Case('confirm_user', 'revoke', lambda s: ([s.created['user']], {'confirmed': False})),
    Case('confirm_user', 'confirm', lambda s: ([s.created['user']], {})),
    Case('confirm_user', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('block_users', 'one', lambda s: ([[s.created['user']]], {})),
    Case('block_users', 'already-blocked', lambda s: ([[s.created['user']]], {}), fails=True),
    Case('get_user', 'blocked', lambda s: ([s.created['user']], {})),
    Case('unblock_users', 'one', lambda s: ([[s.created['user']]], {})),
    Case('unblock_users', 'already-active', lambda s: ([[s.created['user']]], {}), fails=True),
    Case('block_users', 'unknown-user', lambda s: ([[MISSING_ID]], {}), fails=True),
    Case('delete_user', 'created', lambda s: ([s.created['user']], {})),
    Case('delete_user', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    # Saved filters: queries of the project search bar in the web UI.
    Case('get_saved_filters', 'none-yet', lambda s: ([], {})),
    Case('create_saved_filter', 'user',
         lambda s: ([{'filterName': f'{D.PREFIX} Web server', 'filterText': 'ip == "10.20.0.10"',
                      'userFilter': True}], {}),
         keep=lambda answer: {'user_filter': answer['userFilter']['filterUuid']}),
    Case('create_saved_filter', 'library-and-project',
         lambda s: ([{'filterName': f'{D.PREFIX} HTTPS', 'filterText': 'port == 443', 'libraryFilter': True,
                      'projectFilter': True, 'projectUuid': s.projects['web']}], {}),
         keep=lambda answer: {'library_filter': answer['libraryFilter']['filterUuid'],
                              'project_filter': answer['projectFilter']['filterUuid']}),
    Case('create_saved_filter', 'no-kind',
         lambda s: ([{'filterName': f'{D.PREFIX} Nowhere', 'filterText': 'port == 22'}], {})),
    Case('create_saved_filter', 'project-without-id',
         lambda s: ([{'filterName': f'{D.PREFIX} Lost', 'filterText': 'port == 22', 'projectFilter': True}], {}),
         fails=True),
    Case('create_saved_filter', 'unknown-project',
         lambda s: ([{'filterName': f'{D.PREFIX} Lost', 'filterText': 'port == 22', 'projectFilter': True,
                      'projectUuid': MISSING_ID}], {}), fails=True),
    Case('create_saved_filter', 'without-name', lambda s: ([{'filterText': 'port == 22', 'userFilter': True}], {}),
         fails=True),
    Case('get_saved_filters', 'library-and-user', lambda s: ([], {})),
    Case('get_saved_filters', 'with-project', lambda s: ([s.projects['web']], {})),
    Case('get_saved_filters', 'project-only', lambda s: ([s.projects['web']], {'library': False, 'user': False})),
    Case('get_saved_filters', 'other-project', lambda s: ([s.projects['internal']], {'library': False, 'user': False})),
    Case('get_saved_filters', 'project-kind-without-project', lambda s: ([], {'project': True}), fails=True),
    Case('get_saved_filter', 'user', lambda s: ([s.created['user_filter']], {})),
    Case('get_saved_filter', 'project', lambda s: ([s.created['project_filter']], {})),
    Case('get_saved_filter', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('update_saved_filter', 'rename',
         lambda s: ([s.created['user_filter'], {'filterName': f'{D.PREFIX} Web'}], {})),
    Case('update_saved_filter', 'text',
         lambda s: ([s.created['library_filter'], {'filterText': 'port == 443 or port == 8443'}], {})),
    Case('update_saved_filter', 'unknown-key', lambda s: ([s.created['project_filter'], {'shared': True}], {})),
    Case('update_saved_filter', 'not-found', lambda s: ([MISSING_ID, {'filterName': 'No such filter'}], {}),
         fails=True),
    Case('delete_saved_filter', 'user', lambda s: ([s.created['user_filter']], {})),
    Case('delete_saved_filter', 'library', lambda s: ([s.created['library_filter']], {})),
    Case('delete_saved_filter', 'project', lambda s: ([s.created['project_filter']], {})),
    Case('delete_saved_filter', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_saved_filters', 'after-deletes', lambda s: ([s.projects['web']], {})),
    # Issue statuses. A project gets a copy of the global statuses when it is created.
    Case('create_status', 'custom',
         lambda s: ([{'name': f'{D.STATUS_PREFIX}waiting_vendor', 'displayName': 'Waiting for vendor',
                      'listOrder': 6, 'color': '#5C6BC0', 'icon': '$common-poker-face'}], {})),
    Case('create_status', 'name-taken',
         lambda s: ([{'name': 'draft', 'displayName': 'Draft again', 'listOrder': 7, 'color': '#5C6BC0',
                      'icon': '$common-ghost'}], {}), fails=True),
    Case('create_status', 'bad-values',
         lambda s: ([{'name': 'Waiting vendor', 'displayName': 'Waiting vendor', 'listOrder': 7, 'color': 'blue',
                      'icon': 'clock'}], {}), fails=True),
    Case('create_status', 'without-name',
         lambda s: ([{'displayName': 'No name', 'listOrder': 7, 'color': '#5C6BC0', 'icon': '$common-ghost'}], {}),
         fails=True),
    Case('get_statuses', 'with-custom', lambda s: ([], {})),
    Case('get_project_statuses', 'project-created-before', lambda s: ([s.projects['web']], {})),
    Case('update_status', 'rename-and-move',
         lambda s: ([f'{D.STATUS_PREFIX}waiting_vendor', {'displayName': 'Waiting for the vendor', 'listOrder': 7}],
                    {})),
    Case('update_status', 'system', lambda s: (['draft', {'displayName': 'Draft'}], {})),
    Case('update_status', 'not-found', lambda s: ([f'{D.STATUS_PREFIX}missing', {'displayName': 'Missing'}], {}),
         fails=True),
    Case('delete_status', 'custom', lambda s: ([f'{D.STATUS_PREFIX}waiting_vendor'], {})),
    Case('delete_status', 'system', lambda s: (['draft'], {}), fails=True),
    Case('delete_status', 'not-found', lambda s: ([f'{D.STATUS_PREFIX}missing'], {}), fails=True),
    Case('create_project_status', 'custom',
         lambda s: ([s.projects['web'], {'name': f'{D.STATUS_PREFIX}accepted_risk', 'displayName': 'Accepted risk',
                                         'listOrder': 6, 'color': '#8D6E63', 'icon': '$common-cool-face'}], {})),
    Case('create_project_status', 'name-taken',
         lambda s: ([s.projects['web'], {'name': 'draft', 'displayName': 'Draft again', 'listOrder': 7,
                                         'color': '#8D6E63', 'icon': '$common-ghost'}], {}), fails=True),
    Case('create_project_status', 'unknown-project',
         lambda s: ([MISSING_ID, {'name': f'{D.STATUS_PREFIX}lost', 'displayName': 'Lost', 'listOrder': 6,
                                  'color': '#8D6E63', 'icon': '$common-ghost'}], {}), fails=True),
    Case('get_project_statuses', 'with-custom', lambda s: ([s.projects['web']], {})),
    Case('get_project_statuses', 'other-project', lambda s: ([s.projects['internal']], {})),
    Case('update_project_status', 'recolor',
         lambda s: ([s.projects['web'], f'{D.STATUS_PREFIX}accepted_risk', {'color': '#6D4C41'}], {})),
    Case('update_project_status', 'not-found',
         lambda s: ([s.projects['web'], f'{D.STATUS_PREFIX}missing', {'displayName': 'Missing'}], {}), fails=True),
    Case('update_issue', 'project-status',
         lambda s: ([s.projects['web'], s.issues['sqli']['uuid'], {'status': f'{D.STATUS_PREFIX}accepted_risk'}], {})),
    Case('update_issue', 'status-not-in-project',
         lambda s: ([s.projects['internal'], s.issues['smb']['uuid'], {'status': f'{D.STATUS_PREFIX}accepted_risk'}],
                    {}), fails=True),
    Case('delete_project_status', 'in-use', lambda s: ([s.projects['web'], f'{D.STATUS_PREFIX}accepted_risk'], {}),
         fails=True),
    Case('update_issue', 'back-to-ready',
         lambda s: ([s.projects['web'], s.issues['sqli']['uuid'], {'status': 'ready'}], {})),
    Case('delete_project_status', 'custom', lambda s: ([s.projects['web'], f'{D.STATUS_PREFIX}accepted_risk'], {})),
    Case('delete_project_status', 'system', lambda s: ([s.projects['web'], 'draft'], {}), fails=True),
    # Issue templates and their packs. The pack named "default" always exists.
    Case('get_issue_template_packs', 'default-only', lambda s: ([], {})),
    Case('get_issue_templates', 'none-yet', lambda s: ([], {})),
    Case('create_issue_template_pack', 'minimal', lambda s: ([{'name': f'{D.PREFIX} Web findings'}], {}),
         keep=lambda pack: {'pack': pack['id']}),
    Case('create_issue_template_pack', 'name-taken', lambda s: ([{'name': f'{D.PREFIX} Web findings'}], {}),
         keep=lambda pack: {'pack_renamed': pack['id']}),
    Case('create_issue_template_pack', 'with-details',
         lambda s: ([{'name': f'{D.PREFIX} Network findings', 'description': 'Internal network tests',
                      'version': '2.1.0', 'locale': 'en', 'author': 'Blue Team'}], {}),
         keep=lambda pack: {'pack_detailed': pack['id']}),
    Case('create_issue_template_pack', 'without-name', lambda s: ([{'description': 'No name'}], {}), fails=True),
    Case('get_issue_template_pack', 'created', lambda s: ([s.created['pack']], {})),
    Case('get_issue_template_pack', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('update_issue_template_pack', 'rename-and-version',
         lambda s: ([s.created['pack'], {'name': f'{D.PREFIX} Web application findings', 'version': '1.1.0'}], {})),
    Case('update_issue_template_pack', 'not-found', lambda s: ([MISSING_ID, {'version': '9.9.9'}], {}), fails=True),
    Case('create_pack_issue_template', 'with-custom-field',
         lambda s: ([s.created['pack'], {
             'name': f'{D.PREFIX} SQL injection', 'keyWords': 'sqli,web',
             'templateFields': {'name': 'SQL injection', 'weaknessType': 'CWE-89', 'criticalityScore': 4,
                                'generalDescription': 'User input reaches an SQL query.', 'effort': 8},
             'templateSchema': {'effort': {'displayName': 'Effort, hours', 'type': 'INTEGER'}}}], {}),
         keep=lambda template: {'template': template['id']}),
    Case('create_pack_issue_template', 'schema-field-without-value',
         lambda s: ([s.created['pack'], {'name': f'{D.PREFIX} Broken', 'templateFields': {'name': 'Broken'},
                                         'templateSchema': {'effort': {'displayName': 'Effort', 'type': 'INTEGER'}}}],
                    {}), fails=True),
    Case('create_pack_issue_template', 'bad-field-type',
         lambda s: ([s.created['pack'], {'name': f'{D.PREFIX} Broken', 'templateFields': {'effort': 1},
                                         'templateSchema': {'effort': {'displayName': 'Effort', 'type': 'NUMBER'}}}],
                    {}), fails=True),
    Case('create_pack_issue_template', 'unknown-pack',
         lambda s: ([MISSING_ID, {'name': f'{D.PREFIX} Lost', 'templateFields': {}, 'templateSchema': {}}], {}),
         fails=True),
    Case('create_issue_template', 'default-pack',
         lambda s: ([{'name': f'{D.PREFIX} Missing security headers', 'templateFields': {
             'name': 'Missing security headers', 'weaknessType': 'CWE-693'}, 'templateSchema': {}}], {}),
         keep=lambda template: {'default_template': template['id'], 'default_pack': template['packId']}),
    Case('create_issue_template', 'without-fields', lambda s: ([{'name': f'{D.PREFIX} Empty'}], {}), fails=True),
    Case('get_issue_templates', 'two-packs', lambda s: ([], {})),
    Case('get_issue_template_packs', 'with-created', lambda s: ([], {})),
    Case('get_pack_issue_templates', 'created-pack', lambda s: ([s.created['pack']], {})),
    Case('get_pack_issue_templates', 'empty-pack', lambda s: ([s.created['pack_detailed']], {})),
    Case('get_pack_issue_templates', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_issue_template', 'in-pack', lambda s: ([s.created['pack'], s.created['template']], {})),
    Case('get_issue_template', 'other-pack', lambda s: ([s.created['default_pack'], s.created['template']], {}),
         fails=True),
    Case('get_issue_template_fields', 'custom-field', lambda s: ([], {})),
    Case('update_issue_template', 'rename-and-keywords',
         lambda s: ([s.created['pack'], s.created['template'],
                     {'name': f'{D.PREFIX} SQL injection (login)', 'keyWords': 'sqli,web,auth'}], {})),
    Case('update_issue_template', 'clear-keywords',
         lambda s: ([s.created['pack'], s.created['template'], {'keyWords': None}], {})),
    Case('update_issue_template', 'not-found', lambda s: ([s.created['pack'], MISSING_ID, {'name': 'No such'}], {}),
         fails=True),
    Case('delete_issue_template', 'default-pack',
         lambda s: ([s.created['default_pack'], s.created['default_template']], {})),
    Case('delete_issue_template', 'not-found', lambda s: ([s.created['pack'], MISSING_ID], {}), fails=True),
    Case('delete_issue_template_pack', 'with-template', lambda s: ([s.created['pack']], {})),
    Case('get_issue_template', 'pack-deleted', lambda s: ([s.created['pack'], s.created['template']], {}),
         fails=True),
    Case('delete_issue_template_pack', 'name-taken', lambda s: ([s.created['pack_renamed']], {})),
    Case('delete_issue_template_pack', 'with-details', lambda s: ([s.created['pack_detailed']], {})),
    Case('delete_issue_template_pack', 'default', lambda s: ([s.created['default_pack']], {}), fails=True),
    Case('delete_issue_template_pack', 'not-found', lambda s: ([MISSING_ID], {}), fails=True),
    # The change history of the issue the cases above changed most.
    Case('get_issue_history', 'all', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']], {})),
    Case('get_issue_history', 'page-of-2', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']],
                                                      {'offset': 1, 'limit': 2})),
    Case('get_issue_history', 'created', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']],
                                                    {'actionType': 'CREATE'})),
    Case('get_issue_history', 'with-changes', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']],
                                                         {'withTrackableChanges': True})),
    Case('get_issue_history', 'without-changes', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']],
                                                            {'withTrackableChanges': False})),
    Case('get_issue_history', 'unknown-action', lambda s: ([s.projects['web'], s.issues['sqli']['uuid']],
                                                           {'actionType': 'DELETE'}), fails=True),
    Case('get_issue_history', 'unknown-issue', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_issue_history', 'unknown-project', lambda s: ([MISSING_ID, s.issues['sqli']['uuid']], {}), fails=True),
    Case('get_component_settings', 'empty', lambda s: ([], {})),
    Case('create_component_settings', 'integer-and-boolean-fields', lambda s: ([D.COMPONENT_SETTINGS], {}),
         keep=lambda result: {'component_settings': result['id']}),
    Case('get_component_settings', 'with-custom-definition', lambda s: ([], {})),
    Case('update_component_settings', 'edit-description-keep-fields',
         lambda s: ([s.created['component_settings'], dict(D.COMPONENT_SETTINGS, description='Updated inventory')],
                    {})),
    Case('get_component_values', 'empty', lambda s: ([s.created['component_settings']], {})),
    Case('create_component_value', 'invalid-integer',
         lambda s: ([s.created['component_settings'], {'name': 'Invalid', 'fieldsValue': {'count': 'twelve'}}], {}),
         fails=True),
    Case('create_component_value', 'integer-and-boolean',
         lambda s: ([s.created['component_settings'], D.COMPONENT_VALUE], {}),
         keep=lambda result: {'component_value': result['id']}),
    Case('get_component_values', 'scoped-to-definition', lambda s: ([s.created['component_settings']], {})),
    Case('get_component_values', 'unknown-definition', lambda s: ([MISSING_ID], {}), fails=True),
    Case('update_component_value', 'change-saved-fields',
         lambda s: ([s.created['component_settings'], s.created['component_value'],
                     {'fieldsValue': {'count': 15, 'enabled': False}}], {})),
    Case('delete_component_value', 'created',
         lambda s: ([s.created['component_settings'], s.created['component_value']], {})),
    Case('get_component_values', 'after-delete', lambda s: ([s.created['component_settings']], {})),
    Case('delete_component_settings', 'created', lambda s: ([s.created['component_settings']], {})),
    Case('delete_project_component_value', 'missing-project-value',
         lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_project_pages', 'all', lambda s: ([s.projects['web']], {})),
    Case('get_project_pages', 'first-page',
         lambda s: ([s.projects['web']], {'offset': 0, 'limit': 1, 'order': 'desc'})),
    Case('get_project_pages', 'second-page',
         lambda s: ([s.projects['web']], {'offset': 1, 'limit': 1, 'order': 'desc'})),
    Case('get_project_pages', 'by-child-name', lambda s: ([s.projects['web'], {'findFilter': 'contacts'}], {})),
    Case('get_project_pages', 'by-page-text', lambda s: ([s.projects['web'], {'findFilter': 'weekdays'}], {})),
    Case('get_project_pages', 'no-match', lambda s: ([s.projects['web'], {'findFilter': 'no such page'}], {})),
    Case('get_project_pages', 'unknown-project', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_project_page_metadata', 'wiki-page', lambda s: ([s.projects['web'], s.wiki_page['id']], {})),
    Case('get_wiki_page_history', 'first-page',
         lambda s: ([s.projects['web'], s.wiki_page['uuid']], {'offset': 0, 'limit': 1, 'withTrackableChanges': True})),
    Case('get_wiki_page_history', 'second-page',
         lambda s: ([s.projects['web'], s.wiki_page['uuid']], {'offset': 1, 'limit': 1})),
    Case('get_wiki_page_history', 'created',
         lambda s: ([s.projects['web'], s.wiki_page['uuid']], {'actionType': 'CREATE'})),
    Case('get_wiki_page_history', 'without-changes',
         lambda s: ([s.projects['web'], s.wiki_page['uuid']], {'actionType': 'EDIT', 'withTrackableChanges': False})),
    Case('get_wiki_page_history', 'unknown-page', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_project_dashboard', 'seed-issues', lambda s: ([s.projects['web']], {})),
    Case('get_project_dashboard', 'unknown-project', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_project_feed', 'issue-activity',
         lambda s: ([s.projects['web']], {'entityUuid': s.issues['sqli']['uuid'], 'action': ['add', 'edit'],
                                          'start': 0, 'number': 2})),
    Case('get_project_feed', 'second-page',
         lambda s: ([s.projects['web']], {'entityUuid': s.issues['sqli']['uuid'], 'action': ['add', 'edit'],
                                          'start': 2, 'number': 2})),
    Case('get_project_feed', 'unknown-project', lambda s: ([MISSING_ID], {})),
    Case('get_project_tasks', 'saved-task', lambda s: ([s.projects['web']], {'start': 0, 'number': 1})),
    Case('get_project_tasks', 'no-tasks', lambda s: ([s.projects['internal']], {})),
    Case('get_project_task', 'saved-task', lambda s: ([s.projects['web'], s.project_task], {})),
    Case('get_project_task', 'unknown-task', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_project_users_timeline', 'membership-events', lambda s: ([s.projects['internal']], {})),
    Case('get_project_users_timeline', 'no-members', lambda s: ([s.projects['web']], {})),
    Case('get_user_feed', 'filtered-page',
         lambda s: ([s.me, {'projectId': [s.projects['web']], 'entityUuid': s.issues['sqli']['uuid'],
                            'action': ['add']}], {'offset': 0, 'limit': 1})),
    Case('get_user_feed', 'no-match',
         lambda s: ([s.me, {'projectId': [s.projects['web']], 'entityUuid': MISSING_ID}], {})),
    Case('get_notifications', 'empty', lambda s: ([], {})),
    Case('mark_notification_read', 'unknown-notification', lambda s: ([MISSING_ID], {}), fails=True),
    Case('get_notification_settings', 'current', lambda s: ([], {})),
    Case('update_notification_settings', 'keep-current-enabled',
         lambda s: ([{'enabled': s.notification_settings['enabled']}], {})),
    Case('get_project_attachment', 'from-file-field',
         lambda s: ([s.created['attachment_project'], s.created['project_attachment']], {}),
         prepare=seed_mod.seed_project_attachment),
    Case('get_project_attachment', 'missing-attachment',
         lambda s: ([s.created['attachment_project'], MISSING_ID], {}), fails=True),
    Case('upload_file', 'raw-bytes', lambda s: ([s.projects['web'], D.RAW_FILE], {})),
    Case('upload_file_node', 'json-file',
         lambda s: ([s.projects['web'], s.issues['sqli']['id'], D.GRAPH_FILE_NAME, D.GRAPH_FILE],
                    {'caption': 'Review notes', 'content_type': 'application/json'}),
         keep=lambda file: {'graph_file': file['uuid']}),
    Case('get_file', 'uploaded-json', lambda s: ([s.projects['web'], s.created['graph_file']], {})),
    Case('create_component_settings', 'artifact-definition', lambda s: ([D.COMPONENT_SETTINGS], {}),
         keep=lambda settings: {'artifact_component': settings['id']}),
    Case('create_component_value', 'artifact-value',
         lambda s: ([s.created['artifact_component'], D.COMPONENT_VALUE], {}),
         keep=lambda value: {'artifact_value': value['id']}),
    Case('export_component_values', 'one-value', lambda s: ([s.created['artifact_component']], {}),
         keep=lambda task: {'component_export_task': task['taskId']}),
    Case('upload_report_template', 'fictional-docx', lambda s: ([D.REPORT_TEMPLATE_NAME, D.report_template()], {})),
    Case('get_report_templates', 'with-uploaded-template', lambda s: ([], {})),
    Case('get_report_template', 'fictional-docx', lambda s: ([D.REPORT_TEMPLATE_NAME], {})),
    Case('delete_report_template', 'fictional-docx', lambda s: ([D.REPORT_TEMPLATE_NAME], {})),
    Case('get_report_template', 'missing-template', lambda s: ([D.REPORT_TEMPLATE_NAME], {}), fails=True),
    Case('get_issues_csv_metadata', 'dialects', lambda s: ([], {})),
    Case('export_issues_csv', 'one-issue',
         lambda s: ([s.projects['web'], {'issues': [s.issues['sqli']['uuid']], 'dialect': 'EXCEL'}], {})),
    Case('export_issues', 'one-issue', lambda s: ([s.projects['web'], [s.issues['sqli']['uuid']]], {})),
    Case('get_project_task_result', 'issue-archive', lambda s: ([s.projects['web'], s.project_task], {}),
         store_artifact='issues'),
    Case('get_project_task_result', 'missing-task', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('import_issues', 'round-trip',
         lambda s: ([s.created['attachment_project'], 'issues.zip', s.artifacts['issues']],
                    {'preserve_statuses': False, 'skip_duplicate_issues': True}),
         prepare=seed_mod.seed_issue_import_schema,
         keep=lambda task: {'issue_import_task': task['taskId']}),
    Case('import_issues', 'different-existing-schema',
         lambda s: ([s.projects['internal'], 'issues.zip', s.artifacts['issues']], {}),
         keep=lambda task: {'rejected_issue_import_task': task['taskId']}),
    Case('export_checklist_items', 'seed-tree', lambda s: ([s.projects['web'], [s.checklist_root]], {}),
         store_artifact='checklists'),
    Case('import_checklist_items', 'round-trip', lambda s: ([s.projects['internal'], s.artifacts['checklists']], {}),
         keep=lambda task: {'checklist_import_task': task['taskId']}),
    Case('create_issue_template_pack', 'artifact-pack', lambda s: ([D.ARTIFACT_PACK], {}),
         keep=lambda pack: {'artifact_pack': pack['id']}),
    Case('create_pack_issue_template', 'artifact-template',
         lambda s: ([s.created['artifact_pack'], {'name': f'{D.PREFIX} Archive example',
                                                 'templateFields': {'name': 'Fictional finding'},
                                                 'templateSchema': {}}], {}),
         keep=lambda item: {'artifact_template': item['id']}),
    Case('export_issue_template_pack', 'one-template',
         lambda s: ([dict(D.ARTIFACT_PACK, id=s.created['artifact_pack'],
                          templates=[{'id': s.created['artifact_template'], 'packId': s.created['artifact_pack']}])],
                    {}), store_artifact='issue_pack'),
    Case('delete_issue_template_pack', 'artifact-pack', lambda s: ([s.created['artifact_pack']], {})),
    Case('import_issue_template_pack', 'round-trip', lambda s: ([s.artifacts['issue_pack']], {})),
    Case('get_component_task', 'value-export',
         lambda s: ([s.created['artifact_component'], s.created['component_export_task']], {}),
         prepare=lambda c, s: seed_mod.wait_for_task(
             lambda: c.get_component_task(s.created['artifact_component'], s.created['component_export_task']))),
    Case('get_component_task_result', 'value-archive',
         lambda s: ([s.created['artifact_component'], s.created['component_export_task']], {}),
         store_artifact='component_values'),
    Case('get_component_task_result', 'missing-task',
         lambda s: ([s.created['artifact_component'], MISSING_ID], {}), fails=True),
    Case('delete_component_value', 'before-value-import',
         lambda s: ([s.created['artifact_component'], s.created['artifact_value']], {})),
    Case('import_component_values', 'round-trip',
         lambda s: ([s.created['artifact_component'], 'values.zip', s.artifacts['component_values']], {}),
         keep=lambda task: {'component_import_task': task['taskId']}),
    Case('get_issues', 'after-artifact-import', lambda s: ([s.created['attachment_project']], {'order': 'name'}),
         prepare=lambda c, s: seed_mod.wait_for_task(
             lambda: c.get_project_task(s.created['attachment_project'], s.created['issue_import_task']))),
    Case('get_project_task', 'different-existing-schema',
         lambda s: ([s.projects['internal'], s.created['rejected_issue_import_task']], {}),
         prepare=lambda c, s: seed_mod.wait_for_task(
             lambda: c.get_project_task(s.projects['internal'], s.created['rejected_issue_import_task']),
             expected='FAILED')),
    Case('get_project_checklist', 'after-artifact-import', lambda s: ([s.projects['internal']], {}),
         prepare=lambda c, s: seed_mod.wait_for_task(
             lambda: c.get_project_task(s.projects['internal'], s.created['checklist_import_task']))),
    Case('get_component_values', 'after-artifact-import', lambda s: ([s.created['artifact_component']], {}),
         keep=lambda values: {'restored_artifact_value': values[0]['id']},
         prepare=lambda c, s: seed_mod.wait_for_task(
             lambda: c.get_component_task(s.created['artifact_component'], s.created['component_import_task']))),
    Case('export_component_settings', 'one-definition', lambda s: ([[s.created['artifact_component']]], {}),
         store_artifact='component_settings'),
    Case('delete_component_value', 'after-value-import',
         lambda s: ([s.created['artifact_component'], s.created['restored_artifact_value']], {})),
    Case('delete_component_settings', 'before-definition-import', lambda s: ([s.created['artifact_component']], {})),
    Case('import_component_settings', 'round-trip',
         lambda s: (['definitions.json', s.artifacts['component_settings']], {})),
    Case('export_project_template', 'seed-template', lambda s: ([s.template], {}), store_artifact='project_template'),
    Case('create_project_template', 'draft', lambda s: ([D.PROJECT_TEMPLATE_DRAFT], {}),
         keep=lambda result: {'draft_template': result['id']}, prepare=seed_mod.remove_seed_template),
    Case('update_project_template', 'edit-description',
         lambda s: ([s.created['draft_template'], {'description': 'Updated description'}], {})),
    Case('get_project_template', 'updated-draft', lambda s: ([s.created['draft_template']], {})),
    Case('delete_project_template', 'draft', lambda s: ([s.created['draft_template']], {})),
    Case('get_project_template', 'deleted-draft', lambda s: ([s.created['draft_template']], {}), fails=True),
    Case('update_project_template', 'unknown-template',
         lambda s: ([MISSING_ID, {'description': 'Updated description'}], {}), fails=True),
    Case('delete_project_template', 'unknown-template', lambda s: ([MISSING_ID], {}), fails=True),
    Case('import_project_template', 'round-trip', lambda s: (['template.zip', s.artifacts['project_template']], {})),
    Case('get_project_snapshots', 'empty', lambda s: ([s.projects['internal']], {})),
    Case('create_project_snapshot', 'baseline', lambda s: ([s.projects['internal']], D.GRAPH_SNAPSHOTS['baseline']),
         keep=lambda result: {'baseline_snapshot': result['id']}),
    Case('create_project_snapshot', 'retest', lambda s: ([s.projects['internal']], D.GRAPH_SNAPSHOTS['retest']),
         prepare=seed_mod.add_snapshot_host, keep=lambda result: {'retest_snapshot': result['id']}),
    Case('get_project_snapshots', 'saved-snapshots', lambda s: ([s.projects['internal']], {})),
    Case('get_project_snapshot', 'baseline',
         lambda s: ([s.projects['internal'], s.created['baseline_snapshot']], {})),
    Case('get_project_snapshot', 'unknown-snapshot', lambda s: ([s.projects['internal'], MISSING_ID], {}), fails=True),
    Case('compare_project_snapshots', 'saved-states',
         lambda s: ([s.projects['internal'], s.created['baseline_snapshot'], s.created['retest_snapshot']], {})),
    Case('compare_project_snapshots', 'current-graph',
         lambda s: ([s.projects['internal'], s.created['baseline_snapshot']], {})),
    Case('compare_project_snapshots', 'unknown-baseline',
         lambda s: ([s.projects['internal'], MISSING_ID], {}), fails=True),
    Case('update_project_snapshot', 'edit-description',
         lambda s: ([s.projects['internal'], s.created['baseline_snapshot'], {'description': 'Reviewed baseline'}], {})),
    Case('restore_project_snapshot', 'baseline',
         lambda s: ([s.projects['internal'], s.created['baseline_snapshot']], {}),
         keep=lambda result: {'snapshot_restore_task': result['taskId']}),
    Case('compare_project_snapshots', 'after-restore',
         lambda s: ([s.projects['internal'], s.created['baseline_snapshot']], {}),
         prepare=lambda c, s: seed_mod.wait_for_task(
             lambda: c.get_project_task(s.projects['internal'], s.created['snapshot_restore_task']),
             retry_not_found=True)),
    Case('delete_project_snapshot', 'retest', lambda s: ([s.projects['internal'], s.created['retest_snapshot']], {})),
    Case('delete_project_snapshot', 'unknown-snapshot', lambda s: ([s.projects['internal'], MISSING_ID], {}), fails=True),
    Case('get_project_snapshots', 'after-delete', lambda s: ([s.projects['internal']], {})),
    Case('filter_project_assets', 'asset-facets', lambda s: ([s.projects['web'], {'ip': '10.20.0.10'}], {})),
    Case('create_issue', 'for-asset-lifecycle',
         lambda s: ([s.projects['web'], {'name': f'{D.PREFIX} Asset inventory',
                                       'assets': [{'ip': '192.0.2.28'}]}], {}),
         keep=lambda result: {'asset_issue': result['uuid']}),
    Case('get_issue_assets', 'existing', lambda s: ([s.projects['web'], s.created['asset_issue']], {})),
    Case('create_issue_assets', 'stored-hostname',
         lambda s: ([s.projects['web'], s.created['asset_issue'], [{'hostname': 'inventory.example.test',
                                                                 'path': '/docs'}]], {}),
         keep=lambda result: {'new_issue_asset': result[0]['uuid']}),
    Case('get_issue_asset', 'stored-hostname',
         lambda s: ([s.projects['web'], s.created['asset_issue'], s.created['new_issue_asset']], {})),
    Case('update_issue_asset', 'replace-fields',
         lambda s: ([s.projects['web'], s.created['asset_issue'], s.created['new_issue_asset'],
                     {'path': '/index'}], {})),
    Case('delete_issue_asset', 'stored-hostname',
         lambda s: ([s.projects['web'], s.created['asset_issue'], s.created['new_issue_asset']], {})),
    Case('get_issue_asset', 'deleted',
         lambda s: ([s.projects['web'], s.created['asset_issue'], s.created['new_issue_asset']], {}), fails=True),
    Case('delete_issue_component_value', 'missing-value',
         lambda s: ([s.projects['web'], s.created['asset_issue'], MISSING_ID], {}), fails=True),
    Case('create_checklist_items', 'for-graph-connection',
         lambda s: ([s.projects['web'], [D.CHECKLIST_ITEMS[0]]], {}),
         keep=lambda result: {'graph_checklist_item': result[0]['uuid']}),
    Case('link_checklist_nodes', 'host',
         lambda s: ([s.projects['web'], [s.created['graph_checklist_item']], [s.nodes['web'][0]['uuid']]], {})),
    Case('update_checklist_node_link', 'complete',
         lambda s: ([s.projects['web'], s.created['graph_checklist_item'], s.nodes['web'][0]['uuid'], 'done'],
                    {'resolution': 'Reviewed'})),
    Case('unlink_checklist_node', 'host',
         lambda s: ([s.projects['web'], s.created['graph_checklist_item'], s.nodes['web'][0]['uuid']], {})),
    Case('create_component_settings', 'file-owner',
         lambda s: ([dict(D.COMPONENT_SETTINGS, name=f'{D.PREFIX} File inventory',
                          technicalName='hc_seed_file_inventory')], {}),
         keep=lambda result: {'file_component': result['id']}),
    Case('create_component_value', 'file-owner',
         lambda s: ([s.created['file_component'], D.COMPONENT_VALUE], {}),
         keep=lambda result: {'file_component_value': result['id']}),
    Case('upload_component_file', 'binary',
         lambda s: ([s.created['file_component'], 'inventory.bin', D.RAW_FILE], {}),
         keep=lambda result: {'uploaded_component_file': result['id']}),
    Case('link_component_file_to_value', 'attach',
         lambda s: ([s.created['file_component'], s.created['uploaded_component_file'],
                     s.created['file_component_value']], {})),
    Case('get_component_file', 'binary',
         lambda s: ([s.created['file_component'], s.created['uploaded_component_file']], {})),
    Case('delete_component_value', 'file-owner',
         lambda s: ([s.created['file_component'], s.created['file_component_value']], {})),
    Case('get_component_file', 'deleted-with-value',
         lambda s: ([s.created['file_component'], s.created['uploaded_component_file']], {}), fails=True),
    Case('delete_component_settings', 'file-owner', lambda s: ([s.created['file_component']], {})),
    Case('create_issue', 'for-project-move',
         lambda s: ([s.projects['internal'], {'name': f'{D.PREFIX} Issue to move'}], {}),
         keep=lambda result: {'issue_to_move': result['uuid']}),
    Case('check_issue_move', 'compatible-projects', lambda s: ([s.projects['internal'], s.created['move_target']], {}),
         prepare=seed_mod.prepare_issue_move),
    Case('move_issues', 'one-issue',
         lambda s: ([s.projects['internal'], s.created['move_target'], [s.created['issue_to_move']]], {})),
    Case('get_issue', 'moved-issue', lambda s: ([s.created['move_target'], s.created['issue_to_move']], {}),
         prepare=seed_mod.wait_for_issue_move),
    Case('get_issue', 'moved-from-project',
         lambda s: ([s.projects['internal'], s.created['issue_to_move']], {}), fails=True),
    Case('get_file_by_id', 'file-node-by-uuid', lambda s: ([s.created['graph_file']], {})),
    Case('create_graph_app_uris', 'saved-uri',
         lambda s: ([s.projects['web'], s.graph['app']['id'], ['/inventory']], {}),
         keep=lambda result: {'graph_created_uri': str(result[0]['id'])}),
    Case('get_graph_app_uri_requests', 'uri-without-requests',
         lambda s: ([s.projects['web'], s.graph['app']['id'], int(s.created['graph_created_uri'])], {})),
    # An application the cases create, for the application endpoints that address one by its UUID.
    Case('create_graph_app', 'billing-api', lambda s: ([s.projects['web'], D.APP_NAME], {}),
         keep=lambda result: {'app_uuid': result['uuid'], 'app_node_id': str(result['id'])}),
    Case('create_graph_app', 'unknown-project', lambda s: ([MISSING_ID, D.APP_NAME], {}), fails=True),
    Case('create_graph_app_uris', 'billing-api',
         lambda s: ([s.projects['web'], int(s.created['app_node_id']), list(D.APP_URIS.values())], {}),
         keep=lambda result: {'app_uri_' + key: {item['fullPath']: item['uuid'] for item in result}[path]
                              for key, path in D.APP_URIS.items()}),
    Case('get_graph_app_uri_tree', 'uncategorized', lambda s: ([s.projects['web'], s.created['app_uuid']], {})),
    Case('get_graph_app_uri_tree', 'unknown-app', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_graph_app_uris', 'all', lambda s: ([s.projects['web'], s.created['app_uuid']], {'order': 'fullPath'})),
    Case('get_graph_app_uris', 'page-of-1',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'offset': 1, 'limit': 1, 'order': 'fullPath'})),
    Case('get_graph_app_uris', 'under-branch',
         lambda s: ([s.projects['web'], s.created['app_uuid']],
                    {'order': 'fullPath', 'parentUriUuid': s.created['app_uri_invoices']})),
    Case('get_graph_app_uris', 'without-checklists',
         lambda s: ([s.projects['web'], s.created['app_uuid']],
                    {'filters': {'checklistState': 'not_assigned'}, 'order': 'fullPath'})),
    Case('get_graph_app_uris', 'unknown-filter',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'filters': {'nope': 'x'}}), fails=True),
    Case('get_graph_app_uris', 'unknown-app', lambda s: ([s.projects['web'], MISSING_ID], {}), fails=True),
    Case('get_graph_app_uri', 'new-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_uri', 'unknown-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID], {}), fails=True),
    Case('get_graph_app_categories', 'none', lambda s: ([s.projects['web'], s.created['app_uuid']], {})),
    Case('get_graph_app_uri_categories', 'uncategorized',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_uri_checklists', 'none',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_uri_issues', 'none',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('create_graph_app_category', 'top-level',
         lambda s: ([s.projects['web'], s.created['app_uuid'], 'Public'], {}),
         keep=lambda result: {'app_category_public': result['uuid']}),
    Case('create_graph_app_category', 'nested',
         lambda s: ([s.projects['web'], s.created['app_uuid'], 'Invoices'], {'parent_uuid': s.created['app_category_public']}),
         keep=lambda result: {'app_category_invoices': result['uuid']}),
    Case('create_graph_app_category', 'duplicate-name',
         lambda s: ([s.projects['web'], s.created['app_uuid'], 'Public'], {}), fails=True),
    Case('get_graph_app_categories', 'tree', lambda s: ([s.projects['web'], s.created['app_uuid']], {})),
    Case('get_graph_app_categories', 'search',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'search': 'INV'})),
    Case('get_graph_app_categories', 'no-match',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'search': 'no such category'})),
    Case('link_graph_app_uri_categories', 'top-level-category',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [s.created['app_category_public']],
                     [s.created['app_uri_payments'], s.created['app_uri_docs']]], {})),
    Case('link_graph_app_uri_categories', 'nested-category',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [s.created['app_category_invoices']],
                     [s.created['app_uri_invoices'], s.created['app_uri_invoice']]], {})),
    Case('link_graph_app_uri_categories', 'unknown-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [s.created['app_category_public']], [MISSING_ID]], {}),
         fails=True),
    Case('get_graph_app_categories', 'linked', lambda s: ([s.projects['web'], s.created['app_uuid']], {})),
    Case('get_graph_app_uri_categories', 'linked',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_uri_categories', 'unknown-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID], {}), fails=True),
    Case('get_graph_app_uri_tree', 'only-uncategorized',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'uncategorized_only': True})),
    Case('get_graph_app_uris', 'only-uncategorized',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'order': 'fullPath', 'uncategorized': True})),
    Case('get_graph_app_uri', 'categorized',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_category_uris', 'all',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_public']], {'order': 'fullPath'})),
    Case('get_graph_app_category_uris', 'page-of-1',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_public']],
                    {'offset': 0, 'limit': 1, 'order': 'fullPath'})),
    Case('get_graph_app_category_uris', 'nested-uris',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_invoices']], {'order': 'fullPath'})),
    Case('get_graph_app_category_uris', 'by-path',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_public']],
                    {'filters': {'fullPath': 'docs'}})),
    Case('get_graph_app_category_uris', 'no-match',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_public']],
                    {'filters': {'findFilter': 'no such uri'}})),
    Case('get_graph_app_category_uris', 'unknown-category',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID], {}), fails=True),
    Case('update_graph_app_category', 'rename',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_invoices'],
                     'Invoices and payments'], {})),
    Case('update_graph_app_category', 'unknown-category',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID, 'Renamed'], {}), fails=True),
    Case('create_graph_app_uri_request', 'post-invoice',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], *D.APP_HTTP[0]], {}),
         keep=lambda result: {'app_request': result['uuid']}),
    Case('create_graph_app_uri_request', 'get-invoice',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], *D.APP_HTTP[1]], {})),
    Case('create_graph_app_uri_request', 'unknown-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID, *D.APP_HTTP[0]], {}), fails=True),
    Case('get_graph_app_uri', 'with-requests',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('update_graph_app_uri_request', 'replace-texts',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], s.created['app_request'],
                     *D.APP_HTTP[1]], {})),
    Case('update_graph_app_uri_request', 'unknown-request',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], MISSING_ID, *D.APP_HTTP[0]],
                    {}), fails=True),
    Case('delete_graph_app_uri_request', 'first',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], s.created['app_request']],
                    {})),
    Case('delete_graph_app_uri_request', 'deleted',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], s.created['app_request']],
                    {}), fails=True),
    Case('get_graph_app_uri', 'request-deleted',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('update_graph_app_uri', 'method-status-and-detail',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'],
                     {'method': 'POST', 'status': 201, 'contentType': 'application/json', 'detail': 'Creates an invoice'}],
                    {})),
    Case('get_graph_app_uri', 'edited',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_uris', 'by-method',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'filters': {'method': ['POST']}, 'order': 'fullPath'})),
    Case('get_graph_app_uris', 'find',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'filters': {'findFilter': 'docs'}})),
    Case('update_graph_app_uri', 'unknown-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID, {'method': 'GET'}], {}), fails=True),
    Case('link_graph_app_uri_checklists', 'one-item-two-uris',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [s.created['graph_checklist_item']],
                     [s.created['app_uri_invoices'], s.created['app_uri_payments']]], {})),
    Case('get_graph_app_uri_checklists', 'linked',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_uri_checklists', 'unknown-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID], {}), fails=True),
    Case('get_graph_app_uris', 'with-checklists',
         lambda s: ([s.projects['web'], s.created['app_uuid']],
                    {'filters': {'checklistState': 'all_not_done'}, 'order': 'fullPath'})),
    Case('link_graph_app_uri_checklists', 'unknown-item',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [MISSING_ID], [s.created['app_uri_invoices']]], {}),
         fails=True),
    Case('unlink_graph_app_uri_checklists', 'one-item',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [s.created['graph_checklist_item']],
                     [s.created['app_uri_invoices']]], {})),
    Case('get_graph_app_uri_checklists', 'after-unlink',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('link_graph_app_uri_issues', 'seed-issue',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], [s.issues['sqli']['uuid']]], {})),
    Case('get_graph_app_uri_issues', 'linked',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    Case('get_graph_app_uri_issues', 'unknown-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], MISSING_ID], {}), fails=True),
    Case('link_graph_app_uri_issues', 'unknown-issue',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], [MISSING_ID]], {}),
         fails=True),
    Case('unlink_graph_app_uri_issues', 'seed-issue',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices'], [s.issues['sqli']['uuid']]], {})),
    Case('get_graph_app_uri_issues', 'after-unlink',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {})),
    # /v1/invoices still has its category and its saved request here: the import below brings back the request only.
    Case('export_graph_app_uris', 'one-uri',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [s.created['app_uri_invoices']]], {}),
         keep=lambda result: {'app_export_task': result['taskId']}),
    Case('get_project_task_result', 'app-uri-export', lambda s: ([s.projects['web'], s.created['app_export_task']], {}),
         prepare=lambda c, s: seed_mod.wait_for_app_task(c, s, 'app_export_task'), store_artifact='app_uris'),
    Case('delete_graph_app_uris', 'exported-uris',
         lambda s: ([s.projects['web'], s.created['app_uuid'],
                     [s.created['app_uri_invoices'], s.created['app_uri_payments']]], {})),
    Case('get_graph_app_uri', 'deleted',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {}), fails=True),
    Case('get_graph_app_uris', 'after-delete',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'order': 'fullPath'})),
    Case('import_graph_app_uris', 'exported-archive',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.artifacts['app_uris']], {}),
         keep=lambda result: {'app_import_task': result['taskId']}),
    Case('get_graph_app_uris', 'after-import',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'order': 'fullPath'}),
         prepare=lambda c, s: seed_mod.wait_for_app_task(c, s, 'app_import_task')),
    Case('get_graph_app_uri', 'imported',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_imported']], {}),
         prepare=lambda c, s: seed_mod.keep_imported_app_uri(c, s, D.APP_URIS['invoices'])),
    Case('get_graph_app_uri', 'old-uuid-after-import',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_invoices']], {}), fails=True),
    Case('import_graph_app_uris_from_tool', 'openapi',
         lambda s: ([s.projects['web'], s.created['app_uuid'], 'swagger', 'api.json', D.APP_OPENAPI], {}),
         keep=lambda result: {'app_tool_import_task': result['taskId']}),
    Case('get_graph_app_uris', 'after-tool-import',
         lambda s: ([s.projects['web'], s.created['app_uuid']], {'order': ['fullPath', 'method']}),
         prepare=lambda c, s: seed_mod.wait_for_app_task(c, s, 'app_tool_import_task')),
    Case('import_graph_app_uris_from_tool', 'unknown-tool',
         lambda s: ([s.projects['web'], s.created['app_uuid'], 'nope', 'api.json', D.APP_OPENAPI], {}), fails=True),
    Case('unlink_graph_app_uri_categories', 'top-level-category',
         lambda s: ([s.projects['web'], s.created['app_uuid'], [s.created['app_category_public']],
                     [s.created['app_uri_docs']]], {})),
    Case('get_graph_app_uri_categories', 'after-unlink',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_uri_docs']], {})),
    Case('delete_graph_app_category', 'nested',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_invoices']], {})),
    Case('get_graph_app_categories', 'after-delete', lambda s: ([s.projects['web'], s.created['app_uuid']], {})),
    Case('delete_graph_app_category', 'deleted',
         lambda s: ([s.projects['web'], s.created['app_uuid'], s.created['app_category_invoices']], {}), fails=True),
    Case('delete_graph_app', 'billing-api', lambda s: ([s.projects['web'], s.created['app_uuid']], {})),
    Case('get_graph_apps', 'after-app-delete', lambda s: ([s.projects['web']], {})),
    Case('delete_graph_app', 'deleted', lambda s: ([s.projects['web'], s.created['app_uuid']], {}), fails=True),
    Case('create_graph_nodes', 'inventory',
         lambda s: ([s.created['move_target'], [{'ip': '192.0.2.61'}, {'hostname': 'inventory.example.test'},
                                               {'ip': '192.0.2.62'}]], {}),
         keep=lambda result: {'inventory_ip_id': str(result[0]['id']), 'inventory_ip_uuid': result[0]['uuid'],
                              'inventory_host_id': str(result[1]['id']), 'inventory_host_uuid': result[1]['uuid']}),
    Case('create_graph_nodes', 'inventory-port',
         lambda s: ([s.created['move_target'], [{'port': 443, 'parentId': int(s.created['inventory_ip_id']),
                                               'state': 'open', 'protocol': 'tcp',
                                               'service': {'name': 'https', 'cpelist': '',
                                                           'product': '', 'version': ''}}]], {}),
         keep=lambda result: {'inventory_port_uuid': result[0]['uuid']}),
    Case('create_graph_nodes', 'inventory-note',
         lambda s: ([s.created['move_target'], [{'text': 'Original note',
                                               'nodeId': int(s.created['inventory_ip_id'])}]], {}),
         keep=lambda result: {'inventory_note_id': str(result[0]['id'])}),
    Case('update_graph_node', 'edit-note',
         lambda s: ([s.created['move_target'], int(s.created['inventory_note_id']), {'text': 'Reviewed note'}], {})),
    Case('delete_graph_node', 'remove-note',
         lambda s: ([s.created['move_target'], int(s.created['inventory_note_id'])], {})),
    Case('create_graph_relationships', 'hostname-to-ip',
         lambda s: ([s.created['move_target'], [{'hostnameId': int(s.created['inventory_host_id']),
                                               'ipId': int(s.created['inventory_ip_id'])}]], {})),
    Case('delete_graph_relationship', 'hostname-to-ip',
         lambda s: ([s.created['move_target'], int(s.created['inventory_host_id']),
                     int(s.created['inventory_ip_id'])], {})),
    Case('create_graph_relationships', 'relink-hostname-to-ip',
         lambda s: ([s.created['move_target'], [{'hostnameId': int(s.created['inventory_host_id']),
                                               'ipId': int(s.created['inventory_ip_id'])}]], {})),
    Case('delete_graph_hostname_ip_links', 'hostname-to-ip',
         lambda s: ([s.created['move_target'], [s.created['inventory_host_uuid']],
                     [s.created['inventory_ip_uuid']]], {})),
    Case('create_graph_node_tags', 'inventory-tag',
         lambda s: ([s.created['move_target'], [{'parentNodeUuid': s.created['inventory_ip_uuid'],
                                               'tag': 'Reviewed'}]], {}),
         keep=lambda result: {'inventory_tag_uuid': result[0]['uuid']}),
    Case('delete_graph_tag', 'inventory-tag',
         lambda s: ([s.created['move_target'], s.created['inventory_tag_uuid']], {})),
    Case('create_checklist_items', 'for-bulk-inventory',
         lambda s: ([s.created['move_target'], [D.CHECKLIST_ITEMS[0]]], {}),
         keep=lambda result: {'inventory_checklist': result[0]['uuid']}),
    Case('attach_checklists_to_graph_search', 'match-one-ip',
         lambda s: ([s.created['move_target'], 'ip', 'ip == 192.0.2.61', [s.created['inventory_checklist']]], {}),
         keep=lambda result: {'inventory_checklist_task': result['taskId']}),
    Case('tag_graph_search_matches', 'match-one-ip',
         lambda s: ([s.created['move_target'], 'ip', 'ip == 192.0.2.61', ['Reviewed']], {}),
         prepare=lambda c, s: seed_mod.wait_for_inventory_task(c, s, 'inventory_checklist_task'),
         keep=lambda result: {'inventory_tag_task': result['taskId']}),
    Case('delete_graph_search_matches', 'delete-second-ip',
         lambda s: ([s.created['move_target'], 'ip', 'ip == 192.0.2.62', 'completely'], {}),
         prepare=lambda c, s: seed_mod.wait_for_inventory_task(c, s, 'inventory_tag_task'),
         keep=lambda result: {'inventory_delete_task': result['taskId']}),
    Case('delete_graph_ports', 'one-port',
         lambda s: ([s.created['move_target'], [s.created['inventory_port_uuid']]], {}),
         prepare=lambda c, s: seed_mod.wait_for_inventory_task(c, s, 'inventory_delete_task')),
    Case('delete_graph_hostnames', 'one-hostname',
         lambda s: ([s.created['move_target'], [s.created['inventory_host_uuid']]], {})),
    Case('delete_graph_ips', 'one-ip',
         lambda s: ([s.created['move_target'], [s.created['inventory_ip_uuid']]], {})),
    Case('parse_project_graph_rows', 'csv-inventory',
         lambda s: ([s.created['move_target'], {'columns': ['ip', 'hostname'], 'rowSep': '\n', 'columnSep': ',',
                                               'data': '192.0.2.70,inventory.example.test'}], {})),
    Case('import_project_graph_rows_direct', 'one-ip',
         lambda s: ([s.created['move_target'], {'rows': [{'ip': '192.0.2.71'}]}], {})),
    Case('import_project_graph_rows', 'one-ip',
         lambda s: ([s.created['move_target'], {'rows': [{'ip': '192.0.2.72'}]}], {}),
         keep=lambda result: {'inventory_rows_task': result['taskId']}),
    Case('import_parsed_project_graph', 'one-ip',
         lambda s: ([s.created['move_target'], [{'ipv4': '192.0.2.73', 'ipv6': None, 'hostnames': [], 'ports': [],
                                               'records': [], 'notes': [], 'tags': []}]], {}),
         prepare=lambda c, s: seed_mod.wait_for_inventory_task(c, s, 'inventory_rows_task'),
         keep=lambda result: {'inventory_parsed_task': result['taskId']}),
    Case('import_project_graph', 'inventory-file',
         lambda s: ([s.created['move_target'], 'inventory.xml', D.GRAPH_INVENTORY_XML, 'nmap'], {}),
         prepare=lambda c, s: seed_mod.wait_for_inventory_task(c, s, 'inventory_parsed_task'),
         keep=lambda result: {'inventory_file_task': result['taskId']}),
    Case('get_graph_hosts', 'imported-inventory', lambda s: ([s.created['move_target']], {}),
         prepare=lambda c, s: seed_mod.wait_for_inventory_task(c, s, 'inventory_file_task')),
    Case('clear_project_graph', 'inventory', lambda s: ([s.created['move_target']], {})),
    Case('get_graph_hosts', 'after-clear', lambda s: ([s.created['move_target']], {})),
    Case('get_graph_credentials', 'empty', lambda s: ([s.created['move_target']], {})),
    Case('create_graph_credentials', 'stored-artifact',
         lambda s: ([s.created['move_target'], [D.GRAPH_CREDENTIAL]], {})),
    Case('parse_graph_credentials', 'preview', lambda s: ([s.created['move_target'], D.GRAPH_CREDENTIAL_IMPORT], {})),
    Case('get_graph_credentials', 'after-preview', lambda s: ([s.created['move_target']], {})),
    Case('get_expired_license_counters', 'community', lambda s: ([], {})),
    Case('update_system_settings', 'reapply-defaults',
         lambda s: ([{'mfaRequired': False, 'maintenanceMode': False}], {}),
         prepare=seed_mod.require_default_system_settings),
    Case('get_ldap_settings', 'unconfigured', lambda s: ([], {}), fails=True),
    Case('create_ldap_settings', 'license-required', lambda s: ([D.LDAP_TEST_CONFIG], {}), fails=True),
    Case('update_ldap_settings', 'license-required', lambda s: ([D.LDAP_TEST_CONFIG], {}), fails=True),
    Case('test_ldap_connection', 'license-required', lambda s: ([D.LDAP_TEST_CONFIG], {}), fails=True),
    Case('delete_ldap_settings', 'unconfigured', lambda s: ([], {}), fails=True),
    Case('get_oidc_configs', 'unconfigured', lambda s: ([], {})),
    Case('get_oidc_defaults', 'keycloak',
         lambda s: (['keycloak'], {'url': D.OIDC_TEST_CONFIG['url'], 'realm': D.OIDC_TEST_CONFIG['realm']})),
    Case('test_oidc_connection', 'loopback-unavailable',
         lambda s: (['keycloak', {'url': D.OIDC_TEST_CONFIG['url'], 'realm': D.OIDC_TEST_CONFIG['realm']}], {})),
    Case('create_oidc_config', 'missing-required-fields',
         lambda s: ([{k: D.OIDC_TEST_CONFIG[k] for k in ('provider', 'url', 'realm')}], {}), fails=True),
    Case('create_oidc_config', 'license-required', lambda s: ([D.OIDC_TEST_CONFIG], {}), fails=True),
    Case('get_oidc_config', 'unknown-config', lambda s: ([MISSING_ID], {}), fails=True),
    Case('update_oidc_config', 'unknown-config', lambda s: ([MISSING_ID, D.OIDC_TEST_CONFIG], {}), fails=True),
    Case('delete_oidc_config', 'unknown-config', lambda s: ([MISSING_ID], {}), fails=True),
    Case('enroll_user_mfa', 'license-required', lambda s: ([s.users['analyst']], {}),
         prepare=seed_mod.switch_to_seed_analyst, fails=True),
    Case('confirm_user_mfa', 'not-enrolled', lambda s: ([s.users['analyst']], {'mfa_token': '000000'}), fails=True),
    Case('remove_user_mfa', 'not-enrolled', lambda s: ([s.users['analyst']], {})),
    Case('disconnect', 'logout', lambda s: ([], {})),
]


class _Tap:
    """Record every request/response that goes through an ``AsyncHTTPClient``."""

    def __init__(self, http: Any, api_url: str, *, raw_response: bool = False) -> None:
        self.http = http
        self.api_url = api_url
        self.raw_response = raw_response
        self.exchanges: List[Dict[str, Any]] = []

    def __enter__(self) -> '_Tap':
        original = self.http.exchange

        async def exchange(method: str, url: str, **kwargs: Any) -> Any:
            request = describe_request(self.api_url, method, url, kwargs)
            try:
                answer = await original(method, url, **kwargs)
            except HiveRestError as e:
                self.exchanges.append({'request': request, 'response': _error_answer(e)})
                raise
            self.exchanges.append({'request': request, 'response': _answer(answer, raw=self.raw_response)})
            return answer

        self.http.exchange = exchange  # instance attribute shadows AsyncHTTPClient.exchange
        return self

    def __exit__(self, *exc: Any) -> None:
        if 'exchange' in vars(self.http):
            del self.http.exchange


def _answer(answer: Any, *, raw: bool = False) -> Dict[str, Any]:
    recorded: Dict[str, Any] = {'status': answer.status, 'contentType': answer.content_type}
    if raw:
        recorded['base64'] = base64.b64encode(answer.body).decode('ascii')
    elif answer.content_type == 'application/json':
        recorded['json'] = json.loads(answer.body) if answer.body.strip() else None
    else:
        try:
            recorded['text'] = answer.body.decode('utf-8')
        except UnicodeDecodeError:
            recorded['base64'] = base64.b64encode(answer.body).decode()
    return recorded


def _error_answer(error: HiveRestError) -> Dict[str, Any]:
    if isinstance(error.body, (dict, list)):
        return {'status': error.status_code, 'contentType': 'application/json', 'json': error.body}
    return {'status': error.status_code, 'contentType': 'text/plain', 'text': error.body or ''}


async def _check_clean(client: AsyncRestClient) -> None:
    others = [p['projectName'] for p in (await client.get_projects(limit=1000)).get('items', [])
              if not str(p.get('projectName', '')).startswith(D.PREFIX)]
    users = [u.get('userLogin') or u.get('userEmail') for u in await client.get_users()]
    custom_checklists = await client.get_checklist_templates()
    custom_statuses = [status for status in await client.get_checklist_status_templates() if not status['system']]
    components = await client.get_component_settings()
    report_templates = set(await client.get_report_templates()) - D.DEFAULT_REPORT_TEMPLATES
    if others or users != [seed_mod.DEFAULT_LOGIN] or custom_checklists or custom_statuses or components or report_templates:
        raise DirtyStandError(
            'the stand holds data that is not seed data '
            f'(projects: {others[:5]}, users: {users[:5]}, checklist templates: {len(custom_checklists)}, '
            f'checklist statuses: {len(custom_statuses)}, components: {len(components)}, '
            f'report templates: {len(report_templates)}); start from a fresh stand: '
            '`hivestack down` + `hivestack up`')


async def record(server: str, login: str, password: str) -> Tuple[List[Dict[str, Any]], seed_mod.Seeded]:
    """Seed the stand, run every case, return the raw recording and the seeded ids."""
    admin = await seed_mod.connect(server, login, password)
    try:
        await seed_mod.unseed(admin)
        await _check_clean(admin)
        seeded = await seed_mod.seed(admin)
    finally:
        await admin.disconnect()

    client = AsyncRestClient()
    client.api_url = AsyncRestClient.make_api_url_from(server)
    recording: List[Dict[str, Any]] = []
    try:
        for case in CASES:
            if case.prepare is not None:
                await case.prepare(client, seeded)
            args, kwargs = case.args(seeded)
            with _Tap(client.http_client, client.api_url, raw_response=case.call in BYTE_RESPONSES) as tap:
                if case.call == 'connect':
                    await client.connect(server=server, username=login, password=password)
                else:
                    try:
                        result = await getattr(client, case.call)(*args, **kwargs)
                    except HiveRestError:
                        if not case.fails:
                            raise
                    else:
                        if case.fails:
                            raise AssertionError(f'{case.call}/{case.label}: Hive answered without an error')
                        if case.keep is not None:
                            seeded.created.update(case.keep(result))
                        if case.store_artifact is not None:
                            seeded.artifacts[case.store_artifact] = result
            recording.append({'call': case.call, 'case': case.label, 'args': args, 'kwargs': kwargs,
                              'exchanges': tap.exchanges})
    finally:
        await client.disconnect()
        admin = await seed_mod.connect(server, login, password)
        try:
            await seed_mod.unseed(admin)
        finally:
            await admin.disconnect()
    return recording, seeded


def _keep_values() -> List[str]:
    keep = [D.START, D.END]
    keep += [spec['start'] for spec in D.PROJECTS.values()] + [spec['end'] for spec in D.PROJECTS.values()]
    return keep


# Hive returns these lists in no stable order and they take no ``order``: the
# recorded answer is sorted by this key before the ids are numbered.
UNORDERED_ANSWERS = {'get_issue_schemas': 'name', 'get_group_users': 'userName', 'get_project_users': 'userName',
                     'get_issue_templates': 'name', 'get_pack_issue_templates': 'name',
                     'get_issue_template_packs': 'name', 'get_user_roles': 'name', 'delete_graph_app_uris': 'fullPath'}
# Tree answers, sorted at every level.
TREE_ANSWERS: Dict[str, Callable[[Dict[str, Any]], Any]] = {
    'get_graph_app_uri_tree': lambda node: (node['fullPath'], node.get('method') or ''),
    'get_graph_app_categories': lambda node: node['name'],
}

# The answer is a bare list of graph ids, which the normalizer knows only by their key.
ID_LIST_ANSWERS = frozenset({'get_issue_ids'})
GRAPH_SNAPSHOT_ANSWERS = frozenset({
    'get_project_snapshots', 'get_project_snapshot', 'compare_project_snapshots',
    'create_project_snapshot', 'update_project_snapshot', 'delete_project_snapshot',
})


def _sorted_tree(items: Any, key: Callable[[Dict[str, Any]], Any]) -> Any:
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        return items
    return [dict(item, children=_sorted_tree(item['children'], key)) if isinstance(item.get('children'), list)
            else item for item in sorted(items, key=key)]


def _sorted_answer(call: str, response: Dict[str, Any]) -> Dict[str, Any]:
    key = UNORDERED_ANSWERS.get(call)
    items = response.get('json')
    if call in TREE_ANSWERS:
        return dict(response, json=_sorted_tree(items, TREE_ANSWERS[call]))
    if call == 'get_graph_nodes' and isinstance(items, list):
        # Preserve the requested node order. The issue links inside each node have no stable order.
        return dict(response, json=[
            dict(node, connectedIssues=sorted(node['connectedIssues'], key=lambda link: link['connectedNode']['name']))
            if node.get('connectedIssues') else node for node in items
        ])
    if key is None or not isinstance(items, list) or not all(isinstance(i, dict) and key in i for i in items):
        return response
    return dict(response, json=sorted(items, key=lambda i: str(i[key])))


def _int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _encoded_artifact(norm: normalize.Normalizer, call: str, data: bytes) -> str:
    if call in ZIP_ARTIFACTS:
        data = norm.zip_file(data)
    elif call in JSON_ARTIFACTS:
        data = norm.json_file(data)
    elif call == 'export_issues_csv':
        data = norm.csv_file(data)
    return base64.b64encode(data).decode('ascii')


def _normalized_arg(norm: normalize.Normalizer, call: str, arg: Any) -> Any:
    """Normalize graph ids and encode byte arguments for the JSON fixture."""
    if isinstance(arg, bytes):
        return {'$bytes': _encoded_artifact(norm, call, arg)}
    if _int(arg):
        return norm.int_id(arg)
    if isinstance(arg, list) and arg and all(_int(a) for a in arg):
        return [norm.int_id(a) for a in arg]
    return norm.value(arg)


def build_fixtures(recording: List[Dict[str, Any]], seeded: seed_mod.Seeded, contract: Dict[str, Any],
                   version: str) -> Dict[str, Any]:
    """Normalize the recording and lay it out as files: {relative path: JSON value}."""
    norm = normalize.Normalizer(keep=_keep_values())
    cases: Dict[str, List[Dict[str, Any]]] = {}
    for item in recording:
        call = item['call']
        exchanges = []
        for exchange in item['exchanges']:
            request = dict(exchange['request'])
            request['path'] = norm.path(request['path'])
            for key in ('query', 'json', 'form'):
                if key in request:
                    # The multi-node lookup sends a bare array of integer graph IDs.
                    request[key] = norm.value(request[key], 'idList' if key == 'json' and call == 'get_graph_nodes'
                                              else '')
            if 'body' in request:
                request['body'] = dict(request['body'])
            for part in (request.get('body'), *request.get('form', {}).values()):
                if isinstance(part, dict) and 'base64' in part:
                    part['base64'] = _encoded_artifact(norm, call, base64.b64decode(part['base64']))
            response = _sorted_answer(call, exchange['response'])
            if call in ID_LIST_ANSWERS and isinstance(response.get('json'), list):
                response = dict(response, json=[norm.int_id(i) for i in response['json']])
            if call in GRAPH_SNAPSHOT_ANSWERS and 'json' in response:
                response = dict(response, json=norm.graph_snapshot(response['json']))
            if call == 'enroll_user_mfa' and isinstance(response.get('json'), dict):
                # Both the enrollment URI and the base32 seed contain the same secret.
                response = dict(response, json={k: '<redacted>' if k in ('base32', 'otpauthUrl') else v
                                                for k, v in response['json'].items()})
            if 'base64' in response:
                response = dict(response, base64=_encoded_artifact(norm, call, base64.b64decode(response['base64'])))
            if call == 'import_project_graph_rows_direct' and isinstance(response.get('json'), dict):
                # The receipt refers to new graph nodes and carries no datasource UUID.
                for key in ('datasourceId', 'fileId'):
                    node_id = response['json'].get(key)
                    if type(node_id) is int:
                        norm.new_int_id(node_id)
            response = norm.value(response)
            if call in ('get_license_counters', 'get_expired_license_counters') and isinstance(response.get('json'), dict):
                projects = response['json'].get('projects')
                if isinstance(projects, list):
                    projects.sort(key=lambda project: project['projectId'])
            exchanges.append({'request': request, 'response': response})
        args = [_normalized_arg(norm, call, a) for a in item['args']]
        cases.setdefault(call, []).append({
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
                'groups': {k: norm.uuid(v) for k, v in seeded.groups.items()},
                'template': norm.uuid(seeded.template),
                'issueSchema': norm.uuid(seeded.issue_schema),
                'users': {k: norm.uuid(v) for k, v in seeded.users.items()},
                'me': norm.uuid(seeded.me),
                'projects': {k: norm.uuid(v) for k, v in seeded.projects.items()},
                'issues': {k: {'uuid': norm.uuid(v['uuid']), 'id': norm.node_id(v['id'], v['uuid'])}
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
