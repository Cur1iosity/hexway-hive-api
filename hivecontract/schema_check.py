"""Validate values against schemas of a (trimmed) OpenAPI 3.0 contract."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from openapi_schema_validator import OAS30Validator, oas30_format_checker

try:  # openapi-schema-validator >= 0.3
    from openapi_schema_validator import OAS30ReadValidator, OAS30WriteValidator
except ImportError:  # pragma: no cover
    OAS30ReadValidator = OAS30WriteValidator = OAS30Validator  # type: ignore[misc]

from hivecontract import spec as spec_mod
from hivecontract.spec import Operation


def _validator(contract: Dict[str, Any], schema: Dict[str, Any], write: bool):
    root = {'allOf': [schema], 'components': contract.get('components', {})}
    cls = OAS30WriteValidator if write else OAS30ReadValidator
    return cls(root, format_checker=oas30_format_checker)


def errors(contract: Dict[str, Any], schema: Dict[str, Any], value: Any, write: bool = False) -> List[str]:
    """Readable validation errors (``write=True`` for request bodies)."""
    return [f'{"/".join(map(str, e.absolute_path)) or "<value>"}: {e.message}'
            for e in _validator(contract, schema, write).iter_errors(value)]


def response_schema(contract: Dict[str, Any], operation: Operation, status: int) -> Optional[Dict[str, Any]]:
    op = spec_mod.get_operation(contract, operation) or {}
    responses = op.get('responses', {})
    response = responses.get(str(status)) or responses.get(status) or responses.get('default')
    if response is None:
        return None
    content = (spec_mod.resolve(contract, response).get('content') or {}).get('application/json')
    return (content or {}).get('schema')


def deviations(contract: Dict[str, Any], schema: Dict[str, Any], value: Any) -> List[Dict[str, str]]:
    """Where a real response breaks its schema, in a stable, value-free form.

    List indices become ``*`` so one deviation shows up once however many items
    share it. Instance values are left out on purpose: the result must not change
    when only the data changes.
    """
    found = set()
    for error in _validator(contract, schema, write=False).iter_errors(value):
        at = '/'.join('*' if isinstance(p, int) else str(p) for p in error.absolute_path) or '<value>'
        expected = error.validator_value
        if isinstance(expected, (dict, list)):
            expected = type(expected).__name__
        found.add((at, str(error.validator), str(expected)))
    return [{'at': at, 'rule': rule, 'expected': expected} for at, rule, expected in sorted(found)]
