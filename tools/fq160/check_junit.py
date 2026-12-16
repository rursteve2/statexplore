"""Reconcile the suite-of-record JUnit files against the frozen roster (runner 1.0.0-F160.0).

    python check_junit.py <roster.json> <declared_skips.json> <junit folder> <out reconciliation.json>

Asserts, per stage and in total (never a hard-coded count: the roster is the expectation):
  * every roster node id has exactly one testcase in its stage's JUnit file; no testcase outside the roster; no stage
    file missing (a stage without JUnit = NOT_RUN for all its nodes, distinct from FAIL);
  * outcome classes kept raw: PASS, FAIL (failure), ERROR (error), SKIP; nothing is promoted;
  * every SKIP is a predeclared node (f160_rules.match_skips: exact id or pattern within its `max`); an undeclared skip
    is a failure of the reconciliation, as are FAIL / ERROR / NOT_RUN;
  * JUnit header totals (tests / failures / errors / skipped) equal the testcases counted (a truncated file is refused).
Exit 0 only when every node PASSED or was a declared SKIP; the JSON is written in every case.
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import f160_rules as R  # noqa: E402


def node_of(tc) -> str:
    """pytest JUnit: classname 'tests.test_x' (or 'qa.ata_adapter.tests.test_x.Class') + name -> the node id."""
    cls, name = tc.get('classname', ''), tc.get('name', '')
    parts = cls.split('.')
    i = next((k for k, p in enumerate(parts) if p.startswith('test_')), None)
    if i is None:
        return f'{cls}::{name}'
    path = '/'.join(parts[:i + 1]) + '.py'
    return '::'.join([path] + parts[i + 1:] + [name])


def read(junit: Path) -> tuple[dict, dict]:
    root = ET.parse(junit).getroot()
    suites = [root] if root.tag == 'testsuite' else list(root.iter('testsuite'))
    out, head = {}, {'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0}
    for s in suites:
        for k in head:
            head[k] += int(s.get(k, 0))
        for tc in s.iter('testcase'):
            n = node_of(tc)
            kind = 'FAIL' if tc.find('failure') is not None else 'ERROR' if tc.find('error') is not None else \
                'SKIP' if tc.find('skipped') is not None else 'PASS'
            msg = next((e.get('message', '') for e in tc if e.tag in ('failure', 'error', 'skipped')), '')
            out.setdefault(n, []).append({'outcome': kind, 'message': msg[:400]})
    return out, head


def subtests_passed(log: Path) -> int:
    if not log.is_file():
        return 0
    tail = log.read_text(encoding='utf-8', errors='replace')[-2000:]
    m = re.findall(r'(\d+) subtests passed', tail)
    return int(m[-1]) if m else 0


def reconcile(roster: dict, declared: dict, folder: Path) -> dict:
    res = {'runner': R.VERSION, 'stages': {}, 'totals': {}, 'problems': []}
    tot = {'PASS': 0, 'FAIL': 0, 'ERROR': 0, 'SKIP': 0, 'NOT_RUN': 0}
    skipped = []
    collected = {n for v in roster['stages'].values() for n in v['nodes']}
    for st, v in roster['stages'].items():
        want = v['nodes']; f = folder / f'{st}.xml'
        if not want:
            res['stages'][st] = {'expected': 0, 'status': 'EMPTY'}; continue
        if not f.is_file():
            tot['NOT_RUN'] += len(want); res['problems'].append(f'{st}: no JUnit file (NOT_RUN {len(want)})')
            res['stages'][st] = {'expected': len(want), 'status': 'NOT_RUN'}; continue
        got, head = read(f)
        counts = {'PASS': 0, 'FAIL': 0, 'ERROR': 0, 'SKIP': 0}
        for n, rows in got.items():
            for row in rows:
                counts[row['outcome']] += 1
                if row['outcome'] == 'SKIP':
                    skipped.append(n)
        n_cases = sum(len(r) for r in got.values())
        # pytest-subtests counts every passed subtest in the header 'tests' without a <testcase> element; the number is
        # taken from the stage's own console log ("N subtests passed"), never assumed (found at the v1.6.0 freeze)
        sub = subtests_passed(folder.parent / 'logs' / f'{st}.log')
        if head['tests'] != n_cases + sub or head['skipped'] != counts['SKIP'] or head['failures'] != counts['FAIL'] or head['errors'] != counts['ERROR']:
            res['problems'].append(f'{st}: JUnit header totals {head} differ from the testcases counted {counts} (truncated?)')
        missing = sorted(set(want) - set(got)); extra = sorted(set(got) - set(want)); dup = sorted(n for n, r in got.items() if len(r) > 1)
        if missing:
            res['problems'].append(f'{st}: {len(missing)} roster node(s) without a testcase: {missing[:5]}'); tot['NOT_RUN'] += len(missing)
        if extra:
            res['problems'].append(f'{st}: {len(extra)} testcase(s) outside the frozen roster: {extra[:5]}')
        if dup:
            res['problems'].append(f'{st}: node(s) recorded twice: {dup[:5]}')
        for k in counts:
            tot[k] += counts[k]
        if counts['FAIL'] or counts['ERROR']:
            res['problems'].append(f'{st}: {counts["FAIL"]} FAIL, {counts["ERROR"]} ERROR')
        res['stages'][st] = {'expected': len(want), **counts, 'missing': len(missing), 'extra': len(extra)}
    m = R.match_skips(skipped, declared, collected)
    if m['undeclared']:
        res['problems'].append(f'{len(m["undeclared"])} undeclared skip(s): {m["undeclared"][:8]}')
    if m['over_max']:
        res['problems'].append(f'declared skip pattern(s) matched more than their max: {m["over_max"]}')
    res['skips'] = {'declared_hit': len(m['declared']), 'undeclared': m['undeclared'], 'declared_unused': m['unused'],
                    'by_category': {c: sum(1 for r in m['declared'].values() if r['category'] == c) for c in R.SKIP_CATEGORIES}}
    res['totals'] = {**tot, 'expected': roster['total']}
    if sum(tot.values()) < roster['total']:
        res['problems'].append(f'{sum(tot.values())} outcomes for {roster["total"]} roster nodes')
    res['verdict'] = 'RECONCILED' if not res['problems'] else 'NOT_RECONCILED'
    return res


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) != 4:
        print(__doc__); return 64
    roster = json.loads(Path(a[0]).read_text(encoding='utf-8'))
    declared = R.load_declared(a[1])
    res = reconcile(roster, declared, Path(a[2]))
    Path(a[3]).write_text(json.dumps(res, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(res['verdict'], res['totals'], *res['problems'][:10], sep='\n')
    return 0 if res['verdict'] == 'RECONCILED' else 1


if __name__ == '__main__':
    sys.exit(main())
