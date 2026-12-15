"""Propose the F160 declared-skip roster (F160-SKIPS/1) from the developer suite-of-record JUnit files and the inherited
developer skip roster (runner 1.0.0-F160.0). The output is a PROPOSAL for review: the integrator checks every row before it
is frozen with roster_freeze.py; a reason without a known category is listed under "unclassified" and is NOT written as a
declaration (it must be justified or fixed, never silently accepted).

    python mk_declared_skips.py <out.json> <junit folder or file> [more junit ...] [--inherited <dev_skips.json>]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import f160_rules as R  # noqa: E402
from check_junit import read  # noqa: E402


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument('out', type=Path); a.add_argument('junit', type=Path, nargs='+'); a.add_argument('--inherited', type=Path)
    a = a.parse_args(argv)
    files = [f for p in a.junit for f in (sorted(p.glob('*.xml')) if p.is_dir() else [p])]
    skips = {}
    for f in files:
        got, _h = read(f)
        for n, rows in got.items():
            for r in rows:
                if r['outcome'] == 'SKIP':
                    skips[n] = r['message']
    inherited = json.loads(a.inherited.read_text(encoding='utf-8'))['runtime_skips'] if a.inherited else {}
    rows, unclassified = [], []
    for n in sorted(skips):
        reason = (skips[n] or inherited.get(n, '')).strip()
        for pre in ('Skipped: ', 'skipped: '):
            reason = reason[len(pre):] if reason.startswith(pre) else reason
        cat = R.category_of(reason)
        if cat is None:
            unclassified.append({'node': n, 'reason': reason}); continue
        rows.append({'node': n, 'category': cat, 'justification': reason, 'max': 1})
    out = {'version': 'F160-SKIPS/1', 'skips': rows, 'proposal': {'junit_files': [f.name for f in files], 'skips_seen': len(skips),
                                                                  'unclassified': unclassified}}
    a.out.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(f'{len(rows)} declarations proposed, {len(unclassified)} unclassified (review before freezing)')
    return 0 if not unclassified else 2


if __name__ == '__main__':
    sys.exit(main())
