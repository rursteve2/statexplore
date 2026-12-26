"""Generate PERF171-REV-1 (tools/perf_protocol_v171_rev1.json) and its optional historical block
(tools/perf_protocol_v171_rev1_opt_v163.json) from PERF170-REV-1, deterministically.

    python mk_perf_protocol_f171.py [--check]

PERF170-REV-1 was never run. PERF171-REV-1 is the same protocol with the v1.7.1 candidate (label v171) in the place of v1.7.0:
every workload, count, block size, seed, attempt cap, threshold, LOADED rule, baseline identity and gate rule is unchanged. The
timing target and the optional block are PROPOSALS, to be confirmed by the owner before any session is initialised (the owner's
v1.7.1 handoff: "Confirm the timing target and optional block before running"). --check: exit 1 when a committed file differs.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

T = Path(__file__).resolve().parents[1]                     # tools/
P170, O170 = T / 'perf_protocol_v170_rev1.json', T / 'perf_protocol_v170_rev1_opt_v163.json'
OUT, OUT_OPT = T / 'perf_protocol_v171_rev1.json', T / 'perf_protocol_v171_rev1_opt_v163.json'
DATE, OPEN = '2026-12-25', 'TO BE CONFIRMED BY THE OWNER'


def _next(o):
    t = json.dumps(o)
    for a, b in (('PERF170', 'PERF171'), ('_v170', '_v171'), ('v170', 'v171'), ('v1.7.0', 'v1.7.1'), ('1.7.0-', '1.7.1-')):
        t = t.replace(a, b)
    return json.loads(t)


def build() -> tuple[str, str]:
    c, oc = (json.loads(p.read_text(encoding='utf-8')) for p in (P170, O170))
    n = {'id': 'PERF171-REV-1', 'date': DATE,
         'decision': 'the v1.7.1 corrective handoff keeps matched timing PENDING until the final candidate is identified and asks for the '
                     f'timing target and the optional block to be confirmed first. Proposed target: the final v1.7.1 portable (label v171), {OPEN} '
                     f'(PERF171-C1). Proposed optional block: v1.6.3 as named by OWN-170-08, {OPEN} (PERF171-C2). Required baselines v1.4.0 / v1.5.0 / '
                     'v1.5.1 (identities retained). No measurement exists and none is transferred',
         'basis': {**c['basis'], 'PERF170-REV-1': {'file': 'tools/perf_protocol_v170_rev1.json', 'sha256': hashlib.sha256(P170.read_bytes()).hexdigest()}},
         'change_from_basis': 'PERF170-REV-1 one version further (it was never run): the v1.7.1 candidate (label v171) takes the place of v1.7.0 (v170); '
                              'every workload, fixture, tier, warm-up / repetition count, block size, seed, attempt cap, LOADED rule, flag threshold, '
                              'ceiling, session cap and decision rule is unchanged, and so are the harness and its launchers (checked by '
                              'tests/test_v171_kit_fq171.py). No CFA/SEM workload is added.',
         'committed_before_any_candidate_measurement': True, 'matched': _next(c['matched']),
         'baselines_verified': copy.deepcopy(c['baselines_verified']), 'candidate_artifact': _next(c['candidate_artifact'])}
    nw = copy.deepcopy(c['new_workloads'])
    nw['timed']['artifact'] = 'the frozen v1.7.1 candidate (tier B)'
    nw['driver_note'] = nw['driver_note'].replace("the v1.7.0 candidate's", "the v1.7.1 candidate's")
    assert "v1.7.1 candidate's" in nw['driver_note']
    nw['v171_impact'] = ('v1.7.1 changes the SEM data preflight, the Stop handling and the path diagram; no matched harness workload (tiers E / K / B) '
                         'calls them. No developer re-measure is claimed here.')
    n['new_workloads'] = nw
    ob = _next(c['optional_historical_block'])
    ob['status'] = (f'OPTIONAL and {OPEN} (PERF171-C2; default: not run); a SEPARATE session with its own revision file '
                    'tools/perf_protocol_v171_rev1_opt_v163.json; never part of the G4 gate, no pass or flag transferred across builds')
    ob['artifacts'] = copy.deepcopy(c['optional_historical_block']['artifacts'])
    n['optional_historical_block'] = ob
    n['pending_owner_confirmations'] = [
        {'id': 'PERF171-C1', 'item': 'the final v1.7.1 portable (label v171) as the timing target', 'status': f'{OPEN} - PENDING OWNER CONFIRMATION'},
        {'id': 'PERF171-C2', 'item': 'whether to run the optional historical v1.6.3 block (v1.6.3 vs v1.7.1, separate session)',
         'status': f'{OPEN} - PENDING OWNER CONFIRMATION'}]
    n['session_plan'] = _next(c['session_plan'])
    t = _next(c['attended_timing_v170'])
    t['basis'] = ('carried unchanged from attended_timing_v170 (no v1.6.x / v1.7.x owner run exists; G4 PENDING_OWNER); B0 on the owner computer '
                  'prints the authoritative estimate and the first block rescales the rest')
    n['attended_timing_v171'], n['gate_rule'] = t, c['gate_rule']
    o = _next(oc)
    o.update(id='PERF171-REV-1-OPT163', date=DATE, artifacts=copy.deepcopy(oc['artifacts']),
             decision=f'OPTIONAL historical v1.6.3 block against the final v1.7.1 candidate, {OPEN} (PERF171-C2)')
    for x in (n, o):
        assert not re.search(r'[A-Za-z]:[\\/]', json.dumps(x).replace('\\\\', '\\')), 'drive path in a protocol file'
    return json.dumps(n, indent=1) + '\n', json.dumps(o, indent=1) + '\n'


def main(argv) -> int:
    a, b = build()
    if '--check' in argv:
        ok = all(p.is_file() and p.read_text(encoding='utf-8') == t for p, t in ((OUT, a), (OUT_OPT, b)))
        print('PERF171 protocol files equal their regeneration' if ok else 'PERF171 protocol files STALE')
        return 0 if ok else 1
    for p, t in ((OUT, a), (OUT_OPT, b)):
        p.write_bytes(t.encode('utf-8')); print(p.name, hashlib.sha256(t.encode()).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
