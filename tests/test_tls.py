"""TLS: the client certificate (``cert``) and ``verify``, against the fake server behind TLS.

The server asks for a client certificate. The CA, the server certificate and the client
certificate are made up for the test session (``cryptography``, a dev extra).
"""

import asyncio
import ipaddress
import ssl
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from fake_hive import running_in_thread
from hexway_hive_api import AsyncRestClient, RestClient
from hexway_hive_api.rest.exceptions import RestConnectionError

AUTH = {'username': 'user', 'password': 'pw'}
NOW = datetime.now(timezone.utc) - timedelta(days=1)


class Certificates(NamedTuple):
    ca: str
    server: str
    server_key: str
    client: str
    client_key: str

    def server_context(self) -> ssl.SSLContext:
        """A server context that asks for a client certificate signed by the CA."""
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.server, self.server_key)
        context.load_verify_locations(self.ca)
        context.verify_mode = ssl.CERT_REQUIRED
        return context


def make_certificates(directory: Path) -> Certificates:
    """Make up a CA, a server certificate for 127.0.0.1 and a client certificate signed by it."""
    def name(common_name: str) -> x509.Name:
        return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])

    def builder(subject: x509.Name, issuer: x509.Name, key) -> x509.CertificateBuilder:
        return (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(NOW).not_valid_after(NOW + timedelta(days=2))
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False))

    def issue(subject: x509.Name, key, ca: x509.Certificate, ca_key, *extensions) -> x509.Certificate:
        ski = ca.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value
        made = (builder(subject, ca.subject, key)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ski), critical=False))
        for extension in extensions:
            made = made.add_extension(extension, critical=False)
        return made.sign(ca_key, hashes.SHA256())

    def key_pem(key) -> bytes:
        return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                 serialization.NoEncryption())

    ca_key = rsa.generate_private_key(65537, 2048)
    ca = (builder(name('hexway-hive-api test CA'), name('hexway-hive-api test CA'), ca_key)
          .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
          .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False, key_encipherment=False,
                                       data_encipherment=False, key_agreement=False, key_cert_sign=True,
                                       crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
          .sign(ca_key, hashes.SHA256()))
    server_key, client_key = rsa.generate_private_key(65537, 2048), rsa.generate_private_key(65537, 2048)
    server = issue(name('localhost'), server_key, ca, ca_key,
                   x509.SubjectAlternativeName([x509.IPAddress(ipaddress.IPv4Address('127.0.0.1')),
                                                x509.DNSName('localhost')]),
                   x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]))
    client = issue(name('client'), client_key, ca, ca_key,
                   x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]))
    files = {'ca.pem': ca.public_bytes(serialization.Encoding.PEM),
             'server.pem': server.public_bytes(serialization.Encoding.PEM), 'server.key': key_pem(server_key),
             'client.pem': client.public_bytes(serialization.Encoding.PEM), 'client.key': key_pem(client_key)}
    for file_name, body in files.items():
        (directory / file_name).write_bytes(body)
    return Certificates(*(str(directory / f) for f in ('ca.pem', 'server.pem', 'server.key', 'client.pem', 'client.key')))


@pytest.fixture(scope='session')
def tls(tmp_path_factory) -> Certificates:
    return make_certificates(tmp_path_factory.mktemp('tls'))


def login(kind: str, url: str, **params) -> None:
    """Log in and out with the blocking (``sync``) or the async (``async``) client."""
    if kind == 'sync':
        with RestClient(**params).connection(server=url, **AUTH):
            pass
        return

    async def run() -> None:
        async with AsyncRestClient(**params).connection(server=url, **AUTH):
            pass
    asyncio.run(run())


@pytest.mark.parametrize('kind', ['sync', 'async'])
@pytest.mark.parametrize('trusted, verify, logged_in', [
    (True, True, True),
    (True, False, True),
    (False, True, False),
    (False, False, True),
])
def test_client_certificate_by_verify(tls, kind, trusted, verify, logged_in, monkeypatch):
    """``cert`` is sent with ``verify`` on or off; ``verify=True`` still rejects an unknown CA."""
    if trusted:
        monkeypatch.setenv('SSL_CERT_FILE', tls.ca)  # the default contexts trust the CA then
    with running_in_thread(tls=tls.server_context()) as (hive, url):
        if logged_in:
            login(kind, url, cert=(tls.client, tls.client_key), verify=verify)
        else:
            with pytest.raises(RestConnectionError):
                login(kind, url, cert=(tls.client, tls.client_key), verify=verify)
        assert len(hive.requests) == (2 if logged_in else 0)  # login and logout, or nothing
        assert all(r['peer'] == 'client' for r in hive.requests)


@pytest.mark.parametrize('kind', ['sync', 'async'])
def test_server_asks_for_the_client_certificate(tls, kind, monkeypatch):
    """``verify=False`` turns off the check of Hive's certificate only: the login still needs ``cert``."""
    monkeypatch.setenv('SSL_CERT_FILE', tls.ca)
    with running_in_thread(tls=tls.server_context()) as (hive, url):
        for verify in (True, False):
            with pytest.raises(RestConnectionError):
                login(kind, url, verify=verify)
        assert hive.requests == []


@pytest.mark.parametrize('verify', [True, False])
def test_requests_share_one_tls_connection(tls, verify, monkeypatch):
    """aiohttp pools connections by SSL context: one request must not get a context of its own."""
    monkeypatch.setenv('SSL_CERT_FILE', tls.ca)
    with running_in_thread(tls=tls.server_context()) as (hive, url):
        with RestClient(cert=(tls.client, tls.client_key), verify=verify).connection(server=url, **AUTH) as client:
            for i in range(3):
                client.get_project(f'p-{i}')
        assert len(hive.requests) == 5  # login, three requests, logout
        assert len({r['connection'] for r in hive.requests}) == 1
