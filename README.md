<div align="center">

# Hexway Hive API

[![Tests](https://img.shields.io/github/actions/workflow/status/Cur1iosity/hexway-hive-api/run-tests.yml?branch=main&event=push&label=tests)](https://github.com/Cur1iosity/hexway-hive-api/actions/workflows/run-tests.yml)
[![PyPI](https://img.shields.io/pypi/v/hexway-hive-api)](https://pypi.org/project/hexway-hive-api/)
[![Python](https://img.shields.io/pypi/pyversions/hexway-hive-api)](https://pypi.org/project/hexway-hive-api/)
[![API coverage](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FCur1iosity%2Fhexway-hive-api%2Fmain%2Fapi_coverage_info%2Fcoverage.json&query=%24.percent&suffix=%25&label=API%20coverage&color=blue)](https://github.com/Cur1iosity/hexway-hive-api/blob/main/api_coverage_info/COVERAGE.md)
[![License](https://img.shields.io/github/license/Cur1iosity/hexway-hive-api)](https://github.com/Cur1iosity/hexway-hive-api/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/hexway-hive-api)](https://pepy.tech/projects/hexway-hive-api)
[![Last commit](https://img.shields.io/github/last-commit/Cur1iosity/hexway-hive-api/main)](https://github.com/Cur1iosity/hexway-hive-api/commits/main/)

</div>

Unofficial Python client for the Hexway Hive WebAPI. It calls Hive API methods
from Python, which is useful in scripts and when you connect Hive to your own web
applications. There is a blocking client and an asyncio client with the same
methods.

## Installation

```bash
pip install hexway-hive-api
```

Requires Python 3.11 or newer. Tested with Hexway Hive 2026.11.1.

## Quick Start

```python
import asyncio
from hexway_hive_api import AsyncRestClient, RestClient

AUTH = {
    "server": "https://hive.example.com",
    "username": "someuser",
    "password": "somepassword",
}

# Blocking client: log in once, then call its methods
hive = RestClient().connect(**AUTH)
# Active projects with "web" in the name, description or custom fields
projects = hive.get_projects(filters={"isArchived": False, "search": "web"})["items"]
# Rename the first one. Its other fields do not change
project = projects[0]
hive.update_project(project_id=project["projectId"], fields={"name": "Web pentest (retest)"})

# Or stay logged in for a with block only. The logout at the end
# ends every session of this user, also in the browser
with RestClient().connection(**AUTH) as client:
    print(client.get_me()["userName"])


# Async client. The same methods, called with await
async def main() -> None:
    async with AsyncRestClient().connection(**AUTH) as client:
        project_id = "3f2b6a3e-1d7c-4b8e-9a51-2c4d6e8f0a11"
        # Two requests in parallel
        project, issues = await asyncio.gather(
            client.get_project(project_id=project_id),
            client.get_issues(project_id=project_id, limit=50),
        )
        print(project["projectName"], issues["totalCount"])


asyncio.run(main())
```

Methods, their arguments and Hive's answers are described in [docs/methods.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/docs/methods.md).
Release notes are in [CHANGELOG.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/CHANGELOG.md).

## API coverage

![API coverage by library version](https://raw.githubusercontent.com/Cur1iosity/hexway-hive-api/coverage-assets/coverage.svg)

Coverage by API section: [api_coverage_info/COVERAGE.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/api_coverage_info/COVERAGE.md).

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests do not need a Hive server. How they work: [docs/testing.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/docs/testing.md).

## License

MIT, see [LICENSE](https://github.com/Cur1iosity/hexway-hive-api/blob/main/LICENSE).
