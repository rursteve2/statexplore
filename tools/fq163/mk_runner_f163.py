"""Assemble the qualification runner folder 1.0.0-F163.0 (StatExplore v1.6.3 corrective).

    python mk_runner_f163.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq162 <tools/fq162 folder>]

Inherited body (as F162): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...) that F160 / F161 / F162 were
built from, assembled by the UNCHANGED tools/fq162/mk_runner_f162.py of this tree (published body + F160 / F161 / F162
overlays and ports), then ported F162 -> F163 here. Not the privacy derivative and not the private bound v1.6.2 runner:
the only v1.6.2 binding value F163 needs, the sealed SX-ACC-1.6.2-1 contract, is committed as
tools/fq163/inherited/acceptance_f162.json and verified against its sealed SHA-256 (it is also byte-identical to its
regeneration from dc386fb:src/statexplore/acceptance/contract.py).

1. F162 assembly in a scratch folder next to the output (refused unless the ZIP is the official one).
2. Moved to <out>/StatExplore-1.6.3-Qualification-Runner; the unbound F162 skeleton BINDING_F162.json is removed (its
   layout becomes BINDING_F163.json); the F162 assembly manifest RUNNER_SHA256SUMS_F162_ASSEMBLY.txt and the older
   manifests stay (history) - every other F151 / F160 / F161 / F162 file stays byte-identical (FREEZE162-04 included).
3. Adds the F163 overlay (f163_rules.py, port_f163.py, this file, the generated F163 developer tools, the offline stage,
   contracts/offline_f163.json, contracts/acceptance_f162.json = the sealed inherited contract) and writes
   contracts/stage_inventory_f163.json, binding_F163.diff (review diff F162 -> F163), the ported runner modules, the
   restated SHA256SUMS.txt (history SHA256SUMS_F162.txt), an UNBOUND BINDING_F163.json and the ASSEMBLY manifest
   RUNNER_SHA256SUMS_F163_ASSEMBLY.txt. The FINAL manifest RUNNER_SHA256SUMS_F163.txt is written by `bind_f163.py
   manifest` after binding / sealing and verified by `bind_f163.py preflight` (the F162 method).
4. Refuses when the output folder exists (a runner copy is bound once). Deterministic (LF, sorted keys).
Long-path rule (unchanged): run the bound runner from a root of at most f163_rules.ROOT_MAX_CHARS characters (combined.py
refuses otherwise); assemble anywhere (a short output root: the nested F162 / F161 / F160 scratch folders are deep), then
move the folder's CONTENTS unchanged to e.g. E:\\sx163fq.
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
import f163_rules as R  # noqa: E402
import port_f163  # noqa: E402

RUNNER_DIR = 'StatExplore-1.6.3-Qualification-Runner'
F162_RUNNER_DIR = 'StatExplore-1.6.2-Qualification-Runner'
OVERLAY = ['f163_rules.py', 'port_f163.py', 'mk_runner_f163.py', 'mk_offline_rehearsal_f163.py'] + list(port_f163.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f163.json': 'contracts/offline_f163.json',
                     'inherited/acceptance_f162.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F163 = {
    'frozen_acceptance': 'SX-ACC-1.6.3-1 (509 checks / 12 measurements = the sealed SX-ACC-1.6.2-1 502 / 12 + X163 7; real display; N1 + V16 + W16 + X161 + X162 + X163)',
    'ata': 'adapter 0.11.3 (candidate 1.6.3), ATA-CONTRACT-1.10.0 unchanged, 51 cases, 2 refusals, 32 A3 routes, 55 anchors, CANDIDATE_INVENTORY_1.6.0',
    'ata_configured': 'configured adapter suite incl. the 0.11.3 tests; at least the 463 testcases of the accounted v1.6.2 configured run',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F163.json',
}
NEW_STAGES_F163 = {
    'q2_v163_aud162': {'rounds': ['Q2'], 'what': 'the AUD162-001 / AUD162-002 regression file(s) (tests/test_v163_aud162*.py) re-run under Q2 conditions (contracts/source_suites_f163.json selection)'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f163_rules.suite_stage)' + ('; may be empty until merged' if s[5:] in R.PENDING_WS163 else '')}
       for s in R.V163_STAGES},
}


def _fq162_mk_runner(fq162: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f162', fq162 / 'mk_runner_f162.py')
    m = importlib.util.module_from_spec(spec)
    sys.modules['mk_runner_f162'] = m
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq162: Path | None = None) -> dict:
    fq162 = fq162 or port_f163.FQ162
    MR = _fq162_mk_runner(fq162)
    fq161 = fq162.parent / 'fq161' if (fq162.parent / 'fq161' / 'mk_runner_f161.py').is_file() else fq162
    inv = MR.stage_inventory(fq161)
    q1 = list(inv['Q1']) + R.Q1_NEW_F163
    q2 = list(inv['Q2']) + R.Q2_NEW_F163
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    for s, ch in REBOUND_F163.items():
        stages[s] = {'kind': 'rebound', 'change': ch}
    for s, v in NEW_STAGES_F163.items():
        stages[s] = {'kind': 'new', **v}
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v163_rev1.json (PERF163-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f163_offline.py + offline/SX163_Offline_Firewall.ps1 + Run_Offline_F163.cmd')
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f162_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F162 Q2 list + q2_v163_aud162; Q2 refuses unless the newest SX_F163_Q1_*.zip is the pinned, reviewed archive (bind_f163.py evidence --after-review)',
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F162': len(q1) - len(inv['Q1']), 'Q2_new_over_F162': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """As F161 / F162 (defect 9 of the v1.6.0 freeze): runner.local_manifest() checks every file of SHA256SUMS.txt; the
    port rewrites runner.py, combined.py, ... again, so the list is restated for the assembled F163 files (history copy
    SHA256SUMS_F162.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F162.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows),
                 encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F163.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq162', type=Path, default=port_f163.FQ162)
    a = ap.parse_args(argv)
    dest = a.out / RUNNER_DIR
    if dest.exists():
        print(f'REFUSED[BINDING_MALFORMED] {dest} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f162.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f162.json is not the sealed SX-ACC-1.6.2-1 contract'); return 1
    stale = port_f163.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F163 tools differ from their port: {stale}'); return 1
    tmp = a.out / '_f162_assembly'
    if tmp.exists():
        print(f'REFUSED[BINDING_MALFORMED] {tmp} exists (remove the scratch folder of an interrupted assembly)'); return 1
    if _fq162_mk_runner(a.fq162).main([str(a.zip), str(tmp)]) != 0:
        print('REFUSED: the F162 assembly failed (see above)'); return 1
    shutil.move(str(tmp / F162_RUNNER_DIR), str(dest)); shutil.rmtree(tmp)
    b162 = json.loads((dest / 'BINDING_F162.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F162.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    (dest / 'contracts' / 'stage_inventory_f163.json').write_text(json.dumps(stage_inventory(a.fq162), indent=1, sort_keys=True) + '\n',
                                                                   encoding='utf-8', newline='\n')
    (dest / 'binding_F163.diff').write_text(port_f163.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f163.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F163.json').write_text(json.dumps(port_f163.make_binding(b162), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = [r for r in R.manifest_rows(dest) if r != R.MANIFEST_ASSEMBLY]
    (dest / R.MANIFEST_ASSEMBLY).write_text(''.join(f'{R.sha(dest / r)}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    inv = stage_inventory(a.fq162)['summary']
    print(f'ported F162 -> F163: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {inv["Q1"]} stages (+{inv["Q1_new_over_F162"]} over F162), '
          f'Q2 {inv["Q2"]} (+{inv["Q2_new_over_F162"]}); BINDING_F163.json UNBOUND; assembly manifest {R.MANIFEST_ASSEMBLY} '
          f'(the final {R.MANIFEST_FINAL} is written by bind_f163.py manifest after binding)')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
