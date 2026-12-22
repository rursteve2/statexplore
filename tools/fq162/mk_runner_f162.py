"""Assemble the qualification runner folder 1.0.0-F162.0 (StatExplore v1.6.2 corrective).

    python mk_runner_f162.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq161 <tools/fq161 folder>]

Inherited body (as F161): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...) that F160 / F161 were built
from, assembled by the UNCHANGED tools/fq161/mk_runner_f161.py of this tree (published body + F160 overlay / port +
F161 overlay / port, itself via the unchanged tools/fq160/mk_runner.py), then ported F161 -> F162 here. Not the
privacy derivative and not the private bound v1.6.1 runner: the only v1.6.1 binding value F162 needs, the sealed
SX-ACC-1.6.1-1 contract, is committed as tools/fq162/inherited/acceptance_f161.json and verified against its sealed
SHA-256 (it is also byte-identical to its regeneration from e23cff2:src/statexplore/acceptance/contract.py).

1. F161 assembly in a scratch folder next to the output (refused unless the ZIP is the official one).
2. Moved to <out>/StatExplore-1.6.2-Qualification-Runner; the unbound F161 skeleton BINDING_F161.json is removed (its
   layout becomes BINDING_F162.json); the F161 assembly manifest RUNNER_SHA256SUMS_F161.txt stays (history) - every
   other F151 / F160 / F161 file stays byte-identical.
3. Adds the F162 overlay (f162_rules.py, port_f162.py, this file, the generated F162 developer tools, the offline stage,
   contracts/offline_f162.json, contracts/acceptance_f161.json = the sealed inherited contract) and writes
   contracts/stage_inventory_f162.json, binding_F162.diff (review diff F161 -> F162), the ported runner modules, the
   restated SHA256SUMS.txt (history SHA256SUMS_F161.txt), an UNBOUND BINDING_F162.json and the ASSEMBLY manifest
   RUNNER_SHA256SUMS_F162_ASSEMBLY.txt. The FINAL manifest RUNNER_SHA256SUMS_F162.txt does not exist yet: it is written
   by `bind_f162.py manifest` after binding / sealing and verified by `bind_f162.py preflight` (audit finding on
   RUNNER_SHA256SUMS_F161.txt, which was written here at assembly and then contradicted by the bound BINDING_F161.json
   and contracts/offline_f161.json).
4. Refuses when the output folder exists (a runner copy is bound once). Deterministic (LF, sorted keys).
Long-path rule (unchanged): run the bound runner from a root of at most f162_rules.ROOT_MAX_CHARS characters (combined.py
refuses otherwise); assemble anywhere, then move the folder's CONTENTS unchanged to e.g. E:\\sx162fq.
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
import f162_rules as R  # noqa: E402
import port_f162  # noqa: E402

RUNNER_DIR = 'StatExplore-1.6.2-Qualification-Runner'
F161_RUNNER_DIR = 'StatExplore-1.6.1-Qualification-Runner'
OVERLAY = ['f162_rules.py', 'port_f162.py', 'mk_runner_f162.py', 'mk_offline_rehearsal_f162.py'] + list(port_f162.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f162.json': 'contracts/offline_f162.json',
                     'inherited/acceptance_f161.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F162 = {
    'frozen_acceptance': 'SX-ACC-1.6.2-1 (502 checks / 12 measurements = the sealed SX-ACC-1.6.1-1 495 / 12 + X162 7; real display; N1 + V16 + W16 + X161 + X162)',
    'ata': 'adapter 0.11.2 (candidate 1.6.2), ATA-CONTRACT-1.10.0 unchanged, 51 cases, 2 refusals, 32 A3 routes, 55 anchors, CANDIDATE_INVENTORY_1.6.0',
    'ata_configured': 'configured adapter suite incl. the 0.11.2 tests; at least the 455 testcases of the accounted v1.6.1 configured run',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F162.json',
}
NEW_STAGES_F162 = {
    'q2_v162_aud161': {'rounds': ['Q2'], 'what': 'the AUD161-001 / G5-04 regression file(s) (tests/test_v162_aud161*.py) re-run under Q2 conditions (contracts/source_suites_f162.json selection)'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f162_rules.suite_stage)' + ('; may be empty until merged' if s[5:] in R.PENDING_WS162 else '')}
       for s in R.V162_STAGES},
}


def _fq161_mk_runner(fq161: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f161', fq161 / 'mk_runner_f161.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq161: Path | None = None) -> dict:
    fq161 = fq161 or port_f162.FQ161
    inv = _fq161_mk_runner(fq161).stage_inventory(fq161.parent / 'fq160' if (fq161.parent / 'fq160' / 'mk_runner.py').is_file() else None)
    q1 = list(inv['Q1']) + R.Q1_NEW_F162
    q2 = list(inv['Q2']) + R.Q2_NEW_F162
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    for s, ch in REBOUND_F162.items():
        stages[s] = {'kind': 'rebound', 'change': ch}
    for s, v in NEW_STAGES_F162.items():
        stages[s] = {'kind': 'new', **v}
    stages['v161_pf019'] = {**stages['v161_pf019'], 'f162_note': 'F162 file rule: + tests/test_v161_pf0191.py (added after the v1.6.1 build, a0d69ea4; FREEZE162-01)'}
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v162_rev1.json (PERF162-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f162_offline.py + offline/SX162_Offline_Firewall.ps1 + Run_Offline_F162.cmd')
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f161_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F161 Q2 list + q2_v162_aud161; Q2 refuses unless the newest SX_F162_Q1_*.zip is the pinned, reviewed archive (bind_f162.py evidence --after-review)',
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F161': len(q1) - len(inv['Q1']), 'Q2_new_over_F161': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """As F161 (defect 9 of the v1.6.0 freeze): runner.local_manifest() checks every file of SHA256SUMS.txt; the port
    rewrites runner.py, combined.py, ... again, so the list is restated for the assembled F162 files (history copy
    SHA256SUMS_F161.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F161.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows),
                 encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F162.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq161', type=Path, default=port_f162.FQ161)
    a = ap.parse_args(argv)
    dest = a.out / RUNNER_DIR
    if dest.exists():
        print(f'REFUSED[BINDING_MALFORMED] {dest} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f161.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f161.json is not the sealed SX-ACC-1.6.1-1 contract'); return 1
    stale = port_f162.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F162 tools differ from their port: {stale}'); return 1
    tmp = a.out / '_f161_assembly'
    if tmp.exists():
        print(f'REFUSED[BINDING_MALFORMED] {tmp} exists (remove the scratch folder of an interrupted assembly)'); return 1
    if _fq161_mk_runner(a.fq161).main([str(a.zip), str(tmp)]) != 0:
        print('REFUSED: the F161 assembly failed (see above)'); return 1
    shutil.move(str(tmp / F161_RUNNER_DIR), str(dest)); shutil.rmtree(tmp)
    b161 = json.loads((dest / 'BINDING_F161.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F161.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    (dest / 'contracts' / 'stage_inventory_f162.json').write_text(json.dumps(stage_inventory(a.fq161), indent=1, sort_keys=True) + '\n',
                                                                   encoding='utf-8', newline='\n')
    (dest / 'binding_F162.diff').write_text(port_f162.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f162.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F162.json').write_text(json.dumps(port_f162.make_binding(b161), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = [r for r in R.manifest_rows(dest) if r != R.MANIFEST_ASSEMBLY]
    (dest / R.MANIFEST_ASSEMBLY).write_text(''.join(f'{R.sha(dest / r)}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    inv = stage_inventory(a.fq161)['summary']
    print(f'ported F161 -> F162: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {inv["Q1"]} stages (+{inv["Q1_new_over_F161"]} over F161), '
          f'Q2 {inv["Q2"]} (+{inv["Q2_new_over_F161"]}); BINDING_F162.json UNBOUND; assembly manifest {R.MANIFEST_ASSEMBLY} '
          f'(the final {R.MANIFEST_FINAL} is written by bind_f162.py manifest after binding)')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
