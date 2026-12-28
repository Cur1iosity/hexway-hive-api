import aiohttp.multipart
import hexway_hive_api.clients.async_rest_client
import hexway_hive_api.rest.enums
import synchronicity.combined_types
import typing
import typing_extensions
import uuid

SUPERSELF = typing.TypeVar("SUPERSELF", covariant=True)

class RestClient:
    """Blocking client for the Hive WebAPI.

    The same constructor, methods, properties and exceptions as AsyncRestClient,
    but every call blocks until Hive answers and returns the value.
    ``with RestClient().connection(...) as client:`` logs in, and logs out when
    the block ends.
    """
    def __init__(self, *, server: typing.Optional[str] = None, api_url: typing.Optional[str] = None, username: typing.Optional[str] = None, password: typing.Optional[str] = None, proxies: typing.Optional[dict] = None, **other) -> None:
        """Store the connection settings. Nothing is sent before ``connect``.

        Args:
            server: Hive address, ``http(s)://host[:port][/path]``.
            api_url: Full API URL, for a Hive whose API is not at ``<server>/api``.
            username: Login. A login without ``@`` gets ``@ro.ot`` appended.
            password: Password.
            proxies: HTTP proxies by scheme, e.g. ``{"https": "http://proxy:3128"}``.
            **other: ``cert`` (a path or a ``(cert, key)`` pair) for TLS client
                authentication, ``verify=False`` to skip certificate checks,
                ``user_agent`` (default ``pypi/hexway-hive-api/<version>``) and
                arguments of ``aiohttp.ClientSession``.
        """
        ...

    @property
    def state(self) -> hexway_hive_api.rest.enums.ClientState:
        """Connection state: ``not_connected``, ``connected`` or ``disconnected``."""
        ...

    @property
    def server(self) -> typing.Optional[str]:
        """Hive address from the constructor or ``connect``."""
        ...

    @server.setter
    def server(self, value: typing.Optional[str]) -> None:
        ...

    @property
    def api_url(self) -> typing.Optional[str]:
        """URL the requests go to: ``scheme://host:port[/path]/api``."""
        ...

    @api_url.setter
    def api_url(self, value: typing.Optional[str]) -> None:
        ...

    @property
    def username(self) -> typing.Optional[str]:
        """Login from the constructor or ``connect``."""
        ...

    @username.setter
    def username(self, value: typing.Optional[str]) -> None:
        ...

    @property
    def cert(self) -> typing.Union[str, tuple[str, str], None]:
        """Client certificate for TLS: a path or a ``(cert, key)`` pair."""
        ...

    @cert.setter
    def cert(self, value: typing.Union[str, tuple[str, str], None]) -> None:
        ...

    class __connect_spec(typing_extensions.Protocol[SUPERSELF]):
        def __call__(self, /, *, server: typing.Optional[str] = None, api_url: typing.Optional[str] = None, username: typing.Optional[str] = None, password: typing.Optional[str] = None, **other) -> SUPERSELF:
            """Log in to Hive and return the client.

            ``POST /session``. Opens an aiohttp session on the running event loop and
            keeps the session cookie for the next requests. Arguments not given here
            are taken from the constructor. On a connected client it logs in again on
            a new session. After a failed login the session is closed. Do not run
            ``connect``, ``disconnect`` and requests of one client at the same time.
            Returns the client itself, so ``client = RestClient().connect(...)``
            works.

            Args:
                server: Hive address, as in the constructor.
                api_url: Full API URL, as in the constructor.
                username: Login.
                password: Password.
                **other: The extra arguments the constructor takes.

            Raises:
                ServerNotFound: Neither ``server`` nor ``api_url`` is set.
                RestConnectionError: ``username`` or ``password`` is missing, or Hive
                    does not answer (the TransportError is the ``__cause__``).
                AuthenticationError: Hive refused the login: 401 for wrong
                    credentials, 403 for a blocked user.
                MfaRequiredError: The account needs an MFA code. The library cannot
                    log in with MFA.
            """
            ...

        async def aio(self, /, *, server: typing.Optional[str] = None, api_url: typing.Optional[str] = None, username: typing.Optional[str] = None, password: typing.Optional[str] = None, **other) -> SUPERSELF:
            """Log in to Hive and return the client.

            ``POST /session``. Opens an aiohttp session on the running event loop and
            keeps the session cookie for the next requests. Arguments not given here
            are taken from the constructor. On a connected client it logs in again on
            a new session. After a failed login the session is closed. Do not run
            ``connect``, ``disconnect`` and requests of one client at the same time.
            Returns the client itself, so ``client = RestClient().connect(...)``
            works.

            Args:
                server: Hive address, as in the constructor.
                api_url: Full API URL, as in the constructor.
                username: Login.
                password: Password.
                **other: The extra arguments the constructor takes.

            Raises:
                ServerNotFound: Neither ``server`` nor ``api_url`` is set.
                RestConnectionError: ``username`` or ``password`` is missing, or Hive
                    does not answer (the TransportError is the ``__cause__``).
                AuthenticationError: Hive refused the login: 401 for wrong
                    credentials, 403 for a blocked user.
                MfaRequiredError: The account needs an MFA code. The library cannot
                    log in with MFA.
            """
            ...

    connect: __connect_spec[typing_extensions.Self]

    class __disconnect_spec(typing_extensions.Protocol):
        def __call__(self, /) -> bool:
            """Log out and close the aiohttp session.

            ``DELETE /session``. Hive ends every session of the user, including other
            scripts and browsers. The local session is closed even when the logout
            fails. Called again, or before ``connect``, it sends nothing. Returns
            ``True``.
            """
            ...

        async def aio(self, /) -> bool:
            """Log out and close the aiohttp session.

            ``DELETE /session``. Hive ends every session of the user, including other
            scripts and browsers. The local session is closed even when the logout
            fails. Called again, or before ``connect``, it sends nothing. Returns
            ``True``.
            """
            ...

    disconnect: __disconnect_spec

    class __connection_spec(typing_extensions.Protocol[SUPERSELF]):
        def __call__(self, /, **kwargs) -> synchronicity.combined_types.AsyncAndBlockingContextManager[SUPERSELF]:
            """Stay connected for the length of a ``with`` block.

            Calls ``connect(**kwargs)`` on enter and ``disconnect()`` on exit, also
            when the block raises. ``async with`` on AsyncRestClient, ``with`` on
            RestClient.

            Args:
                **kwargs: Arguments of ``connect``.
            """
            ...

        def aio(self, /, **kwargs) -> typing.AsyncContextManager[SUPERSELF]:
            """Stay connected for the length of a ``with`` block.

            Calls ``connect(**kwargs)`` on enter and ``disconnect()`` on exit, also
            when the block raises. ``async with`` on AsyncRestClient, ``with`` on
            RestClient.

            Args:
                **kwargs: Arguments of ``connect``.
            """
            ...

    connection: __connection_spec[typing_extensions.Self]

    @staticmethod
    def make_api_url_from(server: str, port: typing.Optional[int] = None) -> str:
        """Build the API URL from a Hive address.

        ``https://hive.example.com`` gives ``https://hive.example.com:443/api``.

        Args:
            server: Hive address, ``http(s)://host[:port][/path]``.
            port: Port for an address without one. Default: 443 for https, 80
                for http.

        Raises:
            IncorrectServerUrl: No scheme or host, or a bad port.
        """
        ...

    class __get_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a project by id.

            ``GET /project/{projectId}``. The answer includes the custom fields
            (``data``) and their definitions (``projectSchema``).

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a project by id.

            ``GET /project/{projectId}``. The answer includes the custom fields
            (``data``) and their definitions (``projectSchema``).

            Args:
                project_id: Project UUID.
            """
            ...

    get_project: __get_project_spec

    class __get_project_dashboard_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return issue, port, node and user statistics for a project.

            ``GET /project/{projectId}/dashboard/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return issue, port, node and user statistics for a project.

            ``GET /project/{projectId}/dashboard/``.
            """
            ...

    get_project_dashboard: __get_project_dashboard_spec

    class __get_project_feed_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return a slice of a project's activity feed.

            ``GET /project/{projectId}/feed``. Use ``start`` and ``number`` for pagination.
            Filters include ``entityUuid``, ``entityId``, ``parentUuid`` and lists of
            ``userId``, ``action`` and ``entityType`` values.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return a slice of a project's activity feed.

            ``GET /project/{projectId}/feed``. Use ``start`` and ``number`` for pagination.
            Filters include ``entityUuid``, ``entityId``, ``parentUuid`` and lists of
            ``userId``, ``action`` and ``entityType`` values.
            """
            ...

    get_project_feed: __get_project_feed_spec

    class __ping_spec(typing_extensions.Protocol):
        def __call__(self, /) -> str:
            """Return Hive's liveness reply.

            ``GET /ping``.
            """
            ...

        async def aio(self, /) -> str:
            """Return Hive's liveness reply.

            ``GET /ping``.
            """
            ...

    ping: __ping_spec

    class __get_server_health_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Read readiness flags and task counts for the server.

            ``GET /health/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Read readiness flags and task counts for the server.

            ``GET /health/``.
            """
            ...

    get_server_health: __get_server_health_spec

    class __get_service_info_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Read the server's available authentication methods.

            ``GET /service/info/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Read the server's available authentication methods.

            ``GET /service/info/``.
            """
            ...

    get_service_info: __get_service_info_spec

    class __get_user_roles_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """List the server's built-in user roles and their permissions.

            ``GET /service/user_roles/``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """List the server's built-in user roles and their permissions.

            ``GET /service/user_roles/``.
            """
            ...

    get_user_roles: __get_user_roles_spec

    class __get_transport_protocols_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[str]:
            """List the transport protocol names recognized by the server.

            ``GET /transport-protocols/``.
            """
            ...

        async def aio(self, /) -> list[str]:
            """List the transport protocol names recognized by the server.

            ``GET /transport-protocols/``.
            """
            ...

    get_transport_protocols: __get_transport_protocols_spec

    class __get_system_settings_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Read the server's system-wide settings.

            ``GET /settings/system/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Read the server's system-wide settings.

            ``GET /settings/system/``.
            """
            ...

    get_system_settings: __get_system_settings_spec

    class __get_license_info_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Read the installed Hive license metadata.

            ``GET /license/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Read the installed Hive license metadata.

            ``GET /license/``.
            """
            ...

    get_license_info: __get_license_info_spec

    class __get_license_counters_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Read the current license usage counters.

            ``GET /license/counter/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Read the current license usage counters.

            ``GET /license/counter/``.
            """
            ...

    get_license_counters: __get_license_counters_spec

    class __calculate_cvss_spec(typing_extensions.Protocol):
        def __call__(self, /, vector: str) -> dict[str, typing.Any]:
            """Calculate the scores for a CVSS vector.

            ``POST /cvss``. Returns Hive's ``cvssScore`` and ``totalScore``.
            """
            ...

        async def aio(self, /, vector: str) -> dict[str, typing.Any]:
            """Calculate the scores for a CVSS vector.

            ``POST /cvss``. Returns Hive's ``cvssScore`` and ``totalScore``.
            """
            ...

    calculate_cvss: __calculate_cvss_spec

    class __upload_license_spec(typing_extensions.Protocol):
        def __call__(self, /, filename: str, content: bytes) -> None:
            """Upload a license file using Hive's multipart license field.

            ``POST /license/``.
            """
            ...

        async def aio(self, /, filename: str, content: bytes) -> None:
            """Upload a license file using Hive's multipart license field.

            ``POST /license/``.
            """
            ...

    upload_license: __upload_license_spec

    class __delete_license_spec(typing_extensions.Protocol):
        def __call__(self, /) -> None:
            """Remove the installed license. Hive documents this operation as irreversible.

            ``DELETE /license/``.
            """
            ...

        async def aio(self, /) -> None:
            """Remove the installed license. Hive documents this operation as irreversible.

            ``DELETE /license/``.
            """
            ...

    delete_license: __delete_license_spec

    class __get_expired_license_counters_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Read counters through Hive's expired-license route.

            ``GET /license/counter/expired/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Read counters through Hive's expired-license route.

            ``GET /license/counter/expired/``.
            """
            ...

    get_expired_license_counters: __get_expired_license_counters_spec

    class __get_ldap_settings_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Read the current LDAP authentication settings.

            ``GET /service/ldap/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Read the current LDAP authentication settings.

            ``GET /service/ldap/``.
            """
            ...

    get_ldap_settings: __get_ldap_settings_spec

    class __create_ldap_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Configure LDAP authentication using Hive's settings object.

            ``POST /service/ldap/``.
            """
            ...

        async def aio(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Configure LDAP authentication using Hive's settings object.

            ``POST /service/ldap/``.
            """
            ...

    create_ldap_settings: __create_ldap_settings_spec

    class __update_ldap_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update LDAP settings. Include the required connection and bind fields.

            ``PATCH /service/ldap/``.
            """
            ...

        async def aio(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update LDAP settings. Include the required connection and bind fields.

            ``PATCH /service/ldap/``.
            """
            ...

    update_ldap_settings: __update_ldap_settings_spec

    class __delete_ldap_settings_spec(typing_extensions.Protocol):
        def __call__(self, /) -> None:
            """Remove the LDAP authentication configuration.

            ``DELETE /service/ldap/``.
            """
            ...

        async def aio(self, /) -> None:
            """Remove the LDAP authentication configuration.

            ``DELETE /service/ldap/``.
            """
            ...

    delete_ldap_settings: __delete_ldap_settings_spec

    class __test_ldap_connection_spec(typing_extensions.Protocol):
        def __call__(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Ask Hive to test a supplied LDAP configuration.

            ``POST /service/ldap/test/``.
            """
            ...

        async def aio(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Ask Hive to test a supplied LDAP configuration.

            ``POST /service/ldap/test/``.
            """
            ...

    test_ldap_connection: __test_ldap_connection_spec

    class __get_oidc_configs_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """List the OpenID Connect configurations.

            ``GET /service/oidc/``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """List the OpenID Connect configurations.

            ``GET /service/oidc/``.
            """
            ...

    get_oidc_configs: __get_oidc_configs_spec

    class __create_oidc_config_spec(typing_extensions.Protocol):
        def __call__(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an OpenID Connect configuration and return it.

            ``POST /service/oidc/``. Hive 2026.12.2 and newer require ``provider``, ``url``, ``realm``,
            ``scope``, ``clientID``, ``clientName``, ``clientSecret``, ``loginAttribute``,
            ``emailAttribute``, ``firstNameAttribute``, ``lastNameAttribute``,
            ``groupsAttribute`` and ``mappedGroups`` (400 names the first one missing).
            """
            ...

        async def aio(self, /, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an OpenID Connect configuration and return it.

            ``POST /service/oidc/``. Hive 2026.12.2 and newer require ``provider``, ``url``, ``realm``,
            ``scope``, ``clientID``, ``clientName``, ``clientSecret``, ``loginAttribute``,
            ``emailAttribute``, ``firstNameAttribute``, ``lastNameAttribute``,
            ``groupsAttribute`` and ``mappedGroups`` (400 names the first one missing).
            """
            ...

    create_oidc_config: __create_oidc_config_spec

    class __get_oidc_config_spec(typing_extensions.Protocol):
        def __call__(self, /, config_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read one OpenID Connect configuration by UUID.

            ``GET /service/oidc/{configID}/``.
            """
            ...

        async def aio(self, /, config_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read one OpenID Connect configuration by UUID.

            ``GET /service/oidc/{configID}/``.
            """
            ...

    get_oidc_config: __get_oidc_config_spec

    class __update_oidc_config_spec(typing_extensions.Protocol):
        def __call__(self, /, config_id: typing.Union[str, uuid.UUID], config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update an OpenID Connect configuration by UUID.

            ``PATCH /service/oidc/{configID}/``.
            """
            ...

        async def aio(self, /, config_id: typing.Union[str, uuid.UUID], config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update an OpenID Connect configuration by UUID.

            ``PATCH /service/oidc/{configID}/``.
            """
            ...

    update_oidc_config: __update_oidc_config_spec

    class __delete_oidc_config_spec(typing_extensions.Protocol):
        def __call__(self, /, config_id: typing.Union[str, uuid.UUID]) -> None:
            """Remove an OpenID Connect configuration by UUID.

            ``DELETE /service/oidc/{configID}/``.
            """
            ...

        async def aio(self, /, config_id: typing.Union[str, uuid.UUID]) -> None:
            """Remove an OpenID Connect configuration by UUID.

            ``DELETE /service/oidc/{configID}/``.
            """
            ...

    delete_oidc_config: __delete_oidc_config_spec

    class __get_oidc_defaults_spec(typing_extensions.Protocol):
        def __call__(self, /, provider: str, url: typing.Optional[str] = None, realm: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Read attribute and URL defaults for an OpenID Connect provider.

            ``GET /service/oidc/{provider}/defaults/``.
            """
            ...

        async def aio(self, /, provider: str, url: typing.Optional[str] = None, realm: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Read attribute and URL defaults for an OpenID Connect provider.

            ``GET /service/oidc/{provider}/defaults/``.
            """
            ...

    get_oidc_defaults: __get_oidc_defaults_spec

    class __test_oidc_connection_spec(typing_extensions.Protocol):
        def __call__(self, /, provider: str, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Ask Hive to check reachability of the supplied OpenID Connect provider URLs.

            ``POST /service/oidc/{provider}/test_connect/``.
            """
            ...

        async def aio(self, /, provider: str, config: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Ask Hive to check reachability of the supplied OpenID Connect provider URLs.

            ``POST /service/oidc/{provider}/test_connect/``.
            """
            ...

    test_oidc_connection: __test_oidc_connection_spec

    class __update_system_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, settings: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update Hive's system-wide settings and return the resulting object.

            ``PATCH /settings/system/``.
            """
            ...

        async def aio(self, /, settings: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update Hive's system-wide settings and return the resulting object.

            ``PATCH /settings/system/``.
            """
            ...

    update_system_settings: __update_system_settings_spec

    class __enroll_user_mfa_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Start MFA enrollment for a user and return enrollment details.

            ``POST /user/{userId}/mfa/``.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Start MFA enrollment for a user and return enrollment details.

            ``POST /user/{userId}/mfa/``.
            """
            ...

    enroll_user_mfa: __enroll_user_mfa_spec

    class __confirm_user_mfa_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID], mfa_token: str) -> None:
            """Confirm MFA enrollment using a code supplied by the authenticator.

            ``POST /user/{userId}/mfa/confirm/``.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID], mfa_token: str) -> None:
            """Confirm MFA enrollment using a code supplied by the authenticator.

            ``POST /user/{userId}/mfa/confirm/``.
            """
            ...

    confirm_user_mfa: __confirm_user_mfa_spec

    class __remove_user_mfa_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID]) -> None:
            """Remove MFA enrollment for the user identified by UUID.

            ``DELETE /user/{userId}/mfa/``.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID]) -> None:
            """Remove MFA enrollment for the user identified by UUID.

            ``DELETE /user/{userId}/mfa/``.
            """
            ...

    remove_user_mfa: __remove_user_mfa_spec

    class __get_project_tasks_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """List saved tasks in a project.

            ``GET /project/{projectId}/tasks``. Use ``start`` and ``number`` for pagination.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """List saved tasks in a project.

            ``GET /project/{projectId}/tasks``. Use ``start`` and ``number`` for pagination.
            """
            ...

    get_project_tasks: __get_project_tasks_spec

    class __get_project_task_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return the current state and metadata of a saved project task.

            ``GET /project/{projectId}/tasks/{taskId}``. Use the ``taskId`` from
            ``get_project_tasks()``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return the current state and metadata of a saved project task.

            ``GET /project/{projectId}/tasks/{taskId}``. Use the ``taskId`` from
            ``get_project_tasks()``.
            """
            ...

    get_project_task: __get_project_task_spec

    class __get_project_task_result_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download the available result of a project task as bytes.

            ``GET /project/{projectId}/tasks/{taskId}/result/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download the available result of a project task as bytes.

            ``GET /project/{projectId}/tasks/{taskId}/result/``.
            """
            ...

    get_project_task_result: __get_project_task_result_spec

    class __get_project_users_timeline_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return project permission history and latest activity by user UUID.

            ``GET /project/{projectId}/users/timeline/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return project permission history and latest activity by user UUID.

            ``GET /project/{projectId}/users/timeline/``.
            """
            ...

    get_project_users_timeline: __get_project_users_timeline_spec

    class __get_project_pages_metadata_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the wiki pages of a project.

            ``GET /project/{projectId}/description``. Each page has ``_id`` (its graph
            node id), ``name``, ``order`` and ``uuid``.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the wiki pages of a project.

            ``GET /project/{projectId}/description``. Each page has ``_id`` (its graph
            node id), ``name``, ``order`` and ``uuid``.

            Args:
                project_id: Project UUID.
            """
            ...

    get_project_pages_metadata: __get_project_pages_metadata_spec

    class __get_project_pages_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of wiki page metadata for a project.

            ``POST /project/{projectId}/description/list/``. The answer includes
            ``items``, ``totalCount``, ``offset`` and ``hasNext``.

            Args:
                project_id: Project UUID.
                filters: Hive's filter body. Use ``findFilter`` to search names and page text.
                **params: Query parameters: ``offset``, ``limit`` and ``order`` (``asc`` or ``desc``).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of wiki page metadata for a project.

            ``POST /project/{projectId}/description/list/``. The answer includes
            ``items``, ``totalCount``, ``offset`` and ``hasNext``.

            Args:
                project_id: Project UUID.
                filters: Hive's filter body. Use ``findFilter`` to search names and page text.
                **params: Query parameters: ``offset``, ``limit`` and ``order`` (``asc`` or ``desc``).
            """
            ...

    get_project_pages: __get_project_pages_spec

    class __get_project_page_metadata_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_id: typing.Union[int, str]) -> dict[str, typing.Any]:
            """Return a graph node of a project, such as a wiki page or an issue.

            ``GET /project/{projectId}/graph/nodes/{nodeId}``. The fields depend on the
            node type.

            Args:
                project_id: Project UUID.
                node_id: Graph node id, an integer (``_id`` of a wiki page, ``id`` of
                    an issue).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_id: typing.Union[int, str]) -> dict[str, typing.Any]:
            """Return a graph node of a project, such as a wiki page or an issue.

            ``GET /project/{projectId}/graph/nodes/{nodeId}``. The fields depend on the
            node type.

            Args:
                project_id: Project UUID.
                node_id: Graph node id, an integer (``_id`` of a wiki page, ``id`` of
                    an issue).
            """
            ...

    get_project_page_metadata: __get_project_page_metadata_spec

    class __get_graph_hosts_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the hosts of a project's graph.

            ``GET /project/{projectId}/graph/paginated/``. The answer is ``{"items",
            "totalCount", "offset", "hasNext"}``. Each item is a host: an IP with its
            ``hostnames``, ``ports``, ``tags``, ``notes``, ``files`` and ``issueCount``,
            or a hostname that has no IP (``ip`` is ``""``).

            Args:
                project_id: Project UUID.
                **params: Query parameters: ``start`` (the zero-based offset) and
                    ``number`` (the page size, 1..200).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the hosts of a project's graph.

            ``GET /project/{projectId}/graph/paginated/``. The answer is ``{"items",
            "totalCount", "offset", "hasNext"}``. Each item is a host: an IP with its
            ``hostnames``, ``ports``, ``tags``, ``notes``, ``files`` and ``issueCount``,
            or a hostname that has no IP (``ip`` is ``""``).

            Args:
                project_id: Project UUID.
                **params: Query parameters: ``start`` (the zero-based offset) and
                    ``number`` (the page size, 1..200).
            """
            ...

    get_graph_hosts: __get_graph_hosts_spec

    class __search_graph_hosts_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], search: str, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the hosts of a project's graph that match a search expression.

            ``POST /project/{projectId}/graph/search/paginated/``. The answer is that of
            ``get_graph_hosts()`` plus ``ipTotalCount``, ``portTotalCount`` and
            ``hostnameTotalCount``.

            Args:
                project_id: Project UUID.
                search: Hive's search expression, e.g. ``ip == 10.0.0.0/24 and port ==
                    443``: ``field == value`` (also ``!=``, ``<``, ``in [..]``) joined
                    by ``and``, ``or`` and ``not``; ``%`` is a wildcard inside quotes.
                    The fields are ``ip``, ``hostname``, ``port``, ``service``,
                    ``protocol``, ``tag``, ``note`` and ``addrtype``. Plain text, a
                    syntax error and an unknown field are a 403, a 400 and a 403.
                **params: Query parameters: ``start`` and ``number``, as in
                    ``get_graph_hosts()``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], search: str, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the hosts of a project's graph that match a search expression.

            ``POST /project/{projectId}/graph/search/paginated/``. The answer is that of
            ``get_graph_hosts()`` plus ``ipTotalCount``, ``portTotalCount`` and
            ``hostnameTotalCount``.

            Args:
                project_id: Project UUID.
                search: Hive's search expression, e.g. ``ip == 10.0.0.0/24 and port ==
                    443``: ``field == value`` (also ``!=``, ``<``, ``in [..]``) joined
                    by ``and``, ``or`` and ``not``; ``%`` is a wildcard inside quotes.
                    The fields are ``ip``, ``hostname``, ``port``, ``service``,
                    ``protocol``, ``tag``, ``note`` and ``addrtype``. Plain text, a
                    syntax error and an unknown field are a 403, a 400 and a 403.
                **params: Query parameters: ``start`` and ``number``, as in
                    ``get_graph_hosts()``.
            """
            ...

    search_graph_hosts: __search_graph_hosts_spec

    class __get_graph_nodes_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_ids: list[int]) -> list[dict[str, typing.Any]]:
            """Return several graph nodes of a project in one request.

            ``POST /project/{projectId}/graph/nodes/get-multiple/``. The same nodes as
            ``get_project_page_metadata()``, in the order of ``node_ids``.

            Args:
                project_id: Project UUID.
                node_ids: Graph node ids. An empty list is a 400, an unknown id a 404.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_ids: list[int]) -> list[dict[str, typing.Any]]:
            """Return several graph nodes of a project in one request.

            ``POST /project/{projectId}/graph/nodes/get-multiple/``. The same nodes as
            ``get_project_page_metadata()``, in the order of ``node_ids``.

            Args:
                project_id: Project UUID.
                node_ids: Graph node ids. An empty list is a 400, an unknown id a 404.
            """
            ...

    get_graph_nodes: __get_graph_nodes_spec

    class __get_graph_node_by_uuid_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a stored graph node by UUID, with fields specific to its type.

            ``GET /project/{projectId}/graph/nodes/uuid/{nodeId}``. Use the node's
            ``uuid``, for example from ``get_graph_hosts()`` or ``get_graph_apps()``.
            An unknown UUID raises ``HiveRestError`` with status 404.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a stored graph node by UUID, with fields specific to its type.

            ``GET /project/{projectId}/graph/nodes/uuid/{nodeId}``. Use the node's
            ``uuid``, for example from ``get_graph_hosts()`` or ``get_graph_apps()``.
            An unknown UUID raises ``HiveRestError`` with status 404.
            """
            ...

    get_graph_node_by_uuid: __get_graph_node_by_uuid_spec

    class __get_graph_node_neighbors_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return the nodes and the relationships around a graph node.

            ``GET /project/{projectId}/graph/nodes/uuid/{nodeId}/neighbors/``. The answer is
            ``{"nodes", "relationships"}``: a node has ``id``, ``label`` and ``properties``,
            a relationship ``id``, ``start``, ``end`` (node ids), ``type`` and
            ``properties``. Works for hosts, hostnames, ports and issues; an application
            or URI node is refused (404).

            Args:
                project_id: Project UUID.
                node_uuid: UUID of the node, e.g. ``uuid`` of a host in ``get_graph_hosts()``.
                **params: Query parameters: ``depth`` (hops to follow; without it Hive
                    uses 2, ``0`` gives the node alone).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return the nodes and the relationships around a graph node.

            ``GET /project/{projectId}/graph/nodes/uuid/{nodeId}/neighbors/``. The answer is
            ``{"nodes", "relationships"}``: a node has ``id``, ``label`` and ``properties``,
            a relationship ``id``, ``start``, ``end`` (node ids), ``type`` and
            ``properties``. Works for hosts, hostnames, ports and issues; an application
            or URI node is refused (404).

            Args:
                project_id: Project UUID.
                node_uuid: UUID of the node, e.g. ``uuid`` of a host in ``get_graph_hosts()``.
                **params: Query parameters: ``depth`` (hops to follow; without it Hive
                    uses 2, ``0`` gives the node alone).
            """
            ...

    get_graph_node_neighbors: __get_graph_node_neighbors_spec

    class __get_graph_node_counts_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], label: str) -> list[dict[str, typing.Any]]:
            """Return the project's graph counts grouped by the requested attribute.

            ``GET /project/{projectId}/graph/nodes/info``. Each row has a ``label``
            value and its ``count``. IP and hostname rows also include a graph ``id``.

            Args:
                project_id: Project UUID.
                label: Grouping attribute such as ``ip``, ``hostname``, ``service`` or ``port``.
                    Hive returns HTTP 400 for an unsupported attribute.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], label: str) -> list[dict[str, typing.Any]]:
            """Return the project's graph counts grouped by the requested attribute.

            ``GET /project/{projectId}/graph/nodes/info``. Each row has a ``label``
            value and its ``count``. IP and hostname rows also include a graph ``id``.

            Args:
                project_id: Project UUID.
                label: Grouping attribute such as ``ip``, ``hostname``, ``service`` or ``port``.
                    Hive returns HTTP 400 for an unsupported attribute.
            """
            ...

    get_graph_node_counts: __get_graph_node_counts_spec

    class __get_graph_credentials_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List the project's stored credential records.

            ``GET /project/{projectId}/graph/nodes/credentials/``. Hive includes the
            stored ``value`` in each record.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List the project's stored credential records.

            ``GET /project/{projectId}/graph/nodes/credentials/``. Hive includes the
            stored ``value`` in each record.
            """
            ...

    get_graph_credentials: __get_graph_credentials_spec

    class __create_graph_credentials_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], credentials: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Store credential records in the project graph and return the created records.

            ``POST /project/{projectId}/graph/nodes/credentials/``. Each record uses
            Hive's fields, including ``type`` and ``value``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], credentials: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Store credential records in the project graph and return the created records.

            ``POST /project/{projectId}/graph/nodes/credentials/``. Each record uses
            Hive's fields, including ``type`` and ``value``.
            """
            ...

    create_graph_credentials: __create_graph_credentials_spec

    class __parse_graph_credentials_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], settings: dict[str, typing.Any]) -> list[dict[str, typing.Any]]:
            """Parse text into credential records for a project import preview.

            ``POST /project/{projectId}/graph/nodes/credentials/custom/parse``. Pass
            Hive's ``columns``, ``rowSep``, ``columnSep``, ``data`` and ``type`` fields.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], settings: dict[str, typing.Any]) -> list[dict[str, typing.Any]]:
            """Parse text into credential records for a project import preview.

            ``POST /project/{projectId}/graph/nodes/credentials/custom/parse``. Pass
            Hive's ``columns``, ``rowSep``, ``columnSep``, ``data`` and ``type`` fields.
            """
            ...

    parse_graph_credentials: __parse_graph_credentials_spec

    class __get_graph_apps_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the applications of a project's graph.

            ``GET /project/{projectId}/graph/apps/``. Each has ``id``, ``uuid``, ``name``,
            ``appType``, ``parentId`` (the port node it runs on), ``parentPort``,
            ``hostnames``, ``creatorUuid`` and ``postTime``. An application created through
            its own endpoint has ``None`` in ``appType``, ``parentId`` and ``parentPort``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the applications of a project's graph.

            ``GET /project/{projectId}/graph/apps/``. Each has ``id``, ``uuid``, ``name``,
            ``appType``, ``parentId`` (the port node it runs on), ``parentPort``,
            ``hostnames``, ``creatorUuid`` and ``postTime``. An application created through
            its own endpoint has ``None`` in ``appType``, ``parentId`` and ``parentPort``.
            """
            ...

    get_graph_apps: __get_graph_apps_spec

    class __get_graph_app_requests_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_id: int) -> list[dict[str, typing.Any]]:
            """Return the URIs of an application with their requests.

            ``GET /project/{projectId}/graph/apps/{appId}/requests``. One item per request
            (``uri``, ``method``, ``responseCode``, ``requestId``, ``hasNotes``), and one
            item with ``hasRequests`` false for a URI that has none.

            Args:
                project_id: Project UUID.
                app_id: Graph id of the application (``id`` in ``get_graph_apps()``).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_id: int) -> list[dict[str, typing.Any]]:
            """Return the URIs of an application with their requests.

            ``GET /project/{projectId}/graph/apps/{appId}/requests``. One item per request
            (``uri``, ``method``, ``responseCode``, ``requestId``, ``hasNotes``), and one
            item with ``hasRequests`` false for a URI that has none.

            Args:
                project_id: Project UUID.
                app_id: Graph id of the application (``id`` in ``get_graph_apps()``).
            """
            ...

    get_graph_app_requests: __get_graph_app_requests_spec

    class __create_graph_app_uris_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_id: int, uris: typing.Iterable[str]) -> list[dict[str, typing.Any]]:
            """Add URI records to the application identified by its integer graph ID.

            ``POST /project/{projectId}/graph/apps/{appId}/uris``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_id: int, uris: typing.Iterable[str]) -> list[dict[str, typing.Any]]:
            """Add URI records to the application identified by its integer graph ID.

            ``POST /project/{projectId}/graph/apps/{appId}/uris``.
            """
            ...

    create_graph_app_uris: __create_graph_app_uris_spec

    class __get_graph_app_uri_requests_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_id: int, uri_id: int) -> list[dict[str, typing.Any]]:
            """List stored request summaries for one URI. Use the integer application and URI IDs.

            ``GET /project/{projectId}/graph/apps/{appId}/uris/{uriId}/requests``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_id: int, uri_id: int) -> list[dict[str, typing.Any]]:
            """List stored request summaries for one URI. Use the integer application and URI IDs.

            ``GET /project/{projectId}/graph/apps/{appId}/uris/{uriId}/requests``.
            """
            ...

    get_graph_app_uri_requests: __get_graph_app_uri_requests_spec

    class __create_graph_app_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Create an application in the project graph and return it.

            ``POST /project/{projectId}/graph/apps/``. The answer holds ``id``,
            ``uuid``, ``name`` and ``hostnames``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Create an application in the project graph and return it.

            ``POST /project/{projectId}/graph/apps/``. The answer holds ``id``,
            ``uuid``, ``name`` and ``hostnames``.
            """
            ...

    create_graph_app: __create_graph_app_spec

    class __delete_graph_app_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an application by its UUID and return it.

            ``DELETE /project/{projectId}/graph/apps/{appUuid}/``. Its URIs, categories
            and saved requests go with it, and so do the links between its URIs and the
            project's checklist items and issues; those stay.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an application by its UUID and return it.

            ``DELETE /project/{projectId}/graph/apps/{appUuid}/``. Its URIs, categories
            and saved requests go with it, and so do the links between its URIs and the
            project's checklist items and issues; those stay.
            """
            ...

    delete_graph_app: __delete_graph_app_spec

    class __get_graph_app_categories_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return the categories of an application as a tree.

            ``GET /project/{projectId}/graph/apps/{appUuid}/category/``. Top-level
            categories only, each with its ``children``. A category has ``uuid``,
            integer ``id``, ``name``, ``postTime``, ``userUuid`` and ``uriCount``.

            Args:
                project_id: Project UUID.
                app_uuid: Application UUID (``uuid`` in ``get_graph_apps()``).
                **params: Query parameters: ``search`` (a part of the name, case-insensitive;
                    nested categories are found too).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return the categories of an application as a tree.

            ``GET /project/{projectId}/graph/apps/{appUuid}/category/``. Top-level
            categories only, each with its ``children``. A category has ``uuid``,
            integer ``id``, ``name``, ``postTime``, ``userUuid`` and ``uriCount``.

            Args:
                project_id: Project UUID.
                app_uuid: Application UUID (``uuid`` in ``get_graph_apps()``).
                **params: Query parameters: ``search`` (a part of the name, case-insensitive;
                    nested categories are found too).
            """
            ...

    get_graph_app_categories: __get_graph_app_categories_spec

    class __create_graph_app_category_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], name: str, *, parent_uuid: typing.Union[str, uuid.UUID, None] = None) -> dict[str, typing.Any]:
            """Add a category to an application and return it.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/``. Names are
            unique in the application. Pass ``parent_uuid`` to nest the new category
            below another one.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], name: str, *, parent_uuid: typing.Union[str, uuid.UUID, None] = None) -> dict[str, typing.Any]:
            """Add a category to an application and return it.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/``. Names are
            unique in the application. Pass ``parent_uuid`` to nest the new category
            below another one.
            """
            ...

    create_graph_app_category: __create_graph_app_category_spec

    class __update_graph_app_category_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuid: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Rename a category of an application and return it.

            ``PATCH /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/``.
            Only the name changes: the category keeps its URIs and its place in the tree.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuid: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Rename a category of an application and return it.

            ``PATCH /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/``.
            Only the name changes: the category keeps its URIs and its place in the tree.
            """
            ...

    update_graph_app_category: __update_graph_app_category_spec

    class __delete_graph_app_category_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a category of an application and return it.

            ``DELETE /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/``.
            Categories nested below it are deleted too. The URIs stay, without a category.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a category of an application and return it.

            ``DELETE /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/``.
            Categories nested below it are deleted too. The URIs stay, without a category.
            """
            ...

    delete_graph_app_category: __delete_graph_app_category_spec

    class __link_graph_app_uri_categories_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Link URIs of an application to categories: every URI to every category.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/link/uri/bulk/``.
            Returns ``{"categoryCount", "uriCount", "relationshipsCount"}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Link URIs of an application to categories: every URI to every category.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/link/uri/bulk/``.
            Returns ``{"categoryCount", "uriCount", "relationshipsCount"}``.
            """
            ...

    link_graph_app_uri_categories: __link_graph_app_uri_categories_spec

    class __unlink_graph_app_uri_categories_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Remove the links between URIs and categories of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/unlink/uri/bulk/``.
            Returns the same counts as ``link_graph_app_uri_categories()``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Remove the links between URIs and categories of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/unlink/uri/bulk/``.
            Returns the same counts as ``link_graph_app_uri_categories()``.
            """
            ...

    unlink_graph_app_uri_categories: __unlink_graph_app_uri_categories_spec

    class __get_graph_app_category_uris_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuid: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the URIs linked to a category of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/uris/``.
            The answer is ``{"items", "totalCount", "hasNext"}`` with the items of
            ``get_graph_app_uris()``.

            Args:
                offset: Number of URIs to skip.
                limit: Page size.
                filters: The filter body of ``get_graph_app_uris()``.
                **params: More query parameters: ``order`` (a field name, ``-fullPath``
                    for descending).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], category_uuid: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the URIs linked to a category of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/uris/``.
            The answer is ``{"items", "totalCount", "hasNext"}`` with the items of
            ``get_graph_app_uris()``.

            Args:
                offset: Number of URIs to skip.
                limit: Page size.
                filters: The filter body of ``get_graph_app_uris()``.
                **params: More query parameters: ``order`` (a field name, ``-fullPath``
                    for descending).
            """
            ...

    get_graph_app_category_uris: __get_graph_app_category_uris_spec

    class __get_graph_app_uris_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the URIs of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/flat/``. The answer is
            ``{"items", "totalCount", "hasNext"}``. An item has ``uuid``, integer ``id``,
            ``uri`` (the last path segment), ``fullPath``, ``method``, ``status``,
            ``source`` (``manually`` or the import tool), ``detail``, ``contentType``,
            ``postTime``, ``relevant`` and the counts ``checklistCount`` and
            ``checklistDoneCount``.

            Args:
                offset: Number of URIs to skip.
                limit: Page size.
                filters: Hive's filter body, sent as is: ``findFilter``, ``uri``,
                    ``fullPath`` and ``detail`` (strings); ``method``, ``status``,
                    ``source``, ``contentType`` and ``postTime`` (lists); and
                    ``checklistState``, a string: ``not_assigned`` (no checklist),
                    ``all_not_done``, ``all_done`` or ``not_all_done``. ``None`` gives all
                    URIs.
                **params: More query parameters: ``order`` (a field name, ``-fullPath``
                    for descending), ``parentUriUuid`` (only the URIs below that URI in
                    the tree, and that URI) and ``uncategorized``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the URIs of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/flat/``. The answer is
            ``{"items", "totalCount", "hasNext"}``. An item has ``uuid``, integer ``id``,
            ``uri`` (the last path segment), ``fullPath``, ``method``, ``status``,
            ``source`` (``manually`` or the import tool), ``detail``, ``contentType``,
            ``postTime``, ``relevant`` and the counts ``checklistCount`` and
            ``checklistDoneCount``.

            Args:
                offset: Number of URIs to skip.
                limit: Page size.
                filters: Hive's filter body, sent as is: ``findFilter``, ``uri``,
                    ``fullPath`` and ``detail`` (strings); ``method``, ``status``,
                    ``source``, ``contentType`` and ``postTime`` (lists); and
                    ``checklistState``, a string: ``not_assigned`` (no checklist),
                    ``all_not_done``, ``all_done`` or ``not_all_done``. ``None`` gives all
                    URIs.
                **params: More query parameters: ``order`` (a field name, ``-fullPath``
                    for descending), ``parentUriUuid`` (only the URIs below that URI in
                    the tree, and that URI) and ``uncategorized``.
            """
            ...

    get_graph_app_uris: __get_graph_app_uris_spec

    class __get_graph_app_uri_tree_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], *, uncategorized_only: bool = False) -> list[dict[str, typing.Any]]:
            """Return the URIs of an application as a tree of path segments.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uris/tree/``. Each node has
            the fields of a ``get_graph_app_uris()`` item plus ``children``. There is a
            node per path segment: ``uri`` is the segment, ``fullPath`` the whole path. A
            segment that is not a saved URI (``/api`` of ``/api/users``) has ``relevant``
            false and ``source`` ``None``.

            Args:
                uncategorized_only: Leave out the URIs that are in a category.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], *, uncategorized_only: bool = False) -> list[dict[str, typing.Any]]:
            """Return the URIs of an application as a tree of path segments.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uris/tree/``. Each node has
            the fields of a ``get_graph_app_uris()`` item plus ``children``. There is a
            node per path segment: ``uri`` is the segment, ``fullPath`` the whole path. A
            segment that is not a saved URI (``/api`` of ``/api/users``) has ``relevant``
            false and ``source`` ``None``.

            Args:
                uncategorized_only: Leave out the URIs that are in a category.
            """
            ...

    get_graph_app_uri_tree: __get_graph_app_uri_tree_spec

    class __get_graph_app_uri_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one URI of an application with its saved requests.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/``. Besides
            the fields of a ``get_graph_app_uris()`` item: the counts ``requestCount``,
            ``checklistCount``, ``issueCount`` and ``categoryCount``, and ``requests``.
            A saved request has ``uuid``, ``order``, the ``request`` and ``response``
            texts and the flags ``requestCutted`` and ``responseCutted``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return one URI of an application with its saved requests.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/``. Besides
            the fields of a ``get_graph_app_uris()`` item: the counts ``requestCount``,
            ``checklistCount``, ``issueCount`` and ``categoryCount``, and ``requests``.
            A saved request has ``uuid``, ``order``, the ``request`` and ``response``
            texts and the flags ``requestCutted`` and ``responseCutted``.
            """
            ...

    get_graph_app_uri: __get_graph_app_uri_spec

    class __update_graph_app_uri_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Edit a URI of an application and return it.

            ``PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/``.
            ``changes`` takes ``method``, ``status`` (the response code), ``source``,
            ``detail`` and ``contentType``; fields left out keep their values. Saved
            requests are changed with the ``*_graph_app_uri_request`` methods.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Edit a URI of an application and return it.

            ``PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/``.
            ``changes`` takes ``method``, ``status`` (the response code), ``source``,
            ``detail`` and ``contentType``; fields left out keep their values. Saved
            requests are changed with the ``*_graph_app_uri_request`` methods.
            """
            ...

    update_graph_app_uri: __update_graph_app_uri_spec

    class __delete_graph_app_uris_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Delete URIs of an application by their UUIDs and return them.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/delete/bulk/``. The
            URIs below a deleted one in the tree go with it.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Delete URIs of an application by their UUIDs and return them.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/delete/bulk/``. The
            URIs below a deleted one in the tree go with it.
            """
            ...

    delete_graph_app_uris: __delete_graph_app_uris_spec

    class __create_graph_app_uri_request_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], request: str, response: str) -> dict[str, typing.Any]:
            """Save an HTTP request and its response under a URI of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/``.
            Pass both as raw text, from the request line or status line to the body.
            Returns the saved request: ``uuid``, ``order``, ``request``, ``response`` and
            the flags ``requestCutted`` and ``responseCutted``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], request: str, response: str) -> dict[str, typing.Any]:
            """Save an HTTP request and its response under a URI of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/``.
            Pass both as raw text, from the request line or status line to the body.
            Returns the saved request: ``uuid``, ``order``, ``request``, ``response`` and
            the flags ``requestCutted`` and ``responseCutted``.
            """
            ...

    create_graph_app_uri_request: __create_graph_app_uri_request_spec

    class __update_graph_app_uri_request_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], request_uuid: typing.Union[str, uuid.UUID], request: str, response: str) -> dict[str, typing.Any]:
            """Replace the texts of a saved request and return it.

            ``PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/``.
            Both texts are required.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], request_uuid: typing.Union[str, uuid.UUID], request: str, response: str) -> dict[str, typing.Any]:
            """Replace the texts of a saved request and return it.

            ``PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/``.
            Both texts are required.
            """
            ...

    update_graph_app_uri_request: __update_graph_app_uri_request_spec

    class __delete_graph_app_uri_request_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], request_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a saved request of a URI and return it.

            ``DELETE /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], request_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a saved request of a URI and return it.

            ``DELETE /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/``.
            """
            ...

    delete_graph_app_uri_request: __delete_graph_app_uri_request_spec

    class __get_graph_app_uri_categories_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the categories a URI of an application is linked to.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/categories/``.
            A flat list, nested categories included; ``uriCount`` is ``None`` here.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the categories a URI of an application is linked to.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/categories/``.
            A flat list, nested categories included; ``uriCount`` is ``None`` here.
            """
            ...

    get_graph_app_uri_categories: __get_graph_app_uri_categories_spec

    class __export_graph_app_uris_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Start an export of URIs of an application and return its task id.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/export/``. Once the
            task is ``SUCCESS``, ``get_project_task_result()`` returns a ZIP with
            ``uris_data.json``: one record per URI with its method, status, detail,
            content type and saved requests.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Start an export of URIs of an application and return its task id.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/export/``. Once the
            task is ``SUCCESS``, ``get_project_task_result()`` returns a ZIP with
            ``uris_data.json``: one record per URI with its method, status, detail,
            content type and saved requests.
            """
            ...

    export_graph_app_uris: __export_graph_app_uris_spec

    class __import_graph_app_uris_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], content: bytes) -> dict[str, typing.Any]:
            """Import a URI export into an application and return its task id.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/import/``. Pass the
            bytes of an archive ``export_graph_app_uris()`` produced. The imported URIs
            are new nodes with new UUIDs; categories and links to checklists and issues
            are not part of the archive.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], content: bytes) -> dict[str, typing.Any]:
            """Import a URI export into an application and return its task id.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uris/import/``. Pass the
            bytes of an archive ``export_graph_app_uris()`` produced. The imported URIs
            are new nodes with new UUIDs; categories and links to checklists and issues
            are not part of the archive.
            """
            ...

    import_graph_app_uris: __import_graph_app_uris_spec

    class __import_graph_app_uris_from_tool_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], tool: str, filename: str, content: bytes) -> dict[str, typing.Any]:
            """Import URIs from a file of another tool into an application and return its task id.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/import/``. ``tool`` is
            ``swagger`` (an OpenAPI 3 document), ``har``, ``burp_suite`` or
            ``zap_proxy``. An OpenAPI document gives one URI per path and method, with
            ``source`` set to the tool.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], tool: str, filename: str, content: bytes) -> dict[str, typing.Any]:
            """Import URIs from a file of another tool into an application and return its task id.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/import/``. ``tool`` is
            ``swagger`` (an OpenAPI 3 document), ``har``, ``burp_suite`` or
            ``zap_proxy``. An OpenAPI document gives one URI per path and method, with
            ``source`` set to the tool.
            """
            ...

    import_graph_app_uris_from_tool: __import_graph_app_uris_from_tool_spec

    class __get_graph_app_uri_checklists_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the checklist items linked to a URI of an application.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/checklists/``.
            A flat checklist record per item, with the state of its link to the URI in
            ``connectionDone`` and ``connectionResolution``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the checklist items linked to a URI of an application.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/checklists/``.
            A flat checklist record per item, with the state of its link to the URI in
            ``connectionDone`` and ``connectionResolution``.
            """
            ...

    get_graph_app_uri_checklists: __get_graph_app_uri_checklists_spec

    class __link_graph_app_uri_checklists_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], checklist_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Link checklist items to URIs of an application: every item to every URI.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/link-checklist/bulk/``.
            Returns ``{"checklistCount", "uriCount", "relationshipsCount"}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], checklist_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Link checklist items to URIs of an application: every item to every URI.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/link-checklist/bulk/``.
            Returns ``{"checklistCount", "uriCount", "relationshipsCount"}``.
            """
            ...

    link_graph_app_uri_checklists: __link_graph_app_uri_checklists_spec

    class __unlink_graph_app_uri_checklists_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], checklist_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Remove the links between checklist items and URIs of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/unlink-checklist/bulk/``.
            Returns the same counts as ``link_graph_app_uri_checklists()``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], checklist_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], uri_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Remove the links between checklist items and URIs of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/unlink-checklist/bulk/``.
            Returns the same counts as ``link_graph_app_uri_checklists()``.
            """
            ...

    unlink_graph_app_uri_checklists: __unlink_graph_app_uri_checklists_spec

    class __get_graph_app_uri_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the issues linked to a URI of an application.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/issues/``.
            Short issue records: ``uuid``, integer ``id``, ``name``, ``status``, the
            scores and ``weaknessType``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the issues linked to a URI of an application.

            ``GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/issues/``.
            Short issue records: ``uuid``, integer ``id``, ``name``, ``status``, the
            scores and ``weaknessType``.
            """
            ...

    get_graph_app_uri_issues: __get_graph_app_uri_issues_spec

    class __link_graph_app_uri_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], issue_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Link issues to a URI of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/link-issue/bulk/``.
            Returns ``{"issueCount", "relationshipsCount"}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], issue_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Link issues to a URI of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/link-issue/bulk/``.
            Returns ``{"issueCount", "relationshipsCount"}``.
            """
            ...

    link_graph_app_uri_issues: __link_graph_app_uri_issues_spec

    class __unlink_graph_app_uri_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], issue_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Remove the links between issues and a URI of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/unlink-issue/bulk/``.
            Returns the same counts as ``link_graph_app_uri_issues()``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], app_uuid: typing.Union[str, uuid.UUID], uri_uuid: typing.Union[str, uuid.UUID], issue_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Remove the links between issues and a URI of an application.

            ``POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/unlink-issue/bulk/``.
            Returns the same counts as ``link_graph_app_uri_issues()``.
            """
            ...

    unlink_graph_app_uri_issues: __unlink_graph_app_uri_issues_spec

    class __create_graph_nodes_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], nodes: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Create stored graph nodes from a list of Hive records. The fields depend on the node type.

            ``POST /project/{projectId}/graph/nodes``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], nodes: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Create stored graph nodes from a list of Hive records. The fields depend on the node type.

            ``POST /project/{projectId}/graph/nodes``.
            """
            ...

    create_graph_nodes: __create_graph_nodes_spec

    class __update_graph_node_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Edit a node by its integer graph ID. The response and accepted fields depend on the node type.

            ``PATCH /project/{projectId}/graph/nodes/{nodeId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Edit a node by its integer graph ID. The response and accepted fields depend on the node type.

            ``PATCH /project/{projectId}/graph/nodes/{nodeId}``.
            """
            ...

    update_graph_node: __update_graph_node_spec

    class __delete_graph_node_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int) -> dict[str, typing.Any]:
            """Delete a node by integer graph ID. Hive marks this route deprecated and still uses it for notes and
            other node types.

            ``DELETE /project/{projectId}/graph/nodes/{nodeId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int) -> dict[str, typing.Any]:
            """Delete a node by integer graph ID. Hive marks this route deprecated and still uses it for notes and
            other node types.

            ``DELETE /project/{projectId}/graph/nodes/{nodeId}``.
            """
            ...

    delete_graph_node: __delete_graph_node_spec

    class __create_graph_relationships_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], relationships: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Create relationships between existing graph nodes, identified by integer IDs in the request records.

            ``POST /project/{projectId}/graph/relationships``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], relationships: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Create relationships between existing graph nodes, identified by integer IDs in the request records.

            ``POST /project/{projectId}/graph/relationships``.
            """
            ...

    create_graph_relationships: __create_graph_relationships_spec

    class __delete_graph_relationship_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int, related_node_id: int) -> dict[str, typing.Any]:
            """Remove a relationship between two integer node IDs and return the updated base node.

            ``DELETE /project/{projectId}/graph/relationships/{nodeId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int, related_node_id: int) -> dict[str, typing.Any]:
            """Remove a relationship between two integer node IDs and return the updated base node.

            ``DELETE /project/{projectId}/graph/relationships/{nodeId}``.
            """
            ...

    delete_graph_relationship: __delete_graph_relationship_spec

    class __delete_graph_hostnames_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], hostname_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[str]:
            """Delete the supplied hostname UUIDs and return the IDs reported by Hive.

            ``DELETE /project/{projectId}/graph/nodes/hostname/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], hostname_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[str]:
            """Delete the supplied hostname UUIDs and return the IDs reported by Hive.

            ``DELETE /project/{projectId}/graph/nodes/hostname/``.
            """
            ...

    delete_graph_hostnames: __delete_graph_hostnames_spec

    class __delete_graph_hostname_ip_links_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], hostname_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], ip_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> None:
            """Remove host-to-IP relationships between the supplied hostname and IP UUIDs.

            ``DELETE /project/{projectId}/graph/nodes/hostname/relationship/ip/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], hostname_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], ip_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> None:
            """Remove host-to-IP relationships between the supplied hostname and IP UUIDs.

            ``DELETE /project/{projectId}/graph/nodes/hostname/relationship/ip/``.
            """
            ...

    delete_graph_hostname_ip_links: __delete_graph_hostname_ip_links_spec

    class __delete_graph_ips_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], ip_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[str]:
            """Delete the supplied IP node UUIDs and return the IDs reported by Hive.

            ``DELETE /project/{projectId}/graph/nodes/ip/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], ip_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[str]:
            """Delete the supplied IP node UUIDs and return the IDs reported by Hive.

            ``DELETE /project/{projectId}/graph/nodes/ip/``.
            """
            ...

    delete_graph_ips: __delete_graph_ips_spec

    class __delete_graph_ports_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], port_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[str]:
            """Delete the supplied port UUIDs and return the IDs reported by Hive.

            ``DELETE /project/{projectId}/graph/nodes/port/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], port_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[str]:
            """Delete the supplied port UUIDs and return the IDs reported by Hive.

            ``DELETE /project/{projectId}/graph/nodes/port/``.
            """
            ...

    delete_graph_ports: __delete_graph_ports_spec

    class __create_graph_node_tags_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], tags: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Attach tags to existing nodes. Pass ``parentNodeUuid`` and ``tag`` in each record.

            ``POST /project/{projectId}/graph/nodes/tag/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], tags: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Attach tags to existing nodes. Pass ``parentNodeUuid`` and ``tag`` in each record.

            ``POST /project/{projectId}/graph/nodes/tag/``.
            """
            ...

    create_graph_node_tags: __create_graph_node_tags_spec

    class __delete_graph_tag_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], tag_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a tag by UUID and remove its graph relationships.

            ``DELETE /project/{projectId}/graph/tag/{tagUuid}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], tag_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a tag by UUID and remove its graph relationships.

            ``DELETE /project/{projectId}/graph/tag/{tagUuid}/``.
            """
            ...

    delete_graph_tag: __delete_graph_tag_spec

    class __attach_checklists_to_graph_search_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_type: str, search: str, checklist_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Start attaching existing checklist items to stored nodes matching a graph search. Returns ``taskId``.

            ``POST /project/{projectId}/graph/nodes/bulk/checklist/{nodeType}/search/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_type: str, search: str, checklist_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Start attaching existing checklist items to stored nodes matching a graph search. Returns ``taskId``.

            ``POST /project/{projectId}/graph/nodes/bulk/checklist/{nodeType}/search/``.
            """
            ...

    attach_checklists_to_graph_search: __attach_checklists_to_graph_search_spec

    class __tag_graph_search_matches_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_type: str, search: str, tags: typing.Iterable[str]) -> dict[str, typing.Any]:
            """Start tagging stored nodes matching a graph search. Returns ``taskId``.

            ``POST /project/{projectId}/graph/nodes/bulk/tag/{nodeType}/search/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_type: str, search: str, tags: typing.Iterable[str]) -> dict[str, typing.Any]:
            """Start tagging stored nodes matching a graph search. Returns ``taskId``.

            ``POST /project/{projectId}/graph/nodes/bulk/tag/{nodeType}/search/``.
            """
            ...

    tag_graph_search_matches: __tag_graph_search_matches_spec

    class __delete_graph_search_matches_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_type: str, search: str, deletion_type: str) -> dict[str, typing.Any]:
            """Start deleting stored nodes or their relationships by search. Select ``completely`` or
            ``relationship`` explicitly.

            ``DELETE /project/{projectId}/graph/nodes/bulk/{nodeType}/search/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_type: str, search: str, deletion_type: str) -> dict[str, typing.Any]:
            """Start deleting stored nodes or their relationships by search. Select ``completely`` or
            ``relationship`` explicitly.

            ``DELETE /project/{projectId}/graph/nodes/bulk/{nodeType}/search/``.
            """
            ...

    delete_graph_search_matches: __delete_graph_search_matches_spec

    class __clear_project_graph_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a project's graph. Hive returns change and progress metadata.

            ``DELETE /project/{projectId}/graph``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a project's graph. Hive returns change and progress metadata.

            ``DELETE /project/{projectId}/graph``.
            """
            ...

    clear_project_graph: __clear_project_graph_spec

    class __import_project_graph_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], filename: str, content: bytes, import_type: str, options: typing.Optional[dict[str, str]] = None) -> dict[str, typing.Any]:
            """Import a saved inventory file and return ``taskId``. Use Hive's wire names for optional multipart
            fields.

            ``POST /project/{projectId}/graph``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], filename: str, content: bytes, import_type: str, options: typing.Optional[dict[str, str]] = None) -> dict[str, typing.Any]:
            """Import a saved inventory file and return ``taskId``. Use Hive's wire names for optional multipart
            fields.

            ``POST /project/{projectId}/graph``.
            """
            ...

    import_project_graph: __import_project_graph_spec

    class __import_parsed_project_graph_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], rows: list[dict[str, typing.Any]], import_type: typing.Optional[str] = None, source_type: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Start importing already parsed inventory records and return ``taskId``.

            ``POST /project/{projectId}/graph/api``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], rows: list[dict[str, typing.Any]], import_type: typing.Optional[str] = None, source_type: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Start importing already parsed inventory records and return ``taskId``.

            ``POST /project/{projectId}/graph/api``.
            """
            ...

    import_parsed_project_graph: __import_parsed_project_graph_spec

    class __import_project_graph_rows_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], payload: dict[str, typing.Any], source_type: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Start importing custom inventory rows and return ``taskId``. Optional ``source_type`` labels the data
            source.

            ``POST /project/{projectId}/graph/custom``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], payload: dict[str, typing.Any], source_type: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Start importing custom inventory rows and return ``taskId``. Optional ``source_type`` labels the data
            source.

            ``POST /project/{projectId}/graph/custom``.
            """
            ...

    import_project_graph_rows: __import_project_graph_rows_spec

    class __import_project_graph_rows_direct_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], payload: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Import inventory rows through Hive's direct route and return import metadata.

            ``POST /project/{projectId}/graph/custom/direct``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], payload: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Import inventory rows through Hive's direct route and return import metadata.

            ``POST /project/{projectId}/graph/custom/direct``.
            """
            ...

    import_project_graph_rows_direct: __import_project_graph_rows_direct_spec

    class __parse_project_graph_rows_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], settings: dict[str, typing.Any]) -> list[dict[str, typing.Any]]:
            """Parse inventory text using Hive's ``columns``, ``rowSep``, ``columnSep`` and ``data`` fields.

            ``POST /project/{projectId}/graph/custom/parse``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], settings: dict[str, typing.Any]) -> list[dict[str, typing.Any]]:
            """Parse inventory text using Hive's ``columns``, ``rowSep``, ``columnSep`` and ``data`` fields.

            ``POST /project/{projectId}/graph/custom/parse``.
            """
            ...

    parse_project_graph_rows: __parse_project_graph_rows_spec

    class __get_project_snapshots_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List saved graph snapshots and their metadata.

            ``GET /project/{projectId}/graph/snapshots/``. Use each item's ``id``
            to read its saved data or compare it with another graph state.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List saved graph snapshots and their metadata.

            ``GET /project/{projectId}/graph/snapshots/``. Use each item's ``id``
            to read its saved data or compare it with another graph state.
            """
            ...

    get_project_snapshots: __get_project_snapshots_spec

    class __get_project_snapshot_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read a saved graph snapshot by UUID, including its ``snapshotData``.

            ``GET /project/{projectId}/graph/snapshots/{snapshotId}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read a saved graph snapshot by UUID, including its ``snapshotData``.

            ``GET /project/{projectId}/graph/snapshots/{snapshotId}/``.
            """
            ...

    get_project_snapshot: __get_project_snapshot_spec

    class __create_project_snapshot_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], name: str, description: str) -> dict[str, typing.Any]:
            """Save the project's current graph state and return the snapshot metadata.

            ``POST /project/{projectId}/graph/snapshots/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], name: str, description: str) -> dict[str, typing.Any]:
            """Save the project's current graph state and return the snapshot metadata.

            ``POST /project/{projectId}/graph/snapshots/``.
            """
            ...

    create_project_snapshot: __create_project_snapshot_spec

    class __update_project_snapshot_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to the name or description of a saved snapshot.

            ``PATCH /project/{projectId}/graph/snapshots/{snapshotId}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to the name or description of a saved snapshot.

            ``PATCH /project/{projectId}/graph/snapshots/{snapshotId}/``.
            """
            ...

    update_project_snapshot: __update_project_snapshot_spec

    class __delete_project_snapshot_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a saved snapshot by UUID and return its metadata.

            ``DELETE /project/{projectId}/graph/snapshots/{snapshotId}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a saved snapshot by UUID and return its metadata.

            ``DELETE /project/{projectId}/graph/snapshots/{snapshotId}/``.
            """
            ...

    delete_project_snapshot: __delete_project_snapshot_spec

    class __restore_project_snapshot_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Start restoring the project's graph from a snapshot and return the task ID payload.

            ``GET /project/{projectId}/graph/snapshots/{snapshotId}/restore/``. This
            operation changes the saved graph when Hive runs the returned task.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], snapshot_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Start restoring the project's graph from a snapshot and return the task ID payload.

            ``GET /project/{projectId}/graph/snapshots/{snapshotId}/restore/``. This
            operation changes the saved graph when Hive runs the returned task.
            """
            ...

    restore_project_snapshot: __restore_project_snapshot_spec

    class __compare_project_snapshots_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], base_snapshot_id: typing.Union[str, uuid.UUID], compared_snapshot_id: typing.Union[str, uuid.UUID, None] = None) -> dict[str, typing.Any]:
            """Compare a saved graph snapshot with another snapshot or the current graph.

            ``GET /project/{projectId}/graph/snapshots/compare/``. Omit
            ``compared_snapshot_id`` to compare the base snapshot with the current
            graph. Hive returns ``compareState`` and the comparison of the ``ips``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], base_snapshot_id: typing.Union[str, uuid.UUID], compared_snapshot_id: typing.Union[str, uuid.UUID, None] = None) -> dict[str, typing.Any]:
            """Compare a saved graph snapshot with another snapshot or the current graph.

            ``GET /project/{projectId}/graph/snapshots/compare/``. Omit
            ``compared_snapshot_id`` to compare the base snapshot with the current
            graph. Hive returns ``compareState`` and the comparison of the ``ips``.
            """
            ...

    compare_project_snapshots: __compare_project_snapshots_spec

    class __get_wiki_page_history_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], wiki_page_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the change history of a wiki page, newest first.

            ``GET /project/{projectId}/wiki_pages/{wikiPageId}/history/``.

            Args:
                project_id: Project UUID.
                wiki_page_id: Page UUID (the ``uuid`` in the metadata).
                **params: Query parameters: ``offset``, ``limit``, ``actionType``
                    (``CREATE`` or ``EDIT``) and ``withTrackableChanges`` (``True``:
                    only entries that changed fields, ``False``: only the others).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], wiki_page_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the change history of a wiki page, newest first.

            ``GET /project/{projectId}/wiki_pages/{wikiPageId}/history/``.

            Args:
                project_id: Project UUID.
                wiki_page_id: Page UUID (the ``uuid`` in the metadata).
                **params: Query parameters: ``offset``, ``limit``, ``actionType``
                    (``CREATE`` or ``EDIT``) and ``withTrackableChanges`` (``True``:
                    only entries that changed fields, ``False``: only the others).
            """
            ...

    get_wiki_page_history: __get_wiki_page_history_spec

    class __get_projects_spec(typing_extensions.Protocol):
        def __call__(self, /, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of projects that match a filter.

            ``POST /project/filter/``. The answer is ``{"items", "totalCount",
            "offset", "hasNext"}``.

            Args:
                filters: Hive's filter body, sent as is: ``search``, ``isArchived``,
                    ``projectGroupIDs``, ``projectName``, ``data``, ... ``None``
                    gives all projects.
                **params: Query parameters: ``offset``, ``limit`` (``-1`` for no
                    limit) and ``order`` (e.g. ``projectName``).
            """
            ...

        async def aio(self, /, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of projects that match a filter.

            ``POST /project/filter/``. The answer is ``{"items", "totalCount",
            "offset", "hasNext"}``.

            Args:
                filters: Hive's filter body, sent as is: ``search``, ``isArchived``,
                    ``projectGroupIDs``, ``projectName``, ``data``, ... ``None``
                    gives all projects.
                **params: Query parameters: ``offset``, ``limit`` (``-1`` for no
                    limit) and ``order`` (e.g. ``projectName``).
            """
            ...

    get_projects: __get_projects_spec

    class __get_project_templates_spec(typing_extensions.Protocol):
        def __call__(self, /, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of project templates.

            ``GET /project/templates/``. The answer is ``{"items", "totalCount",
            "offset", "hasNext"}``.

            Args:
                **params: Query parameters: ``offset``, ``limit`` and ``search``
                    (looks in the name and the description).
            """
            ...

        async def aio(self, /, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of project templates.

            ``GET /project/templates/``. The answer is ``{"items", "totalCount",
            "offset", "hasNext"}``.

            Args:
                **params: Query parameters: ``offset``, ``limit`` and ``search``
                    (looks in the name and the description).
            """
            ...

    get_project_templates: __get_project_templates_spec

    class __get_project_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a project template by id.

            ``GET /project/templates/{projectTemplateID}/``. The answer includes the
            project schema (definitions of the custom fields), checklists and wiki
            pages.

            Args:
                template_id: Template UUID.
            """
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a project template by id.

            ``GET /project/templates/{projectTemplateID}/``. The answer includes the
            project schema (definitions of the custom fields), checklists and wiki
            pages.

            Args:
                template_id: Template UUID.
            """
            ...

    get_project_template: __get_project_template_spec

    class __create_project_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a project template from Hive's JSON fields and return the saved template.

            ``POST /project/templates/``. A name and description can be supplied on
            their own. An edition limit raises ``HiveRestError`` with status 461.
            """
            ...

        async def aio(self, /, template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a project template from Hive's JSON fields and return the saved template.

            ``POST /project/templates/``. A name and description can be supplied on
            their own. An edition limit raises ``HiveRestError`` with status 461.
            """
            ...

    create_project_template: __create_project_template_spec

    class __update_project_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a project template and return the updated template.

            ``PATCH /project/templates/{projectTemplateID}/``. Send the Hive fields
            you want to change, for example ``description`` or ``projectSchema``.
            """
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a project template and return the updated template.

            ``PATCH /project/templates/{projectTemplateID}/``. Send the Hive fields
            you want to change, for example ``description`` or ``projectSchema``.
            """
            ...

    update_project_template: __update_project_template_spec

    class __delete_project_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID]) -> None:
            """Delete a project template by UUID.

            ``DELETE /project/templates/{projectTemplateID}/``. An unknown template
            raises ``HiveRestError`` with status 404.
            """
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID]) -> None:
            """Delete a project template by UUID.

            ``DELETE /project/templates/{projectTemplateID}/``. An unknown template
            raises ``HiveRestError`` with status 404.
            """
            ...

    delete_project_template: __delete_project_template_spec

    class __export_project_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Export a project template as ZIP bytes.

            ``GET /project/templates/{projectTemplateID}/export/``.
            """
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Export a project template as ZIP bytes.

            ``GET /project/templates/{projectTemplateID}/export/``.
            """
            ...

    export_project_template: __export_project_template_spec

    class __import_project_template_spec(typing_extensions.Protocol):
        def __call__(self, /, filename: str, content: bytes) -> dict[str, typing.Any]:
            """Import a project template from a ZIP and return the saved template.

            ``POST /project/templates/import/``.
            """
            ...

        async def aio(self, /, filename: str, content: bytes) -> dict[str, typing.Any]:
            """Import a project template from a ZIP and return the saved template.

            ``POST /project/templates/import/``.
            """
            ...

    import_project_template: __import_project_template_spec

    class __get_report_templates_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[str]:
            """Return the names of the report templates.

            ``GET /templates/report``.
            """
            ...

        async def aio(self, /) -> list[str]:
            """Return the names of the report templates.

            ``GET /templates/report``.
            """
            ...

    get_report_templates: __get_report_templates_spec

    class __get_report_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_name: str) -> bytes:
            """Download a report template by name.

            ``GET /templates/report/{templateName}``.
            """
            ...

        async def aio(self, /, template_name: str) -> bytes:
            """Download a report template by name.

            ``GET /templates/report/{templateName}``.
            """
            ...

    get_report_template: __get_report_template_spec

    class __upload_report_template_spec(typing_extensions.Protocol):
        def __call__(self, /, filename: str, content: bytes) -> None:
            """Upload a DOC or DOCX report template as an administrator.

            ``POST /templates/report``.
            """
            ...

        async def aio(self, /, filename: str, content: bytes) -> None:
            """Upload a DOC or DOCX report template as an administrator.

            ``POST /templates/report``.
            """
            ...

    upload_report_template: __upload_report_template_spec

    class __delete_report_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_name: str) -> None:
            """Delete a report template by name.

            ``DELETE /templates/report/{templateName}``.
            """
            ...

        async def aio(self, /, template_name: str) -> None:
            """Delete a report template by name.

            ``DELETE /templates/report/{templateName}``.
            """
            ...

    delete_report_template: __delete_report_template_spec

    class __get_project_fields_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the custom project fields of all templates.

            ``GET /project/schema/fields/``. Each field has ``name``, ``displayName``,
            ``type``, ``isList`` and ``allowedValues``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the custom project fields of all templates.

            ``GET /project/schema/fields/``. Each field has ``name``, ``displayName``,
            ``type``, ``isList`` and ``allowedValues``.
            """
            ...

    get_project_fields: __get_project_fields_spec

    class __get_file_by_id_spec(typing_extensions.Protocol):
        def __call__(self, /, file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download a stored file by UUID without supplying its project ID.

            ``GET /files/{fileId}/``.
            """
            ...

        async def aio(self, /, file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download a stored file by UUID without supplying its project ID.

            ``GET /files/{fileId}/``.
            """
            ...

    get_file_by_id: __get_file_by_id_spec

    class __get_file_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download a file attached to a project.

            ``GET /project/{projectId}/graph/file/{fileId}``. Returns the content as
            bytes, also for JSON files.

            Args:
                project_id: Project UUID.
                file_id: UUID of the file, e.g. ``uuid`` of an item in an issue's
                    ``files``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download a file attached to a project.

            ``GET /project/{projectId}/graph/file/{fileId}``. Returns the content as
            bytes, also for JSON files.

            Args:
                project_id: Project UUID.
                file_id: UUID of the file, e.g. ``uuid`` of an item in an issue's
                    ``files``.
            """
            ...

    get_file: __get_file_spec

    class __get_project_attachment_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], attachment_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Return the bytes of a project field attachment.

            ``GET /project/{projectId}/attachment/{attachmentId}/``. Pass the attachment
            UUID from the project's ``data`` field.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], attachment_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Return the bytes of a project field attachment.

            ``GET /project/{projectId}/attachment/{attachmentId}/``. Pass the attachment
            UUID from the project's ``data`` field.
            """
            ...

    get_project_attachment: __get_project_attachment_spec

    class __upload_file_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], content: bytes) -> dict[str, typing.Any]:
            """Upload raw bytes to a project and return Hive's file metadata.

            ``POST /project/{projectId}/graph/file``. The upload returns a file UUID
            and creates no graph file node.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], content: bytes) -> dict[str, typing.Any]:
            """Upload raw bytes to a project and return Hive's file metadata.

            ``POST /project/{projectId}/graph/file``. The upload returns a file UUID
            and creates no graph file node.
            """
            ...

    upload_file: __upload_file_spec

    class __upload_file_node_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int, filename: str, content: bytes, *, caption: str = '', content_type: str = 'application/octet-stream') -> dict[str, typing.Any]:
            """Upload a file and attach a file node to an existing graph node.

            ``POST /project/{projectId}/graph/file_node``. Pass the parent's integer
            graph id and the file's name and bytes. Use the returned ``uuid`` with
            ``get_file()``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], node_id: int, filename: str, content: bytes, *, caption: str = '', content_type: str = 'application/octet-stream') -> dict[str, typing.Any]:
            """Upload a file and attach a file node to an existing graph node.

            ``POST /project/{projectId}/graph/file_node``. Pass the parent's integer
            graph id and the file's name and bytes. Use the returned ``uuid`` with
            ``get_file()``.
            """
            ...

    upload_file_node: __upload_file_node_spec

    class __get_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the issues of a project that match a filter.

            ``POST /project/{projectId}/graph/issue_list``. The answer is ``{"items",
            "totalCount", "offset", "hasNext"}``.

            Args:
                project_id: Project UUID.
                offset: Number of issues to skip.
                limit: Page size, ``-1`` for no limit.
                filters: Hive's filter body, sent as is: ``findFilter`` (text in the
                    name, weakness type, status and descriptions), ``status``,
                    ``weaknessType``, ``ips``, ``hostnames``, ... ``None`` gives all
                    issues.
                **params: More query parameters: ``order`` (a field name, ``-name``
                    for descending, or a list of them) and ``sourceType``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], offset: int = 0, limit: int = 100, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the issues of a project that match a filter.

            ``POST /project/{projectId}/graph/issue_list``. The answer is ``{"items",
            "totalCount", "offset", "hasNext"}``.

            Args:
                project_id: Project UUID.
                offset: Number of issues to skip.
                limit: Page size, ``-1`` for no limit.
                filters: Hive's filter body, sent as is: ``findFilter`` (text in the
                    name, weakness type, status and descriptions), ``status``,
                    ``weaknessType``, ``ips``, ``hostnames``, ... ``None`` gives all
                    issues.
                **params: More query parameters: ``order`` (a field name, ``-name``
                    for descending, or a list of them) and ``sourceType``.
            """
            ...

    get_issues: __get_issues_spec

    class __get_issue_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue by its UUID.

            ``GET /project/{projectId}/graph/issues/{issueId}``. The graph id of an issue
            (``id``, an integer) does not work here.

            Args:
                project_id: UUID of the project the issue belongs to.
                issue_id: Issue UUID (``uuid`` of an issue).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue by its UUID.

            ``GET /project/{projectId}/graph/issues/{issueId}``. The graph id of an issue
            (``id``, an integer) does not work here.

            Args:
                project_id: UUID of the project the issue belongs to.
                issue_id: Issue UUID (``uuid`` of an issue).
            """
            ...

    get_issue: __get_issue_spec

    class __check_issue_move_spec(typing_extensions.Protocol):
        def __call__(self, /, origin_project_id: typing.Union[str, uuid.UUID], target_project_id: typing.Union[str, uuid.UUID]) -> list[str]:
            """Check whether issues can be moved between the two projects.

            ``GET /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/``.
            """
            ...

        async def aio(self, /, origin_project_id: typing.Union[str, uuid.UUID], target_project_id: typing.Union[str, uuid.UUID]) -> list[str]:
            """Check whether issues can be moved between the two projects.

            ``GET /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/``.
            """
            ...

    check_issue_move: __check_issue_move_spec

    class __move_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, origin_project_id: typing.Union[str, uuid.UUID], target_project_id: typing.Union[str, uuid.UUID], issue_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Start moving issues to another project and return the task ID payload.

            ``POST /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/``.
            The request uses issue UUIDs.
            """
            ...

        async def aio(self, /, origin_project_id: typing.Union[str, uuid.UUID], target_project_id: typing.Union[str, uuid.UUID], issue_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Start moving issues to another project and return the task ID payload.

            ``POST /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/``.
            The request uses issue UUIDs.
            """
            ...

    move_issues: __move_issues_spec

    class __filter_project_assets_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], filters: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """List available asset field values for the supplied graph filters.

            ``POST /project/{projectId}/graph/assets/filter/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], filters: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """List available asset field values for the supplied graph filters.

            ``POST /project/{projectId}/graph/assets/filter/``.
            """
            ...

    filter_project_assets: __filter_project_assets_spec

    class __get_issue_assets_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List the stored assets of an issue by issue UUID.

            ``GET /project/{projectId}/graph/issues/{issueId}/assets/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List the stored assets of an issue by issue UUID.

            ``GET /project/{projectId}/graph/issues/{issueId}/assets/``.
            """
            ...

    get_issue_assets: __get_issue_assets_spec

    class __create_issue_assets_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], assets: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Add asset records to an issue and return the new records.

            ``POST /project/{projectId}/graph/issues/{issueId}/assets/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], assets: list[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Add asset records to an issue and return the new records.

            ``POST /project/{projectId}/graph/issues/{issueId}/assets/``.
            """
            ...

    create_issue_assets: __create_issue_assets_spec

    class __get_issue_asset_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], asset_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read an issue's asset by its UUID.

            ``GET /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], asset_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read an issue's asset by its UUID.

            ``GET /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
            """
            ...

    get_issue_asset: __get_issue_asset_spec

    class __update_issue_asset_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], asset_id: typing.Union[str, uuid.UUID], asset: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Replace an issue asset's fields and return the updated record.

            ``PATCH /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
            Include the fields you want to keep. Hive 2026.11.1 clears omitted fields.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], asset_id: typing.Union[str, uuid.UUID], asset: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Replace an issue asset's fields and return the updated record.

            ``PATCH /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
            Include the fields you want to keep. Hive 2026.11.1 clears omitted fields.
            """
            ...

    update_issue_asset: __update_issue_asset_spec

    class __delete_issue_asset_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], asset_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue asset by UUID and return the deleted record.

            ``DELETE /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], asset_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue asset by UUID and return the deleted record.

            ``DELETE /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
            """
            ...

    delete_issue_asset: __delete_issue_asset_spec

    class __delete_issue_component_value_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a component value attached to an issue.

            ``DELETE /project/{projectId}/graph/issues/{issueId}/components/{issueComponentValueId}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a component value attached to an issue.

            ``DELETE /project/{projectId}/graph/issues/{issueId}/components/{issueComponentValueId}/``.
            """
            ...

    delete_issue_component_value: __delete_issue_component_value_spec

    class __get_issue_uuids_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[str]:
            """Return the UUIDs of all issues of a project.

            ``GET /project/{projectId}/graph/issues_uuid_list``. The same ``uuid`` of
            every issue as ``get_issues()`` with ``limit=-1`` returns, without the
            issues themselves.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[str]:
            """Return the UUIDs of all issues of a project.

            ``GET /project/{projectId}/graph/issues_uuid_list``. The same ``uuid`` of
            every issue as ``get_issues()`` with ``limit=-1`` returns, without the
            issues themselves.

            Args:
                project_id: Project UUID.
            """
            ...

    get_issue_uuids: __get_issue_uuids_spec

    class __get_issue_ids_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[int]:
            """Return the graph ids of all issues of a project.

            ``GET /project/{projectId}/graph/issues_id_list``. The graph id (``id``, an
            integer, the ``node_id`` of ``get_project_page_metadata()``) of every issue,
            the same as ``get_issues()`` with ``limit=-1`` returns, without the issues
            themselves.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[int]:
            """Return the graph ids of all issues of a project.

            ``GET /project/{projectId}/graph/issues_id_list``. The graph id (``id``, an
            integer, the ``node_id`` of ``get_project_page_metadata()``) of every issue,
            the same as ``get_issues()`` with ``limit=-1`` returns, without the issues
            themselves.

            Args:
                project_id: Project UUID.
            """
            ...

    get_issue_ids: __get_issue_ids_spec

    class __get_all_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the issues of all projects the user can see.

            ``POST /issues_list/``. The answer is ``{"items", "totalCount", "offset",
            "hasNext", "totalProjects"}``; each issue has ``project``, the project it
            belongs to.

            Args:
                filters: The filter body of ``get_issues``.
                **params: Query parameters: ``offset``, ``limit`` (``-1`` for no
                    limit), ``order`` and ``sourceType``.
            """
            ...

        async def aio(self, /, filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the issues of all projects the user can see.

            ``POST /issues_list/``. The answer is ``{"items", "totalCount", "offset",
            "hasNext", "totalProjects"}``; each issue has ``project``, the project it
            belongs to.

            Args:
                filters: The filter body of ``get_issues``.
                **params: Query parameters: ``offset``, ``limit`` (``-1`` for no
                    limit), ``order`` and ``sourceType``.
            """
            ...

    get_all_issues: __get_all_issues_spec

    class __get_issues_csv_metadata_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Return the available issue CSV dialects and encodings.

            ``GET /issues/export/csv/meta/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Return the available issue CSV dialects and encodings.

            ``GET /issues/export/csv/meta/``.
            """
            ...

    get_issues_csv_metadata: __get_issues_csv_metadata_spec

    class __export_issues_csv_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], options: typing.Optional[dict[str, typing.Any]] = None) -> bytes:
            """Export project issues as CSV bytes.

            ``POST /project/{projectId}/issues/export/csv/``. Pass Hive keys
            such as ``issues`` (a list of UUID strings), ``dialect`` and ``delimiter``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], options: typing.Optional[dict[str, typing.Any]] = None) -> bytes:
            """Export project issues as CSV bytes.

            ``POST /project/{projectId}/issues/export/csv/``. Pass Hive keys
            such as ``issues`` (a list of UUID strings), ``dialect`` and ``delimiter``.
            """
            ...

    export_issues_csv: __export_issues_csv_spec

    class __export_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Request a ZIP export of specified issues and return its task id.

            ``POST /project/{projectId}/graph/issues/export_items/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> dict[str, typing.Any]:
            """Request a ZIP export of specified issues and return its task id.

            ``POST /project/{projectId}/graph/issues/export_items/``.
            """
            ...

    export_issues: __export_issues_spec

    class __import_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], filename: str, content: bytes, *, preserve_statuses: typing.Optional[bool] = None, skip_duplicate_issues: typing.Optional[bool] = None) -> dict[str, typing.Any]:
            """Import an issue ZIP into a project and return its task id.

            ``POST /project/{projectId}/graph/issues/import_items/``.
            Omitted options use Hive's defaults.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], filename: str, content: bytes, *, preserve_statuses: typing.Optional[bool] = None, skip_duplicate_issues: typing.Optional[bool] = None) -> dict[str, typing.Any]:
            """Import an issue ZIP into a project and return its task id.

            ``POST /project/{projectId}/graph/issues/import_items/``.
            Omitted options use Hive's defaults.
            """
            ...

    import_issues: __import_issues_spec

    class __get_users_spec(typing_extensions.Protocol):
        def __call__(self, /, **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return the users that match the filters.

            ``GET /user/``. Without filters, all users.

            Args:
                **params: Filters under Hive's names: ``search``, ``role``
                    (``ADMIN``, ``EDITOR``, ``READONLY``), ``confirmed``, ``order``,
                    ``createDateGte``, ``loginDateLte``, ... Booleans are sent as
                    ``true``/``false``, ``None`` values are skipped.
            """
            ...

        async def aio(self, /, **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Return the users that match the filters.

            ``GET /user/``. Without filters, all users.

            Args:
                **params: Filters under Hive's names: ``search``, ``role``
                    (``ADMIN``, ``EDITOR``, ``READONLY``), ``confirmed``, ``order``,
                    ``createDateGte``, ``loginDateLte``, ... Booleans are sent as
                    ``true``/``false``, ``None`` values are skipped.
            """
            ...

    get_users: __get_users_spec

    class __get_user_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a user by id.

            ``GET /user/{userId}/``.

            Args:
                user_id: User UUID.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a user by id.

            ``GET /user/{userId}/``.

            Args:
                user_id: User UUID.
            """
            ...

    get_user: __get_user_spec

    class __get_user_feed_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID], filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of a user's activity.

            ``POST /user/{userId}/feed/``. Pass filters such as ``projectId`` (a list of UUIDs),
            ``entityUuid``, ``parentUuid``, ``action`` and ``entityType`` in the body.
            Use ``offset``, ``limit`` and ``order`` as query parameters.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID], filters: typing.Optional[dict[str, typing.Any]] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of a user's activity.

            ``POST /user/{userId}/feed/``. Pass filters such as ``projectId`` (a list of UUIDs),
            ``entityUuid``, ``parentUuid``, ``action`` and ``entityType`` in the body.
            Use ``offset``, ``limit`` and ``order`` as query parameters.
            """
            ...

    get_user_feed: __get_user_feed_spec

    class __get_me_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Return the logged-in user.

            ``GET /user/me/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Return the logged-in user.

            ``GET /user/me/``.
            """
            ...

    get_me: __get_me_spec

    class __get_notifications_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the current user's notification records.

            ``GET /notifications/``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the current user's notification records.

            ``GET /notifications/``.
            """
            ...

    get_notifications: __get_notifications_spec

    class __mark_notification_read_spec(typing_extensions.Protocol):
        def __call__(self, /, notification_id: typing.Union[str, uuid.UUID]) -> None:
            """Mark one notification as read using its UUID.

            ``POST /notifications/{notificationID}/read/``.
            """
            ...

        async def aio(self, /, notification_id: typing.Union[str, uuid.UUID]) -> None:
            """Mark one notification as read using its UUID.

            ``POST /notifications/{notificationID}/read/``.
            """
            ...

    mark_notification_read: __mark_notification_read_spec

    class __get_notification_settings_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Return the current user's notification preferences.

            ``GET /user/settings/notifications/``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Return the current user's notification preferences.

            ``GET /user/settings/notifications/``.
            """
            ...

    get_notification_settings: __get_notification_settings_spec

    class __update_notification_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change the current user's notification preferences and return the saved settings.

            ``PATCH /user/settings/notifications/``. Pass the boolean keys to change:
            ``enabled``, ``newIssueMessage`` and ``issueStatusChange``.
            """
            ...

        async def aio(self, /, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change the current user's notification preferences and return the saved settings.

            ``PATCH /user/settings/notifications/``. Pass the boolean keys to change:
            ``enabled``, ``newIssueMessage`` and ``issueStatusChange``.
            """
            ...

    update_notification_settings: __update_notification_settings_spec

    class __create_user_spec(typing_extensions.Protocol):
        def __call__(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a user (admins).

            ``POST /user/`` with ``fields`` as JSON. A user created by an admin is
            confirmed and can log in with the e-mail at once. Returns the new user.

            Args:
                fields: ``userName``, ``userEmail`` and ``userPassword`` are required;
                    ``role`` (``ADMIN``, ``EDITOR`` by default, ``READONLY``) and
                    ``additionalInfo`` are optional.
            """
            ...

        async def aio(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a user (admins).

            ``POST /user/`` with ``fields`` as JSON. A user created by an admin is
            confirmed and can log in with the e-mail at once. Returns the new user.

            Args:
                fields: ``userName``, ``userEmail`` and ``userPassword`` are required;
                    ``role`` (``ADMIN``, ``EDITOR`` by default, ``READONLY``) and
                    ``additionalInfo`` are optional.
            """
            ...

    create_user: __create_user_spec

    class __update_user_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of a user.

            ``PATCH /user/{userId}/`` with ``changes`` as JSON. Admins change any user;
            others only themselves, and Hive ignores ``role`` then. Returns the user.

            Args:
                user_id: User UUID.
                changes: New values of ``userName``, ``userEmail`` (the login),
                    ``userPassword``, ``role`` or ``additionalInfo``. Other keys are a
                    400.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of a user.

            ``PATCH /user/{userId}/`` with ``changes`` as JSON. Admins change any user;
            others only themselves, and Hive ignores ``role`` then. Returns the user.

            Args:
                user_id: User UUID.
                changes: New values of ``userName``, ``userEmail`` (the login),
                    ``userPassword``, ``role`` or ``additionalInfo``. Other keys are a
                    400.
            """
            ...

    update_user: __update_user_spec

    class __delete_user_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a user (admins).

            ``DELETE /user/{userId}/``. Returns the deleted user.

            Args:
                user_id: User UUID.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a user (admins).

            ``DELETE /user/{userId}/``. Returns the deleted user.

            Args:
                user_id: User UUID.
            """
            ...

    delete_user: __delete_user_spec

    class __confirm_user_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID], confirmed: bool = True) -> dict[str, typing.Any]:
            """Confirm a user, or take the confirmation back (admins).

            ``PUT /user/{userId}/confirm``. A user who is not confirmed cannot log in;
            this is the flag ``block_users`` and ``unblock_users`` set too. Returns the
            user.

            Args:
                user_id: User UUID.
                confirmed: ``False`` takes the confirmation back.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID], confirmed: bool = True) -> dict[str, typing.Any]:
            """Confirm a user, or take the confirmation back (admins).

            ``PUT /user/{userId}/confirm``. A user who is not confirmed cannot log in;
            this is the flag ``block_users`` and ``unblock_users`` set too. Returns the
            user.

            Args:
                user_id: User UUID.
                confirmed: ``False`` takes the confirmation back.
            """
            ...

    confirm_user: __confirm_user_spec

    class __block_users_spec(typing_extensions.Protocol):
        def __call__(self, /, user_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Block users so they cannot log in (admins).

            ``PATCH /users/block/``, one request for all users. Hive refuses the whole
            request (400) if one of them is blocked already, and 404 for an unknown id.
            Returns the users.

            Args:
                user_ids: User UUIDs.
            """
            ...

        async def aio(self, /, user_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Block users so they cannot log in (admins).

            ``PATCH /users/block/``, one request for all users. Hive refuses the whole
            request (400) if one of them is blocked already, and 404 for an unknown id.
            Returns the users.

            Args:
                user_ids: User UUIDs.
            """
            ...

    block_users: __block_users_spec

    class __unblock_users_spec(typing_extensions.Protocol):
        def __call__(self, /, user_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Unblock users (admins).

            ``PATCH /users/unblock/``, one request for all users. Hive refuses the
            whole request (400) if one of them is not blocked, and 404 for an unknown
            id. Returns the users.

            Args:
                user_ids: User UUIDs.
            """
            ...

        async def aio(self, /, user_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Unblock users (admins).

            ``PATCH /users/unblock/``, one request for all users. Hive refuses the
            whole request (400) if one of them is not blocked, and 404 for an unknown
            id. Returns the users.

            Args:
                user_ids: User UUIDs.
            """
            ...

    unblock_users: __unblock_users_spec

    class __get_groups_spec(typing_extensions.Protocol):
        def __call__(self, /) -> dict[str, typing.Any]:
            """Return the tree of groups the user can see.

            ``GET /groups/``. The answer is the root group, with subgroups in
            ``children``.
            """
            ...

        async def aio(self, /) -> dict[str, typing.Any]:
            """Return the tree of groups the user can see.

            ``GET /groups/``. The answer is the root group, with subgroups in
            ``children``.
            """
            ...

    get_groups: __get_groups_spec

    class __get_group_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a group by id.

            ``GET /groups/{groupId}``. The answer includes the members (``users``) and
            the subgroups (``children``).

            Args:
                group_id: Group UUID.
            """
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a group by id.

            ``GET /groups/{groupId}``. The answer includes the members (``users``) and
            the subgroups (``children``).

            Args:
                group_id: Group UUID.
            """
            ...

    get_group: __get_group_spec

    class __create_group_spec(typing_extensions.Protocol):
        def __call__(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a group.

            ``POST /groups/`` with ``fields`` as JSON. Returns the new group; the user
            who creates it is its ``OWNER``.

            Args:
                fields: ``name`` and ``parentId`` (the parent group's UUID, e.g. the
                    ``id`` of ``get_groups()``) are required; ``description`` and
                    ``slug`` are optional.
            """
            ...

        async def aio(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a group.

            ``POST /groups/`` with ``fields`` as JSON. Returns the new group; the user
            who creates it is its ``OWNER``.

            Args:
                fields: ``name`` and ``parentId`` (the parent group's UUID, e.g. the
                    ``id`` of ``get_groups()``) are required; ``description`` and
                    ``slug`` are optional.
            """
            ...

    create_group: __create_group_spec

    class __update_group_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of a group.

            ``PATCH /groups/{groupId}`` with ``changes`` as JSON. Returns the group.

            Args:
                group_id: Group UUID.
                changes: New values of ``name``, ``description``, ``slug`` or
                    ``parentId`` (moves the group).
            """
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of a group.

            ``PATCH /groups/{groupId}`` with ``changes`` as JSON. Returns the group.

            Args:
                group_id: Group UUID.
                changes: New values of ``name``, ``description``, ``slug`` or
                    ``parentId`` (moves the group).
            """
            ...

    update_group: __update_group_spec

    class __delete_group_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an empty group.

            ``DELETE /groups/{groupId}``. Hive refuses a group that has projects or
            subgroups (403). Returns the deleted group.

            Args:
                group_id: Group UUID.
            """
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an empty group.

            ``DELETE /groups/{groupId}``. Hive refuses a group that has projects or
            subgroups (403). Returns the deleted group.

            Args:
                group_id: Group UUID.
            """
            ...

    delete_group: __delete_group_spec

    class __get_group_users_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the members of a group.

            ``GET /groups/{groupId}/users/``. Each member has ``userId``, ``userName``,
            ``userEmail`` and ``permissionType`` (``OWNER``, ``EDIT``, ``READONLY``).

            Args:
                group_id: Group UUID.
            """
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the members of a group.

            ``GET /groups/{groupId}/users/``. Each member has ``userId``, ``userName``,
            ``userEmail`` and ``permissionType`` (``OWNER``, ``EDIT``, ``READONLY``).

            Args:
                group_id: Group UUID.
            """
            ...

    get_group_users: __get_group_users_spec

    class __add_group_users_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID], users: typing.Iterable[dict[str, typing.Any]]) -> dict[str, typing.Any]:
            """Add members to a group.

            ``POST /groups/{groupId}/users/``. Hive 2026.11.1 adds every new member as
            ``READONLY`` whatever ``permissionType`` says; change it with
            ``update_group_user``. Users who are members already are left as they are.
            Returns the group with its members.

            Args:
                group_id: Group UUID.
                users: ``[{"userId": ..., "permissionType": "READONLY"}]``.
            """
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID], users: typing.Iterable[dict[str, typing.Any]]) -> dict[str, typing.Any]:
            """Add members to a group.

            ``POST /groups/{groupId}/users/``. Hive 2026.11.1 adds every new member as
            ``READONLY`` whatever ``permissionType`` says; change it with
            ``update_group_user``. Users who are members already are left as they are.
            Returns the group with its members.

            Args:
                group_id: Group UUID.
                users: ``[{"userId": ..., "permissionType": "READONLY"}]``.
            """
            ...

    add_group_users: __add_group_users_spec

    class __update_group_user_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID], permission: str) -> dict[str, typing.Any]:
            """Change the permission of a group member.

            ``PATCH /groups/{groupId}/users/{userId}``. Returns the group with its
            members.

            Args:
                group_id: Group UUID.
                user_id: User UUID of a member.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID], permission: str) -> dict[str, typing.Any]:
            """Change the permission of a group member.

            ``PATCH /groups/{groupId}/users/{userId}``. Returns the group with its
            members.

            Args:
                group_id: Group UUID.
                user_id: User UUID of a member.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

    update_group_user: __update_group_user_spec

    class __remove_group_user_spec(typing_extensions.Protocol):
        def __call__(self, /, group_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a member from a group.

            ``DELETE /groups/{groupId}/users/{userId}``. Returns the group with its
            members.

            Args:
                group_id: Group UUID.
                user_id: User UUID of a member.
            """
            ...

        async def aio(self, /, group_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a member from a group.

            ``DELETE /groups/{groupId}/users/{userId}``. Returns the group with its
            members.

            Args:
                group_id: Group UUID.
                user_id: User UUID of a member.
            """
            ...

    remove_group_user: __remove_group_user_spec

    class __update_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of a project and keep the others.

            Reads the project (``GET /project/{projectId}``), merges ``fields`` into it
            and writes it back (``PUT /project/{projectId}``). Custom fields missing
            from ``fields["data"]`` keep their values. Returns the updated project.

            Args:
                project_id: Project UUID.
                fields: New values of ``name``, ``description``, ``start_date``,
                    ``end_date``, ``group_id`` (Hive's names such as ``projectName``
                    work too), ``data``, and of ``projectScope``, ``projectSlug``,
                    ``defaultReportTemplateName``. Other keys are not sent.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of a project and keep the others.

            Reads the project (``GET /project/{projectId}``), merges ``fields`` into it
            and writes it back (``PUT /project/{projectId}``). Custom fields missing
            from ``fields["data"]`` keep their values. Returns the updated project.

            Args:
                project_id: Project UUID.
                fields: New values of ``name``, ``description``, ``start_date``,
                    ``end_date``, ``group_id`` (Hive's names such as ``projectName``
                    work too), ``data``, and of ``projectScope``, ``projectSlug``,
                    ``defaultReportTemplateName``. Other keys are not sent.
            """
            ...

    update_project: __update_project_spec

    @staticmethod
    def _make_form(fields: dict) -> aiohttp.multipart.MultipartWriter:
        """Build a ``multipart/form-data`` body from text fields.

        ``None`` values are skipped, other values are sent as ``str(value)``.
        """
        ...

    class __update_issue_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue.

            ``PATCH /project/{projectId}/graph/issues/{issueId}`` with ``fields`` as
            JSON. Fields that are not sent keep their values. Returns the updated issue.

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID (``uuid`` of an issue, not its graph ``id``).
                fields: New values under Hive's names, e.g. ``{"name": "...",
                    "status": "verified", "criticalityScore": 3}``.
                    ``additionalFields`` changes the fields it names and keeps the
                    others (``None`` clears one). Hive ignores ``assets`` and unknown
                    keys.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue.

            ``PATCH /project/{projectId}/graph/issues/{issueId}`` with ``fields`` as
            JSON. Fields that are not sent keep their values. Returns the updated issue.

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID (``uuid`` of an issue, not its graph ``id``).
                fields: New values under Hive's names, e.g. ``{"name": "...",
                    "status": "verified", "criticalityScore": 3}``.
                    ``additionalFields`` changes the fields it names and keeps the
                    others (``None`` clears one). Hive ignores ``assets`` and unknown
                    keys.
            """
            ...

    update_issue: __update_issue_spec

    class __update_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], changes: typing.Iterable[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Change some fields of several issues in one request.

            ``PATCH /project/{projectId}/graph/issues``. Each item is applied like
            ``update_issue``. Hive applies them in order and stops at the first unknown
            issue (404), so the items before it stay changed. Returns the updated issues.

            Args:
                project_id: Project UUID.
                changes: One dict per issue: ``uuid`` (required) and the new values,
                    e.g. ``[{"uuid": "...", "status": "verified"}]``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], changes: typing.Iterable[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Change some fields of several issues in one request.

            ``PATCH /project/{projectId}/graph/issues``. Each item is applied like
            ``update_issue``. Hive applies them in order and stops at the first unknown
            issue (404), so the items before it stay changed. Returns the updated issues.

            Args:
                project_id: Project UUID.
                changes: One dict per issue: ``uuid`` (required) and the new values,
                    e.g. ``[{"uuid": "...", "status": "verified"}]``.
            """
            ...

    update_issues: __update_issues_spec

    class __create_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issues: typing.Iterable[dict[str, typing.Any]], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Create issues in a project.

            ``POST /project/{projectId}/graph/issues``, one request for all issues.
            Returns the new issues in the order given.

            Args:
                project_id: Project UUID.
                issues: Issues under Hive's names: ``name`` (required), ``status``,
                    ``criticalityScore``, ``probabilityScore``, ``weaknessType``,
                    ``ips``, ``hostnames``, ``additionalFields`` (descriptions and the
                    fields of the project's issue schema).
                **params: Query parameters: ``sourceType``, stored as the issues'
                    ``issueSourceType`` (``Manual`` if not given).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issues: typing.Iterable[dict[str, typing.Any]], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Create issues in a project.

            ``POST /project/{projectId}/graph/issues``, one request for all issues.
            Returns the new issues in the order given.

            Args:
                project_id: Project UUID.
                issues: Issues under Hive's names: ``name`` (required), ``status``,
                    ``criticalityScore``, ``probabilityScore``, ``weaknessType``,
                    ``ips``, ``hostnames``, ``additionalFields`` (descriptions and the
                    fields of the project's issue schema).
                **params: Query parameters: ``sourceType``, stored as the issues'
                    ``issueSourceType`` (``Manual`` if not given).
            """
            ...

    create_issues: __create_issues_spec

    class __create_issue_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue: dict[str, typing.Any], **params: typing.Any) -> dict[str, typing.Any]:
            """Create an issue in a project.

            ``create_issues`` with one issue. Returns the new issue.

            Args:
                project_id: Project UUID.
                issue: The issue, as for ``create_issues``.
                **params: Query parameters, as for ``create_issues``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue: dict[str, typing.Any], **params: typing.Any) -> dict[str, typing.Any]:
            """Create an issue in a project.

            ``create_issues`` with one issue. Returns the new issue.

            Args:
                project_id: Project UUID.
                issue: The issue, as for ``create_issues``.
                **params: Query parameters, as for ``create_issues``.
            """
            ...

    create_issue: __create_issue_spec

    class __delete_issue_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue.

            ``DELETE /project/{projectId}/graph/issues/{issueId}``. Returns the deleted
            issue.

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID (``uuid`` of an issue, not its graph ``id``).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue.

            ``DELETE /project/{projectId}/graph/issues/{issueId}``. Returns the deleted
            issue.

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID (``uuid`` of an issue, not its graph ``id``).
            """
            ...

    delete_issue: __delete_issue_spec

    class __delete_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_ids: typing.Iterable[int]) -> None:
            """Delete several issues in one request.

            ``POST /project/{projectId}/graph/issues/mass_delete/``. Ids that are not
            issues of this project are skipped without an error.

            Args:
                project_id: Project UUID.
                issue_ids: Graph ids of the issues (``id``, integers), not their UUIDs.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_ids: typing.Iterable[int]) -> None:
            """Delete several issues in one request.

            ``POST /project/{projectId}/graph/issues/mass_delete/``. Ids that are not
            issues of this project are skipped without an error.

            Args:
                project_id: Project UUID.
                issue_ids: Graph ids of the issues (``id``, integers), not their UUIDs.
            """
            ...

    delete_issues: __delete_issues_spec

    class __get_issue_status_changes_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the status history of an issue, newest first.

            ``GET /project/{projectId}/graph/issues/{issueId}/status_changes``. Each
            entry has ``newValue`` (the status), ``author``, ``datetime`` and
            ``source``.

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the status history of an issue, newest first.

            ``GET /project/{projectId}/graph/issues/{issueId}/status_changes``. Each
            entry has ``newValue`` (the status), ``author``, ``datetime`` and
            ``source``.

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID.
            """
            ...

    get_issue_status_changes: __get_issue_status_changes_spec

    class __get_issue_history_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the change history of an issue, newest first.

            ``GET /project/{projectId}/issues/{issueId}/history/``. The answer is
            ``{"items", "totalCount", "offset", "hasNext",
            "countForTheHighestLicense"}``; each entry has ``actionType`` (``CREATE``
            or ``EDIT``), ``authorUuid``, ``created`` and ``fieldsChanges`` (a list of
            ``fieldLabel``, ``previousValue``, ``nextValue``).

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID.
                **params: Query parameters: ``offset``, ``limit``, ``actionType``
                    (``CREATE`` or ``EDIT``) and ``withTrackableChanges`` (``True``:
                    only entries that changed fields, ``False``: only the others).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], issue_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Return a page of the change history of an issue, newest first.

            ``GET /project/{projectId}/issues/{issueId}/history/``. The answer is
            ``{"items", "totalCount", "offset", "hasNext",
            "countForTheHighestLicense"}``; each entry has ``actionType`` (``CREATE``
            or ``EDIT``), ``authorUuid``, ``created`` and ``fieldsChanges`` (a list of
            ``fieldLabel``, ``previousValue``, ``nextValue``).

            Args:
                project_id: Project UUID.
                issue_id: Issue UUID.
                **params: Query parameters: ``offset``, ``limit``, ``actionType``
                    (``CREATE`` or ``EDIT``) and ``withTrackableChanges`` (``True``:
                    only entries that changed fields, ``False``: only the others).
            """
            ...

    get_issue_history: __get_issue_history_spec

    class __archive_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Move a project to the archive.

            ``PUT /project/{projectId}/archive`` with ``{"archived": true}``. Returns
            the project.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Move a project to the archive.

            ``PUT /project/{projectId}/archive`` with ``{"archived": true}``. Returns
            the project.

            Args:
                project_id: Project UUID.
            """
            ...

    archive_project: __archive_project_spec

    class __activate_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Bring a project back from the archive.

            ``PUT /project/{projectId}/archive`` with ``{"archived": false}``. Returns
            the project.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Bring a project back from the archive.

            ``PUT /project/{projectId}/archive`` with ``{"archived": false}``. Returns
            the project.

            Args:
                project_id: Project UUID.
            """
            ...

    activate_project: __activate_project_spec

    class __create_project_spec(typing_extensions.Protocol):
        def __call__(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a project.

            ``POST /project``. Returns the new project. Hive allows two projects with
            the same name.

            Args:
                fields: ``name`` and ``group_id`` are required; ``description``,
                    ``start_date``, ``end_date``, ``data`` and Hive's names such as
                    ``projectTemplateID`` or ``projectScope`` are optional. ``data``
                    needs a template with a project schema (``projectTemplateID``).
            """
            ...

        async def aio(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a project.

            ``POST /project``. Returns the new project. Hive allows two projects with
            the same name.

            Args:
                fields: ``name`` and ``group_id`` are required; ``description``,
                    ``start_date``, ``end_date``, ``data`` and Hive's names such as
                    ``projectTemplateID`` or ``projectScope`` are optional. ``data``
                    needs a template with a project schema (``projectTemplateID``).
            """
            ...

    create_project: __create_project_spec

    class __delete_project_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a project.

            ``DELETE /project/{projectId}``. This cannot be undone; ``archive_project``
            hides a project and keeps it. Returns the deleted project.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a project.

            ``DELETE /project/{projectId}``. This cannot be undone; ``archive_project``
            hides a project and keeps it. Returns the deleted project.

            Args:
                project_id: Project UUID.
            """
            ...

    delete_project: __delete_project_spec

    class __move_projects_spec(typing_extensions.Protocol):
        def __call__(self, /, project_ids: typing.Iterable[typing.Union[str, uuid.UUID]], group_id: typing.Union[str, uuid.UUID]) -> None:
            """Move projects to another group.

            ``POST /project/update/group/``, one request for all projects. Hive
            moves none of them if one is unknown or the user may not edit it (400).

            Args:
                project_ids: Project UUIDs, at least one.
                group_id: UUID of the target group.
            """
            ...

        async def aio(self, /, project_ids: typing.Iterable[typing.Union[str, uuid.UUID]], group_id: typing.Union[str, uuid.UUID]) -> None:
            """Move projects to another group.

            ``POST /project/update/group/``, one request for all projects. Hive
            moves none of them if one is unknown or the user may not edit it (400).

            Args:
                project_ids: Project UUIDs, at least one.
                group_id: UUID of the target group.
            """
            ...

    move_projects: __move_projects_spec

    class __get_project_users_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the members of a project.

            ``GET /project/{projectId}/users``: the users added to the project itself,
            in the format of ``get_group_users``. Members of the project's group are
            not listed. Project owners and admins can read it.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the members of a project.

            ``GET /project/{projectId}/users``: the users added to the project itself,
            in the format of ``get_group_users``. Members of the project's group are
            not listed. Project owners and admins can read it.

            Args:
                project_id: Project UUID.
            """
            ...

    get_project_users: __get_project_users_spec

    class __add_project_users_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], users: typing.Iterable[dict[str, typing.Any]]) -> dict[str, typing.Any]:
            """Add members to a project.

            ``POST /project/{projectId}/users``. Users who are members already are left
            as they are. Returns the project.

            Args:
                project_id: Project UUID.
                users: ``[{"userId": ..., "permissionType": "EDIT"}]``, with
                    ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], users: typing.Iterable[dict[str, typing.Any]]) -> dict[str, typing.Any]:
            """Add members to a project.

            ``POST /project/{projectId}/users``. Users who are members already are left
            as they are. Returns the project.

            Args:
                project_id: Project UUID.
                users: ``[{"userId": ..., "permissionType": "EDIT"}]``, with
                    ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

    add_project_users: __add_project_users_spec

    class __update_project_user_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID], permission: str) -> dict[str, typing.Any]:
            """Change the permission of a project member.

            ``PATCH /project/{projectId}/users/{userId}``. Returns the project.

            Args:
                project_id: Project UUID.
                user_id: User UUID of a member.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID], permission: str) -> dict[str, typing.Any]:
            """Change the permission of a project member.

            ``PATCH /project/{projectId}/users/{userId}``. Returns the project.

            Args:
                project_id: Project UUID.
                user_id: User UUID of a member.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

    update_project_user: __update_project_user_spec

    class __remove_project_user_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a member from a project.

            ``DELETE /project/{projectId}/users/{userId}``. Hive keeps the last
            ``OWNER`` (409). Returns the project.

            Args:
                project_id: Project UUID.
                user_id: User UUID of a member.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a member from a project.

            ``DELETE /project/{projectId}/users/{userId}``. Hive keeps the last
            ``OWNER`` (409). Returns the project.

            Args:
                project_id: Project UUID.
                user_id: User UUID of a member.
            """
            ...

    remove_project_user: __remove_project_user_spec

    class __get_user_projects_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return all groups and projects, with the user's permission on each project (admins).

            ``GET /user/{userId}/projects/``. The answer is the group tree of
            ``get_groups`` with the projects in ``children`` too; each project has
            ``userTeamLevel``, the user's permission as a project member (``None`` if
            the user is not one).

            Args:
                user_id: User UUID.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return all groups and projects, with the user's permission on each project (admins).

            ``GET /user/{userId}/projects/``. The answer is the group tree of
            ``get_groups`` with the projects in ``children`` too; each project has
            ``userTeamLevel``, the user's permission as a project member (``None`` if
            the user is not one).

            Args:
                user_id: User UUID.
            """
            ...

    get_user_projects: __get_user_projects_spec

    class __add_user_to_projects_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID], project_ids: typing.Iterable[typing.Union[str, uuid.UUID]], permission: str) -> list[dict[str, typing.Any]]:
            """Make a user a member of several projects (admins).

            ``POST /user/{userId}/add-permission/projects/``. A user who is a member
            already gets the new permission. Nothing changes if one project is unknown
            (404). Returns the projects.

            Args:
                user_id: User UUID.
                project_ids: Project UUIDs.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID], project_ids: typing.Iterable[typing.Union[str, uuid.UUID]], permission: str) -> list[dict[str, typing.Any]]:
            """Make a user a member of several projects (admins).

            ``POST /user/{userId}/add-permission/projects/``. A user who is a member
            already gets the new permission. Nothing changes if one project is unknown
            (404). Returns the projects.

            Args:
                user_id: User UUID.
                project_ids: Project UUIDs.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

    add_user_to_projects: __add_user_to_projects_spec

    class __remove_user_from_projects_spec(typing_extensions.Protocol):
        def __call__(self, /, user_id: typing.Union[str, uuid.UUID], project_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Remove a user from several projects (admins).

            ``POST /user/{userId}/remove-permission/projects/``. Unlike
            ``remove_project_user``, Hive removes the last owner too. Returns the
            projects the user was removed from.

            Args:
                user_id: User UUID.
                project_ids: Project UUIDs.
            """
            ...

        async def aio(self, /, user_id: typing.Union[str, uuid.UUID], project_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> list[dict[str, typing.Any]]:
            """Remove a user from several projects (admins).

            ``POST /user/{userId}/remove-permission/projects/``. Unlike
            ``remove_project_user``, Hive removes the last owner too. Returns the
            projects the user was removed from.

            Args:
                user_id: User UUID.
                project_ids: Project UUIDs.
            """
            ...

    remove_user_from_projects: __remove_user_from_projects_spec

    class __add_users_to_projects_spec(typing_extensions.Protocol):
        def __call__(self, /, user_ids: typing.Iterable[typing.Union[str, uuid.UUID]], project_ids: typing.Iterable[typing.Union[str, uuid.UUID]], permission: str) -> list[dict[str, typing.Any]]:
            """Make several users members of several projects (admins).

            ``POST /users/add-permission/projects/``, like ``add_user_to_projects`` for
            each user. Nothing changes if one user or project is unknown (404).
            Returns the projects.

            Args:
                user_ids: User UUIDs.
                project_ids: Project UUIDs.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

        async def aio(self, /, user_ids: typing.Iterable[typing.Union[str, uuid.UUID]], project_ids: typing.Iterable[typing.Union[str, uuid.UUID]], permission: str) -> list[dict[str, typing.Any]]:
            """Make several users members of several projects (admins).

            ``POST /users/add-permission/projects/``, like ``add_user_to_projects`` for
            each user. Nothing changes if one user or project is unknown (404).
            Returns the projects.

            Args:
                user_ids: User UUIDs.
                project_ids: Project UUIDs.
                permission: ``OWNER``, ``EDIT`` or ``READONLY``.
            """
            ...

    add_users_to_projects: __add_users_to_projects_spec

    class __get_issue_schemas_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return all issue schemas.

            ``GET /customization/issues/``. An issue schema (Hive calls it a
            customization) defines the fields of the issues of the projects it is
            linked to; ``isDefault`` marks the one new projects get.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return all issue schemas.

            ``GET /customization/issues/``. An issue schema (Hive calls it a
            customization) defines the fields of the issues of the projects it is
            linked to; ``isDefault`` marks the one new projects get.
            """
            ...

    get_issue_schemas: __get_issue_schemas_spec

    class __get_issue_schema_spec(typing_extensions.Protocol):
        def __call__(self, /, schema_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue schema by id.

            ``GET /customization/issues/{customizationId}/``.

            Args:
                schema_id: Issue schema UUID.
            """
            ...

        async def aio(self, /, schema_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue schema by id.

            ``GET /customization/issues/{customizationId}/``.

            Args:
                schema_id: Issue schema UUID.
            """
            ...

    get_issue_schema: __get_issue_schema_spec

    class __create_issue_schema_spec(typing_extensions.Protocol):
        def __call__(self, /, schema: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue schema.

            ``POST /customization/issues/``. Returns the new schema.

            Args:
                schema: Hive's schema body, sent as is: ``name``, ``description``,
                    ``order``, ``predefinedFieldsSettings`` and
                    ``additionalFieldsSettings`` are required. Start from the default
                    schema and add fields to ``additionalFieldsSettings`` (and their
                    names to ``order``). Field names must be unique and may not be
                    names of Hive's own issue fields such as ``tags`` or ``notes``
                    (403).
            """
            ...

        async def aio(self, /, schema: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue schema.

            ``POST /customization/issues/``. Returns the new schema.

            Args:
                schema: Hive's schema body, sent as is: ``name``, ``description``,
                    ``order``, ``predefinedFieldsSettings`` and
                    ``additionalFieldsSettings`` are required. Start from the default
                    schema and add fields to ``additionalFieldsSettings`` (and their
                    names to ``order``). Field names must be unique and may not be
                    names of Hive's own issue fields such as ``tags`` or ``notes``
                    (403).
            """
            ...

    create_issue_schema: __create_issue_schema_spec

    class __update_issue_schema_spec(typing_extensions.Protocol):
        def __call__(self, /, schema_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some keys of an issue schema and keep the others.

            Reads the schema (``GET /customization/issues/{customizationId}/``),
            replaces the keys given in ``changes`` and writes it back (``PUT``), since
            Hive's PUT needs the whole schema. Projects linked to the schema before
            keep their copy. Returns the updated schema.

            Args:
                schema_id: Issue schema UUID.
                changes: New values of top-level keys: ``name``, ``description``,
                    ``order``, ``additionalFieldsSettings``, ... A list such as
                    ``additionalFieldsSettings`` is replaced as a whole. Other keys are
                    not sent.
            """
            ...

        async def aio(self, /, schema_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some keys of an issue schema and keep the others.

            Reads the schema (``GET /customization/issues/{customizationId}/``),
            replaces the keys given in ``changes`` and writes it back (``PUT``), since
            Hive's PUT needs the whole schema. Projects linked to the schema before
            keep their copy. Returns the updated schema.

            Args:
                schema_id: Issue schema UUID.
                changes: New values of top-level keys: ``name``, ``description``,
                    ``order``, ``additionalFieldsSettings``, ... A list such as
                    ``additionalFieldsSettings`` is replaced as a whole. Other keys are
                    not sent.
            """
            ...

    update_issue_schema: __update_issue_schema_spec

    class __delete_issue_schema_spec(typing_extensions.Protocol):
        def __call__(self, /, schema_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue schema.

            ``DELETE /customization/issues/{customizationId}/``. Projects linked to it
            keep their copy. Returns the deleted schema.

            Args:
                schema_id: Issue schema UUID.
            """
            ...

        async def aio(self, /, schema_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue schema.

            ``DELETE /customization/issues/{customizationId}/``. Projects linked to it
            keep their copy. Returns the deleted schema.

            Args:
                schema_id: Issue schema UUID.
            """
            ...

    delete_issue_schema: __delete_issue_schema_spec

    class __get_issue_fields_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the additional issue fields of all issue schemas.

            ``GET /customization/issues/fields/``. Each field has ``name``, ``type``,
            ``isList`` and ``allowedValues``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the additional issue fields of all issue schemas.

            ``GET /customization/issues/fields/``. Each field has ``name``, ``type``,
            ``isList`` and ``allowedValues``.
            """
            ...

    get_issue_fields: __get_issue_fields_spec

    class __get_project_issue_schema_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return the issue schema of a project.

            ``GET /project/{projectId}/settings/issues/``. That is the project's copy of
            the schema it was linked to.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return the issue schema of a project.

            ``GET /project/{projectId}/settings/issues/``. That is the project's copy of
            the schema it was linked to.

            Args:
                project_id: Project UUID.
            """
            ...

    get_project_issue_schema: __get_project_issue_schema_spec

    class __set_project_issue_schema_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], schema_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Link an issue schema to a project.

            ``PUT /project/{projectId}/settings/issues/`` with ``{"id": schema_id}``. The
            project gets a copy of the schema. Hive allows it only while the project has
            no issues. Returns the project's issue schema.

            Args:
                project_id: Project UUID.
                schema_id: Issue schema UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], schema_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Link an issue schema to a project.

            ``PUT /project/{projectId}/settings/issues/`` with ``{"id": schema_id}``. The
            project gets a copy of the schema. Hive allows it only while the project has
            no issues. Returns the project's issue schema.

            Args:
                project_id: Project UUID.
                schema_id: Issue schema UUID.
            """
            ...

    set_project_issue_schema: __set_project_issue_schema_spec

    class __get_project_statuses_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the issue statuses of a project.

            ``GET /project/{projectId}/settings/issues/statuses/``. A project gets a copy
            of the global statuses (``get_statuses``) when it is created and keeps its
            own list from then on.

            Args:
                project_id: Project UUID.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the issue statuses of a project.

            ``GET /project/{projectId}/settings/issues/statuses/``. A project gets a copy
            of the global statuses (``get_statuses``) when it is created and keeps its
            own list from then on.

            Args:
                project_id: Project UUID.
            """
            ...

    get_project_statuses: __get_project_statuses_spec

    class __create_project_status_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Add an issue status to a project.

            ``POST /project/{projectId}/settings/issues/statuses/`` with ``status`` as
            JSON. Returns the status.

            Args:
                project_id: Project UUID.
                status: As for ``create_status``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Add an issue status to a project.

            ``POST /project/{projectId}/settings/issues/statuses/`` with ``status`` as
            JSON. Returns the status.

            Args:
                project_id: Project UUID.
                status: As for ``create_status``.
            """
            ...

    create_project_status: __create_project_status_spec

    class __update_project_status_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue status of a project.

            ``PATCH /project/{projectId}/settings/issues/statuses/{statusName}`` with
            ``changes`` as JSON. Returns the status.

            Args:
                project_id: Project UUID.
                name: Status name, e.g. ``verified``.
                changes: As for ``update_status``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue status of a project.

            ``PATCH /project/{projectId}/settings/issues/statuses/{statusName}`` with
            ``changes`` as JSON. Returns the status.

            Args:
                project_id: Project UUID.
                name: Status name, e.g. ``verified``.
                changes: As for ``update_status``.
            """
            ...

    update_project_status: __update_project_status_spec

    class __delete_project_status_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Delete an issue status of a project.

            ``DELETE /project/{projectId}/settings/issues/statuses/{statusName}``. Hive
            refuses (403) for system statuses and for a status issues of the project
            have. Returns the deleted status.

            Args:
                project_id: Project UUID.
                name: Status name.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Delete an issue status of a project.

            ``DELETE /project/{projectId}/settings/issues/statuses/{statusName}``. Hive
            refuses (403) for system statuses and for a status issues of the project
            have. Returns the deleted status.

            Args:
                project_id: Project UUID.
                name: Status name.
            """
            ...

    delete_project_status: __delete_project_status_spec

    class __get_statuses_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the issue statuses.

            ``GET /settings/issues/statuses/``. The ``status`` of an issue is the
            ``name`` of one of them.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the issue statuses.

            ``GET /settings/issues/statuses/``. The ``status`` of an issue is the
            ``name`` of one of them.
            """
            ...

    get_statuses: __get_statuses_spec

    class __create_status_spec(typing_extensions.Protocol):
        def __call__(self, /, status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue status.

            ``POST /settings/issues/statuses/`` with ``status`` as JSON. Projects
            created later get it; existing projects keep their own list (see
            ``create_project_status``). Returns the status.

            Args:
                status: ``name`` (the value of an issue's ``status``: lower-case
                    letters, digits and ``_``), ``displayName``, ``listOrder``,
                    ``color`` (hex, e.g. ``#5C6BC0``) and ``icon`` (e.g.
                    ``$common-ghost``) are required.
            """
            ...

        async def aio(self, /, status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue status.

            ``POST /settings/issues/statuses/`` with ``status`` as JSON. Projects
            created later get it; existing projects keep their own list (see
            ``create_project_status``). Returns the status.

            Args:
                status: ``name`` (the value of an issue's ``status``: lower-case
                    letters, digits and ``_``), ``displayName``, ``listOrder``,
                    ``color`` (hex, e.g. ``#5C6BC0``) and ``icon`` (e.g.
                    ``$common-ghost``) are required.
            """
            ...

    create_status: __create_status_spec

    class __update_status_spec(typing_extensions.Protocol):
        def __call__(self, /, name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue status.

            ``PATCH /settings/issues/statuses/{statusName}`` with ``changes`` as JSON.
            System statuses can be changed too. Existing projects keep their copy.
            Returns the status.

            Args:
                name: Status name, e.g. ``verified``.
                changes: New ``displayName``, ``listOrder``, ``color`` or ``icon``. Do
                    not send ``name``: Hive renames the status but answers 500.
            """
            ...

        async def aio(self, /, name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue status.

            ``PATCH /settings/issues/statuses/{statusName}`` with ``changes`` as JSON.
            System statuses can be changed too. Existing projects keep their copy.
            Returns the status.

            Args:
                name: Status name, e.g. ``verified``.
                changes: New ``displayName``, ``listOrder``, ``color`` or ``icon``. Do
                    not send ``name``: Hive renames the status but answers 500.
            """
            ...

    update_status: __update_status_spec

    class __delete_status_spec(typing_extensions.Protocol):
        def __call__(self, /, name: str) -> dict[str, typing.Any]:
            """Delete an issue status.

            ``DELETE /settings/issues/statuses/{statusName}``. System statuses cannot be
            deleted (403). Existing projects keep their copy. Returns the deleted
            status.

            Args:
                name: Status name.
            """
            ...

        async def aio(self, /, name: str) -> dict[str, typing.Any]:
            """Delete an issue status.

            ``DELETE /settings/issues/statuses/{statusName}``. System statuses cannot be
            deleted (403). Existing projects keep their copy. Returns the deleted
            status.

            Args:
                name: Status name.
            """
            ...

    delete_status: __delete_status_spec

    class __get_issue_templates_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the issue templates of all packs.

            ``GET /templates/issues``. Each template has ``id``, ``name``,
            ``templateFields`` (issue field -> value), ``templateSchema`` (definitions
            of the fields that are not Hive's own), ``keyWords``, ``edited``,
            ``packId`` and ``pack``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the issue templates of all packs.

            ``GET /templates/issues``. Each template has ``id``, ``name``,
            ``templateFields`` (issue field -> value), ``templateSchema`` (definitions
            of the fields that are not Hive's own), ``keyWords``, ``edited``,
            ``packId`` and ``pack``.
            """
            ...

    get_issue_templates: __get_issue_templates_spec

    class __create_issue_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue template in the default pack.

            ``POST /templates/issues`` with ``template`` as JSON. Returns the template.

            Args:
                template: ``name``, ``templateFields`` and ``templateSchema`` are
                    required, ``keyWords`` (a string) is optional. Every field of
                    ``templateSchema`` needs a value in ``templateFields``.
            """
            ...

        async def aio(self, /, template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue template in the default pack.

            ``POST /templates/issues`` with ``template`` as JSON. Returns the template.

            Args:
                template: ``name``, ``templateFields`` and ``templateSchema`` are
                    required, ``keyWords`` (a string) is optional. Every field of
                    ``templateSchema`` needs a value in ``templateFields``.
            """
            ...

    create_issue_template: __create_issue_template_spec

    class __get_issue_template_fields_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the fields defined in the schemas of all issue templates.

            ``GET /templates/issues/fields/``. Each field has ``name``, ``type``,
            ``isList`` and ``allowedValues``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the fields defined in the schemas of all issue templates.

            ``GET /templates/issues/fields/``. Each field has ``name``, ``type``,
            ``isList`` and ``allowedValues``.
            """
            ...

    get_issue_template_fields: __get_issue_template_fields_spec

    class __export_issue_template_pack_spec(typing_extensions.Protocol):
        def __call__(self, /, pack: dict[str, typing.Any]) -> bytes:
            """Export selected templates with their pack metadata as ZIP bytes.

            ``POST /templates/issues/packs/export/``. Pass Hive's ``name`` and
            ``templates`` (entries with ``id`` and ``packId``), plus optional pack fields.
            """
            ...

        async def aio(self, /, pack: dict[str, typing.Any]) -> bytes:
            """Export selected templates with their pack metadata as ZIP bytes.

            ``POST /templates/issues/packs/export/``. Pass Hive's ``name`` and
            ``templates`` (entries with ``id`` and ``packId``), plus optional pack fields.
            """
            ...

    export_issue_template_pack: __export_issue_template_pack_spec

    class __import_issue_template_pack_spec(typing_extensions.Protocol):
        def __call__(self, /, content: bytes) -> dict[str, typing.Any]:
            """Import a template pack ZIP and return Hive's import summary.

            ``POST /templates/issues/packs/import/``.
            """
            ...

        async def aio(self, /, content: bytes) -> dict[str, typing.Any]:
            """Import a template pack ZIP and return Hive's import summary.

            ``POST /templates/issues/packs/import/``.
            """
            ...

    import_issue_template_pack: __import_issue_template_pack_spec

    class __get_issue_template_packs_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """Return the issue template packs.

            ``GET /templates/issues/packs``. The pack named ``default`` always exists.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """Return the issue template packs.

            ``GET /templates/issues/packs``. The pack named ``default`` always exists.
            """
            ...

    get_issue_template_packs: __get_issue_template_packs_spec

    class __create_issue_template_pack_spec(typing_extensions.Protocol):
        def __call__(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue template pack.

            ``POST /templates/issues/packs`` with ``fields`` as JSON. Returns the pack.

            Args:
                fields: ``name`` is required; ``description``, ``version``,
                    ``locale`` and ``author`` are optional. A name that exists gets a
                    number appended.
            """
            ...

        async def aio(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue template pack.

            ``POST /templates/issues/packs`` with ``fields`` as JSON. Returns the pack.

            Args:
                fields: ``name`` is required; ``description``, ``version``,
                    ``locale`` and ``author`` are optional. A name that exists gets a
                    number appended.
            """
            ...

    create_issue_template_pack: __create_issue_template_pack_spec

    class __get_issue_template_pack_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue template pack by id.

            ``GET /templates/issues/packs/{packId}/info``.

            Args:
                pack_id: Pack UUID.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue template pack by id.

            ``GET /templates/issues/packs/{packId}/info``.

            Args:
                pack_id: Pack UUID.
            """
            ...

    get_issue_template_pack: __get_issue_template_pack_spec

    class __update_issue_template_pack_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue template pack.

            ``PATCH /templates/issues/packs/{packId}/info`` with ``changes`` as JSON.
            Returns the pack.

            Args:
                pack_id: Pack UUID.
                changes: New ``name``, ``description``, ``version``, ``locale`` or
                    ``author``.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue template pack.

            ``PATCH /templates/issues/packs/{packId}/info`` with ``changes`` as JSON.
            Returns the pack.

            Args:
                pack_id: Pack UUID.
                changes: New ``name``, ``description``, ``version``, ``locale`` or
                    ``author``.
            """
            ...

    update_issue_template_pack: __update_issue_template_pack_spec

    class __delete_issue_template_pack_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue template pack with its templates.

            ``DELETE /templates/issues/packs/{packId}/info``. The default pack cannot
            be deleted (403). Returns the deleted pack.

            Args:
                pack_id: Pack UUID.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue template pack with its templates.

            ``DELETE /templates/issues/packs/{packId}/info``. The default pack cannot
            be deleted (403). Returns the deleted pack.

            Args:
                pack_id: Pack UUID.
            """
            ...

    delete_issue_template_pack: __delete_issue_template_pack_spec

    class __get_pack_issue_templates_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the issue templates of a pack.

            ``GET /templates/issues/packs/{packId}``, in the format of
            ``get_issue_templates``.

            Args:
                pack_id: Pack UUID.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Return the issue templates of a pack.

            ``GET /templates/issues/packs/{packId}``, in the format of
            ``get_issue_templates``.

            Args:
                pack_id: Pack UUID.
            """
            ...

    get_pack_issue_templates: __get_pack_issue_templates_spec

    class __create_pack_issue_template_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID], template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue template in a pack.

            ``POST /templates/issues/packs/{packId}`` with ``template`` as JSON.
            Returns the template.

            Args:
                pack_id: Pack UUID.
                template: As for ``create_issue_template``.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID], template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create an issue template in a pack.

            ``POST /templates/issues/packs/{packId}`` with ``template`` as JSON.
            Returns the template.

            Args:
                pack_id: Pack UUID.
                template: As for ``create_issue_template``.
            """
            ...

    create_pack_issue_template: __create_pack_issue_template_spec

    class __get_issue_template_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID], template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue template by id.

            ``GET /templates/issues/packs/{packId}/{templateId}``.

            Args:
                pack_id: UUID of the template's pack (``packId``).
                template_id: Template UUID.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID], template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return an issue template by id.

            ``GET /templates/issues/packs/{packId}/{templateId}``.

            Args:
                pack_id: UUID of the template's pack (``packId``).
                template_id: Template UUID.
            """
            ...

    get_issue_template: __get_issue_template_spec

    class __update_issue_template_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID], template_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue template and keep the others.

            Reads the template (``GET /templates/issues/packs/{packId}/{templateId}``),
            replaces the keys given in ``changes`` and writes it back (``PUT``), since
            Hive's PUT replaces the whole template. Returns the updated template.

            Args:
                pack_id: UUID of the template's pack.
                template_id: Template UUID.
                changes: New values of ``name``, ``templateFields``,
                    ``templateSchema`` or ``keyWords`` (``None`` clears it). A dict
                    such as ``templateFields`` is replaced as a whole. Other keys are
                    not sent.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID], template_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change some fields of an issue template and keep the others.

            Reads the template (``GET /templates/issues/packs/{packId}/{templateId}``),
            replaces the keys given in ``changes`` and writes it back (``PUT``), since
            Hive's PUT replaces the whole template. Returns the updated template.

            Args:
                pack_id: UUID of the template's pack.
                template_id: Template UUID.
                changes: New values of ``name``, ``templateFields``,
                    ``templateSchema`` or ``keyWords`` (``None`` clears it). A dict
                    such as ``templateFields`` is replaced as a whole. Other keys are
                    not sent.
            """
            ...

    update_issue_template: __update_issue_template_spec

    class __delete_issue_template_spec(typing_extensions.Protocol):
        def __call__(self, /, pack_id: typing.Union[str, uuid.UUID], template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue template.

            ``DELETE /templates/issues/packs/{packId}/{templateId}``. Returns the
            deleted template.

            Args:
                pack_id: UUID of the template's pack.
                template_id: Template UUID.
            """
            ...

        async def aio(self, /, pack_id: typing.Union[str, uuid.UUID], template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete an issue template.

            ``DELETE /templates/issues/packs/{packId}/{templateId}``. Returns the
            deleted template.

            Args:
                pack_id: UUID of the template's pack.
                template_id: Template UUID.
            """
            ...

    delete_issue_template: __delete_issue_template_spec

    class __get_saved_filters_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID, None] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return the saved filters the user can see, by kind.

            ``GET /filters``. The answer is ``{"libraryFilters", "userFilters",
            "projectFilters"}``, each a list of ``{"filterUuid", "filterName",
            "filterText"}``. Without ``project_id`` there are no project filters (the
            library sends ``project=false``: Hive needs a project for them).

            Args:
                project_id: Project UUID: adds the filters of this project.
                **params: Query parameters: ``library``, ``user`` and ``project``
                    (``False`` leaves that kind out).
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID, None] = None, **params: typing.Any) -> dict[str, typing.Any]:
            """Return the saved filters the user can see, by kind.

            ``GET /filters``. The answer is ``{"libraryFilters", "userFilters",
            "projectFilters"}``, each a list of ``{"filterUuid", "filterName",
            "filterText"}``. Without ``project_id`` there are no project filters (the
            library sends ``project=false``: Hive needs a project for them).

            Args:
                project_id: Project UUID: adds the filters of this project.
                **params: Query parameters: ``library``, ``user`` and ``project``
                    (``False`` leaves that kind out).
            """
            ...

    get_saved_filters: __get_saved_filters_spec

    class __get_saved_filter_spec(typing_extensions.Protocol):
        def __call__(self, /, filter_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a saved filter by id.

            ``GET /filters/{filterId}``: ``{"filterUuid", "filterName", "filterText"}``.

            Args:
                filter_id: Filter UUID (``filterUuid``).
            """
            ...

        async def aio(self, /, filter_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return a saved filter by id.

            ``GET /filters/{filterId}``: ``{"filterUuid", "filterName", "filterText"}``.

            Args:
                filter_id: Filter UUID (``filterUuid``).
            """
            ...

    get_saved_filter: __get_saved_filter_spec

    class __create_saved_filter_spec(typing_extensions.Protocol):
        def __call__(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Save a filter.

            ``POST /filters`` with ``fields`` as JSON. Hive saves one filter for each
            kind set to ``True`` and returns them by kind: ``{"userFilter": {...},
            "libraryFilter": {...}, "projectFilter": {...}}`` (``{}`` when no kind is
            set).

            Args:
                fields: ``filterName`` and ``filterText`` are required; the kinds:
                    ``userFilter`` (only for the user), ``libraryFilter`` (for
                    everyone), ``projectFilter`` (for the members of the project
                    ``projectUuid``).
            """
            ...

        async def aio(self, /, fields: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Save a filter.

            ``POST /filters`` with ``fields`` as JSON. Hive saves one filter for each
            kind set to ``True`` and returns them by kind: ``{"userFilter": {...},
            "libraryFilter": {...}, "projectFilter": {...}}`` (``{}`` when no kind is
            set).

            Args:
                fields: ``filterName`` and ``filterText`` are required; the kinds:
                    ``userFilter`` (only for the user), ``libraryFilter`` (for
                    everyone), ``projectFilter`` (for the members of the project
                    ``projectUuid``).
            """
            ...

    create_saved_filter: __create_saved_filter_spec

    class __update_saved_filter_spec(typing_extensions.Protocol):
        def __call__(self, /, filter_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change the name or the text of a saved filter.

            ``PATCH /filters/{filterId}`` with ``changes`` as JSON. Returns the filter.

            Args:
                filter_id: Filter UUID.
                changes: New ``filterName`` and/or ``filterText``. Hive ignores other
                    keys.
            """
            ...

        async def aio(self, /, filter_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Change the name or the text of a saved filter.

            ``PATCH /filters/{filterId}`` with ``changes`` as JSON. Returns the filter.

            Args:
                filter_id: Filter UUID.
                changes: New ``filterName`` and/or ``filterText``. Hive ignores other
                    keys.
            """
            ...

    update_saved_filter: __update_saved_filter_spec

    class __delete_saved_filter_spec(typing_extensions.Protocol):
        def __call__(self, /, filter_id: typing.Union[str, uuid.UUID]) -> None:
            """Delete a saved filter.

            ``DELETE /filters/{filterId}``.

            Args:
                filter_id: Filter UUID.
            """
            ...

        async def aio(self, /, filter_id: typing.Union[str, uuid.UUID]) -> None:
            """Delete a saved filter.

            ``DELETE /filters/{filterId}``.

            Args:
                filter_id: Filter UUID.
            """
            ...

    delete_saved_filter: __delete_saved_filter_spec

    class __get_checklist_templates_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """List the available checklist templates.

            ``GET /templates/checklists``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """List the available checklist templates.

            ``GET /templates/checklists``.
            """
            ...

    get_checklist_templates: __get_checklist_templates_spec

    class __get_checklist_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read a checklist template by UUID.

            ``GET /templates/checklists/{templateId}``.
            """
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Read a checklist template by UUID.

            ``GET /templates/checklists/{templateId}``.
            """
            ...

    get_checklist_template: __get_checklist_template_spec

    class __create_checklist_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a reusable template from a tree of checklist items.

            ``POST /templates/checklists``.
            """
            ...

        async def aio(self, /, template: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a reusable template from a tree of checklist items.

            ``POST /templates/checklists``.
            """
            ...

    create_checklist_template: __create_checklist_template_spec

    class __update_checklist_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a checklist template.

            ``PATCH /templates/checklists/{templateId}``.
            """
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a checklist template.

            ``PATCH /templates/checklists/{templateId}``.
            """
            ...

    update_checklist_template: __update_checklist_template_spec

    class __delete_checklist_template_spec(typing_extensions.Protocol):
        def __call__(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a checklist template.

            ``DELETE /templates/checklists/{templateId}``.
            """
            ...

        async def aio(self, /, template_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a checklist template.

            ``DELETE /templates/checklists/{templateId}``.
            """
            ...

    delete_checklist_template: __delete_checklist_template_spec

    class __get_checklist_status_templates_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """List the global checklist status templates.

            ``GET /settings/checklist/statuses/``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """List the global checklist status templates.

            ``GET /settings/checklist/statuses/``.
            """
            ...

    get_checklist_status_templates: __get_checklist_status_templates_spec

    class __create_checklist_status_template_spec(typing_extensions.Protocol):
        def __call__(self, /, status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a global checklist status template.

            ``POST /settings/checklist/statuses/``.
            """
            ...

        async def aio(self, /, status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a global checklist status template.

            ``POST /settings/checklist/statuses/``.
            """
            ...

    create_checklist_status_template: __create_checklist_status_template_spec

    class __update_checklist_status_template_spec(typing_extensions.Protocol):
        def __call__(self, /, name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a global checklist status template.

            ``PATCH /settings/checklist/status/{name}/``.
            """
            ...

        async def aio(self, /, name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a global checklist status template.

            ``PATCH /settings/checklist/status/{name}/``.
            """
            ...

    update_checklist_status_template: __update_checklist_status_template_spec

    class __delete_checklist_status_template_spec(typing_extensions.Protocol):
        def __call__(self, /, name: str) -> dict[str, typing.Any]:
            """Delete a global checklist status template.

            ``DELETE /settings/checklist/status/{name}/``.
            """
            ...

        async def aio(self, /, name: str) -> dict[str, typing.Any]:
            """Delete a global checklist status template.

            ``DELETE /settings/checklist/status/{name}/``.
            """
            ...

    delete_checklist_status_template: __delete_checklist_status_template_spec

    class __get_project_checklist_statuses_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List a project's checklist statuses.

            ``GET /project/{projectId}/checklist/statuses/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List a project's checklist statuses.

            ``GET /project/{projectId}/checklist/statuses/``.
            """
            ...

    get_project_checklist_statuses: __get_project_checklist_statuses_spec

    class __create_project_checklist_status_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a checklist status on a project.

            ``POST /project/{projectId}/checklist/statuses/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], status: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a checklist status on a project.

            ``POST /project/{projectId}/checklist/statuses/``.
            """
            ...

    create_project_checklist_status: __create_project_checklist_status_spec

    class __update_project_checklist_status_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a project's checklist status.

            ``PATCH /project/{projectId}/checklist/status/{name}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], name: str, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to a project's checklist status.

            ``PATCH /project/{projectId}/checklist/status/{name}/``.
            """
            ...

    update_project_checklist_status: __update_project_checklist_status_spec

    class __delete_project_checklist_status_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Delete a checklist status from a project.

            ``DELETE /project/{projectId}/checklist/status/{name}/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], name: str) -> dict[str, typing.Any]:
            """Delete a checklist status from a project.

            ``DELETE /project/{projectId}/checklist/status/{name}/``.
            """
            ...

    delete_project_checklist_status: __delete_project_checklist_status_spec

    class __get_project_checklist_status_statistics_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Read checklist status counts for a project.

            ``GET /project/{projectId}/checklist/statuses/statistics/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Read checklist status counts for a project.

            ``GET /project/{projectId}/checklist/statuses/statistics/``.
            """
            ...

    get_project_checklist_status_statistics: __get_project_checklist_status_statistics_spec

    class __get_checklist_history_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], checklist_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Read a page of history for a checklist item UUID.

            ``GET /project/{projectId}/checklists/{checklistId}/history/``.
            Query parameters: offset, limit, actionType and withTrackableChanges.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], checklist_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> dict[str, typing.Any]:
            """Read a page of history for a checklist item UUID.

            ``GET /project/{projectId}/checklists/{checklistId}/history/``.
            Query parameters: offset, limit, actionType and withTrackableChanges.
            """
            ...

    get_checklist_history: __get_checklist_history_spec

    class __get_project_checklist_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Read the project checklist tree.

            ``GET /project/{projectId}/graph/checklist``.
            Query parameters: objView.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Read the project checklist tree.

            ``GET /project/{projectId}/graph/checklist``.
            Query parameters: objView.
            """
            ...

    get_project_checklist: __get_project_checklist_spec

    class __get_checklist_dashboard_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Read daily checklist statistics for a project.

            ``GET /project/{projectId}/graph/checklist/dashboard/``.
            Query parameters: endDate and dayNumber.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], **params: typing.Any) -> list[dict[str, typing.Any]]:
            """Read daily checklist statistics for a project.

            ``GET /project/{projectId}/graph/checklist/dashboard/``.
            Query parameters: endDate and dayNumber.
            """
            ...

    get_checklist_dashboard: __get_checklist_dashboard_spec

    class __export_checklist_items_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], checklist_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> bytes:
            """Export selected checklist items by UUID as ZIP bytes.

            ``POST /project/{projectId}/graph/checklist/export_items/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], checklist_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> bytes:
            """Export selected checklist items by UUID as ZIP bytes.

            ``POST /project/{projectId}/graph/checklist/export_items/``.
            """
            ...

    export_checklist_items: __export_checklist_items_spec

    class __import_checklist_items_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], content: bytes) -> dict[str, typing.Any]:
            """Import a checklist ZIP into a project and return its task id.

            ``POST /project/{projectId}/graph/checklist/import_items/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], content: bytes) -> dict[str, typing.Any]:
            """Import a checklist ZIP into a project and return its task id.

            ``POST /project/{projectId}/graph/checklist/import_items/``.
            """
            ...

    import_checklist_items: __import_checklist_items_spec

    class __create_checklist_items_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], items: typing.Iterable[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Create checklist items, including any nested children.

            ``POST /project/{projectId}/graph/checklist/items``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], items: typing.Iterable[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Create checklist items, including any nested children.

            ``POST /project/{projectId}/graph/checklist/items``.
            """
            ...

    create_checklist_items: __create_checklist_items_spec

    class __update_checklist_items_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], changes: typing.Iterable[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Apply partial changes to multiple checklist items by graph ID.

            ``PATCH /project/{projectId}/graph/checklist/items``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], changes: typing.Iterable[dict[str, typing.Any]]) -> list[dict[str, typing.Any]]:
            """Apply partial changes to multiple checklist items by graph ID.

            ``PATCH /project/{projectId}/graph/checklist/items``.
            """
            ...

    update_checklist_items: __update_checklist_items_spec

    class __update_checklist_item_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_id: int, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to one checklist item by graph ID.

            ``PATCH /project/{projectId}/graph/checklist/items/{itemId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_id: int, changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Apply partial changes to one checklist item by graph ID.

            ``PATCH /project/{projectId}/graph/checklist/items/{itemId}``.
            """
            ...

    update_checklist_item: __update_checklist_item_spec

    class __delete_checklist_item_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_id: int) -> dict[str, typing.Any]:
            """Delete one checklist item by graph ID.

            ``DELETE /project/{projectId}/graph/checklist/items/{itemId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_id: int) -> dict[str, typing.Any]:
            """Delete one checklist item by graph ID.

            ``DELETE /project/{projectId}/graph/checklist/items/{itemId}``.
            """
            ...

    delete_checklist_item: __delete_checklist_item_spec

    class __delete_checklist_items_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_ids: typing.Iterable[int]) -> list[dict[str, typing.Any]]:
            """Delete multiple checklist items by graph ID.

            ``POST /project/{projectId}/graph/checklist/delete_items/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_ids: typing.Iterable[int]) -> list[dict[str, typing.Any]]:
            """Delete multiple checklist items by graph ID.

            ``POST /project/{projectId}/graph/checklist/delete_items/``.
            """
            ...

    delete_checklist_items: __delete_checklist_items_spec

    class __assign_checklist_items_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_ids: typing.Iterable[int], user_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Assign the specified checklist items to a user.

            ``PUT /project/{projectId}/graph/checklist/set_assignee/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_ids: typing.Iterable[int], user_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """Assign the specified checklist items to a user.

            ``PUT /project/{projectId}/graph/checklist/set_assignee/``.
            """
            ...

    assign_checklist_items: __assign_checklist_items_spec

    class __unassign_checklist_items_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_ids: typing.Iterable[int]) -> list[dict[str, typing.Any]]:
            """Clear the assignee of the specified checklist items.

            ``PUT /project/{projectId}/graph/checklist/unset_assignee/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_ids: typing.Iterable[int]) -> list[dict[str, typing.Any]]:
            """Clear the assignee of the specified checklist items.

            ``PUT /project/{projectId}/graph/checklist/unset_assignee/``.
            """
            ...

    unassign_checklist_items: __unassign_checklist_items_spec

    class __link_checklist_nodes_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], node_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> None:
            """Link checklist items to existing graph nodes using their UUIDs.

            ``POST /project/{projectId}/graph/checklist/connections/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], node_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> None:
            """Link checklist items to existing graph nodes using their UUIDs.

            ``POST /project/{projectId}/graph/checklist/connections/``.
            """
            ...

    link_checklist_nodes: __link_checklist_nodes_spec

    class __update_checklist_node_link_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_uuid: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID], done: str, resolution: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Set the completion state and optional resolution of a checklist link.

            ``PATCH /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_uuid: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID], done: str, resolution: typing.Optional[str] = None) -> dict[str, typing.Any]:
            """Set the completion state and optional resolution of a checklist link.

            ``PATCH /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}``.
            """
            ...

    update_checklist_node_link: __update_checklist_node_link_spec

    class __unlink_checklist_node_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_uuid: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a checklist item's link to a graph node and return the item.

            ``DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_uuid: typing.Union[str, uuid.UUID], node_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a checklist item's link to a graph node and return the item.

            ``DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}``.
            """
            ...

    unlink_checklist_node: __unlink_checklist_node_spec

    class __link_checklist_issues_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], issue_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> None:
            """Link checklist items to existing issues using their UUIDs.

            ``POST /project/{projectId}/graph/checklist/connections/issues/``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_uuids: typing.Iterable[typing.Union[str, uuid.UUID]], issue_uuids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> None:
            """Link checklist items to existing issues using their UUIDs.

            ``POST /project/{projectId}/graph/checklist/connections/issues/``.
            """
            ...

    link_checklist_issues: __link_checklist_issues_spec

    class __unlink_checklist_issue_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], item_uuid: typing.Union[str, uuid.UUID], issue_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a checklist item’s link to an issue.

            ``DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/issues/{nodeId}``.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], item_uuid: typing.Union[str, uuid.UUID], issue_uuid: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Remove a checklist item’s link to an issue.

            ``DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/issues/{nodeId}``.
            """
            ...

    unlink_checklist_issue: __unlink_checklist_issue_spec

    class __get_component_settings_spec(typing_extensions.Protocol):
        def __call__(self, /) -> list[dict[str, typing.Any]]:
            """List the component definitions and their field metadata.

            ``GET /settings/components/``.
            """
            ...

        async def aio(self, /) -> list[dict[str, typing.Any]]:
            """List the component definitions and their field metadata.

            ``GET /settings/components/``.
            """
            ...

    get_component_settings: __get_component_settings_spec

    class __create_component_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, settings: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a component definition with its field settings.

            ``POST /settings/components/``. Pass Hive keys such as ``technicalName``,
            ``fieldsSettings`` and ``order``.
            """
            ...

        async def aio(self, /, settings: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a component definition with its field settings.

            ``POST /settings/components/``. Pass Hive keys such as ``technicalName``,
            ``fieldsSettings`` and ``order``.
            """
            ...

    create_component_settings: __create_component_settings_spec

    class __update_component_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], settings: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update a component definition.

            ``PATCH /settings/components/{componentSettingsId}/``. Include the
            complete ``fieldsSettings`` and ``order`` to keep the existing fields.
            Hive clears them when they are omitted.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], settings: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update a component definition.

            ``PATCH /settings/components/{componentSettingsId}/``. Include the
            complete ``fieldsSettings`` and ``order`` to keep the existing fields.
            Hive clears them when they are omitted.
            """
            ...

    update_component_settings: __update_component_settings_spec

    class __delete_component_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a component definition.

            ``DELETE /settings/components/{componentSettingsId}/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a component definition.

            ``DELETE /settings/components/{componentSettingsId}/``.
            """
            ...

    delete_component_settings: __delete_component_settings_spec

    class __upload_component_file_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], filename: str, content: bytes, content_type: str = 'application/octet-stream') -> dict[str, typing.Any]:
            """Upload a file for a component definition and return its metadata.

            ``POST /settings/components/{componentSettingsId}/file/``. Use the
            returned ``id`` to download the file or link it to a value.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], filename: str, content: bytes, content_type: str = 'application/octet-stream') -> dict[str, typing.Any]:
            """Upload a file for a component definition and return its metadata.

            ``POST /settings/components/{componentSettingsId}/file/``. Use the
            returned ``id`` to download the file or link it to a value.
            """
            ...

    upload_component_file: __upload_component_file_spec

    class __get_component_file_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download a component file as bytes.

            ``GET /settings/components/{componentSettingsId}/file/{fileId}/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download a component file as bytes.

            ``GET /settings/components/{componentSettingsId}/file/{fileId}/``.
            """
            ...

    get_component_file: __get_component_file_spec

    class __link_component_file_to_value_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Attach an uploaded component file to a saved component value.

            ``PATCH /settings/components/{componentSettingsId}/file/{fileId}/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], file_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Attach an uploaded component file to a saved component value.

            ``PATCH /settings/components/{componentSettingsId}/file/{fileId}/``.
            """
            ...

    link_component_file_to_value: __link_component_file_to_value_spec

    class __get_component_values_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List the saved values of a component definition.

            ``GET /settings/components/{componentSettingsId}/values/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID]) -> list[dict[str, typing.Any]]:
            """List the saved values of a component definition.

            ``GET /settings/components/{componentSettingsId}/values/``.
            """
            ...

    get_component_values: __get_component_values_spec

    class __create_component_value_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], value: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a saved value with a name and a ``fieldsValue`` map.

            ``POST /settings/components/{componentSettingsId}/values/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], value: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Create a saved value with a name and a ``fieldsValue`` map.

            ``POST /settings/components/{componentSettingsId}/values/``.
            """
            ...

    create_component_value: __create_component_value_spec

    class __update_component_value_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update a saved value's name or field values.

            ``PATCH /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID], changes: dict[str, typing.Any]) -> dict[str, typing.Any]:
            """Update a saved value's name or field values.

            ``PATCH /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/``.
            """
            ...

    update_component_value: __update_component_value_spec

    class __delete_component_value_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a saved value from its component definition.

            ``DELETE /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a saved value from its component definition.

            ``DELETE /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/``.
            """
            ...

    delete_component_value: __delete_component_value_spec

    class __export_component_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> bytes:
            """Export selected component definitions as JSON file bytes.

            ``POST /settings/components/export_items/``.
            """
            ...

        async def aio(self, /, settings_ids: typing.Iterable[typing.Union[str, uuid.UUID]]) -> bytes:
            """Export selected component definitions as JSON file bytes.

            ``POST /settings/components/export_items/``.
            """
            ...

    export_component_settings: __export_component_settings_spec

    class __import_component_settings_spec(typing_extensions.Protocol):
        def __call__(self, /, filename: str, content: bytes) -> list[dict[str, typing.Any]]:
            """Import a JSON file of component definitions and return their metadata.

            ``POST /settings/components/import_items/``.
            """
            ...

        async def aio(self, /, filename: str, content: bytes) -> list[dict[str, typing.Any]]:
            """Import a JSON file of component definitions and return their metadata.

            ``POST /settings/components/import_items/``.
            """
            ...

    import_component_settings: __import_component_settings_spec

    class __export_component_values_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Request a ZIP export of a component definition and its values.

            ``POST /settings/components/{componentSettingsId}/export_value/``. Returns a task id.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Request a ZIP export of a component definition and its values.

            ``POST /settings/components/{componentSettingsId}/export_value/``. Returns a task id.
            """
            ...

    export_component_values: __export_component_values_spec

    class __import_component_values_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], filename: str, content: bytes) -> dict[str, typing.Any]:
            """Import values from a ZIP into a component definition and return a task id.

            ``POST /settings/components/{componentSettingsId}/import_value/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], filename: str, content: bytes) -> dict[str, typing.Any]:
            """Import values from a ZIP into a component definition and return a task id.

            ``POST /settings/components/{componentSettingsId}/import_value/``.
            """
            ...

    import_component_values: __import_component_values_spec

    class __get_component_task_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return the current state and metadata of a component task.

            ``GET /settings/components/{componentSettingsId}/task/{taskId}/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Return the current state and metadata of a component task.

            ``GET /settings/components/{componentSettingsId}/task/{taskId}/``.
            """
            ...

    get_component_task: __get_component_task_spec

    class __get_component_task_result_spec(typing_extensions.Protocol):
        def __call__(self, /, settings_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download the available result of a component task as bytes.

            ``GET /settings/components/{componentSettingsId}/task/{taskId}/result/``.
            """
            ...

        async def aio(self, /, settings_id: typing.Union[str, uuid.UUID], task_id: typing.Union[str, uuid.UUID]) -> bytes:
            """Download the available result of a component task as bytes.

            ``GET /settings/components/{componentSettingsId}/task/{taskId}/result/``.
            """
            ...

    get_component_task_result: __get_component_task_result_spec

    class __delete_project_component_value_spec(typing_extensions.Protocol):
        def __call__(self, /, project_id: typing.Union[str, uuid.UUID], project_value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a component value attached to a project.

            ``DELETE /project/{projectId}/components/{projectComponentValueId}/``.
            Pass the UUID of the project's attached value.
            """
            ...

        async def aio(self, /, project_id: typing.Union[str, uuid.UUID], project_value_id: typing.Union[str, uuid.UUID]) -> dict[str, typing.Any]:
            """Delete a component value attached to a project.

            ``DELETE /project/{projectId}/components/{projectComponentValueId}/``.
            Pass the UUID of the project's attached value.
            """
            ...

    delete_project_component_value: __delete_project_component_value_spec

    @property
    def proxies(self) -> typing.MutableMapping[str, str]:
        """HTTP proxies by scheme, e.g. ``{"https": "http://proxy:3128"}``."""
        ...

    @proxies.setter
    def proxies(self, proxies: dict) -> None:
        ...


def _async_client_of(client: RestClient) -> hexway_hive_api.clients.async_rest_client.AsyncRestClient:
    """Return the AsyncRestClient behind a RestClient. For tests and dev tooling only.

    Its HTTP session lives on synchronicity's event loop. Do not await its methods
    on another loop.
    """
    ...
