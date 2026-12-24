"""Generate PERF170-REV-1 (tools/perf_protocol_v170_rev1.json) and its optional historical block
(tools/perf_protocol_v170_rev1_opt_v163.json) from PERF163-REV-1, deterministically (OWN-170-08).

    python mk_perf_protocol_f170.py [--check]

OWN-170-08: matched timing target = the final v1.7.0 portable (label v170); optional block = v1.6.3 (replaces v1.6.1);
required baselines v1.4.0 / v1.5.0 / v1.5.1 (identities RETAINED unchanged from PERF163-REV-1); the owner runs it.
Every workload, count, block size, seed, attempt cap, threshold, LOADED rule, smoke-only list and gate rule is unchanged
(the harness tools/sx_bench_frozen.py and the new-workload driver are version-neutral and unchanged). The v1.6.3
optional artifact identities are the released bytes (official SHA256SUMS 8d2fbdf2..., portable / kit re-hashed MATCH
2026-12-24). --check: exit 1 when a committed file differs from its regeneration.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

T = Path(__file__).resolve().parents[1]                     # tools/
P163 = T / 'perf_protocol_v163_rev1.json'
O163 = T / 'perf_protocol_v163_rev1_opt_v161.json'
OUT = T / 'perf_protocol_v170_rev1.json'
OUT_OPT = T / 'perf_protocol_v170_rev1_opt_v163.json'
V163 = {'portable_zip': 'StatExplore-1.6.3-portable.zip',
        'portable_zip_sha256': 'e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f',
        'kit_zip': 'StatExplore-1.6.3-Acceptance-Kit.zip',
        'kit_zip_sha256': '2e569348ac122ce1c82813def6af8f672363c63ccb7b616aa9af21acf098863c',
        'official_sums': ['v1.6.3/SHA256SUMS.txt (8d2fbdf27c1a856d43c9c1dbbc8cb87cb28a0949e8e5ef7dc6602881dbe913d4; the v1.6.3 release '
                          'SHA256SUMS; portable and kit bytes verified 2026-12-24, MATCH; = the sealed v1.6.3 binding inputs)']}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build() -> tuple[str, str]:
    c = json.loads(P163.read_text(encoding='utf-8'))
    oc = json.loads(O163.read_text(encoding='utf-8'))
    n = {'id': 'PERF170-REV-1', 'date': '2026-12-24',
         'decision': ('OWN-170-08 (v1.7.0 owner decision): matched timing target = the final v1.7.0 portable (label v170); optional '
                      'historical block = v1.6.3 (replaces v1.6.1); required baselines v1.4.0 / v1.5.0 / v1.5.1 (identities retained); '
                      'the owner runs it on the final Windows portable. Basis OWN-160-20 / OWN-160-21 (PERF-REV-1 / PERF-REV-2). Integrated '
                      'candidate item 4: the target and the optional block are CONFIRMED WITH THE OWNER BEFORE EXECUTION (PERF170-C1 / '
                      'PERF170-C2, PENDING OWNER CONFIRMATION AT EXECUTION); no measurement exists and none is transferred'),
         'basis': {**c['basis'], 'PERF163-REV-1': {'file': 'tools/perf_protocol_v163_rev1.json', 'sha256': sha(P163)}},
         'change_from_basis': ('PERF163-REV-1 one version further (it was never run): the v1.7.0 CFA/SEM candidate (label v170) takes the '
                               'place of v1.6.3 (v163) in the four-version matched comparison and in the new-workload calibration / timing; '
                               'every workload, fixture, tier, warm-up / repetition count, block size, seed, attempt cap, LOADED rule, flag '
                               'threshold, ceiling, 2.5 h new-workload session cap and decision rule is unchanged (harness SX-BENCH-FROZEN '
                               '1.1.0 tools/sx_bench_frozen.py, driver tools/perf_newwl_v160.py, launchers perf_block.bat / '
                               'perf_new_block.bat unchanged, checked by tests/test_v170_kit_fq170.py). The optional historical block is '
                               'v1.6.3 (OWN-170-08, replacing v1.6.1), documented separately in tools/perf_protocol_v170_rev1_opt_v163.json. '
                               'No CFA/SEM workload is added to the timed set (thresholds and workloads are preserved; a SEM timing workload '
                               'would be a new protocol revision decided by the owner).'),
         'committed_before_any_candidate_measurement': True}
    m = copy.deepcopy(c['matched']); m['artifacts'] = ['v140', 'v150', 'v151', 'v170']; m['candidate'] = 'v170'
    n['matched'] = m
    bv = copy.deepcopy(c['baselines_verified'])
    bv['verified'] = ('retained unchanged from PERF163-REV-1 (re-verified 2026-12-22; first verified 2026-12-17): ' + bv['verified'])
    n['baselines_verified'] = bv
    n['candidate_artifact'] = {'label': 'v170', 'portable_zip': 'StatExplore-1.7.0-portable.zip (@@BUILD: the frozen final v1.7.0 portable)',
                               'portable_zip_sha256': '@@BUILD: candidate_SHA256SUMS.txt of the frozen v1.7.0 build',
                               'kit_zip': 'StatExplore-1.7.0-Acceptance-Kit.zip (@@BUILD)', 'kit_zip_sha256': '@@BUILD'}
    nw = copy.deepcopy(c['new_workloads'])
    nw['timed']['artifact'] = 'the frozen v1.7.0 candidate (tier B)'
    nw['driver_note'] = nw['driver_note'].replace("which must equal the v1.6.3 candidate's", "which must equal the v1.7.0 candidate's")
    assert "v1.7.0 candidate's" in nw['driver_note']
    nw.pop('aud162_impact', None)
    nw['v170_impact'] = ('v1.7.0 adds the CFA/SEM routes (lavaan / semTools in the bundled R library) and the internal v1.6.4 corrections '
                         '(AUD163-001 offset validation before normalisation, AUD163-002 fold-preserving instants); no matched harness '
                         'workload (tiers E / K / B) calls a SEM route or an offset-bearing date, so the timed workloads measure unchanged '
                         'code paths plus the larger runtime (R library size, start-up). No developer re-measure is claimed here.')
    n['new_workloads'] = nw
    n['optional_historical_block'] = {
        'status': "OPTIONAL (owner's choice; OWN-170-08 names v1.6.3; run PENDING OWNER CONFIRMATION AT EXECUTION, PERF170-C2); a SEPARATE "
                  'session with its own revision file tools/perf_protocol_v170_rev1_opt_v163.json; never part of the G4 gate, never combined '
                  'with the four-version session, no pass or flag transferred across builds',
        'file': 'tools/perf_protocol_v170_rev1_opt_v163.json',
        'baseline': 'v1.6.3 (OWN-170-08; replaces the v1.6.1 block of PERF161..163)',
        'artifacts': {'v163': dict(V163)},
        'switch_rule': 'switching the optional baseline away from v1.6.3 requires explicit owner confirmation before any session is initialised'}
    n['pending_owner_confirmations'] = [
        {'id': 'PERF170-C1', 'item': 'the final v1.7.0 portable (label v170) as the timing target (OWN-170-08; reconfirm on the frozen build hash before B0)',
         'status': 'DECIDED (OWN-170-08) - PENDING OWNER CONFIRMATION AT EXECUTION'},
        {'id': 'PERF170-C2', 'item': 'whether to run the optional historical v1.6.3 block (v1.6.3 vs v1.7.0, separate session)',
         'status': 'PENDING OWNER CONFIRMATION'}]
    sp = copy.deepcopy(c['session_plan'])
    sp['B0'] = ('init (owner computer, owner bundle Session_Init step, no timing): session <bundle>\\work\\G4_v170, 4 artifacts, '
                '--reps-per-block 7, --protocol-revision perf_protocol_v170_rev1.json; the harness prints the authoritative block estimate')
    sp['O1-O2'] = 'OPTIONAL v1.6.3 vs v1.7.0 matched session (2 artifacts, 10 repetitions per block, ~1.5 h each), only after PERF170-C2'
    sp['total'] = 'see attended_timing_v170'
    n['session_plan'] = sp
    t = copy.deepcopy(c['attended_timing_v163'])
    t['basis'] = ('carried over from attended_timing_v163 (no v1.6.x / v1.7.0 owner run exists; G4 PENDING_OWNER): the per-workload '
                  'estimates are unchanged (v170_impact); the larger portable (R additions) may lengthen staging and start-up slightly; B0 '
                  'on the owner computer prints the authoritative estimate and the first block rescales the rest')
    for w in t['windows']:
        w['steps'] = w['steps'].replace('official v1.6.2', 'official v1.6.3')
    t['optional'] = {'steps': 'O1-O2 optional v1.6.3 block (only after PERF170-C2)', 'estimate_h': [3.0, 3.0], 'windows': 2}
    t.pop('compared_with_v162_guide', None)
    n['attended_timing_v170'] = t
    n['gate_rule'] = c['gate_rule']
    o = copy.deepcopy(oc)
    o['id'] = 'PERF170-REV-1-OPT163'; o['date'] = '2026-12-24'
    o['decision'] = ("OPTIONAL historical v1.6.3 block (OWN-170-08, replacing the v1.6.1 block), against the final v1.7.0 candidate; "
                     "owner's choice, PENDING OWNER CONFIRMATION (PERF170-C2); switching the optional baseline requires owner confirmation")
    o['parent'] = 'PERF170-REV-1 (tools/perf_protocol_v170_rev1.json)'
    o['matched'] = {**oc['matched'], 'artifacts': ['v163', 'v170'], 'candidate': 'v170', 'primary': 'v163'}
    o['artifacts'] = {'v163': dict(V163)}
    o['rule'] = ('separate session (<bundle>\\work\\OPT_v163_v170); same harness, workloads, tiers, thresholds and LOADED rule as '
                 "PERF170-REV-1; reported separately as 'v1.7.0 vs v1.6.3 (optional)'; never a G4 gate input; nothing is transferred "
                 'between this session and the four-version session in either direction')
    for x in (n, o):
        assert not re.search(r'[A-Za-z]:[\\/]', json.dumps(x).replace('\\\\', '\\')), 'drive path in a protocol file'
    return json.dumps(n, indent=1) + '\n', json.dumps(o, indent=1) + '\n'


def main(argv) -> int:
    a, b = build()
    if '--check' in argv:
        ok = OUT.is_file() and OUT.read_text(encoding='utf-8') == a and OUT_OPT.is_file() and OUT_OPT.read_text(encoding='utf-8') == b
        print('PERF170 protocol files equal their regeneration' if ok else 'PERF170 protocol files STALE')
        return 0 if ok else 1
    OUT.write_bytes(a.encode('utf-8')); OUT_OPT.write_bytes(b.encode('utf-8'))
    print(OUT.name, hashlib.sha256(a.encode()).hexdigest()); print(OUT_OPT.name, hashlib.sha256(b.encode()).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
