# Client methods

`AsyncRestClient` (async, `aiohttp`) is the implementation; `RestClient` is the same
class made blocking with [synchronicity](https://github.com/modal-labs/synchronicity).
They have exactly the same methods with the same arguments and return the same
values; in the async client the methods are coroutines (`await client.get_project(...)`).
A `RestClient` runs its requests on an event loop in a background thread and blocks
until each answer is there; each client has its own HTTP session.

Return values are Hive's JSON as Python `dict`/`list` (or `bytes` for files).
The shapes below are what Hive 2026.11.1 returns; real recorded answers are in
[`tests/fixtures/hive-2026.11.1/calls/`](../tests/fixtures/hive-2026.11.1/calls/).
What the library does not wrap yet: [API coverage](../api_coverage_info/COVERAGE.md).

| Method | Hive operation | Sync | Async |
|---|---|:-:|:-:|
| [`connect`](#connect) | `POST /session` | ✅ | ✅ |
| [`disconnect`](#disconnect) | `DELETE /session` | ✅ | ✅ |
| [`connection`](#connection) | `connect` + `disconnect` | ✅ | ✅ |
| [`get_projects`](#get_projects) | `POST /project/filter/` | ✅ | ✅ |
| [`get_project`](#get_project) | `GET /project/{projectId}` | ✅ | ✅ |
| [`get_editable_projects`](#get_editable_projects) | `GET /project/editable/` | ✅ | ✅ |
| [`update_project`](#update_project) | `GET` + `PUT /project/{projectId}` | ✅ | ✅ |
| [`archive_project`](#archive_project) | `PUT /project/{projectId}/archive` | ✅ | ✅ |
| [`activate_project`](#activate_project) | `PUT /project/{projectId}/archive` | ✅ | ✅ |
| [`get_issues`](#get_issues) | `POST /project/{projectId}/graph/issue_list` | ✅ | ✅ |
| [`update_issue`](#update_issue) | `PATCH /project/{projectId}/graph/issues/{issueId}` | ✅ | ✅ |
| [`get_file`](#get_file) | `GET /project/{projectId}/graph/file/{fileId}` | ✅ | ✅ |
| [`get_users`](#get_users) | `GET /user/` | ✅ | ✅ |
| [`get_statuses`](#get_statuses) | `GET /settings/issues/statuses/` | ✅ | ✅ |
| [`get_project_pages_metadata`](#get_project_pages_metadata) | `GET /project/{projectId}/description` | ✅ | ✅ |
| [`get_project_page_metadata`](#get_project_page_metadata) | `GET /project/{projectId}/graph/nodes/{nodeId}` | ✅ | ✅ |
| [`make_api_url_from`](#make_api_url_from) | — | ✅ | ✅ |
| [`proxies`](#proxies) | — | ✅ | ✅ |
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
client.connect(*, server=None, api_url=None, username=None, password=None, **other) -> None
```

Logs in with `POST /session` (`{"userLogin", "userPassword"}`) and keeps the
`BSESSIONID` cookie for the following requests. Arguments not given here are taken
from the constructor (`RestClient(server=..., username=..., password=...)`).

- `server`: `http(s)://host[:port][/path]`; the API URL becomes
  `scheme://host:port[/path]/api` (port 443/80 by default). `api_url` sets the API URL
  directly instead.
- `username`: a login without `@` gets `@ro.ot` appended (Hive's default root login
  is `root@ro.ot`).
- `other`: passed to the HTTP session, e.g. `verify=False`, `cert=...` (async),
  `user_agent="..."`.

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

### `get_editable_projects`

```python
client.get_editable_projects(search=None) -> list
```

`GET /project/editable/`: the projects the user may edit (archived ones included),
as a short list for pickers: `[{"projectId", "projectName", "projectPath"}, ...]`,
where `projectPath` is the group path, e.g. `["default", "Red Team"]`. `search` keeps
the projects whose name contains the text (case-insensitive); no match gives `[]`.

### `update_project`

```python
client.update_project(project_id, fields: dict) -> dict
```

Changes some fields of a project and leaves the rest as they are. Hive's
`PUT /project/{projectId}` replaces the whole project, so the method reads it first
(`GET`), merges `fields` in and writes everything back as a multipart form.

`fields` may use the model names or Hive's names:

| Model name | Hive name |
|---|---|
| `name` | `projectName` |
| `description` | `projectDescription` |
| `start_date` | `projectStartDate` |
| `end_date` | `projectEndDate` |
| `group_id` | `projectGroupId` (moves the project to another group) |
| `data` | `data` |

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

## Issues

### `get_issues`

```python
client.get_issues(project_id, offset=0, limit=100) -> dict
```

`POST /project/{projectId}/graph/issue_list?offset=&limit=` with an empty filter.
Returns a page: `{"items": [issue, ...], "totalCount", "offset", "hasNext"}`.

Issue fields: `uuid` (use it with `update_issue`), `id` (graph node id, integer),
`name`, `status` (a status `name` from [`get_statuses`](#get_statuses)),
`criticalityScore` and `probabilityScore` (0..4), `totalScore`, `cvssScore`,
`cvssVector`, `weaknessType`, `assets` (`ip`, `hostname`, `port`, `protocol`, `path`),
`files` (attached files: `uuid`, `filename`, `caption`, `mimetype`, `filesize`),
`ips`, `hostnames`, `requests`, `additionalFields` (`generalDescription`,
`technicalDescription`, `reproduceDescription`, `risksDescription`,
`recommendations`), `postTime`, `editTime`, `creatorUuid`, `issueSourceType`.

`hexway_hive_api.Issue(**item)` turns an item into a model.

```python
page = client.get_issues(project_id, limit=500)
critical = [i for i in page["items"] if i["criticalityScore"] >= 3]
```

### `update_issue`

```python
client.update_issue(project_id, issue_id, fields: dict) -> dict
```

`PATCH /project/{projectId}/graph/issues/{issueId}` with `fields` as JSON; `issue_id`
is the issue's `uuid`. Hive accepts: `name`, `criticalityScore`, `probabilityScore`
(0..4), `weaknessType`, `assets`, `ips`, `hostnames`, `generalDescription`,
`technicalDescription`, `reproduceDescription`, `risksDescription`,
`recommendations`. Returns the updated issue.

```python
client.update_issue(project_id, issue["uuid"], {"name": "SQL injection (confirmed)", "criticalityScore": 3})
```

### `get_file`

```python
client.get_file(project_id, file_id) -> bytes
```

Downloads a file attached to a project node. `file_id` is the file's `uuid`, e.g.
from an issue's `files`. The content is returned as is, never parsed, also for
JSON files.

```python
for f in issue["files"]:
    Path(f["filename"]).write_bytes(client.get_file(project_id, f["uuid"]))
```

## Users and settings

### `get_users`

```python
client.get_users() -> list
```

`GET /user/`. Each user: `userId`, `userLogin`, `userEmail`, `userName`, `role`,
`userIsAdmin`, `userType` (`LOCAL`, ...), `userIsConfirmed`, `mfaConfirmed`,
`lastLoginDate`, `permissions`.

### `get_statuses`

```python
client.get_statuses() -> list
```

`GET /settings/issues/statuses/`. Each status: `name` (the code issues use, e.g.
`draft`, `verified`, `ready`, `retest_required`, `fix_confirmed`, `fix_unconfirmed`),
`displayName`, `color`, `icon`, `listOrder`, `system`, `author`, `syncing`.

## Wiki and graph nodes

### `get_project_pages_metadata`

```python
client.get_project_pages_metadata(project_id) -> list
```

`GET /project/{projectId}/description`: the project's description (wiki) pages,
each with `_id` (node id), `name`, `order`, `uuid`.

### `get_project_page_metadata`

```python
client.get_project_page_metadata(project_id, node_id) -> dict
```

`GET /project/{projectId}/graph/nodes/{nodeId}`: any graph node by its integer id
(a description page's `_id`, an issue's `id`, a host...). The fields depend on the
node type: a description page has `name`, `pageText` (Markdown), `children`, `files`;
an issue node has the issue fields plus `components`, `checkmarks`, `notes`.

## Helpers

### `make_api_url_from`

```python
RestClient.make_api_url_from(server, port=None) -> str
```

The API URL `connect` uses: `"http://localhost:8080"` → `"http://localhost:8080/api"`,
`"https://hive.example.com/"` → `"https://hive.example.com:443/api"`. The URL's port
wins over `port`; raises `IncorrectServerUrl` without `http://`/`https://` or a host.

### `proxies`

```python
client.proxies = {"https": "http://proxy.example.com:3128"}
```

HTTP proxies for all requests (`{"http": ..., "https": ...}`, chosen by the URL's
scheme), also accepted as `RestClient(proxies=...)`. aiohttp has no SOCKS support:
SOCKS proxy URLs, which the `requests`-based sync client of 0.3 accepted, don't work.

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
(settable; `connect(cert=...)` sets it too).
