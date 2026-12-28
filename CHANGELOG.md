# Changelog

All notable changes to `hexway-hive-api` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
While the version is below 1.0.0, breaking changes bump the minor version.

## [1.1.0] - 2026-12-28

### Added

- Create and delete the applications of a project by UUID (`create_graph_app`, `delete_graph_app`).
- Manage the categories of an application: read the tree, create, rename and delete categories, link
  and unlink URIs, and list the URIs of a category.
- Read the URIs of an application as a page or as a tree, read and edit one URI, delete URIs in bulk,
  and list the categories of a URI.
- Save, replace and delete the raw requests of a URI.
- Export URIs to an archive, import such an archive, and import URIs from an OpenAPI 3 document,
  completing coverage of the 272 counted Hive 2026.12.3 REST operations.
- Link checklist items and issues to a URI, read the links and remove them.

### Changed

- Tested with Hexway Hive 2026.12.3: the API contract and the recorded answers come from it. The new
  methods need Hive 2026.12.2 or newer, the rest works with 2026.11.1 too
  ([docs/compatibility.md](docs/compatibility.md)).

## [1.0.0] - 2026-12-09

### Added

- Read the UUIDs of all issues of a project (`get_issue_uuids`) without fetching the issues
  themselves.
- Read the graph ids of a project's issues the same way (`get_issue_ids`).
- Browse and filter stored project graph hosts, read multiple nodes and their neighbors, and list
  applications and their saved request metadata.
- Read a stored graph node by UUID (`get_graph_node_by_uuid`) and get grouped counts for graph
  attributes such as ports and services (`get_graph_node_counts`).
- List and read saved project graph snapshots, and compare them with another snapshot or the current graph.
- Create, edit and delete project templates by UUID.
- Create, edit, delete and explicitly restore project graph snapshots.
- Read server readiness, service and license metadata, system settings, roles and transport protocols.
- Calculate CVSS scores from vectors.
- List, filter and manage issue asset records, and delete issue component values.
- Check whether issues can be moved between projects and start the move.
- Link checklist items to graph nodes, edit link completion and remove links.
- Upload and download component files and link them to saved values.
- Manage saved graph nodes, application URIs, relationships, tags and checklist links in bulk.
- Parse and import saved graph inventory, clear the project graph, and download files by UUID.
- Manage LDAP and OpenID Connect configurations, system settings, MFA enrollment and server licenses.
- List and create project credential records and preview credential imports, completing coverage of
  the 245 counted Hive 2026.11.1 REST operations.

## [0.10.1] - 2026-12-08

### Fixed

- Both clients send the client certificate (`cert`) with `verify=False` too. Before, the
  login failed with `RestConnectionError` against a Hive that asks for one.
- With `verify=False`, every request opened a new TLS connection instead of reusing one.

## [0.10.0] - 2026-12-07

### Added

- Read project dashboards, activity feeds, member activity and saved task metadata.
- Read user activity and notification preferences, change preferences and mark notifications as read.
- Upload raw project files or attach files to graph nodes, and download project field attachments.
- Manage report templates, import and export templates, issues, checklists and component data,
  and download project and component task results. Export issues as CSV with Hive's dialect options.

## [0.9.0] - 2026-12-06

### Added

- Checklist templates, project and global checklist statuses, project checklist trees,
  item edits and assignment, issue links, checklist history and statistics.
- Component definitions, field metadata and saved values, including their listing,
  creation, updates and deletion.
- Paginated wiki page search with `get_project_pages()` and page change history
  with `get_wiki_page_history()`.

## [0.8.0] - 2026-12-02

### Added

- Saved filters (queries of a project's search bar in the web UI):
  `get_saved_filters()`, `get_saved_filter()`, `create_saved_filter()`,
  `update_saved_filter()`, `delete_saved_filter()`.
- Issue statuses: `create_status()`, `update_status()`, `delete_status()`, and the
  statuses of a project: `create_project_status()`, `update_project_status()`,
  `delete_project_status()`.
- Issue templates and template packs: `get_issue_templates()`,
  `create_issue_template()` (default pack), `get_issue_template_fields()`,
  `get_issue_template_packs()`, `create_issue_template_pack()`,
  `get_issue_template_pack()`, `update_issue_template_pack()`,
  `delete_issue_template_pack()`, `get_pack_issue_templates()`,
  `create_pack_issue_template()`, `get_issue_template()`,
  `update_issue_template()` (changes some keys, keeps the rest),
  `delete_issue_template()`.
- `get_issue_history(project_id, issue_id, **params)`: the change history of an
  issue (who changed which fields, from what to what), paginated.

## [0.7.0] - 2026-12-01

### Added

- Issues: `create_issues()` and `create_issue()`, `update_issues()` (several issues in
  one request), `delete_issue()`, `delete_issues()` (by graph ids) and
  `get_issue_status_changes()`.
- Groups: `create_group()`, `update_group()`, `delete_group()`, and their members:
  `get_group_users()`, `add_group_users()`, `update_group_user()`,
  `remove_group_user()`.
- Project members: `get_project_users()`, `add_project_users()`,
  `update_project_user()`, `remove_project_user()`.
- The projects of a user (admins): `get_user_projects()`, `add_user_to_projects()`,
  `remove_user_from_projects()`, `add_users_to_projects()`.
- Users (admins): `create_user()`, `update_user()`, `delete_user()`,
  `confirm_user()`, `block_users()`, `unblock_users()`.

### Changed

- `connect()` returns the client instead of `None`, so the login can be chained:
  `hive = RestClient().connect(**AUTH)`.

## [0.6.0] - 2026-12-01

### Added

- `get_issues()` takes Hive's issue filter and more query parameters, e.g.
  `get_issues(project_id, filters={"status": ["verified"]}, order="-totalScore")`:
  text search, status, weakness type, IPs, hostnames, sorting by several fields.
- `get_issue(project_id, issue_id)`: one issue by its UUID, with its checkmarks.
- `get_all_issues(filters=None, **params)`: the issues of all projects in one list.
- Issue schemas (Hive's "customizations"): `get_issue_schemas()`,
  `get_issue_schema()`, `create_issue_schema()`, `update_issue_schema()` (changes
  some keys, keeps the rest), `delete_issue_schema()` and `get_issue_fields()`.
- `get_project_issue_schema()` and `set_project_issue_schema()`: the issue schema of
  a project, and linking one to a project that has no issues yet.
- `get_project_statuses(project_id)`: the issue statuses of a project.

### Fixed

- `create_project()` with a plain date next to a date-time (`"start_date":
  "2026-05-01"`, `"end_date": "2026-05-31T00:00:00Z"`) made Hive answer 500.
  `create_project()` and `update_project()` now send project dates in Hive's
  format, `2026-05-01T00:00:00.000000Z`, and also accept `date` and `datetime`
  objects (a naive `datetime` is taken as UTC).

## [0.5.0] - 2026-12-01

### Added

- `get_project_templates(**params)`, `get_project_template(template_id)`: project
  templates (paginated, `search`) and one template with its project schema;
  `get_project_fields()`: the custom project fields of all templates.
- `create_project(fields)`, `delete_project(project_id)` and
  `move_projects(project_ids, group_id)`: create a project (from a template, with
  custom data), delete one, move several to another group in one request.
- `update_project()` also changes `projectScope`, `projectSlug` and
  `defaultReportTemplateName` when `fields` sets them.

## [0.4.0] - 2026-11-30

Both clients now run on one asynchronous implementation: `AsyncRestClient`
(aiohttp) does the work, and `RestClient` is the same class made blocking with
[synchronicity](https://github.com/modal-labs/synchronicity). Scripts written for
0.3 keep working; the Removed and Changed sections below list the points to check.

### Removed

- **Support for Python 3.9 and 3.10.** Both versions are end of life: Python 3.9
  since October 2025, Python 3.10 since October 2026. They no longer get security
  fixes, and the libraries this package depends on are dropping them too. 0.4.0
  requires Python 3.11 or newer and is tested on 3.11–3.15. Stay on 0.3.1 if you
  are still on an older Python.
- The `requests` transport and the `requests` dependency. `hexway_hive_api.rest.HTTPClient`
  and `RestClient().http_client` are gone.
- `rest/error_handler.py` (unused).
- SOCKS proxies (`requests[socks]`). HTTP(S) proxies work as before.

### Added

- `RestClient` gained `get_project_pages_metadata()` and `get_project_page_metadata()`,
  which only the async client had before.
- `get_projects()` takes Hive's project filter as its first argument, e.g.
  `get_projects({"isArchived": False, "search": "web"}, limit=-1)`: search, archive
  state, ids, groups, users, name/description, dates and custom fields. Without it
  the call sends the same empty filter as before.
- `get_users()` takes filters as keyword arguments, e.g.
  `get_users(role="EDITOR", confirmed=True, order="userName")`: search, role,
  confirmation, creation/login dates. Booleans are sent as `true`/`false`.
- `get_user(user_id)`, `get_me()`: one user by id, the logged-in user.
- `get_groups()`, `get_group(group_id)`: the group tree the user sees, one group by id.
- `docs/methods.md` lists the Hive operations the library leaves out on purpose
  (duplicates and helpers of Hive's web UI) and what to use instead.
- One exception hierarchy under `HiveApiError`:
  - `HiveRestError` for HTTP errors, with `status_code`, `method`, `path`, `body`,
    `title`, `detail`, `request_id` and `retry_after`;
  - `TransportError` for network failures;
  - `ProtocolError` for answers that are not valid JSON.

  All three are `ClientError`s, so `except ClientError` still catches them.
  Messages and attributes never include cookies, credentials or query strings.
- Login outcomes are told apart. A refused login raises `AuthenticationError`;
  an account that asks for an MFA code raises `MfaRequiredError`. Both are
  `RestConnectionError`s.
- Type stubs for `RestClient` and a `py.typed` marker: IDEs and type checkers
  see every method of the blocking client with its return type.

### Changed

- `RestClient` is `AsyncRestClient` made blocking with synchronicity. Its
  constructor, methods, properties and exceptions are the same as before.
  Every `RestClient` has its own HTTP session.
- The async client opens its HTTP session in `connect()` on the running event
  loop instead of in the constructor, so it can be created outside of a loop.
  The session is closed again when `connect()` fails.
- `connect()` requires both `username` and `password`.
- `get_file()` always returns the raw `bytes` of the file, also for JSON files.
- `get_users()` no longer turns HTTP errors into `RestConnectionError`; they
  raise `HiveRestError` like every other method.
- Requests before `connect()` raise `ClientNotConnected` instead of an error
  from the HTTP library.
- Network errors during `connect()` raise `RestConnectionError`. Other network
  errors raise `TransportError`. Exceptions from `requests` no longer reach
  your code.

### Fixed

- The async client can log in to a Hive addressed by IP (`https://10.0.0.1`).
  aiohttp's default cookie jar dropped the session cookie of such servers, and
  every request after the login failed with 401.
- A `RestClient` that is never disconnected is closed quietly when it is
  garbage collected or when the program exits. No "Unclosed client session"
  warnings are printed.

## [0.3.1] - 2026-11-30

### Added

- Requests carry the `User-Agent: pypi/hexway-hive-api/<version>` header. Use
  `user_agent=` on the client to override it.
- Documentation of every client method and the shape of Hive's answers
  ([docs/methods.md](docs/methods.md)), and a public report of the API coverage
  ([api_coverage_info/COVERAGE.md](api_coverage_info/COVERAGE.md)).

### Fixed

- `AsyncRestClient.update_project()` sends its form as multipart, as Hive expects.
- `update_project()` accepts model field names (`name`, `start_date`, ...) and
  servers with an explicit port, and unwraps single-value schema fields.
- The package author and the README links on PyPI.

## [0.3.0] - 2026-11-30

### Changed

- Supported Python versions are 3.9–3.15; before, 3.12 or newer was required.

## [0.2.14] - 2025-06-27

### Removed

- Manual handling of the session cookie header in the async client.

## [0.2.13] - 2025-06-27

### Fixed

- The async client no longer adds aiohttp's own User-Agent.

## [0.2.12] - 2025-06-27

### Changed

- Removed the default headers of the async client; updated dependencies.

## [0.2.10] - 2025-06-27

### Fixed

- Header merging in the async client.

## [0.2.9] - 2025-06-27

### Fixed

- The async client reads cookie values from `Morsel` objects.

## [0.2.8] - 2025-06-27

### Added

- Request headers in the error details of the async client.

## [0.2.7] - 2025-06-27

### Added

- More error details in the async client.

## [0.2.6] - 2025-06-27

### Added

- `AsyncRestClient.get_project_pages_metadata()` and `get_project_page_metadata()`
  for project wiki pages.

## [0.2.5] - 2025-06-24

### Added

- The `verify` option of `AsyncRestClient`.

## [0.2.4] - 2025-06-24

### Added

- `verify_ssl` in the async HTTP client.

## [0.2.3] - 2025-06-11

### Fixed

- The async client passes its SSL context to the login request and recreates
  its session after a disconnect.
- aiohttp errors during `connect()` and `disconnect()` are handled.

## [0.2.2] - 2025-06-10

### Added

- Client certificates and SSL contexts in the async client.

## [0.2.1] - 2025-06-10

### Fixed

- The async client closes its session on disconnect.

## [0.2.0] - 2025-06-10

### Added

- `AsyncRestClient`, an asynchronous client built on aiohttp.

### Changed

- The package is built from `pyproject.toml` instead of `setup.py`.

## [0.1.7] - 2025-04-09

### Changed

- `get_projects()` follows the new project filter of Hive.

## [0.1.6] - 2024-12-23

### Added

- `get_users()`.

## [0.1.5] - 2024-12-03

### Added

- `RestClient.connection()` context manager and `disconnect()`.
- A custom User-Agent.

## [0.1.4] - 2024-09-13

### Added

- `get_statuses()`.

## [0.1.3] - 2024-09-05

### Changed

- README updates.

## [0.1.2] - 2024-09-05

### Added

- Main classes exported from the package root.

## [0.1.0] - 2024-09-05

### Added

- First release: the blocking `RestClient` for projects, issues and files.

[1.1.0]: https://pypi.org/project/hexway-hive-api/1.1.0/
[1.0.0]: https://pypi.org/project/hexway-hive-api/1.0.0/
[0.10.1]: https://pypi.org/project/hexway-hive-api/0.10.1/
[0.10.0]: https://pypi.org/project/hexway-hive-api/0.10.0/
[0.9.0]: https://pypi.org/project/hexway-hive-api/0.9.0/
[0.8.0]: https://pypi.org/project/hexway-hive-api/0.8.0/
[0.7.0]: https://pypi.org/project/hexway-hive-api/0.7.0/
[0.6.0]: https://pypi.org/project/hexway-hive-api/0.6.0/
[0.5.0]: https://pypi.org/project/hexway-hive-api/0.5.0/
[0.4.0]: https://pypi.org/project/hexway-hive-api/0.4.0/
[0.3.1]: https://pypi.org/project/hexway-hive-api/0.3.1/
[0.3.0]: https://pypi.org/project/hexway-hive-api/0.3.0/
[0.2.14]: https://pypi.org/project/hexway-hive-api/0.2.14/
[0.2.13]: https://pypi.org/project/hexway-hive-api/0.2.13/
[0.2.12]: https://pypi.org/project/hexway-hive-api/0.2.12/
[0.2.10]: https://pypi.org/project/hexway-hive-api/0.2.10/
[0.2.9]: https://pypi.org/project/hexway-hive-api/0.2.9/
[0.2.8]: https://pypi.org/project/hexway-hive-api/0.2.8/
[0.2.7]: https://pypi.org/project/hexway-hive-api/0.2.7/
[0.2.6]: https://pypi.org/project/hexway-hive-api/0.2.6/
[0.2.5]: https://pypi.org/project/hexway-hive-api/0.2.5/
[0.2.4]: https://pypi.org/project/hexway-hive-api/0.2.4/
[0.2.3]: https://pypi.org/project/hexway-hive-api/0.2.3/
[0.2.2]: https://pypi.org/project/hexway-hive-api/0.2.2/
[0.2.1]: https://pypi.org/project/hexway-hive-api/0.2.1/
[0.2.0]: https://pypi.org/project/hexway-hive-api/0.2.0/
[0.1.7]: https://pypi.org/project/hexway-hive-api/0.1.7/
[0.1.6]: https://pypi.org/project/hexway-hive-api/0.1.6/
[0.1.5]: https://pypi.org/project/hexway-hive-api/0.1.5/
[0.1.4]: https://pypi.org/project/hexway-hive-api/0.1.4/
[0.1.3]: https://pypi.org/project/hexway-hive-api/0.1.3/
[0.1.2]: https://pypi.org/project/hexway-hive-api/0.1.2/
[0.1.0]: https://pypi.org/project/hexway-hive-api/0.1.0/
