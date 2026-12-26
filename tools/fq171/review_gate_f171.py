"""Review gate of a finished Q1 / Q2 round (runner 1.0.0-F171.0): a stage that is not PASS_WITHIN_SCOPE is accepted only when it is
on the predeclared list contracts/review_expected_f171.json AND shows exactly the declared reason.

    python review_gate_f171.py <Q1|Q2> <Session folder> [--out <json>] [--expected <json>]

Rules of a listed stage (status must be REVIEW_REQUIRED):
  SKIPS_RECONCILED  every skip of the run is a declared skip and the other way round; no other outcome than PASS and those; the
                    open deviations are exactly the listed ones ({finding: number}, default none).
  EXACT             the outcomes that are not PASS are exactly `not_pass`; `fields` equal, `contains` texts present, `fail_ids` =
                    the ids of the failed checks in the stage's checks.json; `skip_ids` names a list of the file: the
                    skipped test ids of the stage's raw_skips.json are exactly these, and none of them is an xfail.
A listed stage that passed is reported (the list is then stale) and stops too when it holds an open deviation: an unexpected pass
needs a decision. Planned stages that did not run stop the round. Exit 0 = GATE OK; the counts of REVIEW_REQUIRED stages and
open deviations are printed apart from the passes. Nothing is promoted.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PASS, REVIEW, OPEN = 'PASS_WITHIN_SCOPE', 'REVIEW_REQUIRED', 'OPEN_DEVIATION'


def stage_problems(name: str, got: dict, exp: dict, folder: Path, skip_ids: dict | None = None) -> list[str]:
    folder = folder / (got.get('evidence') or name)          # the attempt that counts (a retry has its own folder)
    counts = {k: v for k, v in (got.get('counts') or {}).items() if v}
    not_pass = {k: v for k, v in counts.items() if k != 'PASS'}
    out = []
    if exp['rule'] == 'SKIPS_RECONCILED':
        want, seen = exp.get('open_deviations', {}), {}
        for d in (got.get('open_deviations') or {}).values():
            seen[d['finding']] = seen.get(d['finding'], 0) + 1
        if got.get('skips_reconciled') is not True or got.get('undeclared_skips') or got.get('open_deviation_problems'):
            out.append('skips not reconciled')
        if seen != want or not_pass.get(OPEN, 0) != sum(want.values()):
            out.append(f'open deviations {seen} / {not_pass.get(OPEN, 0)}, expected {want}')
        if set(not_pass) - {'NOT_RUN', OPEN} or not_pass.get('NOT_RUN', 0) != got.get('declared_skips'):
            out.append(f'outcomes {counts} are more than {got.get("declared_skips")} declared skip(s)')
    elif exp['rule'] == 'EXACT':
        if not_pass != exp['not_pass']:
            out.append(f'outcomes that are not PASS: {not_pass}, expected {exp["not_pass"]}')
        out += [f'{k} = {got.get(k)!r}, expected {v!r}' for k, v in exp.get('fields', {}).items() if got.get(k) != v]
        text = '\n'.join(map(str, [got.get('scope', ''), *(got.get('failure_lines') or [])]))
        out += [f'text missing: {c[:60]}' for c in exp.get('contains', []) if c not in text]
        if 'fail_ids' in exp:
            p = folder / 'checks.json'
            ids = [c['id'] for c in json.loads(p.read_text(encoding='utf-8')) if c['status'] == 'FAIL'] if p.is_file() else None
            if ids != exp['fail_ids']:
                out.append(f'failed checks {ids}, expected {exp["fail_ids"]}')
        if 'skip_ids' in exp:
            p, want = folder / 'raw_skips.json', sorted((skip_ids or {}).get(exp['skip_ids'], []))
            raw = json.loads(p.read_text(encoding='utf-8')) if p.is_file() else []
            ids = sorted(f'{x["class"]}::{x["name"]}' for x in raw)
            if not want or ids != want:
                out.append(f'skipped tests differ: not listed {sorted(set(ids) - set(want))[:3]}, listed but not skipped {sorted(set(want) - set(ids))[:3]}')
            out += [f'{x["class"]}::{x["name"]} is an expected failure (xfail), not a skip' for x in raw if x.get('type') != 'pytest.skip']
    else:
        out.append(f'unknown rule {exp["rule"]}')
    return out


def gate(rnd: str, session: dict, expected: dict, folder: Path) -> dict:
    exp, stages, problems = expected[rnd], session.get('stages') or {}, []
    if expected.get('version') != 'F171-REVIEW-EXPECTED/1' or not all(str(e.get('reason', '')).strip() for e in exp.values()):
        problems.append('the expected list is malformed (version or a missing reason)')
    planned = session.get('planned') or []
    missing = [s for s in planned if s not in stages]
    if not stages or not planned or missing or session.get('round') != rnd:
        problems.append(f'not a complete {rnd} session (planned stages without a result: {missing[:5]})')
    for n, g in stages.items():
        st = g.get('status')
        if st == PASS:
            if exp.get(n, {}).get('open_deviations'):
                problems.append(f'{n}: passed although it holds an open deviation (unexpected pass)')
        elif st != REVIEW:
            problems.append(f'{n}: {st}')
        elif n not in exp:
            problems.append(f'{n}: {st} and not on the expected list; {g.get("counts")}')
        else:
            problems += [f'{n}: {p}' for p in stage_problems(n, g, exp[n], folder, expected.get('skip_ids'))]
    problems += [f'{n}: on the expected list but not run' for n in exp if n not in stages]
    status = [g.get('status') for g in stages.values()]
    return {'round': rnd, 'verdict': 'STOP' if problems else 'GATE OK', 'problems': problems, 'stages': len(stages),
            'passed': status.count(PASS), 'review_required_expected': {n: exp[n]['reason'] for n in exp if stages.get(n, {}).get('status') == REVIEW},
            'expected_but_passed': [n for n in exp if stages.get(n, {}).get('status') == PASS],
            'open_deviations': {n: g['open_deviations'] for n, g in stages.items() if g.get('open_deviations')}}


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument('round', choices=('Q1', 'Q2')); a.add_argument('session', type=Path); a.add_argument('--out', type=Path)
    a.add_argument('--expected', type=Path, default=HERE / 'contracts' / 'review_expected_f171.json')
    a = a.parse_args(argv)
    f = a.session / 'session.json'
    if not f.is_file():
        print(f'STOP: {f} missing'); return 1
    r = gate(a.round, json.loads(f.read_text(encoding='utf-8')), json.loads(a.expected.read_text(encoding='utf-8')), a.session)
    if a.out:
        a.out.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    n = sum(len(v) for v in r['open_deviations'].values())
    print(f'{r["verdict"]}: {a.round} {r["stages"]} stages: {r["passed"]} pass, {len(r["review_required_expected"])} REVIEW_REQUIRED (no pass), '
          f'{n} open deviation(s) (no pass, owner decision pending)')
    for p in r['problems']:
        print('  ' + p)
    return 0 if r['verdict'] == 'GATE OK' else 1


if __name__ == '__main__':
    sys.exit(main())
