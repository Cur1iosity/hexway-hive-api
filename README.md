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

An unofficial Python client for the Hexway Hive WebAPI: call Hive's methods from
Python instead of writing HTTP requests by hand. Handy for scripts that take
routine work off your hands in Hive, and for plugging Hive into your own web
applications and services. Use it as a regular blocking client or with `asyncio`;
the methods are the same.

## Installation

```bash
pip install hexway-hive-api
```

Python 3.11 or newer. Tested on Hexway Hive 2026.11.1.

## Quick Start

```python
import asyncio
from hexway_hive_api import AsyncRestClient, RestClient

AUTH = {"server": "https://hive.example.com", "username": "someuser", "password": "somepassword"}

# Blocking client, for scripts: logs in on enter, logs out on exit
with RestClient().connection(**AUTH) as client:
    # Active projects that mention "web" in the name, description or custom fields
    projects = client.get_projects({"isArchived": False, "search": "web"})["items"]
    # Rename one; its other fields and custom data stay as they are
    client.update_project(projects[0]["projectId"], {"name": "Web pentest (retest)"})


# Async client, for async apps: the same methods, awaited
async def main() -> None:
    async with AsyncRestClient().connection(**AUTH) as client:
        project_id = "3f2b6a3e-1d7c-4b8e-9a51-2c4d6e8f0a11"
        # Two requests at once over one session
        project, issues = await asyncio.gather(
            client.get_project(project_id),
            client.get_issues(project_id, limit=50),
        )
        print(project["projectName"], issues["totalCount"])


asyncio.run(main())
```

All methods, their arguments and what Hive returns: [docs/methods.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/docs/methods.md).
What changed between versions: [CHANGELOG.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/CHANGELOG.md).

## API coverage

![API coverage by library version](https://raw.githubusercontent.com/Cur1iosity/hexway-hive-api/coverage-assets/coverage.svg)

What is covered, by API section, and what is not yet: [api_coverage_info/COVERAGE.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/api_coverage_info/COVERAGE.md).

## Development

```bash
pip install -e ".[dev]"
pytest
```

Tests run without a Hive server; see [docs/testing.md](https://github.com/Cur1iosity/hexway-hive-api/blob/main/docs/testing.md).

## License

MIT, see [LICENSE](https://github.com/Cur1iosity/hexway-hive-api/blob/main/LICENSE).
