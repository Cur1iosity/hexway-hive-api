"""Library coverage of the Hive API: local full report, public report, history chart.

``python -m hivecontract coverage``          local report with operation summaries
                                              (.hive/specs/<version>/coverage.md, not for git)
``python -m hivecontract coverage --public``  public report in api_coverage_info/: COVERAGE.md
                                              (counts by tag, covered operations, not-covered
                                              METHOD /path), coverage.json, history.json
                                              (coverage per library version)
``... --public --backfill``                   also rebuild history.json from the git tags

The chart of the last library versions is rendered from history.json by
:mod:`hivecontract.chart`: on every release
by the `coverage chart` workflow (published to the `coverage-assets` branch, which
COVERAGE.md and README.md embed), and locally as a preview next to the full spec.

Both need the full spec in .hive/specs/ (``python -m hivecontract extract``). The
public report deliberately has no descriptions or schemas from the spec, only
method + path, which any Hive user sees in the browser anyway.
"""

from __future__ import annotations

import json
import re
import subprocess
from html import escape
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from hivecontract import recorder, sections, spec as spec_mod
from hivecontract.chart import CHART_VERSIONS, chart_svg  # noqa: F401 (chart_svg: the local preview)
from hivecontract.spec import Operation

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT / 'api_coverage_info'
TAG_PREFIXES = ('hexway-hive-api_v', 'v')  # release tags: old style, then vX.Y.Z
ASSETS_BRANCH = 'coverage-assets'  # written by .github/workflows/coverage-chart.yml
REPORT_NAME = 'COVERAGE.md'
_HOMEPAGE_RE = re.compile(r'^Homepage\s*=\s*"https://github\.com/([^/"]+/[^/"]+?)/?"', re.M)


def chart_url(pyproject: Path = ROOT / 'pyproject.toml') -> str:
    """Where the release workflow publishes coverage.svg (raw file in the assets branch)."""
    match = _HOMEPAGE_RE.search(pyproject.read_text(encoding='utf-8'))
    repo = match.group(1) if match else 'Cur1iosity/hexway-hive-api'
    return f'https://raw.githubusercontent.com/{repo}/{ASSETS_BRANCH}/coverage.svg'
_CALL_RE = re.compile(
    r"\.(get|post|put|patch|delete)\(\s*(?:url\s*=\s*)?f(['\"])\{self\.api_url\}(/[^'\"?]*)", re.S)


def library_version(pyproject: Path = ROOT / 'pyproject.toml') -> str:
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject.read_text(encoding='utf-8'), re.M)
    return match.group(1) if match else '?'


def version_key(version: str) -> tuple:
    return tuple(int(p) if p.isdigit() else p for p in re.split(r'[.\-]', version))


def _release_tags() -> Dict[str, str]:
    """{library version: tag} for every release tag (hexway-hive-api_vX.Y.Z or vX.Y.Z)."""
    try:
        tags = _git('tag', '--list').split()
    except (OSError, subprocess.CalledProcessError):
        return {}
    found = {}
    for tag in tags:
        for prefix in TAG_PREFIXES:
            version = tag[len(prefix):]
            if tag.startswith(prefix) and re.fullmatch(r'\d+(\.\d+)*([.\-]?\w+)?', version):
                found.setdefault(version, tag)
                break
    return found


def current_calls(spec: Dict[str, Any]) -> Dict[Operation, Set[str]]:
    """Operations the library calls today -> client methods calling them (from the recorder)."""
    calls: Dict[Operation, Set[str]] = {}
    for request in recorder.record_all():
        matched = spec_mod.match_path(spec, request.path) if request.path is not None else None
        if matched and spec_mod.get_operation(spec, Operation(matched[0], request.method)):
            calls.setdefault(Operation(matched[0], request.method), set()).add(request.call)
    return calls


def _match_loose(spec: Dict[str, Any], method: str, path: str) -> Optional[Operation]:
    for candidate in (path, path.rstrip('/') if path.endswith('/') else path + '/'):
        matched = spec_mod.match_path(spec, candidate)
        if matched and spec_mod.get_operation(spec, Operation(matched[0], method)):
            return Operation(matched[0], method)
    return None


def static_operations(spec: Dict[str, Any], sources: Iterable[str]) -> Set[Operation]:
    """Operations found in client source code (for versions we can't run any more)."""
    found = set()
    for source in sources:
        for method, _quote, path in _CALL_RE.findall(source):
            template = re.sub(r'\{[^}]*\}', 'X', path)
            op = _match_loose(spec, method.upper(), template)
            if op:
                found.add(op)
    return found


def _git(*args: str) -> str:
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def history_from_tags(spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries = []
    for version, tag in _release_tags().items():
        files = [f for f in _git('ls-tree', '-r', '--name-only', tag).split()
                 if f.startswith('hexway_hive_api/') and f.endswith('.py') and 'client' in f]
        sources = [_git('show', f'{tag}:{f}') for f in files]
        ops = {op for op in static_operations(spec, sources) if sections.is_counted(op.method, op.path)}
        entries.append({'library': version, 'covered': len(ops), 'source': f'git tag {tag}'})
    return entries


def build(spec: Dict[str, Any], hive_version: str) -> Dict[str, Any]:
    """Coverage of the counted operations (method + path of the spec), grouped by URL section.

    Raises :class:`hivecontract.sections.UnknownPath` for a path no section rule knows, and
    ``ValueError`` when the library calls an operation that ``sections.NOT_COUNTED`` leaves out.
    """
    calls = current_calls(spec)
    by_section: Dict[str, Dict[str, List[Operation]]] = {s: {'covered': [], 'missing': []} for s in sections.SECTIONS}
    excluded: Dict[Operation, str] = {}
    for op in spec_mod.operations(spec):
        reason = sections.not_counted_reason(op.method, op.path)
        if reason:
            excluded[op] = reason
            continue
        group = by_section[sections.section_of(op.path)]
        (group['covered'] if op in calls else group['missing']).append(op)
    by_section = {s: g for s, g in by_section.items() if g['covered'] or g['missing']}
    total = sum(len(g['covered']) + len(g['missing']) for g in by_section.values())
    called = sorted(str(op) for op in calls if op in excluded)
    if called:
        raise ValueError(f'the library calls {called}, which hivecontract/sections.py NOT_COUNTED leaves out; '
                         'remove them from NOT_COUNTED')
    covered = dict(calls)
    return {'hive': hive_version, 'library': library_version(), 'total': total, 'covered': len(covered),
            'calls': covered, 'by_section': by_section, 'excluded': excluded}


# --------------------------------------------------------------------------- local report

def local_markdown(spec: Dict[str, Any], report: Dict[str, Any]) -> str:
    lines = [f'# Hive {report["hive"]}: library coverage (local, with spec summaries)', '',
             f'{report["covered"]} of {report["total"]} operations are called by hexway-hive-api '
             f'{report["library"]}. Do not commit this file.', '']
    for section, group in report['by_section'].items():
        lines += [f'## {section}', '']
        for op in sorted(group['covered'] + group['missing'], key=lambda o: (o.path, o.method)):
            info = spec_mod.get_operation(spec, op) or {}
            summary = info.get('summary', '').strip()
            tag = (info.get('tags') or ['-'])[0]
            via = f' — `{", ".join(sorted(report["calls"][op]))}`' if op in report['calls'] else ''
            lines.append(f'- [{"x" if op in report["calls"] else " "}] `{op}` {summary} _(tag: {tag})_{via}')
        lines.append('')
    return '\n'.join(lines)


# --------------------------------------------------------------------------- public report

def _percent(covered: int, total: int) -> float:
    return round(100.0 * covered / total, 1) if total else 0.0


def update_history(path: Path, report: Dict[str, Any], backfill: Optional[List[Dict[str, Any]]]) -> Dict[str, Any]:
    history = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    entries = {e['library']: e for e in history.get('versions', [])}
    if backfill is not None:
        entries.update({e['library']: e for e in backfill})
    tags = _release_tags()
    source = f'git tag {tags[report["library"]]}' if report['library'] in tags else 'current'
    entries[report['library']] = {'library': report['library'], 'covered': report['covered'], 'source': source}
    versions = []
    for entry in sorted(entries.values(), key=lambda e: version_key(e['library'])):
        entry = dict(entry, hive=report['hive'], total=report['total'],
                     percent=_percent(entry['covered'], report['total']))
        versions.append(entry)
    return {'note': f'Operations of the Hive {report["hive"]} API ({report["total"]}) that each library '
                    'version calls. Released versions are read from their git tags.',
            'versions': versions}


HOW_COUNTED = [
    '## How it is counted',
    '',
    '- **Operation**: an HTTP method + path template of the Hive OpenAPI spec of that version '
    '(`GET /project/{projectId}`).',
    '- **Not counted**: `HEAD` (it only duplicates a `GET`) and operations a library user has no use for: '
    "helpers of Hive's own web UI (input autocomplete, the user's field order, the AI text assistant), "
    'duplicates of a wrapped operation, browser-only and internal endpoints, deprecated ones. The list with '
    'reasons is in `hivecontract/sections.py` (`NOT_COUNTED`); [docs/methods.md](../docs/methods.md#not-wrapped-on-purpose) '
    'says what to use instead.',
    '- **Covered**: the library sends a request that matches the operation. The current version is measured '
    'by running every client method against a fake transport (`hivecontract.recorder`), the same requests the '
    'contract tests check; released versions in the chart by scanning the client code of their git tag.',
    "- **Sections**: by URL path, with the rules in `hivecontract/sections.py`. Hexway's own OpenAPI tags "
    'are not consistent, so they are not used.',
]


def public_files(report: Dict[str, Any], history: Dict[str, Any]) -> Dict[str, str]:
    by_section = report['by_section']
    order = sorted(by_section, key=lambda s: (-len(by_section[s]['covered']),
                                              -(len(by_section[s]['covered']) + len(by_section[s]['missing'])), s))
    percent = _percent(report['covered'], report['total'])
    data = {
        'hiveVersion': report['hive'],
        'libraryVersion': report['library'],
        'total': report['total'],
        'covered': report['covered'],
        'percent': percent,
        'bySection': {s: {'covered': len(by_section[s]['covered']),
                          'total': len(by_section[s]['covered']) + len(by_section[s]['missing'])} for s in order},
        'coveredOperations': [{'operation': str(op), 'section': sections.section_of(op.path),
                               'calls': sorted(report['calls'][op])}
                              for op in sorted(report['calls'], key=lambda o: (o.path, o.method))],
        'notCovered': {s: [str(op) for op in sorted(by_section[s]['missing'], key=lambda o: (o.path, o.method))]
                       for s in order if by_section[s]['missing']},
        'notCounted': {str(op): report['excluded'][op]
                       for op in sorted(report['excluded'], key=lambda o: (o.path, o.method))},
    }
    md = [
        '# Hive API coverage',
        '',
        f'**{report["covered"]} of {report["total"]} operations ({percent}%)** of the Hive {report["hive"]} '
        f'REST API are wrapped by hexway-hive-api {report["library"]}.',
        '',
        f'![Coverage by library version]({chart_url()})',
        '',
        '> Generated by `python -m hivecontract coverage --public` (see [docs/testing.md](../docs/testing.md)).',
        '> Do not edit by hand. Machine-readable: [coverage.json](coverage.json), [history.json](history.json).',
        f'> The chart shows the last {CHART_VERSIONS} library versions of history.json; it is rendered on every '
        f'release and published to the `{ASSETS_BRANCH}` branch.',
        '',
        '## By API section',
        '',
        '| Section | Covered | Total | % |',
        '|---|---:|---:|---:|',
    ]
    for section in order:
        c = len(by_section[section]['covered'])
        n = c + len(by_section[section]['missing'])
        md.append(f'| {section} | {c} | {n} | {_percent(c, n)} |')
    md += ['', '## Covered operations', '', '| Section | Operation | Library methods |', '|---|---|---|']
    for item in sorted(data['coveredOperations'], key=lambda i: (order.index(i['section']), i['operation'])):
        md.append(f'| {item["section"]} | `{item["operation"]}` | {", ".join(f"`{c}`" for c in item["calls"])} |')
    md += ['', '## Not covered yet', '']
    for section, ops in data['notCovered'].items():
        md += [f'<details><summary>{escape(section)} ({len(ops)})</summary>', '', *[f'- `{op}`' for op in ops], '',
               '</details>', '']
    md += [''] + HOW_COUNTED
    if data['notCounted']:
        md += ['', f'<details><summary>Not counted ({len(data["notCounted"])})</summary>', '',
               '| Operation | Why |', '|---|---|',
               *[f'| `{op}` | {escape(why, quote=False)} |' for op, why in data['notCounted'].items()], '', '</details>']
    return {
        REPORT_NAME: '\n'.join(md).rstrip() + '\n',
        'coverage.json': json.dumps(data, indent=2) + '\n',
        'history.json': json.dumps(history, indent=2) + '\n',
    }
