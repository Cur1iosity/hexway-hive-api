"""Make recorded Hive traffic reproducible: same seed data -> byte-identical fixtures.

* UUIDs (anywhere in strings: bodies, URL paths, JSON inside form fields) become
  ``00000000-0000-4000-8000-<n>`` in order of first appearance.
* integer graph ids (keys ending in ``id`` or ``idList``, decimal strings under ``id``,
  ``nodeId`` and ``relatedNode``, integer URL path segments and the id in "No node found
  with <id> id") become 1001, 1002, ... A recycled graph id paired with a new UUID gets a
  new number.
* graph relationship endpoints use the node ID mapping; relationship IDs have
  their own numbering because Hive can reuse the same integer for a node and an edge.
  A node's flattened relationship (``havedesc._id``, ``haveuri._id``) is numbered per key
  for the same reason, and so is the ``id`` of a saved request of an application URI
  (a decimal string): Hive hands that graph id to the next new node once the request
  is deleted.
* graph snapshot data uses normalized node IDs in its map keys and stable
  placeholders for storage checksums and subtree hashes; the ``filesize`` of a snapshot is 0.0,
  because the size of its file follows the graph IDs of the stand (the file holds the ID of
  every IP twice).
* timestamps become 2026-01-01T00:00:00 with the original precision and zone kept,
  except values the seed itself set (``keep``), such as project start/end dates.
* a date without time that is the recording day (the dashboard's ``date``, the day in
  the name of an exported file) becomes 2026-01-01.
* values of secret-looking keys (token, secret, password, csrf) are redacted.
* lists Hive keeps as sets (``UNORDERED_LISTS``: a user's ``permissions``, a project's
  ``projectUsers``) are sorted, strings by value and dicts by content: their order
  changes when Hive restarts, and ``update_project_user`` answers in a different order
  from one recording to the next.

The traversal order is deterministic (dict keys sorted), so the numbering does not
depend on the ids Hive happened to assign.
"""

from __future__ import annotations

import io
import json
import re
from datetime import date
from typing import Any, Dict, Iterable, Set
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

UUID_RE = re.compile(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
DATETIME_RE = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?P<frac>\.\d+)?(?P<tz>Z|[+-]\d{2}:?\d{2})?')
SECRET_KEY_RE = re.compile(r'token|secret|password|csrf', re.IGNORECASE)
UNORDERED_LISTS = frozenset({'permissions', 'projectUsers'})  # lists Hive keeps as sets
INT_PATH_SEGMENT_RE = re.compile(r'(?<=/)\d+(?=/|$)')
# A graph id in Hive's error text: "NotFoundError, No node found with 4001 id ".
NODE_ID_IN_TEXT_RE = re.compile(r'(?<=No node found with )\d+(?= id)')
# A node's flattened relationship (`havedesc._id`, `haveuri._id`): Hive numbers it outside the
# graph, and the same integer is also a node id, so it gets a numbering of its own.
RELATION_ID_KEY_RE = re.compile(r'[a-z]+\._id')
TASK_FILE_TIMESTAMP_RE = re.compile(r'(?<=_values-)\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}(?=\.zip$)')
EXPORT_DAY_RE = re.compile(r'(?<=_)\d{4}-\d{2}-\d{2}(?=_)')  # "<project>_2026-12-28_issues.zip"


def _unordered_key(item: Any) -> str:
    return item if isinstance(item, str) else json.dumps(item, sort_keys=True, ensure_ascii=False)


class Normalizer:
    def __init__(self, keep: Iterable[str] = ()) -> None:
        self.uuids: Dict[str, str] = {}
        self.ints: Dict[int, int] = {}
        self._next_int = 1001
        self._node_ids: Dict[tuple[int, str], int] = {}
        self._node_uuids: Dict[int, str] = {}
        self._relationship_ids: Dict[int, int] = {}
        self._relation_ids: Dict[str, Dict[int, int]] = {}
        self._request_ids: Dict[int, int] = {}
        self._snapshot_digests: Dict[str, int] = {}
        self.keep: Set[str] = set(keep)
        self.today = date.today().isoformat()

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

    def new_int_id(self, value: int) -> int:
        """Assign an ID to a newly created record even if Hive recycled its integer."""
        self.ints.pop(value, None)
        return self.int_id(value)

    def node_id(self, value: int, uuid: str) -> int:
        uuid = uuid.lower()
        key = (value, uuid)
        if key not in self._node_ids:
            if self._node_uuids.get(value, uuid) != uuid:
                self.ints.pop(value)
            self._node_ids[key] = self.int_id(value)
            self._node_uuids[value] = uuid
        return self._node_ids[key]

    def request_id(self, value: str) -> str:
        """Number the ``id`` of a saved request of an application URI apart from the graph ids."""
        number = self._request_ids.get(int(value))
        if number is None:
            number = self._request_ids[int(value)] = self._next_int
            self._next_int += 1
        return str(number)

    # -- strings ---------------------------------------------------------------
    def string(self, value: str) -> str:
        if value in self.keep:
            return value
        if value == self.today:
            return '2026-01-01'
        match = DATETIME_RE.fullmatch(value)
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
            if key == 'relationships':
                # The neighbors response uses `start` and `end` for integer node references.
                id_keys = {'id': 'relationshipId', 'start': 'nodeId', 'end': 'nodeId'}
                return {k: self.value(items[k], id_keys.get(k, k)) for k in sorted(items)}
            uuid = items.get('uuid')
            if isinstance(uuid, str) and UUID_RE.fullmatch(uuid):
                return {k: self.node_id(items[k], uuid) if k in ('id', '_id') and type(items[k]) is int
                        else self.value(items[k], k) for k in sorted(items)}
            return {k: self.value(items[k], k) for k in sorted(items)}
        if isinstance(value, list):
            items = [self.value(item, key) for item in value]
            if key in UNORDERED_LISTS and all(isinstance(item, (str, dict)) for item in items):
                return sorted(items, key=_unordered_key)
            return items
        if isinstance(value, bool) or value is None:
            return value
        if key and SECRET_KEY_RE.search(key) and isinstance(value, str) and value:
            return '<redacted>'
        if isinstance(value, int) and key == 'relationshipId':
            return self._relationship_ids.setdefault(value, 1001 + len(self._relationship_ids))
        if isinstance(value, int) and RELATION_ID_KEY_RE.fullmatch(key):
            ids = self._relation_ids.setdefault(key, {})
            return ids.setdefault(value, 1001 + len(ids))
        if isinstance(value, int) and (key.lower().endswith(('id', 'idlist')) or key == 'checklists'):
            return self.int_id(value)
        if isinstance(value, str):
            # `id` comes as a decimal string for a saved request of an application URI.
            if key == 'id' and value.isdecimal():
                return self.request_id(value)
            if key in ('nodeId', 'relatedNode') and value.isdecimal():
                return str(self.int_id(int(value)))
            if key == 'filename':
                value = EXPORT_DAY_RE.sub('2026-01-01', TASK_FILE_TIMESTAMP_RE.sub('2026-01-01-00-00-00', value))
            return self.string(value)
        return value

    def graph_snapshot(self, value: Any) -> Any:
        """Normalize snapshot-specific keys and opaque digests before normalizing the ordinary fields."""
        if isinstance(value, list):
            return [self.graph_snapshot(item) for item in value]
        if not isinstance(value, dict):
            return value
        items = {}
        for key, item in sorted(value.items()):
            if key in ('hash', 'checksum') and isinstance(item, str) and item:
                algorithm, separator, digest = item.rpartition(':')
                number = self._snapshot_digests.setdefault(item, len(self._snapshot_digests) + 1)
                items[key] = f'{algorithm}{separator}{number:0{len(digest)}x}'
                continue
            if key == 'filesize' and isinstance(item, (int, float)):
                items[key] = 0.0
                continue
            node_id = item.get('id') if isinstance(item, dict) else None
            if type(node_id) is int and key.endswith(f'_{node_id}'):
                key = f'{key.rsplit("_", 1)[0]}_{self.int_id(node_id)}'
            items[key] = self.graph_snapshot(item)
        return items

    def json_file(self, data: bytes) -> bytes:
        """Normalize a generated JSON file without changing its data model."""
        value = self.value(json.loads(data))
        return (json.dumps(value, ensure_ascii=False) + '\n').encode('utf-8')

    def zip_file(self, data: bytes) -> bytes:
        """Normalize ZIP entry names, JSON contents, order and timestamps."""
        buffer = io.BytesIO()
        with ZipFile(io.BytesIO(data)) as original, ZipFile(buffer, 'w') as archive:
            for entry in sorted(original.namelist()):
                body = original.read(entry)
                if entry.endswith('.json'):
                    body = self.json_file(body)
                normalized = ZipInfo(self.string(entry))
                normalized.create_system = 0
                archive.writestr(normalized, body, compress_type=ZIP_DEFLATED)
        return buffer.getvalue()

    def csv_file(self, data: bytes) -> bytes:
        """Normalize timestamps and UUIDs in CSV while keeping its dialect."""
        text = DATETIME_RE.sub(lambda match: self.string(match.group()), data.decode('utf-8'))
        return UUID_RE.sub(lambda match: self.uuid(match.group()), text).encode('utf-8')
