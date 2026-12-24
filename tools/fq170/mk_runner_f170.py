"""Assemble the qualification runner folder 1.0.0-F170.0 (StatExplore v1.7.0 CFA/SEM candidate).

    python mk_runner_f170.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq163 <tools/fq163 folder>]

Inherited body (as F163): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...) that F160..F163 were built
from, assembled by the UNCHANGED tools/fq163/mk_runner_f163.py of this tree (published body + F160 / F161 / F162 / F163
overlays and ports), then ported F163 -> F170 here. The only v1.6.3 binding value F170 needs, the sealed SX-ACC-1.6.3-1
contract, is committed as tools/fq170/inherited/acceptance_f163.json and verified against its sealed SHA-256.

FREEZE163-02 (flatter assembly, measured): the predecessor assembly runs in the scratch folder <out>\\_a (3 characters
instead of the 15 of an `_f163_assembly\\` level), so F170 adds 3 characters to the measured 224 of the F163 assembly
(the inherited F162 / F161 / F160 nesting inside mk_runner_f163 is history and unchanged). Measured with
f170_root.measure_assembly: see f170_rules.STAGE_DEPTH['v170_kit'] and docs/v1.7.0/WS_KIT_NOTES.md.

1. F163 assembly in <out>\\_a (refused unless the ZIP is the official one).
2. Moved to <out>/StatExplore-1.7.0-Qualification-Runner; the unbound F163 skeleton BINDING_F163.json is removed (its layout
   becomes BINDING_F170.json); every other F151..F163 file stays byte-identical.
3. Adds the F170 overlay (f170_rules.py, the v1.6.4 successor modules f170_root.py / f170_proc.py unchanged, port_f170.py,
   this file, the generated F170 developer tools, the offline stage, contracts/offline_f170.json, contracts/acceptance_f163.json
   = the sealed inherited contract) and writes contracts/stage_inventory_f170.json, binding_F170.diff, the ported runner
   modules (runner.command -> f170_proc.run_tree; f170.stage_loop; f170_proc.seal_evidence; per-stage root rule), the
   restated SHA256SUMS.txt (history SHA256SUMS_F163.txt), an UNBOUND BINDING_F170.json and RUNNER_SHA256SUMS_F170_ASSEMBLY.txt.
4. Refuses when the output folder exists. Deterministic (LF, sorted keys).
Host path: the bound runner runs from a root that satisfies f170_rules.root_problem for the planned stages (Q1 limit =
f170_rules.root_limit(...)); assemble anywhere short, then move the folder's CONTENTS unchanged (target f170_rules.TARGET_ROOT).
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
import f170_rules as R  # noqa: E402
import port_f170  # noqa: E402

RUNNER_DIR = 'StatExplore-1.7.0-Qualification-Runner'
F163_RUNNER_DIR = 'StatExplore-1.6.3-Qualification-Runner'
SCRATCH = '_a'                         # FREEZE163-02: flatter than an `_f163_assembly` level (measured, see STAGE_DEPTH)
OVERLAY = ['f170_rules.py', 'f170_root.py', 'f170_proc.py', 'port_f170.py', 'mk_runner_f170.py', 'mk_offline_rehearsal_f170.py',
           'mk_offline_f170.py'] + list(port_f170.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f170.json': 'contracts/offline_f170.json',
                     'inherited/acceptance_f163.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F170 = {
    'frozen_acceptance': 'SX-ACC-1.7.0-1 (the sealed SX-ACC-1.6.3-1 509 checks / 12 measurements + the CFA/SEM case S170; real display; '
                         'N1 + V16 + W16 + X161 + X162 + X163 + S170)',
    'ata': f'adapter {R.ATA_REFERENCE["adapter"]} (candidate 1.7.0), {R.ATA_REFERENCE["contract"]} = ATA-CONTRACT-1.10.0 preserved + '
           f'the SEM capture cases, runtime rule {R.ATA_REFERENCE["runtime_rule"]}',
    'ata_configured': 'configured adapter suite incl. the successor adapter tests (test_v0120); at least 492 testcases = the 471 of the accounted v1.6.3 configured run + 21',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F170.json',
}
NEW_STAGES_F170 = {
    'q2_v164_aud163': {'rounds': ['Q2'], 'what': 'the AUD163-001 / AUD163-002 correction regressions (tests/test_v164_aud163*.py) re-run under Q2 '
                                                 'conditions (contracts/source_suites_f170.json selection)'},
    'q2_v170_oracle': {'rounds': ['Q2'], 'what': 'the independent numerical CFA/SEM suites (tests/test_v170_oracle*.py, tests/test_v170_cfa_oracle*.py) '
                                                 're-run under Q2 conditions'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f170_rules.suite_stage)'
                                     + ('; may be empty until merged' if s[5:] in R.PENDING_WS170 else '')
                                     + (f'; nested runner assembly, measured depth {R.STAGE_DEPTH[s]}' if s in R.STAGE_DEPTH else '')}
       for s in R.V164_STAGES + R.V170_STAGES},
}


def _fq163_mk_runner(fq163: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f163', fq163 / 'mk_runner_f163.py')
    m = importlib.util.module_from_spec(spec)
    sys.modules['mk_runner_f163'] = m
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq163: Path | None = None) -> dict:
    fq163 = fq163 or port_f170.FQ163
    MR = _fq163_mk_runner(fq163)
    fq162 = fq163.parent / 'fq162' if (fq163.parent / 'fq162' / 'mk_runner_f162.py').is_file() else fq163
    inv = MR.stage_inventory(fq162)
    q1 = list(inv['Q1']) + R.Q1_NEW_F170
    q2 = list(inv['Q2']) + R.Q2_NEW_F170
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    for s, ch in REBOUND_F170.items():
        stages[s] = {'kind': 'rebound', 'change': ch}
    for s, v in NEW_STAGES_F170.items():
        stages[s] = {'kind': 'new', **v}
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v170_rev1.json (PERF170-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f170_offline.py + offline/SX170_Offline_Firewall.ps1 + Run_Offline_F170.cmd')
    lim, which = R.root_limit(q1 + q2)
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f163_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F163 Q2 list + q2_v164_aud163 + q2_v170_oracle; Q2 refuses unless the newest SX_F170_Q1_*.zip is the '
                              'pinned, reviewed archive (bind_f170.py evidence --after-review)',
            'host_path': {'stage_depth': dict(R.STAGE_DEPTH), 'root_limit': lim, 'set_by': which, 'general_root_max': R.GENERAL_ROOT_MAX,
                          'rule': 'FREEZE163-02 successor (f170_root.root_problem): prefix(root) + depth <= 259 per planned stage'},
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F163': len(q1) - len(inv['Q1']), 'Q2_new_over_F163': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """As F161..F163: runner.local_manifest() checks every file of SHA256SUMS.txt; the port rewrites runner.py, combined.py,
    ... again, so the list is restated for the assembled F170 files (history copy SHA256SUMS_F163.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F163.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows),
                 encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F170.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq163', type=Path, default=port_f170.FQ163)
    a = ap.parse_args(argv)
    dest = a.out / RUNNER_DIR
    if dest.exists():
        print(f'REFUSED[BINDING_MALFORMED] {dest} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f163.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f163.json is not the sealed SX-ACC-1.6.3-1 contract'); return 1
    stale = port_f170.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F170 tools differ from their port: {stale}'); return 1
    tmp = a.out / SCRATCH
    if tmp.exists():
        print(f'REFUSED[BINDING_MALFORMED] {tmp} exists (remove the scratch folder of an interrupted assembly)'); return 1
    if _fq163_mk_runner(a.fq163).main([str(a.zip), str(tmp)]) != 0:
        print('REFUSED: the F163 assembly failed (see above)'); return 1
    shutil.move(str(tmp / F163_RUNNER_DIR), str(dest)); shutil.rmtree(tmp)
    b163 = json.loads((dest / 'BINDING_F163.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F163.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    (dest / 'contracts' / 'stage_inventory_f170.json').write_text(json.dumps(stage_inventory(a.fq163), indent=1, sort_keys=True) + '\n',
                                                                   encoding='utf-8', newline='\n')
    (dest / 'binding_F170.diff').write_text(port_f170.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f170.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F170.json').write_text(json.dumps(port_f170.make_binding(b163), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = [r for r in R.manifest_rows(dest) if r != R.MANIFEST_ASSEMBLY]
    (dest / R.MANIFEST_ASSEMBLY).write_text(''.join(f'{R.sha(dest / r)}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    inv = stage_inventory(a.fq163)
    s = inv['summary']
    print(f'ported F163 -> F170: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {s["Q1"]} stages (+{s["Q1_new_over_F163"]} over F163), '
          f'Q2 {s["Q2"]} (+{s["Q2_new_over_F163"]}); BINDING_F170.json UNBOUND; assembly manifest {R.MANIFEST_ASSEMBLY} '
          f'(the final {R.MANIFEST_FINAL} is written by bind_f170.py manifest after binding); runner root limit '
          f'{inv["host_path"]["root_limit"]} characters (set by {inv["host_path"]["set_by"]})')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
