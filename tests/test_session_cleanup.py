"""A client that is never disconnected leaves no "Unclosed client session" behind.

With 0.3 (requests) a blocking client could be dropped or left open at exit
silently; the aiohttp session behind ``RestClient`` must stay as quiet. The
subprocess runs with ``-X dev`` (ResourceWarnings shown) against tests/fake_hive.py.
"""

import asyncio
import gc
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from fake_hive import running, running_in_thread
from hexway_hive_api import AsyncRestClient
from hexway_hive_api.rest.http_client import async_http_client

ROOT = Path(__file__).resolve().parent.parent

LEFT_OPEN_AT_EXIT = '''
from hexway_hive_api import RestClient
client = RestClient()
client.connect(server=URL, username='user', password='pw')
print(client.get_project('p')['projectId'])
'''

DROPPED_WHILE_RUNNING = '''
import gc, time
from hexway_hive_api import RestClient
def project_id():
    client = RestClient()
    client.connect(server=URL, username='user', password='pw')
    return client.get_project('p')['projectId']
print(project_id())
gc.collect()
time.sleep(0.3)
print('done')
'''


@pytest.fixture(scope='module')
def hive_url():
    with running_in_thread() as (fake, url):
        yield url


@pytest.mark.parametrize('script, stdout', [(LEFT_OPEN_AT_EXIT, 'p\n'), (DROPPED_WHILE_RUNNING, 'p\ndone\n')],
                         ids=['left-open-at-exit', 'dropped-while-running'])
def test_blocking_client_that_is_never_disconnected_is_quiet(hive_url, script, stdout):
    code = f'URL = {hive_url!r}\n' + textwrap.dedent(script)
    done = subprocess.run([sys.executable, '-X', 'dev', '-c', code], cwd=ROOT, capture_output=True,
                          text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.replace('\r\n', '\n') == stdout
    assert 'Unclosed' not in done.stderr and 'ResourceWarning' not in done.stderr, done.stderr


def test_dropped_client_closes_its_session_on_its_running_loop():
    async def run():
        async with running() as (fake, url):
            client = AsyncRestClient()
            await client.connect(server=url, username='user', password='pw')
            session = client.http_client.session
            del client
            gc.collect()
            for _ in range(5):
                await asyncio.sleep(0)
            return session.closed

    assert asyncio.run(run()) is True


def test_close_forgets_the_session():
    async def run():
        async with running() as (fake, url):
            client = AsyncRestClient()
            await client.connect(server=url, username='user', password='pw')
            http = client.http_client
            assert http in async_http_client._open_clients
            finalizer = http._finalizer
            await client.disconnect()
            return http in async_http_client._open_clients, finalizer.alive, http._loop

    assert asyncio.run(run()) == (False, False, None)


def test_sessions_on_a_stopped_loop_are_left_alone():
    """At exit only loops still running elsewhere (synchronicity's) are touched."""
    async def run():
        async with running() as (fake, url):
            client = AsyncRestClient()
            await client.connect(server=url, username='user', password='pw')
            async_http_client.close_abandoned_sessions()  # its own loop: not closed from here
            still_open = client.http_client.is_open
            await client.disconnect()
            return still_open

    assert asyncio.run(run()) is True
