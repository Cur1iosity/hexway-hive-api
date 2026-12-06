"""Run a disposable project workflow against the local Hive dev stand."""

from __future__ import annotations

import argparse
import asyncio
import io
import json
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any
from uuid import uuid4
from zipfile import ZipFile

from hexway_hive_api import AsyncRestClient
from hexway_hive_api.clients._shared import ISSUE_SCHEMA_FIELDS
from hivecontract.__main__ import ROOT
from hivecontract.seed import connect, wait_for_task

ATTACHMENT = b'Synthetic evidence for the local Hive workflow.\n'
ATTACHMENT_NAME = 'evidence.txt'


def load_schema(path: Path | None, version: str) -> dict[str, Any]:
    if path:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    fixture = ROOT / 'tests' / 'fixtures' / f'hive-{version}' / 'calls' / 'get_issue_schema.json'
    if not fixture.is_file():
        raise RuntimeError(f'No recorded issue schema for Hive {version}. Pass --schema.')
    cases = json.loads(fixture.read_text(encoding='utf-8'))['cases']
    return next(case for case in cases if case['case'] == 'seed')['exchanges'][0]['response']['json']


async def project_workflow(client: AsyncRestClient, source_schema: dict[str, Any]) -> bytes:
    name = f'hc-workflow-{uuid4().hex[:12]}'
    print(f'Creating throwaway data with prefix {name}', flush=True)
    async with AsyncExitStack() as cleanup:
        user = await client.create_user({
            'userName': name,
            'userEmail': f'{name}@example.invalid',
            'userPassword': f'Hive-{uuid4().hex}!',
            'role': 'EDITOR',
        })
        user_id = user['userId']
        cleanup.push_async_callback(client.delete_user, user_id)

        schema_fields = {key: source_schema[key] for key in ISSUE_SCHEMA_FIELDS if key in source_schema}
        schema = await client.create_issue_schema(dict(schema_fields, name=name))
        cleanup.push_async_callback(client.delete_issue_schema, schema['id'])

        root_group = await client.get_groups()
        project = await client.create_project({'name': name, 'group_id': root_group['id']})
        project_id = project['projectId']
        cleanup.push_async_callback(client.delete_project, project_id)

        await client.add_project_users(project_id, [{'userId': user_id, 'permissionType': 'EDIT'}])
        members = await client.get_project_users(project_id)
        if not any(member['userId'] == user_id and member['permissionType'] == 'EDIT' for member in members):
            raise RuntimeError('The temporary editor did not appear in the project member list')

        await client.set_project_issue_schema(project_id, schema['id'])
        project_schema = await client.get_project_issue_schema(project_id)
        if project_schema['id'] != schema['id']:
            raise RuntimeError('Hive did not apply the new issue schema to the project')
        # A supplied schema can use different custom fields than the recorded schema.
        field_names = {field['name'] for field in project_schema['additionalFieldsSettings']}
        issue_forms = [
            {'name': 'Incomplete timeout configuration', 'additionalFields': {'environment': 'staging', 'effort': 1}},
            {'name': 'Outdated documentation banner', 'additionalFields': {'environment': 'production', 'effort': 2}},
        ]
        for form in issue_forms:
            form['additionalFields'] = {key: value for key, value in form['additionalFields'].items()
                                        if key in field_names}
        issues = await client.create_issues(project_id, issue_forms)
        if len(issues) != len(issue_forms):
            raise RuntimeError('Hive did not create both issues')
        attachment = await client.upload_file_node(
            project_id, issues[0]['id'], ATTACHMENT_NAME, ATTACHMENT,
            caption='Synthetic workflow evidence', content_type='text/plain',
        )
        file_id = attachment['uuid']
        issue_with_file = await client.get_issue(project_id, issues[0]['uuid'])
        if not any(item['uuid'] == file_id for item in issue_with_file['files']):
            raise RuntimeError('The uploaded file did not appear on the issue')
        if await client.get_file(project_id, file_id) != ATTACHMENT:
            raise RuntimeError('The downloaded attachment differs from the original')

        issue_ids = [issue['uuid'] for issue in issues]
        task = await client.export_issues(project_id, issue_ids)
        await wait_for_task(lambda: client.get_project_task(project_id, task['taskId']))
        result = await client.get_project_task_result(project_id, task['taskId'])
        with ZipFile(io.BytesIO(result)) as archive:
            archived_schema = json.loads(archive.read('issue_schema.json'))
            archived_issues = json.loads(archive.read('issues_data.json'))
            if archived_schema['name'] != project_schema['name']:
                raise RuntimeError('The archive uses a different issue schema')
            if sorted(issue['name'] for issue in archived_issues) != sorted(form['name'] for form in issue_forms):
                raise RuntimeError('The archive does not contain exactly the two created issues')
            archived_by_name = {issue['name']: issue for issue in archived_issues}
            for form in issue_forms:
                actual = archived_by_name[form['name']]['additionalFields']
                if any(actual.get(key) != value for key, value in form['additionalFields'].items()):
                    raise RuntimeError(f'The archive lost a custom field for {form["name"]}')
            exported_files = archived_by_name[issue_forms[0]['name']]['files']
            exported_file = next((item for item in exported_files if item['filename'] == ATTACHMENT_NAME), None)
            if exported_file is None:
                raise RuntimeError('The export did not include the attachment on the issue')
            member = f'/files/{exported_file["uuid"]}'
            if member not in archive.namelist():
                raise RuntimeError(f'The ZIP is missing {member}; archive entries: {archive.namelist()}')
            if archive.read(member) != ATTACHMENT:
                raise RuntimeError('The archived attachment differs from the original')

        await client.remove_project_user(project_id, user_id)
        if any(member['userId'] == user_id for member in await client.get_project_users(project_id)):
            raise RuntimeError('The temporary editor is still a member of the project')
    return result


async def run(schema_path: Path | None) -> bytes:
    state = json.loads((ROOT / '.hive' / 'stack' / 'state.json').read_text(encoding='utf-8'))
    schema = load_schema(schema_path, state['version'])
    client = await connect(f'http://127.0.0.1:{state["port"]}', state['login'], state['password'])
    try:
        return await project_workflow(client, schema)
    finally:
        await client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--schema', type=Path, help='Issue schema JSON (defaults to the recorded seed schema)')
    parser.add_argument('--output', type=Path, help='Save the verified issue archive to this new file')
    args = parser.parse_args()
    result = asyncio.run(run(args.schema))
    if args.output:
        with args.output.open('xb') as output:
            output.write(result)
    print('Verified two exported issues, their schema and attachment. Removed throwaway data.')


if __name__ == '__main__':
    main()
