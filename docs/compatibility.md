# Compatibility

Which Hexway Hive version each release of `hexway-hive-api` was checked against,
and where two Hive versions answer differently.

The check is the test suite: every request the library sends is validated
against the API contract of that Hive version, and the answers are recorded from
a local stand of it ([testing](testing.md)).

| Library | Hive | Contract and recorded answers |
|---|---|---|
| 1.1.0 | 2026.12.2 | `contracts/hive-2026.12.2/`, `tests/fixtures/hive-2026.12.2/` |
| 0.4.0 – 1.0.0 | 2026.11.1 | `contracts/hive-2026.11.1/`, `tests/fixtures/hive-2026.11.1/` |
| up to 0.3.1 | not recorded | there was no contract and no recorded answers yet |

Other Hive versions are not checked. The library sends requests and returns
Hive's answers as they are, so a difference shows as an error status from Hive or
as a changed shape, not as an error of the library.

## Methods by Hive version

- The 27 application methods added in 1.1.0, from `create_graph_app` to
  `unlink_graph_app_uri_issues` in [methods](methods.md), need Hive 2026.12.2 or
  newer: Hive 2026.11.1 does not have their endpoints.
- To create an application on Hive 2026.11.1, pass an application record
  (`name`, `appType`, `nodeId`) to `create_graph_nodes`. Hive 2026.12.2 answers
  400 to that record and has `create_graph_app` instead.
- The other methods work on both versions.

## Differences that show through the library

| Call | Hive 2026.11.1 | Hive 2026.12.2 |
|---|---|---|
| `get_graph_apps` | redirects the path without the trailing slash to the one with it | the other way round |
| `create_issues` with an issue that has no `name` | 400 | 500 |
| `get_issue_history` of a change to custom fields only | the entry has an empty `fieldsChanges` | the entry holds the change |
| `delete_user` of the only `OWNER` of a project that has other members | 403 "Impossible delete user" | the user is deleted |
| `remove_group_user` of the only `OWNER` of a group | 500 | 403 `NotAllowedError` |
| `import_parsed_project_graph` with a row that has no `ipv6` | error | accepted |
| `create_oidc_config` | no field required | 13 fields required, a missing one is a 400 |
