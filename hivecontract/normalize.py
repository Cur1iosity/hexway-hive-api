"""Make recorded Hive traffic reproducible: same seed data -> byte-identical fixtures.

* UUIDs (anywhere in strings: bodies, URL paths, JSON inside form fields) become
  ``00000000-0000-4000-8000-<n>`` in order of first appearance.
* integer graph ids (keys ending in ``id`` or ``idList``, integer URL path segments and
  the id in "No node found with <id> id") become 1001, 1002, ... A recycled graph
  id paired with a new UUID gets a new number.
* timestamps become 2026-01-01T00:00:00 with the original precision and zone kept,
  except values the seed itself set (``keep``), such as project start/end dates.
* values of secret-looking keys (token, secret, password, csrf) are redacted.
* lists Hive keeps as sets (``UNORDERED_LISTS``, e.g. a user's ``permissions``) are
  sorted: their order changes when Hive restarts.

The traversal order is deterministic (dict keys sorted), so the numbering does not
depend on the ids Hive happened to assign.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, Set

UUID_RE = re.compile(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
DATETIME_RE = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?P<frac>\.\d+)?(?P<tz>Z|[+-]\d{2}:?\d{2})?$')
SECRET_KEY_RE = re.compile(r'token|secret|password|csrf', re.IGNORECASE)
UNORDERED_LISTS = frozenset({'permissions'})  # string lists in no stable order
INT_PATH_SEGMENT_RE = re.compile(r'(?<=/)\d+(?=/|$)')
# A graph id in Hive's error text: "NotFoundError, No node found with 4001 id ".
NODE_ID_IN_TEXT_RE = re.compile(r'(?<=No node found with )\d+(?= id)')


class Normalizer:
    def __init__(self, keep: Iterable[str] = ()) -> None:
        self.uuids: Dict[str, str] = {}
        self.ints: Dict[int, int] = {}
        self._next_int = 1001
        self._node_ids: Dict[tuple[int, str], int] = {}
        self._node_uuids: Dict[int, str] = {}
        self.keep: Set[str] = set(keep)

    # -- mappings --------------------------------------------------------------
    def uuid(self, value: str) -> str:
        key = value.lower()
        if key not in self.uuids:
            self.uuids[key] = f'00000000-0000-4000-8000-{len(self.uuids) + 1:012d}'
        return self.uuids[key]

    def int_id(self, value: int) -> int:
        if value not in self.ints:
            self.ints[value] = self._next_int
            self._next_int += 1
        return self.ints[value]

    def node_id(self, value: int, uuid: str) -> int:
        uuid = uuid.lower()
        key = (value, uuid)
        if key not in self._node_ids:
            if self._node_uuids.get(value, uuid) != uuid:
                self.ints.pop(value)
            self._node_ids[key] = self.int_id(value)
            self._node_uuids[value] = uuid
        return self._node_ids[key]

    # -- strings ---------------------------------------------------------------
    def string(self, value: str) -> str:
        if value in self.keep:
            return value
        match = DATETIME_RE.match(value)
        if match:
            frac = match.group('frac') or ''
            return '2026-01-01T00:00:00' + ('.' + '0' * (len(frac) - 1) if frac else '') + (match.group('tz') or '')
        if value[:1] in '[{':  # JSON inside a string (the project form's `data` field)
            try:
                inner = json.loads(value)
            except ValueError:
                pass
            else:
                return json.dumps(self.value(inner))
        value = NODE_ID_IN_TEXT_RE.sub(lambda m: str(self.int_id(int(m.group(0)))), value)
        return UUID_RE.sub(lambda m: self.uuid(m.group(0)), value)

    def path(self, value: str) -> str:
        value = UUID_RE.sub(lambda m: self.uuid(m.group(0)), value)
        return INT_PATH_SEGMENT_RE.sub(lambda m: str(self.int_id(int(m.group(0)))), value)

    # -- structures ------------------------------------------------------------
    def value(self, value: Any, key: str = '') -> Any:
        if isinstance(value, dict):
            # The project membership timeline uses already observed user UUIDs as keys.
            items = {self.uuid(k) if UUID_RE.fullmatch(k) else k: v for k, v in value.items()}
            uuid = items.get('uuid')
            if isinstance(uuid, str) and UUID_RE.fullmatch(uuid):
                return {k: self.node_id(items[k], uuid) if k in ('id', '_id') and type(items[k]) is int
                        else self.value(items[k], k) for k in sorted(items)}
            return {k: self.value(items[k], k) for k in sorted(items)}
        if isinstance(value, list):
            items = [self.value(item, key) for item in value]
            if key in UNORDERED_LISTS and all(isinstance(item, str) for item in items):
                return sorted(items)
            return items
        if isinstance(value, bool) or value is None:
            return value
        if key and SECRET_KEY_RE.search(key) and isinstance(value, str) and value:
            return '<redacted>'
        if isinstance(value, int) and (key.lower().endswith(('id', 'idlist')) or key == 'checklists'):
            return self.int_id(value)
        if isinstance(value, str):
            if key == 'nodeId' and value.isdecimal():
                return str(self.int_id(int(value)))
            return self.string(value)
        return value
