import aiohttp.multipart
import hexway_hive_api.clients.async_rest_client
import hexway_hive_api.rest.enums
import ssl
import synchronicity.combined_types
import typing
import typing_extensions
import uuid

SUPERSELF = typing.TypeVar("SUPERSELF", covariant=True)

class RestClient:
    """Blocking REST client for Hive: ``AsyncRestClient`` with every method made synchronous.

    Same constructor, methods, properties and exceptions as ``AsyncRestClient``;
    calls block and return the values directly. ``with RestClient().connection(...)``
    connects and disconnects.
    """
    def __init__(self, *, server: typing.Optional[str] = None, api_url: typing.Optional[str] = None, username: typing.Optional[str] = None, password: typing.Optional[str] = None, proxies: typing.Optional[dict] = None, **other) -> None:
        """Initialize asynchronous client instance.

        Parameters
        ----------
        server: str | None
            Address of the Hive instance.
        api_url: str | None
            Full API URL. If omitted it will be derived from ``server``.
        username: str | None
            User login name.
        password: str | None
            User password.
        proxies: dict | None
            Optional mapping with proxy configuration.
        other: dict
            Additional parameters forwarded to :class:`aiohttp.ClientSession`.
            The ``cert`` key may specify a certificate path or ``(cert, key)``
            tuple for TLS authentication. ``user_agent`` replaces the default
            User-Agent (``pypi/hexway-hive-api/<version>``).
        """
        ...

    @property
    def state(self) -> hexway_hive_api.rest.enums.ClientState:
        """Connection state: ``not_connected``, ``connected`` or ``disconnected``."""
        ...

    @property
    def server(self) -> typing.Optional[str]:
        """Server address given to the constructor or ``connect``."""
        ...

    @server.setter
    def server(self, value: typing.Optional[str]) -> None:
        ...

    @property
    def api_url(self) -> typing.Optional[str]:
        """API URL the requests go to (``scheme://host:port[/path]/api``)."""
        ...

    @api_url.setter
    def api_url(self, value: typing.Optional[str]) -> None:
        ...

    @property
    def username(self) -> typing.Optional[str]:
        """Login given to the constructor or ``connect``."""
        ...

    @username.setter
    def username(self, value: typing.Optional[str]) -> None:
        ...

    @property
    def cert(self) -> typing.Union[str, tuple[str, str], None]:
        """Client certificate (path or ``(cert, key)``) for TLS client authentication."""
        ...

    @cert.setter
    def cert(self, value: typing.Union[str, tuple[str, str], None]) -> None:
        ...

    class __connect_spec(typing_extensions.Protocol):
        def __call__(self, /, *, server: typing.Optional[str] = None, api_url: typing.Optional[str] = None, username: typing.Optional[str] = None, password: typing.Optional[str] = None, **other) -> None:
            """Log in to Hive (``POST /session``).

            Opens the client's own ``aiohttp`` session on the running event loop and
            logs in; the session cookie is kept for the following requests. A client
            that is connected already drops its local session first and logs in again
            on a new one. If the login fails, the session is closed again and the
            client is not connected. ``cert`` may be supplied in ``other`` for client
            TLS configuration.

            Raises:
                ServerNotFound: neither ``server`` nor ``api_url`` is known.
                RestConnectionError: ``username`` or ``password`` is missing, or Hive
                    cannot be reached (the :class:`TransportError` is the ``__cause__``).
                AuthenticationError: Hive refused the login (``status_code`` 401 for
                    wrong credentials, 403 for a blocked user).
                MfaRequiredError: the user needs an MFA token (not supported).

            Connecting, disconnecting and requests of one client must not overlap:
            lifecycle calls are not meant to run concurrently.
            """
            ...

        async def aio(self, /, *, server: typing.Optional[str] = None, api_url: typing.Optional[str] = None, username: typing.Optional[str] = None, password: typing.Optional[str] = None, **other) -> None:
            """Log in to Hive (``POST /session``).

            Opens the client's own ``aiohttp`` session on the running event loop and
            logs in; the session cookie is kept for the following requests. A client
            that is connected already drops its local session first and logs in again
            on a new one. If the login fails, the session is closed again and the
            client is not connected. ``cert`` may be supplied in ``other`` for client
            TLS configuration.

            Raises:
                ServerNotFound: neither ``server`` nor ``api_url`` is known.
                RestConnectionError: ``username`` or ``password`` is missing, or Hive
                    cannot be reached (the :class:`TransportError` is the ``__cause__``).
                AuthenticationError: Hive refused the login (``status_code`` 401 for
                    wrong credentials, 403 for a blocked user).
                MfaRequiredError: the user needs an MFA token (not supported).

            Connecting, disconnecting and requests of one client must not overlap:
            lifecycle calls are not meant to run concurrently.
            """
            ...

    connect: __connect_spec

    class __disconnect_spec(typing_extensions.Protocol):
        def __call__(self, /) -> bool:
            """Log out (``DELETE /session``) and close the client's session.

            The local session is closed even if the logout fails (an error answer or
            no answer is ignored). Calling it again, or before ``connect``, is safe
            and sends nothing.
            """
            ...

        async def aio(self, /) -> bool:
            """Log out (``DELETE /session``) and close the client's session.

            The local session is closed even if the logout fails (an error answer or
            no answer is ignored). Calling it again, or before ``connect``, is safe
            and sends nothing.
            """
            ...

    disconnect: __disconnect_spec

    class __connection_spec(typing_extensions.Protocol[SUPERSELF]):
        def __call__(self, /, **kwargs) -> synchronicity.combined_types.AsyncAndBlockingContextManager[SUPERSELF]:
            """Context manager: ``connect(**kwargs)`` on enter, ``disconnect()`` on exit (also on errors).

            ``async with`` on ``AsyncRestClient``, ``with`` on ``RestClient``.
            """
            ...

        def aio(self, /, **kwargs) -> typing.AsyncContextManager[SUPERSELF]:
            """Context manager: ``connect(**kwargs)`` on enter, ``disconnect()`` on exit (also on errors).

            ``async with`` on ``AsyncRestClient``, ``with`` on ``RestClient``.
            """
            ...

    connection: __connection_spec[typing_extensions.Self]

    @staticmethod
    def _make_ssl_context(cert: typing.Union[str, tuple[str, str]]) -> ssl.SSLContext:
        """Create SSL context from certificate chain."""
        ...

    @staticmethod
    def make_api_url_from(server: str, port: typing.Optional[int] = None) -> str:
        """Build API URL from server string.

        Parameters
        ----------
        server: str
            Server address in ``protocol://host[:port][/path]`` format.
        port: int | None
            Port to use when the URL has none (default: 443 for https, 80 for http).

        Returns
        -------
        str
            Full API endpoint URL.
        """
        ...

    class __get_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Retrieve project information."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Retrieve project information."""
            ...

    get_project: __get_project_spec

    class __get_project_pages_metadata_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Retrieve list of wiki pages for the given project."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Retrieve list of wiki pages for the given project."""
            ...

    get_project_pages_metadata: __get_project_pages_metadata_spec

    class __get_project_page_metadata_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_id: typing.Union[int, str]) -> dict[str, typing.Any]:
            """Retrieve wiki page metadata for the given project."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_id: typing.Union[int, str]) -> dict[str, typing.Any]:
            """Retrieve wiki page metadata for the given project."""
            ...

    get_project_page_metadata: __get_project_page_metadata_spec

    class __get_projects_spec(typing_extensions.Protocol):
        def __call__(self, /, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of projects that match ``filters``.

            ``filters`` is Hive's filter body as is (camelCase keys: ``search``, ``isArchived``,
            ``projectGroupIDs``, ``projectName``, ``data``, ...); ``None`` means all projects.
            ``params`` go to the query string: ``offset``, ``limit`` (``-1`` for all), ``order``.
            """
            ...

        async def aio(self, /, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of projects that match ``filters``.

            ``filters`` is Hive's filter body as is (camelCase keys: ``search``, ``isArchived``,
            ``projectGroupIDs``, ``projectName``, ``data``, ...); ``None`` means all projects.
            ``params`` go to the query string: ``offset``, ``limit`` (``-1`` for all), ``order``.
            """
            ...

    get_projects: __get_projects_spec

    class __get_project_templates_spec(typing_extensions.Protocol):
        def __call__(self, /, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of project templates.

            ``params`` go to the query string: ``offset``, ``limit``, ``search`` (in the name
            and the description).
            """
            ...

        async def aio(self, /, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of project templates.

            ``params`` go to the query string: ``offset``, ``limit``, ``search`` (in the name
            and the description).
            """
            ...

    get_project_templates: __get_project_templates_spec

    class __get_project_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one project template with its ``projectSchema``, ``checklists`` and ``wikiPages``."""
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one project template with its ``projectSchema``, ``checklists`` and ``wikiPages``."""
            ...

    get_project_template: __get_project_template_spec

    class __get_project_fields_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the custom project fields of all project templates (``name``, ``type``, ...)."""
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the custom project fields of all project templates (``name``, ``type``, ...)."""
            ...

    get_project_fields: __get_project_fields_spec

    class __get_file_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download raw file from project storage."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download raw file from project storage."""
            ...

    get_file: __get_file_spec

    class __get_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100) -> dict[str, typing.Any]:
            """Retrieve paginated issues list for the given project."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100) -> dict[str, typing.Any]:
            """Retrieve paginated issues list for the given project."""
            ...

    get_issues: __get_issues_spec

    class __get_users_spec(typing_extensions.Protocol):
        def __call__(self, /, **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return the users of Hive that match the filters in ``params`` (all without any).

            ``params`` go to the query string under Hive's names: ``search``, ``role``
            (``ADMIN``, ``EDITOR``, ``READONLY``), ``confirmed``, ``order``,
            ``createDateGte``, ``loginDateLte``, ... Booleans are sent as ``true``/``false``,
            ``None`` values are left out.
            """
            ...

        async def aio(self, /, **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return the users of Hive that match the filters in ``params`` (all without any).

            ``params`` go to the query string under Hive's names: ``search``, ``role``
            (``ADMIN``, ``EDITOR``, ``READONLY``), ``confirmed``, ``order``,
            ``createDateGte``, ``loginDateLte``, ... Booleans are sent as ``true``/``false``,
            ``None`` values are left out.
            """
            ...

    get_users: __get_users_spec

    class __get_user_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one user by id."""
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one user by id."""
            ...

    get_user: __get_user_spec

    class __get_me_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Return the logged-in user."""
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Return the logged-in user."""
            ...

    get_me: __get_me_spec

    class __get_groups_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Return the group tree the user can see: the root group with nested ``children``."""
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Return the group tree the user can see: the root group with nested ``children``."""
            ...

    get_groups: __get_groups_spec

    class __get_group_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one group by id, with its ``users`` and ``children``."""
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one group by id, with its ``users`` and ``children``."""
            ...

    get_group: __get_group_spec

    class __update_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update project fields while preserving existing ``data`` section."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update project fields while preserving existing ``data`` section."""
            ...

    update_project: __update_project_spec

    @staticmethod
    def _make_form(fields: dict) -> aiohttp.multipart.MultipartWriter:
        """Build a ``multipart/form-data`` body of plain text fields.

        Fields with ``None`` values are skipped; other values are sent as ``str(value)``.
        """
        ...

    class __update_issue_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update issue data within a project."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update issue data within a project."""
            ...

    update_issue: __update_issue_spec

    class __archive_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Move project to archive."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Move project to archive."""
            ...

    archive_project: __archive_project_spec

    class __activate_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Restore archived project."""
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Restore archived project."""
            ...

    activate_project: __activate_project_spec

    class __get_statuses_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return available issue statuses."""
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return available issue statuses."""
            ...

    get_statuses: __get_statuses_spec

    @property
    def proxies(self) -> typing.MutableMapping[str, str]:
        """Return proxy configuration."""
        ...

    @proxies.setter
    def proxies(self, proxies: dict) -> None:
        """Set proxy configuration for HTTP requests."""
        ...


def _async_client_of(client: RestClient) -> hexway_hive_api.clients.async_rest_client.AsyncRestClient:
    """The ``AsyncRestClient`` behind a ``RestClient`` (for tests and dev tooling only).

    Its HTTP session lives on synchronicity's event loop: never await its methods
    on another loop.
    """
    ...
