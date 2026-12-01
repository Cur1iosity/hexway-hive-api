"""Server URL parsing and the update_project payload, for both clients."""

import datetime
import json

import pytest

from hexway_hive_api import AsyncRestClient, Project, RestClient
from hexway_hive_api.clients import _shared
from hexway_hive_api.rest import exceptions
from hivecontract import recorder

CLIENTS = [RestClient, AsyncRestClient]


@pytest.mark.parametrize('client', CLIENTS, ids=lambda c: c.__name__)
@pytest.mark.parametrize('server, port, expected', [
    # unchanged behavior
    ('https://hive.local', None, 'https://hive.local:443/api'),
    ('http://hive.local', None, 'http://hive.local:80/api'),
    ('https://hive.local/', None, 'https://hive.local:443/api'),
    ('https://hive.local', 8443, 'https://hive.local:8443/api'),
    # used to produce 'http:////host:port/api' or raise ValueError
    ('http://localhost:8080', None, 'http://localhost:8080/api'),
    ('http://localhost:8080/', None, 'http://localhost:8080/api'),
    ('https://10.0.0.1:8443', None, 'https://10.0.0.1:8443/api'),
    ('https://hive.local:8443', 9999, 'https://hive.local:8443/api'),  # the URL's port wins
    ('http://[::1]:8080', None, 'http://[::1]:8080/api'),
    ('https://example.com/hive/', None, 'https://example.com:443/hive/api'),
    ('HTTPS://Hive.Local', None, 'https://hive.local:443/api'),
])
def test_make_api_url_from(client, server, port, expected):
    assert client.make_api_url_from(server, port) == expected


@pytest.mark.parametrize('client', CLIENTS, ids=lambda c: c.__name__)
@pytest.mark.parametrize('server', ['hive.local', 'hive.local:8080', '://hive.local', 'ftp://hive.local',
                                    'http://', 'http://hive.local:notaport'])
def test_make_api_url_from_rejects_bad_urls(client, server):
    with pytest.raises(exceptions.IncorrectServerUrl):
        client.make_api_url_from(server)


def _project(get_project):
    return dict(get_project, data={'scope': 'old', 'keep': 'me'})


@pytest.mark.parametrize('fields', [{'name': 'Renamed'}, {'projectName': 'Renamed'}])
def test_update_form_renames_with_field_or_hive_name(get_project, fields):
    form = _shared.project_update_form(_project(get_project), 'p-1', fields)
    assert form['projectName'] == 'Renamed'


def test_update_form_maps_every_model_field(get_project):
    form = _shared.project_update_form(_project(get_project), 'p-1', {
        'description': 'D', 'start_date': '2026-01-01T00:00:00.000000Z',
        'end_date': '2026-02-01T00:00:00.000000Z', 'group_id': 'g-2'})
    assert form['projectDescription'] == 'D'
    assert form['projectStartDate'] == '2026-01-01T00:00:00.000000Z'
    assert form['projectEndDate'] == '2026-02-01T00:00:00.000000Z'
    assert form['projectGroupId'] == 'g-2'


def test_update_form_keeps_unchanged_fields(get_project):
    form = _shared.project_update_form(_project(get_project), 'p-1', {'name': 'Renamed'})
    assert form['projectGroupId'] == get_project['group']['id']
    assert form['projectStartDate'] == get_project['projectStartDate']


def test_update_form_merges_data_and_does_not_touch_arguments(get_project):
    project = _project(get_project)
    fields = {'data': {'scope': 'new'}}
    before = (json.dumps(project, sort_keys=True), json.dumps(fields, sort_keys=True))
    form = _shared.project_update_form(project, 'p-1', fields)
    assert json.loads(form['data']) == {'scope': 'new', 'keep': 'me'}
    assert (json.dumps(project, sort_keys=True), json.dumps(fields, sort_keys=True)) == before


def test_update_form_handles_project_without_data(get_project):
    form = _shared.project_update_form(dict(get_project, data=None), 'p-1', {'data': {'a': 1}})
    assert json.loads(form['data']) == {'a': 1}


def test_update_form_unwraps_single_value_fields(get_project):
    """Hive reads TEXT_SUGGESTED as ['x'] but rejects ['x'] on write (Hive 2026.11.1)."""
    schema = {'additionalFieldsSettings': [
        {'name': 'environment', 'type': 'TEXT_SUGGESTED', 'isList': False},
        {'name': 'tags', 'type': 'TEXT_SUGGESTED', 'isList': True},
    ]}
    project = dict(get_project, projectSchema=schema,
                   data={'environment': ['production'], 'tags': ['a'], 'budget': 1})
    form = _shared.project_update_form(project, 'p-1', {'data': {'budget': 2}})
    assert json.loads(form['data']) == {'environment': 'production', 'tags': ['a'], 'budget': 2}


def test_update_form_without_schema_keeps_lists(get_project):
    project = dict(get_project, projectSchema=None, data={'environment': ['production']})
    form = _shared.project_update_form(project, 'p-1', {})
    assert json.loads(form['data']) == {'environment': ['production']}


def test_project_model_explicit_group_id_wins(get_project):
    assert Project(**dict(get_project, id='p-1', projectGroupId='g-2')).group_id == 'g-2'
    assert Project(**dict(get_project, id='p-1')).group_id == get_project['group']['id']


def test_project_model_without_group():
    project = Project(id='p-1', projectGroupId='g-1', projectName='n',
                      projectStartDate='s', projectEndDate='e')
    assert project.group_id == 'g-1'


@pytest.mark.parametrize('client', ['sync', 'async'])
def test_update_project_sends_the_new_name(client):
    """The README example: update_project(fields={'name': ...}) renames the project."""
    put = [r for r in recorder.record_all()
           if r.client == client and r.call == 'update_project' and r.method == 'PUT']
    assert len(put) == 1
    assert put[0].form['projectName'] == 'Renamed project'
    assert json.loads(put[0].form['data']) == {'scope': 'new', 'keep': 'me'}


def _model_form(project, project_id, fields):
    """What update_project sent in 0.3.1, when the form went through the Project model."""
    aliases = {name: field.alias for name, field in Project.model_fields.items() if field.alias}
    changes = {aliases.get(key, key): value for key, value in fields.items()}
    data = dict(project.get('data') or {})
    data.update(changes.pop('data', None) or {})
    _shared._unwrap_single_values(data, project.get('projectSchema'))
    merged = {key: value for key, value in project.items() if key != 'data'}
    merged.update(changes)
    merged['data'] = data
    merged['id'] = project_id
    form = Project(**merged).model_dump()
    form['data'] = json.dumps(form['data'])
    return form


@pytest.mark.parametrize('fields', [
    {}, {'name': 'N'}, {'projectName': 'N', 'data': {'scope': 'x'}}, {'description': None},
    {'group_id': 'g-9'}, {'projectGroupId': 'g-9', 'start_date': '2026-03-01T00:00:00.000000Z'},
    {'end_date': '2026-04-01T00:00:00.000000Z', 'unknown': 1, 'projectCode': 'ignored'},
])
def test_update_form_is_what_the_model_produced(get_project, fields):
    """The dict mapper sends exactly what the Project model round-trip sent."""
    project = _project(get_project)
    assert _shared.project_update_form(project, 'p-1', fields) == _model_form(project, 'p-1', fields)


def test_update_form_does_not_use_the_model(get_project, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError('the read model must not be used to build the form')

    monkeypatch.setattr(Project, '__init__', refuse)
    monkeypatch.setattr(Project, 'model_validate', refuse)
    form = _shared.project_update_form(_project(get_project), 'p-1', {'name': 'Renamed'})
    assert list(form) == ['projectName', 'projectDescription', 'projectStartDate', 'projectEndDate',
                          'projectGroupId', 'data']


def test_query_params_send_booleans_as_hive_reads_them_and_drop_none():
    params = {'confirmed': True, 'mfa': False, 'search': 'x', 'limit': 5, 'role': None}
    assert _shared.query_params(params) == {'confirmed': 'true', 'mfa': 'false', 'search': 'x', 'limit': 5}
    assert params['confirmed'] is True  # the caller's dict is not changed


def test_create_form_maps_model_names_and_encodes_data():
    fields = {'name': 'P', 'group_id': 'g', 'projectTemplateID': 't', 'data': {'a': 1}, 'start_date': None}
    assert _shared.project_create_form(fields) == {
        'projectName': 'P', 'projectGroupId': 'g', 'projectTemplateID': 't', 'data': '{"a": 1}',
        'projectStartDate': None}  # None values are skipped when the form is built
    assert fields['data'] == {'a': 1}  # the caller's dict is not changed


def test_update_form_sends_scope_slug_and_report_template_only_when_given():
    project = {'projectName': 'P', 'group': {'id': 'g'}, 'projectScope': 'old', 'projectSlug': 'p',
               'defaultReportTemplateName': 'r', 'data': {}}
    form = _shared.project_update_form(project, 'p', {'name': 'N'})
    assert not set(_shared.PROJECT_OPTIONAL_FORM_FIELDS) & set(form)  # Hive keeps them when they are not sent
    form = _shared.project_update_form(project, 'p', {'projectScope': 'new'})
    assert form['projectScope'] == 'new' and 'projectSlug' not in form


def test_issue_schema_update_body_replaces_given_keys_and_drops_read_only_ones():
    schema = {'id': 's', 'userId': 'u', 'timestamp': 't', 'structures': [], 'isDefault': False, 'name': 'Old',
              'description': 'd', 'order': ['a'], 'predefinedFieldsSettings': [], 'additionalFieldsSettings': [{'name': 'a'}]}
    body = _shared.issue_schema_update_body(schema, {'name': 'New', 'unknown': 1})
    assert body == {'name': 'New', 'description': 'd', 'order': ['a'], 'predefinedFieldsSettings': [],
                    'additionalFieldsSettings': [{'name': 'a'}]}
    assert schema['name'] == 'Old'  # the schema read from Hive is not changed


def test_issue_template_update_body_keeps_the_rest_and_sends_no_null():
    template = {'id': 't', 'packId': 'p', 'pack': {'name': 'default'}, 'edited': False, 'name': 'Old',
                'templateFields': {'name': 'XSS'}, 'templateSchema': {}, 'keyWords': None}
    assert _shared.issue_template_update_body(template, {'name': 'New', 'unknown': 1}) == {
        'name': 'New', 'templateFields': {'name': 'XSS'}, 'templateSchema': {}}
    assert _shared.issue_template_update_body(template, {'keyWords': 'xss'})['keyWords'] == 'xss'
    assert 'keyWords' not in _shared.issue_template_update_body(dict(template, keyWords='a'), {'keyWords': None})
    assert template['name'] == 'Old'  # the template read from Hive is not changed


@pytest.mark.parametrize('value, sent', [
    ('2026-05-01', '2026-05-01T00:00:00.000000Z'),
    ('2026-05-01T10:30:00Z', '2026-05-01T10:30:00Z'),  # date-times go as they are
    (datetime.date(2026, 5, 1), '2026-05-01T00:00:00.000000Z'),
    (datetime.datetime(2026, 5, 1, 10, 30), '2026-05-01T10:30:00.000000Z'),
    (datetime.datetime(2026, 5, 1, 10, 30, tzinfo=datetime.timezone(datetime.timedelta(hours=3))),
     '2026-05-01T07:30:00.000000Z'),
    (None, None),
])
def test_project_dates_are_sent_in_hive_format(value, sent):
    """POST /project answers 500 to a plain date next to a date-time (Hive 2026.11.1)."""
    assert _shared.hive_datetime(value) == sent
    form = _shared.project_create_form({'name': 'P', 'group_id': 'g', 'start_date': value,
                                        'end_date': '2026-05-31T00:00:00.000000Z'})
    assert form['projectStartDate'] == sent and form['projectEndDate'] == '2026-05-31T00:00:00.000000Z'
    project = {'projectName': 'P', 'group': {'id': 'g'}, 'projectEndDate': '2026-05-31T00:00:00.000000Z', 'data': {}}
    assert _shared.project_update_form(project, 'p', {'start_date': value})['projectStartDate'] == sent
