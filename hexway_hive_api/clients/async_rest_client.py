"""Asynchronous version of the Hive REST client."""

import ssl

import aiohttp
from typing import Any, AsyncGenerator, MutableMapping, Optional, Self, Union
from uuid import UUID

from synchronicity.async_wrap import asynccontextmanager

from hexway_hive_api.rest import exceptions
from hexway_hive_api.rest.exceptions import ClientError, HiveRestError, TransportError
from hexway_hive_api.rest.enums import ClientState
from hexway_hive_api.rest.http_client.async_http_client import AsyncHTTPClient
from hexway_hive_api.clients import _shared


class AsyncRestClient:
    """Asynchronous REST client used to communicate with Hive.

    This is the only implementation of the API methods; :class:`RestClient` is
    the same class made blocking by synchronicity.

    Attributes:
        http_client (AsyncHTTPClient): HTTP client used for requests (native async
            use only; bound to the event loop the client connected on).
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

        self.http_client: AsyncHTTPClient = AsyncHTTPClient()
        self._state: ClientState = ClientState.NOT_CONNECTED

        self._server: Optional[str] = server
        self._api_url: Optional[str] = api_url  # In case server uses not standard api-route
        self._username: Optional[str] = username
        self.__password: Optional[str] = password
        self.proxies = proxies

        cert = other.pop('cert', None)
        self._cert: Optional[Union[str, tuple[str, str]]] = cert
        self.http_client.update_params(**other)
        if cert:
            context = self._make_ssl_context(cert)
            self.http_client.update_params(ssl=context)

    # Public state is exposed as properties: the blocking RestClient (a synchronicity
    # wrapper of this class) only reaches properties and methods, not plain attributes.

    @property
    def state(self) -> ClientState:
        """Connection state: ``not_connected``, ``connected`` or ``disconnected``."""
        return self._state

    @property
    def server(self) -> Optional[str]:
        """Server address given to the constructor or ``connect``."""
        return self._server

    @server.setter
    def server(self, value: Optional[str]) -> None:
        self._server = value

    @property
    def api_url(self) -> Optional[str]:
        """API URL the requests go to (``scheme://host:port[/path]/api``)."""
        return self._api_url

    @api_url.setter
    def api_url(self, value: Optional[str]) -> None:
        self._api_url = value

    @property
    def username(self) -> Optional[str]:
        """Login given to the constructor or ``connect``."""
        return self._username

    @username.setter
    def username(self, value: Optional[str]) -> None:
        self._username = value

    @property
    def cert(self) -> Optional[Union[str, tuple[str, str]]]:
        """Client certificate (path or ``(cert, key)``) for TLS client authentication."""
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
                      ) -> None:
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

        if not any([server, self.server]) and not any([api_url, self.api_url]):
            raise exceptions.ServerNotFound()

        username = username or self.username
        password = password or self.__password
        if not username or not password:
            raise exceptions.RestConnectionError('You must provide username and password.')

        cert = other.pop('cert', None) or self.cert
        self.http_client.update_params(**other)
        if cert:
            self.cert = cert
            context = self._make_ssl_context(cert)
            self.http_client.update_params(ssl=context)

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

    async def disconnect(self) -> bool:
        """Log out (``DELETE /session``) and close the client's session.

        The local session is closed even if the logout fails (an error answer or
        no answer is ignored). Calling it again, or before ``connect``, is safe
        and sends nothing.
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
        """Context manager: ``connect(**kwargs)`` on enter, ``disconnect()`` on exit (also on errors).

        ``async with`` on ``AsyncRestClient``, ``with`` on ``RestClient``.
        """

        await self.connect(**kwargs)
        try:
            yield self
        finally:
            await self.disconnect()

    @staticmethod
    def _make_ssl_context(cert: Union[str, tuple[str, str]]) -> ssl.SSLContext:
        """Create SSL context from certificate chain."""

        context = ssl.create_default_context()
        if isinstance(cert, (list, tuple)):
            context.load_cert_chain(cert[0], cert[1])
        else:
            context.load_cert_chain(cert)
        return context

    @staticmethod
    def make_api_url_from(server: str, port: Optional[int] = None) -> str:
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
        return _shared.make_api_url_from(server, port)

    async def get_project(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Retrieve project information."""

        return await self.http_client.get(f'{self.api_url}/project/{project_id}')

    async def get_project_pages_metadata(self, project_id: Union[str, UUID]) -> list[dict[str, Any]]:
        """Retrieve list of wiki pages for the given project."""

        return await self.http_client.get(f'{self.api_url}/project/{project_id}/description')

    async def get_project_page_metadata(self, project_id: Union[str, UUID], node_id: Union[int, str]) -> dict[str, Any]:
        """Retrieve wiki page metadata for the given project."""

        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/nodes/{node_id}')

    async def get_projects(self, filters: Optional[dict[str, Any]] = None, **params: Any) -> dict[str, Any]:
        """Return a page of projects that match ``filters``.

        ``filters`` is Hive's filter body as is (camelCase keys: ``search``, ``isArchived``,
        ``projectGroupIDs``, ``projectName``, ``data``, ...); ``None`` means all projects.
        ``params`` go to the query string: ``offset``, ``limit`` (``-1`` for all), ``order``.
        """

        return await self.http_client.post(f'{self.api_url}/project/filter/', params=params,
                                           json=dict(filters or {}))

    async def get_project_templates(self, **params: Any) -> dict[str, Any]:
        """Return a page of project templates.

        ``params`` go to the query string: ``offset``, ``limit``, ``search`` (in the name
        and the description).
        """
        return await self.http_client.get(f'{self.api_url}/project/templates/', params=_shared.query_params(params))

    async def get_project_template(self, template_id: Union[str, UUID]) -> dict[str, Any]:
        """Return one project template with its ``projectSchema``, ``checklists`` and ``wikiPages``."""
        return await self.http_client.get(f'{self.api_url}/project/templates/{template_id}/')

    async def get_project_fields(self) -> list[dict[str, Any]]:
        """Return the custom project fields of all project templates (``name``, ``type``, ...)."""
        return await self.http_client.get(f'{self.api_url}/project/schema/fields/')

    async def get_file(self, project_id: Union[str, UUID], file_id: Union[str, UUID]) -> bytes:
        """Download raw file from project storage."""

        return await self.http_client.get(f'{self.api_url}/project/{project_id}/graph/file/{file_id}', expect='bytes')

    async def get_issues(self, project_id: Union[str, UUID], offset: int = 0, limit: int = 100) -> dict[str, Any]:
        """Retrieve paginated issues list for the given project."""

        response = await self.http_client.post(
            url=f'{self.api_url}/project/{project_id}/graph/issue_list?offset={offset}&limit={limit}',
            json={})
        return response

    async def get_users(self, **params: Any) -> list[dict[str, Any]]:
        """Return the users of Hive that match the filters in ``params`` (all without any).

        ``params`` go to the query string under Hive's names: ``search``, ``role``
        (``ADMIN``, ``EDITOR``, ``READONLY``), ``confirmed``, ``order``,
        ``createDateGte``, ``loginDateLte``, ... Booleans are sent as ``true``/``false``,
        ``None`` values are left out.
        """
        return await self.http_client.get(f'{self.api_url}/user/', params=_shared.query_params(params))

    async def get_user(self, user_id: Union[str, UUID]) -> dict[str, Any]:
        """Return one user by id."""
        return await self.http_client.get(f'{self.api_url}/user/{user_id}/')

    async def get_me(self) -> dict[str, Any]:
        """Return the logged-in user."""
        return await self.http_client.get(f'{self.api_url}/user/me/')

    async def get_groups(self) -> dict[str, Any]:
        """Return the group tree the user can see: the root group with nested ``children``."""
        return await self.http_client.get(f'{self.api_url}/groups/')

    async def get_group(self, group_id: Union[str, UUID]) -> dict[str, Any]:
        """Return one group by id, with its ``users`` and ``children``."""
        return await self.http_client.get(f'{self.api_url}/groups/{group_id}')

    async def update_project(self, project_id: Union[str, UUID], fields: dict[str, Any]) -> dict[str, Any]:
        """Update project fields while preserving existing ``data`` section."""

        project = await self.get_project(project_id)
        form = _shared.project_update_form(project, project_id, fields)
        return await self.http_client.put(f'{self.api_url}/project/{project_id}',
                                          data=self._make_form(form))

    @staticmethod
    def _make_form(fields: dict) -> aiohttp.MultipartWriter:
        """Build a ``multipart/form-data`` body of plain text fields.

        Fields with ``None`` values are skipped; other values are sent as ``str(value)``.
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
        """Update issue data within a project."""

        return await self.http_client.patch(f'{self.api_url}/project/{project_id}/graph/issues/{issue_id}', json=fields)

    async def archive_project(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Move project to archive."""

        return await self.http_client.put(f'{self.api_url}/project/{project_id}/archive', json={'archived': True})

    async def activate_project(self, project_id: Union[str, UUID]) -> dict[str, Any]:
        """Restore archived project."""

        return await self.http_client.put(f'{self.api_url}/project/{project_id}/archive', json={'archived': False})

    async def get_statuses(self) -> list[dict[str, Any]]:
        """Return available issue statuses."""

        return await self.http_client.get(f'{self.api_url}/settings/issues/statuses/')

    @property
    def proxies(self) -> MutableMapping[str, str]:
        """Return proxy configuration."""

        return self.http_client.proxies

    @proxies.setter
    def proxies(self, proxies: dict) -> None:
        """Set proxy configuration for HTTP requests."""

        self.http_client.proxies = proxies

