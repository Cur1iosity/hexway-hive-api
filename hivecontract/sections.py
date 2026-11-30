"""Group Hive API operations into sections by their URL path (for the coverage report).

Hexway's OpenAPI tags are not consistent (e.g. ``GET /files/{fileId}/`` and
``GET /issues/export/csv/meta/`` are tagged ``project``, ``/settings/...`` is split
between ``component``, ``checklist`` and ``issue``), so the report does not use them.
Each path is matched against the rules below, first match wins. A path that matches
no rule raises :class:`UnknownPath`: a new Hive version with new URLs must get a rule
here instead of silently landing in a wrong section.
"""

from __future__ import annotations

import re
from typing import List, Pattern, Tuple

P = r'\{[^/}]+\}'  # any path parameter: {projectId}, {issueId}, ...
PROJECT = rf'/project/{P}'
GRAPH = rf'/project/{P}/graph'

# Operations that are not counted: HEAD only duplicates a GET.
COUNTED_METHODS = ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')

_RULES: List[Tuple[str, List[str]]] = [
    ('Session & login', [r'/session', r'/oidc']),
    ('Project templates & schemas', [r'/project/templates', r'/project/schema']),
    ('Issue settings & templates', [r'/settings/issues', rf'{PROJECT}/settings/issues', r'/templates/issues',
                                    r'/customization/issues', r'/info/issues']),
    ('Issues', [rf'{GRAPH}/issues', rf'{GRAPH}/issue_list', rf'{GRAPH}/issues_id_list', rf'{GRAPH}/issues_uuid_list',
                rf'{GRAPH}/assets', rf'{PROJECT}/issues', rf'{PROJECT}/issues_filter', r'/issues', r'/issues_list',
                r'/issues_filter', r'/issues_schema', r'/moving/issues', r'/ai']),
    ('Files', [rf'{GRAPH}/file', rf'{GRAPH}/file_node', rf'{PROJECT}/attachment', r'/files']),
    ('Checklists', [rf'{GRAPH}/checklist', rf'{PROJECT}/checklist', rf'{PROJECT}/checklists', r'/settings/checklist',
                    r'/templates/checklists']),
    ('Snapshots', [rf'{GRAPH}/snapshots']),
    ('Wiki & description', [rf'{PROJECT}/description', rf'{PROJECT}/wiki_pages']),
    ('Graph (hosts, services, apps)', [rf'{GRAPH}/nodes', rf'{GRAPH}/relationships', rf'{GRAPH}/apps',
                                       rf'{GRAPH}/custom', rf'{GRAPH}/search', rf'{GRAPH}/tag', rf'{GRAPH}/api',
                                       rf'{GRAPH}/paginated', GRAPH + '$']),
    ('Components', [r'/settings/components', rf'{PROJECT}/components']),
    ('Reports', [r'/templates/report']),
    ('Projects', [r'/project$', r'/project/filter', r'/project/editable', r'/project/data', r'/project/inner_field',
                  r'/project/update', r'/project/suggested', PROJECT + '$', rf'{PROJECT}/archive', rf'{PROJECT}/users',
                  rf'{PROJECT}/connections', rf'{PROJECT}/status-mapping', rf'{PROJECT}/feed',
                  rf'{PROJECT}/dashboard', rf'{PROJECT}/tasks']),
    ('Users & groups', [r'/user', r'/users', r'/groups', r'/notifications']),
    ('Saved filters', [r'/filters']),
    ('Integrations', [r'/application_connects', r'/convey']),
    ('Server & administration', [r'/service', r'/settings/system', r'/license', r'/ping', r'/health', r'/cvss',
                                 r'/transport-protocols']),
]

# A rule matches the prefix itself and anything below it (segment boundary), with or
# without a trailing slash: '/project/templates' matches '/project/templates/{id}/'.
# A rule ending in '$' matches only that path (so unknown sub-paths still raise).
def _compile(prefix: str) -> Pattern[str]:
    if prefix.endswith('$'):
        return re.compile(rf'^{prefix[:-1]}/?$')
    return re.compile(rf'^{prefix}(?:/.*)?/?$')


_COMPILED: List[Tuple[str, Pattern[str]]] = [
    (section, _compile(prefix)) for section, prefixes in _RULES for prefix in prefixes
]

SECTIONS: List[str] = [section for section, _ in _RULES]


class UnknownPath(ValueError):
    """No rule matches the path."""


def section_of(path: str) -> str:
    for section, pattern in _COMPILED:
        if pattern.match(path):
            return section
    raise UnknownPath(f'{path}: no section rule in hivecontract/sections.py; add one')
