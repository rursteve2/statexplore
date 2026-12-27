"""Assemble the qualification runner folder 1.0.0-F180.0 (StatExplore v1.8.0).

    python mk_runner_f180.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq171 <tools/fq171 folder>]

Inherited body (as F171): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...), assembled by the UNCHANGED
tools/fq171/mk_runner_f171.py of this tree, then ported F171 -> F180 here. The only v1.7.1 binding value F180 needs, the sealed
SX-ACC-1.7.1-1 contract, is committed as tools/fq180/inherited/acceptance_f171.json and verified against its sealed SHA-256.
No added path depth: the F171 assembly runs directly in <out> and its folder is renamed (same length).

1. F171 assembly in <out>. 2. Renamed to <out>/StatExplore-1.8.0-Qualification-Runner; BINDING_F171.json is removed (its layout becomes
BINDING_F180.json); every other F151..F171 file stays byte-identical. 3. Adds the F180 overlay and contracts, the ported runner modules,
the stage inventory, binding_F180.diff, the restated SHA256SUMS.txt, an UNBOUND BINDING_F180.json and RUNNER_SHA256SUMS_F180_ASSEMBLY.txt.
4. Refuses when an output folder exists. Deterministic (LF, sorted keys).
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
import f180_rules as R  # noqa: E402
import port_f180  # noqa: E402

RUNNER_DIR = 'StatExplore-1.8.0-Qualification-Runner'
F171_RUNNER_DIR = 'StatExplore-1.7.1-Qualification-Runner'
OVERLAY = ['f180_rules.py', 'port_f180.py', 'mk_runner_f180.py', 'mk_offline_rehearsal_f180.py', 'mk_offline_f180.py', 'review_gate_f180.py',
           'plugins/xfail_roster_f180.py'] + \
    list(port_f180.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f180.json': 'contracts/offline_f180.json',
                     'contracts/review_expected_f180.json': 'contracts/review_expected_f180.json',
                     'inherited/acceptance_f171.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F180 = {
    'frozen_acceptance': 'SX-ACC-1.8.0-1 (the sealed SX-ACC-1.7.1-1 551 checks / 12 measurements + the meta-analysis cases X180 and P180; real display; '
                         'N1 + V16 + W16 + X161 + X162 + X163 + S170 + X171 + X180 + P180)',
    'ata': f'adapter {R.ATA_REFERENCE["adapter"]} (candidate 1.8.0), {R.ATA_REFERENCE["contract"]} unchanged, runtime rule '
           f'{R.ATA_REFERENCE["runtime_rule"]} (+ metafor and its four dependencies)',
    'ata_configured': 'configured adapter suite incl. the successor adapter tests (test_v0130); at least '
                      f'{R.ATA_REFERENCE["configured_inventory_min"]} testcases = the 500 of the accounted v1.7.1 configured run + {R.ATA_V0130_TESTCASES}',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F180.json',
}
NEW_STAGES_F180 = {
    'q2_v180_meta': {'rounds': ['Q2'], 'what': 'the meta-analysis tests (tests/test_v180_meta*.py: independent references, page, plots, teaching, exports) '
                                               're-run under Q2 conditions (contracts/source_suites_f180.json selection)'},
    'q2_v180_fix': {'rounds': ['Q2'], 'what': 'the corrections of v1.7.1 findings (tests/test_v180_fix*.py) re-run under Q2 conditions'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f180_rules.suite_stage)'
                                     + ('; may be empty until merged' if s[5:] in R.PENDING_WS180 else '')
                                     + (f'; nested runner assembly, measured depth {R.STAGE_DEPTH[s]}' if s in R.STAGE_DEPTH else '')}
       for s in R.V180_STAGES},
}


def _fq171_mk_runner(fq171: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f171', fq171 / 'mk_runner_f171.py')
    m = importlib.util.module_from_spec(spec)
    sys.modules['mk_runner_f171'] = m
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq171: Path | None = None) -> dict:
    inv = _fq171_mk_runner(fq171 or port_f180.FQ171).stage_inventory()
    q1, q2 = list(inv['Q1']) + R.Q1_NEW_F180, list(inv['Q2']) + R.Q2_NEW_F180
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    stages.update({s: {'kind': 'rebound', 'change': ch} for s, ch in REBOUND_F180.items()})
    stages.update({s: {'kind': 'new', **v} for s, v in NEW_STAGES_F180.items()})
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v180_rev1.json (PERF180-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f180_offline.py + offline/SX180_Offline_Firewall.ps1 + Run_Offline_F180.cmd')
    lim, which = R.root_limit(q1 + q2)
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f171_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F171 Q2 list + q2_v180_meta + q2_v180_fix; Q2 refuses unless the newest SX_F180_Q1_*.zip is the '
                              'pinned, reviewed archive (bind_f180.py evidence --after-review)',
            'host_path': {**inv['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'root_limit': lim, 'set_by': which},
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F171': len(q1) - len(inv['Q1']), 'Q2_new_over_F171': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """As F161..F171: runner.local_manifest() checks every file of SHA256SUMS.txt; the port rewrites runner.py, combined.py,
    ... again, so the list is restated for the assembled F180 files (history copy SHA256SUMS_F171.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F171.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows), encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F180.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq171', type=Path, default=port_f180.FQ171)
    a = ap.parse_args(argv)
    dest, base = a.out / RUNNER_DIR, a.out / F171_RUNNER_DIR
    for p in (dest, base):
        if p.exists():
            print(f'REFUSED[BINDING_MALFORMED] {p} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f171.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f171.json is not the sealed SX-ACC-1.7.1-1 contract'); return 1
    stale = port_f180.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F180 tools differ from their port: {stale}'); return 1
    if _fq171_mk_runner(a.fq171).main([str(a.zip), str(a.out)]) != 0:
        print('REFUSED: the F171 assembly failed (see above)'); return 1
    base.rename(dest)
    b171 = json.loads((dest / 'BINDING_F171.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F171.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    inv = stage_inventory(a.fq171)
    (dest / 'contracts' / 'stage_inventory_f180.json').write_text(json.dumps(inv, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    (dest / 'binding_F180.diff').write_text(port_f180.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f180.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F180.json').write_text(json.dumps(port_f180.make_binding(b171), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = [r for r in R.manifest_rows(dest) if r != R.MANIFEST_ASSEMBLY]
    (dest / R.MANIFEST_ASSEMBLY).write_text(''.join(f'{R.sha(dest / r)}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    s = inv['summary']
    print(f'ported F171 -> F180: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {s["Q1"]} stages (+{s["Q1_new_over_F171"]} over F171), '
          f'Q2 {s["Q2"]} (+{s["Q2_new_over_F171"]}); BINDING_F180.json UNBOUND; assembly manifest {R.MANIFEST_ASSEMBLY} '
          f'(the final {R.MANIFEST_FINAL} is written by bind_f180.py manifest after binding); runner root limit '
          f'{inv["host_path"]["root_limit"]} characters (set by {inv["host_path"]["set_by"]})')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
