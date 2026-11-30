"""Work with the Hive OpenAPI 3.0 spec: match requests, trim to used operations."""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Iterator, List, Optional, Set, Tuple

import yaml

HTTP_METHODS = ('get', 'put', 'post', 'delete', 'options', 'head', 'patch', 'trace')
_PARAM_RE = re.compile(r'\{[^/{}]+\}')


@dataclass(frozen=True, order=True)
class Operation:
    """One OpenAPI operation: an HTTP method on a path template."""

    path: str
    method: str  # upper case

    def __str__(self) -> str:
        return f'{self.method} {self.path}'

    @classmethod
    def parse(cls, text: str) -> 'Operation':
        method, path = text.split(' ', 1)
        return cls(path=path, method=method.upper())


def load(text: str) -> Dict[str, Any]:
    spec = yaml.safe_load(text)
    if not isinstance(spec, dict) or not str(spec.get('openapi', '')).startswith('3.'):
        raise ValueError('not an OpenAPI 3 document')
    return spec


def dump(spec: Dict[str, Any], header: str = '') -> str:
    body = yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=100)
    return header + body


def operations(spec: Dict[str, Any]) -> List[Operation]:
    return [Operation(path, method.upper())
            for path, item in spec.get('paths', {}).items()
            for method in item if method in HTTP_METHODS]


def _template_regex(template: str) -> re.Pattern:
    parts = _PARAM_RE.split(template)
    names = _PARAM_RE.findall(template)
    pattern = ''
    for i, literal in enumerate(parts):
        pattern += re.escape(literal)
        if i < len(names):
            pattern += f'(?P<{_group_name(names[i])}>[^/]+)'
    return re.compile(pattern + r'\Z')


def _group_name(placeholder: str) -> str:
    return 'p_' + re.sub(r'\W', '_', placeholder[1:-1])


def match_path(spec: Dict[str, Any], path: str) -> Optional[Tuple[str, Dict[str, str]]]:
    """Return the path template that matches ``path`` and its path parameters.

    A literal match wins; among templates the one with the most literal
    characters wins (``/project/filter/`` beats ``/project/{projectId}``).
    Trailing slashes are significant, as they are for the Hive server.
    """
    paths = spec.get('paths', {})
    if path in paths:
        return path, {}
    best: Optional[Tuple[int, str, Dict[str, str]]] = None
    for template in paths:
        if '{' not in template:
            continue
        found = _template_regex(template).match(path)
        if not found:
            continue
        literal_len = len(_PARAM_RE.sub('', template))
        if best is None or literal_len > best[0]:
            names = [n[1:-1] for n in _PARAM_RE.findall(template)]
            values = {name: found.group(_group_name('{' + name + '}')) for name in names}
            best = (literal_len, template, values)
    return (best[1], best[2]) if best else None


def get_operation(spec: Dict[str, Any], operation: Operation) -> Optional[Dict[str, Any]]:
    item = spec.get('paths', {}).get(operation.path)
    if not item:
        return None
    return item.get(operation.method.lower())


def resolve(spec: Dict[str, Any], node: Any) -> Any:
    """Follow local ``$ref`` pointers until a non-reference node is reached."""
    seen: Set[str] = set()
    while isinstance(node, dict) and '$ref' in node:
        ref = node['$ref']
        if not ref.startswith('#/') or ref in seen:
            raise ValueError(f'unsupported or circular $ref: {ref}')
        seen.add(ref)
        node = spec
        for part in ref[2:].split('/'):
            node = node[part.replace('~1', '/').replace('~0', '~')]
    return node


def parameters(spec: Dict[str, Any], operation: Operation) -> List[Dict[str, Any]]:
    """Path-level and operation-level parameters (operation-level override)."""
    item = spec['paths'][operation.path]
    merged: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for raw in list(item.get('parameters', [])) + list(item[operation.method.lower()].get('parameters', [])):
        param = resolve(spec, raw)
        merged[(param['in'], param['name'])] = param
    return list(merged.values())


def _refs(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        ref = node.get('$ref')
        if isinstance(ref, str):
            yield ref
        for value in node.values():
            yield from _refs(value)
    elif isinstance(node, list):
        for value in node:
            yield from _refs(value)


def trim(spec: Dict[str, Any], keep: Iterable[Operation]) -> Dict[str, Any]:
    """Return a copy of ``spec`` with only ``keep`` operations and what they reference.

    Raises ``KeyError`` listing operations that the spec does not have.
    """
    keep = sorted(set(keep))
    missing = [op for op in keep if get_operation(spec, op) is None]
    if missing:
        raise KeyError('operations not in the spec: ' + ', '.join(map(str, missing)))

    wanted: Dict[str, Set[str]] = {}
    for op in keep:
        wanted.setdefault(op.path, set()).add(op.method.lower())

    paths: Dict[str, Any] = {}
    for path, item in spec['paths'].items():  # keep the spec's order
        if path not in wanted:
            continue
        paths[path] = {key: copy.deepcopy(value) for key, value in item.items()
                       if key not in HTTP_METHODS or key in wanted[path]}

    # Transitive closure of components referenced from the kept paths.
    needed: Set[Tuple[str, str]] = set()
    queue = list(_refs(paths))
    while queue:
        ref = queue.pop()
        parts = ref[2:].split('/')
        if len(parts) != 3 or parts[0] != 'components':
            raise ValueError(f'unsupported $ref: {ref}')
        key = (parts[1], parts[2])
        if key in needed:
            continue
        needed.add(key)
        queue.extend(_refs(spec['components'][parts[1]][parts[2]]))

    components: Dict[str, Dict[str, Any]] = {}
    for kind, entries in spec.get('components', {}).items():
        kept = {name: copy.deepcopy(value) for name, value in entries.items() if (kind, name) in needed}
        if kept:
            components[kind] = kept

    used_tags = {tag for item in paths.values() for method, op in item.items()
                 if method in HTTP_METHODS for tag in op.get('tags', [])}
    trimmed: Dict[str, Any] = {}
    for key, value in spec.items():
        if key == 'paths':
            trimmed['paths'] = paths
        elif key == 'components':
            if components:
                trimmed['components'] = components
        elif key == 'tags':
            tags = [tag for tag in value if tag.get('name') in used_tags]
            if tags:
                trimmed['tags'] = tags
        else:
            trimmed[key] = copy.deepcopy(value)
    return trimmed
