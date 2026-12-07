"""Request building for the client: the API URL, query parameters, the project form."""

import datetime
import json
import re
from typing import Any, Dict, Optional, Union
from urllib.parse import urlsplit
from uuid import UUID

import aiohttp

from hexway_hive_api.rest import exceptions

_DEFAULT_PORTS = {'http': 80, 'https': 443}


def make_api_url_from(server: str, port: Optional[int] = None) -> str:
    """Build the API URL, ``scheme://host:port[/path]/api``, from a Hive address.

    ``server`` is ``http(s)://host[:port][/path]``. A port in the URL is used
    before ``port``; with neither, 443 for https and 80 for http. A trailing slash
    and a sub-path (Hive behind a reverse proxy) are handled.

    Raises:
        IncorrectServerUrl: No scheme, an unsupported scheme, no host or a bad port.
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


def query_params(params: Dict[str, Any]) -> Dict[str, Any]:
    """Convert query parameters to the form Hive reads.

    Booleans become ``true``/``false`` (aiohttp does not accept ``bool`` values)
    and ``None`` values are dropped. The argument is not changed.
    """
    return {name: ('true' if value else 'false') if isinstance(value, bool) else value
            for name, value in params.items() if value is not None}


def make_file_form(fields: Dict[str, str], filename: str, content: bytes, content_type: str,
                   *, field_name: str = 'file') -> aiohttp.MultipartWriter:
    """Build a multipart upload with one named file and the accompanying fields."""
    form = aiohttp.MultipartWriter('form-data')
    part = form.append(content, {'Content-Type': content_type})
    part.set_content_disposition('form-data', name=field_name, filename=filename)
    for name, value in fields.items():
        form.append(value).set_content_disposition('form-data', name=name)
    return form


#: Model names accepted by ``update_project`` and the Hive form fields they stand for.
PROJECT_FIELD_ALIASES = {
    'name': 'projectName',
    'description': 'projectDescription',
    'start_date': 'projectStartDate',
    'end_date': 'projectEndDate',
    'group_id': 'projectGroupId',
}
#: Project fields that hold a date-time.
PROJECT_DATE_FIELDS = ('projectStartDate', 'projectEndDate')
_PLAIN_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def hive_datetime(value: Any) -> Any:
    """Return a project date in Hive's format, ``2026-03-01T00:00:00.000000Z``.

    ``POST /project`` answers 500 when one date is a plain date and the other a
    date-time, so plain dates (``2026-03-01`` or a ``date``) and ``datetime``
    objects are converted; a naive ``datetime`` is taken as UTC. Other values are
    returned as they are.
    """
    if isinstance(value, datetime.datetime):
        if value.tzinfo is not None:
            value = value.astimezone(datetime.timezone.utc).replace(tzinfo=None)
        return value.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
    if isinstance(value, datetime.date):
        return f'{value.isoformat()}T00:00:00.000000Z'
    if isinstance(value, str) and _PLAIN_DATE.match(value):
        return f'{value}T00:00:00.000000Z'
    return value


#: Form fields of ``PUT /project/{projectId}`` that ``update_project`` sends, in this order.
PROJECT_FORM_FIELDS = ('projectName', 'projectDescription', 'projectStartDate', 'projectEndDate', 'projectGroupId')
#: Form fields of ``PUT /project/{projectId}`` sent only when ``fields`` sets them; Hive keeps them otherwise.
PROJECT_OPTIONAL_FORM_FIELDS = ('projectScope', 'projectSlug', 'defaultReportTemplateName')


def project_update_form(project: Dict[str, Any], project_id: Union[str, UUID], fields: Dict[str, Any]) -> Dict[str, Any]:
    """Build the form of ``PUT /project/{projectId}`` from a project and the changes.

    ``fields`` may use the model names (``name``, ``description``, ``start_date``,
    ``end_date``, ``group_id``) or Hive's names (``projectName``, ...). ``data`` is
    merged key by key, so custom fields missing from it keep their values.
    ``projectGroupId`` comes from ``fields``, else from the project's ``group.id``.
    ``projectScope``, ``projectSlug`` and ``defaultReportTemplateName`` are sent only
    when ``fields`` sets them. Other keys are not sent. Works on plain dicts and
    changes neither argument.
    ``project_id`` is not used (the id is in the URL); it stays for compatibility.
    """
    changes = {PROJECT_FIELD_ALIASES.get(key, key): value for key, value in fields.items()}
    data = dict(project.get('data') or {})
    data.update(changes.pop('data', None) or {})
    _unwrap_single_values(data, project.get('projectSchema'))

    current = dict(project)
    if 'projectGroupId' not in current and isinstance(current.get('group'), dict) and 'id' in current['group']:
        current['projectGroupId'] = current['group']['id']
    form = {name: changes[name] if name in changes else current.get(name) for name in PROJECT_FORM_FIELDS}
    form.update({name: changes[name] for name in PROJECT_OPTIONAL_FORM_FIELDS if name in changes})
    form.update({name: hive_datetime(form[name]) for name in PROJECT_DATE_FIELDS})
    form['data'] = json.dumps(data)
    return form


#: Fields of an issue schema that ``PUT /customization/issues/{customizationId}/`` takes.
ISSUE_SCHEMA_FIELDS = ('name', 'description', 'order', 'predefinedFieldsSettings', 'additionalFieldsSettings',
                       'scoreMethod', 'assetVersion', 'componentSettings')


def issue_schema_update_body(schema: Dict[str, Any], changes: Dict[str, Any]) -> Dict[str, Any]:
    """Build the body of ``PUT /customization/issues/{customizationId}/`` from a schema and the changes.

    Hive's PUT needs the whole schema, so the keys of ``changes`` replace those of
    ``schema`` and the rest is sent as read. Only ``ISSUE_SCHEMA_FIELDS`` are sent:
    the read-only keys of an answer (``id``, ``userId``, ``timestamp``,
    ``structures``) and unknown keys are left out. Neither argument is changed.
    """
    merged = {**schema, **changes}
    return {name: merged[name] for name in ISSUE_SCHEMA_FIELDS if name in merged}


#: The fields of ``PUT /templates/issues/packs/{packId}/{templateId}``.
ISSUE_TEMPLATE_FIELDS = ('name', 'templateFields', 'templateSchema', 'keyWords')


def issue_template_update_body(template: Dict[str, Any], changes: Dict[str, Any]) -> Dict[str, Any]:
    """Build the body of ``PUT /templates/issues/packs/{packId}/{templateId}`` from a template and the changes.

    Hive's PUT replaces the whole template (a key left out is cleared), so the keys
    of ``changes`` replace those of ``template`` and the rest is sent as read. Only
    ``ISSUE_TEMPLATE_FIELDS`` are sent (Hive refuses other keys), and no ``None``:
    Hive refuses ``null``, and leaving ``keyWords`` out clears it. Neither argument
    is changed.
    """
    merged = {**template, **changes}
    return {name: merged[name] for name in ISSUE_TEMPLATE_FIELDS if merged.get(name) is not None}


def project_create_form(fields: Dict[str, Any]) -> Dict[str, Any]:
    """Build the form of ``POST /project`` from the fields of a new project.

    ``fields`` may use the model names (``name``, ``description``, ``start_date``,
    ``end_date``, ``group_id``) or Hive's names (``projectName``,
    ``projectTemplateID``, ...). A ``data`` dict is sent as JSON. Other keys are
    sent as they are. Dates are converted with ``hive_datetime``. The argument is
    not changed.
    """
    form = {PROJECT_FIELD_ALIASES.get(key, key): value for key, value in fields.items()}
    form.update({name: hive_datetime(form[name]) for name in PROJECT_DATE_FIELDS if name in form})
    if isinstance(form.get('data'), dict):
        form['data'] = json.dumps(form['data'])
    return form


def _unwrap_single_values(data: Dict[str, Any], schema: Optional[Dict[str, Any]]) -> None:
    """Replace ``[value]`` with ``value`` for project schema fields that are not lists.

    Hive returns some single-value fields (``TEXT_SUGGESTED``) as one-item lists but
    rejects that form on write (400 "Expected one of [...]").
    """
    if not isinstance(schema, dict):
        return
    settings = (schema.get('predefinedFieldsSettings') or []) + (schema.get('additionalFieldsSettings') or [])
    for field in settings:
        name = field.get('name') if isinstance(field, dict) else None
        value = data.get(name)
        if name and not field.get('isList') and isinstance(value, list) and len(value) == 1:
            data[name] = value[0]
