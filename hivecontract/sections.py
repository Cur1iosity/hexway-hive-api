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
from typing import Dict, List, Optional, Pattern, Tuple

P = r'\{[^/}]+\}'  # any path parameter: {projectId}, {issueId}, ...
PROJECT = rf'/project/{P}'
GRAPH = rf'/project/{P}/graph'

# Operations that are not counted: HEAD only duplicates a GET.
COUNTED_METHODS = ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')

_AUTOCOMPLETE = 'web UI helper: values for input autocomplete'
_UI_LAYOUT = "web UI helper: the user's field order in the UI"
_HIVE_TO_HIVE = 'internal: Hive-to-Hive sync (Hawser)'
# Operations a library user has no use for, with the reason: helpers of Hive's own
# web UI, duplicates of a wrapped operation, browser-only and internal endpoints,
# deprecated ones. Not counted either. `coverage` fails if the library calls one,
# tests/test_coverage_report.py if one leaves the spec, tests/test_methods_doc.py if
# docs/methods.md does not list it (with what to use instead).
NOT_COUNTED: Dict[str, str] = {
    'POST /project/data/{fieldName}/filter/': _AUTOCOMPLETE,
    'POST /project/inner_field/{fieldName}/filter/': _AUTOCOMPLETE,
    'GET /project/suggested/hints/': _AUTOCOMPLETE,
    'GET /issues_filter/{technicalFieldName}/allowed_values/': _AUTOCOMPLETE,
    'GET /project/{projectId}/graph/search/quick': _AUTOCOMPLETE,
    'GET /project/schema/user/settings/': _UI_LAYOUT,
    'PUT /project/schema/user/settings/': _UI_LAYOUT,
    'GET /user/settings/project/': _UI_LAYOUT,
    'PUT /user/settings/project/': _UI_LAYOUT,
    'POST /ai/help/': "web UI helper: the editor's AI text assistant (ChatGPT)",
    'GET /oidc/{provider}/redirect/':'browser-only: OIDC login redirect',
    'GET /oidc/{provider}/callback/': 'browser-only: OIDC login redirect',
    'POST /convey/message/': 'internal: Hive-to-Hive transport ("internal use only")',
    'POST /convey/report/': 'internal: Hive-to-Hive transport ("internal use only")',
    'POST /project/{projectId}/connections': _HIVE_TO_HIVE,
    'DELETE /project/{projectId}/connections': _HIVE_TO_HIVE,
    'GET /project/{projectId}/connections/status/': _HIVE_TO_HIVE,
    'GET /service/hawser_statuses/{hawserID}/': _HIVE_TO_HIVE,
    'GET /project/{projectId}/status-mapping/': _HIVE_TO_HIVE,
    'POST /project/{projectId}/status-mapping/': _HIVE_TO_HIVE,
    'PATCH /project/{projectId}/status-mapping/': _HIVE_TO_HIVE,
    'DELETE /project/{projectId}/status-mapping/': _HIVE_TO_HIVE,
    'POST /project/{projectId}/graph/issues/{issueId}/send': _HIVE_TO_HIVE,
    'POST /project/{projectId}/graph/checklist/send': _HIVE_TO_HIVE,
    'GET /project/{projectId}/graph/issues/{issueId}/messages': _HIVE_TO_HIVE,
    'POST /project/{projectId}/graph/issues/{issueId}/messages': _HIVE_TO_HIVE,
    'DELETE /project/{projectId}/graph/issues/{issueId}/messages/{messageId}/': _HIVE_TO_HIVE,
    'GET /application_connects/': _HIVE_TO_HIVE,
    'POST /application_connects/': _HIVE_TO_HIVE,
    'PATCH /application_connects/{applicationConnectID}/': _HIVE_TO_HIVE,
    'DELETE /application_connects/{applicationConnectID}/': _HIVE_TO_HIVE,
    'GET /application_connects/{applicationConnectID}/projects/': _HIVE_TO_HIVE,
    'POST /application_connects/{applicationConnectID}/projects/': _HIVE_TO_HIVE,
    'GET /application_connects/{applicationConnectID}/resources/groups/': _HIVE_TO_HIVE,
    'GET /application_connects/{applicationConnectID}/resources/statuses/': _HIVE_TO_HIVE,
    'GET /application_connects/{applicationConnectID}/resources/users/': _HIVE_TO_HIVE,
    'GET /session': 'duplicate: the same answer as GET /user/me/ (get_me)',
    'GET /groups/list/': 'duplicate: the groups of GET /groups/ (get_groups) as a flat list',
    'GET /groups/editable/': 'duplicate: the groups of GET /groups/ (get_groups) the user may edit',
    'GET /project/schema/accessible/fields/': 'duplicate: the fields of GET /project/schema/fields/ '
                                              '(get_project_fields)',
    'GET /project/editable/': 'duplicate: the projects of POST /project/filter/ (get_projects) the user may edit',
    'GET /project/{projectId}/graph/issues/sources/': 'duplicate: issueSourceType of the issues of get_issues, counted',
    'GET /project/{projectId}/issues_filter': "web UI helper: values for the project's issue filter",
    'GET /issues_filter/': 'web UI helper: fields for the filter of all issues (get_issue_fields plus project)',
    'GET /issues_schema/': 'web UI helper: all issue schemas merged into one for the list of all issues',
    'GET /info/issues/score_methods': 'web UI helper: a fixed list of score methods (SIMPLE, CVSS)',
    'GET /info/issues/scores': 'web UI helper: fixed names of scores 1-3 (low, medium, high)',
    'GET /project/{projectId}/graph/apps/{appUuid}/uris/filters/':
        "web UI helper: values for the filters of the application's URI table",
    'GET /project/{projectId}/graph/apps/{appUuid}/category/{categoryUuid}/uris/filters/':
        'web UI helper: the values of GET .../uris/filters/; the category is ignored',
    'GET /project/{projectId}/graph/apps/{appUuid}/uris/info/':
        'duplicate: the totalCount of POST .../uris/flat/ (get_graph_app_uris)',
    'POST /project/{projectId}/graph/apps/{appUuid}/uri/linked-checklists/':
        'duplicate: GET .../uri/{uriUuid}/checklists/ (get_graph_app_uri_checklists) of several URIs in one list',
    'POST /project/{projectId}/graph/apps/{appUuid}/uris/categories/':
        'duplicate: GET .../uris/{uriUuid}/categories/ (get_graph_app_uri_categories) of several URIs merged',
    'PATCH /project/{projectId}': 'deprecated in the spec',
    'GET /project/{projectId}/graph': 'deprecated in the spec',
    'POST /project/{projectId}/graph/search': 'deprecated in the spec',
    'PUT /user/{userId}/admin-status': 'deprecated in the spec: PATCH /user/{userId}/ (update_user) sets the role',
}


def not_counted_reason(method: str, path: str) -> Optional[str]:
    """Why an operation is left out of the coverage count, or ``None`` if it is counted."""
    if method not in COUNTED_METHODS:
        return f'{method} only duplicates a GET'
    return NOT_COUNTED.get(f'{method} {path}')


def is_counted(method: str, path: str) -> bool:
    return not_counted_reason(method, path) is None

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
