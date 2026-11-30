"""Every request carries the User-Agent pypi/hexway-hive-api/<version> (or a custom one)."""

import asyncio

import pytest

from fake_hive import running, running_in_thread

import hexway_hive_api
from hexway_hive_api import AsyncRestClient, RestClient
from hexway_hive_api._meta import USER_AGENT, get_version


def test_default_user_agent_format():
    assert USER_AGENT == f'pypi/hexway-hive-api/{hexway_hive_api.__version__}'
    assert hexway_hive_api.__version__ == get_version()


def test_sync_client_sends_the_user_agent():
    with running_in_thread() as (hive, url):
        for _ in range(2):  # the User-Agent survives disconnect/reconnect
            with RestClient().connection(server=url, username='user', password='pw') as client:
                client.get_project('p')
        assert {r['user_agent'] for r in hive.requests} == {USER_AGENT}


def test_sync_client_custom_user_agent():
    with running_in_thread() as (hive, url):
        with RestClient(user_agent='my-tool/1.0').connection(server=url, username='user', password='pw') as client:
            client.get_project('p')
        assert {r['user_agent'] for r in hive.requests} == {'my-tool/1.0'}


def test_async_client_sends_the_user_agent():
    async def run():
        async with running() as (hive, url):
            client = AsyncRestClient()
            await client.http_client.open()
            assert client.http_client.session.headers['User-Agent'] == USER_AGENT
            await client.http_client.clear_session()
            assert client.http_client.session.headers['User-Agent'] == USER_AGENT
            await client.http_client.close()
            async with client.connection(server=url, username='user', password='pw'):
                await client.get_project('p')
            assert {r['user_agent'] for r in hive.requests} == {USER_AGENT}
    asyncio.run(run())


def test_async_client_keeps_a_custom_user_agent_after_reconnect():
    async def run():
        async with running() as (hive, url):
            client = AsyncRestClient(user_agent='my-tool/1.0')
            for _ in range(2):  # every connect() opens a new session with the same User-Agent
                async with client.connection(server=url, username='user', password='pw'):
                    await client.get_project('p')
            assert client.http_client.user_agent == 'my-tool/1.0'
            assert [r['user_agent'] for r in hive.requests] == ['my-tool/1.0'] * 6
    asyncio.run(run())
