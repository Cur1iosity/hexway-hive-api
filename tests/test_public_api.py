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
_PACK = [('pack_id', P.POSITIONAL_OR_KEYWORD, P.empty)]
_COMPONENT = [('settings_id', P.POSITIONAL_OR_KEYWORD, P.empty)]
_COMPONENT_VALUE = _COMPONENT + [('value_id', P.POSITIONAL_OR_KEYWORD, P.empty)]
_AUTH = [('server', P.KEYWORD_ONLY, None), ('api_url', P.KEYWORD_ONLY, None),
         ('username', P.KEYWORD_ONLY, None), ('password', P.KEYWORD_ONLY, None)]
METHODS = {
    'get_component_settings': [],
    'create_component_settings': [('settings', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_component_settings': _COMPONENT + [('settings', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_component_settings': _COMPONENT,
    'get_component_values': _COMPONENT,
    'upload_component_file': _COMPONENT + [('filename', P.POSITIONAL_OR_KEYWORD, P.empty),
                                          ('content', P.POSITIONAL_OR_KEYWORD, P.empty),
                                          ('content_type', P.POSITIONAL_OR_KEYWORD, 'application/octet-stream')],
    'get_component_file': _COMPONENT + [('file_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'link_component_file_to_value': _COMPONENT + [('file_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                                 ('value_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_component_value': _COMPONENT + [('value', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_component_value': _COMPONENT_VALUE + [('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_component_value': _COMPONENT_VALUE,
    'delete_project_component_value': _ID + [('project_value_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_checklist_templates': [],
    'get_checklist_template': [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_checklist_template': [('template', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_checklist_template': [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_checklist_template': [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_checklist_status_templates': [],
    'create_checklist_status_template': [('status', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_checklist_status_template': [('name', P.POSITIONAL_OR_KEYWORD, P.empty), ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_checklist_status_template': [('name', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_checklist_statuses': _ID,
    'create_project_checklist_status': _ID + [('status', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_project_checklist_status': _ID + [('name', P.POSITIONAL_OR_KEYWORD, P.empty), ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_project_checklist_status': _ID + [('name', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_checklist_status_statistics': _ID,
    'get_checklist_history': _ID + [('checklist_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('params', P.VAR_KEYWORD, P.empty)],
    'get_project_checklist': _ID + [('params', P.VAR_KEYWORD, P.empty)],
    'get_checklist_dashboard': _ID + [('params', P.VAR_KEYWORD, P.empty)],
    'create_checklist_items': _ID + [('items', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_checklist_items': _ID + [('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_checklist_item': _ID + [('item_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_checklist_item': _ID + [('item_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_checklist_items': _ID + [('item_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'assign_checklist_items': _ID + [('item_ids', P.POSITIONAL_OR_KEYWORD, P.empty), ('user_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'unassign_checklist_items': _ID + [('item_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'link_checklist_issues': _ID + [('item_uuids', P.POSITIONAL_OR_KEYWORD, P.empty), ('issue_uuids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'unlink_checklist_issue': _ID + [('item_uuid', P.POSITIONAL_OR_KEYWORD, P.empty), ('issue_uuid', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'connect': _AUTH + [('other', P.VAR_KEYWORD, P.empty)],
    'disconnect': [],
    'connection': [('kwargs', P.VAR_KEYWORD, P.empty)],
    'make_api_url_from': [('server', P.POSITIONAL_OR_KEYWORD, P.empty),
                          ('port', P.POSITIONAL_OR_KEYWORD, None)],
    'get_project': _ID,
    'get_projects': [('filters', P.POSITIONAL_OR_KEYWORD, None), ('params', P.VAR_KEYWORD, P.empty)],
    'get_file': _ID + [('file_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issues': _ID + [('offset', P.POSITIONAL_OR_KEYWORD, 0), ('limit', P.POSITIONAL_OR_KEYWORD, 100),
                         ('filters', P.POSITIONAL_OR_KEYWORD, None), ('params', P.VAR_KEYWORD, P.empty)],
    'get_issue': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'filter_project_assets': _ID + [('filters', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'check_issue_move': [('origin_project_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                         ('target_project_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'move_issues': [('origin_project_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                    ('target_project_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                    ('issue_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_assets': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_issue_assets': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                  ('assets', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_asset': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                              ('asset_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_issue_asset': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                 ('asset_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                 ('asset', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_issue_asset': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                 ('asset_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_issue_component_value': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                           ('value_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'link_checklist_nodes': _ID + [('item_uuids', P.POSITIONAL_OR_KEYWORD, P.empty),
                                   ('node_uuids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_checklist_node_link': _ID + [('item_uuid', P.POSITIONAL_OR_KEYWORD, P.empty),
                                         ('node_uuid', P.POSITIONAL_OR_KEYWORD, P.empty),
                                         ('done', P.POSITIONAL_OR_KEYWORD, P.empty),
                                         ('resolution', P.POSITIONAL_OR_KEYWORD, None)],
    'unlink_checklist_node': _ID + [('item_uuid', P.POSITIONAL_OR_KEYWORD, P.empty),
                                    ('node_uuid', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_uuids': _ID,
    'get_issue_ids': _ID,
    'get_all_issues': [('filters', P.POSITIONAL_OR_KEYWORD, None), ('params', P.VAR_KEYWORD, P.empty)],
    'get_issue_schemas': [],
    'get_issue_schema': [('schema_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_issue_schema': [('schema', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_issue_schema': [('schema_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                            ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_issue_schema': [('schema_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_fields': [],
    'get_project_issue_schema': _ID,
    'set_project_issue_schema': _ID + [('schema_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_statuses': _ID,
    'get_users': [('params', P.VAR_KEYWORD, P.empty)],
    'get_user': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_me': [],
    'ping': [],
    'get_server_health': [],
    'get_service_info': [],
    'get_user_roles': [],
    'get_transport_protocols': [],
    'get_system_settings': [],
    'get_license_info': [],
    'get_license_counters': [],
    'calculate_cvss': [('vector', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_templates': [('params', P.VAR_KEYWORD, P.empty)],
    'get_project_template': [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_project_template': [('template', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_project_template': [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_project_template': [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_fields': [],
    'get_groups': [],
    'get_group': [('group_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_project': _ID + [('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_issue': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                           ('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'archive_project': _ID,
    'activate_project': _ID,
    'create_project': [('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_project': _ID,
    'move_projects': [('project_ids', P.POSITIONAL_OR_KEYWORD, P.empty),
                      ('group_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_issues': _ID + [('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_issues': _ID + [('issues', P.POSITIONAL_OR_KEYWORD, P.empty), ('params', P.VAR_KEYWORD, P.empty)],
    'create_issue': _ID + [('issue', P.POSITIONAL_OR_KEYWORD, P.empty), ('params', P.VAR_KEYWORD, P.empty)],
    'delete_issue': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_issues': _ID + [('issue_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_status_changes': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_history': _ID + [('issue_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('params', P.VAR_KEYWORD, P.empty)],
    'create_group': [('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_group': [('group_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_group': [('group_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_group_users': [('group_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'add_group_users': [('group_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('users', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_group_user': [('group_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('user_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                          ('permission', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'remove_group_user': [('group_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                          ('user_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_users': _ID,
    'add_project_users': _ID + [('users', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_project_user': _ID + [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                  ('permission', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'remove_project_user': _ID + [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_user': [('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_user': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_user': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'confirm_user': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty), ('confirmed', P.POSITIONAL_OR_KEYWORD, True)],
    'block_users': [('user_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'unblock_users': [('user_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_user_projects': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'add_user_to_projects': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                             ('project_ids', P.POSITIONAL_OR_KEYWORD, P.empty),
                             ('permission', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'remove_user_from_projects': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                  ('project_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'add_users_to_projects': [('user_ids', P.POSITIONAL_OR_KEYWORD, P.empty),
                              ('project_ids', P.POSITIONAL_OR_KEYWORD, P.empty),
                              ('permission', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_statuses': [],
    'create_status': [('status', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_status': [('name', P.POSITIONAL_OR_KEYWORD, P.empty), ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_status': [('name', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_project_status': _ID + [('status', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_project_status': _ID + [('name', P.POSITIONAL_OR_KEYWORD, P.empty),
                                    ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_project_status': _ID + [('name', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_templates': [],
    'create_issue_template': [('template', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_template_fields': [],
    'get_issue_template_packs': [],
    'create_issue_template_pack': [('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_template_pack': _PACK,
    'update_issue_template_pack': _PACK + [('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_issue_template_pack': _PACK,
    'get_pack_issue_templates': _PACK,
    'create_pack_issue_template': _PACK + [('template', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issue_template': _PACK + [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_issue_template': _PACK + [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                      ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_issue_template': _PACK + [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_saved_filters': [('project_id', P.POSITIONAL_OR_KEYWORD, None), ('params', P.VAR_KEYWORD, P.empty)],
    'get_saved_filter': [('filter_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_saved_filter': [('fields', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_saved_filter': [('filter_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                            ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_saved_filter': [('filter_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_pages_metadata': _ID,
    'get_project_pages': _ID + [('filters', P.POSITIONAL_OR_KEYWORD, None), ('params', P.VAR_KEYWORD, P.empty)],
    'get_project_page_metadata': _ID + [('node_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_graph_hosts': _ID + [('params', P.VAR_KEYWORD, P.empty)],
    'search_graph_hosts': _ID + [('search', P.POSITIONAL_OR_KEYWORD, P.empty), ('params', P.VAR_KEYWORD, P.empty)],
    'get_graph_nodes': _ID + [('node_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_graph_node_by_uuid': _ID + [('node_uuid', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_graph_node_neighbors': _ID + [('node_uuid', P.POSITIONAL_OR_KEYWORD, P.empty),
                                       ('params', P.VAR_KEYWORD, P.empty)],
    'get_graph_node_counts': _ID + [('label', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_graph_apps': _ID,
    'get_graph_app_requests': _ID + [('app_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_snapshots': _ID,
    'get_project_snapshot': _ID + [('snapshot_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'create_project_snapshot': _ID + [('name', P.POSITIONAL_OR_KEYWORD, P.empty),
                                      ('description', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'update_project_snapshot': _ID + [('snapshot_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                      ('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_project_snapshot': _ID + [('snapshot_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'restore_project_snapshot': _ID + [('snapshot_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'compare_project_snapshots': _ID + [('base_snapshot_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                        ('compared_snapshot_id', P.POSITIONAL_OR_KEYWORD, None)],
    'get_wiki_page_history': _ID + [('wiki_page_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                   ('params', P.VAR_KEYWORD, P.empty)],
    'get_project_dashboard': _ID,
    'get_project_feed': _ID + [('params', P.VAR_KEYWORD, P.empty)],
    'get_project_tasks': _ID + [('params', P.VAR_KEYWORD, P.empty)],
    'get_project_task': _ID + [('task_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_users_timeline': _ID,
    'get_user_feed': [('user_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                      ('filters', P.POSITIONAL_OR_KEYWORD, None), ('params', P.VAR_KEYWORD, P.empty)],
    'get_notifications': [],
    'mark_notification_read': [('notification_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_notification_settings': [],
    'update_notification_settings': [('changes', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_project_attachment': _ID + [('attachment_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'upload_file': _ID + [('content', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'upload_file_node': _ID + [('node_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                               ('filename', P.POSITIONAL_OR_KEYWORD, P.empty),
                               ('content', P.POSITIONAL_OR_KEYWORD, P.empty),
                               ('caption', P.KEYWORD_ONLY, ''),
                               ('content_type', P.KEYWORD_ONLY, 'application/octet-stream')],
    'get_project_task_result': _ID + [('task_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'export_project_template': [('template_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'import_project_template': [('filename', P.POSITIONAL_OR_KEYWORD, P.empty),
                                ('content', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_report_templates': [],
    'get_report_template': [('template_name', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'upload_report_template': [('filename', P.POSITIONAL_OR_KEYWORD, P.empty),
                               ('content', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'delete_report_template': [('template_name', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_issues_csv_metadata': [],
    'export_issues_csv': _ID + [('options', P.POSITIONAL_OR_KEYWORD, None)],
    'export_issues': _ID + [('issue_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'import_issues': _ID + [('filename', P.POSITIONAL_OR_KEYWORD, P.empty),
                            ('content', P.POSITIONAL_OR_KEYWORD, P.empty),
                            ('preserve_statuses', P.KEYWORD_ONLY, None),
                            ('skip_duplicate_issues', P.KEYWORD_ONLY, None)],
    'export_issue_template_pack': [('pack', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'import_issue_template_pack': [('content', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'export_checklist_items': _ID + [('checklist_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'import_checklist_items': _ID + [('content', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'export_component_settings': [('settings_ids', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'import_component_settings': [('filename', P.POSITIONAL_OR_KEYWORD, P.empty),
                                  ('content', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'export_component_values': [('settings_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'import_component_values': [('settings_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                ('filename', P.POSITIONAL_OR_KEYWORD, P.empty),
                                ('content', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_component_task': [('settings_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                           ('task_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
    'get_component_task_result': [('settings_id', P.POSITIONAL_OR_KEYWORD, P.empty),
                                  ('task_id', P.POSITIONAL_OR_KEYWORD, P.empty)],
}
PROPERTIES = {'proxies', 'state', 'server', 'api_url', 'username', 'cert'}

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
    missing = expected - recorder.public_methods(cls)
    assert not missing, f'{cls.__name__} lost public members: {sorted(missing)}'


@pytest.mark.parametrize('cls', [RestClient, AsyncRestClient], ids=lambda c: c.__name__)
@pytest.mark.parametrize('name', sorted(METHODS))
def test_method_parameters(cls, name):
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
