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
        assert_type(connected.get_projects(offset=0, limit=10), dict[str, Any])
        assert_type(connected.get_projects({'isArchived': False}, limit=-1), dict[str, Any])
        assert_type(connected.get_issues('p', limit=5), dict[str, Any])
        assert_type(connected.get_issues('p', filters={'status': ['verified']}, order='name'), dict[str, Any])
        assert_type(connected.get_issue('p', 'i'), dict[str, Any])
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
        assert_type(connected.get_project_fields(), list[dict[str, Any]])
        assert_type(connected.get_groups(), dict[str, Any])
        assert_type(connected.get_group('g'), dict[str, Any])
        assert_type(connected.get_file('p', 'f'), bytes)
        assert_type(connected.get_project_page_metadata('p', 42), dict[str, Any])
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
