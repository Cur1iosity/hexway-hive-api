"""The test data ``python -m hivecontract seed`` creates on a local Hive.

Plain data, no logic: extend it here (new project, issue, field) and the seed and
snapshot pick it up. Everything is fictional. Every top-level object's name starts
with :data:`PREFIX`, which is how ``unseed`` finds what to delete.

Keys like ``'web'`` or ``'sqli'`` are local handles; the snapshot replaces real ids
with stable placeholders, so the fixtures don't depend on what Hive assigned.

Hive rules this data follows (found on Hive 2026.11.1):
* ``data`` can only be written to projects created from a template with a project
  schema; the schema is set by PATCHing the template after creating it.
* issue ``status`` is a status *code* from ``GET /settings/issues/statuses/``
  (draft, verified, ready, retest_required, fix_confirmed, fix_unconfirmed).
* files are attached to graph nodes (here: issues) with ``POST /graph/file_node``;
  ``get_file`` takes the uuid of that file node.
* an asset needs at least one of ip/hostname/port/protocol/path/optional.
* criticalityScore and probabilityScore are 0..4.
* TEXT_SUGGESTED values come back as one-item lists; the library unwraps them on write.
* an issue schema can be linked to a project only while the project has no issues
  (403 otherwise); the project gets a copy, later edits of the schema do not reach it.
* allowed values of an issue field need ``value`` and ``displayValue``.
* a user created by an admin (``POST /user/``) is confirmed at once; the login is the
  e-mail. A READONLY member of a group sees the group, not the projects in it.
* ``POST /groups/{id}/users/`` adds every new member as READONLY, whatever
  ``permissionType`` says (``PATCH`` changes it); the project endpoint keeps it.
  ``GET /project/{id}/users`` lists the project's own members, not its group's.
* issue ``assets`` are ignored by ``POST``/``PATCH .../graph/issues``: they are added
  with ``POST .../issues/{uuid}/assets/``.
* Hive 2026.11.1 refused (403 "Impossible delete user") to delete the only owner of a
  project that had other members (Hive 2026.12.2 deletes the user), so ``unseed``
  deletes projects first.
* the stand's edition allows 3 users (root, the analyst and one the snapshot creates);
  one more is a 500 LimitExceededError.
* blocking a user (``PATCH /users/block/``) clears ``userIsConfirmed``, the flag
  ``PUT /user/{id}/confirm`` sets; such a user cannot log in (403).
* a project gets a copy of the global issue statuses when it is created; later
  changes of the global statuses do not reach it. An issue's status must be one of
  its project's statuses (403 "Such status is not supported").
* an application is created with ``POST .../graph/apps/`` (the body ``{"name": ...}``;
  on Hive 2026.11.1 it was a node on a port of a host, ``AppInfoPost``), its URIs go
  through ``POST .../graph/apps/{id}/uris``, and a request is a node on a URI: Hive
  takes the method and the status code from the raw HTTP text.
* the stand's edition allowed three checklist items in a project: with three there and
  none elsewhere, a fourth was a 400 LimitExceededError. The snapshot cases link
  application URIs to items that exist instead of creating more.
* ``POST .../graph/relationships`` (``hostnameId`` and ``appId``) answers 500, so the
  seed application has no hostname.
* Hive 2026.12.2 validates a new OIDC configuration before the license check: 13 fields are
  required (400 naming the first missing one), then the Community Edition answers 461.
"""

import io
from zipfile import ZipFile, ZipInfo

PREFIX = 'hc-seed'
STATUS_PREFIX = 'hc_seed_'  # issue status names allow only lower-case letters, digits and _

START = '2026-01-12T00:00:00.000000Z'
END = '2026-02-27T00:00:00.000000Z'

GROUPS = {
    'red': {'name': f'{PREFIX} Red Team'},
    'blue': {'name': f'{PREFIX} Blue Team'},
    'spare': {'name': f'{PREFIX} Spare Team'},  # stays empty: the snapshot deletes it
}

# Local stand only; the password is fictional and the user is deleted by ``unseed``.
USERS = {
    'analyst': {
        'name': f'{PREFIX} Analyst',
        'email': f'{PREFIX}.analyst@example.invalid',
        'password': 'Seed-Analyst-Passw0rd!',
        'role': 'EDITOR',
        'groups': {'red': 'READONLY'},
    },
}

# Project template with a project schema: gives projects a typed `data` section.
WIKI_PAGE_NAME = 'Rules of engagement'
WIKI_PAGE_EDIT = '# Rules of engagement\n\nTesting window: weekdays, 09:00 to 17:00.'

TEMPLATE = {
    'name': f'{PREFIX} Pentest template',
    'description': 'Template with a project schema for the seed data',
    'projectSchema': {
        'fieldsOrder': ['customer', 'budget', 'inScope', 'kickoff', 'environment', 'notes'],
        'predefinedFieldsSettings': [],
        'additionalFieldsSettings': [
            {'name': 'customer', 'displayName': 'Customer', 'type': 'TEXT'},
            {'name': 'budget', 'displayName': 'Budget', 'type': 'INTEGER'},
            {'name': 'inScope', 'displayName': 'In scope', 'type': 'BOOLEAN'},
            {'name': 'kickoff', 'displayName': 'Kickoff', 'type': 'DATE'},
            {'name': 'environment', 'displayName': 'Environment', 'type': 'TEXT_SUGGESTED',
             'allowedValues': [{'value': 'production', 'displayValue': 'Production'},
                               {'value': 'staging', 'displayValue': 'Staging'}]},
            {'name': 'notes', 'displayName': 'Notes', 'type': 'TEXT_MD'},
        ],
    },
    'checklists': [
        {'name': 'Recon', 'description': 'Initial reconnaissance', 'children': [
            {'name': 'Subdomain enumeration', 'description': '', 'children': []},
            {'name': 'Port scan', 'description': '', 'children': []},
        ]},
    ],
    'wikiPages': [
        {'name': WIKI_PAGE_NAME, 'pageText': '# Rules of engagement\n\nTesting window: business hours.',
         'children': [{'name': 'Contacts', 'pageText': '## Contacts\n\nSecurity team on call.'}]},
    ],
}

# Requests of the seed application, by URI: Hive takes the method and the status code from the raw HTTP text.
APP_REQUESTS = {
    '/login': [
        {'request': 'GET /login HTTP/1.1\r\nHost: app.example.test\r\n\r\n',
         'response': 'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n<html><body>Login form</body></html>'},
    ],
}

# Application the snapshot cases create in the web project for the application
# endpoints (categories, requests, checklists, issues, export and import).
APP_NAME = 'Billing API'
APP_URIS = {'invoices': '/v1/invoices', 'invoice': '/v1/invoices/{id}', 'payments': '/v1/payments', 'docs': '/docs'}
APP_HTTP = [
    ('POST /v1/invoices HTTP/1.1\r\nHost: billing.example.test\r\nContent-Type: application/json\r\n'
     'Accept: */*\r\n\r\n{"amount": 10}',
     'HTTP/1.1 201 Created\r\nContent-Type: application/json\r\n\r\n{"id": 7}'),
    ('GET /v1/invoices/7 HTTP/1.1\r\nHost: billing.example.test\r\nAccept: */*\r\n\r\n',
     'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{"id": 7, "amount": 10}'),
]
APP_OPENAPI = (b'{"openapi": "3.0.3", "info": {"title": "Billing API", "version": "1.0"}, "paths": {'
                b'"/v1/refunds": {"get": {"responses": {"200": {"description": "List refunds"}}}, '
                b'"post": {"responses": {"201": {"description": "Created"}}}}}}')

PROJECT_TEMPLATE_DRAFT = {'name': f'{PREFIX} Draft project template', 'description': 'Initial description'}

SNAPSHOT_ADDED_IP = '192.0.2.44'
GRAPH_SNAPSHOTS = {
    'baseline': {'name': f'{PREFIX} Baseline snapshot', 'description': 'Initial inventory'},
    'retest': {'name': f'{PREFIX} Retest snapshot', 'description': 'Inventory after adding a test IP'},
}

PROJECTS = {
    'web': {
        'name': f'{PREFIX} Web application pentest',
        'group': 'red',
        'template': True,
        'description': 'External web application assessment',
        'start': START,
        'end': END,
        'data': {'customer': 'Example Corp', 'budget': 12000, 'inScope': True,
                 'kickoff': '2026-01-12', 'environment': 'production', 'notes': '**Prod only** after 18:00'},
        'nodes': [{'ip': '10.20.0.10'}, {'hostname': 'app.example.test'}],
        'app': {'name': 'Example App', 'port': 443, 'uris': ['/login', '/search']},  # on a port of the first node
    },
    'internal': {
        'name': f'{PREFIX} Internal network',
        'group': 'blue',
        'template': False,  # no schema: `data` stays empty
        'description': None,
        'start': START,
        'end': END,
        'nodes': [{'ip': '192.168.56.20'}],
    },
    'archived': {
        'name': f'{PREFIX} Archived engagement',
        'group': 'red',
        'template': False,
        'description': 'Finished last year',
        'start': '2025-03-01T00:00:00.000000Z',
        'end': '2025-03-31T00:00:00.000000Z',
        'archived': True,
        'nodes': [],
    },
}

# Issue schema ("customization") of the web project, linked before its issues are created.
# Built like Hive's UI does it: the default schema plus these fields.
ISSUE_SCHEMA = {
    'name': f'{PREFIX} Pentest issues',
    'description': 'Issue fields of the seed web project',
    'project': 'web',
    'fields': [
        {'name': 'environment', 'displayName': 'Environment', 'type': 'TEXT',
         'allowedValues': [{'value': 'production', 'displayValue': 'Production'},
                           {'value': 'staging', 'displayValue': 'Staging'}]},
        {'name': 'effort', 'displayName': 'Effort, hours', 'type': 'INTEGER'},
    ],
}

ISSUES = {
    'sqli': {
        'project': 'web',
        'name': 'SQL injection in login form',
        'status': 'verified',
        'criticalityScore': 4,
        'probabilityScore': 3,
        'weaknessType': 'CWE-89',
        'additionalFields': {'environment': 'production', 'effort': 6},
        'assets': [{'ip': '10.20.0.10', 'port': 443, 'protocol': 'tcp', 'path': '/login'},
                   {'hostname': 'app.example.test', 'path': '/login'}],
        'file': {'filename': 'sqli-request.txt', 'caption': 'Request and response',
                 'content': 'POST /login HTTP/1.1\r\nHost: app.example.test\r\n\r\nuser=admin\'--&pass=x\r\n'},
    },
    'xss': {
        'project': 'web',
        'name': 'Reflected XSS in search',
        'status': 'draft',
        'criticalityScore': 2,
        'probabilityScore': 3,
        'weaknessType': 'CWE-79',
        'assets': [{'hostname': 'app.example.test', 'path': '/search'}],
    },
    'tls': {
        'project': 'web',
        'name': 'Outdated TLS configuration',
        'status': 'fix_confirmed',
        'criticalityScore': 1,
        'probabilityScore': 1,
        'assets': [{'ip': '10.20.0.10', 'port': 443, 'protocol': 'tcp'}],
    },
    'smb': {
        'project': 'internal',
        'name': 'SMB signing not required',
        'status': 'retest_required',
        'criticalityScore': 3,
        'probabilityScore': 2,
        'assets': [{'ip': '192.168.56.20', 'port': 445, 'protocol': 'tcp'}],
    },
}
CHECKLIST_TEMPLATE = {
    'name': 'hc-seed Scope review',
    'description': 'Checklist for a fictional project',
    'template': [{'name': 'Review scope', 'description': '', 'children': [
        {'name': 'Confirm scope', 'description': '', 'children': []},
    ]}],
}
CHECKLIST_STATUS = {'displayName': 'hc-seed Review', 'icon': 'circle', 'color': '#aabbcc', 'listOrder': 2}
CHECKLIST_ITEMS = [
    {'name': 'Check scope', 'description': 'Synthetic', 'order': 0, 'children': []},
    {'name': 'Confirm evidence', 'description': 'Synthetic', 'order': 1, 'children': []},
]

COMPONENT_SETTINGS = {
    'name': f'{PREFIX} Inventory',
    'technicalName': 'hc_seed_inventory',
    'description': 'Inventory recorded for a fictional project',
    'fieldsSettings': [
        {'name': 'count', 'displayName': 'Count', 'type': 'INTEGER'},
        {'name': 'enabled', 'displayName': 'Enabled', 'type': 'BOOLEAN'},
    ],
    'order': ['count', 'enabled'],
}
COMPONENT_VALUE = {'name': f'{PREFIX} Sample inventory', 'fieldsValue': {'count': 12, 'enabled': True}}

RAW_FILE = b'\x00\x01Hive fixture\xff\n'
GRAPH_INVENTORY_XML = (
    b'<?xml version="1.0"?><nmaprun><host><status state="up"/>'
    b'<address addr="192.0.2.74" addrtype="ipv4"/><ports/></host></nmaprun>'
)
GRAPH_CREDENTIAL = {
    'type': 'password', 'login': 'fixture-account', 'value': 'fixture-placeholder',
    'description': 'Synthetic project artifact',
}
GRAPH_CREDENTIAL_IMPORT = {
    'columns': ['login', 'value'], 'rowSep': '\n', 'columnSep': ',',
    'data': 'draft-account,fixture-placeholder', 'type': 'password', 'description': 'Synthetic import row',
}
GRAPH_FILE_NAME = 'notes.json'
GRAPH_FILE = b'{"note": "Fictional project evidence"}\n'
PROJECT_ATTACHMENT_NAME = 'supporting.json'
PROJECT_ATTACHMENT = b'{"document": "Fictional project attachment"}\n'
REPORT_TEMPLATE_NAME = f'{PREFIX} report.docx'
DEFAULT_REPORT_TEMPLATES = frozenset({'template.docx', 'universal-template.docx'})
LDAP_TEST_CONFIG = {
    'protocol': 'ldap', 'host': '127.0.0.1', 'port': 1, 'baseDN': 'dc=example,dc=test',
    'adminLogin': 'cn=fixture,dc=example,dc=test', 'adminPassword': 'fixture-placeholder', 'enabled': False,
}
OIDC_TEST_CONFIG = {
    'provider': 'keycloak', 'url': 'http://127.0.0.1:1', 'realm': 'fixture', 'enabled': False,
    'scope': 'openid email profile',
    'clientName': f'{PREFIX} identity fixture', 'clientID': 'hiveapi-fixture', 'clientSecret': 'fixture-placeholder',
    'loginAttribute': 'preferred_username', 'emailAttribute': 'email', 'firstNameAttribute': 'given_name',
    'lastNameAttribute': 'family_name', 'groupsAttribute': 'groups', 'mappedGroups': {'ADMIN': ['hive-admins']},
}
ARTIFACT_PACK = {'name': f'{PREFIX} Archive examples', 'version': '1.0.0'}


def report_template() -> bytes:
    """Build a small, reproducible DOCX containing fictional text."""
    parts = {
        '[Content_Types].xml': (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        ),
        '_rels/.rels': (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>'
        ),
        'word/document.xml': (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>Fictional template</w:t></w:r></w:p></w:body></w:document>'
        ),
    }
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as archive:
        for name, body in parts.items():
            entry = ZipInfo(name)
            entry.create_system = 0  # platform-independent archive metadata
            archive.writestr(entry, body)
    return buffer.getvalue()
