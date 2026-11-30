"""URL-based sections of the coverage report (hivecontract/sections.py)."""

import pytest

from hivecontract.sections import SECTIONS, UnknownPath, section_of


@pytest.mark.parametrize('path, section', [
    ('/session', 'Session & login'),
    ('/project/filter/', 'Projects'),
    ('/project/{projectId}', 'Projects'),
    ('/project/{projectId}/archive', 'Projects'),
    ('/project/templates/{projectTemplateID}/', 'Project templates & schemas'),
    ('/project/{projectId}/graph/issue_list', 'Issues'),
    ('/project/{projectId}/graph/issues/{issueId}', 'Issues'),
    ('/issues/export/csv/meta/', 'Issues'),
    ('/project/{projectId}/graph/file/{fileId}', 'Files'),
    ('/files/{fileId}/', 'Files'),
    ('/project/{projectId}/graph/nodes/{nodeId}', 'Graph (hosts, services, apps)'),
    ('/project/{projectId}/graph', 'Graph (hosts, services, apps)'),
    ('/project/{projectId}/description', 'Wiki & description'),
    ('/settings/issues/statuses/', 'Issue settings & templates'),
    ('/project/{projectId}/settings/issues/statuses/', 'Issue settings & templates'),
    ('/settings/components/{componentSettingsId}/values/', 'Components'),
    ('/settings/checklist/statuses/', 'Checklists'),
    ('/user/{userId}/projects/', 'Users & groups'),
    ('/service/ldap/test/', 'Server & administration'),
])
def test_known_paths(path, section):
    assert section_of(path) == section


@pytest.mark.parametrize('path', [
    '/project/new-thing', '/project/{projectId}/brand-new/', '/project/{projectId}/graph/new', '/unheard-of',
    '/issues_something_else',
])
def test_unknown_paths_raise_instead_of_landing_somewhere(path):
    with pytest.raises(UnknownPath):
        section_of(path)


def test_section_names_are_unique():
    assert len(SECTIONS) == len(set(SECTIONS))
