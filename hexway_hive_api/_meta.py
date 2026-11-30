"""Package metadata: installed version and the default User-Agent.

Kept free of imports from the package itself, so the HTTP clients can use it
without import cycles.
"""

from importlib.metadata import PackageNotFoundError, version

DIST_NAME = 'hexway-hive-api'


def get_version() -> str:
    """Return the installed package version (or 'unknown' if it is not installed)."""
    try:
        return version(DIST_NAME)
    except PackageNotFoundError:
        return 'unknown'


__version__ = get_version()

#: Sent with every request unless overridden with ``user_agent=...``.
USER_AGENT = f'pypi/{DIST_NAME}/{__version__}'
