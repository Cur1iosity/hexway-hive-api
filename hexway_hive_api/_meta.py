"""Package version and the default User-Agent.

Imports nothing from the package, so the HTTP client can use it without an
import cycle.
"""

from importlib.metadata import PackageNotFoundError, version

DIST_NAME = 'hexway-hive-api'


def get_version() -> str:
    """Return the installed version of the package, or ``unknown`` when it is not installed."""
    try:
        return version(DIST_NAME)
    except PackageNotFoundError:
        return 'unknown'


__version__ = get_version()

#: Sent with every request unless ``user_agent=...`` sets another one.
USER_AGENT = f'pypi/{DIST_NAME}/{__version__}'
