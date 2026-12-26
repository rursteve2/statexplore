"""Assemble the qualification runner folder 1.0.0-F171.0 (StatExplore v1.7.1 corrective).

    python mk_runner_f171.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq170 <tools/fq170 folder>]

Inherited body (as F170): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...), assembled by the UNCHANGED
tools/fq170/mk_runner_f170.py of this tree (published body + F160 .. F170 overlays and ports), then ported F170 -> F171 here.
The only v1.7.0 binding value F171 needs, the sealed SX-ACC-1.7.0-1 contract, is committed as
tools/fq171/inherited/acceptance_f170.json and verified against its sealed SHA-256.

No added path depth (FREEZE163-02): the F170 assembly runs directly in <out>, not in a scratch level below it, and its folder
is renamed (StatExplore-1.7.0-... and StatExplore-1.7.1-... have the same length). The deepest path is therefore the
measured 227 characters of the F170 assembly (f171_rules.STAGE_DEPTH['v171_kit']; measured by tests/test_v171_kit_fq171.py).

1. F170 assembly in <out> (refused unless the ZIP is the official one).
2. Renamed to <out>/StatExplore-1.7.1-Qualification-Runner; the unbound F170 skeleton BINDING_F170.json is removed (its
   layout becomes BINDING_F171.json); every other F151..F170 file stays byte-identical.
3. Adds the F171 overlay, contracts/offline_f171.json and the sealed inherited contract; writes the stage inventory,
   binding_F171.diff, the ported runner modules, the restated SHA256SUMS.txt (history SHA256SUMS_F170.txt), an UNBOUND
   BINDING_F171.json and RUNNER_SHA256SUMS_F171_ASSEMBLY.txt.
4. Refuses when an output folder exists. Deterministic (LF, sorted keys).
Host path: the bound runner runs from a root that satisfies f171_rules.root_problem for the planned stages; assemble anywhere
short, then move the folder's CONTENTS unchanged (target f171_rules.TARGET_ROOT).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import f171_rules as R  # noqa: E402
import port_f171  # noqa: E402

RUNNER_DIR = 'StatExplore-1.7.1-Qualification-Runner'
F170_RUNNER_DIR = 'StatExplore-1.7.0-Qualification-Runner'
OVERLAY = ['f171_rules.py', 'port_f171.py', 'mk_runner_f171.py', 'mk_offline_rehearsal_f171.py', 'mk_offline_f171.py', 'review_gate_f171.py',
           'plugins/xfail_roster_f171.py'] + \
    list(port_f171.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f171.json': 'contracts/offline_f171.json',
                     'contracts/review_expected_f171.json': 'contracts/review_expected_f171.json',
                     'inherited/acceptance_f170.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F171 = {
    'frozen_acceptance': 'SX-ACC-1.7.1-1 (the sealed SX-ACC-1.7.0-1 532 checks / 12 measurements + the corrective case X171; real display; '
                         'N1 + V16 + W16 + X161 + X162 + X163 + S170 + X171)',
    'ata': f'adapter {R.ATA_REFERENCE["adapter"]} (candidate 1.7.1), {R.ATA_REFERENCE["contract"]} unchanged, runtime rule '
           f'{R.ATA_REFERENCE["runtime_rule"]} unchanged',
    'ata_configured': 'configured adapter suite incl. the successor adapter tests (test_v0121); at least 500 testcases = the 492 of the '
                      'accounted v1.7.0 configured run + 8',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F171.json',
}
NEW_STAGES_F171 = {
    'q2_v171_pre': {'rounds': ['Q2'], 'what': 'the AUD170-001 / AUD170-002 correction regressions (tests/test_v171_pre*.py) re-run under Q2 '
                                              'conditions (contracts/source_suites_f171.json selection)'},
    'q2_v171_num': {'rounds': ['Q2'], 'what': 'the independent numerical references of v1.7.1 (tests/test_v171_num*.py) re-run under Q2 conditions'},
    'q2_v171_stop': {'rounds': ['Q2'], 'what': 'the Stop life cycle (with real R) and large-diagram suites (tests/test_v171_stop*.py) re-run under Q2 conditions'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f171_rules.suite_stage)'
                                     + ('; may be empty until merged' if s[5:] in R.PENDING_WS171 else '')
                                     + (f'; nested runner assembly, measured depth {R.STAGE_DEPTH[s]}' if s in R.STAGE_DEPTH else '')}
       for s in R.V171_STAGES},
}


def _fq170_mk_runner(fq170: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f170', fq170 / 'mk_runner_f170.py')
    m = importlib.util.module_from_spec(spec)
    sys.modules['mk_runner_f170'] = m
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq170: Path | None = None) -> dict:
    inv = _fq170_mk_runner(fq170 or port_f171.FQ170).stage_inventory()
    q1, q2 = list(inv['Q1']) + R.Q1_NEW_F171, list(inv['Q2']) + R.Q2_NEW_F171
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    stages.update({s: {'kind': 'rebound', 'change': ch} for s, ch in REBOUND_F171.items()})
    stages.update({s: {'kind': 'new', **v} for s, v in NEW_STAGES_F171.items()})
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v171_rev1.json (PERF171-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f171_offline.py + offline/SX171_Offline_Firewall.ps1 + Run_Offline_F171.cmd')
    lim, which = R.root_limit(q1 + q2)
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f170_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F170 Q2 list + q2_v171_pre + q2_v171_num + q2_v171_stop; Q2 refuses unless the newest SX_F171_Q1_*.zip is the '
                              'pinned, reviewed archive (bind_f171.py evidence --after-review)',
            'host_path': {**inv['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'root_limit': lim, 'set_by': which},
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F170': len(q1) - len(inv['Q1']), 'Q2_new_over_F170': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """As F161..F170: runner.local_manifest() checks every file of SHA256SUMS.txt; the port rewrites runner.py, combined.py,
    ... again, so the list is restated for the assembled F171 files (history copy SHA256SUMS_F170.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F170.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows), encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F171.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq170', type=Path, default=port_f171.FQ170)
    a = ap.parse_args(argv)
    dest, base = a.out / RUNNER_DIR, a.out / F170_RUNNER_DIR
    for p in (dest, base):
        if p.exists():
            print(f'REFUSED[BINDING_MALFORMED] {p} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f170.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f170.json is not the sealed SX-ACC-1.7.0-1 contract'); return 1
    stale = port_f171.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F171 tools differ from their port: {stale}'); return 1
    if _fq170_mk_runner(a.fq170).main([str(a.zip), str(a.out)]) != 0:
        print('REFUSED: the F170 assembly failed (see above)'); return 1
    base.rename(dest)
    b170 = json.loads((dest / 'BINDING_F170.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F170.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    inv = stage_inventory(a.fq170)
    (dest / 'contracts' / 'stage_inventory_f171.json').write_text(json.dumps(inv, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    (dest / 'binding_F171.diff').write_text(port_f171.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f171.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F171.json').write_text(json.dumps(port_f171.make_binding(b170), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = [r for r in R.manifest_rows(dest) if r != R.MANIFEST_ASSEMBLY]
    (dest / R.MANIFEST_ASSEMBLY).write_text(''.join(f'{R.sha(dest / r)}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    s = inv['summary']
    print(f'ported F170 -> F171: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {s["Q1"]} stages (+{s["Q1_new_over_F170"]} over F170), '
          f'Q2 {s["Q2"]} (+{s["Q2_new_over_F170"]}); BINDING_F171.json UNBOUND; assembly manifest {R.MANIFEST_ASSEMBLY} '
          f'(the final {R.MANIFEST_FINAL} is written by bind_f171.py manifest after binding); runner root limit '
          f'{inv["host_path"]["root_limit"]} characters (set by {inv["host_path"]["set_by"]})')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
