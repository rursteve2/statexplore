"""Assemble the qualification runner folder 1.0.0-F190.0 (StatExplore v1.9.0).

    python mk_runner_f190.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq181 <tools/fq181 folder>]

Inherited body (as F181): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...), assembled by the UNCHANGED
tools/fq181/mk_runner_f181.py of this tree, then ported F181 -> F190 here. The only v1.8.1 binding value F190 needs, the sealed
SX-ACC-1.8.1-1 contract, is committed as tools/fq190/inherited/acceptance_f181.json and verified against its sealed SHA-256.
No added path depth: the F181 assembly runs directly in <out> and its folder is renamed (same length).

1. F181 assembly in <out>. 2. Renamed to <out>/StatExplore-1.9.0-Qualification-Runner; BINDING_F181.json is removed (its layout becomes
BINDING_F190.json); every other F151..F181 file stays byte-identical. 3. Adds the F190 overlay and contracts, the ported runner modules,
the stage inventory, binding_F190.diff, the restated SHA256SUMS.txt, an UNBOUND BINDING_F190.json and RUNNER_SHA256SUMS_F190_ASSEMBLY.txt.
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
import f190_rules as R  # noqa: E402
import port_f190  # noqa: E402

RUNNER_DIR = 'StatExplore-1.9.0-Qualification-Runner'
F181_RUNNER_DIR = 'StatExplore-1.8.1-Qualification-Runner'
OVERLAY = ['f190_rules.py', 'port_f190.py', 'mk_runner_f190.py', 'mk_offline_f190.py'] + \
    list(port_f190.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f190.json': 'contracts/offline_f190.json',
                     'contracts/review_expected_f190.json': 'contracts/review_expected_f190.json',
                     'inherited/acceptance_f181.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F190 = {
    'frozen_acceptance': 'SX-ACC-1.9.0-1 (the sealed SX-ACC-1.8.1-1 589 checks / 12 measurements + the case X190; real display; '
                         'N1 + V16 + W16 + X161 + X162 + X163 + S170 + X171 + X180 + P180 + X181 + X190)',
    'ata': f'adapter {R.ATA_REFERENCE["adapter"]} (candidate 1.9.0), {R.ATA_REFERENCE["contract"]} unchanged, runtime rule '
           f'{R.ATA_REFERENCE["runtime_rule"]} (+ pscl)',
    'ata_configured': 'configured adapter suite incl. the successor adapter tests (test_v0140); at least '
                      f'{R.ATA_REFERENCE["configured_inventory_min"]} testcases = the 514 of the accounted v1.8.1 configured run + {R.ATA_V0140_TESTCASES}',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F190.json',
}
NEW_STAGES_F190 = {
    'q2_v190_reference': {'rounds': ['Q2'], 'what': 'the comparisons with the independent reference values and the findings of the independent reviews of v1.9.0 (tests/test_v190_*'
                                                    '{reference, review} and test_v190_counts, _accuracy, _extensions) re-run under Q2 conditions '
                                                    '(contracts/source_suites_f190.json selection)'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f190_rules.suite_stage)'
                                     + ('; may be empty until merged' if s[5:] in R.PENDING_WS190 else '')
                                     + (f'; nested runner assembly, measured depth {R.STAGE_DEPTH[s]}' if s in R.STAGE_DEPTH else '')}
       for s in R.V190_STAGES},
}


def _fq181_mk_runner(fq181: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f181', fq181 / 'mk_runner_f181.py')
    m = importlib.util.module_from_spec(spec)
    sys.modules['mk_runner_f181'] = m
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq181: Path | None = None) -> dict:
    inv = _fq181_mk_runner(fq181 or port_f190.FQ181).stage_inventory()
    q1, q2 = list(inv['Q1']) + R.Q1_NEW_F190, list(inv['Q2']) + R.Q2_NEW_F190
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    stages.update({s: {'kind': 'rebound', 'change': ch} for s, ch in REBOUND_F190.items()})
    stages.update({s: {'kind': 'new', **v} for s, v in NEW_STAGES_F190.items()})
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v190_rev1.json (PERF190-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f190_offline.py + offline/SX190_Offline_Firewall.ps1 + Run_Offline_F190.cmd')
    lim, which = R.root_limit(q1 + q2)
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f181_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F181 Q2 list + q2_v190_reference; Q2 refuses unless the newest SX_F190_Q1_*.zip is the '
                              'pinned, reviewed archive (bind_f190.py evidence --after-review)',
            'host_path': {**inv['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'root_limit': lim, 'set_by': which},
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F181': len(q1) - len(inv['Q1']), 'Q2_new_over_F181': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """As F161..F181: runner.local_manifest() checks every file of SHA256SUMS.txt; the port rewrites runner.py, combined.py,
    ... again, so the list is restated for the assembled F190 files (history copy SHA256SUMS_F181.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F181.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows), encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F190.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq181', type=Path, default=port_f190.FQ181)
    a = ap.parse_args(argv)
    dest, base = a.out / RUNNER_DIR, a.out / F181_RUNNER_DIR
    for p in (dest, base):
        if p.exists():
            print(f'REFUSED[BINDING_MALFORMED] {p} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f181.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f181.json is not the sealed SX-ACC-1.8.1-1 contract'); return 1
    stale = port_f190.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F190 tools differ from their port: {stale}'); return 1
    if _fq181_mk_runner(a.fq181).main([str(a.zip), str(a.out)]) != 0:
        print('REFUSED: the F181 assembly failed (see above)'); return 1
    base.rename(dest)
    b181 = json.loads((dest / 'BINDING_F181.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F181.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    inv = stage_inventory(a.fq181)
    (dest / 'contracts' / 'stage_inventory_f190.json').write_text(json.dumps(inv, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    (dest / 'binding_F190.diff').write_text(port_f190.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f190.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F190.json').write_text(json.dumps(port_f190.make_binding(b181), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = [r for r in R.manifest_rows(dest) if r != R.MANIFEST_ASSEMBLY]
    (dest / R.MANIFEST_ASSEMBLY).write_text(''.join(f'{R.sha(dest / r)}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    s = inv['summary']
    print(f'ported F181 -> F190: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {s["Q1"]} stages (+{s["Q1_new_over_F181"]} over F181), '
          f'Q2 {s["Q2"]} (+{s["Q2_new_over_F181"]}); BINDING_F190.json UNBOUND; assembly manifest {R.MANIFEST_ASSEMBLY} '
          f'(the final {R.MANIFEST_FINAL} is written by bind_f190.py manifest after binding); runner root limit '
          f'{inv["host_path"]["root_limit"]} characters (set by {inv["host_path"]["set_by"]})')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
