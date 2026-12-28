# Compatibility

Which Hexway Hive version each release of `hexway-hive-api` was checked against,
where two Hive versions answer differently, and whether upgrading Hive needs a
new version of the library.

The check is the test suite: every request the library sends is validated
against the API contract of that Hive version, and the answers are recorded from
a local stand of it ([testing](testing.md)).

| Library | Hive | Contract and recorded answers |
|---|---|---|
| 1.1.0 | 2026.12.4 (released on 2026.12.3) | `contracts/hive-2026.12.4/`, `tests/fixtures/hive-2026.12.4/`; the directories of 2026.12.3 are kept |
| 0.4.0 – 1.0.0 | 2026.11.1 | `contracts/hive-2026.11.1/`, `tests/fixtures/hive-2026.11.1/` |
| up to 0.3.1 | not recorded | there was no contract and no recorded answers yet |

Other Hive versions are not checked. The library sends requests and returns
Hive's answers as they are, so a difference shows as an error status from Hive or
as a changed shape, not as an error of the library.

## Upgrading Hive

Whether upgrading Hive also needs a new `hexway-hive-api`. Every call of the library
is made on both Hive versions and the answers are compared: "no regression" means
that every call works as before.

| Hive upgrade | Did Hive's REST API change? | Regression for the library | Is an update of `hexway-hive-api` needed? |
|---|---|---|---|
| 2026.12.3 → 2026.12.4 | No. The API spec is the same (one SHA-256) and so is the hive-engine image; only the web interface was rebuilt (hive-deck 0.98.0 → 0.99.0) | No regression: all 272 calls answer exactly as on 2026.12.3 | No. Nothing breaks |
| 2026.12.2 → 2026.12.3 | No. The API spec is the same (one SHA-256); of all recorded answers only one error text differs, in the order of its list ([below](#differences-that-show-through-the-library)) | No regression: all 272 calls answer as on 2026.12.2 | No. Nothing breaks, 1.0.0 and 1.1.0 work as before |
| 2026.11.1 → 2026.12.2 | Yes. 32 new operations for the applications of a project, and 7 calls answer differently ([below](#differences-that-show-through-the-library)) | No regression, except two requests that Hive now rejects with 400: `create_graph_nodes` with an application record and `create_oidc_config` without its 13 required fields | Only to work with applications: 1.1.0 adds 27 methods for them, starting with `create_graph_app`. The other methods work with 1.0.0 too |

## Methods by Hive version

- The 27 application methods added in 1.1.0, from `create_graph_app` to
  `unlink_graph_app_uri_issues` in [methods](methods.md), need Hive 2026.12.2 or
  newer: Hive 2026.11.1 does not have their endpoints.
- To create an application on Hive 2026.11.1, pass an application record
  (`name`, `appType`, `nodeId`) to `create_graph_nodes`. Hive 2026.12.2 answers
  400 to that record and has `create_graph_app` instead.
- The other methods work on all three versions.

## Differences that show through the library

Hive 2026.12.3 has the same API as 2026.12.2: the spec of hive-engine 0.99.0 is the
one of 0.98.0, byte for byte. Its recorded answers differ in one place only: the 400
for an unknown field `type` in a template of a pack
([`create_pack_issue_template`](methods.md#create_pack_issue_template)) lists the
allowed types in another order (`TEXT, TEXT_MD, INTEGER, FLOAT, CVSS_BASE_VECTOR, ...`).
Hive 2026.12.4 answers exactly as 2026.12.3 to every call.

| Call | Hive 2026.11.1 | Hive 2026.12.2 |
|---|---|---|
| `get_graph_apps` | redirects the path without the trailing slash to the one with it | the other way round |
| `create_issues` with an issue that has no `name` | 400 | 500 |
| `get_issue_history` of a change to custom fields only | the entry has an empty `fieldsChanges` | the entry holds the change |
| `delete_user` of the only `OWNER` of a project that has other members | 403 "Impossible delete user" | the user is deleted |
| `remove_group_user` of the only `OWNER` of a group | 500 | 403 `NotAllowedError` |
| `import_parsed_project_graph` with a row that has no `ipv6` | error | accepted |
| `create_oidc_config` | no field required | 13 fields required, a missing one is a 400 |
