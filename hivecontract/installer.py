"""Read a Hexway Hive offline installer without executing it.

The installer (``install_offline_*.run``) is a Makeself archive: a shell script
header followed by a gzip-compressed tar payload. The payload holds the Docker
images as ``<name>_<tag>.tgz`` files plus ``config/defaults.ini`` with the
product version. The REST API is served by the ``hive-engine`` image, a
connexion (swagger-codegen) application that keeps its OpenAPI spec as a plain
file inside one of the image layers.

Everything is read as a stream (installer → payload → image → layer), so nothing
is unpacked to disk and Docker is not needed.
"""

from __future__ import annotations

import configparser
import hashlib
import json
import re
import tarfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, Dict, List, Optional, Tuple

ENGINE_IMAGE_RE = re.compile(r'^hive-engine_(?P<tag>[^/]+?)\.(?:tgz|tar\.gz|tar)$')
SPEC_PATH_IN_IMAGE = 'usr/src/app/swagger_server/swagger/swagger.yaml'
DEFAULTS_INI = 'config/defaults.ini'
_HEADER_SCAN_LINES = 5000  # the Makeself header is a few hundred lines
_DISABLED_MD5 = '0' * 32


class InstallerError(Exception):
    """The file is not a Hive installer we can read."""


@dataclass
class MakeselfHeader:
    """Variables of the Makeself shell header that describe the payload."""

    label: str
    skip_lines: int
    payload_offset: int
    payload_size: int
    md5: Optional[str]


@dataclass
class ProductInfo:
    """``[main]`` section of ``config/defaults.ini``."""

    version: str
    build_number: Optional[str] = None
    build_date: Optional[str] = None
    engine_tag: Optional[str] = None


@dataclass
class InstallerSpec:
    """What :func:`extract_spec` found in an installer."""

    installer: Path
    installer_sha256: str
    header: MakeselfHeader
    product: ProductInfo
    engine_image: str
    spec_layer: str
    spec_bytes: bytes = field(repr=False)

    @property
    def spec_sha256(self) -> str:
        return hashlib.sha256(self.spec_bytes).hexdigest()


def read_header(path: Path) -> MakeselfHeader:
    """Parse the Makeself header and locate the payload."""
    variables: Dict[str, str] = {}
    line_ends: List[int] = []
    offset = 0
    with path.open('rb') as fh:
        first = fh.readline()
        if not first.startswith(b'#!'):
            raise InstallerError(f'{path.name}: not a shell archive (no #! line)')
        offset += len(first)
        line_ends.append(offset)
        for _ in range(_HEADER_SCAN_LINES):
            line = fh.readline()
            if not line:
                break
            offset += len(line)
            line_ends.append(offset)
            match = re.match(rb'^([A-Za-z_]+)="([^"]*)"\s*$', line)
            if match:
                variables.setdefault(match.group(1).decode(), match.group(2).decode('utf-8', 'replace'))
            if 'skip' in variables and len(line_ends) >= int(variables['skip']):
                break

    if 'skip' not in variables or 'filesizes' not in variables:
        raise InstallerError(f'{path.name}: no Makeself header (skip/filesizes not found)')
    skip = int(variables['skip'])
    if skip > len(line_ends):
        raise InstallerError(f'{path.name}: header is shorter than skip={skip} lines')
    sizes = [int(size) for size in variables['filesizes'].split()]
    if len(sizes) != 1:
        raise InstallerError(f'{path.name}: multi-file Makeself archives are not supported')
    md5 = variables.get('MD5')
    return MakeselfHeader(
        label=variables.get('label', ''),
        skip_lines=skip,
        payload_offset=line_ends[skip - 1],
        payload_size=sizes[0],
        md5=None if not md5 or md5 == _DISABLED_MD5 else md5,
    )


class _HashingReader:
    """Read at most ``limit`` bytes from ``raw`` and hash everything read."""

    def __init__(self, raw: BinaryIO, limit: int) -> None:
        self._raw = raw
        self._left = limit
        self.md5 = hashlib.md5()

    def read(self, size: int = -1) -> bytes:
        if self._left <= 0:
            return b''
        if size is None or size < 0 or size > self._left:
            size = self._left
        data = self._raw.read(size)
        self._left -= len(data)
        self.md5.update(data)
        return data

    def drain(self) -> None:
        while self.read(1 << 20):
            pass

    @property
    def exhausted(self) -> bool:
        return self._left <= 0


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _member_name(member: tarfile.TarInfo) -> str:
    name = member.name
    while name.startswith('./'):
        name = name[2:]
    return name


def _parse_defaults(raw: bytes) -> ProductInfo:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(raw.decode('utf-8'))
    if not parser.has_section('main') or not parser.has_option('main', 'product.version'):
        raise InstallerError(f'{DEFAULTS_INI}: [main] product.version is missing')
    main = parser['main']
    return ProductInfo(
        version=main['product.version'],
        build_number=main.get('product.build.number'),
        build_date=main.get('product.build.date'),
        engine_tag=main.get('b.engine.tag'),
    )


def _spec_from_image(image: BinaryIO) -> Tuple[bytes, str]:
    """Return the spec bytes and the layer that holds the topmost copy of it."""
    found: Dict[str, bytes] = {}
    layer_order: List[str] = []
    with tarfile.open(fileobj=image, mode='r|*') as image_tar:
        for member in image_tar:
            name = _member_name(member)
            if not member.isfile():
                continue
            fileobj = image_tar.extractfile(member)
            if fileobj is None:
                continue
            if name == 'manifest.json':
                manifest = json.loads(fileobj.read().decode('utf-8'))
                layer_order = [_strip_dot(layer) for layer in manifest[0].get('Layers', [])]
                continue
            try:
                with tarfile.open(fileobj=fileobj, mode='r|*') as layer_tar:
                    for entry in layer_tar:
                        if _member_name(entry) == SPEC_PATH_IN_IMAGE and entry.isfile():
                            data = layer_tar.extractfile(entry)
                            if data is not None:
                                found[name] = data.read()
            except tarfile.ReadError:
                continue  # image config and other JSON blobs are not tar layers

    if not found:
        raise InstallerError(f'{SPEC_PATH_IN_IMAGE} was not found in any hive-engine layer')
    if len(found) == 1:
        return next(iter(found.values())), next(iter(found))
    # Several layers ship the file: the last one in manifest order wins, like in a container.
    for layer in reversed(layer_order):
        if layer in found:
            return found[layer], layer
    raise InstallerError('spec found in several layers but manifest.json gives no order')


def _strip_dot(name: str) -> str:
    while name.startswith('./'):
        name = name[2:]
    return name


def extract_spec(path: Path) -> InstallerSpec:
    """Stream the installer and return the hive-engine OpenAPI spec with metadata.

    The Makeself MD5 checksum of the payload is verified when the header has one.
    """
    path = Path(path)
    header = read_header(path)
    product: Optional[ProductInfo] = None
    engine_image: Optional[str] = None
    spec: Optional[Tuple[bytes, str]] = None

    with path.open('rb') as raw:
        raw.seek(header.payload_offset)
        reader = _HashingReader(raw, header.payload_size)
        with tarfile.open(fileobj=reader, mode='r|gz') as payload:
            for member in payload:
                name = _member_name(member)
                if not member.isfile():
                    continue
                if name == DEFAULTS_INI:
                    data = payload.extractfile(member)
                    product = _parse_defaults(data.read() if data else b'')
                elif ENGINE_IMAGE_RE.match(name):
                    if engine_image is not None:
                        raise InstallerError(f'two hive-engine images: {engine_image}, {name}')
                    engine_image = name
                    data = payload.extractfile(member)
                    if data is None:
                        raise InstallerError(f'{name}: cannot read image')
                    spec = _spec_from_image(data)
        reader.drain()
        if not reader.exhausted:
            raise InstallerError(f'{path.name}: payload is shorter than {header.payload_size} bytes')
        if header.md5 and reader.md5.hexdigest() != header.md5:
            raise InstallerError(
                f'{path.name}: payload MD5 {reader.md5.hexdigest()} != {header.md5} from the header '
                '(the file is damaged or incomplete)')

    if product is None:
        raise InstallerError(f'{path.name}: {DEFAULTS_INI} not found')
    if engine_image is None or spec is None:
        raise InstallerError(f'{path.name}: no hive-engine_<tag>.tgz image in the payload')
    tag = ENGINE_IMAGE_RE.match(engine_image).group('tag')  # type: ignore[union-attr]
    if product.engine_tag and product.engine_tag != tag:
        raise InstallerError(f'defaults.ini says hive-engine {product.engine_tag}, image is {tag}')
    product.engine_tag = tag

    return InstallerSpec(
        installer=path,
        installer_sha256=sha256_file(path),
        header=header,
        product=product,
        engine_image=engine_image,
        spec_layer=spec[1],
        spec_bytes=spec[0],
    )
