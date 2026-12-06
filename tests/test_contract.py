"""Contract tests: every request the library sends must fit the Hive OpenAPI contract.

No server and no network. ``hivecontract.recorder`` calls every public method of
both clients against an in-memory session; each recorded request is checked
against ``contracts/hive-<newest>/contract.yaml`` (method, path, path/query
parameters, request body). Set ``HIVE_CONTRACT=contracts/hive-<version>`` to
check against another version. See docs/testing.md.
"""

import base64
import json
import os
from pathlib import Path
from typing import Any, Dict, List

import pytest
from openapi_schema_validator import OAS30WriteValidator, oas30_format_checker

from hexway_hive_api import AsyncRestClient, RestClient
from hivecontract import recorder
from hivecontract import spec as spec_mod
from hivecontract.__main__ import CONTRACT, META, latest_contract_dir
from hivecontract.spec import Operation

pytestmark = pytest.mark.contract

REGENERATE = 'run `python -m hivecontract trim` (or `extract` with the installer) and commit the result'


def _contract_dir() -> Path:
    override = os.environ.get('HIVE_CONTRACT')
    if override:
        return Path(override)
    found = latest_contract_dir()
    assert found is not None, 'no contracts/hive-*/contract.yaml; run `python -m hivecontract extract`'
    return found


CONTRACT_DIR = _contract_dir()
CONTRACT_SPEC: Dict[str, Any] = spec_mod.load((CONTRACT_DIR / CONTRACT).read_text(encoding='utf-8'))
RECORDED = recorder.record_all()


def _id(request: recorder.RecordedRequest) -> str:
    return f'{request.client}-{request.call}-{request.method}'


def _validate(schema: Dict[str, Any], value: Any) -> List[str]:
    """Validate ``value`` against a schema of the contract; return readable errors."""
    root = {'allOf': [schema], 'components': CONTRACT_SPEC.get('components', {})}
    validator = OAS30WriteValidator(root, format_checker=oas30_format_checker)
    return [f'{"/".join(map(str, e.absolute_path)) or "<value>"}: {e.message}'
            for e in validator.iter_errors(value)]


def _coerce(schema: Dict[str, Any], raw: str) -> Any:
    """Convert text fields to the declared type."""
    kind = spec_mod.resolve(CONTRACT_SPEC, schema).get('type')
    try:
        if kind == 'integer':
            return int(raw)
        if kind == 'number':
            return float(raw)
        if kind == 'boolean':
            return {'true': True, 'false': False}.get(raw.lower(), raw)
    except ValueError:
        pass
    return raw


def _operation_for(request: recorder.RecordedRequest) -> Operation:
    assert request.path is not None, f'URL is outside the API: {request.url}'
    matched = spec_mod.match_path(CONTRACT_SPEC, request.path)
    operation = Operation(matched[0], request.method) if matched else None
    if operation is None or spec_mod.get_operation(CONTRACT_SPEC, operation) is None:
        pytest.fail(
            f'{request.method} {request.path} is not in {CONTRACT_DIR.name}/{CONTRACT}.\n'
            f'If this Hive version has the endpoint, {REGENERATE}.\n'
            'If it does not, the library calls an endpoint that Hive does not serve.')
    return operation


def test_every_public_method_has_a_scenario() -> None:
    """A new client method must be added to hivecontract.recorder.SCENARIOS."""
    for cls in (RestClient, AsyncRestClient):
        missing = recorder.api_calls(cls) - set(recorder.SCENARIOS)
        assert not missing, f'{cls.__name__}: add {sorted(missing)} to hivecontract/recorder.py SCENARIOS'
    known = recorder.api_calls(RestClient) | recorder.api_calls(AsyncRestClient)
    stale = set(recorder.SCENARIOS) - known
    assert not stale, f'SCENARIOS has methods no client has: {sorted(stale)}'


def test_every_call_sends_a_request() -> None:
    for client, cls in (('sync', RestClient), ('async', AsyncRestClient)):
        calls = {r.call for r in RECORDED if r.client == client}
        expected = (recorder.api_calls(cls) & set(recorder.SCENARIOS)) | {'connect', 'disconnect'}
        assert expected <= calls, f'{client}: no request recorded for {sorted(expected - calls)}'


@pytest.mark.parametrize('request_', RECORDED, ids=_id)
def test_transport_accepts_the_arguments(request_: recorder.RecordedRequest) -> None:
    """Catches calls that would raise TypeError in requests/aiohttp before reaching Hive."""
    assert not request_.errors, '\n'.join(request_.errors)


@pytest.mark.parametrize('request_', RECORDED, ids=_id)
def test_request_fits_the_contract(request_: recorder.RecordedRequest) -> None:
    operation = _operation_for(request_)
    op = spec_mod.get_operation(CONTRACT_SPEC, operation)
    params = spec_mod.parameters(CONTRACT_SPEC, operation)
    problems: List[str] = []

    # Path parameters
    path_values = spec_mod.match_path(CONTRACT_SPEC, request_.path)[1]  # type: ignore[index]
    for param in params:
        if param['in'] == 'path' and param['name'] in path_values:
            value = _coerce(param.get('schema', {}), path_values[param['name']])
            problems += [f'path {param["name"]}: {e}' for e in _validate(param.get('schema', {}), value)]

    # Query parameters
    declared = {p['name']: p for p in params if p['in'] == 'query'}
    for name, values in request_.query.items():
        if name not in declared:
            problems.append(f'query parameter {name!r} is not declared (declared: {sorted(declared)})')
            continue
        schema = declared[name].get('schema', {})
        resolved = spec_mod.resolve(CONTRACT_SPEC, schema)
        if resolved.get('type') == 'array':  # OpenAPI's default (form, explode): one key per item
            value = [_coerce(resolved.get('items', {}), raw) for raw in values]
            problems += [f'query {name}: {e}' for e in _validate(schema, value)]
            continue
        for raw in values:
            value = _coerce(schema, raw)
            problems += [f'query {name}: {e}' for e in _validate(schema, value)]
    for name, param in declared.items():
        if param.get('required') and name not in request_.query:
            problems.append(f'required query parameter {name!r} is missing')

    # Request body
    body = spec_mod.resolve(CONTRACT_SPEC, op['requestBody']) if 'requestBody' in op else None
    content = (body or {}).get('content', {})
    if request_.has_json:
        if 'application/json' not in content:
            problems.append(f'sends a JSON body, the operation accepts: {sorted(content) or "no body"}')
        else:
            problems += [f'json {e}' for e in _validate(content['application/json'].get('schema', {}),
                                                        request_.json_body)]
    elif request_.form is not None:
        media = next((m for m in ('multipart/form-data', 'application/x-www-form-urlencoded') if m in content), None)
        if media is None:
            problems.append(f'sends a form, the operation accepts: {sorted(content) or "no body"}')
        else:
            schema = content[media].get('schema', {})
            props = spec_mod.resolve(CONTRACT_SPEC, schema).get('properties', {})
            form = {key: base64.b64decode(value['base64']) if isinstance(value, dict)
                    else _coerce(props.get(key, {}), value) for key, value in request_.form.items()}
            problems += [f'form {e}' for e in _validate(schema, form)]
    elif request_.raw_body is not None:
        if request_.content_type not in content:
            problems.append(f'sends {request_.content_type}, the operation accepts: {sorted(content) or "no body"}')
        else:
            schema = content[request_.content_type].get('schema', {})
            problems += [f'body {e}' for e in _validate(schema, request_.raw_body)]
    elif body and body.get('required'):
        problems.append(f'the operation requires a body ({sorted(content)}), none was sent')

    assert not problems, f'{operation} ({CONTRACT_DIR.name}):\n  ' + '\n  '.join(problems)


def test_contract_has_no_unused_operations() -> None:
    """The contract holds exactly the operations the library calls."""
    used, _ = recorder.used_operations(CONTRACT_SPEC, RECORDED)
    unused = set(spec_mod.operations(CONTRACT_SPEC)) - used
    assert not unused, f'not called by the library any more: {sorted(map(str, unused))}; {REGENERATE}'


def test_meta_matches_the_contract() -> None:
    meta = json.loads((CONTRACT_DIR / META).read_text(encoding='utf-8'))
    in_contract = sorted(str(op) for op in sorted(spec_mod.operations(CONTRACT_SPEC)))
    assert sorted(meta['operations']) == in_contract, f'{META} is out of date; {REGENERATE}'
    assert CONTRACT_DIR.name == f'hive-{meta["productVersion"]}'


def test_sync_and_async_clients_send_the_same_requests() -> None:
    """The two clients mirror each other, request for request."""
    def by_call(client: str) -> Dict[str, list]:
        grouped: Dict[str, list] = {}
        for r in RECORDED:
            if r.client == client:
                grouped.setdefault(r.call, []).append(r.normalized())
        return grouped

    sync, async_ = by_call('sync'), by_call('async')
    for call in sorted(set(sync) & set(async_)):
        assert sync[call] == async_[call], f'{call}: sync and async clients send different requests'
