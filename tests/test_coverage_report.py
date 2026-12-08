"""api_coverage_info/ must match what the library calls (contracts/hive-<newest>/meta.json)."""

import json
from pathlib import Path

import pytest

from hivecontract.__main__ import META, latest_contract_dir
from hivecontract.coverage import library_version

REPORT = Path(__file__).resolve().parent.parent / 'api_coverage_info'
REGENERATE = 'run `python -m hivecontract coverage --public` (needs the full spec in .hive/specs/) and commit'

pytestmark = pytest.mark.contract


def _load(name):
    return json.loads((REPORT / name).read_text(encoding='utf-8'))


def test_report_covers_exactly_what_the_library_calls():
    meta = json.loads((latest_contract_dir() / META).read_text(encoding='utf-8'))
    report = _load('coverage.json')
    assert report['hiveVersion'] == meta['productVersion'], f'report is for another Hive version; {REGENERATE}'
    assert report['total'] + len(report['notCounted']) == meta['specOperations'], REGENERATE
    covered = sorted(item['operation'] for item in report['coveredOperations'])
    assert covered == sorted(meta['operations']), f'api_coverage_info/ is out of date; {REGENERATE}'


def test_history_has_the_current_numbers():
    report = _load('coverage.json')
    versions = {v['library']: v for v in _load('history.json')['versions']}
    entry = versions.get(report['libraryVersion'])
    assert entry is not None and entry['covered'] == report['covered'], REGENERATE


def test_coverage_badge_links_to_the_report_with_history():
    from hivecontract.coverage import REPORT_NAME

    assert not (REPORT / 'coverage.svg').exists() and not (REPORT / 'README.md').exists()
    readme = (REPORT.parent / 'README.md').read_text(encoding='utf-8')
    report = (REPORT / REPORT_NAME).read_text(encoding='utf-8')
    badge = next(line for line in readme.splitlines() if line.startswith('[![API coverage]('))
    assert badge.endswith(f'/api_coverage_info/{REPORT_NAME})')
    assert '[history.json](history.json)' in report
    assert 'coverage-assets/coverage.svg' not in readme + report
    assert ('## Not covered yet' in report) == bool(_load('coverage.json')['notCovered'])


def test_chart_shows_the_last_ten_versions():
    """history.json keeps every version; the chart only the newest ten, each with its label."""
    from hivecontract.chart import CHART_VERSIONS, chart_svg

    counts = [1] * 24 + [2, 3, 4]  # 27 versions
    versions = [{'library': f'0.{i}.0', 'hive': 'x', 'covered': c, 'total': 100, 'percent': float(c)}
                for i, c in enumerate(counts)]
    svg = chart_svg({'versions': versions})
    labels = [v['library'] for v in versions if f'>{v["library"]}</text>' in svg]
    assert CHART_VERSIONS == 10 and labels == [f'0.{i}.0' for i in range(17, 27)]
    assert svg.count('<circle') == 10 and 'the last 10 library versions' in svg
    # The covered count is written at the first point and where it changed, not along a flat run.
    numbers = [line for line in svg.splitlines() if line.startswith('<text class="v"')]
    assert [n.rsplit('>', 2)[-2].split('<')[0] for n in numbers] == ['1', '2', '3', '4']


def test_report_was_generated_for_this_library_version():
    assert _load('coverage.json')['libraryVersion'] == library_version(), \
        f'pyproject.toml version changed; {REGENERATE} so the history gets this version'


def test_sections_follow_the_rules():
    """Every operation in the report sits in the section hivecontract/sections.py gives its path."""
    from hivecontract.sections import section_of

    report = _load('coverage.json')
    for item in report['coveredOperations']:
        assert item['section'] == section_of(item['operation'].split(' ', 1)[1]), item
    for section, operations in report['notCovered'].items():
        for operation in operations:
            assert section_of(operation.split(' ', 1)[1]) == section, (operation, section)
    counted = len(report['coveredOperations']) + sum(len(v) for v in report['notCovered'].values())
    assert counted == report['total'] == sum(v['total'] for v in report['bySection'].values())
    assert all(item['operation'] not in report['notCounted'] for item in report['coveredOperations'])


def test_not_counted_operations_exist_and_are_not_called():
    """Every NOT_COUNTED entry is still in the spec (no stale entries); `build` refuses called ones."""
    from hivecontract.sections import NOT_COUNTED, not_counted_reason

    report = _load('coverage.json')
    missing = set(NOT_COUNTED) - set(report['notCounted'])
    assert not missing, f'not in the Hive {report["hiveVersion"]} spec any more: {sorted(missing)}; {REGENERATE}'
    for operation, why in report['notCounted'].items():
        assert why == not_counted_reason(*operation.split(' ', 1)), operation
