"""Asynchronous Hive client, the one implementation behind both clients."""

import aiohttp
from typing import Any, AsyncGenerator, Iterable, MutableMapping, Optional, Self, Union
from urllib.parse import quote
from uuid import UUID

from synchronicity.async_wrap import asynccontextmanager

from hexway_hive_api.rest import exceptions
from hexway_hive_api.rest.exceptions import ClientError, HiveRestError, TransportError
from hexway_hive_api.rest.enums import ClientState
from hexway_hive_api.rest.http_client.async_http_client import AsyncHTTPClient
from hexway_hive_api.clients import _shared


class AsyncRestClient:
    """Asynchronous client for the Hive WebAPI.

    Each API method sends one request (``update_project`` sends two) and returns
    Hive's answer as parsed JSON, or ``bytes`` for a file. An error answer raises
    HiveRestError, a server that does not answer raises TransportError.
    RestClient has the same methods, made blocking.

    Attributes:
        http_client: The HTTP transport. For native async use only: its session
            belongs to the event loop the client connected on.
    """

    def __init__(self,
                 *,
                 server: Optional[str] = None,
                 api_url: Optional[str] = None,
                 username: Optional[str] = None,
                 password: Optional[str] = None,
                 proxies: Optional[dict] = None,
                 **other,
                 ) -> None:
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
        self.http_client: AsyncHTTPClient = AsyncHTTPClient()
        self._state: ClientState = ClientState.NOT_CONNECTED

        self._server: Optional[str] = server
        self._api_url: Optional[str] = api_url  # In case server uses not standard api-route
        self._username: Optional[str] = username
        self.__password: Optional[str] = password
        self.proxies = proxies

        self._cert: Optional[Union[str, tuple[str, str]]] = other.pop('cert', None)
        self.http_client.update_params(**other, cert=self._cert)

    # Public state is exposed as properties: the blocking RestClient (a synchronicity
    # wrapper of this class) only reaches properties and methods, not plain attributes.

    @property
    def state(self) -> ClientState:
        """Connection state: ``not_connected``, ``connected`` or ``disconnected``."""
        return self._state

    @property
    def server(self) -> Optional[str]:
        """Hive address from the constructor or ``connect``."""
        return self._server

    @server.setter
    def server(self, value: Optional[str]) -> None:
        self._server = value

    @property
    def api_url(self) -> Optional[str]:
        """URL the requests go to: ``scheme://host:port[/path]/api``."""
        return self._api_url

    @api_url.setter
    def api_url(self, value: Optional[str]) -> None:
        self._api_url = value

    @property
    def username(self) -> Optional[str]:
        """Login from the constructor or ``connect``."""
        return self._username

    @username.setter
    def username(self, value: Optional[str]) -> None:
        self._username = value

    @property
    def cert(self) -> Optional[Union[str, tuple[str, str]]]:
        """Client certificate for TLS: a path or a ``(cert, key)`` pair."""
        return self._cert

    @cert.setter
    def cert(self, value: Optional[Union[str, tuple[str, str]]]) -> None:
        self._cert = value

    async def connect(self,
                      *,
                      server: Optional[str] = None,
                      api_url: Optional[str] = None,
                      username: Optional[str] = None,
                      password: Optional[str] = None,
                      **other,
                      ) -> Self:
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
        if not any([server, self.server]) and not any([api_url, self.api_url]):
            raise exceptions.ServerNotFound()

        username = username or self.username
        password = password or self.__password
        if not username or not password:
            raise exceptions.RestConnectionError('You must provide username and password.')

        self.cert = other.pop('cert', None) or self.cert
        self.http_client.update_params(**other, cert=self.cert)

        self.server = server or self.server
        self.api_url = api_url or self.api_url or self.make_api_url_from(self.server)

        if '@' not in username:
            username = f'{username}@ro.ot'

        if self.state is ClientState.CONNECTED:
            await self.http_client.close()  # reconnect: never log in over a live session
        self._state = ClientState.NOT_CONNECTED
        await self.http_client.open()
        try:
            answer = await self.http_client.exchange(
                'POST', f'{self.api_url}/session', json={'userLogin': username, 'userPassword': password})
            if answer.status == 204:
                raise exceptions.MfaRequiredError()
            if not answer.cookies.get('BSESSIONID'):
                raise exceptions.AuthenticationError(
                    f'Hive answered {answer.status} but set no session cookie.', answer.status)
        except HiveRestError as e:
            await self.http_client.close()
            raise exceptions.AuthenticationError(f'Login refused: {e}', e.status_code) from e
        except TransportError as e:
            await self.http_client.close()
            raise exceptions.RestConnectionError(f'Failed to connect: {e}') from e
        except BaseException:
            await self.http_client.close()
            raise
        self._state = ClientState.CONNECTED
        return self

    async def disconnect(self) -> bool:
        """Log out and close the aiohttp session.

        ``DELETE /session``. Hive ends every session of the user, including other
        scripts and browsers. The local session is closed even when the logout
        fails. Called again, or before ``connect``, it sends nothing. Returns
        ``True``.
        """
        try:
            if self.http_client.is_open:
                await self.http_client.delete(f"{self.api_url}/session", expect='empty')
        except ClientError:
            pass  # already logged out, or the connection is gone
        finally:
            self._state = ClientState.DISCONNECTED
            await self.http_client.close()
        return True

    @asynccontextmanager
    async def connection(self, **kwargs) -> AsyncGenerator[Self, None]:
        """Stay connected for the length of a ``with`` block.

        Calls ``connect(**kwargs)`` on enter and ``disconnect()`` on exit, also
        when the block raises. ``async with`` on AsyncRestClient, ``with`` on
        RestClient.

        Args:
            **kwargs: Arguments of ``connect``.
        """
        await self.connect(**kwargs)
        try:
            yield self
        finally:
            await self.disconnect()

    @staticmethod
    def make_api_url_from(server: str, port: Optional[int] = None) -> str:
        """Build the API URL from a Hive address.

        ``https://hive.example.com`` gives ``https://hive.example.com:443/api``.

        Args:
            server: Hive address, ``http(s)://host[:port][/path]``.
            port: Port for an address without one. Default: 443 for https, 80
                for http.

        Raises:
            IncorrectServerUrl: No scheme or host, or a bad port.
        """
        return _shared.make_api_url_from(server, port)

    async def get_project(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Return a project by id.

        ``GET /project/{projectId}``. The answer includes the custom fields
        (``data``) and their definitions (``projectSchema``).

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}')

    async def get_project_dashboard(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Return issue, port, node and user statistics for a project.

        ``GET /project/{projectId}/dashboard/``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/dashboard/')

    async def get_project_feed(self, project_id: Union[str, UUID], **params: Any) -> list[dict[str, Any]]:
        """Return a slice of a project's activity feed.

        ``GET /project/{projectId}/feed``. Use ``start`` and ``number`` for pagination.
        Filters include ``entityUuid``, ``entityId``, ``parentUuid`` and lists of
        ``userId``, ``action`` and ``entityType`` values.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/feed',
                                          params=_shared.query_params(params))

    async def ping(self) -> str:
        """Return Hive's liveness reply.

        ``GET /ping``.
        """
        return await self.http_client.get(f'{self.api_url}/ping')

    async def get_server_health(self) -> dict[str, Any]:
        """Read readiness flags and task counts for the server.

        ``GET /health/``.
        """
        return await self.http_client.get(f'{self.api_url}/health/')

    async def get_service_info(self) -> dict[str, Any]:
        """Read the server's available authentication methods.

        ``GET /service/info/``.
        """
        return await self.http_client.get(f'{self.api_url}/service/info/')

    async def get_user_roles(self) -> list[dict[str, Any]]:
        """List the server's built-in user roles and their permissions.

        ``GET /service/user_roles/``.
        """
        return await self.http_client.get(f'{self.api_url}/service/user_roles/')

    async def get_transport_protocols(self) -> list[str]:
        """List the transport protocol names recognized by the server.

        ``GET /transport-protocols/``.
        """
        return await self.http_client.get(f'{self.api_url}/transport-protocols/')

    async def get_system_settings(self) -> dict[str, Any]:
        """Read the server's system-wide settings.

        ``GET /settings/system/``.
        """
        return await self.http_client.get(f'{self.api_url}/settings/system/')

    async def get_license_info(self) -> dict[str, Any]:
        """Read the installed Hive license metadata.

        ``GET /license/``.
        """
        return await self.http_client.get(f'{self.api_url}/license/')

    async def get_license_counters(self) -> dict[str, Any]:
        """Read the current license usage counters.

        ``GET /license/counter/``.
        """
        return await self.http_client.get(f'{self.api_url}/license/counter/')

    async def calculate_cvss(self, vector: str) -> dict[str, Any]:
        """Calculate the scores for a CVSS vector.

        ``POST /cvss``. Returns Hive's ``cvssScore`` and ``totalScore``.
        """
        return await self.http_client.post(f'{self.api_url}/cvss', json={'vector': vector})

    async def upload_license(self, filename: str, content: bytes) -> None:
        """Upload a license file using Hive's multipart license field.

        ``POST /license/``.
        """
        form = _shared.make_file_form({}, filename, content, 'application/octet-stream', field_name='license')
        await self.http_client.post(f'{self.api_url}/license/', data=form, expect='empty')

    async def delete_license(self) -> None:
        """Remove the installed license. Hive documents this operation as irreversible.

        ``DELETE /license/``.
        """
        await self.http_client.delete(f'{self.api_url}/license/', expect='empty')

    async def get_expired_license_counters(self) -> dict[str, Any]:
        """Read counters through Hive's expired-license route.

        ``GET /license/counter/expired/``.
        """
        return await self.http_client.get(f'{self.api_url}/license/counter/expired/')

    async def get_ldap_settings(self) -> dict[str, Any]:
        """Read the current LDAP authentication settings.

        ``GET /service/ldap/``.
        """
        return await self.http_client.get(f'{self.api_url}/service/ldap/')

    async def create_ldap_settings(self, config: dict[str, Any]) -> dict[str, Any]:
        """Configure LDAP authentication using Hive's settings object.

        ``POST /service/ldap/``.
        """
        return await self.http_client.post(f'{self.api_url}/service/ldap/', json=config)

    async def update_ldap_settings(self, config: dict[str, Any]) -> dict[str, Any]:
        """Update LDAP settings. Include the required connection and bind fields.

        ``PATCH /service/ldap/``.
        """
        return await self.http_client.patch(f'{self.api_url}/service/ldap/', json=config)

    async def delete_ldap_settings(self) -> None:
        """Remove the LDAP authentication configuration.

        ``DELETE /service/ldap/``.
        """
        await self.http_client.delete(f'{self.api_url}/service/ldap/', expect='empty')

    async def test_ldap_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        """Ask Hive to test a supplied LDAP configuration.

        ``POST /service/ldap/test/``.
        """
        return await self.http_client.post(f'{self.api_url}/service/ldap/test/', json=config)

    async def get_oidc_configs(self) -> list[dict[str, Any]]:
        """List the OpenID Connect configurations.

        ``GET /service/oidc/``.
        """
        return await self.http_client.get(f'{self.api_url}/service/oidc/')

    async def create_oidc_config(self, config: dict[str, Any]) -> dict[str, Any]:
        """Create an OpenID Connect configuration and return it.

        ``POST /service/oidc/``. Hive 2026.12.2 and newer require ``provider``, ``url``, ``realm``,
        ``scope``, ``clientID``, ``clientName``, ``clientSecret``, ``loginAttribute``,
        ``emailAttribute``, ``firstNameAttribute``, ``lastNameAttribute``,
        ``groupsAttribute`` and ``mappedGroups`` (400 names the first one missing).
        """
        return await self.http_client.post(f'{self.api_url}/service/oidc/', json=config)

    async def get_oidc_config(self, config_id: Union[str, UUID]) -> dict[str, Any]:
        """Read one OpenID Connect configuration by UUID.

        ``GET /service/oidc/{configID}/``.
        """
        return await self.http_client.get(f'{self.api_url}/service/oidc/{config_id}/')

    async def update_oidc_config(self, config_id: Union[str, UUID], config: dict[str, Any]) -> dict[str, Any]:
        """Update an OpenID Connect configuration by UUID.

        ``PATCH /service/oidc/{configID}/``.
        """
        return await self.http_client.patch(f'{self.api_url}/service/oidc/{config_id}/', json=config)

    async def delete_oidc_config(self, config_id: Union[str, UUID]) -> None:
        """Remove an OpenID Connect configuration by UUID.

        ``DELETE /service/oidc/{configID}/``.
        """
        await self.http_client.delete(f'{self.api_url}/service/oidc/{config_id}/', expect='empty')

    async def get_oidc_defaults(
        self,
        provider: str,
        url: Optional[str] = None,
        realm: Optional[str] = None,
    ) -> dict[str, Any]:
        """Read attribute and URL defaults for an OpenID Connect provider.

        ``GET /service/oidc/{provider}/defaults/``.
        """
        params = _shared.query_params({'url': url, 'realm': realm})
        return await self.http_client.get(f'{self.api_url}/service/oidc/{provider}/defaults/', params=params)

    async def test_oidc_connection(self, provider: str, config: dict[str, Any]) -> dict[str, Any]:
        """Ask Hive to check reachability of the supplied OpenID Connect provider URLs.

        ``POST /service/oidc/{provider}/test_connect/``.
        """
        return await self.http_client.post(f'{self.api_url}/service/oidc/{provider}/test_connect/', json=config)

    async def update_system_settings(self, settings: dict[str, Any]) -> dict[str, Any]:
        """Update Hive's system-wide settings and return the resulting object.

        ``PATCH /settings/system/``.
        """
        return await self.http_client.patch(f'{self.api_url}/settings/system/', json=settings)

    async def enroll_user_mfa(self, user_id: Union[str, UUID]) -> dict[str, Any]:
        """Start MFA enrollment for a user and return enrollment details.

        ``POST /user/{userId}/mfa/``.
        """
        return await self.http_client.post(f'{self.api_url}/user/{user_id}/mfa/')

    async def confirm_user_mfa(self, user_id: Union[str, UUID], mfa_token: str) -> None:
        """Confirm MFA enrollment using a code supplied by the authenticator.

        ``POST /user/{userId}/mfa/confirm/``.
        """
        await self.http_client.post(
            f'{self.api_url}/user/{user_id}/mfa/confirm/',
            json={'mfaToken': mfa_token},
            expect='empty',
        )

    async def remove_user_mfa(self, user_id: Union[str, UUID]) -> None:
        """Remove MFA enrollment for the user identified by UUID.

        ``DELETE /user/{userId}/mfa/``.
        """
        await self.http_client.delete(f'{self.api_url}/user/{user_id}/mfa/', expect='empty')

    async def get_project_tasks(self, project_id: Union[str, UUID], **params: Any) -> list[dict[str, Any]]:
        """List saved tasks in a project.

        ``GET /project/{projectId}/tasks``. Use ``start`` and ``number`` for pagination.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/tasks',
                                          params=_shared.query_params(params))

    async def get_project_task(self, project_id: Union[str, UUID], task_id: Union[str, UUID]) -> dict[str, Any]:
        """Return the current state and metadata of a saved project task.

        ``GET /project/{projectId}/tasks/{taskId}``. Use the ``taskId`` from
        ``get_project_tasks()``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/tasks/{task_id}')

    async def get_project_task_result(self, project_id: Union[str, UUID], task_id: Union[str, UUID]) -> bytes:
        """Download the available result of a project task as bytes.

        ``GET /project/{projectId}/tasks/{taskId}/result/``.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/tasks/{task_id}/result/', expect='bytes',
        )

    async def get_project_users_timeline(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Return project permission history and latest activity by user UUID.

        ``GET /project/{projectId}/users/timeline/``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/users/timeline/')

    async def get_project_pages_metadata(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the wiki pages of a project.

        ``GET /project/{projectId}/description``. Each page has ``_id`` (its graph
        node id), ``name``, ``order`` and ``uuid``.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/description')

    async def get_project_pages(self, project_id: Union[str, UUID],
                                filters: Optional[dict[str, Any]] = None, **params: Any) -> dict[str, Any]:
        """Return a page of wiki page metadata for a project.

        ``POST /project/{projectId}/description/list/``. The answer includes
        ``items``, ``totalCount``, ``offset`` and ``hasNext``.

        Args:
            project_id: Project UUID.
            filters: Hive's filter body. Use ``findFilter`` to search names and page text.
            **params: Query parameters: ``offset``, ``limit`` and ``order`` (``asc`` or ``desc``).
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/description/list/',
                                           params=_shared.query_params(params), json=dict(filters or {}))

    async def get_project_page_metadata(self, project_id: Union[str, UUID], node_id: Union[int, str]) -> dict[str, Any]:
        """Return a graph node of a project, such as a wiki page or an issue.

        ``GET /project/{projectId}/graph/nodes/{nodeId}``. The fields depend on the
        node type.

        Args:
            project_id: Project UUID.
            node_id: Graph node id, an integer (``_id`` of a wiki page, ``id`` of
                an issue).
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/nodes/{node_id}')

    async def get_graph_hosts(self, project_id: Union[str, UUID], **params: Any) -> dict[str, Any]:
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
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/paginated/',
                                          params=_shared.query_params(params))

    async def search_graph_hosts(self, project_id: Union[str, UUID], search: str,
                                 **params: Any) -> dict[str, Any]:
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
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/search/paginated/',
                                           params=_shared.query_params(params), json={'searchString': search})

    async def get_graph_nodes(self, project_id: Union[str, UUID], node_ids: list[int]) -> list[dict[str, Any]]:
        """Return several graph nodes of a project in one request.

        ``POST /project/{projectId}/graph/nodes/get-multiple/``. The same nodes as
        ``get_project_page_metadata()``, in the order of ``node_ids``.

        Args:
            project_id: Project UUID.
            node_ids: Graph node ids. An empty list is a 400, an unknown id a 404.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/nodes/get-multiple/', json=list(node_ids))

    async def get_graph_node_by_uuid(self, project_id: Union[str, UUID], node_uuid: Union[str, UUID]) -> dict[str, Any]:
        """Return a stored graph node by UUID, with fields specific to its type.

        ``GET /project/{projectId}/graph/nodes/uuid/{nodeId}``. Use the node's
        ``uuid``, for example from ``get_graph_hosts()`` or ``get_graph_apps()``.
        An unknown UUID raises ``HiveRestError`` with status 404.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/nodes/uuid/{node_uuid}')

    async def get_graph_node_neighbors(self, project_id: Union[str, UUID], node_uuid: Union[str, UUID],
                                       **params: Any) -> dict[str, Any]:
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
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/nodes/uuid/{node_uuid}/neighbors/',
            params=_shared.query_params(params))

    async def get_graph_node_counts(self, project_id: Union[str, UUID], label: str) -> list[dict[str, Any]]:
        """Return the project's graph counts grouped by the requested attribute.

        ``GET /project/{projectId}/graph/nodes/info``. Each row has a ``label``
        value and its ``count``. IP and hostname rows also include a graph ``id``.

        Args:
            project_id: Project UUID.
            label: Grouping attribute such as ``ip``, ``hostname``, ``service`` or ``port``.
                Hive returns HTTP 400 for an unsupported attribute.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/nodes/info',
                                          params={'label': label})

    async def get_graph_credentials(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """List the project's stored credential records.

        ``GET /project/{projectId}/graph/nodes/credentials/``. Hive includes the
        stored ``value`` in each record.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/nodes/credentials/')

    async def create_graph_credentials(self, project_id: Union[str, UUID],
                                       credentials: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Store credential records in the project graph and return the created records.

        ``POST /project/{projectId}/graph/nodes/credentials/``. Each record uses
        Hive's fields, including ``type`` and ``value``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/nodes/credentials/',
                                           json=credentials)

    async def parse_graph_credentials(self, project_id: Union[str, UUID],
                                      settings: dict[str, Any]) -> list[dict[str, Any]]:
        """Parse text into credential records for a project import preview.

        ``POST /project/{projectId}/graph/nodes/credentials/custom/parse``. Pass
        Hive's ``columns``, ``rowSep``, ``columnSep``, ``data`` and ``type`` fields.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/nodes/credentials/custom/parse',
                                           json=settings)

    async def get_graph_apps(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the applications of a project's graph.

        ``GET /project/{projectId}/graph/apps/``. Each has ``id``, ``uuid``, ``name``,
        ``appType``, ``parentId`` (the port node it runs on), ``parentPort``,
        ``hostnames``, ``creatorUuid`` and ``postTime``. An application created through
        its own endpoint has ``None`` in ``appType``, ``parentId`` and ``parentPort``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/apps/')

    async def get_graph_app_requests(self, project_id: Union[str, UUID], app_id: int) -> list[dict[str, Any]]:
        """Return the URIs of an application with their requests.

        ``GET /project/{projectId}/graph/apps/{appId}/requests``. One item per request
        (``uri``, ``method``, ``responseCode``, ``requestId``, ``hasNotes``), and one
        item with ``hasRequests`` false for a URI that has none.

        Args:
            project_id: Project UUID.
            app_id: Graph id of the application (``id`` in ``get_graph_apps()``).
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/apps/{app_id}/requests')

    async def create_graph_app_uris(
        self,
        project_id: Union[str, UUID],
        app_id: int,
        uris: Iterable[str],
    ) -> list[dict[str, Any]]:
        """Add URI records to the application identified by its integer graph ID.

        ``POST /project/{projectId}/graph/apps/{appId}/uris``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_id}/uris',
            json=[{'uri': uri} for uri in uris],
        )

    async def get_graph_app_uri_requests(
        self,
        project_id: Union[str, UUID],
        app_id: int,
        uri_id: int,
    ) -> list[dict[str, Any]]:
        """List stored request summaries for one URI. Use the integer application and URI IDs.

        ``GET /project/{projectId}/graph/apps/{appId}/uris/{uriId}/requests``.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_id}/uris/{uri_id}/requests',
        )

    async def create_graph_app(self, project_id: Union[str, UUID], name: str) -> dict[str, Any]:
        """Create an application in the project graph and return it.

        ``POST /project/{projectId}/graph/apps/``. The answer holds ``id``,
        ``uuid``, ``name`` and ``hostnames``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/apps/', json={'name': name})

    async def delete_graph_app(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID]) -> dict[str, Any]:
        """Delete an application by its UUID and return it.

        ``DELETE /project/{projectId}/graph/apps/{appUuid}/``. Its URIs, categories
        and saved requests go with it, and so do the links between its URIs and the
        project's checklist items and issues; those stay.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/')

    async def get_graph_app_categories(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                       **params: Any) -> list[dict[str, Any]]:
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
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/category/',
                                          params=_shared.query_params(params))

    async def create_graph_app_category(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                        name: str, *, parent_uuid: Optional[Union[str, UUID]] = None) -> dict[str, Any]:
        """Add a category to an application and return it.

        ``POST /project/{projectId}/graph/apps/{appUuid}/category/``. Names are
        unique in the application. Pass ``parent_uuid`` to nest the new category
        below another one.
        """
        body: dict[str, Any] = {'name': name}
        if parent_uuid is not None:
            body['parentCategoryUuid'] = str(parent_uuid)
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/category/',
                                           json=body)

    async def update_graph_app_category(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                        category_uuid: Union[str, UUID], name: str) -> dict[str, Any]:
        """Rename a category of an application and return it.

        ``PATCH /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/``.
        Only the name changes: the category keeps its URIs and its place in the tree.
        """
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/category/{category_uuid}/',
            json={'name': name})

    async def delete_graph_app_category(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                        category_uuid: Union[str, UUID]) -> dict[str, Any]:
        """Delete a category of an application and return it.

        ``DELETE /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/``.
        Categories nested below it are deleted too. The URIs stay, without a category.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/category/{category_uuid}/')

    async def link_graph_app_uri_categories(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                            category_uuids: Iterable[Union[str, UUID]],
                                            uri_uuids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Link URIs of an application to categories: every URI to every category.

        ``POST /project/{projectId}/graph/apps/{appUuid}/category/link/uri/bulk/``.
        Returns ``{"categoryCount", "uriCount", "relationshipsCount"}``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/category/link/uri/bulk/',
            json={'categoryUuids': [str(uuid) for uuid in category_uuids],
                  'uriUuids': [str(uuid) for uuid in uri_uuids]})

    async def unlink_graph_app_uri_categories(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                              category_uuids: Iterable[Union[str, UUID]],
                                              uri_uuids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Remove the links between URIs and categories of an application.

        ``POST /project/{projectId}/graph/apps/{appUuid}/category/unlink/uri/bulk/``.
        Returns the same counts as ``link_graph_app_uri_categories()``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/category/unlink/uri/bulk/',
            json={'categoryUuids': [str(uuid) for uuid in category_uuids],
                  'uriUuids': [str(uuid) for uuid in uri_uuids]})

    async def get_graph_app_category_uris(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                          category_uuid: Union[str, UUID], offset: int = 0, limit: int = 100,
                                          filters: Optional[dict[str, Any]] = None,
                                          **params: Any) -> dict[str, Any]:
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
        query = _shared.query_params({'offset': offset, 'limit': limit, **params})
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/category/{category_uuid}/uris/',
            params=query, json=dict(filters or {}))

    async def get_graph_app_uris(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID], offset: int = 0,
                                 limit: int = 100, filters: Optional[dict[str, Any]] = None,
                                 **params: Any) -> dict[str, Any]:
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
        query = _shared.query_params({'offset': offset, 'limit': limit, **params})
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/flat/',
                                           params=query, json=dict(filters or {}))

    async def get_graph_app_uri_tree(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID], *,
                                     uncategorized_only: bool = False) -> list[dict[str, Any]]:
        """Return the URIs of an application as a tree of path segments.

        ``GET /project/{projectId}/graph/apps/{appUuid}/uris/tree/``. Each node has
        the fields of a ``get_graph_app_uris()`` item plus ``children``. There is a
        node per path segment: ``uri`` is the segment, ``fullPath`` the whole path. A
        segment that is not a saved URI (``/api`` of ``/api/users``) has ``relevant``
        false and ``source`` ``None``.

        Args:
            uncategorized_only: Leave out the URIs that are in a category.
        """
        params = _shared.query_params({'showUncategorized': True} if uncategorized_only else {})
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/tree/',
                                          params=params)

    async def get_graph_app_uri(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                uri_uuid: Union[str, UUID]) -> dict[str, Any]:
        """Return one URI of an application with its saved requests.

        ``GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/``. Besides
        the fields of a ``get_graph_app_uris()`` item: the counts ``requestCount``,
        ``checklistCount``, ``issueCount`` and ``categoryCount``, and ``requests``.
        A saved request has ``uuid``, ``order``, the ``request`` and ``response``
        texts and the flags ``requestCutted`` and ``responseCutted``.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/{uri_uuid}/')

    async def update_graph_app_uri(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                   uri_uuid: Union[str, UUID], changes: dict[str, Any]) -> dict[str, Any]:
        """Edit a URI of an application and return it.

        ``PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/``.
        ``changes`` takes ``method``, ``status`` (the response code), ``source``,
        ``detail`` and ``contentType``; fields left out keep their values. Saved
        requests are changed with the ``*_graph_app_uri_request`` methods.
        """
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/{uri_uuid}/', json=changes)

    async def delete_graph_app_uris(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                    uri_uuids: Iterable[Union[str, UUID]]) -> list[dict[str, Any]]:
        """Delete URIs of an application by their UUIDs and return them.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uris/delete/bulk/``. The
        URIs below a deleted one in the tree go with it.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/delete/bulk/',
            json=[str(uuid) for uuid in uri_uuids])

    async def create_graph_app_uri_request(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                           uri_uuid: Union[str, UUID], request: str, response: str) -> dict[str, Any]:
        """Save an HTTP request and its response under a URI of an application.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/``.
        Pass both as raw text, from the request line or status line to the body.
        Returns the saved request: ``uuid``, ``order``, ``request``, ``response`` and
        the flags ``requestCutted`` and ``responseCutted``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/{uri_uuid}/requests/',
            json={'request': request, 'response': response})

    async def update_graph_app_uri_request(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                           uri_uuid: Union[str, UUID], request_uuid: Union[str, UUID],
                                           request: str, response: str) -> dict[str, Any]:
        """Replace the texts of a saved request and return it.

        ``PATCH /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/``.
        Both texts are required.
        """
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/{uri_uuid}/requests/{request_uuid}/',
            json={'request': request, 'response': response})

    async def delete_graph_app_uri_request(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                           uri_uuid: Union[str, UUID],
                                           request_uuid: Union[str, UUID]) -> dict[str, Any]:
        """Delete a saved request of a URI and return it.

        ``DELETE /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/requests/{requestUuid}/``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/{uri_uuid}/requests/{request_uuid}/')

    async def get_graph_app_uri_categories(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                           uri_uuid: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the categories a URI of an application is linked to.

        ``GET /project/{projectId}/graph/apps/{appUuid}/uris/{uriUuid}/categories/``.
        A flat list, nested categories included; ``uriCount`` is ``None`` here.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/{uri_uuid}/categories/')

    async def export_graph_app_uris(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                    uri_uuids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Start an export of URIs of an application and return its task id.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uris/export/``. Once the
        task is ``SUCCESS``, ``get_project_task_result()`` returns a ZIP with
        ``uris_data.json``: one record per URI with its method, status, detail,
        content type and saved requests.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/export/',
            json=[str(uuid) for uuid in uri_uuids])

    async def import_graph_app_uris(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                    content: bytes) -> dict[str, Any]:
        """Import a URI export into an application and return its task id.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uris/import/``. Pass the
        bytes of an archive ``export_graph_app_uris()`` produced. The imported URIs
        are new nodes with new UUIDs; categories and links to checklists and issues
        are not part of the archive.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uris/import/',
                                           data=content, headers={'Content-Type': 'application/octet-stream'})

    async def import_graph_app_uris_from_tool(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                              tool: str, filename: str, content: bytes) -> dict[str, Any]:
        """Import URIs from a file of another tool into an application and return its task id.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uri/import/``. ``tool`` is
        ``swagger`` (an OpenAPI 3 document), ``har``, ``burp_suite`` or
        ``zap_proxy``. An OpenAPI document gives one URI per path and method, with
        ``source`` set to the tool.
        """
        form = _shared.make_file_form({'toolName': tool}, filename, content, 'application/octet-stream',
                                      field_name='importFile')
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uri/import/',
                                           data=form)

    async def get_graph_app_uri_checklists(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                           uri_uuid: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the checklist items linked to a URI of an application.

        ``GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/checklists/``.
        A flat checklist record per item, with the state of its link to the URI in
        ``connectionDone`` and ``connectionResolution``.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uri/{uri_uuid}/checklists/')

    async def link_graph_app_uri_checklists(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                            checklist_uuids: Iterable[Union[str, UUID]],
                                            uri_uuids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Link checklist items to URIs of an application: every item to every URI.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uri/link-checklist/bulk/``.
        Returns ``{"checklistCount", "uriCount", "relationshipsCount"}``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uri/link-checklist/bulk/',
            json={'checklistUuids': [str(uuid) for uuid in checklist_uuids],
                  'uriUuids': [str(uuid) for uuid in uri_uuids]})

    async def unlink_graph_app_uri_checklists(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                              checklist_uuids: Iterable[Union[str, UUID]],
                                              uri_uuids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Remove the links between checklist items and URIs of an application.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uri/unlink-checklist/bulk/``.
        Returns the same counts as ``link_graph_app_uri_checklists()``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uri/unlink-checklist/bulk/',
            json={'checklistUuids': [str(uuid) for uuid in checklist_uuids],
                  'uriUuids': [str(uuid) for uuid in uri_uuids]})

    async def get_graph_app_uri_issues(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                       uri_uuid: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the issues linked to a URI of an application.

        ``GET /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/issues/``.
        Short issue records: ``uuid``, integer ``id``, ``name``, ``status``, the
        scores and ``weaknessType``.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uri/{uri_uuid}/issues/')

    async def link_graph_app_uri_issues(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                        uri_uuid: Union[str, UUID],
                                        issue_uuids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Link issues to a URI of an application.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/link-issue/bulk/``.
        Returns ``{"issueCount", "relationshipsCount"}``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uri/{uri_uuid}/link-issue/bulk/',
            json={'issueUuids': [str(uuid) for uuid in issue_uuids]})

    async def unlink_graph_app_uri_issues(self, project_id: Union[str, UUID], app_uuid: Union[str, UUID],
                                          uri_uuid: Union[str, UUID],
                                          issue_uuids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Remove the links between issues and a URI of an application.

        ``POST /project/{projectId}/graph/apps/{appUuid}/uri/{uriUuid}/unlink-issue/bulk/``.
        Returns the same counts as ``link_graph_app_uri_issues()``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/apps/{app_uuid}/uri/{uri_uuid}/unlink-issue/bulk/',
            json={'issueUuids': [str(uuid) for uuid in issue_uuids]})

    async def create_graph_nodes(
        self,
        project_id: Union[str, UUID],
        nodes: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Create stored graph nodes from a list of Hive records. The fields depend on the node type.

        ``POST /project/{projectId}/graph/nodes``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/nodes', json=nodes)

    async def update_graph_node(
        self,
        project_id: Union[str, UUID],
        node_id: int,
        changes: dict[str, Any],
    ) -> dict[str, Any]:
        """Edit a node by its integer graph ID. The response and accepted fields depend on the node type.

        ``PATCH /project/{projectId}/graph/nodes/{nodeId}``.
        """
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/nodes/{node_id}',
            json=changes,
        )

    async def delete_graph_node(self, project_id: Union[str, UUID], node_id: int) -> dict[str, Any]:
        """Delete a node by integer graph ID. Hive marks this route deprecated and still uses it for notes and
        other node types.

        ``DELETE /project/{projectId}/graph/nodes/{nodeId}``.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/graph/nodes/{node_id}')

    async def create_graph_relationships(
        self,
        project_id: Union[str, UUID],
        relationships: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Create relationships between existing graph nodes, identified by integer IDs in the request records.

        ``POST /project/{projectId}/graph/relationships``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/relationships',
            json=relationships,
        )

    async def delete_graph_relationship(
        self,
        project_id: Union[str, UUID],
        node_id: int,
        related_node_id: int,
    ) -> dict[str, Any]:
        """Remove a relationship between two integer node IDs and return the updated base node.

        ``DELETE /project/{projectId}/graph/relationships/{nodeId}``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/relationships/{node_id}',
            params={'relatedNode': related_node_id},
        )

    async def delete_graph_hostnames(
        self,
        project_id: Union[str, UUID],
        hostname_uuids: Iterable[Union[str, UUID]],
    ) -> list[str]:
        """Delete the supplied hostname UUIDs and return the IDs reported by Hive.

        ``DELETE /project/{projectId}/graph/nodes/hostname/``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/nodes/hostname/',
            json=[str(value) for value in hostname_uuids],
        )

    async def delete_graph_hostname_ip_links(
        self,
        project_id: Union[str, UUID],
        hostname_uuids: Iterable[Union[str, UUID]],
        ip_uuids: Iterable[Union[str, UUID]],
    ) -> None:
        """Remove host-to-IP relationships between the supplied hostname and IP UUIDs.

        ``DELETE /project/{projectId}/graph/nodes/hostname/relationship/ip/``.
        """
        body = {'hostnameUuids': [str(value) for value in hostname_uuids],
                'ipUuids': [str(value) for value in ip_uuids]}
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/nodes/hostname/relationship/ip/',
            json=body,
            expect='empty',
        )

    async def delete_graph_ips(
        self,
        project_id: Union[str, UUID],
        ip_uuids: Iterable[Union[str, UUID]],
    ) -> list[str]:
        """Delete the supplied IP node UUIDs and return the IDs reported by Hive.

        ``DELETE /project/{projectId}/graph/nodes/ip/``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/nodes/ip/',
            json=[str(value) for value in ip_uuids],
        )

    async def delete_graph_ports(
        self,
        project_id: Union[str, UUID],
        port_uuids: Iterable[Union[str, UUID]],
    ) -> list[str]:
        """Delete the supplied port UUIDs and return the IDs reported by Hive.

        ``DELETE /project/{projectId}/graph/nodes/port/``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/nodes/port/',
            json=[str(value) for value in port_uuids],
        )

    async def create_graph_node_tags(
        self,
        project_id: Union[str, UUID],
        tags: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Attach tags to existing nodes. Pass ``parentNodeUuid`` and ``tag`` in each record.

        ``POST /project/{projectId}/graph/nodes/tag/``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/nodes/tag/', json=tags)

    async def delete_graph_tag(
        self,
        project_id: Union[str, UUID],
        tag_uuid: Union[str, UUID],
    ) -> dict[str, Any]:
        """Delete a tag by UUID and remove its graph relationships.

        ``DELETE /project/{projectId}/graph/tag/{tagUuid}/``.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/graph/tag/{tag_uuid}/')

    async def attach_checklists_to_graph_search(
        self,
        project_id: Union[str, UUID],
        node_type: str,
        search: str,
        checklist_uuids: Iterable[Union[str, UUID]],
    ) -> dict[str, Any]:
        """Start attaching existing checklist items to stored nodes matching a graph search. Returns ``taskId``.

        ``POST /project/{projectId}/graph/nodes/bulk/checklist/{nodeType}/search/``.
        """
        body = {'searchString': search, 'checklists': [str(value) for value in checklist_uuids]}
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/nodes/bulk/checklist/{node_type}/search/',
            json=body,
        )

    async def tag_graph_search_matches(
        self,
        project_id: Union[str, UUID],
        node_type: str,
        search: str,
        tags: Iterable[str],
    ) -> dict[str, Any]:
        """Start tagging stored nodes matching a graph search. Returns ``taskId``.

        ``POST /project/{projectId}/graph/nodes/bulk/tag/{nodeType}/search/``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/nodes/bulk/tag/{node_type}/search/',
            json={'searchString': search, 'tags': list(tags)},
        )

    async def delete_graph_search_matches(
        self,
        project_id: Union[str, UUID],
        node_type: str,
        search: str,
        deletion_type: str,
    ) -> dict[str, Any]:
        """Start deleting stored nodes or their relationships by search. Select ``completely`` or
        ``relationship`` explicitly.

        ``DELETE /project/{projectId}/graph/nodes/bulk/{nodeType}/search/``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/nodes/bulk/{node_type}/search/',
            json={'searchString': search, 'typeDeleting': deletion_type},
        )

    async def clear_project_graph(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a project's graph. Hive returns change and progress metadata.

        ``DELETE /project/{projectId}/graph``.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/graph')

    async def import_project_graph(
        self,
        project_id: Union[str, UUID],
        filename: str,
        content: bytes,
        import_type: str,
        options: Optional[dict[str, str]] = None,
    ) -> dict[str, Any]:
        """Import a saved inventory file and return ``taskId``. Use Hive's wire names for optional multipart
        fields.

        ``POST /project/{projectId}/graph``.
        """
        fields = dict(options or {}, importType=import_type)
        form = _shared.make_file_form(fields, filename, content, 'application/octet-stream')
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph', data=form)

    async def import_parsed_project_graph(
        self,
        project_id: Union[str, UUID],
        rows: list[dict[str, Any]],
        import_type: Optional[str] = None,
        source_type: Optional[str] = None,
    ) -> dict[str, Any]:
        """Start importing already parsed inventory records and return ``taskId``.

        ``POST /project/{projectId}/graph/api``.
        """
        params = _shared.query_params({'importType': import_type, 'sourceType': source_type})
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/api',
            params=params,
            json=rows,
        )

    async def import_project_graph_rows(
        self,
        project_id: Union[str, UUID],
        payload: dict[str, Any],
        source_type: Optional[str] = None,
    ) -> dict[str, Any]:
        """Start importing custom inventory rows and return ``taskId``. Optional ``source_type`` labels the data
        source.

        ``POST /project/{projectId}/graph/custom``.
        """
        params = _shared.query_params({'sourceType': source_type})
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/custom',
            params=params,
            json=payload,
        )

    async def import_project_graph_rows_direct(
        self,
        project_id: Union[str, UUID],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Import inventory rows through Hive's direct route and return import metadata.

        ``POST /project/{projectId}/graph/custom/direct``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/custom/direct', json=payload)

    async def parse_project_graph_rows(
        self,
        project_id: Union[str, UUID],
        settings: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Parse inventory text using Hive's ``columns``, ``rowSep``, ``columnSep`` and ``data`` fields.

        ``POST /project/{projectId}/graph/custom/parse``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/custom/parse', json=settings)

    async def get_project_snapshots(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """List saved graph snapshots and their metadata.

        ``GET /project/{projectId}/graph/snapshots/``. Use each item's ``id``
        to read its saved data or compare it with another graph state.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/snapshots/')

    async def get_project_snapshot(self, project_id: Union[str, UUID], snapshot_id: Union[str, UUID]) -> dict[str, Any]:
        """Read a saved graph snapshot by UUID, including its ``snapshotData``.

        ``GET /project/{projectId}/graph/snapshots/{snapshotId}/``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/snapshots/{snapshot_id}/')

    async def create_project_snapshot(self, project_id: Union[str, UUID], name: str,
                                      description: str) -> dict[str, Any]:
        """Save the project's current graph state and return the snapshot metadata.

        ``POST /project/{projectId}/graph/snapshots/``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/snapshots/',
                                           json={'name': name, 'description': description})

    async def update_project_snapshot(self, project_id: Union[str, UUID], snapshot_id: Union[str, UUID],
                                      changes: dict[str, Any]) -> dict[str, Any]:
        """Apply partial changes to the name or description of a saved snapshot.

        ``PATCH /project/{projectId}/graph/snapshots/{snapshotId}/``.
        """
        return await self.http_client.patch(f'{self.api_url}/project/{project_id}/graph/snapshots/{snapshot_id}/',
                                            json=changes)

    async def delete_project_snapshot(self, project_id: Union[str, UUID],
                                      snapshot_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a saved snapshot by UUID and return its metadata.

        ``DELETE /project/{projectId}/graph/snapshots/{snapshotId}/``.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/graph/snapshots/{snapshot_id}/')

    async def restore_project_snapshot(self, project_id: Union[str, UUID],
                                       snapshot_id: Union[str, UUID]) -> dict[str, Any]:
        """Start restoring the project's graph from a snapshot and return the task ID payload.

        ``GET /project/{projectId}/graph/snapshots/{snapshotId}/restore/``. This
        operation changes the saved graph when Hive runs the returned task.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/snapshots/{snapshot_id}/restore/')

    async def compare_project_snapshots(self, project_id: Union[str, UUID], base_snapshot_id: Union[str, UUID],
                                        compared_snapshot_id: Optional[Union[str, UUID]] = None) -> dict[str, Any]:
        """Compare a saved graph snapshot with another snapshot or the current graph.

        ``GET /project/{projectId}/graph/snapshots/compare/``. Omit
        ``compared_snapshot_id`` to compare the base snapshot with the current
        graph. Hive returns ``compareState`` and the comparison of the ``ips``.
        """
        params = {'baseSnapshotId': str(base_snapshot_id)}
        if compared_snapshot_id is not None:
            params['comparedSnapshotId'] = str(compared_snapshot_id)
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/snapshots/compare/', params=params)

    async def get_wiki_page_history(self, project_id: Union[str, UUID], wiki_page_id: Union[str, UUID],
                                    **params: Any) -> dict[str, Any]:
        """Return a page of the change history of a wiki page, newest first.

        ``GET /project/{projectId}/wiki_pages/{wikiPageId}/history/``.

        Args:
            project_id: Project UUID.
            wiki_page_id: Page UUID (the ``uuid`` in the metadata).
            **params: Query parameters: ``offset``, ``limit``, ``actionType``
                (``CREATE`` or ``EDIT``) and ``withTrackableChanges`` (``True``:
                only entries that changed fields, ``False``: only the others).
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/wiki_pages/{wiki_page_id}/history/',
            params=_shared.query_params(params),
        )

    async def get_projects(self, filters: Optional[dict[str, Any]] = None, **params: Any) -> dict[str, Any]:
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
        return await self.http_client.post(f'{self.api_url}/project/filter/', params=params,
                                           json=dict(filters or {}))

    async def get_project_templates(self, **params: Any) -> dict[str, Any]:
        """Return a page of project templates.

        ``GET /project/templates/``. The answer is ``{"items", "totalCount",
        "offset", "hasNext"}``.

        Args:
            **params: Query parameters: ``offset``, ``limit`` and ``search``
                (looks in the name and the description).
        """
        return await self.http_client.get(f'{self.api_url}/project/templates/', params=_shared.query_params(params))

    async def get_project_template(self, template_id: Union[str, UUID]) -> dict[str, Any]:
        """Return a project template by id.

        ``GET /project/templates/{projectTemplateID}/``. The answer includes the
        project schema (definitions of the custom fields), checklists and wiki
        pages.

        Args:
            template_id: Template UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/templates/{template_id}/')

    async def create_project_template(self, template: dict[str, Any]) -> dict[str, Any]:
        """Create a project template from Hive's JSON fields and return the saved template.

        ``POST /project/templates/``. A name and description can be supplied on
        their own. An edition limit raises ``HiveRestError`` with status 461.
        """
        return await self.http_client.post(f'{self.api_url}/project/templates/', json=template)

    async def update_project_template(self, template_id: Union[str, UUID], changes: dict[str, Any]) -> dict[str, Any]:
        """Apply partial changes to a project template and return the updated template.

        ``PATCH /project/templates/{projectTemplateID}/``. Send the Hive fields
        you want to change, for example ``description`` or ``projectSchema``.
        """
        return await self.http_client.patch(f'{self.api_url}/project/templates/{template_id}/', json=changes)

    async def delete_project_template(self, template_id: Union[str, UUID]) -> None:
        """Delete a project template by UUID.

        ``DELETE /project/templates/{projectTemplateID}/``. An unknown template
        raises ``HiveRestError`` with status 404.
        """
        await self.http_client.delete(f'{self.api_url}/project/templates/{template_id}/', expect='empty')

    async def export_project_template(self, template_id: Union[str, UUID]) -> bytes:
        """Export a project template as ZIP bytes.

        ``GET /project/templates/{projectTemplateID}/export/``.
        """
        return await self.http_client.get(f'{self.api_url}/project/templates/{template_id}/export/', expect='bytes')

    async def import_project_template(self, filename: str, content: bytes) -> dict[str, Any]:
        """Import a project template from a ZIP and return the saved template.

        ``POST /project/templates/import/``.
        """
        form = _shared.make_file_form({}, filename, content, 'application/zip', field_name='projectTemplateFile')
        return await self.http_client.post(f'{self.api_url}/project/templates/import/', data=form)

    async def get_report_templates(self) -> list[str]:
        """Return the names of the report templates.

        ``GET /templates/report``.
        """
        return await self.http_client.get(f'{self.api_url}/templates/report')

    async def get_report_template(self, template_name: str) -> bytes:
        """Download a report template by name.

        ``GET /templates/report/{templateName}``.
        """
        name = quote(template_name, safe='')
        return await self.http_client.get(f'{self.api_url}/templates/report/{name}', expect='bytes')

    async def upload_report_template(self, filename: str, content: bytes) -> None:
        """Upload a DOC or DOCX report template as an administrator.

        ``POST /templates/report``.
        """
        await self.http_client.post(f'{self.api_url}/templates/report', params={'filename': filename}, data=content,
                                    headers={'Content-Type': 'application/octet-stream'}, expect='empty')

    async def delete_report_template(self, template_name: str) -> None:
        """Delete a report template by name.

        ``DELETE /templates/report/{templateName}``.
        """
        name = quote(template_name, safe='')
        await self.http_client.delete(f'{self.api_url}/templates/report/{name}', expect='empty')

    async def get_project_fields(self) -> list[dict[str, Any]]:
        """Return the custom project fields of all templates.

        ``GET /project/schema/fields/``. Each field has ``name``, ``displayName``,
        ``type``, ``isList`` and ``allowedValues``.
        """
        return await self.http_client.get(f'{self.api_url}/project/schema/fields/')

    async def get_file_by_id(self, file_id: Union[str, UUID]) -> bytes:
        """Download a stored file by UUID without supplying its project ID.

        ``GET /files/{fileId}/``.
        """
        return await self.http_client.get(f'{self.api_url}/files/{file_id}/', expect='bytes')

    async def get_file(self, project_id: Union[str, UUID], file_id: Union[str, UUID]) -> bytes:
        """Download a file attached to a project.

        ``GET /project/{projectId}/graph/file/{fileId}``. Returns the content as
        bytes, also for JSON files.

        Args:
            project_id: Project UUID.
            file_id: UUID of the file, e.g. ``uuid`` of an item in an issue's
                ``files``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/file/{file_id}', expect='bytes')

    async def get_project_attachment(self, project_id: Union[str, UUID], attachment_id: Union[str, UUID]) -> bytes:
        """Return the bytes of a project field attachment.

        ``GET /project/{projectId}/attachment/{attachmentId}/``. Pass the attachment
        UUID from the project's ``data`` field.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/attachment/{attachment_id}/', expect='bytes',
        )

    async def upload_file(self, project_id: Union[str, UUID], content: bytes) -> dict[str, Any]:
        """Upload raw bytes to a project and return Hive's file metadata.

        ``POST /project/{projectId}/graph/file``. The upload returns a file UUID
        and creates no graph file node.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/file', data=content,
                                           headers={'Content-Type': 'application/octet-stream'})

    async def upload_file_node(self, project_id: Union[str, UUID], node_id: int, filename: str, content: bytes,
                               *, caption: str = '', content_type: str = 'application/octet-stream') -> dict[str, Any]:
        """Upload a file and attach a file node to an existing graph node.

        ``POST /project/{projectId}/graph/file_node``. Pass the parent's integer
        graph id and the file's name and bytes. Use the returned ``uuid`` with
        ``get_file()``.
        """
        fields = {'nodeId': str(node_id), 'filename': filename, 'caption': caption}
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/file_node',
            data=_shared.make_file_form(fields, filename, content, content_type),
        )

    async def get_issues(self, project_id: Union[str, UUID], offset: int = 0, limit: int = 100,
                         filters: Optional[dict[str, Any]] = None, **params: Any) -> dict[str, Any]:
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
        query = _shared.query_params({'offset': offset, 'limit': limit, **params})
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/issue_list',
                                           params=query, json=dict(filters or {}))

    async def get_issue(self, project_id: Union[str, UUID], issue_id: Union[str, UUID]) -> dict[str, Any]:
        """Return an issue by its UUID.

        ``GET /project/{projectId}/graph/issues/{issueId}``. The graph id of an issue
        (``id``, an integer) does not work here.

        Args:
            project_id: UUID of the project the issue belongs to.
            issue_id: Issue UUID (``uuid`` of an issue).
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}')

    async def check_issue_move(self, origin_project_id: Union[str, UUID],
                               target_project_id: Union[str, UUID]) -> list[str]:
        """Check whether issues can be moved between the two projects.

        ``GET /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/``.
        """
        return await self.http_client.get(
            f'{self.api_url}/moving/issues/origin-project/{origin_project_id}/target-project/{target_project_id}/')

    async def move_issues(self, origin_project_id: Union[str, UUID], target_project_id: Union[str, UUID],
                          issue_ids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Start moving issues to another project and return the task ID payload.

        ``POST /moving/issues/origin-project/{originProjectId}/target-project/{targetProjectId}/``.
        The request uses issue UUIDs.
        """
        return await self.http_client.post(
            f'{self.api_url}/moving/issues/origin-project/{origin_project_id}/target-project/{target_project_id}/',
            json=[str(issue_id) for issue_id in issue_ids],
        )

    async def filter_project_assets(self, project_id: Union[str, UUID], filters: dict[str, Any]) -> dict[str, Any]:
        """List available asset field values for the supplied graph filters.

        ``POST /project/{projectId}/graph/assets/filter/``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/assets/filter/', json=filters)

    async def get_issue_assets(self, project_id: Union[str, UUID], issue_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """List the stored assets of an issue by issue UUID.

        ``GET /project/{projectId}/graph/issues/{issueId}/assets/``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}/assets/')

    async def create_issue_assets(self, project_id: Union[str, UUID], issue_id: Union[str, UUID],
                                  assets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Add asset records to an issue and return the new records.

        ``POST /project/{projectId}/graph/issues/{issueId}/assets/``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}/assets/',
                                           json=assets)

    async def get_issue_asset(self, project_id: Union[str, UUID], issue_id: Union[str, UUID],
                              asset_id: Union[str, UUID]) -> dict[str, Any]:
        """Read an issue's asset by its UUID.

        ``GET /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}/assets/{asset_id}')

    async def update_issue_asset(self, project_id: Union[str, UUID], issue_id: Union[str, UUID],
                                 asset_id: Union[str, UUID], asset: dict[str, Any]) -> dict[str, Any]:
        """Replace an issue asset's fields and return the updated record.

        ``PATCH /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
        Include the fields you want to keep. Hive 2026.11.1 clears omitted fields.
        """
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}/assets/{asset_id}', json=asset)

    async def delete_issue_asset(self, project_id: Union[str, UUID], issue_id: Union[str, UUID],
                                 asset_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete an issue asset by UUID and return the deleted record.

        ``DELETE /project/{projectId}/graph/issues/{issueId}/assets/{assetId}``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}/assets/{asset_id}')

    async def delete_issue_component_value(self, project_id: Union[str, UUID], issue_id: Union[str, UUID],
                                           value_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a component value attached to an issue.

        ``DELETE /project/{projectId}/graph/issues/{issueId}/components/{issueComponentValueId}/``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}/components/{value_id}/')

    async def get_issue_uuids(self, project_id: Union[str, UUID]) -> list[str]:
        """Return the UUIDs of all issues of a project.

        ``GET /project/{projectId}/graph/issues_uuid_list``. The same ``uuid`` of
        every issue as ``get_issues()`` with ``limit=-1`` returns, without the
        issues themselves.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/issues_uuid_list')

    async def get_issue_ids(self, project_id: Union[str, UUID]) -> list[int]:
        """Return the graph ids of all issues of a project.

        ``GET /project/{projectId}/graph/issues_id_list``. The graph id (``id``, an
        integer, the ``node_id`` of ``get_project_page_metadata()``) of every issue,
        the same as ``get_issues()`` with ``limit=-1`` returns, without the issues
        themselves.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/issues_id_list')

    async def get_all_issues(self, filters: Optional[dict[str, Any]] = None, **params: Any) -> dict[str, Any]:
        """Return a page of the issues of all projects the user can see.

        ``POST /issues_list/``. The answer is ``{"items", "totalCount", "offset",
        "hasNext", "totalProjects"}``; each issue has ``project``, the project it
        belongs to.

        Args:
            filters: The filter body of ``get_issues``.
            **params: Query parameters: ``offset``, ``limit`` (``-1`` for no
                limit), ``order`` and ``sourceType``.
        """
        return await self.http_client.post(f'{self.api_url}/issues_list/', params=_shared.query_params(params),
                                           json=dict(filters or {}))

    async def get_issues_csv_metadata(self) -> dict[str, Any]:
        """Return the available issue CSV dialects and encodings.

        ``GET /issues/export/csv/meta/``.
        """
        return await self.http_client.get(f'{self.api_url}/issues/export/csv/meta/')

    async def export_issues_csv(self, project_id: Union[str, UUID],
                                options: Optional[dict[str, Any]] = None) -> bytes:
        """Export project issues as CSV bytes.

        ``POST /project/{projectId}/issues/export/csv/``. Pass Hive keys
        such as ``issues`` (a list of UUID strings), ``dialect`` and ``delimiter``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/issues/export/csv/', json=dict(options or {}), expect='bytes',
        )

    async def export_issues(self, project_id: Union[str, UUID],
                            issue_ids: Iterable[Union[str, UUID]]) -> dict[str, Any]:
        """Request a ZIP export of specified issues and return its task id.

        ``POST /project/{projectId}/graph/issues/export_items/``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/issues/export_items/',
                                           json={'issues': [str(issue_id) for issue_id in issue_ids]})

    async def import_issues(self, project_id: Union[str, UUID], filename: str, content: bytes, *,
                            preserve_statuses: Optional[bool] = None,
                            skip_duplicate_issues: Optional[bool] = None) -> dict[str, Any]:
        """Import an issue ZIP into a project and return its task id.

        ``POST /project/{projectId}/graph/issues/import_items/``.
        Omitted options use Hive's defaults.
        """
        fields = _shared.query_params({'preserveStatuses': preserve_statuses,
                                       'skipDuplicateIssues': skip_duplicate_issues})
        form = _shared.make_file_form(fields, filename, content, 'application/zip')
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/issues/import_items/', data=form)

    async def get_users(self, **params: Any) -> list[dict[str, Any]]:
        """Return the users that match the filters.

        ``GET /user/``. Without filters, all users.

        Args:
            **params: Filters under Hive's names: ``search``, ``role``
                (``ADMIN``, ``EDITOR``, ``READONLY``), ``confirmed``, ``order``,
                ``createDateGte``, ``loginDateLte``, ... Booleans are sent as
                ``true``/``false``, ``None`` values are skipped.
        """
        return await self.http_client.get(f'{self.api_url}/user/', params=_shared.query_params(params))

    async def get_user(self, user_id: Union[str, UUID]) -> dict[str, Any]:
        """Return a user by id.

        ``GET /user/{userId}/``.

        Args:
            user_id: User UUID.
        """
        return await self.http_client.get(f'{self.api_url}/user/{user_id}/')

    async def get_user_feed(self, user_id: Union[str, UUID],
                            filters: Optional[dict[str, Any]] = None, **params: Any) -> dict[str, Any]:
        """Return a page of a user's activity.

        ``POST /user/{userId}/feed/``. Pass filters such as ``projectId`` (a list of UUIDs),
        ``entityUuid``, ``parentUuid``, ``action`` and ``entityType`` in the body.
        Use ``offset``, ``limit`` and ``order`` as query parameters.
        """
        return await self.http_client.post(f'{self.api_url}/user/{user_id}/feed/', json=dict(filters or {}),
                                           params=_shared.query_params(params))

    async def get_me(self) -> dict[str, Any]:
        """Return the logged-in user.

        ``GET /user/me/``.
        """
        return await self.http_client.get(f'{self.api_url}/user/me/')

    async def get_notifications(self) -> list[dict[str, Any]]:
        """Return the current user's notification records.

        ``GET /notifications/``.
        """
        return await self.http_client.get(f'{self.api_url}/notifications/')

    async def mark_notification_read(self, notification_id: Union[str, UUID]) -> None:
        """Mark one notification as read using its UUID.

        ``POST /notifications/{notificationID}/read/``.
        """
        await self.http_client.post(f'{self.api_url}/notifications/{notification_id}/read/', expect='empty')

    async def get_notification_settings(self) -> dict[str, Any]:
        """Return the current user's notification preferences.

        ``GET /user/settings/notifications/``.
        """
        return await self.http_client.get(f'{self.api_url}/user/settings/notifications/')

    async def update_notification_settings(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Change the current user's notification preferences and return the saved settings.

        ``PATCH /user/settings/notifications/``. Pass the boolean keys to change:
        ``enabled``, ``newIssueMessage`` and ``issueStatusChange``.
        """
        return await self.http_client.patch(f'{self.api_url}/user/settings/notifications/', json=changes)

    async def create_user(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Create a user (admins).

        ``POST /user/`` with ``fields`` as JSON. A user created by an admin is
        confirmed and can log in with the e-mail at once. Returns the new user.

        Args:
            fields: ``userName``, ``userEmail`` and ``userPassword`` are required;
                ``role`` (``ADMIN``, ``EDITOR`` by default, ``READONLY``) and
                ``additionalInfo`` are optional.
        """
        return await self.http_client.post(f'{self.api_url}/user/', json=fields)

    async def update_user(self, user_id: Union[str, UUID], changes: dict[str, Any]) -> dict[str, Any]:
        """Change some fields of a user.

        ``PATCH /user/{userId}/`` with ``changes`` as JSON. Admins change any user;
        others only themselves, and Hive ignores ``role`` then. Returns the user.

        Args:
            user_id: User UUID.
            changes: New values of ``userName``, ``userEmail`` (the login),
                ``userPassword``, ``role`` or ``additionalInfo``. Other keys are a
                400.
        """
        return await self.http_client.patch(f'{self.api_url}/user/{user_id}/', json=changes)

    async def delete_user(self, user_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a user (admins).

        ``DELETE /user/{userId}/``. Returns the deleted user.

        Args:
            user_id: User UUID.
        """
        return await self.http_client.delete(f'{self.api_url}/user/{user_id}/')

    async def confirm_user(self, user_id: Union[str, UUID], confirmed: bool = True) -> dict[str, Any]:
        """Confirm a user, or take the confirmation back (admins).

        ``PUT /user/{userId}/confirm``. A user who is not confirmed cannot log in;
        this is the flag ``block_users`` and ``unblock_users`` set too. Returns the
        user.

        Args:
            user_id: User UUID.
            confirmed: ``False`` takes the confirmation back.
        """
        return await self.http_client.put(f'{self.api_url}/user/{user_id}/confirm', json={'confirmed': confirmed})

    async def block_users(self, user_ids: Iterable[Union[str, UUID]]) -> list[dict[str, Any]]:
        """Block users so they cannot log in (admins).

        ``PATCH /users/block/``, one request for all users. Hive refuses the whole
        request (400) if one of them is blocked already, and 404 for an unknown id.
        Returns the users.

        Args:
            user_ids: User UUIDs.
        """
        return await self.http_client.patch(f'{self.api_url}/users/block/', json=[str(i) for i in user_ids])

    async def unblock_users(self, user_ids: Iterable[Union[str, UUID]]) -> list[dict[str, Any]]:
        """Unblock users (admins).

        ``PATCH /users/unblock/``, one request for all users. Hive refuses the
        whole request (400) if one of them is not blocked, and 404 for an unknown
        id. Returns the users.

        Args:
            user_ids: User UUIDs.
        """
        return await self.http_client.patch(f'{self.api_url}/users/unblock/', json=[str(i) for i in user_ids])

    async def get_groups(self) -> dict[str, Any]:
        """Return the tree of groups the user can see.

        ``GET /groups/``. The answer is the root group, with subgroups in
        ``children``.
        """
        return await self.http_client.get(f'{self.api_url}/groups/')

    async def get_group(self, group_id: Union[str, UUID]) -> dict[str, Any]:
        """Return a group by id.

        ``GET /groups/{groupId}``. The answer includes the members (``users``) and
        the subgroups (``children``).

        Args:
            group_id: Group UUID.
        """
        return await self.http_client.get(f'{self.api_url}/groups/{group_id}')

    async def create_group(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Create a group.

        ``POST /groups/`` with ``fields`` as JSON. Returns the new group; the user
        who creates it is its ``OWNER``.

        Args:
            fields: ``name`` and ``parentId`` (the parent group's UUID, e.g. the
                ``id`` of ``get_groups()``) are required; ``description`` and
                ``slug`` are optional.
        """
        return await self.http_client.post(f'{self.api_url}/groups/', json=fields)

    async def update_group(self, group_id: Union[str, UUID], changes: dict[str, Any]) -> dict[str, Any]:
        """Change some fields of a group.

        ``PATCH /groups/{groupId}`` with ``changes`` as JSON. Returns the group.

        Args:
            group_id: Group UUID.
            changes: New values of ``name``, ``description``, ``slug`` or
                ``parentId`` (moves the group).
        """
        return await self.http_client.patch(f'{self.api_url}/groups/{group_id}', json=changes)

    async def delete_group(self, group_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete an empty group.

        ``DELETE /groups/{groupId}``. Hive refuses a group that has projects or
        subgroups (403). Returns the deleted group.

        Args:
            group_id: Group UUID.
        """
        return await self.http_client.delete(f'{self.api_url}/groups/{group_id}')

    async def get_group_users(self, group_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the members of a group.

        ``GET /groups/{groupId}/users/``. Each member has ``userId``, ``userName``,
        ``userEmail`` and ``permissionType`` (``OWNER``, ``EDIT``, ``READONLY``).

        Args:
            group_id: Group UUID.
        """
        return await self.http_client.get(f'{self.api_url}/groups/{group_id}/users/')

    async def add_group_users(self, group_id: Union[str, UUID], users: Iterable[dict[str, Any]]) -> dict[str, Any]:
        """Add members to a group.

        ``POST /groups/{groupId}/users/``. Hive 2026.11.1 adds every new member as
        ``READONLY`` whatever ``permissionType`` says; change it with
        ``update_group_user``. Users who are members already are left as they are.
        Returns the group with its members.

        Args:
            group_id: Group UUID.
            users: ``[{"userId": ..., "permissionType": "READONLY"}]``.
        """
        return await self.http_client.post(f'{self.api_url}/groups/{group_id}/users/', json=list(users))

    async def update_group_user(self, group_id: Union[str, UUID], user_id: Union[str, UUID],
                                permission: str) -> dict[str, Any]:
        """Change the permission of a group member.

        ``PATCH /groups/{groupId}/users/{userId}``. Returns the group with its
        members.

        Args:
            group_id: Group UUID.
            user_id: User UUID of a member.
            permission: ``OWNER``, ``EDIT`` or ``READONLY``.
        """
        return await self.http_client.patch(f'{self.api_url}/groups/{group_id}/users/{user_id}',
                                            json={'permissionType': permission})

    async def remove_group_user(self, group_id: Union[str, UUID], user_id: Union[str, UUID]) -> dict[str, Any]:
        """Remove a member from a group.

        ``DELETE /groups/{groupId}/users/{userId}``. Returns the group with its
        members.

        Args:
            group_id: Group UUID.
            user_id: User UUID of a member.
        """
        return await self.http_client.delete(f'{self.api_url}/groups/{group_id}/users/{user_id}')

    async def update_project(self, project_id: Union[str, UUID], fields: dict[str, Any]) -> dict[str, Any]:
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
        project = await self.get_project(project_id)
        form = _shared.project_update_form(project, project_id, fields)
        return await self.http_client.put(f'{self.api_url}/project/{project_id}',
                                          data=self._make_form(form))

    @staticmethod
    def _make_form(fields: dict) -> aiohttp.MultipartWriter:
        """Build a ``multipart/form-data`` body from text fields.

        ``None`` values are skipped, other values are sent as ``str(value)``.
        """
        form = aiohttp.MultipartWriter('form-data')
        for name, value in fields.items():
            if value is None:
                continue
            part = form.append(value if isinstance(value, str) else str(value))
            part.set_content_disposition('form-data', name=name)
        return form

    async def update_issue(self, project_id: Union[str, UUID], issue_id: Union[str, UUID],
                           fields: dict[str, Any]) -> dict[str, Any]:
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
        return await self.http_client.patch(f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}', json=fields)

    async def update_issues(self, project_id: Union[str, UUID], changes: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        """Change some fields of several issues in one request.

        ``PATCH /project/{projectId}/graph/issues``. Each item is applied like
        ``update_issue``. Hive applies them in order and stops at the first unknown
        issue (404), so the items before it stay changed. Returns the updated issues.

        Args:
            project_id: Project UUID.
            changes: One dict per issue: ``uuid`` (required) and the new values,
                e.g. ``[{"uuid": "...", "status": "verified"}]``.
        """
        return await self.http_client.patch(f'{self.api_url}/project/{project_id}/graph/issues', json=list(changes))

    async def create_issues(self, project_id: Union[str, UUID], issues: Iterable[dict[str, Any]],
                            **params: Any) -> list[dict[str, Any]]:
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
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/issues',
                                           params=_shared.query_params(params), json=list(issues))

    async def create_issue(self, project_id: Union[str, UUID], issue: dict[str, Any], **params: Any) -> dict[str, Any]:
        """Create an issue in a project.

        ``create_issues`` with one issue. Returns the new issue.

        Args:
            project_id: Project UUID.
            issue: The issue, as for ``create_issues``.
            **params: Query parameters, as for ``create_issues``.
        """
        return (await self.create_issues(project_id, [issue], **params))[0]

    async def delete_issue(self, project_id: Union[str, UUID], issue_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete an issue.

        ``DELETE /project/{projectId}/graph/issues/{issueId}``. Returns the deleted
        issue.

        Args:
            project_id: Project UUID.
            issue_id: Issue UUID (``uuid`` of an issue, not its graph ``id``).
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}')

    async def delete_issues(self, project_id: Union[str, UUID], issue_ids: Iterable[int]) -> None:
        """Delete several issues in one request.

        ``POST /project/{projectId}/graph/issues/mass_delete/``. Ids that are not
        issues of this project are skipped without an error.

        Args:
            project_id: Project UUID.
            issue_ids: Graph ids of the issues (``id``, integers), not their UUIDs.
        """
        await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/issues/mass_delete/',
                                    json={'idList': list(issue_ids)}, expect='empty')

    async def get_issue_status_changes(self, project_id: Union[str, UUID],
                                       issue_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the status history of an issue, newest first.

        ``GET /project/{projectId}/graph/issues/{issueId}/status_changes``. Each
        entry has ``newValue`` (the status), ``author``, ``datetime`` and
        ``source``.

        Args:
            project_id: Project UUID.
            issue_id: Issue UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}/status_changes')

    async def get_issue_history(self, project_id: Union[str, UUID], issue_id: Union[str, UUID],
                                **params: Any) -> dict[str, Any]:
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
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/issues/{issue_id}/history/',
                                          params=_shared.query_params(params))

    async def archive_project(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Move a project to the archive.

        ``PUT /project/{projectId}/archive`` with ``{"archived": true}``. Returns
        the project.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.put(f'{self.api_url}/project/{project_id}/archive', json={'archived': True})

    async def activate_project(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Bring a project back from the archive.

        ``PUT /project/{projectId}/archive`` with ``{"archived": false}``. Returns
        the project.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.put(f'{self.api_url}/project/{project_id}/archive', json={'archived': False})

    async def create_project(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Create a project.

        ``POST /project``. Returns the new project. Hive allows two projects with
        the same name.

        Args:
            fields: ``name`` and ``group_id`` are required; ``description``,
                ``start_date``, ``end_date``, ``data`` and Hive's names such as
                ``projectTemplateID`` or ``projectScope`` are optional. ``data``
                needs a template with a project schema (``projectTemplateID``).
        """
        return await self.http_client.post(f'{self.api_url}/project',
                                           data=self._make_form(_shared.project_create_form(fields)))

    async def delete_project(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a project.

        ``DELETE /project/{projectId}``. This cannot be undone; ``archive_project``
        hides a project and keeps it. Returns the deleted project.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}')

    async def move_projects(self, project_ids: Iterable[Union[str, UUID]], group_id: Union[str, UUID]) -> None:
        """Move projects to another group.

        ``POST /project/update/group/``, one request for all projects. Hive
        moves none of them if one is unknown or the user may not edit it (400).

        Args:
            project_ids: Project UUIDs, at least one.
            group_id: UUID of the target group.
        """
        await self.http_client.post(f'{self.api_url}/project/update/group/',
                                    json={'idList': [str(i) for i in project_ids], 'groupID': str(group_id)},
                                    expect='empty')

    async def get_project_users(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the members of a project.

        ``GET /project/{projectId}/users``: the users added to the project itself,
        in the format of ``get_group_users``. Members of the project's group are
        not listed. Project owners and admins can read it.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/users')

    async def add_project_users(self, project_id: Union[str, UUID], users: Iterable[dict[str, Any]]) -> dict[str, Any]:
        """Add members to a project.

        ``POST /project/{projectId}/users``. Users who are members already are left
        as they are. Returns the project.

        Args:
            project_id: Project UUID.
            users: ``[{"userId": ..., "permissionType": "EDIT"}]``, with
                ``OWNER``, ``EDIT`` or ``READONLY``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/users', json=list(users))

    async def update_project_user(self, project_id: Union[str, UUID], user_id: Union[str, UUID],
                                  permission: str) -> dict[str, Any]:
        """Change the permission of a project member.

        ``PATCH /project/{projectId}/users/{userId}``. Returns the project.

        Args:
            project_id: Project UUID.
            user_id: User UUID of a member.
            permission: ``OWNER``, ``EDIT`` or ``READONLY``.
        """
        return await self.http_client.patch(f'{self.api_url}/project/{project_id}/users/{user_id}',
                                            json={'permissionType': permission})

    async def remove_project_user(self, project_id: Union[str, UUID], user_id: Union[str, UUID]) -> dict[str, Any]:
        """Remove a member from a project.

        ``DELETE /project/{projectId}/users/{userId}``. Hive keeps the last
        ``OWNER`` (409). Returns the project.

        Args:
            project_id: Project UUID.
            user_id: User UUID of a member.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/users/{user_id}')

    async def get_user_projects(self, user_id: Union[str, UUID]) -> dict[str, Any]:
        """Return all groups and projects, with the user's permission on each project (admins).

        ``GET /user/{userId}/projects/``. The answer is the group tree of
        ``get_groups`` with the projects in ``children`` too; each project has
        ``userTeamLevel``, the user's permission as a project member (``None`` if
        the user is not one).

        Args:
            user_id: User UUID.
        """
        return await self.http_client.get(f'{self.api_url}/user/{user_id}/projects/')

    async def add_user_to_projects(self, user_id: Union[str, UUID], project_ids: Iterable[Union[str, UUID]],
                                   permission: str) -> list[dict[str, Any]]:
        """Make a user a member of several projects (admins).

        ``POST /user/{userId}/add-permission/projects/``. A user who is a member
        already gets the new permission. Nothing changes if one project is unknown
        (404). Returns the projects.

        Args:
            user_id: User UUID.
            project_ids: Project UUIDs.
            permission: ``OWNER``, ``EDIT`` or ``READONLY``.
        """
        return await self.http_client.post(f'{self.api_url}/user/{user_id}/add-permission/projects/',
                                           json={'projects': [str(i) for i in project_ids],
                                                 'permissionType': permission})

    async def remove_user_from_projects(self, user_id: Union[str, UUID],
                                        project_ids: Iterable[Union[str, UUID]]) -> list[dict[str, Any]]:
        """Remove a user from several projects (admins).

        ``POST /user/{userId}/remove-permission/projects/``. Unlike
        ``remove_project_user``, Hive removes the last owner too. Returns the
        projects the user was removed from.

        Args:
            user_id: User UUID.
            project_ids: Project UUIDs.
        """
        return await self.http_client.post(f'{self.api_url}/user/{user_id}/remove-permission/projects/',
                                           json={'projects': [str(i) for i in project_ids]})

    async def add_users_to_projects(self, user_ids: Iterable[Union[str, UUID]],
                                    project_ids: Iterable[Union[str, UUID]], permission: str) -> list[dict[str, Any]]:
        """Make several users members of several projects (admins).

        ``POST /users/add-permission/projects/``, like ``add_user_to_projects`` for
        each user. Nothing changes if one user or project is unknown (404).
        Returns the projects.

        Args:
            user_ids: User UUIDs.
            project_ids: Project UUIDs.
            permission: ``OWNER``, ``EDIT`` or ``READONLY``.
        """
        return await self.http_client.post(f'{self.api_url}/users/add-permission/projects/',
                                           json={'users': [str(i) for i in user_ids],
                                                 'projects': [str(i) for i in project_ids],
                                                 'permissionType': permission})

    async def get_issue_schemas(self) -> list[dict[str, Any]]:
        """Return all issue schemas.

        ``GET /customization/issues/``. An issue schema (Hive calls it a
        customization) defines the fields of the issues of the projects it is
        linked to; ``isDefault`` marks the one new projects get.
        """
        return await self.http_client.get(f'{self.api_url}/customization/issues/')

    async def get_issue_schema(self, schema_id: Union[str, UUID]) -> dict[str, Any]:
        """Return an issue schema by id.

        ``GET /customization/issues/{customizationId}/``.

        Args:
            schema_id: Issue schema UUID.
        """
        return await self.http_client.get(f'{self.api_url}/customization/issues/{schema_id}/')

    async def create_issue_schema(self, schema: dict[str, Any]) -> dict[str, Any]:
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
        return await self.http_client.post(f'{self.api_url}/customization/issues/', json=schema)

    async def update_issue_schema(self, schema_id: Union[str, UUID], changes: dict[str, Any]) -> dict[str, Any]:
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
        schema = await self.get_issue_schema(schema_id)
        return await self.http_client.put(f'{self.api_url}/customization/issues/{schema_id}/',
                                          json=_shared.issue_schema_update_body(schema, changes))

    async def delete_issue_schema(self, schema_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete an issue schema.

        ``DELETE /customization/issues/{customizationId}/``. Projects linked to it
        keep their copy. Returns the deleted schema.

        Args:
            schema_id: Issue schema UUID.
        """
        return await self.http_client.delete(f'{self.api_url}/customization/issues/{schema_id}/')

    async def get_issue_fields(self) -> list[dict[str, Any]]:
        """Return the additional issue fields of all issue schemas.

        ``GET /customization/issues/fields/``. Each field has ``name``, ``type``,
        ``isList`` and ``allowedValues``.
        """
        return await self.http_client.get(f'{self.api_url}/customization/issues/fields/')

    async def get_project_issue_schema(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Return the issue schema of a project.

        ``GET /project/{projectId}/settings/issues/``. That is the project's copy of
        the schema it was linked to.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/settings/issues/')

    async def set_project_issue_schema(self, project_id: Union[str, UUID],
                                       schema_id: Union[str, UUID]) -> dict[str, Any]:
        """Link an issue schema to a project.

        ``PUT /project/{projectId}/settings/issues/`` with ``{"id": schema_id}``. The
        project gets a copy of the schema. Hive allows it only while the project has
        no issues. Returns the project's issue schema.

        Args:
            project_id: Project UUID.
            schema_id: Issue schema UUID.
        """
        return await self.http_client.put(f'{self.api_url}/project/{project_id}/settings/issues/',
                                          json={'id': str(schema_id)})

    async def get_project_statuses(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the issue statuses of a project.

        ``GET /project/{projectId}/settings/issues/statuses/``. A project gets a copy
        of the global statuses (``get_statuses``) when it is created and keeps its
        own list from then on.

        Args:
            project_id: Project UUID.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/settings/issues/statuses/')

    async def create_project_status(self, project_id: Union[str, UUID], status: dict[str, Any]) -> dict[str, Any]:
        """Add an issue status to a project.

        ``POST /project/{projectId}/settings/issues/statuses/`` with ``status`` as
        JSON. Returns the status.

        Args:
            project_id: Project UUID.
            status: As for ``create_status``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/settings/issues/statuses/',
                                           json=status)

    async def update_project_status(self, project_id: Union[str, UUID], name: str,
                                    changes: dict[str, Any]) -> dict[str, Any]:
        """Change some fields of an issue status of a project.

        ``PATCH /project/{projectId}/settings/issues/statuses/{statusName}`` with
        ``changes`` as JSON. Returns the status.

        Args:
            project_id: Project UUID.
            name: Status name, e.g. ``verified``.
            changes: As for ``update_status``.
        """
        return await self.http_client.patch(f'{self.api_url}/project/{project_id}/settings/issues/statuses/{name}',
                                            json=changes)

    async def delete_project_status(self, project_id: Union[str, UUID], name: str) -> dict[str, Any]:
        """Delete an issue status of a project.

        ``DELETE /project/{projectId}/settings/issues/statuses/{statusName}``. Hive
        refuses (403) for system statuses and for a status issues of the project
        have. Returns the deleted status.

        Args:
            project_id: Project UUID.
            name: Status name.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/settings/issues/statuses/{name}')

    async def get_statuses(self) -> list[dict[str, Any]]:
        """Return the issue statuses.

        ``GET /settings/issues/statuses/``. The ``status`` of an issue is the
        ``name`` of one of them.
        """
        return await self.http_client.get(f'{self.api_url}/settings/issues/statuses/')

    async def create_status(self, status: dict[str, Any]) -> dict[str, Any]:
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
        return await self.http_client.post(f'{self.api_url}/settings/issues/statuses/', json=status)

    async def update_status(self, name: str, changes: dict[str, Any]) -> dict[str, Any]:
        """Change some fields of an issue status.

        ``PATCH /settings/issues/statuses/{statusName}`` with ``changes`` as JSON.
        System statuses can be changed too. Existing projects keep their copy.
        Returns the status.

        Args:
            name: Status name, e.g. ``verified``.
            changes: New ``displayName``, ``listOrder``, ``color`` or ``icon``. Do
                not send ``name``: Hive renames the status but answers 500.
        """
        return await self.http_client.patch(f'{self.api_url}/settings/issues/statuses/{name}', json=changes)

    async def delete_status(self, name: str) -> dict[str, Any]:
        """Delete an issue status.

        ``DELETE /settings/issues/statuses/{statusName}``. System statuses cannot be
        deleted (403). Existing projects keep their copy. Returns the deleted
        status.

        Args:
            name: Status name.
        """
        return await self.http_client.delete(f'{self.api_url}/settings/issues/statuses/{name}')

    async def get_issue_templates(self) -> list[dict[str, Any]]:
        """Return the issue templates of all packs.

        ``GET /templates/issues``. Each template has ``id``, ``name``,
        ``templateFields`` (issue field -> value), ``templateSchema`` (definitions
        of the fields that are not Hive's own), ``keyWords``, ``edited``,
        ``packId`` and ``pack``.
        """
        return await self.http_client.get(f'{self.api_url}/templates/issues')

    async def create_issue_template(self, template: dict[str, Any]) -> dict[str, Any]:
        """Create an issue template in the default pack.

        ``POST /templates/issues`` with ``template`` as JSON. Returns the template.

        Args:
            template: ``name``, ``templateFields`` and ``templateSchema`` are
                required, ``keyWords`` (a string) is optional. Every field of
                ``templateSchema`` needs a value in ``templateFields``.
        """
        return await self.http_client.post(f'{self.api_url}/templates/issues', json=template)

    async def get_issue_template_fields(self) -> list[dict[str, Any]]:
        """Return the fields defined in the schemas of all issue templates.

        ``GET /templates/issues/fields/``. Each field has ``name``, ``type``,
        ``isList`` and ``allowedValues``.
        """
        return await self.http_client.get(f'{self.api_url}/templates/issues/fields/')

    async def export_issue_template_pack(self, pack: dict[str, Any]) -> bytes:
        """Export selected templates with their pack metadata as ZIP bytes.

        ``POST /templates/issues/packs/export/``. Pass Hive's ``name`` and
        ``templates`` (entries with ``id`` and ``packId``), plus optional pack fields.
        """
        return await self.http_client.post(f'{self.api_url}/templates/issues/packs/export/', json=pack, expect='bytes')

    async def import_issue_template_pack(self, content: bytes) -> dict[str, Any]:
        """Import a template pack ZIP and return Hive's import summary.

        ``POST /templates/issues/packs/import/``.
        """
        return await self.http_client.post(f'{self.api_url}/templates/issues/packs/import/', data=content,
                                           headers={'Content-Type': 'application/zip'})

    async def get_issue_template_packs(self) -> list[dict[str, Any]]:
        """Return the issue template packs.

        ``GET /templates/issues/packs``. The pack named ``default`` always exists.
        """
        return await self.http_client.get(f'{self.api_url}/templates/issues/packs')

    async def create_issue_template_pack(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Create an issue template pack.

        ``POST /templates/issues/packs`` with ``fields`` as JSON. Returns the pack.

        Args:
            fields: ``name`` is required; ``description``, ``version``,
                ``locale`` and ``author`` are optional. A name that exists gets a
                number appended.
        """
        return await self.http_client.post(f'{self.api_url}/templates/issues/packs', json=fields)

    async def get_issue_template_pack(self, pack_id: Union[str, UUID]) -> dict[str, Any]:
        """Return an issue template pack by id.

        ``GET /templates/issues/packs/{packId}/info``.

        Args:
            pack_id: Pack UUID.
        """
        return await self.http_client.get(f'{self.api_url}/templates/issues/packs/{pack_id}/info')

    async def update_issue_template_pack(self, pack_id: Union[str, UUID], changes: dict[str, Any]) -> dict[str, Any]:
        """Change some fields of an issue template pack.

        ``PATCH /templates/issues/packs/{packId}/info`` with ``changes`` as JSON.
        Returns the pack.

        Args:
            pack_id: Pack UUID.
            changes: New ``name``, ``description``, ``version``, ``locale`` or
                ``author``.
        """
        return await self.http_client.patch(f'{self.api_url}/templates/issues/packs/{pack_id}/info', json=changes)

    async def delete_issue_template_pack(self, pack_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete an issue template pack with its templates.

        ``DELETE /templates/issues/packs/{packId}/info``. The default pack cannot
        be deleted (403). Returns the deleted pack.

        Args:
            pack_id: Pack UUID.
        """
        return await self.http_client.delete(f'{self.api_url}/templates/issues/packs/{pack_id}/info')

    async def get_pack_issue_templates(self, pack_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Return the issue templates of a pack.

        ``GET /templates/issues/packs/{packId}``, in the format of
        ``get_issue_templates``.

        Args:
            pack_id: Pack UUID.
        """
        return await self.http_client.get(f'{self.api_url}/templates/issues/packs/{pack_id}')

    async def create_pack_issue_template(self, pack_id: Union[str, UUID], template: dict[str, Any]) -> dict[str, Any]:
        """Create an issue template in a pack.

        ``POST /templates/issues/packs/{packId}`` with ``template`` as JSON.
        Returns the template.

        Args:
            pack_id: Pack UUID.
            template: As for ``create_issue_template``.
        """
        return await self.http_client.post(f'{self.api_url}/templates/issues/packs/{pack_id}', json=template)

    async def get_issue_template(self, pack_id: Union[str, UUID], template_id: Union[str, UUID]) -> dict[str, Any]:
        """Return an issue template by id.

        ``GET /templates/issues/packs/{packId}/{templateId}``.

        Args:
            pack_id: UUID of the template's pack (``packId``).
            template_id: Template UUID.
        """
        return await self.http_client.get(f'{self.api_url}/templates/issues/packs/{pack_id}/{template_id}')

    async def update_issue_template(self, pack_id: Union[str, UUID], template_id: Union[str, UUID],
                                    changes: dict[str, Any]) -> dict[str, Any]:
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
        template = await self.get_issue_template(pack_id, template_id)
        return await self.http_client.put(f'{self.api_url}/templates/issues/packs/{pack_id}/{template_id}',
                                          json=_shared.issue_template_update_body(template, changes))

    async def delete_issue_template(self, pack_id: Union[str, UUID], template_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete an issue template.

        ``DELETE /templates/issues/packs/{packId}/{templateId}``. Returns the
        deleted template.

        Args:
            pack_id: UUID of the template's pack.
            template_id: Template UUID.
        """
        return await self.http_client.delete(f'{self.api_url}/templates/issues/packs/{pack_id}/{template_id}')

    async def get_saved_filters(self, project_id: Optional[Union[str, UUID]] = None, **params: Any) -> dict[str, Any]:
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
        query = {'projectUuid': str(project_id)} if project_id is not None else {'project': False}
        return await self.http_client.get(f'{self.api_url}/filters', params=_shared.query_params({**query, **params}))

    async def get_saved_filter(self, filter_id: Union[str, UUID]) -> dict[str, Any]:
        """Return a saved filter by id.

        ``GET /filters/{filterId}``: ``{"filterUuid", "filterName", "filterText"}``.

        Args:
            filter_id: Filter UUID (``filterUuid``).
        """
        return await self.http_client.get(f'{self.api_url}/filters/{filter_id}')

    async def create_saved_filter(self, fields: dict[str, Any]) -> dict[str, Any]:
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
        return await self.http_client.post(f'{self.api_url}/filters', json=fields)

    async def update_saved_filter(self, filter_id: Union[str, UUID], changes: dict[str, Any]) -> dict[str, Any]:
        """Change the name or the text of a saved filter.

        ``PATCH /filters/{filterId}`` with ``changes`` as JSON. Returns the filter.

        Args:
            filter_id: Filter UUID.
            changes: New ``filterName`` and/or ``filterText``. Hive ignores other
                keys.
        """
        return await self.http_client.patch(f'{self.api_url}/filters/{filter_id}', json=changes)

    async def delete_saved_filter(self, filter_id: Union[str, UUID]) -> None:
        """Delete a saved filter.

        ``DELETE /filters/{filterId}``.

        Args:
            filter_id: Filter UUID.
        """
        await self.http_client.delete(f'{self.api_url}/filters/{filter_id}')

    # Checklists

    async def get_checklist_templates(self) -> list[dict[str, Any]]:
        """List the available checklist templates.

        ``GET /templates/checklists``.
        """
        return await self.http_client.get(f'{self.api_url}/templates/checklists')

    async def get_checklist_template(self, template_id: Union[str, UUID]) -> dict[str, Any]:
        """Read a checklist template by UUID.

        ``GET /templates/checklists/{templateId}``.
        """
        return await self.http_client.get(f'{self.api_url}/templates/checklists/{template_id}')

    async def create_checklist_template(self, template: dict[str, Any]) -> dict[str, Any]:
        """Create a reusable template from a tree of checklist items.

        ``POST /templates/checklists``.
        """
        return await self.http_client.post(f'{self.api_url}/templates/checklists', json=template)

    async def update_checklist_template(self, template_id: Union[str, UUID],
                                        changes: dict[str, Any]) -> dict[str, Any]:
        """Apply partial changes to a checklist template.

        ``PATCH /templates/checklists/{templateId}``.
        """
        return await self.http_client.patch(f'{self.api_url}/templates/checklists/{template_id}', json=changes)

    async def delete_checklist_template(self, template_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a checklist template.

        ``DELETE /templates/checklists/{templateId}``.
        """
        return await self.http_client.delete(f'{self.api_url}/templates/checklists/{template_id}')

    async def get_checklist_status_templates(self) -> list[dict[str, Any]]:
        """List the global checklist status templates.

        ``GET /settings/checklist/statuses/``.
        """
        return await self.http_client.get(f'{self.api_url}/settings/checklist/statuses/')

    async def create_checklist_status_template(self, status: dict[str, Any]) -> dict[str, Any]:
        """Create a global checklist status template.

        ``POST /settings/checklist/statuses/``.
        """
        return await self.http_client.post(f'{self.api_url}/settings/checklist/statuses/', json=status)

    async def update_checklist_status_template(self, name: str, changes: dict[str, Any]) -> dict[str, Any]:
        """Apply partial changes to a global checklist status template.

        ``PATCH /settings/checklist/status/{name}/``.
        """
        return await self.http_client.patch(
            f"{self.api_url}/settings/checklist/status/{quote(name, safe='')}/",
            json=changes,
        )

    async def delete_checklist_status_template(self, name: str) -> dict[str, Any]:
        """Delete a global checklist status template.

        ``DELETE /settings/checklist/status/{name}/``.
        """
        return await self.http_client.delete(f"{self.api_url}/settings/checklist/status/{quote(name, safe='')}/")

    async def get_project_checklist_statuses(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """List a project's checklist statuses.

        ``GET /project/{projectId}/checklist/statuses/``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/checklist/statuses/')

    async def create_project_checklist_status(self, project_id: Union[str, UUID],
                                              status: dict[str, Any]) -> dict[str, Any]:
        """Create a checklist status on a project.

        ``POST /project/{projectId}/checklist/statuses/``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/checklist/statuses/', json=status)

    async def update_project_checklist_status(self, project_id: Union[str, UUID], name: str,
                                              changes: dict[str, Any]) -> dict[str, Any]:
        """Apply partial changes to a project's checklist status.

        ``PATCH /project/{projectId}/checklist/status/{name}/``.
        """
        return await self.http_client.patch(
            f"{self.api_url}/project/{project_id}/checklist/status/{quote(name, safe='')}/",
            json=changes,
        )

    async def delete_project_checklist_status(self, project_id: Union[str, UUID], name: str) -> dict[str, Any]:
        """Delete a checklist status from a project.

        ``DELETE /project/{projectId}/checklist/status/{name}/``.
        """
        return await self.http_client.delete(
            f"{self.api_url}/project/{project_id}/checklist/status/{quote(name, safe='')}/",
        )

    async def get_project_checklist_status_statistics(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Read checklist status counts for a project.

        ``GET /project/{projectId}/checklist/statuses/statistics/``.
        """
        return await self.http_client.get(f'{self.api_url}/project/{project_id}/checklist/statuses/statistics/')

    async def get_checklist_history(self, project_id: Union[str, UUID], checklist_id: Union[str, UUID],
                                    **params: Any) -> dict[str, Any]:
        """Read a page of history for a checklist item UUID.

        ``GET /project/{projectId}/checklists/{checklistId}/history/``.
        Query parameters: offset, limit, actionType and withTrackableChanges.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/checklists/{checklist_id}/history/',
            params=_shared.query_params(params),
        )

    async def get_project_checklist(self, project_id: Union[str, UUID], **params: Any) -> list[dict[str, Any]]:
        """Read the project checklist tree.

        ``GET /project/{projectId}/graph/checklist``.
        Query parameters: objView.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/checklist',
            params=_shared.query_params(params),
        )

    async def get_checklist_dashboard(self, project_id: Union[str, UUID], **params: Any) -> list[dict[str, Any]]:
        """Read daily checklist statistics for a project.

        ``GET /project/{projectId}/graph/checklist/dashboard/``.
        Query parameters: endDate and dayNumber.
        """
        return await self.http_client.get(
            f'{self.api_url}/project/{project_id}/graph/checklist/dashboard/',
            params=_shared.query_params(params),
        )

    async def export_checklist_items(self, project_id: Union[str, UUID],
                                     checklist_ids: Iterable[Union[str, UUID]]) -> bytes:
        """Export selected checklist items by UUID as ZIP bytes.

        ``POST /project/{projectId}/graph/checklist/export_items/``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/checklist/export_items/',
            json={'checklists': [str(checklist_id) for checklist_id in checklist_ids]}, expect='bytes',
        )

    async def import_checklist_items(self, project_id: Union[str, UUID], content: bytes) -> dict[str, Any]:
        """Import a checklist ZIP into a project and return its task id.

        ``POST /project/{projectId}/graph/checklist/import_items/``.
        """
        return await self.http_client.post(f'{self.api_url}/project/{project_id}/graph/checklist/import_items/',
                                           data=content, headers={'Content-Type': 'application/octet-stream'})

    async def create_checklist_items(self, project_id: Union[str, UUID],
                                     items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        """Create checklist items, including any nested children.

        ``POST /project/{projectId}/graph/checklist/items``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/checklist/items',
            json=list(items),
        )

    async def update_checklist_items(self, project_id: Union[str, UUID],
                                     changes: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        """Apply partial changes to multiple checklist items by graph ID.

        ``PATCH /project/{projectId}/graph/checklist/items``.
        """
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/checklist/items',
            json=list(changes),
        )

    async def update_checklist_item(self, project_id: Union[str, UUID], item_id: int,
                                    changes: dict[str, Any]) -> dict[str, Any]:
        """Apply partial changes to one checklist item by graph ID.

        ``PATCH /project/{projectId}/graph/checklist/items/{itemId}``.
        """
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/checklist/items/{item_id}',
            json=changes,
        )

    async def delete_checklist_item(self, project_id: Union[str, UUID], item_id: int) -> dict[str, Any]:
        """Delete one checklist item by graph ID.

        ``DELETE /project/{projectId}/graph/checklist/items/{itemId}``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/checklist/items/{item_id}',
        )

    async def delete_checklist_items(self, project_id: Union[str, UUID],
                                     item_ids: Iterable[int]) -> list[dict[str, Any]]:
        """Delete multiple checklist items by graph ID.

        ``POST /project/{projectId}/graph/checklist/delete_items/``.
        """
        return await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/checklist/delete_items/',
            json={'checklists': list(item_ids)},
        )

    async def assign_checklist_items(self, project_id: Union[str, UUID], item_ids: Iterable[int],
                                     user_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Assign the specified checklist items to a user.

        ``PUT /project/{projectId}/graph/checklist/set_assignee/``.
        """
        return await self.http_client.put(
            f'{self.api_url}/project/{project_id}/graph/checklist/set_assignee/',
            json={'userId': str(user_id), 'checklists': list(item_ids)},
        )

    async def unassign_checklist_items(self, project_id: Union[str, UUID],
                                       item_ids: Iterable[int]) -> list[dict[str, Any]]:
        """Clear the assignee of the specified checklist items.

        ``PUT /project/{projectId}/graph/checklist/unset_assignee/``.
        """
        return await self.http_client.put(
            f'{self.api_url}/project/{project_id}/graph/checklist/unset_assignee/',
            json={'checklists': list(item_ids)},
        )

    async def link_checklist_nodes(self, project_id: Union[str, UUID], item_uuids: Iterable[Union[str, UUID]],
                                   node_uuids: Iterable[Union[str, UUID]]) -> None:
        """Link checklist items to existing graph nodes using their UUIDs.

        ``POST /project/{projectId}/graph/checklist/connections/``.
        """
        await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/checklist/connections/',
            json={'checkmarksUuid': [str(item) for item in item_uuids], 'nodesUuid': [str(node) for node in node_uuids]},
            expect='empty',
        )

    async def update_checklist_node_link(self, project_id: Union[str, UUID], item_uuid: Union[str, UUID],
                                         node_uuid: Union[str, UUID], done: str,
                                         resolution: Optional[str] = None) -> dict[str, Any]:
        """Set the completion state and optional resolution of a checklist link.

        ``PATCH /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}``.
        """
        body = {'done': done}
        if resolution is not None:
            body['resolution'] = resolution
        return await self.http_client.patch(
            f'{self.api_url}/project/{project_id}/graph/checklist/items/{item_uuid}/connections/{node_uuid}',
            json=body,
        )

    async def unlink_checklist_node(self, project_id: Union[str, UUID], item_uuid: Union[str, UUID],
                                    node_uuid: Union[str, UUID]) -> dict[str, Any]:
        """Remove a checklist item's link to a graph node and return the item.

        ``DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/{nodeId}``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/checklist/items/{item_uuid}/connections/{node_uuid}')

    async def link_checklist_issues(self, project_id: Union[str, UUID], item_uuids: Iterable[Union[str, UUID]],
                                    issue_uuids: Iterable[Union[str, UUID]]) -> None:
        """Link checklist items to existing issues using their UUIDs.

        ``POST /project/{projectId}/graph/checklist/connections/issues/``.
        """
        await self.http_client.post(
            f'{self.api_url}/project/{project_id}/graph/checklist/connections/issues/',
            json={'checkmarksUuid': [str(item) for item in item_uuids],
                  'nodesUuid': [str(issue) for issue in issue_uuids]},
            expect='empty',
        )

    async def unlink_checklist_issue(self, project_id: Union[str, UUID], item_uuid: Union[str, UUID],
                                     issue_uuid: Union[str, UUID]) -> dict[str, Any]:
        """Remove a checklist item’s link to an issue.

        ``DELETE /project/{projectId}/graph/checklist/items/{itemId}/connections/issues/{nodeId}``.
        """
        return await self.http_client.delete(
            f'{self.api_url}/project/{project_id}/graph/checklist/items/{item_uuid}/connections/issues/{issue_uuid}',
        )

    # Components

    async def get_component_settings(self) -> list[dict[str, Any]]:
        """List the component definitions and their field metadata.

        ``GET /settings/components/``.
        """
        return await self.http_client.get(f'{self.api_url}/settings/components/')

    async def create_component_settings(self, settings: dict[str, Any]) -> dict[str, Any]:
        """Create a component definition with its field settings.

        ``POST /settings/components/``. Pass Hive keys such as ``technicalName``,
        ``fieldsSettings`` and ``order``.
        """
        return await self.http_client.post(f'{self.api_url}/settings/components/', json=settings)

    async def update_component_settings(self, settings_id: Union[str, UUID],
                                        settings: dict[str, Any]) -> dict[str, Any]:
        """Update a component definition.

        ``PATCH /settings/components/{componentSettingsId}/``. Include the
        complete ``fieldsSettings`` and ``order`` to keep the existing fields.
        Hive clears them when they are omitted.
        """
        return await self.http_client.patch(f'{self.api_url}/settings/components/{settings_id}/', json=settings)

    async def delete_component_settings(self, settings_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a component definition.

        ``DELETE /settings/components/{componentSettingsId}/``.
        """
        return await self.http_client.delete(f'{self.api_url}/settings/components/{settings_id}/')

    async def upload_component_file(self, settings_id: Union[str, UUID], filename: str, content: bytes,
                                    content_type: str = 'application/octet-stream') -> dict[str, Any]:
        """Upload a file for a component definition and return its metadata.

        ``POST /settings/components/{componentSettingsId}/file/``. Use the
        returned ``id`` to download the file or link it to a value.
        """
        form = _shared.make_file_form({}, filename, content, content_type)
        return await self.http_client.post(f'{self.api_url}/settings/components/{settings_id}/file/', data=form)

    async def get_component_file(self, settings_id: Union[str, UUID], file_id: Union[str, UUID]) -> bytes:
        """Download a component file as bytes.

        ``GET /settings/components/{componentSettingsId}/file/{fileId}/``.
        """
        return await self.http_client.get(f'{self.api_url}/settings/components/{settings_id}/file/{file_id}/',
                                          expect='bytes')

    async def link_component_file_to_value(self, settings_id: Union[str, UUID], file_id: Union[str, UUID],
                                           value_id: Union[str, UUID]) -> dict[str, Any]:
        """Attach an uploaded component file to a saved component value.

        ``PATCH /settings/components/{componentSettingsId}/file/{fileId}/``.
        """
        return await self.http_client.patch(f'{self.api_url}/settings/components/{settings_id}/file/{file_id}/',
                                            json={'componentSettingsValueId': str(value_id)})

    async def get_component_values(self, settings_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """List the saved values of a component definition.

        ``GET /settings/components/{componentSettingsId}/values/``.
        """
        return await self.http_client.get(f'{self.api_url}/settings/components/{settings_id}/values/')

    async def create_component_value(self, settings_id: Union[str, UUID],
                                     value: dict[str, Any]) -> dict[str, Any]:
        """Create a saved value with a name and a ``fieldsValue`` map.

        ``POST /settings/components/{componentSettingsId}/values/``.
        """
        return await self.http_client.post(f'{self.api_url}/settings/components/{settings_id}/values/', json=value)

    async def update_component_value(self, settings_id: Union[str, UUID], value_id: Union[str, UUID],
                                     changes: dict[str, Any]) -> dict[str, Any]:
        """Update a saved value's name or field values.

        ``PATCH /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/``.
        """
        return await self.http_client.patch(f'{self.api_url}/settings/components/{settings_id}/values/{value_id}/',
                                            json=changes)

    async def delete_component_value(self, settings_id: Union[str, UUID],
                                     value_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a saved value from its component definition.

        ``DELETE /settings/components/{componentSettingsId}/values/{componentSettingsValueId}/``.
        """
        return await self.http_client.delete(f'{self.api_url}/settings/components/{settings_id}/values/{value_id}/')

    async def export_component_settings(self, settings_ids: Iterable[Union[str, UUID]]) -> bytes:
        """Export selected component definitions as JSON file bytes.

        ``POST /settings/components/export_items/``.
        """
        return await self.http_client.post(f'{self.api_url}/settings/components/export_items/',
                                           json=[str(settings_id) for settings_id in settings_ids], expect='bytes')

    async def import_component_settings(self, filename: str, content: bytes) -> list[dict[str, Any]]:
        """Import a JSON file of component definitions and return their metadata.

        ``POST /settings/components/import_items/``.
        """
        form = _shared.make_file_form({}, filename, content, 'application/json', field_name='importFile')
        return await self.http_client.post(f'{self.api_url}/settings/components/import_items/', data=form)

    async def export_component_values(self, settings_id: Union[str, UUID]) -> dict[str, Any]:
        """Request a ZIP export of a component definition and its values.

        ``POST /settings/components/{componentSettingsId}/export_value/``. Returns a task id.
        """
        return await self.http_client.post(f'{self.api_url}/settings/components/{settings_id}/export_value/')

    async def import_component_values(self, settings_id: Union[str, UUID], filename: str,
                                      content: bytes) -> dict[str, Any]:
        """Import values from a ZIP into a component definition and return a task id.

        ``POST /settings/components/{componentSettingsId}/import_value/``.
        """
        form = _shared.make_file_form({}, filename, content, 'application/zip', field_name='importFile')
        return await self.http_client.post(f'{self.api_url}/settings/components/{settings_id}/import_value/', data=form)

    async def get_component_task(self, settings_id: Union[str, UUID], task_id: Union[str, UUID]) -> dict[str, Any]:
        """Return the current state and metadata of a component task.

        ``GET /settings/components/{componentSettingsId}/task/{taskId}/``.
        """
        return await self.http_client.get(f'{self.api_url}/settings/components/{settings_id}/task/{task_id}/')

    async def get_component_task_result(self, settings_id: Union[str, UUID], task_id: Union[str, UUID]) -> bytes:
        """Download the available result of a component task as bytes.

        ``GET /settings/components/{componentSettingsId}/task/{taskId}/result/``.
        """
        return await self.http_client.get(
            f'{self.api_url}/settings/components/{settings_id}/task/{task_id}/result/', expect='bytes',
        )

    async def delete_project_component_value(self, project_id: Union[str, UUID],
                                             project_value_id: Union[str, UUID]) -> dict[str, Any]:
        """Delete a component value attached to a project.

        ``DELETE /project/{projectId}/components/{projectComponentValueId}/``.
        Pass the UUID of the project's attached value.
        """
        return await self.http_client.delete(f'{self.api_url}/project/{project_id}/components/{project_value_id}/')

    @property
    def proxies(self) -> MutableMapping[str, str]:
        """HTTP proxies by scheme, e.g. ``{"https": "http://proxy:3128"}``."""
        return self.http_client.proxies

    @proxies.setter
    def proxies(self, proxies: dict) -> None:
        self.http_client.proxies = proxies

