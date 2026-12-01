"""Render the API coverage chart (SVG) from api_coverage_info/history.json.

Standard library only, so CI can run it without installing anything:

    python -m hivecontract.chart [HISTORY_JSON] [OUT_SVG]

The `coverage chart` workflow runs it on every published release and force-pushes
the SVG to the `coverage-assets` branch; COVERAGE.md and the README embed it from
there. ``python -m hivecontract coverage --public`` writes a local preview too.
"""

from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HISTORY = ROOT / 'api_coverage_info' / 'history.json'


def chart_svg(history: Dict[str, Any]) -> str:
    versions = history['versions']
    width, height = 760, 320
    left, right, top, bottom = 56, 24, 48, 64
    plot_w, plot_h = width - left - right, height - top - bottom
    top_pct = max(5.0, max((v['percent'] for v in versions), default=0) * 1.25)
    step = 1 if top_pct <= 10 else 5 if top_pct <= 50 else 10
    top_pct = step * (int(top_pct / step) + 1)

    def x(i: int) -> float:
        return left + (plot_w * i / max(1, len(versions) - 1) if len(versions) > 1 else plot_w / 2)

    def y(p: float) -> float:
        return top + plot_h * (1 - p / top_pct)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
           f'height="{height}" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="12">',
           '<style>.t{fill:#8b949e}.g{stroke:#8b949e;stroke-opacity:.25}.l{stroke:#2f81f7;fill:none;stroke-width:2.5}'
           '.a{fill:#2f81f7;fill-opacity:.12}.p{fill:#2f81f7}.v{fill:#2f81f7;font-weight:600}</style>',
           f'<text class="t" x="{left}" y="22" font-size="14" font-weight="600">API coverage by library version '
           f'(Hive {escape(versions[-1]["hive"]) if versions else "?"}, '
           f'{versions[-1]["total"] if versions else "?"} operations)</text>']
    pct = 0.0
    while pct <= top_pct + 1e-9:
        out.append(f'<line class="g" x1="{left}" x2="{width - right}" y1="{y(pct):.1f}" y2="{y(pct):.1f}"/>')
        out.append(f'<text class="t" x="{left - 8}" y="{y(pct) + 4:.1f}" text-anchor="end">{pct:g}%</text>')
        pct += step
    if versions:
        points = ' '.join(f'{x(i):.1f},{y(v["percent"]):.1f}' for i, v in enumerate(versions))
        out.append(f'<polygon class="a" points="{x(0):.1f},{y(0):.1f} {points} {x(len(versions) - 1):.1f},{y(0):.1f}"/>')
        out.append(f'<polyline class="l" points="{points}"/>')
        # A long run of versions with the same coverage (the 0.2.x patches) gets every
        # n-th label; the first, the last and every version that changed the coverage
        # always get theirs.
        label_every = max(1, len(versions) // 12)
        for i, v in enumerate(versions):
            out.append(f'<circle class="p" cx="{x(i):.1f}" cy="{y(v["percent"]):.1f}" r="3.5">'
                       f'<title>{escape(v["library"])}: {v["covered"]}/{v["total"]} ({v["percent"]}%)</title></circle>')
            last = i == len(versions) - 1
            changed = last or i == 0 or v['covered'] != versions[i - 1]['covered']
            if changed or i % label_every == 0:
                out.append(f'<text class="t" x="{x(i):.1f}" y="{height - bottom + 18}" text-anchor="end" '
                           f'transform="rotate(-35 {x(i):.1f} {height - bottom + 18})">{escape(v["library"])}</text>')
            if changed:
                out.append(f'<text class="v" x="{x(i):.1f}" y="{y(v["percent"]) - 9:.1f}" text-anchor="middle">'
                           f'{v["covered"]}</text>')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


def main(argv: Optional[List[str]] = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    history_path = Path(args[0]) if args else DEFAULT_HISTORY
    out = Path(args[1]) if len(args) > 1 else Path('coverage.svg')
    history = json.loads(history_path.read_text(encoding='utf-8'))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(chart_svg(history), encoding='utf-8', newline='\n')
    latest = history['versions'][-1] if history['versions'] else {}
    print(f'{out}: {len(history["versions"])} versions, latest {latest.get("library")} '
          f'{latest.get("covered")}/{latest.get("total")}')


if __name__ == '__main__':
    main()
