"""Generate PERF181-REV-1 (tools/perf_protocol_v181_rev1.json) and its optional block (.._opt_v163.json) from PERF180-REV-1.

    python mk_perf_protocol_f181.py [--check]

The same protocol with the v1.8.1 candidate (label v181) in the place of v1.8.0: every workload, count, block size, seed, attempt cap,
threshold, LOADED rule, baseline identity and gate rule is unchanged. PERF180-REV-1 has not been run and no result is carried over. A
timing run of v1.8.1 is not authorized: target, baselines and optional block are PROPOSALS. --check: exit 1 when a file differs.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

T = Path(__file__).resolve().parents[1]                     # tools/
P180, O180 = T / 'perf_protocol_v180_rev1.json', T / 'perf_protocol_v180_rev1_opt_v163.json'
OUT, OUT_OPT = T / 'perf_protocol_v181_rev1.json', T / 'perf_protocol_v181_rev1_opt_v163.json'
DATE, OPEN = '2026-12-30', 'TO BE CONFIRMED BY THE OWNER'


def _next(o):
    t = json.dumps(o)
    for a, b in (('PERF180', 'PERF181'), ('_v180', '_v181'), ('v180', 'v181'), ('v1.8.0', 'v1.8.1'), ('1.8.0-', '1.8.1-')):
        t = t.replace(a, b)
    return json.loads(t)


def build() -> tuple[str, str]:
    c, oc = (json.loads(p.read_text(encoding='utf-8')) for p in (P180, O180))
    n = {'id': 'PERF181-REV-1', 'date': DATE,
         'decision': f'no timing run of v1.8.1 is authorized. Proposed target: the final v1.8.1 portable (label v181), {OPEN} (PERF181-C1). Proposed '
                     f'optional block: v1.6.3 as in PERF180-REV-1, default not run, {OPEN} (PERF181-C2). Required baselines v1.4.0 / v1.5.0 / v1.5.1 '
                     '(identities retained). No measurement exists and none is transferred',
         'basis': {**c['basis'], 'PERF180-REV-1': {'file': 'tools/perf_protocol_v180_rev1.json', 'sha256': hashlib.sha256(P180.read_bytes()).hexdigest()}},
         'change_from_basis': 'PERF180-REV-1 one version further: the v1.8.1 candidate (label v181) takes the place of v1.8.0 (v180); every workload, fixture, '
                              'tier, warm-up / repetition count, block size, seed, attempt cap, LOADED rule, flag threshold, ceiling, session cap and '
                              'decision rule is unchanged, and so are the harness and its launchers (tests/test_v181_kit_fq181.py). No workload '
                              'is added.',
         'committed_before_any_candidate_measurement': True, 'matched': _next(c['matched']),
         'baselines_verified': copy.deepcopy(c['baselines_verified']), 'candidate_artifact': _next(c['candidate_artifact'])}
    nw = copy.deepcopy(c['new_workloads'])
    nw['timed']['artifact'] = 'the frozen v1.8.1 candidate (tier B)'
    if "the v1.8.0 candidate's" not in nw['driver_note']:
        raise SystemExit('unexpected driver note')
    nw['driver_note'] = nw['driver_note'].replace("the v1.8.0 candidate's", "the v1.8.1 candidate's")
    nw['v181_impact'] = ('v1.8.1 corrects checks of the meta-analysis input and keeps the written decimals of a file at import; matched harness workloads '
                         'import files, so their load time can change. This was not measured. No developer re-measure is claimed here.')
    n['new_workloads'] = nw
    ob = _next(c['optional_historical_block'])
    ob['status'] = (f'OPTIONAL and {OPEN} (PERF181-C2; default: not run); a SEPARATE session with its own revision file '
                    'tools/perf_protocol_v181_rev1_opt_v163.json; never part of the gate, no pass or flag transferred across builds')
    ob['artifacts'] = copy.deepcopy(c['optional_historical_block']['artifacts'])
    n['optional_historical_block'] = ob
    n['pending_owner_confirmations'] = [
        {'id': 'PERF181-C1', 'item': 'whether v1.8.1 is timed at all, and the final v1.8.1 portable (label v181) as the target', 'status': f'{OPEN} - PENDING OWNER CONFIRMATION'},
        {'id': 'PERF181-C2', 'item': 'whether to run an optional historical block (separate session)', 'status': f'{OPEN} - PENDING OWNER CONFIRMATION'}]
    n['session_plan'] = _next(c['session_plan'])
    t = _next(c['attended_timing_v180'])
    t['basis'] = ('carried unchanged from attended_timing_v180; B0 on the owner computer prints the authoritative estimate and the first block '
                  'rescales the rest')
    n['attended_timing_v181'], n['gate_rule'] = t, c['gate_rule']
    o = _next(oc)
    o.update(id='PERF181-REV-1-OPT163', date=DATE, artifacts=copy.deepcopy(oc['artifacts']),
             decision=f'OPTIONAL historical v1.6.3 block against the final v1.8.1 candidate, {OPEN} (PERF181-C2)')
    for x in (n, o):
        if re.search(r'[A-Za-z]:[\\/]', json.dumps(x).replace('\\\\', '\\')):
            raise SystemExit('drive path in a protocol file')
    return json.dumps(n, indent=1) + '\n', json.dumps(o, indent=1) + '\n'


def main(argv) -> int:
    a, b = build()
    if '--check' in argv:
        ok = all(p.is_file() and p.read_text(encoding='utf-8') == t for p, t in ((OUT, a), (OUT_OPT, b)))
        print('PERF181 protocol files equal their regeneration' if ok else 'PERF181 protocol files STALE')
        return 0 if ok else 1
    for p, t in ((OUT, a), (OUT_OPT, b)):
        p.write_bytes(t.encode('utf-8')); print(p.name, hashlib.sha256(t.encode()).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
