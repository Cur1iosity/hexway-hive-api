# Testing and the Hive API contract

This document explains how `hexway-hive-api` is tested against the Hive REST API
without a Hive server in CI, where the API description comes from, and what to do
when Hexway ships a new Hive version.

- [The idea in one picture](#the-idea-in-one-picture)
- [Test layers](#test-layers)
- [Where the contract comes from](#where-the-contract-comes-from)
- [What is committed and what stays local](#what-is-committed-and-what-stays-local)
- [How the contract tests work](#how-the-contract-tests-work)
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
| **contract**: every request the library sends fits the Hive OpenAPI contract | `tests/test_contract.py` | `contracts/` (committed) | ✅ |
| **fake**: both clients against FakeHive, a static fake server whose answers are checked against the contract | `fakehive/` | nothing | planned (stage 2) |
| **live**: the same scenarios against a real Hive started from the installer | local only | a running Hive | manual checks now; `pytest -m live` planned |

`pytest` runs the first two (and later the third) on every push and pull request,
on Python 3.9–3.15. Live tests will never run in CI.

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
| `hivecontract/`, `tests/` | ✅ | dev tooling; not part of the published wheel (`packages.find` includes only `hexway_hive_api*`) |

The trimmed contract is still derived from Hexway's spec. If publishing even
that is a concern, keep `contracts/` local too. The contract tests then only run
on a machine that has it.

## How the contract tests work

### Recording what the library sends

`hivecontract/recorder.py` calls every public method of `RestClient` and
`AsyncRestClient` once, in a full session: `connect()`, each method from
`SCENARIOS`, then `disconnect()`. The transport session inside the HTTP client
(`requests.Session` / `aiohttp.ClientSession`) is swapped for an in-memory fake
that:

- records method, URL path (relative to `/api`), query parameters, JSON body or
  multipart form fields;
- answers `200` with a minimal body: a project for `GET /project/{id}`
  (because `update_project` reads the project before writing it), `{}` otherwise;
- returns a `BSESSIONID` cookie on login, like Hive;
- **rejects keyword arguments the real `requests` / `aiohttp` request method
  does not accept.** A call that would raise `TypeError` before reaching Hive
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
| `test_transport_accepts_the_arguments` | per request: `requests`/`aiohttp` accept every keyword argument |
| `test_request_fits_the_contract` | per request: the operation exists in the contract, path and query parameters are declared and valid, the JSON body or form fields match the request body schema, required bodies and query parameters are present |
| `test_contract_has_no_unused_operations` | the contract holds nothing the library no longer calls |
| `test_meta_matches_the_contract` | `meta.json` and `contract.yaml` were generated together and the directory name matches the version |
| `test_sync_and_async_clients_send_the_same_requests` | both clients send identical requests for the same method (they are meant to mirror each other) |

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
understands what Hive **answers**. That is the job of the FakeHive tests
(stage 2). They also can't tell whether a valid request does what the user
meant. For example, `update_project(fields={'name': ...})` used to send a valid
request that kept the old `projectName`. Such bugs need behavior tests
(`tests/test_shared.py`) or a real Hive.

## Workflows

### Every day

```bash
pip install -e ".[dev]"
pytest                    # unit + contract, about a second
pytest -m contract        # only the contract tests
```

CI runs the same suite on every pull request and on pushes to `main`/`dev`.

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
   [When a contract test fails](#when-a-contract-test-fails)).
4. Fix the library if needed, update "Tested on Hive …" in `README.md`, and
   commit the new `contracts/hive-<version>/` together with the fixes.

Old contract directories can stay as history or be deleted. Only the newest one
is tested.

If the library calls an endpoint the new Hive no longer has, `extract` stops and
lists those calls instead of writing a contract.

### The library starts or stops using an endpoint

`SCENARIOS` and the contract have to follow the code:

1. Add the new method to `SCENARIOS` in `hivecontract/recorder.py`
   (`test_every_public_method_has_a_scenario` tells you to).
2. Rebuild the contract from the full spec you extracted earlier. The installer
   is not needed again:
   ```bash
   python -m hivecontract trim               # newest version in .hive/specs/
   ```
3. Commit the updated `contracts/hive-<version>/`.

On a machine without `.hive/specs/` (for example a fresh clone), run `extract` with the
installer first.

## When a contract test fails

| Failure | Meaning | What to do |
|---|---|---|
| `add [...] to hivecontract/recorder.py SCENARIOS` | a new public client method | add a scenario |
| `<client> transport does not accept: <kw>` | the client passes an argument `requests`/`aiohttp` doesn't have; it would crash on a real call | fix the client |
| `<METHOD> <path> is not in .../contract.yaml` | the library calls an operation that isn't in the contract | if Hive has it: `python -m hivecontract trim`; if not: the library is wrong |
| `query parameter 'x' is not declared` | Hive doesn't know this parameter and ignores it (or rejects it) | fix the client |
| `json …` / `form …` / `path …` errors | the body or a parameter doesn't match Hive's schema (missing required field, wrong type or format) | fix the client, or the scenario data if the test data is unrealistic |
| `not called by the library any more` | the contract has operations nothing calls | `python -m hivecontract trim` |
| `meta.json is out of date` | the contract was edited by hand or only one file was committed | regenerate |
| `sync and async clients send different requests` | the clients drifted apart | make them send the same request |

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
pytest                                        # all tests
pytest -m contract                            # contract tests only
HIVE_CONTRACT=contracts/hive-<v> pytest -m contract
```

Global options: `--contracts-dir` (default `contracts/`), `--work-dir` (default `.hive/specs/`).

## Roadmap

1. **Contract** ✅: extraction, trimmed contract, contract tests.
2. **FakeHive**: a small static server (like FakeGitlab in gitlab-harvester)
   implementing the operations in the contract. It handles login and the session
   cookie, keeps changes from `update_*`, paginates, and returns 404 for unknown
   ids. Its answers come from JSON fixtures, and a test validates every fixture
   against the contract's response schemas, with the known quirks above listed
   explicitly. Both clients get integration tests against it. When a new contract
   changes a response schema, these checks name the fixture and field to update.
3. **Live** (local only, not part of this repository): the maintainers check
   changes against a real Hive started locally from the installer. Planned:
   `pytest -m live` scenarios and recording real responses into FakeHive fixtures.
