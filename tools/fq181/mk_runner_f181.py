"""Assemble the qualification runner folder 1.0.0-F181.0 (StatExplore v1.8.1).

    python mk_runner_f181.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq180 <tools/fq180 folder>]

Inherited body (as F180): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...), assembled by the UNCHANGED
tools/fq180/mk_runner_f180.py of this tree, then ported F180 -> F181 here. The only v1.8.0 binding value F181 needs, the sealed
SX-ACC-1.8.0-1 contract, is committed as tools/fq181/inherited/acceptance_f180.json and verified against its sealed SHA-256.
No added path depth: the F180 assembly runs directly in <out> and its folder is renamed (same length).

1. F180 assembly in <out>. 2. Renamed to <out>/StatExplore-1.8.1-Qualification-Runner; BINDING_F180.json is removed (its layout becomes
BINDING_F181.json); every other F151..F180 file stays byte-identical. 3. Adds the F181 overlay and contracts, the ported runner modules,
the stage inventory, binding_F181.diff, the restated SHA256SUMS.txt, an UNBOUND BINDING_F181.json and RUNNER_SHA256SUMS_F181_ASSEMBLY.txt.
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
import f181_rules as R  # noqa: E402
import port_f181  # noqa: E402

RUNNER_DIR = 'StatExplore-1.8.1-Qualification-Runner'
F180_RUNNER_DIR = 'StatExplore-1.8.0-Qualification-Runner'
OVERLAY = ['f181_rules.py', 'port_f181.py', 'mk_runner_f181.py', 'mk_offline_f181.py'] + \
    list(port_f181.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f181.json': 'contracts/offline_f181.json',
                     'contracts/review_expected_f181.json': 'contracts/review_expected_f181.json',
                     'inherited/acceptance_f180.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F181 = {
    'frozen_acceptance': 'SX-ACC-1.8.1-1 (the sealed SX-ACC-1.8.0-1 581 checks / 12 measurements + the corrective case X181; real display; '
                         'N1 + V16 + W16 + X161 + X162 + X163 + S170 + X171 + X180 + P180 + X181)',
    'ata': f'adapter {R.ATA_REFERENCE["adapter"]} (candidate 1.8.1), {R.ATA_REFERENCE["contract"]} unchanged, runtime rule '
           f'{R.ATA_REFERENCE["runtime_rule"]} unchanged',
    'ata_configured': 'configured adapter suite incl. the successor adapter tests (test_v0131); at least '
                      f'{R.ATA_REFERENCE["configured_inventory_min"]} testcases = the 508 of the accounted v1.8.0 configured run + {R.ATA_V0131_TESTCASES}',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F181.json',
}
NEW_STAGES_F181 = {
    'q2_v181_audit': {'rounds': ['Q2'], 'what': 'the corrections of the independent review of v1.8.0 (tests/test_v181_audit, _gui, _layout) re-run under Q2 conditions '
                                                '(contracts/source_suites_f181.json selection)'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f181_rules.suite_stage)'
                                     + ('; may be empty until merged' if s[5:] in R.PENDING_WS181 else '')
                                     + (f'; nested runner assembly, measured depth {R.STAGE_DEPTH[s]}' if s in R.STAGE_DEPTH else '')}
       for s in R.V181_STAGES},
}


def _fq180_mk_runner(fq180: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f180', fq180 / 'mk_runner_f180.py')
    m = importlib.util.module_from_spec(spec)
    sys.modules['mk_runner_f180'] = m
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq180: Path | None = None) -> dict:
    inv = _fq180_mk_runner(fq180 or port_f181.FQ180).stage_inventory()
    q1, q2 = list(inv['Q1']) + R.Q1_NEW_F181, list(inv['Q2']) + R.Q2_NEW_F181
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    stages.update({s: {'kind': 'rebound', 'change': ch} for s, ch in REBOUND_F181.items()})
    stages.update({s: {'kind': 'new', **v} for s, v in NEW_STAGES_F181.items()})
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v181_rev1.json (PERF181-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f181_offline.py + offline/SX181_Offline_Firewall.ps1 + Run_Offline_F181.cmd')
    lim, which = R.root_limit(q1 + q2)
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f180_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F180 Q2 list + q2_v181_audit; Q2 refuses unless the newest SX_F181_Q1_*.zip is the '
                              'pinned, reviewed archive (bind_f181.py evidence --after-review)',
            'host_path': {**inv['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'root_limit': lim, 'set_by': which},
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F180': len(q1) - len(inv['Q1']), 'Q2_new_over_F180': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """As F161..F180: runner.local_manifest() checks every file of SHA256SUMS.txt; the port rewrites runner.py, combined.py,
    ... again, so the list is restated for the assembled F181 files (history copy SHA256SUMS_F180.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F180.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows), encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F181.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq180', type=Path, default=port_f181.FQ180)
    a = ap.parse_args(argv)
    dest, base = a.out / RUNNER_DIR, a.out / F180_RUNNER_DIR
    for p in (dest, base):
        if p.exists():
            print(f'REFUSED[BINDING_MALFORMED] {p} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f180.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f180.json is not the sealed SX-ACC-1.8.0-1 contract'); return 1
    stale = port_f181.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F181 tools differ from their port: {stale}'); return 1
    if _fq180_mk_runner(a.fq180).main([str(a.zip), str(a.out)]) != 0:
        print('REFUSED: the F180 assembly failed (see above)'); return 1
    base.rename(dest)
    b180 = json.loads((dest / 'BINDING_F180.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F180.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    inv = stage_inventory(a.fq180)
    (dest / 'contracts' / 'stage_inventory_f181.json').write_text(json.dumps(inv, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    (dest / 'binding_F181.diff').write_text(port_f181.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f181.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F181.json').write_text(json.dumps(port_f181.make_binding(b180), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = [r for r in R.manifest_rows(dest) if r != R.MANIFEST_ASSEMBLY]
    (dest / R.MANIFEST_ASSEMBLY).write_text(''.join(f'{R.sha(dest / r)}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    s = inv['summary']
    print(f'ported F180 -> F181: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {s["Q1"]} stages (+{s["Q1_new_over_F180"]} over F180), '
          f'Q2 {s["Q2"]} (+{s["Q2_new_over_F180"]}); BINDING_F181.json UNBOUND; assembly manifest {R.MANIFEST_ASSEMBLY} '
          f'(the final {R.MANIFEST_FINAL} is written by bind_f181.py manifest after binding); runner root limit '
          f'{inv["host_path"]["root_limit"]} characters (set by {inv["host_path"]["set_by"]})')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
