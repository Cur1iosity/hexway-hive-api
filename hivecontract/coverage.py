"""Library coverage of the Hive API: local full report, public report, history chart.

``python -m hivecontract coverage``          local report with operation summaries
                                              (.hive/specs/<version>/coverage.md, not for git)
``python -m hivecontract coverage --public``  public report in api_coverage_info/: COVERAGE.md
                                              (counts by tag, covered operations, not-covered
                                              METHOD /path), coverage.json, history.json
                                              (coverage per library version)
``... --public --backfill``                   also rebuild history.json from the git tags

The chart is rendered from history.json by :mod:`hivecontract.chart`: on every release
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

from hivecontract import recorder, spec as spec_mod
from hivecontract.chart import chart_svg  # noqa: F401 (used for the local preview)
from hivecontract.spec import Operation

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT / 'api_coverage_info'
TAG_PREFIX = 'hexway-hive-api_v'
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


def _tag_of(spec: Dict[str, Any], op: Operation) -> str:
    return ((spec_mod.get_operation(spec, op) or {}).get('tags') or ['(untagged)'])[0]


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
    for tag in _git('tag', '--list', f'{TAG_PREFIX}*').split():
        files = [f for f in _git('ls-tree', '-r', '--name-only', tag).split()
                 if f.startswith('hexway_hive_api/') and f.endswith('.py') and 'client' in f]
        sources = [_git('show', f'{tag}:{f}') for f in files]
        ops = static_operations(spec, sources)
        entries.append({'library': tag[len(TAG_PREFIX):], 'covered': len(ops), 'source': f'git tag {tag}'})
    return entries


def build(spec: Dict[str, Any], hive_version: str) -> Dict[str, Any]:
    calls = current_calls(spec)
    by_tag: Dict[str, Dict[str, Any]] = {}
    for op in spec_mod.operations(spec):
        tag = by_tag.setdefault(_tag_of(spec, op), {'covered': [], 'missing': []})
        (tag['covered'] if op in calls else tag['missing']).append(op)
    total = sum(len(t['covered']) + len(t['missing']) for t in by_tag.values())
    return {'hive': hive_version, 'library': library_version(), 'total': total, 'covered': len(calls),
            'calls': calls, 'by_tag': by_tag}


# --------------------------------------------------------------------------- local report

def local_markdown(spec: Dict[str, Any], report: Dict[str, Any]) -> str:
    lines = [f'# Hive {report["hive"]}: library coverage (local, with spec summaries)', '',
             f'{report["covered"]} of {report["total"]} operations are called by hexway-hive-api '
             f'{report["library"]}. Do not commit this file.', '']
    for tag in sorted(report['by_tag']):
        lines += [f'## {tag}', '']
        ops = report['by_tag'][tag]['covered'] + report['by_tag'][tag]['missing']
        for op in sorted(ops, key=lambda o: (o.path, o.method)):
            summary = (spec_mod.get_operation(spec, op) or {}).get('summary', '').strip()
            via = f' — `{", ".join(sorted(report["calls"][op]))}`' if op in report['calls'] else ''
            lines.append(f'- [{"x" if op in report["calls"] else " "}] `{op}` {summary}{via}')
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
    entries[report['library']] = {'library': report['library'], 'covered': report['covered'],
                                  'source': 'current' if report['library'] not in _released() else f'git tag {TAG_PREFIX}{report["library"]}'}
    versions = []
    for entry in sorted(entries.values(), key=lambda e: version_key(e['library'])):
        entry = dict(entry, hive=report['hive'], total=report['total'],
                     percent=_percent(entry['covered'], report['total']))
        versions.append(entry)
    return {'note': f'Operations of the Hive {report["hive"]} API ({report["total"]}) that each library '
                    'version calls. Released versions are read from their git tags.',
            'versions': versions}


def _released() -> Set[str]:
    try:
        return {t[len(TAG_PREFIX):] for t in _git('tag', '--list', f'{TAG_PREFIX}*').split()}
    except (OSError, subprocess.CalledProcessError):
        return set()


def public_files(report: Dict[str, Any], history: Dict[str, Any]) -> Dict[str, str]:
    by_tag = report['by_tag']
    order = sorted(by_tag, key=lambda t: (-len(by_tag[t]['covered']), -(len(by_tag[t]['covered']) + len(by_tag[t]['missing'])), t))
    percent = _percent(report['covered'], report['total'])
    data = {
        'hiveVersion': report['hive'],
        'libraryVersion': report['library'],
        'total': report['total'],
        'covered': report['covered'],
        'percent': percent,
        'byTag': {t: {'covered': len(by_tag[t]['covered']), 'total': len(by_tag[t]['covered']) + len(by_tag[t]['missing'])}
                  for t in order},
        'coveredOperations': [{'operation': str(op), 'calls': sorted(report['calls'][op])}
                              for op in sorted(report['calls'], key=lambda o: (o.path, o.method))],
        'notCovered': {t: [str(op) for op in sorted(by_tag[t]['missing'], key=lambda o: (o.path, o.method))]
                       for t in order if by_tag[t]['missing']},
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
        f'> The chart is rendered from history.json on every release and published to the `{ASSETS_BRANCH}` branch.',
        '',
        '## By API section',
        '',
        '| Section | Covered | Total | % |',
        '|---|---:|---:|---:|',
    ]
    for tag in order:
        c, n = len(by_tag[tag]['covered']), len(by_tag[tag]['covered']) + len(by_tag[tag]['missing'])
        md.append(f'| {tag} | {c} | {n} | {_percent(c, n)} |')
    md += ['', '## Covered operations', '', '| Operation | Library methods |', '|---|---|']
    for item in data['coveredOperations']:
        md.append(f'| `{item["operation"]}` | {", ".join(f"`{c}`" for c in item["calls"])} |')
    md += ['', '## Not covered yet', '']
    for tag, ops in data['notCovered'].items():
        md += [f'<details><summary>{escape(tag)} ({len(ops)})</summary>', '', *[f'- `{op}`' for op in ops], '', '</details>', '']
    return {
        REPORT_NAME: '\n'.join(md).rstrip() + '\n',
        'coverage.json': json.dumps(data, indent=2) + '\n',
        'history.json': json.dumps(history, indent=2) + '\n',
    }
