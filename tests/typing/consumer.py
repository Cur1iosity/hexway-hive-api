"""What a type checker sees as a user of the library. Checked by mypy in CI, never run.

    python -m mypy tests/typing/consumer.py

``assert_type`` fails the check when an inferred type differs.
"""

from typing import Any, assert_type

from hexway_hive_api import AsyncRestClient, RestClient
from hexway_hive_api.rest.enums import ClientState
from hexway_hive_api.rest.exceptions import HiveRestError

AUTH = {'server': 'https://hive.example.com', 'username': 'u', 'password': 'p'}


def blocking() -> None:
    client = RestClient(server='https://hive.example.com', username='u', password='p', verify=False)
    assert_type(client.state, ClientState)
    assert_type(client.api_url, str | None)
    with RestClient().connection(**AUTH) as connected:
        assert_type(connected, RestClient)
        assert_type(connected.get_project('p'), dict[str, Any])
        assert_type(connected.get_project_pages('p', {'findFilter': 'engagement'}, limit=10), dict[str, Any])
        assert_type(connected.get_wiki_page_history('p', 'w', withTrackableChanges=True), dict[str, Any])
        assert_type(connected.get_project_dashboard('p'), dict[str, Any])
        assert_type(connected.get_project_feed('p', action=['add', 'edit']), list[dict[str, Any]])
        assert_type(connected.get_project_tasks('p', number=5), list[dict[str, Any]])
        assert_type(connected.get_project_task('p', 't'), dict[str, Any])
        assert_type(connected.get_project_users_timeline('p'), dict[str, Any])
        assert_type(connected.get_user_feed('u', {'projectId': ['p']}, limit=5), dict[str, Any])
        assert_type(connected.get_notifications(), list[dict[str, Any]])
        assert_type(connected.mark_notification_read('n'), None)
        assert_type(connected.get_notification_settings(), dict[str, Any])
        assert_type(connected.update_notification_settings({'issueStatusChange': False}), dict[str, Any])
        assert_type(connected.get_projects(offset=0, limit=10), dict[str, Any])
        assert_type(connected.get_projects({'isArchived': False}, limit=-1), dict[str, Any])
        assert_type(connected.get_issues('p', limit=5), dict[str, Any])
        assert_type(connected.get_issues('p', filters={'status': ['verified']}, order='name'), dict[str, Any])
        assert_type(connected.get_issue('p', 'i'), dict[str, Any])
        assert_type(connected.filter_project_assets('p', {'ip': '192.0.2.1'}), dict[str, Any])
        assert_type(connected.check_issue_move('p', 'target'), list[str])
        assert_type(connected.move_issues('p', 'target', ['i']), dict[str, Any])
        assert_type(connected.get_issue_assets('p', 'i'), list[dict[str, Any]])
        assert_type(connected.create_issue_assets('p', 'i', [{'hostname': 'inventory.example.test'}]), list[dict[str, Any]])
        assert_type(connected.get_issue_asset('p', 'i', 'a'), dict[str, Any])
        assert_type(connected.update_issue_asset('p', 'i', 'a', {'path': '/index'}), dict[str, Any])
        assert_type(connected.delete_issue_asset('p', 'i', 'a'), dict[str, Any])
        assert_type(connected.delete_issue_component_value('p', 'i', 'v'), dict[str, Any])
        assert_type(connected.link_checklist_nodes('p', ['i'], ['n']), None)
        assert_type(connected.update_checklist_node_link('p', 'i', 'n', 'done'), dict[str, Any])
        assert_type(connected.unlink_checklist_node('p', 'i', 'n'), dict[str, Any])
        assert_type(connected.get_issue_uuids('p'), list[str])
        assert_type(connected.get_issue_ids('p'), list[int])
        assert_type(connected.get_issue_schemas(), list[dict[str, Any]])
        assert_type(connected.update_issue_schema('s', {'name': 'n'}), dict[str, Any])
        assert_type(connected.set_project_issue_schema('p', 's'), dict[str, Any])
        assert_type(connected.get_project_statuses('p'), list[dict[str, Any]])
        assert_type(connected.get_all_issues({'findFilter': 'sql'}, limit=-1), dict[str, Any])
        assert_type(connected.get_users(), list[dict[str, Any]])
        assert_type(connected.get_users(role='EDITOR', confirmed=True), list[dict[str, Any]])
        assert_type(connected.get_user('u'), dict[str, Any])
        assert_type(connected.get_me(), dict[str, Any])
        assert_type(connected.get_project_templates(limit=10), dict[str, Any])
        assert_type(connected.get_project_template('t'), dict[str, Any])
        assert_type(connected.create_project_template({'name': 'Project template'}), dict[str, Any])
        assert_type(connected.update_project_template('t', {'description': 'Updated description'}), dict[str, Any])
        assert_type(connected.delete_project_template('t'), None)
        assert_type(connected.get_project_fields(), list[dict[str, Any]])
        assert_type(connected.get_groups(), dict[str, Any])
        assert_type(connected.get_group('g'), dict[str, Any])
        assert_type(connected.get_file('p', 'f'), bytes)
        assert_type(connected.get_project_attachment('p', 'a'), bytes)
        assert_type(connected.upload_file('p', b'data'), dict[str, Any])
        assert_type(connected.upload_file_node('p', 1, 'notes.json', b'{}', content_type='application/json'),
                    dict[str, Any])
        assert_type(connected.get_project_task_result('p', 't'), bytes)
        assert_type(connected.export_project_template('t'), bytes)
        assert_type(connected.import_project_template('template.zip', b'zip'), dict[str, Any])
        assert_type(connected.get_report_templates(), list[str])
        assert_type(connected.get_report_template('Example.docx'), bytes)
        assert_type(connected.upload_report_template('Example.docx', b'docx'), None)
        assert_type(connected.delete_report_template('Example.docx'), None)
        assert_type(connected.get_issues_csv_metadata(), dict[str, Any])
        assert_type(connected.export_issues_csv('p', {'issues': ['i']}), bytes)
        assert_type(connected.export_issues('p', ['i']), dict[str, Any])
        assert_type(connected.import_issues('p', 'issues.zip', b'zip', preserve_statuses=True), dict[str, Any])
        assert_type(connected.export_issue_template_pack({'name': 'Examples', 'templates': []}), bytes)
        assert_type(connected.import_issue_template_pack(b'zip'), dict[str, Any])
        assert_type(connected.export_checklist_items('p', ['c']), bytes)
        assert_type(connected.import_checklist_items('p', b'zip'), dict[str, Any])
        assert_type(connected.export_component_settings(['c']), bytes)
        assert_type(connected.import_component_settings('settings.json', b'[]'), list[dict[str, Any]])
        assert_type(connected.export_component_values('c'), dict[str, Any])
        assert_type(connected.import_component_values('c', 'values.zip', b'zip'), dict[str, Any])
        assert_type(connected.get_component_task('c', 't'), dict[str, Any])
        assert_type(connected.get_component_task_result('c', 't'), bytes)
        assert_type(connected.upload_component_file('c', 'inventory.bin', b'data'), dict[str, Any])
        assert_type(connected.get_component_file('c', 'f'), bytes)
        assert_type(connected.link_component_file_to_value('c', 'f', 'v'), dict[str, Any])
        assert_type(connected.get_project_page_metadata('p', 42), dict[str, Any])
        assert_type(connected.ping(), str)
        assert_type(connected.get_server_health(), dict[str, Any])
        assert_type(connected.get_service_info(), dict[str, Any])
        assert_type(connected.get_user_roles(), list[dict[str, Any]])
        assert_type(connected.get_transport_protocols(), list[str])
        assert_type(connected.get_system_settings(), dict[str, Any])
        assert_type(connected.get_license_info(), dict[str, Any])
        assert_type(connected.get_license_counters(), dict[str, Any])
        assert_type(connected.calculate_cvss('CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N'), dict[str, Any])
        assert_type(connected.upload_license('fixture.license', b'data'), None)
        assert_type(connected.delete_license(), None)
        assert_type(connected.get_expired_license_counters(), dict[str, Any])
        assert_type(connected.get_ldap_settings(), dict[str, Any])
        assert_type(connected.create_ldap_settings({'host': '127.0.0.1'}), dict[str, Any])
        assert_type(connected.update_ldap_settings({'host': '127.0.0.1'}), dict[str, Any])
        assert_type(connected.delete_ldap_settings(), None)
        assert_type(connected.test_ldap_connection({'host': '127.0.0.1'}), dict[str, Any])
        assert_type(connected.get_oidc_configs(), list[dict[str, Any]])
        assert_type(connected.create_oidc_config({'enabled': False}), dict[str, Any])
        assert_type(connected.get_oidc_config('fixture'), dict[str, Any])
        assert_type(connected.update_oidc_config('fixture', {'enabled': False}), dict[str, Any])
        assert_type(connected.delete_oidc_config('fixture'), None)
        assert_type(connected.get_oidc_defaults('keycloak'), dict[str, Any])
        assert_type(
            connected.test_oidc_connection('keycloak', {'url': 'http://127.0.0.1:1', 'realm': 'fixture'}),
            dict[str, Any],
        )
        assert_type(connected.update_system_settings({'maintenanceMode': False}), dict[str, Any])
        assert_type(connected.enroll_user_mfa('fixture'), dict[str, Any])
        assert_type(connected.confirm_user_mfa('fixture', '000000'), None)
        assert_type(connected.remove_user_mfa('fixture'), None)
        assert_type(connected.get_graph_hosts('p', start=0, number=50), dict[str, Any])
        assert_type(connected.search_graph_hosts('p', 'port == 443', number=10), dict[str, Any])
        assert_type(connected.get_graph_nodes('p', [42, 43]), list[dict[str, Any]])
        assert_type(connected.get_graph_node_by_uuid('p', 'n'), dict[str, Any])
        assert_type(connected.get_graph_node_neighbors('p', 'n', depth=1), dict[str, Any])
        assert_type(connected.get_graph_node_counts('p', 'port'), list[dict[str, Any]])
        assert_type(connected.get_graph_credentials('p'), list[dict[str, Any]])
        assert_type(connected.create_graph_credentials('p', [{'type': 'password', 'value': 'fixture'}]),
                    list[dict[str, Any]])
        assert_type(connected.parse_graph_credentials('p', {'columns': ['value']}), list[dict[str, Any]])
        assert_type(connected.get_graph_apps('p'), list[dict[str, Any]])
        assert_type(connected.get_graph_app_requests('p', 42), list[dict[str, Any]])
        assert_type(connected.get_file_by_id('fixture'), bytes)
        assert_type(connected.create_graph_app_uris('fixture', 42, ['/inventory']), list[dict[str, Any]])
        assert_type(connected.get_graph_app_uri_requests('fixture', 42, 42), list[dict[str, Any]])
        assert_type(connected.create_graph_nodes('fixture', [{'ip': '192.0.2.61'}]), list[dict[str, Any]])
        assert_type(connected.update_graph_node('fixture', 42, {'text': 'Reviewed note'}), dict[str, Any])
        assert_type(connected.delete_graph_node('fixture', 42), dict[str, Any])
        assert_type(
            connected.create_graph_relationships('fixture', [{'hostnameId': 42, 'ipId': 43}]),
            list[dict[str, Any]],
        )
        assert_type(connected.delete_graph_relationship('fixture', 42, 43), dict[str, Any])
        assert_type(connected.delete_graph_hostnames('fixture', ['fixture']), list[str])
        assert_type(connected.delete_graph_hostname_ip_links('fixture', ['fixture'], ['fixture']), None)
        assert_type(connected.delete_graph_ips('fixture', ['fixture']), list[str])
        assert_type(connected.delete_graph_ports('fixture', ['fixture']), list[str])
        assert_type(
            connected.create_graph_node_tags('fixture', [{'parentNodeUuid': 'fixture', 'tag': 'Reviewed'}]),
            list[dict[str, Any]],
        )
        assert_type(connected.delete_graph_tag('fixture', 'fixture'), dict[str, Any])
        assert_type(
            connected.attach_checklists_to_graph_search('fixture', 'ip', 'ip == 192.0.2.61', ['fixture']),
            dict[str, Any],
        )
        assert_type(
            connected.tag_graph_search_matches('fixture', 'ip', 'ip == 192.0.2.61', ['Reviewed']),
            dict[str, Any],
        )
        assert_type(
            connected.delete_graph_search_matches('fixture', 'ip', 'ip == 192.0.2.61', 'completely'),
            dict[str, Any],
        )
        assert_type(connected.clear_project_graph('fixture'), dict[str, Any])
        assert_type(connected.import_project_graph('fixture', 'inventory.xml', b'data', 'nmap'), dict[str, Any])
        assert_type(
            connected.import_parsed_project_graph('fixture', [{'ipv4': '192.0.2.73', 'hostnames': [], 'ports': []}]),
            dict[str, Any],
        )
        assert_type(connected.import_project_graph_rows('fixture', {'rows': [{'ip': '192.0.2.72'}]}), dict[str, Any])
        assert_type(
            connected.import_project_graph_rows_direct('fixture', {'rows': [{'ip': '192.0.2.71'}]}),
            dict[str, Any],
        )
        assert_type(
            connected.parse_project_graph_rows('fixture', {'columns': ['ip'], 'rowSep': '\n', 'columnSep': ',', 'data': '192.0.2.70'}),
            list[dict[str, Any]],
        )
        assert_type(connected.get_project_snapshots('p'), list[dict[str, Any]])
        assert_type(connected.get_project_snapshot('p', 's'), dict[str, Any])
        assert_type(connected.create_project_snapshot('p', 'Baseline', 'Saved inventory'), dict[str, Any])
        assert_type(connected.update_project_snapshot('p', 's', {'description': 'Reviewed'}), dict[str, Any])
        assert_type(connected.delete_project_snapshot('p', 's'), dict[str, Any])
        assert_type(connected.restore_project_snapshot('p', 's'), dict[str, Any])
        assert_type(connected.compare_project_snapshots('p', 'baseline', 'retest'), dict[str, Any])
        assert_type(connected.update_project('p', {'name': 'n'}), dict[str, Any])
        assert_type(connected.create_project({'name': 'n', 'group_id': 'g'}), dict[str, Any])
        assert_type(connected.delete_project('p'), dict[str, Any])
        assert_type(connected.move_projects(['p'], 'g'), None)
        assert_type(connected.create_issues('p', [{'name': 'n'}], sourceType='Nessus'), list[dict[str, Any]])
        assert_type(connected.create_issue('p', {'name': 'n'}), dict[str, Any])
        assert_type(connected.update_issues('p', [{'uuid': 'i', 'status': 'verified'}]), list[dict[str, Any]])
        assert_type(connected.delete_issue('p', 'i'), dict[str, Any])
        assert_type(connected.delete_issues('p', [42]), None)
        assert_type(connected.get_issue_status_changes('p', 'i'), list[dict[str, Any]])
        assert_type(connected.get_issue_history('p', 'i', limit=10, withTrackableChanges=True), dict[str, Any])
        assert_type(connected.create_group({'name': 'n', 'parentId': 'g'}), dict[str, Any])
        assert_type(connected.update_group('g', {'name': 'n'}), dict[str, Any])
        assert_type(connected.delete_group('g'), dict[str, Any])
        assert_type(connected.get_group_users('g'), list[dict[str, Any]])
        assert_type(connected.add_group_users('g', [{'userId': 'u', 'permissionType': 'READONLY'}]), dict[str, Any])
        assert_type(connected.update_group_user('g', 'u', 'EDIT'), dict[str, Any])
        assert_type(connected.remove_group_user('g', 'u'), dict[str, Any])
        assert_type(connected.get_project_users('p'), list[dict[str, Any]])
        assert_type(connected.add_project_users('p', [{'userId': 'u', 'permissionType': 'EDIT'}]), dict[str, Any])
        assert_type(connected.update_project_user('p', 'u', 'OWNER'), dict[str, Any])
        assert_type(connected.remove_project_user('p', 'u'), dict[str, Any])
        assert_type(connected.create_user({'userName': 'n', 'userEmail': 'e@x', 'userPassword': 'p'}), dict[str, Any])
        assert_type(connected.update_user('u', {'role': 'READONLY'}), dict[str, Any])
        assert_type(connected.delete_user('u'), dict[str, Any])
        assert_type(connected.confirm_user('u', confirmed=False), dict[str, Any])
        assert_type(connected.block_users(['u']), list[dict[str, Any]])
        assert_type(connected.unblock_users(['u']), list[dict[str, Any]])
        assert_type(connected.get_user_projects('u'), dict[str, Any])
        assert_type(connected.add_user_to_projects('u', ['p'], 'EDIT'), list[dict[str, Any]])
        assert_type(connected.remove_user_from_projects('u', ['p']), list[dict[str, Any]])
        assert_type(connected.add_users_to_projects(['u'], ['p'], 'READONLY'), list[dict[str, Any]])
        assert_type(connected.create_status({'name': 'n', 'displayName': 'N', 'listOrder': 6, 'color': '#000000',
                                             'icon': '$common-ghost'}), dict[str, Any])
        assert_type(connected.update_status('n', {'displayName': 'N'}), dict[str, Any])
        assert_type(connected.delete_status('n'), dict[str, Any])
        assert_type(connected.create_project_status('p', {'name': 'n'}), dict[str, Any])
        assert_type(connected.update_project_status('p', 'n', {'color': '#ffffff'}), dict[str, Any])
        assert_type(connected.delete_project_status('p', 'n'), dict[str, Any])
        assert_type(connected.get_issue_templates(), list[dict[str, Any]])
        assert_type(connected.create_issue_template({'name': 'n', 'templateFields': {}, 'templateSchema': {}}),
                    dict[str, Any])
        assert_type(connected.get_issue_template_fields(), list[dict[str, Any]])
        assert_type(connected.get_issue_template_packs(), list[dict[str, Any]])
        assert_type(connected.create_issue_template_pack({'name': 'n'}), dict[str, Any])
        assert_type(connected.get_issue_template_pack('k'), dict[str, Any])
        assert_type(connected.update_issue_template_pack('k', {'version': '2.0.0'}), dict[str, Any])
        assert_type(connected.delete_issue_template_pack('k'), dict[str, Any])
        assert_type(connected.get_pack_issue_templates('k'), list[dict[str, Any]])
        assert_type(connected.create_pack_issue_template('k', {'name': 'n'}), dict[str, Any])
        assert_type(connected.get_issue_template('k', 't'), dict[str, Any])
        assert_type(connected.update_issue_template('k', 't', {'keyWords': None}), dict[str, Any])
        assert_type(connected.delete_issue_template('k', 't'), dict[str, Any])
        assert_type(connected.get_saved_filters(), dict[str, Any])
        assert_type(connected.get_saved_filters('p', library=False), dict[str, Any])
        assert_type(connected.get_saved_filter('f'), dict[str, Any])
        assert_type(connected.create_saved_filter({'filterName': 'n', 'filterText': 't', 'userFilter': True}),
                    dict[str, Any])
        assert_type(connected.update_saved_filter('f', {'filterName': 'n'}), dict[str, Any])
        assert_type(connected.delete_saved_filter('f'), None)
    assert_type(client.connect(server='https://hive.example.com', username='u', password='p'), RestClient)
    assert_type(client.disconnect(), bool)
    assert_type(client.get_project_checklist('project'), list[dict[str, Any]])
    assert_type(client.get_checklist_history('project', 'item', limit=10), dict[str, Any])
    assert_type(client.get_component_values('settings'), list[dict[str, Any]])
    assert_type(RestClient.make_api_url_from('https://hive.example.com'), str)
    try:
        client.get_statuses()
    except HiveRestError as error:
        assert_type(error.status_code, int | None)


async def native_async() -> None:
    assert_type(await AsyncRestClient().connect(**AUTH), AsyncRestClient)
    async with AsyncRestClient().connection(**AUTH) as client:
        assert_type(await client.get_project('p'), dict[str, Any])
        assert_type(await client.get_project_pages('p', offset=1), dict[str, Any])
        assert_type(await client.get_wiki_page_history('p', 'w', actionType='EDIT'), dict[str, Any])
        assert_type(await client.get_file('p', 'f'), bytes)
        assert_type(await client.get_me(), dict[str, Any])
        assert_type(await client.get_checklist_templates(), list[dict[str, Any]])
        assert_type(await client.get_component_settings(), list[dict[str, Any]])
        assert_type(await client.get_statuses(), list[dict[str, Any]])
    plain = AsyncRestClient()
    await plain.connect(**AUTH)
    assert_type(await plain.disconnect(), bool)
