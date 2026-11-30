"""Logic shared by the sync and async clients (URL building, request payloads)."""

import json
from typing import Any, Dict, Optional, Union
from urllib.parse import urlsplit
from uuid import UUID

from hexway_hive_api.rest import exceptions

_DEFAULT_PORTS = {'http': 80, 'https': 443}


def make_api_url_from(server: str, port: Optional[int] = None) -> str:
    """Build the API URL (``scheme://host:port[/path]/api``) from a server address.

    ``server`` is ``http(s)://host[:port][/path]``. A port in the URL wins over
    ``port``; without either, 443 (https) or 80 (http) is used. A trailing slash
    and a sub-path (Hive behind a reverse proxy prefix) are handled.
    """
    if not server or '://' not in server:
        raise exceptions.IncorrectServerUrl('Protocol not defined in server URL.')
    parts = urlsplit(server.strip())
    scheme = parts.scheme.lower()
    if not scheme:
        raise exceptions.IncorrectServerUrl('Protocol not defined in server URL.')
    if scheme not in _DEFAULT_PORTS:
        raise exceptions.IncorrectServerUrl(f'Unsupported protocol {scheme!r} in server URL.')
    if not parts.hostname:
        raise exceptions.IncorrectServerUrl('Host not defined in server URL.')
    try:
        url_port = parts.port
    except ValueError as exc:
        raise exceptions.IncorrectServerUrl(f'Invalid port in server URL {server!r}.') from exc

    host = parts.hostname
    if ':' in host:  # IPv6 literal
        host = f'[{host}]'
    port = url_port or port or _DEFAULT_PORTS[scheme]
    return f'{scheme}://{host}:{port}{parts.path.rstrip("/")}/api'


#: Model-style names accepted by ``update_project`` and the Hive form fields they stand for.
def query_params(params: Dict[str, Any]) -> Dict[str, Any]:
    """Query parameters as Hive reads them: booleans as ``true``/``false``, ``None`` left out.

    aiohttp rejects ``bool`` values in ``params``.
    """
    return {name: ('true' if value else 'false') if isinstance(value, bool) else value
            for name, value in params.items() if value is not None}


PROJECT_FIELD_ALIASES = {
    'name': 'projectName',
    'description': 'projectDescription',
    'start_date': 'projectStartDate',
    'end_date': 'projectEndDate',
    'group_id': 'projectGroupId',
}
#: Form fields of ``PUT /project/{projectId}`` that ``update_project`` sends, in this order.
PROJECT_FORM_FIELDS = ('projectName', 'projectDescription', 'projectStartDate', 'projectEndDate', 'projectGroupId')


def project_update_form(project: Dict[str, Any], project_id: Union[str, UUID], fields: Dict[str, Any]) -> Dict[str, Any]:
    """Merge ``fields`` into the project as read from Hive and return the PUT form fields.

    ``fields`` may use the model's field names (``name``, ``description``,
    ``start_date``, ``end_date``, ``group_id``) or Hive's names (``projectName``, ...).
    ``data`` is merged key by key, so existing values are kept. ``projectGroupId``
    comes from ``fields``, else from the project's nested ``group.id``. Other keys
    are not sent. Plain dicts only: no model is involved, and neither argument is
    modified. ``project_id`` is kept for compatibility; the id travels in the URL.
    """
    changes = {PROJECT_FIELD_ALIASES.get(key, key): value for key, value in fields.items()}
    data = dict(project.get('data') or {})
    data.update(changes.pop('data', None) or {})
    _unwrap_single_values(data, project.get('projectSchema'))

    current = dict(project)
    if 'projectGroupId' not in current and isinstance(current.get('group'), dict) and 'id' in current['group']:
        current['projectGroupId'] = current['group']['id']
    form = {name: changes[name] if name in changes else current.get(name) for name in PROJECT_FORM_FIELDS}
    form['data'] = json.dumps(data)
    return form


def _unwrap_single_values(data: Dict[str, Any], schema: Optional[Dict[str, Any]]) -> None:
    """Turn ``[value]`` back into ``value`` for project schema fields that are not lists.

    Hive returns some single-value fields (``TEXT_SUGGESTED``) as one-item lists but
    rejects that form when the data is written back (400 "Expected one of [...]").
    """
    if not isinstance(schema, dict):
        return
    settings = (schema.get('predefinedFieldsSettings') or []) + (schema.get('additionalFieldsSettings') or [])
    for field in settings:
        name = field.get('name') if isinstance(field, dict) else None
        value = data.get(name)
        if name and not field.get('isList') and isinstance(value, list) and len(value) == 1:
            data[name] = value[0]
