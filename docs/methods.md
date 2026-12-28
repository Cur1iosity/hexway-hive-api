# Client methods

`AsyncRestClient` (async, `aiohttp`) is the implementation; `RestClient` is the same
class made blocking with [synchronicity](https://github.com/modal-labs/synchronicity).
They have exactly the same methods with the same arguments and return the same
values; in the async client the methods are coroutines (`await client.get_project(...)`).
A `RestClient` runs its requests on an event loop in a background thread and blocks
until each answer is there; each client has its own HTTP session.

Return values are Hive's JSON as Python `dict`/`list` (or `bytes` for files).
The shapes below are what Hive 2026.12.4 returns; real recorded answers are in
[`tests/fixtures/hive-2026.12.4/calls/`](../tests/fixtures/hive-2026.12.4/calls/).
What the library does not wrap yet: [API coverage](../api_coverage_info/COVERAGE.md);
what it leaves out on purpose, and what to use instead: [Not wrapped on purpose](#not-wrapped-on-purpose).

| Method | Hive operation | Sync | Async |
|---|---|:-:|:-:|
| [`connect`](#connect) | `POST /session` | ✅ | ✅ |
| [`disconnect`](#disconnect) | `DELETE /session` | ✅ | ✅ |
| [`connection`](#connection) | `connect` + `disconnect` | ✅ | ✅ |
| [`get_checklist_templates`](#get_checklist_templates) | `GET /templates/checklists` | ✅ | ✅ |
| [`get_checklist_template`](#get_checklist_template) | `GET /templates/checklists/{templateId}` | ✅ | ✅ |
| [`create_checklist_template`](#create_checklist_template) | `POST /templates/checklists` | ✅ | ✅ |
| [`update_checklist_template`](#update_checklist_template) | `PATCH /templates/checklists/{templateId}` | ✅ | ✅ |
| [`delete_checklist_template`](#delete_checklist_template) | `DELETE /templates/checklists/{templateId}` | ✅ | ✅ |
| [`get_checklist_status_templates`](#get_checklist_status_templates) | `GET /settings/checklist/statuses/` | ✅ | ✅ |
| [`create_checklist_status_template`](#create_checklist_status_template) | `POST /settings/checklist/statuses/` | ✅ | ✅ |
| [`update_checklist_status_template`](#update_checklist_status_template) | `PATCH /settings/checklist/status/{name}/` | ✅ | ✅ |
| [`delete_checklist_status_template`](#delete_checklist_status_template) | `DELETE /settings/checklist/status/{name}/` | ✅ | ✅ |
| [`get_project_checklist_statuses`](#get_project_checklist_statuses) | `GET /project/{projectId}/checklist/statuses/` | ✅ | ✅ |
| [`create_project_checklist_status`](#create_project_checklist_status) | `POST /project/{projectId}/checklist/statuses/` | ✅ | ✅ |
| [`update_project_checklist_status`](#update_project_checklist_status) | `PATCH /project/{projectId}/checklist/status/{name}/` | ✅ | ✅ |
| [`delete_project_checklist_status`](#delete_project_checklist_status) | `DELETE /project/{projectId}/checklist/status/{name}/` | ✅ | ✅ |
| [`get_project_checklist_status_statistics`](#get_project_checklist_status_statistics) | `GET /project/{projectId}/checklist/statuses/statistics/` | ✅ | ✅ |
| [`get_checklist_history`](#get_checklist_history) | `GET /project/{projectId}/checklists/{checklistId}/history/` | ✅ | ✅ |
| [`get_project_checklist`](#get_project_checklist) | `GET /project/{projectId}/graph/checklist` | ✅ | ✅ |
| [`get_checklist_dashboard`](#get_checklist_dashboard) | `GET /project/{projectId}/graph/checklist/dashboard/` | ✅ | ✅ |
| [`create_checklist_items`](#create_checklist_items) | `POST /project/{projectId}/graph/checklist/items` | ✅ | ✅ |
| [`update_checklist_items`](#update_checklist_items) | `PATCH /project/{projectId}/graph/checklist/items` | ✅ | ✅ |
| [`update_checklist_item`](#update_checklist_item) | `PATCH /project/{projectId}/graph/checklist/items/{itemId}` | ✅ | ✅ |
| [`delete_checklist_item`](#delete_checklist_item) | `DELETE /project/{projectId}/graph/checklist/items/{itemId}` | ✅ | ✅ |
| [`delete_checklist_items`](#delete_checklist_items) | `POST /project/{projectId}/graph/checklist/delete_items/` | ✅ | ✅ |
| [`assign_checklist_items`](#assign_checklist_items) | `PUT /project/{projectId}/graph/checklist/set_assignee/` | ✅ | ✅ |
| [`unassign_checklist_items`](#unassign_checklist_items) | `PUT /project/{projectId}/graph/checklist/unset_assignee/` | ✅ | ✅ |
| [`link_checklist_issues`](#link_checklist_issues) | `POST /project/{projectId}/graph/checklist/connections/issues/` | ✅ | ✅ |
| [`unlink_checklist_issue`](#unlink_checklist_issue) | `DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/issues/{nodeId}` | ✅ | ✅ |
| [`get_component_settings`](#get_component_settings) | `GET /settings/components/` | ✅ | ✅ |
| [`create_component_settings`](#create_component_settings) | `POST /settings/components/` | ✅ | ✅ |
| [`update_component_settings`](#update_component_settings) | `PATCH /settings/components/{componentSettingsId}/` | ✅ | ✅ |
| [`delete_component_settings`](#delete_component_settings) | `DELETE /settings/components/{componentSettingsId}/` | ✅ | ✅ |
| [`get_component_values`](#get_component_values) | `GET /settings/components/{componentSettingsId}/values/` | ✅ | ✅ |
| [`upload_component_file`](#upload_component_file) | `POST /settings/components/{componentSettingsId}/file/` | ✅ | ✅ |
| [`get_component_file`](#get_component_file) | `GET /settings/components/{componentSettingsId}/file/{fileId}/` | ✅ | ✅ |
| [`link_component_file_to_value`](#link_component_file_to_value) | `PATCH /settings/components/{componentSettingsId}/file/{fileId}/` | ✅ | ✅ |
| [`create_component_value`](#create_component_value) | `POST /settings/components/{componentSettingsId}/values/` | ✅ | ✅ |
| [`update_component_value`](#update_component_value) | `PATCH /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/` | ✅ | ✅ |
| [`delete_component_value`](#delete_component_value) | `DELETE /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/` | ✅ | ✅ |
| [`delete_project_component_value`](#delete_project_component_value) | `DELETE /project/{projectId}/components/{projectComponentValueId}/` | ✅ | ✅ |
| [`get_projects`](#get_projects) | `POST /project/filter/` | ✅ | ✅ |
| [`get_project`](#get_project) | `GET /project/{projectId}` | ✅ | ✅ |
| [`get_project_dashboard`](#get_project_dashboard) | `GET /project/{projectId}/dashboard/` | ✅ | ✅ |
| [`get_project_feed`](#get_project_feed) | `GET /project/{projectId}/feed` | ✅ | ✅ |
| [`get_project_tasks`](#get_project_tasks) | `GET /project/{projectId}/tasks` | ✅ | ✅ |
| [`get_project_task`](#get_project_task) | `GET /project/{projectId}/tasks/{taskId}` | ✅ | ✅ |
| [`get_project_users_timeline`](#get_project_users_timeline) | `GET /project/{projectId}/users/timeline/` | ✅ | ✅ |
| [`get_user_feed`](#get_user_feed) | `POST /user/{userId}/feed/` | ✅ | ✅ |
| [`get_notifications`](#get_notifications) | `GET /notifications/` | ✅ | ✅ |
| [`mark_notification_read`](#mark_notification_read) | `POST /notifications/{notificationID}/read/` | ✅ | ✅ |
| [`get_notification_settings`](#get_notification_settings) | `GET /user/settings/notifications/` | ✅ | ✅ |
| [`update_notification_settings`](#update_notification_settings) | `PATCH /user/settings/notifications/` | ✅ | ✅ |
| [`update_project`](#update_project) | `GET` + `PUT /project/{projectId}` | ✅ | ✅ |
| [`archive_project`](#archive_project) | `PUT /project/{projectId}/archive` | ✅ | ✅ |
| [`activate_project`](#activate_project) | `PUT /project/{projectId}/archive` | ✅ | ✅ |
| [`create_project`](#create_project) | `POST /project` | ✅ | ✅ |
| [`delete_project`](#delete_project) | `DELETE /project/{projectId}` | ✅ | ✅ |
| [`move_projects`](#move_projects) | `POST /project/update/group/` | ✅ | ✅ |
| [`get_project_users`](#get_project_users) | `GET /project/{projectId}/users` | ✅ | ✅ |
| [`add_project_users`](#add_project_users) | `POST /project/{projectId}/users` | ✅ | ✅ |
| [`update_project_user`](#update_project_user) | `PATCH /project/{projectId}/users/{userId}` | ✅ | ✅ |
| [`remove_project_user`](#remove_project_user) | `DELETE /project/{projectId}/users/{userId}` | ✅ | ✅ |
| [`get_user_projects`](#get_user_projects) | `GET /user/{userId}/projects/` | ✅ | ✅ |
| [`add_user_to_projects`](#add_user_to_projects) | `POST /user/{userId}/add-permission/projects/` | ✅ | ✅ |
| [`remove_user_from_projects`](#remove_user_from_projects) | `POST /user/{userId}/remove-permission/projects/` | ✅ | ✅ |
| [`add_users_to_projects`](#add_users_to_projects) | `POST /users/add-permission/projects/` | ✅ | ✅ |
| [`get_project_templates`](#get_project_templates) | `GET /project/templates/` | ✅ | ✅ |
| [`get_project_template`](#get_project_template) | `GET /project/templates/{projectTemplateID}/` | ✅ | ✅ |
| [`create_project_template`](#create_project_template) | `POST /project/templates/` | ✅ | ✅ |
| [`update_project_template`](#update_project_template) | `PATCH /project/templates/{projectTemplateID}/` | ✅ | ✅ |
| [`delete_project_template`](#delete_project_template) | `DELETE /project/templates/{projectTemplateID}/` | ✅ | ✅ |
| [`get_project_fields`](#get_project_fields) | `GET /project/schema/fields/` | ✅ | ✅ |
| [`get_issues`](#get_issues) | `POST /project/{projectId}/graph/issue_list` | ✅ | ✅ |
| [`get_issue`](#get_issue) | `GET /project/{projectId}/graph/issues/{issueId}` | ✅ | ✅ |
| [`filter_project_assets`](#filter_project_assets) | `POST /project/{projectId}/graph/assets/filter/` | ✅ | ✅ |
| [`check_issue_move`](#check_issue_move) | `GET /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/` | ✅ | ✅ |
| [`move_issues`](#move_issues) | `POST /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/` | ✅ | ✅ |
| [`get_issue_assets`](#get_issue_assets) | `GET /project/{projectId}/graph/issues/{issueId}/assets/` | ✅ | ✅ |
| [`create_issue_assets`](#create_issue_assets) | `POST /project/{projectId}/graph/issues/{issueId}/assets/` | ✅ | ✅ |
| [`get_issue_asset`](#get_issue_asset) | `GET /project/{projectId}/graph/issues/{issueId}/assets/{assetId}` | ✅ | ✅ |
| [`update_issue_asset`](#update_issue_asset) | `PATCH /project/{projectId}/graph/issues/{issueId}/assets/{assetId}` | ✅ | ✅ |
| [`delete_issue_asset`](#delete_issue_asset) | `DELETE /project/{projectId}/graph/issues/{issueId}/assets/{assetId}` | ✅ | ✅ |
| [`delete_issue_component_value`](#delete_issue_component_value) | `DELETE /project/{projectId}/graph/issues/{issueId}/components/{issueComponentValueId}/` | ✅ | ✅ |
| [`link_checklist_nodes`](#link_checklist_nodes) | `POST /project/{projectId}/graph/checklist/connections/` | ✅ | ✅ |
| [`update_checklist_node_link`](#update_checklist_node_link) | `PATCH /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}` | ✅ | ✅ |
| [`unlink_checklist_node`](#unlink_checklist_node) | `DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}` | ✅ | ✅ |
| [`get_issue_uuids`](#get_issue_uuids) | `GET /project/{projectId}/graph/issues_uuid_list` | ✅ | ✅ |
| [`get_issue_ids`](#get_issue_ids) | `GET /project/{projectId}/graph/issues_id_list` | ✅ | ✅ |
| [`get_all_issues`](#get_all_issues) | `POST /issues_list/` | ✅ | ✅ |
| [`update_issue`](#update_issue) | `PATCH /project/{projectId}/graph/issues/{issueId}` | ✅ | ✅ |
| [`update_issues`](#update_issues) | `PATCH /project/{projectId}/graph/issues` | ✅ | ✅ |
| [`create_issues`](#create_issues) | `POST /project/{projectId}/graph/issues` | ✅ | ✅ |
| [`create_issue`](#create_issue) | `POST /project/{projectId}/graph/issues` | ✅ | ✅ |
| [`delete_issue`](#delete_issue) | `DELETE /project/{projectId}/graph/issues/{issueId}` | ✅ | ✅ |
| [`delete_issues`](#delete_issues) | `POST /project/{projectId}/graph/issues/mass_delete/` | ✅ | ✅ |
| [`get_issue_status_changes`](#get_issue_status_changes) | `GET /project/{projectId}/graph/issues/{issueId}/status_changes` | ✅ | ✅ |
| [`get_issue_history`](#get_issue_history) | `GET /project/{projectId}/issues/{issueId}/history/` | ✅ | ✅ |
| [`get_file_by_id`](#get_file_by_id) | `GET /files/{fileId}/` | ✅ | ✅ |
| [`get_file`](#get_file) | `GET /project/{projectId}/graph/file/{fileId}` | ✅ | ✅ |
| [`get_project_attachment`](#get_project_attachment) | `GET /project/{projectId}/attachment/{attachmentId}/` | ✅ | ✅ |
| [`upload_file`](#upload_file) | `POST /project/{projectId}/graph/file` | ✅ | ✅ |
| [`upload_file_node`](#upload_file_node) | `POST /project/{projectId}/graph/file_node` | ✅ | ✅ |
| [`get_users`](#get_users) | `GET /user/` | ✅ | ✅ |
| [`get_user`](#get_user) | `GET /user/{userId}/` | ✅ | ✅ |
| [`get_me`](#get_me) | `GET /user/me/` | ✅ | ✅ |
| [`create_user`](#create_user) | `POST /user/` | ✅ | ✅ |
| [`update_user`](#update_user) | `PATCH /user/{userId}/` | ✅ | ✅ |
| [`delete_user`](#delete_user) | `DELETE /user/{userId}/` | ✅ | ✅ |
| [`confirm_user`](#confirm_user) | `PUT /user/{userId}/confirm` | ✅ | ✅ |
| [`block_users`](#block_users) | `PATCH /users/block/` | ✅ | ✅ |
| [`unblock_users`](#unblock_users) | `PATCH /users/unblock/` | ✅ | ✅ |
| [`get_groups`](#get_groups) | `GET /groups/` | ✅ | ✅ |
| [`get_group`](#get_group) | `GET /groups/{groupId}` | ✅ | ✅ |
| [`create_group`](#create_group) | `POST /groups/` | ✅ | ✅ |
| [`update_group`](#update_group) | `PATCH /groups/{groupId}` | ✅ | ✅ |
| [`delete_group`](#delete_group) | `DELETE /groups/{groupId}` | ✅ | ✅ |
| [`get_group_users`](#get_group_users) | `GET /groups/{groupId}/users/` | ✅ | ✅ |
| [`add_group_users`](#add_group_users) | `POST /groups/{groupId}/users/` | ✅ | ✅ |
| [`update_group_user`](#update_group_user) | `PATCH /groups/{groupId}/users/{userId}` | ✅ | ✅ |
| [`remove_group_user`](#remove_group_user) | `DELETE /groups/{groupId}/users/{userId}` | ✅ | ✅ |
| [`get_issue_schemas`](#get_issue_schemas) | `GET /customization/issues/` | ✅ | ✅ |
| [`get_issue_schema`](#get_issue_schema) | `GET /customization/issues/{customizationId}/` | ✅ | ✅ |
| [`create_issue_schema`](#create_issue_schema) | `POST /customization/issues/` | ✅ | ✅ |
| [`update_issue_schema`](#update_issue_schema) | `GET` + `PUT /customization/issues/{customizationId}/` | ✅ | ✅ |
| [`delete_issue_schema`](#delete_issue_schema) | `DELETE /customization/issues/{customizationId}/` | ✅ | ✅ |
| [`get_issue_fields`](#get_issue_fields) | `GET /customization/issues/fields/` | ✅ | ✅ |
| [`get_project_issue_schema`](#get_project_issue_schema) | `GET /project/{projectId}/settings/issues/` | ✅ | ✅ |
| [`set_project_issue_schema`](#set_project_issue_schema) | `PUT /project/{projectId}/settings/issues/` | ✅ | ✅ |
| [`get_statuses`](#get_statuses) | `GET /settings/issues/statuses/` | ✅ | ✅ |
| [`create_status`](#create_status) | `POST /settings/issues/statuses/` | ✅ | ✅ |
| [`update_status`](#update_status) | `PATCH /settings/issues/statuses/{statusName}` | ✅ | ✅ |
| [`delete_status`](#delete_status) | `DELETE /settings/issues/statuses/{statusName}` | ✅ | ✅ |
| [`get_project_statuses`](#get_project_statuses) | `GET /project/{projectId}/settings/issues/statuses/` | ✅ | ✅ |
| [`create_project_status`](#create_project_status) | `POST /project/{projectId}/settings/issues/statuses/` | ✅ | ✅ |
| [`update_project_status`](#update_project_status) | `PATCH /project/{projectId}/settings/issues/statuses/{statusName}` | ✅ | ✅ |
| [`delete_project_status`](#delete_project_status) | `DELETE /project/{projectId}/settings/issues/statuses/{statusName}` | ✅ | ✅ |
| [`get_issue_templates`](#get_issue_templates) | `GET /templates/issues` | ✅ | ✅ |
| [`create_issue_template`](#create_issue_template) | `POST /templates/issues` | ✅ | ✅ |
| [`get_issue_template_fields`](#get_issue_template_fields) | `GET /templates/issues/fields/` | ✅ | ✅ |
| [`get_issue_template_packs`](#get_issue_template_packs) | `GET /templates/issues/packs` | ✅ | ✅ |
| [`create_issue_template_pack`](#create_issue_template_pack) | `POST /templates/issues/packs` | ✅ | ✅ |
| [`get_issue_template_pack`](#get_issue_template_pack) | `GET /templates/issues/packs/{packId}/info` | ✅ | ✅ |
| [`update_issue_template_pack`](#update_issue_template_pack) | `PATCH /templates/issues/packs/{packId}/info` | ✅ | ✅ |
| [`delete_issue_template_pack`](#delete_issue_template_pack) | `DELETE /templates/issues/packs/{packId}/info` | ✅ | ✅ |
| [`get_pack_issue_templates`](#get_pack_issue_templates) | `GET /templates/issues/packs/{packId}` | ✅ | ✅ |
| [`create_pack_issue_template`](#create_pack_issue_template) | `POST /templates/issues/packs/{packId}` | ✅ | ✅ |
| [`get_issue_template`](#get_issue_template) | `GET /templates/issues/packs/{packId}/{templateId}` | ✅ | ✅ |
| [`update_issue_template`](#update_issue_template) | `GET` + `PUT /templates/issues/packs/{packId}/{templateId}` | ✅ | ✅ |
| [`delete_issue_template`](#delete_issue_template) | `DELETE /templates/issues/packs/{packId}/{templateId}` | ✅ | ✅ |
| [`get_saved_filters`](#get_saved_filters) | `GET /filters` | ✅ | ✅ |
| [`get_saved_filter`](#get_saved_filter) | `GET /filters/{filterId}` | ✅ | ✅ |
| [`create_saved_filter`](#create_saved_filter) | `POST /filters` | ✅ | ✅ |
| [`update_saved_filter`](#update_saved_filter) | `PATCH /filters/{filterId}` | ✅ | ✅ |
| [`delete_saved_filter`](#delete_saved_filter) | `DELETE /filters/{filterId}` | ✅ | ✅ |
| [`get_project_pages_metadata`](#get_project_pages_metadata) | `GET /project/{projectId}/description` | ✅ | ✅ |
| [`get_project_pages`](#get_project_pages) | `POST /project/{projectId}/description/list/` | ✅ | ✅ |
| [`ping`](#ping) | `GET /ping` | ✅ | ✅ |
| [`get_server_health`](#get_server_health) | `GET /health/` | ✅ | ✅ |
| [`get_service_info`](#get_service_info) | `GET /service/info/` | ✅ | ✅ |
| [`get_user_roles`](#get_user_roles) | `GET /service/user_roles/` | ✅ | ✅ |
| [`get_transport_protocols`](#get_transport_protocols) | `GET /transport-protocols/` | ✅ | ✅ |
| [`get_system_settings`](#get_system_settings) | `GET /settings/system/` | ✅ | ✅ |
| [`get_license_info`](#get_license_info) | `GET /license/` | ✅ | ✅ |
| [`get_license_counters`](#get_license_counters) | `GET /license/counter/` | ✅ | ✅ |
| [`upload_license`](#upload_license) | `POST /license/` | ✅ | ✅ |
| [`delete_license`](#delete_license) | `DELETE /license/` | ✅ | ✅ |
| [`get_expired_license_counters`](#get_expired_license_counters) | `GET /license/counter/expired/` | ✅ | ✅ |
| [`get_ldap_settings`](#get_ldap_settings) | `GET /service/ldap/` | ✅ | ✅ |
| [`create_ldap_settings`](#create_ldap_settings) | `POST /service/ldap/` | ✅ | ✅ |
| [`update_ldap_settings`](#update_ldap_settings) | `PATCH /service/ldap/` | ✅ | ✅ |
| [`delete_ldap_settings`](#delete_ldap_settings) | `DELETE /service/ldap/` | ✅ | ✅ |
| [`test_ldap_connection`](#test_ldap_connection) | `POST /service/ldap/test/` | ✅ | ✅ |
| [`get_oidc_configs`](#get_oidc_configs) | `GET /service/oidc/` | ✅ | ✅ |
| [`create_oidc_config`](#create_oidc_config) | `POST /service/oidc/` | ✅ | ✅ |
| [`get_oidc_config`](#get_oidc_config) | `GET /service/oidc/{configID}/` | ✅ | ✅ |
| [`update_oidc_config`](#update_oidc_config) | `PATCH /service/oidc/{configID}/` | ✅ | ✅ |
| [`delete_oidc_config`](#delete_oidc_config) | `DELETE /service/oidc/{configID}/` | ✅ | ✅ |
| [`get_oidc_defaults`](#get_oidc_defaults) | `GET /service/oidc/{provider}/defaults/` | ✅ | ✅ |
| [`test_oidc_connection`](#test_oidc_connection) | `POST /service/oidc/{provider}/test_connect/` | ✅ | ✅ |
| [`update_system_settings`](#update_system_settings) | `PATCH /settings/system/` | ✅ | ✅ |
| [`enroll_user_mfa`](#enroll_user_mfa) | `POST /user/{userId}/mfa/` | ✅ | ✅ |
| [`confirm_user_mfa`](#confirm_user_mfa) | `POST /user/{userId}/mfa/confirm/` | ✅ | ✅ |
| [`remove_user_mfa`](#remove_user_mfa) | `DELETE /user/{userId}/mfa/` | ✅ | ✅ |
| [`calculate_cvss`](#calculate_cvss) | `POST /cvss` | ✅ | ✅ |
| [`get_project_page_metadata`](#get_project_page_metadata) | `GET /project/{projectId}/graph/nodes/{nodeId}` | ✅ | ✅ |
| [`get_wiki_page_history`](#get_wiki_page_history) | `GET /project/{projectId}/wiki_pages/{wikiPageId}/history/` | ✅ | ✅ |
| [`get_graph_hosts`](#get_graph_hosts) | `GET /project/{projectId}/graph/paginated/` | ✅ | ✅ |
| [`search_graph_hosts`](#search_graph_hosts) | `POST /project/{projectId}/graph/search/paginated/` | ✅ | ✅ |
| [`get_graph_nodes`](#get_graph_nodes) | `POST /project/{projectId}/graph/nodes/get-multiple/` | ✅ | ✅ |
| [`get_graph_node_by_uuid`](#get_graph_node_by_uuid) | `GET /project/{projectId}/graph/nodes/uuid/{nodeId}` | ✅ | ✅ |
| [`get_graph_node_neighbors`](#get_graph_node_neighbors) | `GET /project/{projectId}/graph/nodes/uuid/{nodeId}/neighbors/` | ✅ | ✅ |
| [`get_graph_node_counts`](#get_graph_node_counts) | `GET /project/{projectId}/graph/nodes/info` | ✅ | ✅ |
| [`get_graph_credentials`](#get_graph_credentials) | `GET /project/{projectId}/graph/nodes/credentials/` | ✅ | ✅ |
| [`create_graph_credentials`](#create_graph_credentials) | `POST /project/{projectId}/graph/nodes/credentials/` | ✅ | ✅ |
| [`parse_graph_credentials`](#parse_graph_credentials) | `POST /project/{projectId}/graph/nodes/credentials/custom/parse` | ✅ | ✅ |
| [`get_graph_apps`](#get_graph_apps) | `GET /project/{projectId}/graph/apps/` | ✅ | ✅ |
| [`get_graph_app_requests`](#get_graph_app_requests) | `GET /project/{projectId}/graph/apps/{appId}/requests` | ✅ | ✅ |
| [`create_graph_app_uris`](#create_graph_app_uris) | `POST /project/{projectId}/graph/apps/{appId}/uris` | ✅ | ✅ |
| [`get_graph_app_uri_requests`](#get_graph_app_uri_requests) | `GET /project/{projectId}/graph/apps/{appId}/uris/{uriId}/requests` | ✅ | ✅ |
| [`create_graph_app`](#create_graph_app) | `POST /project/{projectId}/graph/apps/` | ✅ | ✅ |
| [`delete_graph_app`](#delete_graph_app) | `DELETE /project/{projectId}/graph/apps/{appUuid}/` | ✅ | ✅ |
| [`get_graph_app_categories`](#get_graph_app_categories) | `GET /project/{projectId}/graph/apps/{appUuid}/category/` | ✅ | ✅ |
| [`create_graph_app_category`](#create_graph_app_category) | `POST /project/{projectId}/graph/apps/{appUuid}/category/` | ✅ | ✅ |
| [`update_graph_app_category`](#update_graph_app_category) | `PATCH /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/` | ✅ | ✅ |
| [`delete_graph_app_category`](#delete_graph_app_category) | `DELETE /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/` | ✅ | ✅ |
| [`link_graph_app_uri_categories`](#link_graph_app_uri_categories) | `POST /project/{projectId}/graph/apps/{appUuid}/category/link/uri/bulk/` | ✅ | ✅ |
| [`unlink_graph_app_uri_categories`](#unlink_graph_app_uri_categories) | `POST /project/{projectId}/graph/apps/{appUuid}/category/unlink/uri/bulk/` | ✅ | ✅ |
| [`get_graph_app_category_uris`](#get_graph_app_category_uris) | `POST /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/uris/` | ✅ | ✅ |
| [`get_graph_app_uris`](#get_graph_app_uris) | `POST /project/{projectId}/graph/apps/{appUuid}/uris/flat/` | ✅ | ✅ |
| [`get_graph_app_uri_tree`](#get_graph_app_uri_tree) | `GET /project/{projectId}/graph/apps/{appUuid}/uris/tree/` | ✅ | ✅ |
| [`get_graph_app_uri`](#get_graph_app_uri) | `GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/` | ✅ | ✅ |
| [`update_graph_app_uri`](#update_graph_app_uri) | `PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/` | ✅ | ✅ |
| [`delete_graph_app_uris`](#delete_graph_app_uris) | `POST /project/{projectId}/graph/apps/{appUuid}/uris/delete/bulk/` | ✅ | ✅ |
| [`create_graph_app_uri_request`](#create_graph_app_uri_request) | `POST /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/` | ✅ | ✅ |
| [`update_graph_app_uri_request`](#update_graph_app_uri_request) | `PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/` | ✅ | ✅ |
| [`delete_graph_app_uri_request`](#delete_graph_app_uri_request) | `DELETE /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/` | ✅ | ✅ |
| [`get_graph_app_uri_categories`](#get_graph_app_uri_categories) | `GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/categories/` | ✅ | ✅ |
| [`export_graph_app_uris`](#export_graph_app_uris) | `POST /project/{projectId}/graph/apps/{appUuid}/uris/export/` | ✅ | ✅ |
| [`import_graph_app_uris`](#import_graph_app_uris) | `POST /project/{projectId}/graph/apps/{appUuid}/uris/import/` | ✅ | ✅ |
| [`import_graph_app_uris_from_tool`](#import_graph_app_uris_from_tool) | `POST /project/{projectId}/graph/apps/{appUuid}/uri/import/` | ✅ | ✅ |
| [`get_graph_app_uri_checklists`](#get_graph_app_uri_checklists) | `GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/checklists/` | ✅ | ✅ |
| [`link_graph_app_uri_checklists`](#link_graph_app_uri_checklists) | `POST /project/{projectId}/graph/apps/{appUuid}/uri/link-checklist/bulk/` | ✅ | ✅ |
| [`unlink_graph_app_uri_checklists`](#unlink_graph_app_uri_checklists) | `POST /project/{projectId}/graph/apps/{appUuid}/uri/unlink-checklist/bulk/` | ✅ | ✅ |
| [`get_graph_app_uri_issues`](#get_graph_app_uri_issues) | `GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/issues/` | ✅ | ✅ |
| [`link_graph_app_uri_issues`](#link_graph_app_uri_issues) | `POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/link-issue/bulk/` | ✅ | ✅ |
| [`unlink_graph_app_uri_issues`](#unlink_graph_app_uri_issues) | `POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/unlink-issue/bulk/` | ✅ | ✅ |
| [`create_graph_nodes`](#create_graph_nodes) | `POST /project/{projectId}/graph/nodes` | ✅ | ✅ |
| [`update_graph_node`](#update_graph_node) | `PATCH /project/{projectId}/graph/nodes/{nodeId}` | ✅ | ✅ |
| [`delete_graph_node`](#delete_graph_node) | `DELETE /project/{projectId}/graph/nodes/{nodeId}` | ✅ | ✅ |
| [`create_graph_relationships`](#create_graph_relationships) | `POST /project/{projectId}/graph/relationships` | ✅ | ✅ |
| [`delete_graph_relationship`](#delete_graph_relationship) | `DELETE /project/{projectId}/graph/relationships/{nodeId}` | ✅ | ✅ |
| [`delete_graph_hostnames`](#delete_graph_hostnames) | `DELETE /project/{projectId}/graph/nodes/hostname/` | ✅ | ✅ |
| [`delete_graph_hostname_ip_links`](#delete_graph_hostname_ip_links) | `DELETE /project/{projectId}/graph/nodes/hostname/relationship/ip/` | ✅ | ✅ |
| [`delete_graph_ips`](#delete_graph_ips) | `DELETE /project/{projectId}/graph/nodes/ip/` | ✅ | ✅ |
| [`delete_graph_ports`](#delete_graph_ports) | `DELETE /project/{projectId}/graph/nodes/port/` | ✅ | ✅ |
| [`create_graph_node_tags`](#create_graph_node_tags) | `POST /project/{projectId}/graph/nodes/tag/` | ✅ | ✅ |
| [`delete_graph_tag`](#delete_graph_tag) | `DELETE /project/{projectId}/graph/tag/{tagUuid}/` | ✅ | ✅ |
| [`attach_checklists_to_graph_search`](#attach_checklists_to_graph_search) | `POST /project/{projectId}/graph/nodes/bulk/checklist/{nodeType}/search/` | ✅ | ✅ |
| [`tag_graph_search_matches`](#tag_graph_search_matches) | `POST /project/{projectId}/graph/nodes/bulk/tag/{nodeType}/search/` | ✅ | ✅ |
| [`delete_graph_search_matches`](#delete_graph_search_matches) | `DELETE /project/{projectId}/graph/nodes/bulk/{nodeType}/search/` | ✅ | ✅ |
| [`clear_project_graph`](#clear_project_graph) | `DELETE /project/{projectId}/graph` | ✅ | ✅ |
| [`import_project_graph`](#import_project_graph) | `POST /project/{projectId}/graph` | ✅ | ✅ |
| [`import_parsed_project_graph`](#import_parsed_project_graph) | `POST /project/{projectId}/graph/api` | ✅ | ✅ |
| [`import_project_graph_rows`](#import_project_graph_rows) | `POST /project/{projectId}/graph/custom` | ✅ | ✅ |
| [`import_project_graph_rows_direct`](#import_project_graph_rows_direct) | `POST /project/{projectId}/graph/custom/direct` | ✅ | ✅ |
| [`parse_project_graph_rows`](#parse_project_graph_rows) | `POST /project/{projectId}/graph/custom/parse` | ✅ | ✅ |
| [`get_project_snapshots`](#get_project_snapshots) | `GET /project/{projectId}/graph/snapshots/` | ✅ | ✅ |
| [`get_project_snapshot`](#get_project_snapshot) | `GET /project/{projectId}/graph/snapshots/{snapshotId}/` | ✅ | ✅ |
| [`create_project_snapshot`](#create_project_snapshot) | `POST /project/{projectId}/graph/snapshots/` | ✅ | ✅ |
| [`update_project_snapshot`](#update_project_snapshot) | `PATCH /project/{projectId}/graph/snapshots/{snapshotId}/` | ✅ | ✅ |
| [`delete_project_snapshot`](#delete_project_snapshot) | `DELETE /project/{projectId}/graph/snapshots/{snapshotId}/` | ✅ | ✅ |
| [`restore_project_snapshot`](#restore_project_snapshot) | `GET /project/{projectId}/graph/snapshots/{snapshotId}/restore/` | ✅ | ✅ |
| [`compare_project_snapshots`](#compare_project_snapshots) | `GET /project/{projectId}/graph/snapshots/compare/` | ✅ | ✅ |
| [`get_report_templates`](#get_report_templates) | `GET /templates/report` | ✅ | ✅ |
| [`get_report_template`](#get_report_template) | `GET /templates/report/{templateName}` | ✅ | ✅ |
| [`upload_report_template`](#upload_report_template) | `POST /templates/report` | ✅ | ✅ |
| [`delete_report_template`](#delete_report_template) | `DELETE /templates/report/{templateName}` | ✅ | ✅ |
| [`export_project_template`](#export_project_template) | `GET /project/templates/{projectTemplateID}/export/` | ✅ | ✅ |
| [`import_project_template`](#import_project_template) | `POST /project/templates/import/` | ✅ | ✅ |
| [`export_issue_template_pack`](#export_issue_template_pack) | `POST /templates/issues/packs/export/` | ✅ | ✅ |
| [`import_issue_template_pack`](#import_issue_template_pack) | `POST /templates/issues/packs/import/` | ✅ | ✅ |
| [`get_issues_csv_metadata`](#get_issues_csv_metadata) | `GET /issues/export/csv/meta/` | ✅ | ✅ |
| [`export_issues_csv`](#export_issues_csv) | `POST /project/{projectId}/issues/export/csv/` | ✅ | ✅ |
| [`export_issues`](#export_issues) | `POST /project/{projectId}/graph/issues/export_items/` | ✅ | ✅ |
| [`import_issues`](#import_issues) | `POST /project/{projectId}/graph/issues/import_items/` | ✅ | ✅ |
| [`export_checklist_items`](#export_checklist_items) | `POST /project/{projectId}/graph/checklist/export_items/` | ✅ | ✅ |
| [`import_checklist_items`](#import_checklist_items) | `POST /project/{projectId}/graph/checklist/import_items/` | ✅ | ✅ |
| [`get_project_task_result`](#get_project_task_result) | `GET /project/{projectId}/tasks/{taskId}/result/` | ✅ | ✅ |
| [`export_component_settings`](#export_component_settings) | `POST /settings/components/export_items/` | ✅ | ✅ |
| [`import_component_settings`](#import_component_settings) | `POST /settings/components/import_items/` | ✅ | ✅ |
| [`export_component_values`](#export_component_values) | `POST /settings/components/{componentSettingsId}/export_value/` | ✅ | ✅ |
| [`import_component_values`](#import_component_values) | `POST /settings/components/{componentSettingsId}/import_value/` | ✅ | ✅ |
| [`get_component_task`](#get_component_task) | `GET /settings/components/{componentSettingsId}/task/{taskId}/` | ✅ | ✅ |
| [`get_component_task_result`](#get_component_task_result) | `GET /settings/components/{componentSettingsId}/task/{taskId}/result/` | ✅ | ✅ |
| [`state`, `server`, `api_url`, `username`, `cert`](#state) | — | ✅ | ✅ |

**Errors.** Everything the library raises derives from
`hexway_hive_api.rest.exceptions.HiveApiError`:

- `HiveRestError`: Hive answered with a non-2xx status. `status_code` (also `status`),
  `method`, `path` (no query), `body` (parsed JSON, else text, cut to 10 000
  characters), and `title`, `detail`, `type`, `code`, `request_id`, `retry_after`
  when Hive sends them. Nothing is retried; check `status_code` (404, 409, 425 for
  a file that is not ready yet, ...).
- `TransportError` (old name `ClientConnectionError`): no answer at all: connection
  refused, DNS, TLS, timeout, connection dropped. The aiohttp error is the `__cause__`.
- `ProtocolError` (also a `ValueError`): the answer is not valid JSON where JSON was
  expected.
- `RestConnectionError`: login and configuration problems; `ClientNotConnected` for
  a request without a session.

`HiveRestError`, `TransportError` and `ProtocolError` are `ClientError`s, so old
`except ClientError` code still catches them. Messages contain no credentials,
cookies or request headers.

**Answers.** JSON answers are returned parsed (`dict`, `list`, ...; an empty JSON
body is `None`); other answers as `bytes`.

**Ids.** Projects, issues and files are UUID strings. Graph nodes (`nodeId`, the
`id` of issues and other nodes) are integers.

## Session

### `connect`

```python
client.connect(*, server=None, api_url=None, username=None, password=None, **other) -> client
```

Logs in with `POST /session` (`{"userLogin", "userPassword"}`) and keeps the
`BSESSIONID` cookie for the following requests. Arguments not given here are taken
from the constructor (`RestClient(server=..., username=..., password=...)`).
Returns the client itself, so the login can be chained:

```python
hive = RestClient().connect(server=..., username=..., password=...)
client = await AsyncRestClient().connect(server=..., username=..., password=...)
```

- `server`: `http(s)://host[:port][/path]`; the API URL becomes
  `scheme://host:port[/path]/api` (port 443/80 by default). `api_url` sets the API URL
  directly instead.
- `username`: a login without `@` gets `@ro.ot` appended (Hive's default root login
  is `root@ro.ot`).
- `other`: passed to the HTTP session, e.g. `verify=False`, `cert=...` (async),
  `user_agent="..."`.

HTTP proxies are set in the constructor: `RestClient(proxies={"https": "http://proxy:3128"})`
(chosen by the URL's scheme). SOCKS proxies are not supported.

Raises:

- `ServerNotFound` without a server; `RestConnectionError` without both `username`
  and `password` (nothing is sent), or when Hive cannot be reached (the
  `TransportError` is the `__cause__`);
- `AuthenticationError` (a `RestConnectionError`) when Hive refuses the login:
  `status_code` 401 for wrong credentials, 403 for a blocked user, or the 2xx status
  when Hive set no session cookie;
- `MfaRequiredError` (an `AuthenticationError`) when Hive answers 204: the user
  needs an MFA token. The library has no MFA login; use an account without MFA.

The login is sent once, never retried.

The client opens its own `aiohttp` session here, on the event loop it runs on (the
constructor opens nothing). A failed login closes it again. Calling `connect`
while connected drops the old local session and logs in on a new one. Requests
before `connect` or after `disconnect` raise `ClientNotConnected`. `connect`,
`disconnect` and requests of one client must not run concurrently with each other;
independent requests (e.g. `asyncio.gather` of reads) share the session.

### `disconnect`

```python
client.disconnect() -> bool
```

`DELETE /session`, then closes the client's `aiohttp` session, even if the logout
fails; `connect` opens a new one. Returns `True`. Calling it again, or before `connect`, sends nothing.

> Hive ends **every** session of the user on logout, not only this one: other
> clients, scripts and browser tabs logged in as the same user get 401 afterwards.
> Use a separate account for automation, or don't disconnect while others use it.

### `connection`

```python
with RestClient().connection(server=..., username=..., password=...) as client: ...
async with AsyncRestClient().connection(server=..., username=..., password=...) as client: ...
```

Context manager: `connect(**kwargs)` on enter, `disconnect()` on exit (also on errors),
so leaving the block logs the user out everywhere (see [`disconnect`](#disconnect)).

## Projects

### `get_projects`

```python
client.get_projects(filters=None, **params) -> dict
```

`POST /project/filter/`. `filters` is Hive's filter body, sent as is (Hive's
camelCase keys; `None` = all projects); `params` go to the query string: `offset`,
`limit` (`-1` for all), `order` (a project field, e.g. `projectName`). Hive returns
projects in no guaranteed order unless `order` is given.

| `filters` key | Keeps the projects |
|---|---|
| `search` | whose name, description or a custom field value contains the text (case-insensitive) |
| `isArchived` | archived (`True`) or active (`False`) |
| `projectIDs`, `projectGroupIDs`, `userIDs` | with one of these ids / in one of these groups / with one of these users |
| `projectName`, `projectDescription` | `{"ilike": text}` contains the text (case-insensitive, no `%` wildcards); `{"in": [...]}` equals one of the values |
| `projectCreateDate`, `projectUpdateDate`, `projectStartDate`, `projectEndDate` | `{"gte": date, "lte": date}`; Hive accepts only `2026-01-12T00:00:00.000000Z` (fractional seconds and `Z`; `...00Z`, `+00:00` and plain dates are rejected with 400) |
| `data` | by custom fields: `{"budget": {"comparison": {"gte": 10000}}}`, `{"customer": {"in": ["Example Corp"]}}` (exact, case-sensitive), `{"customer": {"ilike": "example"}}` |

Several keys must all match. An unknown key is rejected with 400
(`HiveRestError`, `detail` names the field).

Returns a page: `{"items": [project, ...], "totalCount", "offset", "hasNext"}`; no
match gives `{"items": [], "totalCount": 0, ...}`. Each item has the project fields
listed under [`get_project`](#get_project), without `projectSchema` and
`issueSettings`.

```python
page = client.get_projects(offset=0, limit=50, order="projectName")
active = client.get_projects({"isArchived": False, "search": "web"}, limit=-1)
names = [p["projectName"] for p in active["items"]]
```

`projectPermission` is the user's right on the project: `ADMIN` (Hive admin),
`OWNER`, `EDIT` or `READONLY`. The projects the user may edit (what Hive's
`GET /project/editable/` lists) are those with `ADMIN`, `OWNER` or `EDIT`:

```python
items = client.get_projects(limit=-1)["items"]
editable = [p for p in items if p["projectPermission"] in ("ADMIN", "OWNER", "EDIT")]
```

### `get_project`

```python
client.get_project(project_id) -> dict
```

`GET /project/{projectId}`. Main fields: `projectId`, `projectName`,
`projectDescription`, `projectStartDate`, `projectEndDate` (`date-time` strings),
`group` (`{"id", "name", "fullSlug", ...}`), `data` (custom fields, see below),
`projectSchema` (field definitions, or `null`), `projectIsArchived`,
`projectArchiveDate`, `projectCreateDate`, `projectUpdateDate`, `projectSlug`,
`projectFullSlug`, `projectUsers`, `projectPermission`, `projectScope`.

`hexway_hive_api.Project(**answer, id=answer["projectId"])` turns it into a model
(`name`, `description`, `start_date`, `end_date`, `group_id`, `data`).

An unknown id (or one that is not a UUID) raises `HiveRestError` with `status_code`
404 and `detail` "A Project with the specified ID was not found.".

### `update_project`

```python
client.update_project(project_id, fields: dict) -> dict
```

Changes some fields of a project and leaves the rest as they are. Hive's
`PUT /project/{projectId}` (a multipart form) keeps the fields it does not get, with
two exceptions: it needs `projectName` (without it Hive answers 500) and it replaces
`data` as a whole. So the method reads the project first (`GET`), merges `fields`
in and sends the name, description, dates, group and the merged `data`.

`fields` may use the model names or Hive's names:

| Model name | Hive name |
|---|---|
| `name` | `projectName` |
| `description` | `projectDescription` |
| `start_date` | `projectStartDate` |
| `end_date` | `projectEndDate` |
| `group_id` | `projectGroupId` (moves the project to another group) |
| `data` | `data` |
| — | `projectScope`, `projectSlug`, `defaultReportTemplateName` (sent only when given) |

`data` is merged key by key: `{"data": {"budget": 15000}}` changes `budget` and keeps
the other custom fields. Returns the updated project (as [`get_project`](#get_project)).
The `fields` dict passed in is not modified.

```python
client.update_project(project_id, {"name": "Web app pentest (retest)", "data": {"budget": 15000}})
```

Hive rules:
- `data` can only be set on projects created from a template with a **project
  schema**; otherwise Hive answers 400 "Not allowed data without ProjectSchema".
  Updating other fields works on any project.
- Single-value `TEXT_SUGGESTED` fields come back from Hive as one-item lists
  (`["production"]`) but must be written as a value; the method converts them, using
  the project's `projectSchema`.

### `create_project`

```python
client.create_project(fields: dict) -> dict
```

`POST /project` with a multipart form. `fields` takes the names of
[`update_project`](#update_project) (model or Hive names); `name` and `group_id`
are required. Optional: `description`, `start_date`, `end_date`, `data` (a dict,
sent as JSON) and Hive's names such as `projectTemplateID`, `projectScope`,
`defaultReportTemplateName`. Returns the new project (the fields of
[`get_project`](#get_project) without `projectSchema` and `issueSettings`).

```python
project = client.create_project({
    "name": "Web application pentest",
    "group_id": group_id,
    "start_date": "2026-03-01T00:00:00.000000Z",
    "projectTemplateID": template_id,           # from get_project_templates()
    "data": {"customer": "Example Corp"},       # fields of the template's schema
})
```

Hive rules:
- `data` needs a template with a project schema (`projectTemplateID`); without one
  Hive answers 400 "Not allowed data without ProjectSchema".
- An unknown group is a 404 ("No project group with such id found"); no
  `projectGroupId` is a 400.
- Two projects may have the same name.
- Dates may be strings (`2026-03-01`, `2026-03-01T00:00:00Z`,
  `2026-03-01T00:00:00.000000Z`) or `date`/`datetime` objects (a naive `datetime` is
  taken as UTC). The library sends plain dates and objects as
  `2026-03-01T00:00:00.000000Z`, the form Hive stores: Hive answers 500 to a
  `POST /project` with a plain date next to a date-time.
- The answer has no `projectTemplateID` (see [Project templates](#project-templates)).
- The number of projects is limited by the Hive edition: one more is a 461
  `LimitExceededError`.

### `delete_project`

```python
client.delete_project(project_id) -> dict
```

`DELETE /project/{projectId}`. This cannot be undone; [`archive_project`](#archive_project) hides a project and
keeps it. Returns the deleted project. An unknown id raises `HiveRestError` with
`status_code` 404.

### `move_projects`

```python
client.move_projects(project_ids, group_id) -> None
```

`POST /project/update/group/` with `{"idList": [...], "groupID": ...}`: moves the
projects to the group in one request (Hive answers `OK`). If one of the projects is
unknown or the user may not edit it, none is moved and Hive answers 400 ("Not all
projects are found or available for editing (<ids>)"); an empty list is a 400 too.
One project can also be moved with `update_project(project_id, {"group_id": ...})`.

### `get_project_dashboard`

`GET /project/{projectId}/dashboard/` returns the project's aggregate statistics
under `issues`, `ports`, `nodes` and `users`. The issue statistics include counts
by workflow status and weakness type. An unknown project is a 404.

### `get_project_feed`

`GET /project/{projectId}/feed` returns a list of activity events. Use `start`
as the offset and `number` as the page size. Filters include `entityUuid`,
`entityId`, `parentUuid`, and lists for `userId`, `action` and `entityType`.
Events include `action`, `entityType`, `userId`, `timestamp` and entity data.
On Hive 2026.12.4 an unknown project returns an empty list.

### `get_project_tasks`

`GET /project/{projectId}/tasks` returns a list of saved task records, which can
include `taskId`, `taskState`, `taskType`, `current` and `total`. Use `start`
and `number` for pagination. Projects without saved tasks return an empty list.

### `get_project_task`

`GET /project/{projectId}/tasks/{taskId}` returns the current task state and
metadata for a `taskId` from the task list. The fields depend on the task type.
For example, the recorded issue export returns `state`, `taskType` and its result
filename. An unknown task is a 404.

### `get_project_users_timeline`

`GET /project/{projectId}/users/timeline/` returns a map keyed by user UUID.
Each value has `latestActivity` and a list of `permissions` events.

### `get_project_users`

```python
client.get_project_users(project_id) -> list
```

`GET /project/{projectId}/users`: the members of the project itself,
`[{"userId", "userName", "userEmail", "permissionType"}]` with `OWNER`, `EDIT` or
`READONLY`. Members of the project's group are not listed: group membership is
separate (see [`get_group_users`](#get_group_users)). Project `OWNER`s and admins
can read the list; a user who is only a member of the project's group gets a 403.
An unknown project is a 404.

### `add_project_users`

```python
client.add_project_users(project_id, users) -> dict
```

`POST /project/{projectId}/users` with `[{"userId", "permissionType"}]`. Returns the
project, as [`get_project`](#get_project). Unlike
[`add_group_users`](#add_group_users), Hive keeps the `permissionType` given. A user
who is a member already keeps their permission: change it with
[`update_project_user`](#update_project_user). An unknown user or project is a 404;
a `permissionType` other than `OWNER`, `EDIT`, `READONLY` is a 400.

```python
client.add_project_users(project_id, [{"userId": user_id, "permissionType": "EDIT"}])
```

### `update_project_user`

```python
client.update_project_user(project_id, user_id, permission) -> dict
```

`PATCH /project/{projectId}/users/{userId}` with `{"permissionType": permission}`.
Returns the project. A user who is not a member is a 500 on Hive 2026.12.4, not a
404.

### `remove_project_user`

```python
client.remove_project_user(project_id, user_id) -> dict
```

`DELETE /project/{projectId}/users/{userId}`. Returns the project. The last `OWNER`
cannot be removed (409 "Can not delete last owner from project <id>"). A user who
is not a member of the project, also one who is only a member of its group, is a 404
("No relationship between project <id> and user <id> found").

The next four methods work from the user's side, over several projects. They are for
admins: other users get a 403.

### `get_user_projects`

```python
client.get_user_projects(user_id) -> dict
```

`GET /user/{userId}/projects/`: which projects a user is a member of. The answer is
the whole group tree of [`get_groups`](#get_groups) with every project in the
`children` of its group (a project has `projectId`, a group has `id`). Each project
has `userTeamLevel`: the user's permission as a member of the project (`OWNER`,
`EDIT`, `READONLY`), or `None`. Group membership does not count here. The spec
describes a paginated list; Hive 2026.12.4 returns the tree. An unknown user is a
404.

```python
def projects(node):
    for child in node["children"]:
        yield from projects(child) if "projectId" not in child else [child]

member_of = {p["projectName"]: p["userTeamLevel"]
             for p in projects(client.get_user_projects(user_id)) if p["userTeamLevel"]}
```

### `add_user_to_projects`

```python
client.add_user_to_projects(user_id, project_ids, permission) -> list
```

`POST /user/{userId}/add-permission/projects/` with `{"projects": [...],
"permissionType": permission}`: makes the user a member of each project. Unlike
[`add_project_users`](#add_project_users), a user who is a member already gets the
new permission. If one project or the user is unknown, nothing changes (404).
Returns the projects (the spec says no body).

### `remove_user_from_projects`

```python
client.remove_user_from_projects(user_id, project_ids) -> list
```

`POST /user/{userId}/remove-permission/projects/` with `{"projects": [...]}`.
Returns the projects the user was removed from (`[]` if the user was a member of
none). **Unlike [`remove_project_user`](#remove_project_user), Hive removes the last
`OWNER` too**, which can leave a project with no members (admins can still manage
it). An unknown project is a 404.

### `add_users_to_projects`

```python
client.add_users_to_projects(user_ids, project_ids, permission) -> list
```

`POST /users/add-permission/projects/` with `{"users", "projects",
"permissionType"}`: [`add_user_to_projects`](#add_user_to_projects) for several
users in one request. If one user or project is unknown, nothing changes (404
"Users <id> was not found"). Returns the projects.

### `archive_project`

```python
client.archive_project(project_id) -> dict
```

`PUT /project/{projectId}/archive` with `{"archived": true}`. Returns the project with
`projectIsArchived: true` and `projectArchiveDate` set.

### `activate_project`

```python
client.activate_project(project_id) -> dict
```

Restores an archived project (`{"archived": false}`). Returns the project with
`projectArchiveDate: null`.

## Project templates

A project template carries a project schema: the definitions of the custom fields
(`data`) of the projects created from it. A project keeps its own copy of the schema
(`projectSchema` in [`get_project`](#get_project)): editing the template later gives
the template a new schema `id` (its `version` stays 1) and leaves existing projects
as they were. Hive's answers about a project have no `projectTemplateID`, even when
the project was created from a template; a project still on the template's current
schema has the same `projectSchema.id`. The number of templates is limited by the Hive edition (creating
one more is a 461 `LimitExceededError`).

### `get_project_templates`

```python
client.get_project_templates(**params) -> dict
```

`GET /project/templates/`; `params` go to the query string: `offset`, `limit`,
`search` (case-insensitive, in the name and the description). Returns a page:
`{"items": [...], "totalCount", "offset", "hasNext"}`. Each template: `id`, `name`,
`description` (`""` when not set), `isDefault` (Hive's built-in "Default template"),
`defaultIssueSchemaID` (`null` when not set), `defaultReportTemplateName`.

### `get_project_template`

```python
client.get_project_template(template_id) -> dict
```

`GET /project/templates/{projectTemplateID}/`: the fields of
[`get_project_templates`](#get_project_templates) plus `projectSchema` (`null` for a
template without one), `checklists` (`[{"name", "description", "children"}]`) and
`wikiPages` (`{"name", "pageText", "children"}`), which new projects start with.
Hive can return `checklists: null` for a template with no checklist.

`projectSchema`: `id`, `version`, `created`, `updated`, `fieldsOrder` (field names),
`predefinedFieldsSettings` and `additionalFieldsSettings`: field definitions
`{"name", "displayName", "type", "isList", "allowedValues": [{"value", "displayValue"}],
"hidden", "required", "metadata"}`. `type` is one of `TEXT`, `TEXT_MD`,
`TEXT_SUGGESTED`, `INTEGER`, `FLOAT`, `BOOLEAN`, `DATE`, `DATETIME`, `UUID`, `FILE`, ...

An unknown id raises `HiveRestError` with `status_code` 404 ("ProjectTemplate with
'<id>' was not found.").

### `create_project_template`

```python
client.create_project_template({'name': 'Project template', 'description': 'For new projects'}) -> dict
```

`POST /project/templates/` takes Hive's template fields as JSON and returns the
saved template, including its UUID in `id`. A template created with a name and
description has `projectSchema: null` and `isDefault: false`. The edition limit
returns HTTP 461.

### `update_project_template`

```python
client.update_project_template(template_id, {'description': 'Updated description'}) -> dict
```

`PATCH /project/templates/{projectTemplateID}/` takes the fields to change and
returns the updated template. For example, a description-only patch keeps the
template's name and UUID. Pass `projectSchema` to change the definitions for
future projects made from the template. An unknown UUID returns HTTP 404.

### `delete_project_template`

```python
client.delete_project_template(template_id) -> None
```

`DELETE /project/templates/{projectTemplateID}/` deletes the template by UUID.
Hive returns HTTP 404 for an unknown template and HTTP 400 for its default template.

### `get_project_fields`

```python
client.get_project_fields() -> list
```

`GET /project/schema/fields/`: the custom project fields of all templates, as
`[{"name", "displayName", "type", "isList", "allowedValues": [{"value"}]}]` (hidden
fields included). These are the names to use in `data` filters of
[`get_projects`](#get_projects) and in `data` of [`update_project`](#update_project).

## Issues

### `get_issues`

```python
client.get_issues(project_id, offset=0, limit=100, filters=None, **params) -> dict
```

`POST /project/{projectId}/graph/issue_list`. `offset` and `limit` (`-1` for all) go
to the query string, `filters` is the JSON body (sent as is, `None` = all issues),
`params` are more query parameters. Returns a page: `{"items": [issue, ...],
"totalCount", "offset", "hasNext"}`; no match gives `"items": []`. An unknown project
is a 404.

| `filters` key | Keeps the issues |
|---|---|
| `findFilter` | with the text (case-insensitive) in the name, weakness type, status or descriptions; IPs and hostnames are not searched |
| `status` | with one of these statuses, e.g. `["verified", "draft"]` (a single string works too) |
| `weaknessType`, `issueSourceType`, `syncStatus`, `criticalityScore` | with one of these values, e.g. `{"weaknessType": ["CWE-89"]}` |
| `ips`, `hostnames` | with an asset on one of these IPs / hostnames |

Several keys must all match. An unknown key is a 400 ("Invalid filter or order field").
The spec lists only `findFilter`; the other keys were checked on Hive 2026.12.4.

| `params` | |
|---|---|
| `order` | sort by a field (`name`, `status`, `totalScore`, `postTime`, ...), `-name` for descending; a list sorts by several (`["status", "name"]`). An unknown field is a 400. |
| `sourceType` | only issues from this source, e.g. `Manual` (case-sensitive) |

Issue fields: `uuid` (use it with `update_issue`), `id` (graph node id, integer),
`name`, `status` (the `name` of one of the project's [statuses](#issue-statuses)),
`criticalityScore` and `probabilityScore` (0..4), `totalScore`, `cvssScore`,
`cvssVector`, `weaknessType`, `assets` (`ip`, `hostname`, `port`, `protocol`, `path`),
`files` (attached files: `uuid`, `filename`, `caption`, `mimetype`, `filesize`),
`ips`, `hostnames`, `requests`, `additionalFields` (`generalDescription`,
`technicalDescription`, `reproduceDescription`, `risksDescription`,
`recommendations`), `postTime`, `editTime`, `creatorUuid`, `issueSourceType`.

`hexway_hive_api.Issue(**item)` turns an item into a model.

```python
page = client.get_issues(project_id, limit=-1, filters={"status": ["verified"]}, order="-totalScore")
critical = [i for i in page["items"] if i["criticalityScore"] >= 3]
```

### `get_issue`

```python
client.get_issue(project_id, issue_id) -> dict
```

`GET /project/{projectId}/graph/issues/{issueId}`: one issue by its **UUID**
(`uuid`). The graph id (`id`, an integer) gives a 404, as does an issue of another
project. The fields of [`get_issues`](#get_issues), with `checkmarks` (the linked
checklist items) and `nodeCreator` instead of `checkmarkCount`, `creatorUuid` and the
message counts.
### `check_issue_move`

`GET /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/`
checks the projects for an issue move. Hive 2026.12.4 returns a list of messages.

### `move_issues`

`POST /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/`
takes a JSON array of issue UUIDs; it must have at least one (400 for an empty
list, 415 without a body on Hive 2026.12.4). The response has `taskId`. Once the
move completes, look up each issue by its original UUID in the destination project.

### `filter_project_assets`

```python
client.filter_project_assets(project_id, filters) -> dict
```

`POST /project/{projectId}/graph/assets/filter/`. Returns available asset field values for the filters,
including `ips`, `hostnames`, `ports`, `protocols` and `paths`.


### `get_issue_assets`

```python
client.get_issue_assets(project_id, issue_id) -> list
```

`GET /project/{projectId}/graph/issues/{issueId}/assets/`. Lists asset records for an issue UUID. Each
asset has a `uuid` for detail, changes and deletion.


### `create_issue_assets`

```python
client.create_issue_assets(project_id, issue_id, assets) -> list
```

`POST /project/{projectId}/graph/issues/{issueId}/assets/`. Sends a list of asset records and returns
the newly created records.


### `get_issue_asset`

```python
client.get_issue_asset(project_id, issue_id, asset_id) -> dict
```

`GET /project/{projectId}/graph/issues/{issueId}/assets/{assetId}`. Pass the asset's `uuid`. An unknown
asset returns HTTP 404.


### `update_issue_asset`

```python
client.update_issue_asset(project_id, issue_id, asset_id, asset) -> dict
```

`PATCH /project/{projectId}/graph/issues/{issueId}/assets/{assetId}`. Returns the updated record. Hive
2026.12.4 clears omitted asset fields, so include all values that should be kept.


### `delete_issue_asset`

```python
client.delete_issue_asset(project_id, issue_id, asset_id) -> dict
```

`DELETE /project/{projectId}/graph/issues/{issueId}/assets/{assetId}`. Deletes the issue asset by UUID
and returns its last saved fields.


### `delete_issue_component_value`

```python
client.delete_issue_component_value(project_id, issue_id, value_id) -> dict
```

`DELETE /project/{projectId}/graph/issues/{issueId}/components/{issueComponentValueId}/`. Uses the UUID
of the component value attached to the issue. Hive 2026.12.4 returned HTTP 500 for an unknown value on
an existing issue.


### `get_issue_uuids`

```python
client.get_issue_uuids(project_id) -> list
```

`GET /project/{projectId}/graph/issues_uuid_list`: the `uuid` of every issue of the
project, a list of strings in no particular order (it takes no filter and no `order`).
It gives the same UUIDs as the `items` of [`get_issues`](#get_issues) with `limit=-1`,
in a far smaller answer: use it when only the UUIDs are needed, e.g. to walk the
issues one by one with [`get_issue`](#get_issue). A project without issues gives `[]`;
an unknown project is a 404 ("No project with such id found").

```python
for uuid in client.get_issue_uuids(project_id):
    print(client.get_issue(project_id, uuid)["name"])
```

### `get_issue_ids`

```python
client.get_issue_ids(project_id) -> list
```

`GET /project/{projectId}/graph/issues_id_list`: the graph id (`id`, an integer) of
every issue of the project, a list of integers in no particular order (it takes no
filter and no `order`). The ids are those of the `items` of [`get_issues`](#get_issues).
[`get_issue`](#get_issue) needs the UUID instead; a graph id goes into
[`get_project_page_metadata`](#get_project_page_metadata). A project without issues
gives `[]`; an unknown project is a 404 ("No project with such id found").

### `get_all_issues`

```python
client.get_all_issues(filters=None, **params) -> dict
```

`POST /issues_list/`: the issues of all projects the user can see, with the
`filters` and `params` of [`get_issues`](#get_issues) (`offset`, `limit`, `order`,
`sourceType` go in `params` here). Returns `{"items", "totalCount", "offset",
"hasNext", "totalProjects"}`; each issue also has `project`, the project it belongs
to, and `order` accepts `project` too.

### `update_issue`

```python
client.update_issue(project_id, issue_id, fields: dict) -> dict
```

`PATCH /project/{projectId}/graph/issues/{issueId}` with `fields` as JSON; `issue_id`
is the issue's `uuid` (the graph `id` is a 404). Only the fields sent change. Hive
accepts:

- `name`, `criticalityScore`, `probabilityScore` (0..4), `weaknessType`, `ips`,
  `hostnames`;
- `status`, the `name` of one of the project's statuses
  ([`get_project_statuses`](#get_project_statuses); not in the spec, but it works;
  another status is a 403 "Such status is not supported");
- `generalDescription`, `technicalDescription`, `reproduceDescription`,
  `risksDescription`, `recommendations`: stored in `additionalFields`;
- `additionalFields`: the descriptions and the fields of the project's
  [issue schema](#issue-schemas), merged key by key (the others keep their values,
  `None` clears one). Hive checks the types (400) and drops fields the schema does
  not have.

Hive ignores `assets` (they have endpoints of their own) and unknown keys. Returns
the updated issue.

```python
client.update_issue(project_id, issue["uuid"], {"status": "verified", "criticalityScore": 3,
                                                "additionalFields": {"effort": 8}})
```

### `update_issues`

```python
client.update_issues(project_id, changes) -> list
```

`PATCH /project/{projectId}/graph/issues` with a list of `{"uuid": ..., <fields>}`:
changes several issues in one request, each like [`update_issue`](#update_issue).
Returns the updated issues. Hive applies the items in order and stops at the first
unknown `uuid` (404 "No node found with <uuid> id"): **the items before it stay
changed**. An item without `uuid` is a 400; an empty list returns `[]`.

```python
client.update_issues(project_id, [{"uuid": i["uuid"], "status": "retest_required"} for i in fixed])
```

### `create_issues`

```python
client.create_issues(project_id, issues, **params) -> list
```

`POST /project/{projectId}/graph/issues` with the list of issues as JSON, one request
for all; returns the new issues in the same order, with their `uuid` and `id`. An
issue takes the fields of [`update_issue`](#update_issue): always send `name` (Hive
2026.12.4 fails with 500 without it, Hive 2026.11.1 answered 400), `status` defaults
to `draft`. `assets` are ignored here too. An unknown project is a 404.

`params` go to the query string: `sourceType` is stored as the issues'
`issueSourceType`, as given (`Nessus`); without it, `Manual`.

```python
created = client.create_issues(project_id, [
    {"name": "Open redirect in logout", "status": "draft", "criticalityScore": 2,
     "weaknessType": "CWE-601", "additionalFields": {"generalDescription": "Redirects to any URL"}},
    {"name": "Missing security headers"},
])
```

### `create_issue`

```python
client.create_issue(project_id, issue: dict, **params) -> dict
```

[`create_issues`](#create_issues) with one issue; returns the new issue.

### `delete_issue`

```python
client.delete_issue(project_id, issue_id) -> dict
```

`DELETE /project/{projectId}/graph/issues/{issueId}` by the issue's `uuid`; returns
the deleted issue. The graph `id`, an issue of another project and an unknown uuid
are a 404 ("No node found with <id> id").

### `delete_issues`

```python
client.delete_issues(project_id, issue_ids) -> None
```

`POST /project/{projectId}/graph/issues/mass_delete/` with `{"idList": [...]}`:
deletes several issues in one request. Unlike [`delete_issue`](#delete_issue), it
takes the **graph ids** (`id`, integers); a UUID is a 400 ("... is not of type
'integer'"). Ids that are not issues of this project (issues of other projects,
hosts and other nodes, unknown ids) are skipped without an error.

```python
done = client.get_issues(project_id, limit=-1, filters={"status": ["fix_confirmed"]})["items"]
client.delete_issues(project_id, [i["id"] for i in done])
```

### `get_issue_status_changes`

```python
client.get_issue_status_changes(project_id, issue_id) -> list
```

`GET /project/{projectId}/graph/issues/{issueId}/status_changes`: the status history
of an issue (by `uuid`), newest first. Each entry: `newValue` (the status set),
`oldValue` (`null` on Hive 2026.12.4), `author` (the login), `datetime`, `source`
(`local`), `issueId`, `projectId`. The status an issue was created with is the first
entry. An unknown issue gives `[]`, not a 404.

### `get_issue_history`

```python
client.get_issue_history(project_id, issue_id, **params) -> dict
```

`GET /project/{projectId}/issues/{issueId}/history/`: a page of the changes of an
issue (by `uuid`), newest first:

```json
{
  "items": [
    {"uuid": "…", "actionType": "EDIT", "authorUuid": "…", "created": "2026-01-01T00:00:00.000000Z",
     "fieldsChanges": [{"fieldLabel": "status", "previousValue": "ready", "nextValue": "accepted_risk"}],
     "meta": {}, "nodeLabel": "Issue", "nodeUuid": "…", "projectUuid": "…"}
  ],
  "totalCount": 3, "offset": 0, "hasNext": false, "countForTheHighestLicense": 6
}
```

`actionType` is `CREATE` (the fields the issue was created with) or `EDIT`.
`params`: `offset`, `limit`, `actionType` (`CREATE` or `EDIT`; another value is a
400) and `withTrackableChanges` (`True`: only entries with `fieldsChanges`, `False`:
only those without).

- The Hive edition limits the history: `totalCount` counts the entries this edition
  shows, `countForTheHighestLicense` all of them. On the test stand (Hive 2026.12.4)
  only the 3 newest of 6 were returned.
- Changes of `additionalFields` are listed: an [`update_issue`](#update_issue)
  that changes only them leaves an `EDIT` entry with that change (`fieldLabel`,
  `previousValue`, `nextValue`). On Hive 2026.11.1 the entry had empty `fieldsChanges`.
- An unknown issue or project is a 404 ("NotFoundError, No node found with <id> id",
  "No project with such id found").

## Files and attachments

### `get_file_by_id`

```python
client.get_file_by_id(file_id) -> bytes
```

`GET /files/{fileId}/`.
Download a stored file by UUID without supplying its project ID.

### `get_file`

```python
client.get_file(project_id, file_id) -> bytes
```

Downloads a file attached to a project node. `file_id` is the file's `uuid`, e.g.
from an issue's `files`. The content is returned as is, never parsed, also for
JSON files. Hive returns 425 while the file contents are still unavailable.

```python
for f in issue["files"]:
    Path(f["filename"]).write_bytes(client.get_file(project_id, f["uuid"]))
```

### `get_project_attachment`

`GET /project/{projectId}/attachment/{attachmentId}/` returns the contents of a
project field attachment as bytes. Pass an attachment UUID from a `FILE` field
in the project's `data`. An unknown attachment is a 404.

### `upload_file`

`POST /project/{projectId}/graph/file` accepts bytes as
`application/octet-stream` and returns upload metadata including `uuid`,
`filesize`, `controlSum` and `mimetype`.

### `upload_file_node`

`POST /project/{projectId}/graph/file_node` uploads a multipart file and links
the new file node to the parent with the given integer graph `node_id`.
Pass the `filename` and file contents as bytes. `caption` defaults to an empty
string, and `content_type` defaults to `application/octet-stream`. Hive returns
the file node metadata. Pass its `uuid` to `get_file()` to retrieve the bytes.

## Issue schemas

An issue schema (Hive's API calls it a *customization*) defines the fields of the
issues: `predefinedFieldsSettings` (Hive's own fields: `name`, `status`, `assets`,
`criticalityScore`, ...), `additionalFieldsSettings` (the others, built-in
descriptions and your own fields), `order` (field names in the order the web UI
shows them), `scoreMethod` (`SIMPLE` or `CVSS`), `assetVersion`, `isDefault`.

Where a schema applies:

- **Global:** the schemas exist on their own; the one with `isDefault: true` is what
  new projects get.
- **Project:** a project has its own copy of one schema, set with
  [`set_project_issue_schema`](#set_project_issue_schema) while the project has no
  issues. Changing or deleting the schema later does not change the project's copy.
- **Issue:** the values of the additional fields are in `additionalFields` of each
  issue ([`get_issues`](#get_issues), [`get_issue`](#get_issue)); a field without a
  value is `null`. They are written with [`update_issue`](#update_issue)
  (`{"additionalFields": {"effort": 8}}` changes `effort` and keeps the other fields)
  or when an issue is created. Hive checks the type (400 "Not a valid integer.") and
  drops fields the project's schema does not have.

A field definition: `name`, `displayName`, `type` (`TEXT`, `TEXT_MD`, `INTEGER`,
`FLOAT`, `BOOLEAN`, `DATE`, `DATETIME`, `CVSS_BASE_VECTOR`, ...), `isList`, `required`,
`hidden`, `allowedValues` (`[{"value", "displayValue"}]`, both required), `metadata`.
Field names must be unique and may not be names of Hive's own issue fields (`id`,
`uuid`, `name`, `status`, `assets`, `labels`, `tags`, `notes`, `files`,
`attachments`, `sla`, ...): Hive answers 403 "Custom field may not be one of [...]"
with the whole list.

```python
default = next(s for s in client.get_issue_schemas() if s["isDefault"])
schema = client.create_issue_schema({
    "name": "Pentest issues",
    "description": "Default fields plus effort",
    "order": default["order"] + ["effort"],
    "predefinedFieldsSettings": default["predefinedFieldsSettings"],
    "additionalFieldsSettings": default["additionalFieldsSettings"]
        + [{"name": "effort", "displayName": "Effort, hours", "type": "INTEGER"}],
})
client.set_project_issue_schema(project_id, schema["id"])   # before the first issue
```

### `get_issue_schemas`

```python
client.get_issue_schemas() -> list
```

`GET /customization/issues/`: all issue schemas. Each has the keys above plus `id`,
`userId` (the author), `timestamp` and `structures`.

### `get_issue_schema`

```python
client.get_issue_schema(schema_id) -> dict
```

`GET /customization/issues/{customizationId}/`: one schema. An unknown id is a 404
("No customization with such id found").

### `create_issue_schema`

```python
client.create_issue_schema(schema: dict) -> dict
```

`POST /customization/issues/` with `schema` as JSON, sent as is. `name`,
`description`, `order`, `predefinedFieldsSettings` and `additionalFieldsSettings` are
required (400 otherwise); an empty `predefinedFieldsSettings` gets Hive's 16 default
fields. A field needs `name`, `displayName` and `type`. Two schemas may have the same
name. Returns the new schema.

### `update_issue_schema`

```python
client.update_issue_schema(schema_id, changes: dict) -> dict
```

Hive's `PUT /customization/issues/{customizationId}/` needs the whole schema (a PUT
with only `name` is a 400), so the method reads the schema first, replaces the
top-level keys given in `changes` and sends `name`, `description`, `order`,
`predefinedFieldsSettings`, `additionalFieldsSettings`, `scoreMethod`,
`assetVersion` (and `componentSettings` when present). A list such as
`additionalFieldsSettings` is replaced as a whole: to add a field, read the schema
and pass the extended list. `isDefault` is read-only. Projects linked earlier keep
their copy. Returns the updated schema.

### `delete_issue_schema`

```python
client.delete_issue_schema(schema_id) -> dict
```

`DELETE /customization/issues/{customizationId}/`. Projects that use the schema keep
their copy. Returns the deleted schema; an unknown id is a 404.

### `get_issue_fields`

```python
client.get_issue_fields() -> list
```

`GET /customization/issues/fields/`: the additional fields of all schemas, as
`[{"name", "type", "isList", "allowedValues": [{"value"}]}]`. These are the names
that can appear in `additionalFields` of issues.

### `get_project_issue_schema`

```python
client.get_project_issue_schema(project_id) -> dict
```

`GET /project/{projectId}/settings/issues/`: the project's copy of its issue schema,
with the `id` and `name` of the schema it was made from. An unknown project id is a
500 on Hive 2026.12.4, not a 404.

### `set_project_issue_schema`

```python
client.set_project_issue_schema(project_id, schema_id) -> dict
```

`PUT /project/{projectId}/settings/issues/` with `{"id": schema_id}`: gives the
project a copy of the schema. Only while the project has no issues: otherwise Hive
answers 403 ("Can not change issue settings if issues already exist on the
project."). An unknown schema is a 404. Returns the project's new issue schema.

## Users and groups

User ids and group ids are both UUID strings; they are different objects (a group
id is never a user id). Any logged-in user can list users and read users and
groups by id; the group tree shows only the groups the user is a member of.

A user gets rights in two separate places, both with `OWNER`, `EDIT` or `READONLY`:
as a member of a group ([`get_group_users`](#get_group_users) and the methods after
it) and as a member of a project ([`get_project_users`](#get_project_users) and the
methods after it). The lists do not mix: a group member is not listed among the
members of the group's projects, and project methods do not see them.

### `get_user_feed`

`POST /user/{userId}/feed/` returns `items`, `offset`, `totalCount` and
`hasNext`. Pass `filters` as a JSON body with `projectId` (a list of project UUIDs),
`entityUuid`, `parentUuid`, `action` or `entityType`. Pass `offset`, `limit`
and `order` as query parameters.

### `get_notifications`

`GET /notifications/` returns the current user's notification records as a list.
Use a record's `id` to mark it as read.

### `mark_notification_read`

`POST /notifications/{notificationID}/read/` marks the notification with the
given UUID as read. An unknown notification is a 404.

### `get_notification_settings`

`GET /user/settings/notifications/` returns the current user's preferences.
The boolean fields are `enabled`, `newIssueMessage` and `issueStatusChange`.

### `update_notification_settings`

`PATCH /user/settings/notifications/` takes a dict of changes and returns the
saved preferences. Pass any of `enabled`, `newIssueMessage` and `issueStatusChange`.
Hive keeps omitted preferences.

### `get_users`

```python
client.get_users(**params) -> list
```

`GET /user/`; `params` are filters for the query string, under Hive's names.
Booleans are sent as `true`/`false`, `None` values are left out; several filters
must all match. No match gives `[]`.

| Parameter | Keeps the users |
|---|---|
| `search` | whose name or e-mail (the login) contains the text (case-insensitive) |
| `role` | with this role: `ADMIN`, `EDITOR` or `READONLY` (upper case; anything else is a 400) |
| `confirmed` | confirmed (`True`) or not (`False`) |
| `createDateGte`, `createDateLte`, `loginDateGte`, `loginDateLte`, `sessionRefreshDateGte`, `sessionRefreshDateLte` | created / last logged in / last active in the range; dates as `2026-01-12T00:00:00.000000Z` (other forms are a 400) |
| `order` | sorted by a field, e.g. `userName`; `-userName` for descending |

`mfaConfirmed` is in the spec, but Hive 2026.12.4 rejects it with 400 ("Unknown field").

Each user: `userId`, `userName`, `userLogin` (the e-mail for users created in Hive),
`userEmail`, `role`, `userIsAdmin`, `permissions` (`["ALL"]` for admins, else the
role's permissions), `userType` (`LOCAL`, `LDAP`, `OPENID`), `userIsConfirmed`,
`userLastConfirmed` (no `Z`, unlike the other dates), `userCreateDate`, `lastLoginDate` and `sessionRefreshDate`
(`null` until the first login), `mfaConfirmed` (`null` or a boolean),
`passwordChangeRequired`, `additionalInfo` (`null` when not set).

```python
editors = client.get_users(role="EDITOR", confirmed=True, order="userName")
```

### `get_user`

```python
client.get_user(user_id) -> dict
```

`GET /user/{userId}/`: one user, the same fields as in [`get_users`](#get_users).
An unknown id raises `HiveRestError` with `status_code` 404 ("A User with the
specified ID was not found.").

### `get_me`

```python
client.get_me() -> dict
```

`GET /user/me/`: the logged-in user, the same fields as in [`get_users`](#get_users).

### `create_user`

```python
client.create_user(fields: dict) -> dict
```

`POST /user/` with `fields` as JSON: `userName`, `userEmail` and `userPassword` are
required (400 without them, or with an e-mail that is not one); `role` (`ADMIN`,
`EDITOR`, `READONLY`; `EDITOR` by default) and `additionalInfo` are optional.
Returns the new user, in the format of [`get_users`](#get_users). A user created by
an admin is confirmed and logs in with the e-mail at once; `userLogin` is the part
of the e-mail before `@`. The number of users is limited by the Hive edition: one
more is a 500 ("LimitExceededError, Limit exceeded for users for the current
edition.").

```python
user = client.create_user({"userName": "Jane Doe", "userEmail": "jane@example.com",
                           "userPassword": "...", "role": "READONLY"})
```

### `update_user`

```python
client.update_user(user_id, changes: dict) -> dict
```

`PATCH /user/{userId}/` with `changes` as JSON: `userName`, `userEmail` (the user
logs in with the new one; `userLogin` does not change), `userPassword`, `role`,
`additionalInfo`. Other keys are a 400 ("Unknown field."), an e-mail of another
user is a 400. Returns the user. Admins change any user. Other users can change
only themselves, and Hive ignores `role` then (200, the role stays). Admin rights
are `{"role": "ADMIN"}`.

### `delete_user`

```python
client.delete_user(user_id) -> dict
```

`DELETE /user/{userId}/`; returns the deleted user. Admins only. An unknown id is a
404. Hive 2026.12.4 also deletes the only `OWNER` of a project that has other
members (Hive 2026.11.1 refused with 403 "Impossible delete user"); the spec also names
the last admin.

### `confirm_user`

```python
client.confirm_user(user_id, confirmed=True) -> dict
```

`PUT /user/{userId}/confirm` with `{"confirmed": ...}`; `confirmed=False` takes the
confirmation back. A user who is not confirmed cannot log in (403). This is the
same flag ([`get_users`](#get_users): `userIsConfirmed`) that
[`block_users`](#block_users) clears. The state the user is in already is a 409
("User is already in that state"). Returns the user. Admins only.

### `block_users`

```python
client.block_users(user_ids) -> list
```

`PATCH /users/block/` with the list of user ids: blocked users cannot log in (403).
Blocking sets `userIsConfirmed` to `false` (see [`confirm_user`](#confirm_user)).
Returns the users (the spec says no body). The whole request is refused if one of
the users is blocked already (400 "You're trying to block users that are already
blocked") or unknown (404). Admins only.

### `unblock_users`

```python
client.unblock_users(user_ids) -> list
```

`PATCH /users/unblock/`, the reverse of [`block_users`](#block_users). The whole
request is refused if one of the users is not blocked (400 "You're trying to
unblock users that are already active") or unknown (404).

### `get_groups`

```python
client.get_groups() -> dict
```

`GET /groups/`: the group tree, as the root group (`default`) with nested `children`.
Each group: `id`, `name`, `description` (`null` when not set), `slug`, `fullSlug`
(`/default/red-team`), `parentId` (`null` for the root), `createDate`, `lastUpdated`,
`users` (`[{"userId", "userName", "userEmail", "permissionType"}]`, the members:
`OWNER`, `EDIT` or `READONLY`) and `children`. `permissionType` is the user's own
right on the group; for an admin it is set on the root only.

An admin sees every group. Other users see the root and the groups they are members
of. The groups a user may edit (Hive's `GET /groups/editable/`) are, for a non-admin,
those with `permissionType` `OWNER` or `EDIT`; for an admin, all of them.

```python
def walk(group, path=()):
    yield group, path
    for child in group["children"]:
        yield from walk(child, path + (group["name"],))

flat = {g["id"]: g["name"] for g, _ in walk(client.get_groups())}  # Hive's GET /groups/list/
```

### `get_group`

```python
client.get_group(group_id) -> dict
```

`GET /groups/{groupId}`: one group (a `dict`, although the spec says a list), with
the fields of [`get_groups`](#get_groups) and `permissionType`, the user's right on
it (`null` when the user has none: a user can read any group by id, also one the
tree does not show them). An unknown id raises `HiveRestError` with `status_code`
404 ("No project group with such id found").

### `create_group`

```python
client.create_group(fields: dict) -> dict
```

`POST /groups/` with `fields` as JSON: `name` and `parentId` are required (the root
group's id is `client.get_groups()["id"]`), `description` and `slug` are optional
(the slug is made from the name). Returns the new group, in the format of
[`get_groups`](#get_groups); the user who creates it is its `OWNER`. An unknown
`parentId` is a 500 on Hive 2026.12.4, not a 404.

```python
team = client.create_group({"name": "Web team", "parentId": client.get_groups()["id"]})
```

### `update_group`

```python
client.update_group(group_id, changes: dict) -> dict
```

`PATCH /groups/{groupId}` with `changes` as JSON: `name`, `description`, `slug` or
`parentId` (moves the group). Other keys are ignored;
renaming keeps the slug. Returns the group (a `dict`, although the spec says a
list). An unknown id is a 404; moving a group into its own subgroup is a 500 on
Hive 2026.12.4.

### `delete_group`

```python
client.delete_group(group_id) -> dict
```

`DELETE /groups/{groupId}`: deletes an empty group and returns it. A group with
projects or subgroups is a 403 ("Can not delete group with existing projects or
child groups"): move or delete them first. An unknown id is a 404.

### `get_group_users`

```python
client.get_group_users(group_id) -> list
```

`GET /groups/{groupId}/users/`: the members of a group,
`[{"userId", "userName", "userEmail", "permissionType"}]`, the same as `users` of
[`get_group`](#get_group). An unknown id is a 404.

### `add_group_users`

```python
client.add_group_users(group_id, users) -> dict
```

`POST /groups/{groupId}/users/` with `[{"userId", "permissionType"}]`. Returns the
group with its `users`. **Hive 2026.12.4 adds every new member as `READONLY`,
whatever `permissionType` says**; set the permission with
[`update_group_user`](#update_group_user) afterwards. A user who is a member already
keeps their permission. An unknown user is a 404 ("No user with such id found"); a
`permissionType` other than `OWNER`, `EDIT`, `READONLY` is a 400.

```python
client.add_group_users(group_id, [{"userId": user_id, "permissionType": "READONLY"}])
client.update_group_user(group_id, user_id, "EDIT")
```

### `update_group_user`

```python
client.update_group_user(group_id, user_id, permission) -> dict
```

`PATCH /groups/{groupId}/users/{userId}` with `{"permissionType": permission}`.
Returns the group with its `users`. A user who is not a member is a 404 ("No
relationship between group and user found").

### `remove_group_user`

```python
client.remove_group_user(group_id, user_id) -> dict
```

`DELETE /groups/{groupId}/users/{userId}`. Returns the group with its `users`. A
user who is not a member is a 404 (the message of
[`update_group_user`](#update_group_user)). Removing the only `OWNER` of a group is
a 403 `NotAllowedError` on Hive 2026.12.4 (a 500 on Hive 2026.11.1; the spec says 409).

## Issue statuses

The `status` of an issue is the `name` of a status. Each status: `name` (e.g.
`draft`, `verified`, `ready`, `retest_required`, `fix_confirmed`, `fix_unconfirmed`),
`displayName`, `color`, `icon`, `listOrder`, `system`, `author` (`system` or the
login of who created it), `syncing` (Hive-to-Hive sync: `NO`, `IN`, `OUT`).

- **Global:** the statuses of [`get_statuses`](#get_statuses).
- **Project:** a project gets a copy of the global statuses when it is created and
  keeps its own list from then on: global statuses created, changed or deleted later
  do not reach existing projects. Change a project's list with
  [`create_project_status`](#create_project_status) and the methods after it. An
  issue's status must be in its project's list (403 "Such status is not
  supported").

A new status needs `name` (lower-case letters, digits and `_`; 400 "String does not
match expected pattern." otherwise), `displayName`, `listOrder`, `color` (hex:
`#5C6BC0`, `#abc`) and `icon`, one of `$common-ghost`, `$common-cool-face`,
`$common-nerd-face`, `$common-happy-face`, `$common-smile`, `$common-scared-face`,
`$common-poker-face`, `$common-sad-face`, `$common-dead-face`, `$common-confused`,
`$common-devil`, `$common-skull`. Other keys (`system`, `syncing`, ...) are a 400.
System statuses (`system: true`) can be changed but not deleted.

```python
client.create_project_status(project_id, {
    "name": "accepted_risk", "displayName": "Accepted risk", "listOrder": 6,
    "color": "#8D6E63", "icon": "$common-cool-face",
})
client.update_issue(project_id, issue_id, {"status": "accepted_risk"})
```

### `get_statuses`

```python
client.get_statuses() -> list
```

`GET /settings/issues/statuses/`: the global statuses.

### `create_status`

```python
client.create_status(status: dict) -> dict
```

`POST /settings/issues/statuses/` with `status` as JSON, sent as is. Returns the
status. A name that exists is a 403 ("NotUniqueError, Status with the name draft
already exists."). Only projects created afterwards get the status.

### `update_status`

```python
client.update_status(name, changes: dict) -> dict
```

`PATCH /settings/issues/statuses/{statusName}` with `changes` as JSON: new
`displayName`, `listOrder`, `color` or `icon`. Returns the status. An unknown name
is a 404 ("NotFoundError, <name> status template was not found."). The name cannot
be changed: do not send `name`, Hive renames the status but answers 500.

### `delete_status`

```python
client.delete_status(name) -> dict
```

`DELETE /settings/issues/statuses/{statusName}`. Returns the deleted status. A
system status is a 403 ("Can not delete system created status"), and so is an
unknown name ("There is no status with the name <name> in this project.").
Projects keep their copy of the status.

### `get_project_statuses`

```python
client.get_project_statuses(project_id) -> list
```

`GET /project/{projectId}/settings/issues/statuses/`: the issue statuses of a
project. An unknown project id returns the global list, not a 404.

### `create_project_status`

```python
client.create_project_status(project_id, status: dict) -> dict
```

`POST /project/{projectId}/settings/issues/statuses/` with `status` as JSON, as for
[`create_status`](#create_status). Returns the status. A name the project has is a
403 (NotUniqueError); an unknown project is a 500.

### `update_project_status`

```python
client.update_project_status(project_id, name, changes: dict) -> dict
```

`PATCH /project/{projectId}/settings/issues/statuses/{statusName}`, as
[`update_status`](#update_status) but for the project's copy. Issues keep their
status (the `name` does not change). Returns the status. A name the project does not
have is a 403 ("NotAllowedError, <name> status template was not found.").

### `delete_project_status`

```python
client.delete_project_status(project_id, name) -> dict
```

`DELETE /project/{projectId}/settings/issues/statuses/{statusName}`. Returns the
deleted status. Hive refuses with 403 a system status ("Can not delete system
status draft."), a status issues of the project have ("There are issues with
status <name>. Can not delete") and a name the project does not have.

## Issue templates

An issue template holds ready values for a new issue: `name`, `templateFields`
(issue field -> value: Hive's own fields such as `name`, `weaknessType`,
`criticalityScore`, the descriptions, and fields of your own), `templateSchema`
(definitions of the fields of your own, as in an [issue schema](#issue-schemas):
`displayName`, `type`, `isList`, `hidden`, `allowedValues`, `metadata`) and
`keyWords` (a string, `null` when not set). Hive adds `id`, `edited` (changed after
it was created), `packId` and `pack`. Every field of `templateSchema` needs a value
in `templateFields` (400 "Field <name> exists in a schema but missing from a
template."). The API has no "create an issue from a template": read the template
and pass its `templateFields` to [`create_issue`](#create_issue).

Templates are kept in packs: `name`, `description`, `version` (`1.0.0` by default),
`locale` (`unk` by default), `author`, `format`, `packType` (`SYSTEM_WIDE`),
`userId` (who created it), `last_update`, `id`. The pack named `default` always
exists and cannot be deleted. A template is addressed by its pack and its own id.

```python
pack = client.create_issue_template_pack({"name": "Web findings"})
template = client.create_pack_issue_template(pack["id"], {
    "name": "SQL injection",
    "keyWords": "sqli,web",
    "templateFields": {"name": "SQL injection", "weaknessType": "CWE-89", "effort": 8},
    "templateSchema": {"effort": {"displayName": "Effort, hours", "type": "INTEGER"}},
})
client.create_issue(project_id, {"name": template["templateFields"]["name"],
                                 "weaknessType": template["templateFields"]["weaknessType"]})
```

### `get_issue_templates`

```python
client.get_issue_templates() -> list
```

`GET /templates/issues`: the templates of all packs, in no particular order.

### `create_issue_template`

```python
client.create_issue_template(template: dict) -> dict
```

`POST /templates/issues` with `template` as JSON, sent as is: a template in the
default pack. `name`, `templateFields` and `templateSchema` are required (400).
Returns the template.

### `get_issue_template_fields`

```python
client.get_issue_template_fields() -> list
```

`GET /templates/issues/fields/`: the fields defined in the `templateSchema` of all
templates, each `{"name", "type", "isList", "allowedValues"}`.

### `get_issue_template_packs`

```python
client.get_issue_template_packs() -> list
```

`GET /templates/issues/packs`: all packs, in no particular order.

### `create_issue_template_pack`

```python
client.create_issue_template_pack(fields: dict) -> dict
```

`POST /templates/issues/packs` with `fields` as JSON, sent as is. `name` is required
(400); `description`, `version`, `locale` and `author` are optional. A name that
exists gets a number appended (`Web findings` -> `Web findings1`). Returns the pack.

### `get_issue_template_pack`

```python
client.get_issue_template_pack(pack_id) -> dict
```

`GET /templates/issues/packs/{packId}/info`: one pack. An unknown id is a 404 ("A
pack with the specified ID was not found.").

### `update_issue_template_pack`

```python
client.update_issue_template_pack(pack_id, changes: dict) -> dict
```

`PATCH /templates/issues/packs/{packId}/info` with `changes` as JSON: new `name`,
`description`, `version`, `locale` or `author`. Returns the pack. An unknown id is a
404.

### `delete_issue_template_pack`

```python
client.delete_issue_template_pack(pack_id) -> dict
```

`DELETE /templates/issues/packs/{packId}/info`: the pack and its templates. Returns
the deleted pack. The default pack is a 403 ("Attempt to delete the default pack"),
an unknown id a 404.

### `get_pack_issue_templates`

```python
client.get_pack_issue_templates(pack_id) -> list
```

`GET /templates/issues/packs/{packId}`: the templates of one pack, in the format of
[`get_issue_templates`](#get_issue_templates). An unknown pack is a 404.

### `create_pack_issue_template`

```python
client.create_pack_issue_template(pack_id, template: dict) -> dict
```

`POST /templates/issues/packs/{packId}` with `template` as JSON, as for
[`create_issue_template`](#create_issue_template). Returns the template. An unknown
pack is a 404.

### `get_issue_template`

```python
client.get_issue_template(pack_id, template_id) -> dict
```

`GET /templates/issues/packs/{packId}/{templateId}`: one template. The pack must be
the template's own (`packId`): another pack, or an unknown id, is a 404 ("A pack or
template with the specified ID was not found.").

### `update_issue_template`

```python
client.update_issue_template(pack_id, template_id, changes: dict) -> dict
```

Changes some fields and keeps the others. Hive's `PUT
/templates/issues/packs/{packId}/{templateId}` replaces the whole template (a field
left out is cleared, other keys are a 400), so the library reads the template first
(`GET`), replaces the top-level keys given in `changes` (`name`, `templateFields`,
`templateSchema`, `keyWords`; a dict is replaced as a whole) and sends the result.
`{"keyWords": None}` clears the key words (Hive refuses `null`, so the key is left
out). Returns the template, with `edited: true`.

### `delete_issue_template`

```python
client.delete_issue_template(pack_id, template_id) -> dict
```

`DELETE /templates/issues/packs/{packId}/{templateId}`. Returns the deleted template.
An unknown id is a 404.

## Saved filters

A saved filter is a named query of the search bar of a project in Hive's web UI:
`filterName`, `filterText` (e.g. `ip == "10.20.0.10"`, `port == 443`; Hive stores it
as given and does not check it) and `filterUuid`. There are three kinds:

- **user** filters are seen only by their author;
- **library** filters are seen by every user; other users may not change or delete
  them (403 "You dont have rights to edit this filter");
- **project** filters belong to one project and are seen by its members.

```python
created = client.create_saved_filter({
    "filterName": "Web server",
    "filterText": 'ip == "10.20.0.10"',
    "projectFilter": True,
    "projectUuid": project_id,
})
filter_id = created["projectFilter"]["filterUuid"]
client.update_saved_filter(filter_id, {"filterText": 'ip == "10.20.0.11"'})
client.delete_saved_filter(filter_id)
```

### `get_saved_filters`

```python
client.get_saved_filters(project_id=None, **params) -> dict
```

`GET /filters`: the filters the user can see, by kind:

```json
{
  "libraryFilters": [{"filterUuid": "…", "filterName": "HTTPS", "filterText": "port == 443"}],
  "userFilters": [{"filterUuid": "…", "filterName": "Web server", "filterText": "ip == \"10.20.0.10\""}],
  "projectFilters": []
}
```

With `project_id` the answer also has the filters of that project (`projectUuid`);
without it the library sends `project=false` and `projectFilters` is left out (Hive
answers 400 "projectUuid should be specified to search for project filters" to a
request for project filters without a project). `params`: `library`, `user`,
`project` (`False` leaves that kind out of the answer). An unknown project gives an
empty `projectFilters`, not a 404; a project the user is not a member of is a 403.

### `get_saved_filter`

```python
client.get_saved_filter(filter_id) -> dict
```

`GET /filters/{filterId}`: one filter, `{"filterUuid", "filterName", "filterText"}`
(the spec says a list; Hive returns the object). Its kind is not in the answer. An
unknown id, or the user filter of another user, is a 404 ("A filter with the
specified ID was not found.").

### `create_saved_filter`

```python
client.create_saved_filter(fields: dict) -> dict
```

`POST /filters` with `fields` as JSON, sent as is. `filterName` and `filterText`
are required (400). The kind is set by `userFilter`, `libraryFilter` and
`projectFilter` (with `projectUuid`, else 400; an unknown project is a 404). Hive
saves one filter for each kind that is `True`, each with its own `filterUuid`, and
returns them by kind:

```json
{"libraryFilter": {"filterUuid": "…", "filterName": "HTTPS", "filterText": "port == 443"},
 "projectFilter": {"filterUuid": "…", "filterName": "HTTPS", "filterText": "port == 443"}}
```

With no kind set Hive saves nothing and returns `{}`. Names need not be unique.

### `update_saved_filter`

```python
client.update_saved_filter(filter_id, changes: dict) -> dict
```

`PATCH /filters/{filterId}` with `changes` as JSON: a new `filterName` and/or
`filterText`. Hive ignores other keys (the kind of a filter cannot be changed).
Returns the filter. An unknown id is a 404.

### `delete_saved_filter`

```python
client.delete_saved_filter(filter_id) -> None
```

`DELETE /filters/{filterId}`. An unknown id is a 404.

## Wiki and graph nodes

### `get_project_pages_metadata`

```python
client.get_project_pages_metadata(project_id) -> list
```

`GET /project/{projectId}/description`: the project's description (wiki) pages,
each with `_id` (node id), `name`, `order`, `uuid`.

### `get_project_pages`

```python
client.get_project_pages(project_id, filters=None, **params) -> dict
```

`POST /project/{projectId}/description/list/` returns a page of wiki metadata
with `items`, `offset`, `totalCount` and `hasNext`. Each item has `_id` (the
integer graph id), `uuid`, `name` and `order`. Nested pages may appear under
`havedesc`. A match on a child's name can return its parent with the child nested
under it.

The optional JSON filter `{"findFilter": "text"}` searches names and page text.
Use `offset`, `limit` and `order` (`"asc"` or `"desc"`) as query parameters.
An unmatched search returns an empty `items` list. An unknown project is a 404.

### `get_project_page_metadata`

```python
client.get_project_page_metadata(project_id, node_id) -> dict
```

`GET /project/{projectId}/graph/nodes/{nodeId}`: any graph node by its integer id
(a description page's `_id`, an issue's `id`, a host...). The fields depend on the
node type: a description page has `name`, `pageText` (Markdown), `children`, `files`;
an issue node has the issue fields plus `components`, `checkmarks`, `notes`.

### `get_wiki_page_history`

```python
client.get_wiki_page_history(project_id, wiki_page_id, **params) -> dict
```

`GET /project/{projectId}/wiki_pages/{wikiPageId}/history/` takes the wiki
page's `uuid`. Pass `offset`, `limit`, `actionType` (`"CREATE"` or `"EDIT"`)
and `withTrackableChanges` as query parameters. `True` selects entries with
tracked field changes and `False` selects entries without them.

The response has `items`, `offset`, `totalCount`, `hasNext` and
`countForTheHighestLicense`. Entries are newest first and include `actionType`,
`authorUuid`, `created` and `fieldsChanges` with `fieldLabel`, `previousValue`
and `nextValue`. On creation, `previousValue` can be `null`.
An unknown wiki page is a 404.

## Project graph

### `get_graph_hosts`

```python
client.get_graph_hosts(project_id, start=0, number=20) -> dict
```

`GET /project/{projectId}/graph/paginated/` pages through hosts stored in the
project. The response has `items`, `totalCount`, `offset` and `hasNext`.
Use `start` as the zero-based offset and `number` as the page size (1–200).
An IP row includes its `hostnames`, `ports`, `tags`, `notes`, `files` and
`issueCount`. A hostname without an IP appears as a row with `ip: ""`.

### `search_graph_hosts`

```python
client.search_graph_hosts(project_id, 'port == 443', start=0, number=20) -> dict
```

`POST /project/{projectId}/graph/search/paginated/` filters stored hosts by a Hive
expression sent as `searchString`. The pagination query and response fields are
the same as for [`get_graph_hosts`](#get_graph_hosts), with additional
`ipTotalCount`, `portTotalCount` and `hostnameTotalCount` fields. A search with
no matches has empty `items`. A syntax error returns HTTP 400.

### `get_graph_nodes`

```python
client.get_graph_nodes(project_id, node_ids) -> list
```

`POST /project/{projectId}/graph/nodes/get-multiple/` accepts a JSON array of
integer graph IDs and returns the raw node objects. Fields vary by type, as in
[`get_project_page_metadata`](#get_project_page_metadata). An empty ID list
returns HTTP 400. An unknown ID returns HTTP 404.

### `get_graph_node_by_uuid`

```python
client.get_graph_node_by_uuid(project_id, node_uuid) -> dict
```

`GET /project/{projectId}/graph/nodes/uuid/{nodeId}` reads a graph node by its
`uuid`. The response has the same type-specific fields as an integer-ID lookup
with [`get_project_page_metadata`](#get_project_page_metadata). An unknown UUID
returns HTTP 404.

### `get_graph_node_neighbors`

```python
client.get_graph_node_neighbors(project_id, node_uuid, depth=1) -> dict
```

`GET /project/{projectId}/graph/nodes/uuid/{nodeId}/neighbors/` takes a node UUID.
The optional `depth` query parameter controls how many relationships Hive follows.
Use `0` for the node alone. The result has `nodes` (`id`, `label`, `properties`)
and `relationships` (`id`, `start`, `end`, `type`, `properties`). `start` and
`end` are integer node IDs. Looking up the neighbors of an application node
returns HTTP 404.

### `get_graph_node_counts`

```python
client.get_graph_node_counts(project_id, label='port') -> list
```

`GET /project/{projectId}/graph/nodes/info` returns counts grouped by the supplied
`label` query parameter. Each row has a `label` value and an integer `count`.
For `port`, for example, a row can be `{"label": 443, "count": 1}`. Rows for `ip`
and `hostname` also include the integer graph `id` of the node. Use `service`,
`protocol`, `openPort`, `closedPort`, `product` or `tag` for other inventory groups.
An empty group returns `[]`, and an unsupported label returns HTTP 400.

### `get_graph_credentials`

```python
client.get_graph_credentials(project_id) -> list
```

`GET /project/{projectId}/graph/nodes/credentials/` lists the stored credential
records. The response includes each record's `uuid`, `type`, `login`, `value`
and linked `assets`. A project with no credential records returns `[]`.

### `create_graph_credentials`

```python
client.create_graph_credentials(project_id, credentials) -> list
```

`POST /project/{projectId}/graph/nodes/credentials/` accepts a JSON array and
returns the created records. Send Hive's `type` and `value` for each record,
with optional `login`, `description` and integer `assetIds`.

### `parse_graph_credentials`

```python
client.parse_graph_credentials(project_id, settings) -> list
```

`POST /project/{projectId}/graph/nodes/credentials/custom/parse` accepts
`columns`, `rowSep`, `columnSep`, `data` and `type`, plus optional
`excludeHeaders` and `description`. Hive 2026.12.4 returns a list of parsed
records. The call previews the import and leaves stored records unchanged.

### `get_graph_apps`

```python
client.get_graph_apps(project_id) -> list
```

`GET /project/{projectId}/graph/apps/` lists saved applications. Hive 2026.12.4
answers this path directly and redirects the one without the trailing slash to it
(Hive 2026.11.1 does it the other way round), so both work on both versions. Each
application has an integer `id`, a `uuid`, a `name`, an `appType`, `parentId` and
`parentPort` (the port it runs on), `hostnames`, `creatorUuid` and `postTime`. An
application created through its own endpoint has `null` in `appType`, `parentId`
and `parentPort`. A project with no apps returns `[]`.

### `get_graph_app_requests`

```python
client.get_graph_app_requests(project_id, app_id) -> list
```

`GET /project/{projectId}/graph/apps/{appId}/requests` lists stored request
metadata for an application. Pass the integer `id` from
[`get_graph_apps`](#get_graph_apps). Each saved request has a `uri`, a `method`,
a `responseCode`, a `requestId` and a `hasNotes` flag. A URI without saved
requests appears with `hasRequests: false`.

### `create_graph_app_uris`

```python
client.create_graph_app_uris(project_id, app_id, uris) -> list
```

`POST /project/{projectId}/graph/apps/{appId}/uris`.
Add URI records to the application identified by its integer graph ID. Returns the
new URI records: `id`, `uuid`, `uri`, `fullPath`, `baseNodeId` (the application),
`source` (`manually`), the counts `requestCount`, `checklistCount`, `issueCount`
and `categoryCount`, and since Hive 2026.12.2 also `method`, `status`, `detail`,
`contentType` and `postTime` (`null` for a new URI, except the time), next to
`requests`, `notes`, `tags`, `features`, `files`, `queries`, `labels` and `relevant`.

### `get_graph_app_uri_requests`

```python
client.get_graph_app_uri_requests(project_id, app_id, uri_id) -> list
```

`GET /project/{projectId}/graph/apps/{appId}/uris/{uriId}/requests`.
List stored request summaries for one URI. Use the integer application and URI IDs.

The methods from here to `unlink_graph_app_uri_issues` need Hive 2026.12.2 or
newer. They address an application by its `uuid` (from
[`get_graph_apps`](#get_graph_apps)), not by its integer `id`, and its URIs,
categories and saved requests by their `uuid` too. New URIs still come from
[`create_graph_app_uris`](#create_graph_app_uris), an import, or both.

### `create_graph_app`

```python
client.create_graph_app(project_id, name) -> dict
```

`POST /project/{projectId}/graph/apps/`. Create an application and return it:
`id`, `uuid`, `name` and `hostnames` (empty). Hive does not check the name: an
empty one is accepted.

### `delete_graph_app`

```python
client.delete_graph_app(project_id, app_uuid) -> dict
```

`DELETE /project/{projectId}/graph/apps/{appUuid}/`. Delete an application and
return it: `id`, `name` and `uuid` (the contract lists all the applications of
the project). Its URIs, categories and saved requests go with it, and so do the
links between its URIs and the project's checklist items and issues. The
checklist items and the issues stay. A second call answers 404.

### `get_graph_app_categories`

```python
client.get_graph_app_categories(project_id, **params) -> list
```

`GET /project/{projectId}/graph/apps/{appUuid}/category/`. The categories of an
application as a tree: the top-level categories, each with its `children`. A
category has `uuid`, an integer `id`, `name`, `postTime`, `userUuid` and
`uriCount`. Without categories the answer is `[]`.

`uriCount` is not always the number of linked URIs: Hive counts a URI once more
when a URI above it is linked to the same category (`/v1/invoices` and
`/v1/invoices/{id}` linked give 3).

Query parameter `search` returns the categories whose name contains the text in
any case; a nested category is found too.

### `create_graph_app_category`

```python
client.create_graph_app_category(project_id, app_uuid, name, parent_uuid=None) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/category/`. Add a category and
return it, with `uriCount` 0. Names are unique in the whole application, nested
categories included: a name that is already used answers 400
(`NotUniqueNodeError`). With `parent_uuid` the category is nested below another
one and appears in its `children`.

### `update_graph_app_category`

```python
client.update_graph_app_category(project_id, app_uuid, category_uuid, name) -> dict
```

`PATCH /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/`.
Rename a category and return it (the contract lists an array). Only the name
changes: the category keeps its URIs and its place in the tree. A name that
another category has answers 500, and so does a body with
`parentCategoryUuid`: a category cannot be moved.

### `delete_graph_app_category`

```python
client.delete_graph_app_category(project_id, app_uuid, category_uuid) -> dict
```

`DELETE /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/`.
Delete a category and return it. Categories nested below it are deleted too. The
URIs stay, without a category.

### `link_graph_app_uri_categories`

```python
client.link_graph_app_uri_categories(project_id, app_uuid, category_uuids, uri_uuids) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/category/link/uri/bulk/`. Link
every URI of the list to every category of the other list. The answer counts the
distinct categories, the distinct URIs and the links made: `categoryCount`,
`uriCount` and `relationshipsCount`. An unknown UUID answers 404, an empty list
400.

### `unlink_graph_app_uri_categories`

```python
client.unlink_graph_app_uri_categories(project_id, app_uuid, category_uuids, uri_uuids) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/category/unlink/uri/bulk/`.
Remove the links between the URIs and the categories, with the same counts. A
URI that is not in the category answers 404.

### `get_graph_app_category_uris`

```python
client.get_graph_app_category_uris(project_id, app_uuid, category_uuid, offset=0, limit=100, filters=None, **params) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/uris/`.
A page of the URIs linked to a category: `{"items", "totalCount", "hasNext"}`
(the contract lists a bare array), with the items of
[`get_graph_app_uris`](#get_graph_app_uris). The filter body and the query
parameters `offset`, `limit` and `order` work the same; `fullPath` and
`findFilter` match a part of the path. An unknown category answers 404.

### `get_graph_app_uris`

```python
client.get_graph_app_uris(project_id, app_uuid, offset=0, limit=100, filters=None, **params) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uris/flat/`. A page of the URIs
of an application: `{"items", "totalCount", "hasNext"}` (the contract lists a
bare array). An item has `uuid`, an integer `id`, `uri` (the last path segment),
`fullPath`, `method`, `status`, `source` (`manually` or the import tool),
`detail`, `contentType`, `postTime`, `relevant`, `userUuid` and the counts
`checklistCount` and `checklistDoneCount`.

- A JSON body is required, `{}` at least: without one Hive answers 415.
- `filters` is Hive's filter body. `findFilter`, `uri`, `fullPath` and `detail`
  are strings, `method`, `status`, `source`, `contentType` and `postTime` are
  lists. An unknown field answers 400 (`Filter field 'nope' not allowed`).
- `filters["checklistState"]` is a string, not in the contract:
  `not_assigned` (no checklist), `all_not_done` (linked checklists, none done),
  `all_done`, `not_all_done`. A list answers 400.
- The order is arbitrary unless `order` is given (`fullPath`, `-fullPath`). URIs that
  share a path (one per method, from an OpenAPI import) need a list of fields:
  `order=['fullPath', 'method']`.
- Query parameter `parentUriUuid` returns a URI of the tree and the URIs below
  it; `uncategorized=True` only the URIs without a category.
- An unknown application or project answers 404.

### `get_graph_app_uri_tree`

```python
client.get_graph_app_uri_tree(project_id, app_uuid, uncategorized_only=False) -> list
```

`GET /project/{projectId}/graph/apps/{appUuid}/uris/tree/`. The URIs of an
application as a tree of path segments: `/v1/invoices/{id}` hangs below
`/v1/invoices`. A node has the fields of a [`get_graph_app_uris`](#get_graph_app_uris)
item plus `children`; `uri` is the segment and `fullPath` the whole path. A
segment that is not a saved URI (`/v1`) has `relevant` false and `source` null.
All URIs are shown by default; with `uncategorized_only=True`
(`showUncategorized`) only those without a category. A branch (`/v1`) is still
listed when all the URIs below it are in a category, with empty `children`. The
order is arbitrary.

### `get_graph_app_uri`

```python
client.get_graph_app_uri(project_id, app_uuid, uri_uuid) -> dict
```

`GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/`. One URI as an
object (the contract lists an array). Besides the fields of a
[`get_graph_app_uris`](#get_graph_app_uris) item (with `userUuid` null): the
counts `requestCount`, `checklistCount`, `issueCount` and `categoryCount`, and
`requests`. A saved request has `uuid`, `order`, the `request` and `response`
texts and the flags `requestCutted` and `responseCutted`. An unknown URI answers
404.

### `update_graph_app_uri`

```python
client.update_graph_app_uri(project_id, app_uuid, uri_uuid, changes) -> dict
```

`PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/`. Edit a URI
and return it as one record (the contract lists an array). `changes` takes
`method`, `status` (the response code), `source`, `detail` and `contentType`;
fields left out keep their values. Saved requests are changed with the
`*_graph_app_uri_request` methods; a new request in a `requests` field of the
body answers 500.

### `delete_graph_app_uris`

```python
client.delete_graph_app_uris(project_id, app_uuid, uri_uuids) -> list
```

`POST /project/{projectId}/graph/apps/{appUuid}/uris/delete/bulk/`. Delete URIs
and return their records. The URIs below a deleted one in the tree go with it.
An unknown UUID answers 404, an empty list 400.

### `create_graph_app_uri_request`

```python
client.create_graph_app_uri_request(project_id, app_uuid, uri_uuid, request, response) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/`. Save
a raw HTTP request and its response under a URI and return the saved request:
`uuid`, `order` (1 for the first), `request`, `response`, `requestCutted` and
`responseCutted`; `id` is a string here. The `method` and `status` of the URI do
not change. An unknown URI answers 404.

### `update_graph_app_uri_request`

```python
client.update_graph_app_uri_request(project_id, app_uuid, uri_uuid, request_uuid, request, response) -> dict
```

`PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/`.
Replace both texts of a saved request and return it, without `order` (the
contract lists the URI record). Both are required: one alone answers 400. An
unknown request answers 404.

### `delete_graph_app_uri_request`

```python
client.delete_graph_app_uri_request(project_id, app_uuid, uri_uuid, request_uuid) -> dict
```

`DELETE /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/`.
Delete a saved request and return it, with `order`. A second call answers 404.

### `get_graph_app_uri_categories`

```python
client.get_graph_app_uri_categories(project_id, app_uuid, uri_uuid) -> list
```

`GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/categories/`. The
categories a URI is linked to, as a flat list; a nested category is listed on its
own. `uriCount` is null here. An unknown URI answers 404.

### `export_graph_app_uris`

```python
client.export_graph_app_uris(project_id, app_uuid, uri_uuids) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uris/export/`. Start the export
of URIs and return `{"taskId"}`. When [`get_project_task`](#get_project_task)
reports `SUCCESS`, [`get_project_task_result`](#get_project_task_result) returns
a ZIP with one file, `uris_data.json`: a record per URI with `fullPath`,
`method`, `status`, `detail`, `contentType`, `source` and the saved `requests`.
Categories and the links to checklists and issues are not part of it. An empty
list answers 400.

### `import_graph_app_uris`

```python
client.import_graph_app_uris(project_id, app_uuid, content) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uris/import/`. Import an archive
of [`export_graph_app_uris`](#export_graph_app_uris) into an application (pass
its bytes) and return `{"taskId"}`. The task has no result. The imported URIs
are new nodes: new `uuid`, `id` and `postTime`, with the `method`, `status`,
`detail`, `contentType`, `source` and saved requests of the archive.

### `import_graph_app_uris_from_tool`

```python
client.import_graph_app_uris_from_tool(project_id, app_uuid, tool, filename, content) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uri/import/`. Import URIs from a
file of another tool and return `{"taskId"}`; the task has no result. `tool` is
`swagger`, `har`, `burp_suite` or `zap_proxy`; another name answers 400. Only
`swagger` was tried: it takes an OpenAPI 3 JSON document and creates one URI per
path and method, with `source` `swagger` and `status` set to the response code of
the documented answer. A Swagger 2.0 document ends in a `FAILED` task.

### `get_graph_app_uri_checklists`

```python
client.get_graph_app_uri_checklists(project_id, app_uuid, uri_uuid) -> list
```

`GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/checklists/`. The
checklist items linked to a URI, one flat record per item (`uuid`, integer `id`,
`name`, `description`, `done`, `order`, ...), with the state of the link in
`connectionDone` and `connectionResolution`. An unknown URI answers 404.

### `link_graph_app_uri_checklists`

```python
client.link_graph_app_uri_checklists(project_id, app_uuid, checklist_uuids, uri_uuids) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uri/link-checklist/bulk/`. Link
every checklist item of the list to every URI of the other list. The answer
counts the distinct items, the distinct URIs and the links made:
`checklistCount`, `uriCount` and `relationshipsCount` (the contract lists an
array). An unknown UUID answers 404, an empty list 400.

### `unlink_graph_app_uri_checklists`

```python
client.unlink_graph_app_uri_checklists(project_id, app_uuid, checklist_uuids, uri_uuids) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uri/unlink-checklist/bulk/`.
Remove the links between the checklist items and the URIs, with the same counts.

### `get_graph_app_uri_issues`

```python
client.get_graph_app_uri_issues(project_id, app_uuid, uri_uuid) -> list
```

`GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/issues/`. The
issues linked to a URI, as short issue records: `uuid`, integer `id`, `name`,
`status`, `postTime`, `editTime`, the scores, `weaknessType` and `syncStatus`.
An unknown URI answers 404.

### `link_graph_app_uri_issues`

```python
client.link_graph_app_uri_issues(project_id, app_uuid, uri_uuid, issue_uuids) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/link-issue/bulk/`.
Link the issues to a URI. The answer counts the distinct issues and the links
made: `issueCount` and `relationshipsCount`. An unknown UUID answers 404, an
empty list 400.

### `unlink_graph_app_uri_issues`

```python
client.unlink_graph_app_uri_issues(project_id, app_uuid, uri_uuid, issue_uuids) -> dict
```

`POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/unlink-issue/bulk/`.
Remove the links between the issues and the URI, with the same counts.

### `create_graph_nodes`

```python
client.create_graph_nodes(project_id, nodes) -> list
```

`POST /project/{projectId}/graph/nodes`.
Create stored graph nodes from a list of Hive records. The fields depend on the node type.
Hive 2026.12.2 no longer accepts an application record (`name`, `appType`, `nodeId`;
400 "not valid under any of the given schemas"): applications are created with
`POST /project/{projectId}/graph/apps/` and the body `{"name": ...}`.

### `update_graph_node`

```python
client.update_graph_node(project_id, node_id, changes) -> dict
```

`PATCH /project/{projectId}/graph/nodes/{nodeId}`.
Edit a node by its integer graph ID. The response and accepted fields depend on the node type.

### `delete_graph_node`

```python
client.delete_graph_node(project_id, node_id) -> dict
```

`DELETE /project/{projectId}/graph/nodes/{nodeId}`.
Delete a node by integer graph ID. Hive marks this route deprecated and still uses it for notes and
other node types.

### `create_graph_relationships`

```python
client.create_graph_relationships(project_id, relationships) -> list
```

`POST /project/{projectId}/graph/relationships`.
Create relationships between existing graph nodes, identified by integer IDs in the request records.

### `delete_graph_relationship`

```python
client.delete_graph_relationship(project_id, node_id, related_node_id) -> dict
```

`DELETE /project/{projectId}/graph/relationships/{nodeId}`.
Remove a relationship between two integer node IDs and return the updated base node.

### `delete_graph_hostnames`

```python
client.delete_graph_hostnames(project_id, hostname_uuids) -> list
```

`DELETE /project/{projectId}/graph/nodes/hostname/`.
Delete the supplied hostname UUIDs and return the IDs reported by Hive.

### `delete_graph_hostname_ip_links`

```python
client.delete_graph_hostname_ip_links(project_id, hostname_uuids, ip_uuids) -> None
```

`DELETE /project/{projectId}/graph/nodes/hostname/relationship/ip/`.
Remove host-to-IP relationships between the supplied hostname and IP UUIDs.

### `delete_graph_ips`

```python
client.delete_graph_ips(project_id, ip_uuids) -> list
```

`DELETE /project/{projectId}/graph/nodes/ip/`.
Delete the supplied IP node UUIDs and return the IDs reported by Hive.

### `delete_graph_ports`

```python
client.delete_graph_ports(project_id, port_uuids) -> list
```

`DELETE /project/{projectId}/graph/nodes/port/`.
Delete the supplied port UUIDs and return the IDs reported by Hive.

### `create_graph_node_tags`

```python
client.create_graph_node_tags(project_id, tags) -> list
```

`POST /project/{projectId}/graph/nodes/tag/`.
Attach tags to existing nodes. Pass `parentNodeUuid` and `tag` in each record.
The body is a list: a single record is a 400 ("is not of type 'array'").

### `delete_graph_tag`

```python
client.delete_graph_tag(project_id, tag_uuid) -> dict
```

`DELETE /project/{projectId}/graph/tag/{tagUuid}/`.
Delete a tag by UUID and remove its graph relationships.

### `attach_checklists_to_graph_search`

```python
client.attach_checklists_to_graph_search(project_id, node_type, search, checklist_uuids) -> dict
```

`POST /project/{projectId}/graph/nodes/bulk/checklist/{nodeType}/search/`.
Start attaching existing checklist items to stored nodes matching a graph search. Returns `taskId`.

### `tag_graph_search_matches`

```python
client.tag_graph_search_matches(project_id, node_type, search, tags) -> dict
```

`POST /project/{projectId}/graph/nodes/bulk/tag/{nodeType}/search/`.
Start tagging stored nodes matching a graph search. Returns `taskId`.

### `delete_graph_search_matches`

```python
client.delete_graph_search_matches(project_id, node_type, search, deletion_type) -> dict
```

`DELETE /project/{projectId}/graph/nodes/bulk/{nodeType}/search/`.
Start deleting stored nodes or their relationships by search. Select `completely` or `relationship`
explicitly.

### `clear_project_graph`

```python
client.clear_project_graph(project_id) -> dict
```

`DELETE /project/{projectId}/graph`.
Delete a project's graph. Hive returns change and progress metadata.

### `import_project_graph`

```python
client.import_project_graph(project_id, filename, content, import_type, options=None) -> dict
```

`POST /project/{projectId}/graph`.
Import a saved inventory file and return `taskId`. Use Hive's wire names for optional multipart fields.

### `import_parsed_project_graph`

```python
client.import_parsed_project_graph(project_id, rows, import_type=None, source_type=None) -> dict
```

`POST /project/{projectId}/graph/api`.
Start importing already parsed inventory records and return `taskId`.
Hive 2026.12.4 accepts a row without `ipv6`. Hive 2026.11.1 required the key even for
IPv4 inventory, so pass `ipv6: null` for a row with no IPv6 address to work on both.

### `import_project_graph_rows`

```python
client.import_project_graph_rows(project_id, payload, source_type=None) -> dict
```

`POST /project/{projectId}/graph/custom`.
Start importing custom inventory rows and return `taskId`. Optional `source_type` labels the data
source.

### `import_project_graph_rows_direct`

```python
client.import_project_graph_rows_direct(project_id, payload) -> dict
```

`POST /project/{projectId}/graph/custom/direct`.
Import inventory rows through Hive's direct route and return import metadata.

### `parse_project_graph_rows`

```python
client.parse_project_graph_rows(project_id, settings) -> list
```

`POST /project/{projectId}/graph/custom/parse`.
Parse inventory text using Hive's `columns`, `rowSep`, `columnSep` and `data` fields.

## Project snapshots

### `get_project_snapshots`

```python
client.get_project_snapshots(project_id) -> list
```

`GET /project/{projectId}/graph/snapshots/` lists saved graph snapshots, with the
snapshot `id` (UUID), `name`, `description`, `timestamp`, `checksum`, `filesize`
and `mimetype`. Hive 2026.12.4 sends `filesize` as a floating-point number in
both the list and the detail (the recorded answers hold `0.0` there: the size
follows the graph ids of the Hive server). A project with no snapshots returns `[]`.

### `get_project_snapshot`

```python
client.get_project_snapshot(project_id, snapshot_id) -> dict
```

`GET /project/{projectId}/graph/snapshots/{snapshotId}/` returns the metadata and
`snapshotData`, a JSON object with `hash` and an `ips` mapping for the saved graph.
The mapping keys combine the IP address and its integer graph ID as `address_id`.
Pass the `id` from [`get_project_snapshots`](#get_project_snapshots). An unknown
snapshot returns HTTP 404.

### `create_project_snapshot`

```python
client.create_project_snapshot(project_id, name='Baseline', description='Initial inventory') -> dict
```

`POST /project/{projectId}/graph/snapshots/` saves the current graph and returns
the new snapshot metadata, including its UUID in `id`.

### `update_project_snapshot`

```python
client.update_project_snapshot(project_id, snapshot_id, {'description': 'Reviewed'}) -> dict
```

`PATCH /project/{projectId}/graph/snapshots/{snapshotId}/` applies a partial
update of `name` or `description` and returns the metadata.

### `delete_project_snapshot`

```python
client.delete_project_snapshot(project_id, snapshot_id) -> dict
```

`DELETE /project/{projectId}/graph/snapshots/{snapshotId}/` deletes the snapshot
and returns its metadata. An unknown snapshot returns HTTP 404.

### `restore_project_snapshot`

```python
client.restore_project_snapshot(project_id, snapshot_id) -> dict
```

`GET /project/{projectId}/graph/snapshots/{snapshotId}/restore/` starts a task
that changes the project's current graph to the saved state. The response has
`taskId`. Check [`get_project_task`](#get_project_task) for completion. Hive can
take a moment to register the task, and can queue a restore for an unknown
snapshot UUID.

### `compare_project_snapshots`

```python
client.compare_project_snapshots(project_id, base_snapshot_id, compared_snapshot_id=None) -> dict
```

`GET /project/{projectId}/graph/snapshots/compare/` accepts `baseSnapshotId` and
optionally `comparedSnapshotId`. When omitted, Hive compares the saved baseline
with the current graph. The result has an overall `compareState` and an `ips`
list with states such as `added`, `deleted` and `unchanged`. Hive returns HTTP 404
for an unknown baseline.

## Checklists

Checklist tree nodes have an integer graph `id` and a `uuid`.
Use the integer ID for item edits, deletion and assignment. Use UUIDs for issue
links and history.

### `get_checklist_templates`

`GET /templates/checklists`. List the available checklist templates.

Returns a list. Each template has `id`, `name`, `description` and a `template` tree.

### `get_checklist_template`

`GET /templates/checklists/{templateId}`. Read a checklist template by UUID.

Returns one template object by UUID.

### `create_checklist_template`

`POST /templates/checklists`. Create a reusable template from a tree of checklist items.

Each node in `template` has `name`, `description` and `children`. Returns the saved template with its UUID.

### `update_checklist_template`

`PATCH /templates/checklists/{templateId}`. Apply partial changes to a checklist template.

Pass the changed keys. Include `template` to replace the tree.

### `delete_checklist_template`

`DELETE /templates/checklists/{templateId}`. Delete a checklist template.

Returns the deleted template.

### `get_checklist_status_templates`

`GET /settings/checklist/statuses/`. List the global checklist status templates.

Returns a list with `name`, `displayName`, `icon`, `color`, `system` and `listOrder`.

### `create_checklist_status_template`

`POST /settings/checklist/statuses/`. Create a global checklist status template.

Pass `displayName`, `icon`, `color` and `listOrder`. Hive assigns `name`, which identifies the status in later calls.

### `update_checklist_status_template`

`PATCH /settings/checklist/status/{name}/`. Apply partial changes to a global checklist status template.

### `delete_checklist_status_template`

`DELETE /settings/checklist/status/{name}/`. Delete a global checklist status template.

### `get_project_checklist_statuses`

`GET /project/{projectId}/checklist/statuses/`. List a project's checklist statuses.

Each status has the same fields as a global status template.

### `create_project_checklist_status`

`POST /project/{projectId}/checklist/statuses/`. Create a checklist status on a project.

Pass the same fields as for a global status template. Hive assigns `name`.

### `update_project_checklist_status`

`PATCH /project/{projectId}/checklist/status/{name}/`. Apply partial changes to a project's checklist status.

### `delete_project_checklist_status`

`DELETE /project/{projectId}/checklist/status/{name}/`. Delete a checklist status from a project.

### `get_project_checklist_status_statistics`

`GET /project/{projectId}/checklist/statuses/statistics/`. Read checklist status counts for a project.

Adds `count` and `total` to the project status entries.

### `get_checklist_history`

`GET /project/{projectId}/checklists/{checklistId}/history/`. Read a page of history for a checklist item UUID.

Takes the item UUID and returns a page with `items`, `totalCount` and `hasNext`.

### `get_project_checklist`

`GET /project/{projectId}/graph/checklist`. Read the project checklist tree.

The default is a list of root items with `children`. `objView=True` requests the object-oriented view returned by Hive.

### `get_checklist_dashboard`

`GET /project/{projectId}/graph/checklist/dashboard/`. Read daily checklist statistics for a project.

Use `endDate` and `dayNumber` to select the reporting period.

### `create_checklist_items`

`POST /project/{projectId}/graph/checklist/items`. Create checklist items, including any nested children.

Each item must contain `name`, `description`, `order` and `children`. The returned items have both an integer `id` and a `uuid`.

### `update_checklist_items`

`PATCH /project/{projectId}/graph/checklist/items`. Apply partial changes to multiple checklist items by graph ID.

Include the integer `id` in every change object. Returns a list of affected items.

### `update_checklist_item`

`PATCH /project/{projectId}/graph/checklist/items/{itemId}`. Apply partial changes to one checklist item by graph ID.

Uses the integer `id`. For example, pass `{'status': 'done', 'done': 'done'}` to complete an item.

### `delete_checklist_item`

`DELETE /project/{projectId}/graph/checklist/items/{itemId}`. Delete one checklist item by graph ID.

Uses the integer `id` and returns the deleted item.

### `delete_checklist_items`

`POST /project/{projectId}/graph/checklist/delete_items/`. Delete multiple checklist items by graph ID.

Takes a list of integer graph IDs and returns the deleted items.

### `assign_checklist_items`

`PUT /project/{projectId}/graph/checklist/set_assignee/`. Assign the specified checklist items to a user.

Takes integer checklist IDs and a user UUID. Returns the updated items.

### `unassign_checklist_items`

`PUT /project/{projectId}/graph/checklist/unset_assignee/`. Clear the assignee of the specified checklist items.

Takes integer checklist IDs and returns the updated items.
### `link_checklist_nodes`

```python
client.link_checklist_nodes(project_id, item_uuids, node_uuids) -> None
```

`POST /project/{projectId}/graph/checklist/connections/`. Links the supplied checklist item UUIDs and
graph node UUIDs. Hive 2026.12.4 returns an empty response.


### `update_checklist_node_link`

```python
client.update_checklist_node_link(project_id, item_uuid, node_uuid, done, resolution=None) -> dict
```

`PATCH /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}`. Sets the link state
(`done`, `not_done` or `inapplicable`) and the optional resolution. Pass two UUIDs. Hive returns the
updated checklist item.


### `unlink_checklist_node`

```python
client.unlink_checklist_node(project_id, item_uuid, node_uuid) -> dict
```

`DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}`. Removes the link
identified by the item and node UUIDs. Hive returns the checklist item.


### `link_checklist_issues`

`POST /project/{projectId}/graph/checklist/connections/issues/`. Link checklist items to existing issues using their UUIDs.

Both input lists contain UUIDs. Check the `connectedIssues` fields in `get_project_checklist()` after linking.

### `unlink_checklist_issue`

`DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/issues/{nodeId}`. Remove a checklist item’s link to an issue.

Takes a checklist UUID and an issue UUID. Returns the affected checklist item.

Checklist file import and export are part of artifact exchange. Generic graph
links fall under the graph work. The checklist issue link methods use the
dedicated issue endpoints.

## Components

Each component definition has its own UUID and defines the field names, types
and display order for its catalog of saved values. Saved values have their own
UUID and hold a `fieldsValue` object keyed by field name.

### `get_component_settings`

`GET /settings/components/`. Returns a list of definitions with `id`, `name`,
`technicalName`, `description`, `fieldsSettings`, `order` and `hasNesting`.

### `create_component_settings`

`POST /settings/components/`. Pass the definition using Hive keys. For example,
`fieldsSettings` can contain
`{"name": "count", "displayName": "Count", "type": "INTEGER"}` and `order` can
contain `"count"`. Returns the saved definition and its UUID.

### `update_component_settings`

`PATCH /settings/components/{componentSettingsId}/`. Include the complete
`fieldsSettings` and `order` even for a description edit. Hive clears those
fields when omitted. Returns the updated definition.

### `delete_component_settings`

`DELETE /settings/components/{componentSettingsId}/`. Deletes the definition
and returns the deleted object. Hive requires its catalog of saved values to
be empty before deleting the definition.

### `upload_component_file`

`POST /settings/components/{componentSettingsId}/file/` uploads the bytes as a
multipart `file`. Use the metadata's `id` for subsequent operations.

### `get_component_file`

`GET /settings/components/{componentSettingsId}/file/{fileId}/` returns bytes.
An unknown file returns HTTP 404. Hive can return HTTP 425 while storage catches up.

### `link_component_file_to_value`

`PATCH /settings/components/{componentSettingsId}/file/{fileId}/` sends the value
UUID in `componentSettingsValueId` and returns the updated file metadata.
Deleting the linked value also removes its files.

### `get_component_values`

`GET /settings/components/{componentSettingsId}/values/`. Returns the list
of values for the requested definition. Use the definition UUID to select the
catalog. Hive exposes no search or pagination parameters on this endpoint.

### `create_component_value`

`POST /settings/components/{componentSettingsId}/values/`. Pass `name` and a
`fieldsValue` map, such as `{"count": 12, "enabled": true}`. Hive validates
the field types against the definition. Returns the saved value with its UUID.

### `update_component_value`

`PATCH /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/`.
Pass the changed name or a `fieldsValue` map. Returns the updated value.

### `delete_component_value`

`DELETE /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/`.
Deletes the value and returns the deleted object.

### `delete_project_component_value`

`DELETE /project/{projectId}/components/{projectComponentValueId}/`. Pass
the UUID of the value attached to the project. This identifier refers to
the project value. `delete_component_value()` operates on the definition's catalog.

Component import, export and asynchronous task results are described below.

## Reports and artifact exchange

Downloads return bytes, including files served with a JSON media type. For calls
that return a `taskId`, check the task status before requesting its result.

### `get_report_templates`

`GET /templates/report` returns the available template filenames as a list of strings.

### `get_report_template`

`GET /templates/report/{templateName}` downloads the DOC or DOCX by its filename
from the template list. An unknown filename is a 404.

### `upload_report_template`

`POST /templates/report` uploads DOC or DOCX bytes. Pass the file's `filename`
and `content`. Requires administrator access. Hive returns 204 on success.

### `delete_report_template`

`DELETE /templates/report/{templateName}` deletes the report template by filename.
Hive returns 204 on success.

### `export_project_template`

`GET /project/templates/{projectTemplateID}/export/` returns a ZIP containing the
project template, including its wiki pages, checklist tree and field definitions.

### `import_project_template`

`POST /project/templates/import/` takes a ZIP filename and bytes. Returns the
imported template. Hive can return 461 when the edition's template limit is reached.

### `export_issue_template_pack`

`POST /templates/issues/packs/export/` creates a ZIP from selected templates.
Pass `pack` as a dict with `name`, a `templates` list of `{"id", "packId"}` entries
and optional pack fields like `id`, `version` and `description`.

### `import_issue_template_pack`

`POST /templates/issues/packs/import/` takes ZIP bytes and returns the upload
summary with `isUpdated` and `numberUploaded`.

### `get_issues_csv_metadata`

`GET /issues/export/csv/meta/` returns `supportedEncodings` and `dialectsSettings`.
Use them to choose CSV options.

### `export_issues_csv`

`POST /project/{projectId}/issues/export/csv/` returns the CSV as bytes.
Pass `options` as a dict with Hive keys such as `issues` (UUID strings),
`dialect`, `delimiter` and `encoding`.

### `export_issues`

`POST /project/{projectId}/graph/issues/export_items/` starts a ZIP export of
issues selected by UUID and returns `{"taskId": ...}`. Download the ZIP with
`get_project_task_result()` once available.

### `import_issues`

`POST /project/{projectId}/graph/issues/import_items/` uploads an issue ZIP into
the selected project. Pass a filename and bytes. Optional `preserve_statuses`
and `skip_duplicate_issues` control whether to retain statuses and skip names
already present. Returns `{"taskId": ...}`.
Hive can accept the upload and fail the task if the project already contains
issues and its issue schema differs from the archive's.

### `export_checklist_items`

`POST /project/{projectId}/graph/checklist/export_items/` returns a ZIP with
the selected checklist items. Pass their UUIDs.

### `import_checklist_items`

`POST /project/{projectId}/graph/checklist/import_items/` takes ZIP bytes.
Hive 2026.12.4 returns `{"taskId": ...}`.

### `get_project_task_result`

`GET /project/{projectId}/tasks/{taskId}/result/` returns the available result
as bytes. An unknown task or missing result is a 404.

### `export_component_settings`

`POST /settings/components/export_items/` takes component definition UUIDs and
returns a JSON file as bytes.

### `import_component_settings`

`POST /settings/components/import_items/` takes a JSON filename and bytes,
and returns a list of imported component definitions.

### `export_component_values`

`POST /settings/components/{componentSettingsId}/export_value/` requests a
ZIP containing the component definition and its values. Returns `{"taskId": ...}`.

### `import_component_values`

`POST /settings/components/{componentSettingsId}/import_value/` takes a ZIP
filename and bytes for the target definition. Returns `{"taskId": ...}`.

### `get_component_task`

`GET /settings/components/{componentSettingsId}/task/{taskId}/` returns the
current state and task metadata. A completed export can include its result filename.

### `get_component_task_result`

`GET /settings/components/{componentSettingsId}/task/{taskId}/result/`
downloads the available result as bytes. A missing task or result is a 404.

## Server metadata

The recorded Community Edition stand returns HTTP 461 for LDAP configuration,
OIDC creation and MFA enrollment. License upload and deletion use synthetic
replay tests alongside OpenAPI request validation.

### `ping`

```python
client.ping() -> str
```

`GET /ping` returns `pong` on Hive 2026.12.4.

### `get_server_health`

```python
client.get_server_health() -> dict
```

`GET /health/` returns server readiness flags and task counts. When a service is
unavailable, Hive can return HTTP 503 with health details in the error body.

### `get_service_info`

```python
client.get_service_info() -> dict
```

`GET /service/info/` returns the available authentication methods in
`authenticationMethods`, for example `['PLAIN']`.

### `get_user_roles`

```python
client.get_user_roles() -> list
```

`GET /service/user_roles/` lists built-in user roles with their `name`,
`displayName` and `permissions`.

### `get_transport_protocols`

```python
client.get_transport_protocols() -> list
```

`GET /transport-protocols/` lists the transport protocol names recognized by the server.

### `get_system_settings`

```python
client.get_system_settings() -> dict
```

`GET /settings/system/` returns `mfaRequired`, `maintenanceMode` and `maintenanceText`.

### `get_license_info`

```python
client.get_license_info() -> dict
```

`GET /license/` returns the installed license's edition, validity and plan limits.

### `get_license_counters`

```python
client.get_license_counters() -> dict
```

`GET /license/counter/` returns usage and limits for licensed resources, including
projects, users and templates, plus counters scoped to individual projects.

### `calculate_cvss`

```python
client.calculate_cvss(vector) -> dict
```

`POST /cvss` sends the supplied CVSS vector as `vector` in JSON. Hive returns
`cvssScore` and `totalScore`. An unsupported vector raises `HiveRestError`.

### `upload_license`

```python
client.upload_license(filename, content) -> None
```

`POST /license/`.
Upload a license file using Hive's multipart license field.

### `delete_license`

```python
client.delete_license() -> None
```

`DELETE /license/`.
Remove the installed license. Hive documents this operation as irreversible.

### `get_expired_license_counters`

```python
client.get_expired_license_counters() -> dict
```

`GET /license/counter/expired/`.
Read counters through Hive's expired-license route.

### `get_ldap_settings`

```python
client.get_ldap_settings() -> dict
```

`GET /service/ldap/`.
Read the current LDAP authentication settings.

### `create_ldap_settings`

```python
client.create_ldap_settings(config) -> dict
```

`POST /service/ldap/`.
Configure LDAP authentication using Hive's settings object.

### `update_ldap_settings`

```python
client.update_ldap_settings(config) -> dict
```

`PATCH /service/ldap/`.
Update LDAP settings. Include the required connection and bind fields.

### `delete_ldap_settings`

```python
client.delete_ldap_settings() -> None
```

`DELETE /service/ldap/`.
Remove the LDAP authentication configuration.

### `test_ldap_connection`

```python
client.test_ldap_connection(config) -> dict
```

`POST /service/ldap/test/`.
Ask Hive to test a supplied LDAP configuration.

### `get_oidc_configs`

```python
client.get_oidc_configs() -> list
```

`GET /service/oidc/`.
List the OpenID Connect configurations.

### `create_oidc_config`

```python
client.create_oidc_config(config) -> dict
```

`POST /service/oidc/`.
Create an OpenID Connect configuration and return it. Hive 2026.12.4 validates the
body first and requires `provider`, `url`, `realm`, `scope`, `clientID`,
`clientName`, `clientSecret`, `loginAttribute`, `emailAttribute`,
`firstNameAttribute`, `lastNameAttribute`, `groupsAttribute` and `mappedGroups`
(roles to group names): a missing one is a 400 naming the first of them (Hive
2026.11.1 required none of them). [`get_oidc_defaults`](#get_oidc_defaults) gives the
usual attribute names and URLs. On the Community Edition a valid configuration is
not saved: the answer is an empty HTTP 461.

### `get_oidc_config`

```python
client.get_oidc_config(config_id) -> dict
```

`GET /service/oidc/{configID}/`.
Read one OpenID Connect configuration by UUID.

### `update_oidc_config`

```python
client.update_oidc_config(config_id, config) -> dict
```

`PATCH /service/oidc/{configID}/`.
Update an OpenID Connect configuration by UUID.

### `delete_oidc_config`

```python
client.delete_oidc_config(config_id) -> None
```

`DELETE /service/oidc/{configID}/`.
Remove an OpenID Connect configuration by UUID.

### `get_oidc_defaults`

```python
client.get_oidc_defaults(provider, url=None, realm=None) -> dict
```

`GET /service/oidc/{provider}/defaults/`.
Read attribute and URL defaults for an OpenID Connect provider.

### `test_oidc_connection`

```python
client.test_oidc_connection(provider, config) -> dict
```

`POST /service/oidc/{provider}/test_connect/`.
Ask Hive to check reachability of the supplied OpenID Connect provider URLs.

### `update_system_settings`

```python
client.update_system_settings(settings) -> dict
```

`PATCH /settings/system/`.
Update Hive's system-wide settings and return the resulting object.

### `enroll_user_mfa`

```python
client.enroll_user_mfa(user_id) -> dict
```

`POST /user/{userId}/mfa/`.
Start MFA enrollment for a user and return the authenticator URI and secret.
On a later login, `connect()` raises `MfaRequiredError` if Hive requests an MFA code.

### `confirm_user_mfa`

```python
client.confirm_user_mfa(user_id, mfa_token) -> None
```

`POST /user/{userId}/mfa/confirm/`.
Confirm MFA enrollment using a code supplied by the authenticator.

### `remove_user_mfa`

```python
client.remove_user_mfa(user_id) -> None
```

`DELETE /user/{userId}/mfa/`.
Remove MFA enrollment for the user identified by UUID.

## Client properties

### `state`

Read-only connection state: `ClientState.NOT_CONNECTED`, `CONNECTED` or
`DISCONNECTED` (a `str` enum: `"connected"`, ...).

### `server`

The server address from the constructor or `connect` (settable).

### `api_url`

The API URL the requests go to, built from `server` by `connect` unless set
(settable, for a Hive whose API is not at `/api`).

### `username`

The login from the constructor or `connect` (settable). The password is not readable.

### `cert`

Client certificate for TLS client authentication: a path, or `(cert, key)` paths
(settable; `connect(cert=...)` sets it too). It is sent with `verify=False` as well:
`verify` only turns off the check of Hive's certificate.

## Not wrapped on purpose

These Hive operations have no method, and none is planned: they repeat what a
wrapped operation returns, or only serve Hive's own web UI. They are not counted in
the [API coverage](../api_coverage_info/COVERAGE.md) either (the list is
`NOT_COUNTED` in `hivecontract/sections.py`).

| Hive operation | Why | Use instead |
|---|---|---|
| `GET /session` | the same answer as `GET /user/me/` | [`get_me`](#get_me) |
| `GET /groups/list/` | the groups of the tree as a flat list | [`get_groups`](#get_groups) (flatten the tree, see there) |
| `GET /groups/editable/` | the groups the user may edit | [`get_groups`](#get_groups): `permissionType` `OWNER`/`EDIT` (admins: all) |
| `GET /project/schema/accessible/fields/` | the same fields as `GET /project/schema/fields/`, values as `possibleValues` | [`get_project_fields`](#get_project_fields) |
| `GET /project/editable/` | the projects the user may edit | [`get_projects`](#get_projects): `projectPermission` `ADMIN`/`OWNER`/`EDIT` |
| `GET /project/{projectId}/graph/issues/sources/` | the number of the project's issues per `issueSourceType` | [`get_issues`](#get_issues) with `limit=-1`, count `issueSourceType` |
| `GET /project/{projectId}/issues_filter` | the values the web UI offers in the project's issue filter | [`get_issues`](#get_issues) (the values are in the issues) |
| `GET /issues_filter/` | the fields the web UI offers in the filter of all issues: the additional fields of all schemas and `project` | [`get_issue_fields`](#get_issue_fields), [`get_issue_schemas`](#get_issue_schemas) |
| `GET /issues_schema/` | all issue schemas merged into one, with a `project` field, for the web UI's list of all issues | [`get_issue_schemas`](#get_issue_schemas) |
| `GET /info/issues/score_methods`, `GET /info/issues/scores` | fixed lists: the score methods (`SIMPLE`, `CVSS`) and the names of scores 1–3 (`low`, `medium`, `high`) | `scoreMethod` of [`get_issue_schema`](#get_issue_schema) |
| `POST /project/data/{fieldName}/filter/` | input autocomplete of the web UI | [`get_projects`](#get_projects) with a `data` filter |
| `POST /project/inner_field/{fieldName}/filter/` | input autocomplete of the web UI | [`get_projects`](#get_projects) with a `projectName`/`projectDescription` filter |
| `GET /project/suggested/hints/` | input autocomplete of the web UI | [`get_projects`](#get_projects) (values are in `data`) |
| `GET /issues_filter/{technicalFieldName}/allowed_values/` | input autocomplete of the web UI | — |
| `GET /project/{projectId}/graph/search/quick` | input autocomplete of the web UI | — |
| `GET`, `PUT /project/schema/user/settings/` | the user's field order in the web UI | — |
| `GET`, `PUT /user/settings/project/` | the user's field order in the web UI | — |
| `POST /ai/help/` | the web UI editor's AI text assistant | — |
| `GET /oidc/{provider}/redirect/`, `GET /oidc/{provider}/callback/` | browser-only OIDC login | — |
| `POST /convey/message/`, `POST /convey/report/` | internal Hive-to-Hive transport | — |
| `POST`, `DELETE /project/{projectId}/connections`, `GET /project/{projectId}/connections/status/`, `GET /service/hawser_statuses/{hawserID}/` | Hive-to-Hive sync (Hawser): the connection of a project to another Hive and its state | — |
| `GET`, `POST`, `PATCH`, `DELETE /project/{projectId}/status-mapping/` | Hive-to-Hive sync: how issue statuses map between the two Hives (Frigate and Brig) | — |
| `POST /project/{projectId}/graph/issues/{issueId}/send`, `POST /project/{projectId}/graph/checklist/send` | Hive-to-Hive sync: sends an issue or the checklist to the other Hive | — |
| `GET`, `POST /project/{projectId}/graph/issues/{issueId}/messages`, `DELETE /project/{projectId}/graph/issues/{issueId}/messages/{messageId}/` | Hive-to-Hive sync: the chat on an issue between the two Hives; without a connection `POST` is a 500 ("ConveyError, Connection does not exist on the project") | — |
| `GET`, `POST /application_connects/`, `PATCH`, `DELETE /application_connects/{applicationConnectID}/`, `GET`, `POST /application_connects/{applicationConnectID}/projects/` | Hive-to-Hive: application connects (a `PRIMARY` or `SECONDARY` Hive) and the projects made through them | — |
| `GET /application_connects/{applicationConnectID}/resources/groups/`, `GET /application_connects/{applicationConnectID}/resources/statuses/`, `GET /application_connects/{applicationConnectID}/resources/users/` | Hive-to-Hive: groups, issue statuses and users of the other Hive | — |
| `PATCH /project/{projectId}` | deprecated in the spec | [`update_project`](#update_project) |
| `GET /project/{projectId}/graph/apps/{appUuid}/uris/filters/` | possible values of the URI table's filters, for the web UI | [`get_graph_app_uris`](#get_graph_app_uris): the `method`, `status`, `source`, `contentType` and `detail` of its items (`checklistState` has four fixed values, see there) |
| `GET /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/uris/filters/` | the same values as the operation above: Hive ignores the category | [`get_graph_app_uris`](#get_graph_app_uris) |
| `GET /project/{projectId}/graph/apps/{appUuid}/uris/info/` | the counts of `POST .../uris/flat/` | [`get_graph_app_uris`](#get_graph_app_uris): `totalCount`, with and without `uncategorized=True` |
| `POST /project/{projectId}/graph/apps/{appUuid}/uri/linked-checklists/` | the checklists of several URIs in one list, with repeats and without the URI | [`get_graph_app_uri_checklists`](#get_graph_app_uri_checklists) per URI |
| `POST /project/{projectId}/graph/apps/{appUuid}/uris/categories/` | the categories of several URIs merged | [`get_graph_app_uri_categories`](#get_graph_app_uri_categories) per URI |
| `GET /project/{projectId}/graph`, `POST /project/{projectId}/graph/search` | deprecated in the spec | — |
| `PUT /user/{userId}/admin-status` | deprecated in the spec; `{"isAdmin": true}` / `false` sets the role `ADMIN` / `EDITOR` | [`update_user`](#update_user) with `{"role": "ADMIN"}` |
