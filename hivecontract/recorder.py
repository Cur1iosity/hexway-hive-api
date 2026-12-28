"""Record the HTTP requests the library sends, without a server.

Every public method of :class:`RestClient` and :class:`AsyncRestClient` is
called once (see :data:`SCENARIOS`) with the transport session replaced by an
in-memory fake of ``aiohttp.ClientSession``. The fake records each request and
rejects keyword arguments that the real aiohttp request method does not accept,
so a call that would raise ``TypeError`` against a real server fails here too.
``RestClient`` is called through its real blocking facade.

The recorded requests are what the contract tests check against
``contracts/hive-<version>/contract.yaml`` and what ``python -m hivecontract``
uses to decide which operations to keep in the trimmed contract.
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, urlsplit

import aiohttp

from hexway_hive_api import AsyncRestClient, RestClient
from hexway_hive_api.clients.rest_client import _async_client_of
from hivecontract import seed_data as D
from hivecontract.spec import Operation

SERVER = 'https://hive.invalid'  # .invalid is reserved and never resolves
API_URL = 'https://hive.invalid:443/api'
USERNAME = 'contract'
PASSWORD = 'contract-password'
PROJECT_ID = '3f2b6a3e-1d7c-4b8e-9a51-2c4d6e8f0a11'
ISSUE_ID = '7c9e1f2a-5b3d-4e6f-8a0b-1c2d3e4f5a6b'
FILE_ID = 'a1b2c3d4-e5f6-4789-8abc-def012345678'
NODE_ID = 42  # graph node ids are integers in Hive
WIKI_PAGE_ID = '1c6f338b-21a4-4c28-9a05-64e984b15957'
TASK_ID = '62023cc8-49b2-4971-a3d2-8a3d134628b1'
SNAPSHOT_ID = '94c9a0a9-60d7-42c5-a3f1-e3fb52d7f0a1'
COMPARED_SNAPSHOT_ID = 'bce92ae8-ef80-4c54-9ada-d51a96d64df2'
NOTIFICATION_ID = 'd2e6d3ce-b6ff-4590-9c44-319dfc2ed85e'
ARTIFACT = b'fixture'
GROUP_ID = '5d4c3b2a-1908-4766-8554-433221100fed'
SCHEMA_ID = '6e5d4c3b-2a19-4f08-8e7d-6c5b4a392817'
TEMPLATE_ID = '2c4e6a8b-0d1f-4a3b-9c5d-7e9f1a3b5c7d'
USER_ID = '9b8a7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d'
FILTER_ID = '4d6f8a0c-2e4a-4c6e-8a0c-2e4a6c8e0a2c'
PACK_ID = '8e0a2c4e-6a8c-4e0a-9c4e-6a8c0e2a4c6e'
ISSUE_TEMPLATE_ID = '1a3c5e7a-9c1e-4a5c-8e1a-3c5e7a9c1e3a'
APP_UUID = '4c5d6e7f-8a9b-4c0d-9e1f-2a3b4c5d6e7f'
CATEGORY_UUID = '5d6e7f8a-9b0c-4d1e-8f2a-3b4c5d6e7f8a'
URI_UUID = '6e7f8a9b-9c0d-4e2f-9a3b-4c5d6e7f8a9b'
REQUEST_UUID = '7f8a9b9c-8d0e-4f3a-8b4c-5d6e7f8a9b0c'
HTTP_REQUEST = 'GET /v1/invoices HTTP/1.1\r\nHost: billing.example.test\r\nAccept: */*\r\n\r\n'
HTTP_RESPONSE = 'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n[]'
COMPONENT_ID = '3ca4e762-d460-4419-9e03-11d66d9e5753'
COMPONENT_VALUE_ID = 'afc3960e-584b-4ebe-9bf7-42481026b80a'
COMPONENT_SETTINGS = {
    'name': 'Inventory',
    'technicalName': 'inventory',
    'fieldsSettings': [{'name': 'count', 'displayName': 'Count', 'type': 'INTEGER'}],
    'order': ['count'],
}

# How each public client method is called. A new public method must be added
# here (tests/test_contract.py fails until it is), otherwise its requests would
# never be checked against the contract.
SCENARIOS: Dict[str, Tuple[tuple, dict]] = {
    'get_component_settings': ((), {}),
    'create_component_settings': ((COMPONENT_SETTINGS,), {}),
    'update_component_settings': ((COMPONENT_ID, dict(COMPONENT_SETTINGS, description='Updated inventory')), {}),
    'delete_component_settings': ((COMPONENT_ID,), {}),
    'get_component_values': ((COMPONENT_ID,), {}),
    'upload_component_file': ((COMPONENT_ID, 'inventory.bin', ARTIFACT), {}),
    'get_component_file': ((COMPONENT_ID, FILE_ID), {}),
    'link_component_file_to_value': ((COMPONENT_ID, FILE_ID, COMPONENT_VALUE_ID), {}),
    'create_component_value': ((COMPONENT_ID, {'name': 'Sample', 'fieldsValue': {'count': 12}}), {}),
    'update_component_value': ((COMPONENT_ID, COMPONENT_VALUE_ID, {'fieldsValue': {'count': 15}}), {}),
    'delete_component_value': ((COMPONENT_ID, COMPONENT_VALUE_ID), {}),
    'delete_project_component_value': ((PROJECT_ID, COMPONENT_VALUE_ID), {}),
    'get_checklist_templates': ((), {}),
    'get_checklist_template': ((TEMPLATE_ID,), {}),
    'create_checklist_template': (({'name': 'Review', 'template': [{'name': 'Scope', 'description': '', 'children': []}]},),
                                   {}),
    'update_checklist_template': ((TEMPLATE_ID, {'description': 'Updated'}), {}),
    'delete_checklist_template': ((TEMPLATE_ID,), {}),
    'get_checklist_status_templates': ((), {}),
    'create_checklist_status_template': (({'displayName': 'Review', 'icon': 'circle', 'color': '#aabbcc', 'listOrder': 2},),
                                          {}),
    'update_checklist_status_template': (('review', {'displayName': 'Verified'}), {}),
    'delete_checklist_status_template': (('review',), {}),
    'get_project_checklist_statuses': ((PROJECT_ID,), {}),
    'create_project_checklist_status': ((PROJECT_ID, {'displayName': 'Review', 'icon': 'circle', 'color': '#aabbcc', 'listOrder': 2}),
                                         {}),
    'update_project_checklist_status': ((PROJECT_ID, 'review', {'displayName': 'Verified'}), {}),
    'delete_project_checklist_status': ((PROJECT_ID, 'review'), {}),
    'get_project_checklist_status_statistics': ((PROJECT_ID,), {}),
    'get_checklist_history': ((PROJECT_ID, TEMPLATE_ID),
                               {'limit': 10, 'offset': 0, 'withTrackableChanges': True}),
    'get_project_checklist': ((PROJECT_ID,), {'objView': False}),
    'get_checklist_dashboard': ((PROJECT_ID,), {'endDate': '2020-06-15', 'dayNumber': 2}),
    'create_checklist_items': ((PROJECT_ID, [{'name': 'Review', 'description': '', 'order': 0, 'children': []}]),
                                {}),
    'update_checklist_items': ((PROJECT_ID, [{'id': NODE_ID, 'status': 'done'}]), {}),
    'update_checklist_item': ((PROJECT_ID, NODE_ID, {'done': 'done'}), {}),
    'delete_checklist_item': ((PROJECT_ID, NODE_ID), {}),
    'delete_checklist_items': ((PROJECT_ID, [NODE_ID]), {}),
    'assign_checklist_items': ((PROJECT_ID, [NODE_ID], USER_ID), {}),
    'unassign_checklist_items': ((PROJECT_ID, [NODE_ID]), {}),
    'link_checklist_issues': ((PROJECT_ID, [TEMPLATE_ID], [ISSUE_ID]), {}),
    'unlink_checklist_issue': ((PROJECT_ID, TEMPLATE_ID, ISSUE_ID), {}),
    'get_project': ((PROJECT_ID,), {}),
    'get_projects': (({'search': 'web', 'isArchived': False, 'projectGroupIDs': [GROUP_ID],
                       'projectName': {'ilike': 'pentest'}},), {'offset': 0, 'limit': 10, 'order': 'projectName'}),
    'get_file': ((PROJECT_ID, FILE_ID), {}),
    'get_issues': ((PROJECT_ID,), {'offset': 0, 'limit': 100, 'filters': {'findFilter': 'sql', 'status': ['verified']},
                                   'order': ['status', 'name']}),
    'get_issue': ((PROJECT_ID, ISSUE_ID), {}),
    'filter_project_assets': ((PROJECT_ID, {'ip': '192.0.2.1'}), {}),
    'check_issue_move': ((PROJECT_ID, TEMPLATE_ID), {}),
    'move_issues': ((PROJECT_ID, TEMPLATE_ID, [ISSUE_ID]), {}),
    'get_issue_assets': ((PROJECT_ID, ISSUE_ID), {}),
    'create_issue_assets': ((PROJECT_ID, ISSUE_ID, [{'hostname': 'inventory.example.test'}]), {}),
    'get_issue_asset': ((PROJECT_ID, ISSUE_ID, FILE_ID), {}),
    'update_issue_asset': ((PROJECT_ID, ISSUE_ID, FILE_ID, {'path': '/index'}), {}),
    'delete_issue_asset': ((PROJECT_ID, ISSUE_ID, FILE_ID), {}),
    'delete_issue_component_value': ((PROJECT_ID, ISSUE_ID, COMPONENT_VALUE_ID), {}),
    'link_checklist_nodes': ((PROJECT_ID, [ISSUE_ID], [FILE_ID]), {}),
    'update_checklist_node_link': ((PROJECT_ID, ISSUE_ID, FILE_ID, 'done'), {}),
    'unlink_checklist_node': ((PROJECT_ID, ISSUE_ID, FILE_ID), {}),
    'get_issue_uuids': ((PROJECT_ID,), {}),
    'get_issue_ids': ((PROJECT_ID,), {}),
    'get_issue_schemas': ((), {}),
    'get_issue_schema': ((SCHEMA_ID,), {}),
    'create_issue_schema': (({'name': 'New schema', 'description': '', 'order': ['effort'],
                              'predefinedFieldsSettings': [],
                              'additionalFieldsSettings': [{'name': 'effort', 'displayName': 'Effort',
                                                            'type': 'INTEGER'}]},), {}),
    'update_issue_schema': ((SCHEMA_ID, {'description': 'Changed', 'unknown': 1}), {}),
    'delete_issue_schema': ((SCHEMA_ID,), {}),
    'get_issue_fields': ((), {}),
    'get_project_issue_schema': ((PROJECT_ID,), {}),
    'set_project_issue_schema': ((PROJECT_ID, SCHEMA_ID), {}),
    'get_project_statuses': ((PROJECT_ID,), {}),
    'get_all_issues': ((), {'filters': {'findFilter': 'sql'}, 'limit': 50, 'order': 'name'}),
    'get_users': ((), {'search': 'analyst', 'role': 'EDITOR', 'confirmed': True, 'order': 'userName'}),
    'get_user': ((USER_ID,), {}),
    'get_me': ((), {}),
    'get_project_templates': ((), {'offset': 0, 'limit': 10, 'search': 'pentest'}),
    'get_project_template': ((TEMPLATE_ID,), {}),
    'create_project_template': (({'name': 'Project template', 'description': 'Template for new projects'},), {}),
    'update_project_template': ((TEMPLATE_ID, {'description': 'Updated description'}), {}),
    'delete_project_template': ((TEMPLATE_ID,), {}),
    'get_project_fields': ((), {}),
    'get_groups': ((), {}),
    'get_group': ((GROUP_ID,), {}),
    'update_project': ((PROJECT_ID, {'name': 'Renamed project', 'data': {'scope': 'new'}}), {}),
    'update_issue': ((PROJECT_ID, ISSUE_ID, {'name': 'Renamed issue'}), {}),
    'update_issues': ((PROJECT_ID, [{'uuid': ISSUE_ID, 'status': 'verified'}]), {}),
    'create_issues': ((PROJECT_ID, [{'name': 'New issue', 'status': 'draft', 'criticalityScore': 2,
                                     'additionalFields': {'generalDescription': 'Found by hand'}}]),
                      {'sourceType': 'Manual'}),
    'create_issue': ((PROJECT_ID, {'name': 'New issue'}), {}),
    'delete_issue': ((PROJECT_ID, ISSUE_ID), {}),
    'delete_issues': ((PROJECT_ID, [NODE_ID]), {}),
    'get_issue_status_changes': ((PROJECT_ID, ISSUE_ID), {}),
    'get_issue_history': ((PROJECT_ID, ISSUE_ID), {'offset': 0, 'limit': 10, 'actionType': 'EDIT',
                                                   'withTrackableChanges': True}),
    'create_group': (({'name': 'New group', 'parentId': GROUP_ID, 'description': 'Team'},), {}),
    'update_group': ((GROUP_ID, {'name': 'Renamed group'}), {}),
    'delete_group': ((GROUP_ID,), {}),
    'get_group_users': ((GROUP_ID,), {}),
    'add_group_users': ((GROUP_ID, [{'userId': USER_ID, 'permissionType': 'READONLY'}]), {}),
    'update_group_user': ((GROUP_ID, USER_ID, 'EDIT'), {}),
    'remove_group_user': ((GROUP_ID, USER_ID), {}),
    'get_project_users': ((PROJECT_ID,), {}),
    'add_project_users': ((PROJECT_ID, [{'userId': USER_ID, 'permissionType': 'EDIT'}]), {}),
    'update_project_user': ((PROJECT_ID, USER_ID, 'OWNER'), {}),
    'remove_project_user': ((PROJECT_ID, USER_ID), {}),
    'create_user': (({'userName': 'New user', 'userEmail': 'new.user@example.invalid', 'userPassword': 'pw',
                      'role': 'EDITOR'},), {}),
    'update_user': ((USER_ID, {'userName': 'Renamed user', 'role': 'READONLY'}), {}),
    'delete_user': ((USER_ID,), {}),
    'confirm_user': ((USER_ID,), {'confirmed': False}),
    'block_users': (([USER_ID],), {}),
    'unblock_users': (([USER_ID],), {}),
    'get_user_projects': ((USER_ID,), {}),
    'add_user_to_projects': ((USER_ID, [PROJECT_ID], 'EDIT'), {}),
    'remove_user_from_projects': ((USER_ID, [PROJECT_ID]), {}),
    'add_users_to_projects': (([USER_ID], [PROJECT_ID], 'READONLY'), {}),
    'archive_project': ((PROJECT_ID,), {}),
    'activate_project': ((PROJECT_ID,), {}),
    'create_project': (({'name': 'New project', 'group_id': GROUP_ID, 'start_date': '2026-01-01T00:00:00.000000Z',
                         'projectTemplateID': TEMPLATE_ID, 'projectScope': '10.0.0.0/24', 'data': {'scope': 'new'}},),
                       {}),
    'delete_project': ((PROJECT_ID,), {}),
    'move_projects': (([PROJECT_ID],), {'group_id': GROUP_ID}),
    'get_statuses': ((), {}),
    'create_status': (({'name': 'waiting_vendor', 'displayName': 'Waiting for vendor', 'listOrder': 6,
                        'color': '#5C6BC0', 'icon': '$common-poker-face'},), {}),
    'update_status': (('waiting_vendor', {'displayName': 'Vendor', 'listOrder': 7}), {}),
    'delete_status': (('waiting_vendor',), {}),
    'create_project_status': ((PROJECT_ID, {'name': 'accepted_risk', 'displayName': 'Accepted risk', 'listOrder': 6,
                                            'color': '#8D6E63', 'icon': '$common-cool-face'}), {}),
    'update_project_status': ((PROJECT_ID, 'accepted_risk', {'color': '#6D4C41'}), {}),
    'delete_project_status': ((PROJECT_ID, 'accepted_risk'), {}),
    'get_issue_templates': ((), {}),
    'create_issue_template': (({'name': 'Missing headers', 'templateFields': {'name': 'Missing security headers'},
                                'templateSchema': {}},), {}),
    'get_issue_template_fields': ((), {}),
    'get_issue_template_packs': ((), {}),
    'create_issue_template_pack': (({'name': 'Web findings', 'version': '1.0.0'},), {}),
    'get_issue_template_pack': ((PACK_ID,), {}),
    'update_issue_template_pack': ((PACK_ID, {'description': 'Findings of web tests'}), {}),
    'delete_issue_template_pack': ((PACK_ID,), {}),
    'get_pack_issue_templates': ((PACK_ID,), {}),
    'create_pack_issue_template': ((PACK_ID, {'name': 'SQL injection', 'keyWords': 'sqli',
                                              'templateFields': {'name': 'SQL injection', 'effort': 8},
                                              'templateSchema': {'effort': {'displayName': 'Effort',
                                                                            'type': 'INTEGER'}}}), {}),
    'get_issue_template': ((PACK_ID, ISSUE_TEMPLATE_ID), {}),
    'update_issue_template': ((PACK_ID, ISSUE_TEMPLATE_ID, {'keyWords': 'sqli,web'}), {}),
    'delete_issue_template': ((PACK_ID, ISSUE_TEMPLATE_ID), {}),
    'get_saved_filters': ((PROJECT_ID,), {'library': False}),
    'get_saved_filter': ((FILTER_ID,), {}),
    'create_saved_filter': (({'filterName': 'Verified', 'filterText': 'status:verified', 'projectFilter': True,
                              'projectUuid': PROJECT_ID},), {}),
    'update_saved_filter': ((FILTER_ID, {'filterName': 'Verified issues'}), {}),
    'delete_saved_filter': ((FILTER_ID,), {}),
    'get_project_pages_metadata': ((PROJECT_ID,), {}),
    'get_project_pages': ((PROJECT_ID, {'findFilter': 'engagement'}), {'offset': 0, 'limit': 10, 'order': 'desc'}),
    'ping': ((), {}),
    'get_server_health': ((), {}),
    'get_service_info': ((), {}),
    'get_user_roles': ((), {}),
    'get_transport_protocols': ((), {}),
    'get_system_settings': ((), {}),
    'get_license_info': ((), {}),
    'get_license_counters': ((), {}),
    'calculate_cvss': (('CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N',), {}),
    'upload_license': (('fixture.license', ARTIFACT), {}),
    'delete_license': ((), {}),
    'get_expired_license_counters': ((), {}),
    'get_ldap_settings': ((), {}),
    'create_ldap_settings': (({'protocol': 'ldap', 'host': '127.0.0.1', 'baseDN': 'dc=example,dc=test', 'adminLogin': 'fixture', 'adminPassword': 'fixture-password', 'enabled': False},), {}),
    'update_ldap_settings': (({'protocol': 'ldap', 'host': '127.0.0.1', 'baseDN': 'dc=example,dc=test', 'adminLogin': 'fixture', 'adminPassword': 'fixture-password', 'enabled': False},), {}),
    'delete_ldap_settings': ((), {}),
    'test_ldap_connection': (({'protocol': 'ldap', 'host': '127.0.0.1', 'baseDN': 'dc=example,dc=test', 'adminLogin': 'fixture', 'adminPassword': 'fixture-password', 'enabled': False},), {}),
    'get_oidc_configs': ((), {}),
    'create_oidc_config': ((D.OIDC_TEST_CONFIG,), {}),
    'get_oidc_config': ((TEMPLATE_ID,), {}),
    'update_oidc_config': ((TEMPLATE_ID, {'provider': 'keycloak', 'url': 'http://127.0.0.1:1', 'realm': 'fixture', 'enabled': False}), {}),
    'delete_oidc_config': ((TEMPLATE_ID,), {}),
    'get_oidc_defaults': (('keycloak',), {}),
    'test_oidc_connection': (('keycloak', {'url': 'http://127.0.0.1:1', 'realm': 'fixture'}), {}),
    'update_system_settings': (({'maintenanceMode': False},), {}),
    'enroll_user_mfa': ((USER_ID,), {}),
    'confirm_user_mfa': ((USER_ID, '000000'), {}),
    'remove_user_mfa': ((USER_ID,), {}),
    'get_project_page_metadata': ((PROJECT_ID, NODE_ID), {}),
    'get_graph_hosts': ((PROJECT_ID,), {'start': 0, 'number': 50}),
    'search_graph_hosts': ((PROJECT_ID, 'ip == 10.0.0.0/24 and port == 443'), {'start': 0, 'number': 50}),
    'get_graph_nodes': ((PROJECT_ID, [NODE_ID]), {}),
    'get_graph_node_by_uuid': ((PROJECT_ID, ISSUE_ID), {}),
    'get_graph_node_neighbors': ((PROJECT_ID, ISSUE_ID), {'depth': 1}),
    'get_graph_node_counts': ((PROJECT_ID, 'port'), {}),
    'get_graph_credentials': ((PROJECT_ID,), {}),
    'create_graph_credentials': ((PROJECT_ID, [{'type': 'password', 'value': 'fixture-placeholder'}]), {}),
    'parse_graph_credentials': ((PROJECT_ID, {'columns': ['value'], 'rowSep': '\n', 'columnSep': ',',
                                             'data': 'fixture-placeholder', 'type': 'password'}), {}),
    'get_graph_apps': ((PROJECT_ID,), {}),
    'get_graph_app_requests': ((PROJECT_ID, NODE_ID), {}),
    'get_file_by_id': ((FILE_ID,), {}),
    'create_graph_app_uris': ((PROJECT_ID, NODE_ID, ['/inventory']), {}),
    'get_graph_app_uri_requests': ((PROJECT_ID, NODE_ID, NODE_ID), {}),
    'create_graph_app': ((PROJECT_ID, 'Billing API'), {}),
    'delete_graph_app': ((PROJECT_ID, APP_UUID), {}),
    'get_graph_app_categories': ((PROJECT_ID, APP_UUID), {'search': 'invoice'}),
    'create_graph_app_category': ((PROJECT_ID, APP_UUID, 'Invoices'), {'parent_uuid': CATEGORY_UUID}),
    'update_graph_app_category': ((PROJECT_ID, APP_UUID, CATEGORY_UUID, 'Invoices and payments'), {}),
    'delete_graph_app_category': ((PROJECT_ID, APP_UUID, CATEGORY_UUID), {}),
    'link_graph_app_uri_categories': ((PROJECT_ID, APP_UUID, [CATEGORY_UUID], [URI_UUID, ISSUE_ID]), {}),
    'unlink_graph_app_uri_categories': ((PROJECT_ID, APP_UUID, [CATEGORY_UUID], [URI_UUID]), {}),
    'get_graph_app_category_uris': ((PROJECT_ID, APP_UUID, CATEGORY_UUID, 0, 100, {'fullPath': 'invoice'}),
                                    {'order': '-fullPath'}),
    'get_graph_app_uris': ((PROJECT_ID, APP_UUID, 1, 25, {'findFilter': 'invoice', 'method': ['GET']}),
                           {'order': ['fullPath', '-method'], 'parentUriUuid': URI_UUID, 'uncategorized': True}),
    'get_graph_app_uri_tree': ((PROJECT_ID, APP_UUID), {'uncategorized_only': True}),
    'get_graph_app_uri': ((PROJECT_ID, APP_UUID, URI_UUID), {}),
    'update_graph_app_uri': ((PROJECT_ID, APP_UUID, URI_UUID,
                              {'method': 'POST', 'status': 201, 'detail': 'Creates an invoice'}), {}),
    'delete_graph_app_uris': ((PROJECT_ID, APP_UUID, [URI_UUID]), {}),
    'create_graph_app_uri_request': ((PROJECT_ID, APP_UUID, URI_UUID, HTTP_REQUEST, HTTP_RESPONSE), {}),
    'update_graph_app_uri_request': ((PROJECT_ID, APP_UUID, URI_UUID, REQUEST_UUID, HTTP_REQUEST, HTTP_RESPONSE),
                                     {}),
    'delete_graph_app_uri_request': ((PROJECT_ID, APP_UUID, URI_UUID, REQUEST_UUID), {}),
    'get_graph_app_uri_categories': ((PROJECT_ID, APP_UUID, URI_UUID), {}),
    'export_graph_app_uris': ((PROJECT_ID, APP_UUID, [URI_UUID]), {}),
    'import_graph_app_uris': ((PROJECT_ID, APP_UUID, ARTIFACT), {}),
    'import_graph_app_uris_from_tool': ((PROJECT_ID, APP_UUID, 'swagger', 'api.json', ARTIFACT), {}),
    'get_graph_app_uri_checklists': ((PROJECT_ID, APP_UUID, URI_UUID), {}),
    'link_graph_app_uri_checklists': ((PROJECT_ID, APP_UUID, [ISSUE_ID], [URI_UUID]), {}),
    'unlink_graph_app_uri_checklists': ((PROJECT_ID, APP_UUID, [ISSUE_ID], [URI_UUID]), {}),
    'get_graph_app_uri_issues': ((PROJECT_ID, APP_UUID, URI_UUID), {}),
    'link_graph_app_uri_issues': ((PROJECT_ID, APP_UUID, URI_UUID, [ISSUE_ID]), {}),
    'unlink_graph_app_uri_issues': ((PROJECT_ID, APP_UUID, URI_UUID, [ISSUE_ID]), {}),
    'create_graph_nodes': ((PROJECT_ID, [{'ip': '192.0.2.61'}]), {}),
    'update_graph_node': ((PROJECT_ID, NODE_ID, {'text': 'Reviewed note'}), {}),
    'delete_graph_node': ((PROJECT_ID, NODE_ID), {}),
    'create_graph_relationships': ((PROJECT_ID, [{'hostnameId': NODE_ID, 'ipId': 43}]), {}),
    'delete_graph_relationship': ((PROJECT_ID, NODE_ID, 43), {}),
    'delete_graph_hostnames': ((PROJECT_ID, [FILE_ID]), {}),
    'delete_graph_hostname_ip_links': ((PROJECT_ID, [FILE_ID], [ISSUE_ID]), {}),
    'delete_graph_ips': ((PROJECT_ID, [ISSUE_ID]), {}),
    'delete_graph_ports': ((PROJECT_ID, [FILE_ID]), {}),
    'create_graph_node_tags': ((PROJECT_ID, [{'parentNodeUuid': FILE_ID, 'tag': 'Reviewed'}]), {}),
    'delete_graph_tag': ((PROJECT_ID, FILE_ID), {}),
    'attach_checklists_to_graph_search': ((PROJECT_ID, 'ip', 'ip == 192.0.2.61', [ISSUE_ID]), {}),
    'tag_graph_search_matches': ((PROJECT_ID, 'ip', 'ip == 192.0.2.61', ['Reviewed']), {}),
    'delete_graph_search_matches': ((PROJECT_ID, 'ip', 'ip == 192.0.2.61', 'completely'), {}),
    'clear_project_graph': ((PROJECT_ID,), {}),
    'import_project_graph': ((PROJECT_ID, 'inventory.xml', ARTIFACT, 'nmap'), {}),
    'import_parsed_project_graph': ((PROJECT_ID, [{'ipv4': '192.0.2.73', 'hostnames': [], 'ports': []}]), {}),
    'import_project_graph_rows': ((PROJECT_ID, {'rows': [{'ip': '192.0.2.72'}]}), {}),
    'import_project_graph_rows_direct': ((PROJECT_ID, {'rows': [{'ip': '192.0.2.71'}]}), {}),
    'parse_project_graph_rows': ((PROJECT_ID, {'columns': ['ip'], 'rowSep': '\n', 'columnSep': ',', 'data': '192.0.2.70'}), {}),
    'get_project_snapshots': ((PROJECT_ID,), {}),
    'get_project_snapshot': ((PROJECT_ID, SNAPSHOT_ID), {}),
    'create_project_snapshot': ((PROJECT_ID, 'Baseline', 'Saved inventory'), {}),
    'update_project_snapshot': ((PROJECT_ID, SNAPSHOT_ID, {'description': 'Reviewed baseline'}), {}),
    'delete_project_snapshot': ((PROJECT_ID, SNAPSHOT_ID), {}),
    'restore_project_snapshot': ((PROJECT_ID, SNAPSHOT_ID), {}),
    'compare_project_snapshots': ((PROJECT_ID, SNAPSHOT_ID, COMPARED_SNAPSHOT_ID), {}),
    'get_wiki_page_history': ((PROJECT_ID, WIKI_PAGE_ID),
                              {'offset': 0, 'limit': 10, 'actionType': 'EDIT', 'withTrackableChanges': True}),
    'get_project_dashboard': ((PROJECT_ID,), {}),
    'get_project_feed': ((PROJECT_ID,), {'start': 0, 'number': 5, 'action': ['add', 'edit'],
                                        'entityUuid': ISSUE_ID}),
    'get_project_tasks': ((PROJECT_ID,), {'start': 0, 'number': 5}),
    'get_project_task': ((PROJECT_ID, TASK_ID), {}),
    'get_project_users_timeline': ((PROJECT_ID,), {}),
    'get_user_feed': ((USER_ID, {'projectId': [PROJECT_ID], 'entityUuid': ISSUE_ID}), {'offset': 1, 'limit': 5}),
    'get_notifications': ((), {}),
    'mark_notification_read': ((NOTIFICATION_ID,), {}),
    'get_notification_settings': ((), {}),
    'update_notification_settings': (({'issueStatusChange': False},), {}),
    'get_project_attachment': ((PROJECT_ID, FILE_ID), {}),
    'upload_file': ((PROJECT_ID, b'\x00fixture\xff'), {}),
    'upload_file_node': ((PROJECT_ID, NODE_ID, 'notes.json', b'{}\n'),
                         {'caption': 'Review notes', 'content_type': 'application/json'}),
    'get_project_task_result': ((PROJECT_ID, TASK_ID), {}),
    'export_project_template': ((TEMPLATE_ID,), {}),
    'import_project_template': (('template.zip', ARTIFACT), {}),
    'get_report_templates': ((), {}),
    'get_report_template': (('Example report.docx',), {}),
    'upload_report_template': (('Example report.docx', ARTIFACT), {}),
    'delete_report_template': (('Example report.docx',), {}),
    'get_issues_csv_metadata': ((), {}),
    'export_issues_csv': ((PROJECT_ID, {'issues': [ISSUE_ID], 'dialect': 'EXCEL'}), {}),
    'export_issues': ((PROJECT_ID, [ISSUE_ID]), {}),
    'import_issues': ((PROJECT_ID, 'issues.zip', ARTIFACT),
                      {'preserve_statuses': False, 'skip_duplicate_issues': True}),
    'export_issue_template_pack': (({'name': 'Examples', 'templates': [{'id': ISSUE_TEMPLATE_ID,
                                                                       'packId': PACK_ID}]},), {}),
    'import_issue_template_pack': ((ARTIFACT,), {}),
    'export_checklist_items': ((PROJECT_ID, [TEMPLATE_ID]), {}),
    'import_checklist_items': ((PROJECT_ID, ARTIFACT), {}),
    'export_component_settings': (([COMPONENT_ID],), {}),
    'import_component_settings': (('definitions.json', ARTIFACT), {}),
    'export_component_values': ((COMPONENT_ID,), {}),
    'import_component_values': ((COMPONENT_ID, 'values.zip', ARTIFACT), {}),
    'get_component_task': ((COMPONENT_ID, TASK_ID), {}),
    'get_component_task_result': ((COMPONENT_ID, TASK_ID), {}),
}

# Public members that are not API calls of their own. connect/disconnect are
# recorded around every run; connection() is a wrapper around them.
NOT_API_CALLS = frozenset({'connect', 'disconnect', 'connection', 'make_api_url_from', 'proxies',
                           'state', 'server', 'api_url', 'username', 'cert'})

# Minimal GET /project/{projectId} answer: update_project reads the project first.
_PROJECT = {
    'id': PROJECT_ID,
    'group': {'id': GROUP_ID},
    'projectName': 'Contract project',
    'projectDescription': None,
    'projectStartDate': '2026-01-01T00:00:00.000000Z',
    'projectEndDate': '2026-01-31T00:00:00.000000Z',
    'data': {'scope': 'old', 'keep': 'me'},
}


@dataclass
class RecordedRequest:
    """One HTTP request the library sent."""

    client: str  # 'sync' or 'async'
    call: str  # client method that sent it
    method: str
    url: str
    path: Optional[str]  # URL path relative to API_URL; None if the URL is elsewhere
    query: Dict[str, List[str]]
    json_body: Any = None
    has_json: bool = False
    form: Optional[Dict[str, Any]] = None
    raw_body: Optional[bytes] = None
    content_type: Optional[str] = None
    kwargs: Tuple[str, ...] = ()
    errors: List[str] = field(default_factory=list)

    def normalized(self) -> tuple:
        """What must be equal between the sync and async client."""
        return (self.call, self.method, self.path, self.query,
                json.dumps(self.json_body, sort_keys=True) if self.has_json else None,
                tuple(sorted(self.form.items())) if self.form is not None else None,
                self.content_type, self.raw_body)


def public_methods(cls: type) -> Set[str]:
    """Public API members of a client class (methods and properties)."""
    return {name for name in dir(cls) if not name.startswith('_')}


def api_calls(cls: type) -> Set[str]:
    return public_methods(cls) - NOT_API_CALLS


def _accepted_kwargs(func: Callable) -> Optional[Set[str]]:
    params = inspect.signature(func).parameters.values()
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params):
        return None  # accepts anything
    return {p.name for p in params}


_AIOHTTP_KWARGS = _accepted_kwargs(aiohttp.ClientSession._request)


# Minimal GET /customization/issues/{customizationId}/ answer: update_issue_schema reads the schema first.
_ISSUE_SCHEMA = {
    'id': SCHEMA_ID, 'name': 'Contract schema', 'description': 'old', 'order': ['effort'], 'isDefault': False,
    'scoreMethod': 'SIMPLE', 'assetVersion': 'SIMPLE', 'predefinedFieldsSettings': [],
    'additionalFieldsSettings': [{'name': 'effort', 'displayName': 'Effort', 'type': 'INTEGER'}],
    'structures': [], 'timestamp': '2026-01-01T00:00:00.000000Z', 'userId': USER_ID,
}

# Minimal GET /templates/issues/packs/{packId}/{templateId} answer: update_issue_template reads the template first.
_ISSUE_TEMPLATE = {
    'id': ISSUE_TEMPLATE_ID, 'packId': PACK_ID, 'name': 'SQL injection', 'keyWords': None, 'edited': False,
    'templateFields': {'name': 'SQL injection', 'effort': 8},
    'templateSchema': {'effort': {'displayName': 'Effort', 'type': 'INTEGER', 'isList': False, 'hidden': False,
                                  'allowedValues': [], 'metadata': {}}},
    'pack': {'id': PACK_ID, 'name': 'Web findings'},
}


def _response_body(method: str, path: Optional[str]) -> Any:
    if method == 'GET' and path is not None and re.fullmatch(r'/project/[^/]+', path):
        return dict(_PROJECT, data=dict(_PROJECT['data']))
    if method == 'GET' and path is not None and re.fullmatch(r'/customization/issues/[^/]+/', path):
        return dict(_ISSUE_SCHEMA)
    if method == 'GET' and path is not None and re.fullmatch(r'/templates/issues/packs/[^/]+/(?!info$)[^/]+', path):
        return dict(_ISSUE_TEMPLATE)
    if method == 'POST' and path is not None and re.fullmatch(r'/project/[^/]+/graph/issues', path):
        return [{}]  # create_issue returns the first created issue
    return {}


def _form_from_aiohttp(data: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(data, aiohttp.MultipartWriter):
        return None
    form = {}
    for part, _encoding, _te in data:
        disposition = part.headers.get('Content-Disposition', '')
        _, params = aiohttp.multipart.parse_content_disposition(disposition)
        name = params.get('name', '?')
        filename = aiohttp.multipart.content_disposition_filename(params)
        value = getattr(part, '_value', b'')
        if filename is not None:
            value = {'filename': filename, 'contentType': part.headers['Content-Type'],
                     'base64': base64.b64encode(value).decode('ascii')}
        elif isinstance(value, (bytes, bytearray)):
            value = value.decode(part.encoding or 'utf-8')
        form[name] = value
    return form


class _Recorder:
    def __init__(self, client: str) -> None:
        self.client = client
        self.call = '?'
        self.requests: List[RecordedRequest] = []

    def record(self, method: str, url: str, kwargs: Dict[str, Any], accepted: Optional[Set[str]]) -> RecordedRequest:
        split = urlsplit(str(url))
        base = f'{split.scheme}://{split.netloc}{split.path}'
        path = base[len(API_URL):] if base.startswith(API_URL) else None
        query = {k: v for k, v in parse_qs(split.query, keep_blank_values=True).items()}
        for key, value in (kwargs.get('params') or {}).items():  # a list is a repeated key, as aiohttp sends it
            query.setdefault(key, []).extend(str(v) for v in (value if isinstance(value, (list, tuple)) else [value]))
        request = RecordedRequest(
            client=self.client, call=self.call, method=method.upper(), url=str(url), path=path,
            query=query, json_body=kwargs.get('json'), has_json='json' in kwargs,
            kwargs=tuple(sorted(kwargs)),
        )
        if 'data' in kwargs:
            data = kwargs['data']
            if isinstance(data, bytes):
                request.raw_body = data
                request.content_type = (kwargs.get('headers') or {}).get('Content-Type', 'application/octet-stream')
            else:
                request.form = _form_from_aiohttp(data)
                if request.form is None:
                    request.errors.append(f'unsupported data= payload: {type(data).__name__}')
        if accepted is not None:
            unknown = sorted(set(kwargs) - accepted)
            if unknown:
                request.errors.append(f'{self.client} transport does not accept: {", ".join(unknown)}')
        if path is None:
            request.errors.append(f'URL is outside {API_URL}: {url}')
        self.requests.append(request)
        return request


class _AsyncResponse:
    def __init__(self, body: Any) -> None:
        self.status = 200
        self.content_type = 'application/json'
        self._body = body
        self.cookies = {'BSESSIONID': SimpleNamespace(value='contract-session')}
        self.request_info = SimpleNamespace(headers={})

    async def json(self) -> Any:
        return self._body

    async def read(self) -> bytes:
        return json.dumps(self._body).encode()

    async def __aenter__(self) -> '_AsyncResponse':
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None


class _AsyncSession:
    """Stands in for ``aiohttp.ClientSession`` inside ``AsyncHTTPClient``."""

    def __init__(self, recorder: _Recorder) -> None:
        self._recorder = recorder
        self.headers: Dict[str, str] = {}
        self.closed = False

    def _respond(self, method: str, url: str, kwargs: Dict[str, Any]) -> _AsyncResponse:
        request = self._recorder.record(method, url, kwargs, _AIOHTTP_KWARGS)
        return _AsyncResponse(_response_body(request.method, request.path))

    def request(self, method: str, url: str, **kwargs: Any) -> _AsyncResponse:
        return self._respond(method, url, kwargs)

    async def post(self, url: str, **kwargs: Any) -> _AsyncResponse:
        return self._respond('POST', url, kwargs)

    async def delete(self, url: str, **kwargs: Any) -> _AsyncResponse:
        return self._respond('DELETE', url, kwargs)

    async def close(self) -> None:
        self.closed = True


def _scenario_names(cls: type) -> List[str]:
    return sorted(name for name in SCENARIOS if hasattr(cls, name))


def record_sync() -> List[RecordedRequest]:
    """Through the real blocking facade: RestClient -> synchronicity -> AsyncRestClient."""
    recorder = _Recorder('sync')
    client = RestClient(server=SERVER, username=USERNAME, password=PASSWORD)
    _async_client_of(client).http_client.session = _AsyncSession(recorder)  # connect() keeps an open session
    recorder.call = 'connect'
    client.connect()
    for name in _scenario_names(RestClient):
        args, kwargs = SCENARIOS[name]
        recorder.call = name
        getattr(client, name)(*deepcopy(args), **deepcopy(kwargs))
    recorder.call = 'disconnect'
    client.disconnect()
    return recorder.requests


async def _record_async() -> List[RecordedRequest]:
    recorder = _Recorder('async')
    client = AsyncRestClient(server=SERVER, username=USERNAME, password=PASSWORD)
    client.http_client.session = _AsyncSession(recorder)  # connect() keeps an open session
    recorder.call = 'connect'
    await client.connect()
    for name in _scenario_names(AsyncRestClient):
        args, kwargs = SCENARIOS[name]
        recorder.call = name
        await getattr(client, name)(*deepcopy(args), **deepcopy(kwargs))
    recorder.call = 'disconnect'
    await client.disconnect()
    return recorder.requests


def record_async() -> List[RecordedRequest]:
    return asyncio.run(_record_async())


def record_all() -> List[RecordedRequest]:
    return record_sync() + record_async()


def used_operations(spec: Dict[str, Any], recorded: List[RecordedRequest]) -> Tuple[Set[Operation], List[RecordedRequest]]:
    """Map recorded requests to spec operations; also return the ones that match nothing."""
    from hivecontract.spec import get_operation, match_path

    found: Set[Operation] = set()
    unmatched: List[RecordedRequest] = []
    for request in recorded:
        matched = match_path(spec, request.path) if request.path is not None else None
        operation = Operation(matched[0], request.method) if matched else None
        if operation is None or get_operation(spec, operation) is None:
            unmatched.append(request)
        else:
            found.add(operation)
    return found, unmatched
