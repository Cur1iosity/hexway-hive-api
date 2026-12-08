# Testing and the Hive API contract

This document explains how `hexway-hive-api` is tested against the Hive REST API
without a Hive server in CI, where the API description comes from, and what to do
when Hexway ships a new Hive version.

- [The idea in one picture](#the-idea-in-one-picture)
- [Test layers](#test-layers)
- [Where the contract comes from](#where-the-contract-comes-from)
- [What is committed and what stays local](#what-is-committed-and-what-stays-local)
- [How the contract tests work](#how-the-contract-tests-work)
- [Recorded answers (snapshot fixtures)](#recorded-answers-snapshot-fixtures)
- [API coverage report](#api-coverage-report)
- [Workflows](#workflows)
- [When a contract test fails](#when-a-contract-test-fails)
- [Known spec quirks](#known-spec-quirks)
- [Command reference](#command-reference)
- [Roadmap](#roadmap)

## The idea in one picture

```
 Hive offline installer (.run, local only)
        │  python -m hivecontract extract
        ▼
 full OpenAPI spec  ──── .hive/specs/<version>/openapi.yaml     (git-ignored)
        │  trimmed to the operations the library calls
        ▼
 contracts/hive-<version>/contract.yaml + meta.json             (committed)
        │
        ▼
 tests/test_contract.py ◄── hivecontract.recorder: every public client method,
        (CI, every push)      run against an in-memory session, no network
```

Hive itself is never needed in CI. The installer and the full spec never leave
your machine. What CI sees is a small, generated description of the endpoints the
library already calls in its public source code.

## Test layers

| Layer | Where | Needs | Status |
|---|---|---|---|
| **unit**: models, URL building, TLS/proxy handling | `tests/test_*.py` | nothing | ✅ |
| **transport/lifecycle**: real aiohttp sessions, both interfaces (sync through the real synchronicity bridge), login outcomes, errors, cleanup, TLS (`verify`, client certificates) | `tests/test_rest_client.py`, `test_async_*.py`, `test_errors.py`, `test_tls.py` against `tests/fake_hive.py` (in-process aiohttp server on 127.0.0.1, not a model of Hive; TLS with certificates made up for the test session) | nothing | ✅ |
| **contract**: every request the library sends fits the Hive OpenAPI contract | `tests/test_contract.py` | `contracts/` (committed) | ✅ |
| **snapshot**: real Hive answers, recorded from a local Hive, replayed to both clients | `tests/test_snapshot.py` | `tests/fixtures/` (committed) | ✅ |
| **coverage report** is up to date with what the library calls | `tests/test_coverage_report.py` | `api_coverage_info/` (committed) | ✅ |
| **fake**: both clients against FakeHive, a static fake server serving the recorded answers | `fakehive/` | nothing | planned |
| **live**: the same scenarios against a real Hive started from the installer | local only | a running Hive | recorded by `snapshot`; manual checks |

`pytest` runs everything above "fake" on every push and pull request, on Python
3.11–3.15, without a server. Talking to a real Hive (seeding, recording) never runs in CI.

There are two cycles:

1. **Every change (automatic).** `pytest` locally and in CI. Seconds, no server.
2. **New Hive version (manual, rare).** Put the new installer in `.hive/installers/`,
   run `python -m hivecontract extract`, look at the diff, fix what broke,
   commit. See [A new Hive installer arrived](#a-new-hive-installer-arrived).

## Where the contract comes from

The Hive offline installer (`install_offline_hw_bw_<locale>_<version>.run`) is a
[Makeself](https://makeself.io/) archive. Nothing in it has to be executed to read
the API description:

```
install_offline_hw_bw_en-US_2026.11.1.run
├── shell header (668 lines)        label, payload size (filesizes), payload MD5, skip=<lines>
└── payload: tar.gz
    ├── config/defaults.ini         [main] product.version = 2026.11.1, b.engine.tag = 0.96.1, ...
    ├── images_list.txt, installer.sh, bin/, systemd/, ...
    ├── hive-deck_<tag>.tgz         frontend
    ├── hive-engine_<tag>.tgz       ◄── REST API backend (docker image archive)
    │   ├── manifest.json           layer order
    │   └── blobs/sha256/<layer>    one of the layers contains
    │       └── usr/src/app/swagger_server/swagger/swagger.yaml   ◄── OpenAPI 3.0 spec
    ├── postgres_*.tgz, neo4j_*.tgz, redis_*.tgz, ...
```

`hive-engine` is a Python [connexion](https://connexion.readthedocs.io/) server
generated with swagger-codegen. connexion routes requests by that `swagger.yaml`,
so the file is the server's own routing table, not documentation written on the
side.

`python -m hivecontract extract` (`hivecontract/installer.py`):

1. Parses the Makeself header to find where the payload starts (`skip` lines) and
   how long it is (`filesizes`).
2. Streams the payload through gzip and tar. Nothing is written to disk and
   Docker is not used.
3. Reads `config/defaults.ini` for the product version, build number and engine tag.
4. Opens `hive-engine_<tag>.tgz` as a stream, opens each layer inside it, and
   takes `swagger.yaml` from the topmost layer that has it (`manifest.json` order,
   the same file a running container would see).
5. Reads the rest of the payload and checks the MD5 checksum from the header, so
   a damaged or incomplete download is reported instead of producing a contract.
   It also checks that the image tag matches `b.engine.tag` from `defaults.ini`.
6. Saves the full spec to `.hive/specs/<version>/openapi.yaml`.
7. Records which operations the library calls (see below) and writes the trimmed
   contract to `contracts/hive-<version>/`.

This takes about 10 seconds for a 660 MB installer.

### The trimmed contract

`contracts/hive-<version>/contract.yaml` is the full spec reduced to:

- the operations the library calls (method + path), including their path-level
  and operation-level parameters, request bodies and responses;
- every component they reference, followed transitively (`$ref` inside `$ref`);
- the tags those operations use.

Everything else (the other ~280 operations and the schemas only they use) is
dropped. The file starts with a header saying it is generated. Don't edit it by
hand: regenerate it.

`contracts/hive-<version>/meta.json` records where the contract came from:

| Field | Meaning |
|---|---|
| `productVersion`, `buildNumber`, `buildDate` | from `config/defaults.ini`; the directory is named after `productVersion` |
| `engineImage`, `engineTag` | the `hive-engine` image the spec was taken from |
| `specPathInImage`, `specLayer` | where exactly the spec was found |
| `specSha256`, `specOperations` | fingerprint and size of the **full** spec, to tell whether two installers ship the same API |
| `installer`, `installerSha256` | the installer file it was extracted from |
| `operations` | the operations kept in the contract |

The spec's own `info.version` is always `0.1.0`, so it can't identify a version.
The Hive product version is used instead.

## What is committed and what stays local

| Path | In git | Why |
|---|---|---|
| `.hive/installers/*.run` | ❌ (`.gitignore`) | official Hexway images, 660 MB, not ours to publish |
| `.hive/specs/<version>/openapi.yaml` | ❌ (`.gitignore`) | the full spec describes all of Hive, not just what the library uses |
| `contracts/hive-<version>/contract.yaml`, `meta.json` | ✅ | CI needs it; it covers only endpoints the library already calls in public code |
| `.hive/` (whole directory) | ❌ (`.gitignore`) | everything local to Hive lives here: `installers/`, `specs/`, and the local dev stand (`devstack/`, `stack/`) |
| `tests/fixtures/hive-<version>/` | ✅ | recorded answers on fictional seed data, normalized |
| `api_coverage_info/` | ✅ | public coverage report: counts and `METHOD /path` only |
| `coverage.svg` | branch `coverage-assets` | rendered by the release workflow, never committed to `dev`/`main` |
| `hivecontract/`, `tests/` | ✅ | dev tooling; not part of the published wheel (`packages.find` includes only `hexway_hive_api*`) |

The trimmed contract is still derived from Hexway's spec. If publishing even
that is a concern, keep `contracts/` local too. The contract tests then only run
on a machine that has it.

## How the contract tests work

### Recording what the library sends

`hivecontract/recorder.py` calls every public method of `RestClient` and
`AsyncRestClient` once, in a full session: `connect()`, each method from
`SCENARIOS`, then `disconnect()`. `RestClient` is driven through its real blocking
facade (synchronicity); both clients end in the same `AsyncHTTPClient`, whose
`aiohttp.ClientSession` is swapped for an in-memory fake that:

- records the method, URL path (relative to `/api`), query parameters and request body
  for JSON, raw uploads and multipart forms;
- answers `200` with a minimal body: a project for `GET /project/{id}`
  (because `update_project` reads the project before writing it), `{}` otherwise;
- returns a `BSESSIONID` cookie on login, like Hive;
- **rejects keyword arguments the real `aiohttp` request method does not accept.** A call that would raise `TypeError` before reaching Hive
  fails here too. This is how the `files=` bug in `AsyncRestClient.update_project`
  was found: `aiohttp` has no `files` parameter.

`SCENARIOS` lists how each method is called (ids, pagination, update fields).
The ids look like Hive ids: UUID strings for projects, issues and files, and an
integer for graph nodes.

### The checks (`tests/test_contract.py`)

| Test | Checks |
|---|---|
| `test_every_public_method_has_a_scenario` | every public client method is in `SCENARIOS`, so a new method can't skip the contract check; and `SCENARIOS` has no leftovers |
| `test_every_call_sends_a_request` | each scenario really reaches the transport |
| `test_transport_accepts_the_arguments` | per request: `aiohttp` accepts every keyword argument |
| `test_request_fits_the_contract` | the operation, path and query parameters, body and content type match the contract |
| `test_contract_has_no_unused_operations` | the contract holds nothing the library no longer calls |
| `test_meta_matches_the_contract` | `meta.json` and `contract.yaml` were generated together and the directory name matches the version |
| `test_sync_and_async_clients_send_the_same_requests` | both interfaces send identical requests for the same method (one implementation; this catches a facade that alters arguments) |

Schemas are validated with `openapi-schema-validator` (OpenAPI 3.0 rules such as
`nullable`, `readOnly`, formats like `date-time`). Path and query values arrive as
strings and are converted to the declared type first.

The tests run against the **newest** `contracts/hive-*` directory (by version
number). To check another one:

```bash
HIVE_CONTRACT=contracts/hive-2026.11.1 pytest -m contract
```

### What the contract tests do not cover

They check what the library **sends**. They don't check that the library
understands what Hive **answers**. That is the job of the snapshot tests
([below](#recorded-answers-snapshot-fixtures)). They also can't tell whether a valid request does what the user
meant. For example, `update_project(fields={'name': ...})` used to send a valid
request that kept the old `projectName`. Such bugs need behavior tests
(`tests/test_shared.py`) or a real Hive.

## Recorded answers (snapshot fixtures)

`tests/fixtures/hive-<version>/` holds the recorded responses of a local Hive.
CI replays them for both clients. License upload and deletion use separate
synthetic exchanges in `tests/test_snapshot.py` to preserve the installed license.

### Where they come from

`python -m hivecontract snapshot` (local Hive only; it refuses any other host):

1. **Seed** - `hivecontract/seed.py` creates the test data described in
   `hivecontract/seed_data.py` through the API: two groups, a project template with
   a project schema (typed `data` fields), three projects (one with schema and data,
   one without, one archived), four issues with different statuses, scores, assets
   and an attached evidence file, a few graph nodes. All names start with `hc-seed`;
   `python -m hivecontract unseed` removes them. The data is fictional, so the
   fixtures can be published.
2. **Record** - each live scenario runs once (`CASES` in
   `hivecontract/snapshot.py`: pagination, archived project, project without schema,
   updates...) through `AsyncRestClient` (the implementation behind both clients),
   with `AsyncHTTPClient.exchange` tapped to record each request and answer.
3. **Normalize** - `hivecontract/normalize.py` replaces what changes between runs:
   UUIDs -> `00000000-0000-4000-8000-<n>`, integer graph ids -> 1001, 1002..., timestamps ->
   `2026-01-01T00:00:00` (precision and zone kept), secrets -> `<redacted>`. Seed-set
   values (project dates) are kept. For generated artifacts, the snapshot also
   normalizes ZIP entry timestamps and JSON contents, and volatile IDs and timestamps
   in CSV. `--check` records twice on freshly seeded data and fails if anything differs.
4. **Unseed** and write the files. The stand must hold nothing but seed data, or the
   snapshot refuses to run (it would otherwise leak other data into the repository).

| File | Content |
|---|---|
| `calls/<method>.json` | cases with arguments, requests and responses for each client method. File bytes are base64-encoded, with filenames and media types recorded for multipart file parts. |
| `index.json` | Hive version and the placeholder ids of the seeded objects |
| `spec-deviations.json` | where real answers break the contract's response schemas (path, rule, expected); a value-free list, so it changes only when behavior changes |

### The checks (`tests/test_snapshot.py`)

| Test | Checks |
|---|---|
| `test_replay[<client>-<method>-<case>]` | `hivecontract/replay.py` stands in for the `aiohttp` session (sync client through its real facade): the client must send exactly the recorded requests (`<redacted>` matches anything, JSON inside form fields is compared parsed) and return the recorded answer. Both clients, every case |
| models, pagination, files | real answers parse into `Project` and `Issue`, pages have `hasNext`, `get_file` returns bytes, typed project `data` survives `update_project` |
| `test_spec_deviations_are_up_to_date` | `spec-deviations.json` matches the fixtures and the contract |
| `test_every_client_call_has_fixtures` | no client method without recorded answers |

`HIVE_FIXTURES=tests/fixtures/hive-<version> pytest -m snapshot` replays another version.

### Refreshing them

```bash
export HIVE_PASSWORD=...   # root password of the local Hive
python -m hivecontract snapshot --check --server http://localhost:8080
pytest
```

After a new Hive version: `extract` first (the snapshot uses the newest contract's
version), then the snapshot against a Hive of that version. Review the diff, in
particular `spec-deviations.json`, and commit.

## API coverage report

`api_coverage_info/` is the public answer to "how much of the Hive API does the
library wrap": `COVERAGE.md` with counts by API section, the covered operations
with the library methods that call them and the not-covered operations
(`METHOD /path` only); `coverage.json`; and `history.json`, the coverage of every
library version. It has no descriptions or schemas from the spec.

The chart is not stored in the repository. Like the demo GIF of gitlab-harvester,
`.github/workflows/coverage-chart.yml` renders it on every published release (or by
hand: *Actions → coverage chart → Run workflow*) with `python -m hivecontract.chart`
(standard library only) from `history.json` (the last 10 library versions,
`CHART_VERSIONS` in `hivecontract/chart.py`; `history.json` keeps them all), and
force-pushes it as the only commit of the `coverage-assets` branch. `COVERAGE.md` and the root `README.md` embed
`https://raw.githubusercontent.com/Cur1iosity/hexway-hive-api/coverage-assets/coverage.svg`.
The branch appears after the first run of the workflow (it must be on the default
branch to be run by hand).

```bash
python -m hivecontract coverage                     # local report with spec summaries: .hive/specs/<v>/coverage.md
python -m hivecontract coverage --public            # update api_coverage_info/ (needs the full spec)
python -m hivecontract coverage --public --backfill # also rebuild history.json from the git tags
python -m hivecontract.chart api_coverage_info/history.json out.svg   # render the chart (what CI runs)
```

`coverage --public` also writes a local chart preview to `.hive/specs/<version>/coverage.svg`.

How it is counted:

- **Operation** = HTTP method + path template of the Hive OpenAPI spec (`GET /project/{projectId}`).
  Not counted (listed with the reason as "not counted"): `HEAD`, which only duplicates a `GET`,
  and the operations in `NOT_COUNTED` of `hivecontract/sections.py`: helpers of Hive's own web
  UI (input autocomplete, the user's field order, the AI text assistant), duplicates of a wrapped
  operation (listed with the alternative in `docs/methods.md`), browser-only and internal endpoints,
  deprecated ones. Add an operation there only when no library user would call it; `coverage`
  fails if the library calls one, and `tests/test_coverage_report.py` if one leaves the spec.
- **Covered** = the library sends a request matching the operation. The current version is
  measured with `hivecontract.recorder` (the requests the contract tests check).
- **Sections** come from the URL path, by the ordered rules in `hivecontract/sections.py`
  (first match wins). Hexway's OpenAPI tags are not used: they are inconsistent (for
  example `GET /files/{fileId}/` is tagged `project`). A path that matches no rule makes
  `coverage` fail with `UnknownPath`, so a new Hive version's new URLs get a rule instead of
  landing in a wrong section. Catch-all rules are exact (`/project$`, `/project/{id}$`).

Released versions in the history come from their git tags (`hexway-hive-api_vX.Y.Z`, later
`vX.Y.Z`): the client sources of each tag are scanned for `self.api_url` calls and matched
against the current spec.
The current version comes from running the library (`hivecontract.recorder`).
`tests/test_coverage_report.py` fails when the report no longer matches what the
library calls, when the `pyproject.toml` version has no entry yet, or when the README
or `COVERAGE.md` stop embedding the chart from the assets branch: regenerate with
`--public` before every release, so the release workflow draws the released version.

## Workflows

### Every day

```bash
pip install -e ".[dev]"
pytest                    # unit + contract, about a second
pytest -m contract        # only the contract tests
```

CI runs the same suite on every pull request and on pushes to `main`/`dev`.

### Run a project workflow on the local stand

With the Docker dev stand running and the `dev` dependencies installed, run
the following from the repository root.

```bash
python -m hivecontract.project_workflow --output .hive/e2e-issues.zip
```

The runner reads `.hive/stack/state.json` and connects to loopback. It creates
a project and an issue schema from the recorded fixture for the installed Hive
version. Pass `--schema path/to/issue_schema.json` to use a schema from an issue
archive. The two example issues supply `environment` and `effort` when the schema
defines those fields.

The workflow adds a temporary editor, applies the schema before creating issues,
and checks that an attachment can be downloaded from the first issue. It waits
for the export task and verifies both issues, their custom fields, the schema,
and the attachment bytes in the ZIP. The export contains the selected issues
and their attachments. Full project backup is outside the scope of this command.
The project, schema, and editor are removed after the run. `--output` writes
the verified ZIP to a new file. Omit it to check the archive in memory.

#### Community Edition on Hive 2026.11.1

| Resource | Confirmed on the local stand |
|---|---|
| Projects | Three. The fourth creation returned HTTP 461. |
| Users | Three, including the built-in administrator. The fourth creation returned HTTP 500 with `LimitExceededError`. |
| Project templates | The license counter reports two, including the built-in template. |
| Issue schemas | Four custom schemas coexisted with the built-in schema. The upper limit was undetermined. |
| Per-project counters | The license reports 3 checklists, 5 applications, 10 credentials, and 20 snapshots per project. These are reported limits. |

The scenario needs one free project slot and one free user slot. An explicit
`EDIT` membership can be added to the project and removed without deleting the
user. Hive protects the last `OWNER` from removal. See
[`remove_project_user`](methods.md#remove_project_user) and
[`delete_user`](methods.md#delete_user) for the corresponding errors.

### Adding or changing a client method

Write it once, as an `async def` in `AsyncRestClient`. `RestClient` gets the
blocking version by itself (synchronicity), but type checkers read the generated
stub `hexway_hive_api/clients/rest_client.pyi`, so regenerate it **with Python 3.11**
(the generated text depends on the Python version) and commit it:

```bash
python -m synchronicity.type_stubs hexway_hive_api.clients.rest_client
python -m mypy --follow-imports=silent tests/typing/consumer.py   # what users' type checkers see
```

`tests/test_stubs.py` fails while the stub is out of date. Then follow
[The library starts or stops using an endpoint](#the-library-starts-or-stops-using-an-endpoint).

### A new Hive installer arrived

1. Put the `.run` file into `.hive/installers/` (git-ignored).
2. Extract:
   ```bash
   python -m hivecontract extract            # newest .run in .hive/installers/
   python -m hivecontract extract path/to/installer.run
   ```
   This writes `contracts/hive-<new version>/` and prints the command to compare
   it with the previous version, for example:
   ```bash
   git diff --no-index contracts/hive-2026.11.1 contracts/hive-2027.02.0
   ```
   If `specSha256` in both `meta.json` files is the same, the API did not change
   at all.
3. Run `pytest`. The newest contract is picked up automatically. Failures point
   at the request and the field that no longer fits (see
   [When a contract test fails](#when-a-contract-test-fails)). The snapshot tests
   fail too until the fixtures of the new version exist.
4. Record the new version's answers from a local Hive of that version
   ([Refreshing them](#refreshing-them)) and update the coverage report
   (`python -m hivecontract coverage --public`). Read the diff of
   `spec-deviations.json`: it shows how real answers changed.
5. Fix the library if needed, update "Tested on Hive ..." in `README.md`, and
   commit `contracts/hive-<version>/`, `tests/fixtures/hive-<version>/` and
   `api_coverage_info/` together with the fixes.

Old contract directories can stay as history or be deleted. Only the newest one
is tested.

If the library calls an endpoint the new Hive no longer has, `extract` stops and
lists those calls instead of writing a contract.

### The library starts or stops using an endpoint

`SCENARIOS` and the contract have to follow the code:

1. Add the new method to `SCENARIOS` in `hivecontract/recorder.py`
   (`test_every_public_method_has_a_scenario` tells you to) and a `Case` to
   `CASES` in `hivecontract/snapshot.py` (`test_every_client_call_has_fixtures`
   tells you to). Extend `hivecontract/seed_data.py` if the call needs data that
   isn't seeded yet.
2. Rebuild the contract from the full spec you extracted earlier. The installer
   is not needed again:
   ```bash
   python -m hivecontract trim               # newest version in .hive/specs/
   ```
3. Record the answers ([Refreshing them](#refreshing-them)) and update the coverage
   report (`python -m hivecontract coverage --public`).
4. Commit the updated `contracts/`, `tests/fixtures/` and `api_coverage_info/`.

On a machine without `.hive/specs/` (for example a fresh clone), run `extract` with the
installer first.

## When a contract test fails

| Failure | Meaning | What to do |
|---|---|---|
| `add [...] to hivecontract/recorder.py SCENARIOS` | a new public client method | add a scenario |
| `<client> transport does not accept: <kw>` | the client passes an argument `aiohttp` doesn't have; it would crash on a real call | fix the client |
| `<METHOD> <path> is not in .../contract.yaml` | the library calls an operation that isn't in the contract | if Hive has it: `python -m hivecontract trim`; if not: the library is wrong |
| `query parameter 'x' is not declared` | Hive doesn't know this parameter and ignores it (or rejects it) | fix the client |
| `json …` / `form …` / `path …` errors | the body or a parameter doesn't match Hive's schema (missing required field, wrong type or format) | fix the client, or the scenario data if the test data is unrealistic |
| `not called by the library any more` | the contract has operations nothing calls | `python -m hivecontract trim` |
| `meta.json is out of date` | the contract was edited by hand or only one file was committed | regenerate |
| `sync and async clients send different requests` | the blocking facade changed an argument on the way | check `clients/rest_client.py` and the synchronicity version |

## Known spec quirks

Things found while comparing the spec with real responses. They will matter for
FakeHive (stage 2).

- **`nullable` is often missing.** Real `GET /project/{id}` answers have `null` in
  `connectionName`, `projectArchiveDate`, `lastIncomingPong`, `lastOutgoingPing`,
  while the spec declares them as non-nullable strings. connexion does not
  validate responses, so the server is not held to the spec. FakeHive response
  checks will need an explicit list of such known deviations.
- **Dates are `date-time`**, sent as `2024-09-03T00:00:00.000000Z`.
- **Graph node ids are integers** (`/project/{projectId}/graph/nodes/{nodeId}`),
  unlike project, issue and file ids (UUID strings).
- **`info.version` is always `0.1.0`**; use the product version from
  `defaults.ini`.
- **Write rules for seed data** (details in `hivecontract/seed_data.py`): a project
  schema is set by PATCHing a project template after creating it; issue `status` is a
  code from `GET /settings/issues/statuses/` (`draft`, `verified`...); scores are 0..4;
  files are attached to graph nodes with `POST /graph/file_node`, and `get_file` takes
  that file node's uuid; an asset needs at least one non-empty field.
- **`TEXT_SUGGESTED` comes back as a list.** A single-value field reads as
  `['production']` but must be written as `'production'`. Hive validates `data` only
  when it changes, so writing it back broke `update_project` as soon as any data
  field changed. The library unwraps one-item lists for non-list schema fields.
- **More deviations** are listed per operation in
  `tests/fixtures/hive-<version>/spec-deviations.json`, for example: the statuses
  answer is not the type the spec says, and graph node answers match none of the
  spec's `oneOf` variants.
- **Logout ends all sessions of the user.** After `DELETE /session` every other
  session of that user gets 401 (a second login does not end the first one).
- **`data` needs a project schema.** `PUT /project/{id}` rejects a non-empty `data`
  with 400 "Not allowed data without ProjectSchema" when the project has
  `projectSchema: null`. Empty `data` (`{}`) is accepted, so
  `update_project` without `data` works on any project.
- The spec has no `securitySchemes`. Authentication is the `BSESSIONID` cookie set
  by `POST /session`, and the default root login is `root@ro.ot` (that's why the
  library appends `@ro.ot` to logins without a domain).

## Command reference

```bash
python -m hivecontract extract [INSTALLER]   # .run → .hive/specs/<v>/openapi.yaml + contracts/hive-<v>/
python -m hivecontract trim [--version V]     # .hive/specs/<v>/openapi.yaml → contracts/hive-<v>/
python -m hivecontract operations [--spec F]  # which operation each client method calls
python -m hivecontract coverage [--public [--backfill]]   # coverage report (see above)
python -m hivecontract seed|unseed --server URL           # test data on a LOCAL Hive ($HIVE_PASSWORD)
python -m hivecontract snapshot [--check] --server URL    # seed + record + write tests/fixtures/hive-<v>/
pytest                                        # all tests
pytest -m contract                            # contract tests only
pytest -m snapshot                            # replay of recorded answers only
python -m synchronicity.type_stubs hexway_hive_api.clients.rest_client   # regenerate RestClient's .pyi (Python 3.11)
python -m mypy --follow-imports=silent tests/typing/consumer.py         # type-check the public API
HIVE_CONTRACT=contracts/hive-<v> pytest -m contract
HIVE_FIXTURES=tests/fixtures/hive-<v> pytest -m snapshot
```

Global options: `--contracts-dir` (default `contracts/`), `--work-dir` (default `.hive/specs/`).

## Roadmap

1. **Contract** ✅: extraction, trimmed contract, contract tests.
2. **Recorded answers** ✅: seed data, snapshot, replay tests, spec deviations,
   public coverage report with history.
3. **FakeHive** (optional now): a small static server (like FakeGitlab in
   gitlab-harvester) serving the recorded answers with state (login cookie,
   `update_*` changes, pagination, 404 for unknown ids), for end-to-end tests of
   behavior the replay can't express.
4. **Live** (local only, not part of this repository): the maintainers check
   changes against a real Hive started locally from the installer; recording into
   fixtures is covered by `snapshot`.
