"""Assemble the qualification runner folder 1.0.0-F161.0 (StatExplore v1.6.1 corrective).

    python mk_runner_f161.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder> [--fq160 <tools/fq160 folder>]

Inherited body (decision, docs/v1.6.1 WS notes): the SAME published v1.5.1 runner ZIP (official SHA-256 9a83d3fe...) that
F160 was built from, assembled by the UNCHANGED tools/fq160/mk_runner.py of this tree (published body + F160 overlay +
port_f160, including the runner fixes of the v1.6.0 freeze: defects 1-7 and the post-freeze defects 8 / 9 / 10), then
ported F160 -> F161 here. Not the privacy derivative of the v1.6.0 runner (redacted members) and not the private bound
v1.6.0 runner: the only v1.6.0 binding value F161 needs, the sealed SX-ACC-1.6.0-1 contract, is committed as
tools/fq161/inherited/acceptance_f160.json and verified against its sealed SHA-256 (it is also byte-identical to its
regeneration from 3b4309b:src/statexplore/acceptance/contract.py).

1. F160 assembly in a scratch folder next to the output (refused unless the ZIP is the official one).
2. Moved to <out>/StatExplore-1.6.1-Qualification-Runner; the unbound F160 skeleton BINDING_F160.json is removed (an
   unbound "F160 binding" in a v1.6.1 runner would be misleading; its layout becomes BINDING_F161.json) - every other
   F151 / F160 file stays (history, byte-identical).
3. Adds the F161 overlay (f161_rules.py, port_f161.py, this file, the generated F161 developer tools, the offline stage,
   contracts/offline_f161.json, contracts/acceptance_f160.json = the sealed inherited contract) and writes
   contracts/stage_inventory_f161.json, binding_F161.diff (review diff F160 -> F161), the ported runner modules, the
   restated SHA256SUMS.txt (history SHA256SUMS_F160.txt; defect 9), an UNBOUND BINDING_F161.json and
   RUNNER_SHA256SUMS_F161.txt.
4. Refuses when the output folder exists (a runner copy is bound once). Deterministic (LF, sorted keys).
Long-path rule: the bound runner must be run from a root of at most f161_rules.ROOT_MAX_CHARS characters (combined.py
refuses otherwise); assemble anywhere, then move the folder's CONTENTS unchanged to e.g. E:\\sx161fq.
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
import f161_rules as R  # noqa: E402
import port_f161  # noqa: E402

RUNNER_DIR = 'StatExplore-1.6.1-Qualification-Runner'
F160_RUNNER_DIR = 'StatExplore-1.6.0-Qualification-Runner'
OVERLAY = ['f161_rules.py', 'port_f161.py', 'mk_runner_f161.py', 'mk_offline_rehearsal_f161.py'] + list(port_f161.TOOL_FILES.values())
OVERLAY_CONTRACTS = {'contracts/offline_f161.json': 'contracts/offline_f161.json',
                     'inherited/acceptance_f160.json': R.INHERITED_ACCEPTANCE_FILE}

REBOUND_F161 = {
    'frozen_acceptance': 'SX-ACC-1.6.1-1 (495 checks / 12 measurements = the sealed SX-ACC-1.6.0-1 483 / 12 + X161 12; real display; N1 + V16 + W16 + X161)',
    'ata': 'adapter 0.11.1 (candidate 1.6.1), ATA-CONTRACT-1.10.0 unchanged, 51 cases, 2 refusals, 32 A3 routes, 55 anchors, CANDIDATE_INVENTORY_1.6.0',
    'ata_configured': 'configured adapter suite incl. the 0.11.1 tests; at least the 447 testcases of the accounted v1.6.0 configured run; 0.11.0 archives replay with --legacy',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F161.json',
}
NEW_STAGES_F161 = {
    'pf019': {'rounds': ['Q1', 'Q2'], 'replaces': 'pf018', 'what': 'PF v0.19.0 (PF121 / PF128 / PF130 practical fill, OWN-161-01), in place of pf018: archive identity against f161_rules.PF019_SHA256, the complete SHA256SUMS_v0190.txt manifest, every v0.18.0 member byte-identical, inventory reference-rerun statuses; REVIEW at best (never PASS on the inventory alone)'},
    'q2_v161_aud160': {'rounds': ['Q2'], 'what': 'the AUD160-001..003 / R1 regression file(s) (tests/test_v161_aud160*.py) re-run under Q2 conditions (contracts/source_suites_f161.json selection)'},
    **{s: {'rounds': ['Q1'], 'what': f'source suite of record, stage {s} (f161_rules.suite_stage)' + ('; may be empty until merged' if s[5:] in R.PENDING_WS161 else '')}
       for s in R.V161_STAGES},
}


def _fq160_mk_runner(fq160: Path):
    spec = importlib.util.spec_from_file_location('mk_runner_f160', fq160 / 'mk_runner.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def stage_inventory(fq160: Path | None = None) -> dict:
    inv = _fq160_mk_runner(fq160 or port_f161.FQ160).stage_inventory()
    q1 = [R.REPLACED_STAGES.get(s, s) for s in inv['Q1']] + R.Q1_NEW_F161     # pf019 in place of pf018
    q2 = [R.REPLACED_STAGES.get(s, s) for s in inv['Q2']] + R.Q2_NEW_F161
    stages = {k: dict(v) for k, v in inv['stages'].items()}
    for s, ch in REBOUND_F161.items():
        stages[s] = {'kind': 'rebound', 'change': ch}
    for s, v in NEW_STAGES_F161.items():
        stages[s] = {'kind': 'new', **v}
    for s, by in R.REPLACED_STAGES.items():
        stages[s] = {'kind': 'replaced', 'by': by, 'note': 'not run by F161: PF v0.19.0 carries every v0.18.0 member byte-identical (checked by ' + by + ')'}
    rounds = {k: dict(v) for k, v in inv['separate_rounds'].items()}
    rounds['PERF'].update(basis=R.DISPOSITIONS['perf']['basis'], protocol='tools/perf_protocol_v161_rev1.json (PERF161-REV-1)')
    rounds['PERFNEW'].update(basis=R.DISPOSITIONS['perf']['basis'] + '; new-only workloads as PERF-REV-2 (4 timed, the rest functional smoke)')
    rounds['OFFLINE'].update(basis=R.DISPOSITIONS['offline']['basis'], tool='f161_offline.py + offline/SX161_Offline_Firewall.ps1 + Run_Offline_F161.cmd')
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2, 'stages': stages, 'separate_rounds': rounds,
            'dispositions': R.DISPOSITIONS, 'f160_inventory': {'Q1': len(inv['Q1']), 'Q2': len(inv['Q2'])},
            'q2_subset_rule': 'Q2 = the F160 Q2 list with pf019 in place of pf018 + q2_v161_aud160; Q2 refuses unless the newest SX_F161_Q1_*.zip is the pinned, reviewed archive (bind_f161.py evidence --after-review)',
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new_over_F160': len(q1) - len(inv['Q1']), 'Q2_new_over_F160': len(q2) - len(inv['Q2'])}}


def reseal_local_manifest(dest: Path) -> int:
    """Defect 9 (v1.6.0 freeze): runner.local_manifest() checks every file of SHA256SUMS.txt; the port rewrites runner.py,
    combined.py, ... again, so the list is restated for the assembled F161 files (history copy SHA256SUMS_F160.txt)."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F160.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows),
                 encoding='utf-8', newline='\n')
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='assemble runner 1.0.0-F161.0')
    ap.add_argument('zip', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--fq160', type=Path, default=port_f161.FQ160)
    a = ap.parse_args(argv)
    dest = a.out / RUNNER_DIR
    if dest.exists():
        print(f'REFUSED[BINDING_MALFORMED] {dest} exists (a runner copy is assembled once)'); return 1
    if R.sha(HERE / 'inherited' / 'acceptance_f160.json') != R.INHERITED_ACCEPTANCE_SHA256:
        print('REFUSED[CONTRACT_MISMATCH] inherited/acceptance_f160.json is not the sealed SX-ACC-1.6.0-1 contract'); return 1
    stale = port_f161.check()
    if stale:
        print(f'REFUSED[CONTRACT_MISMATCH] committed F161 tools differ from their port: {stale}'); return 1
    tmp = a.out / '_f160_assembly'
    if tmp.exists():
        print(f'REFUSED[BINDING_MALFORMED] {tmp} exists (remove the scratch folder of an interrupted assembly)'); return 1
    if _fq160_mk_runner(a.fq160).main([str(a.zip), str(tmp)]) != 0:
        print('REFUSED: the F160 assembly failed (see above)'); return 1
    shutil.move(str(tmp / F160_RUNNER_DIR), str(dest)); shutil.rmtree(tmp)
    b160 = json.loads((dest / 'BINDING_F160.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F160.json').unlink()
    for f in OVERLAY:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, dest / f)
    for s, d in OVERLAY_CONTRACTS.items():
        (dest / d).write_bytes((HERE / s).read_bytes())
    (dest / 'contracts' / 'stage_inventory_f161.json').write_text(json.dumps(stage_inventory(a.fq160), indent=1, sort_keys=True) + '\n',
                                                                   encoding='utf-8', newline='\n')
    (dest / 'binding_F161.diff').write_text(port_f161.diff(dest), encoding='utf-8', newline='\n')
    ported = port_f161.port_runner(dest, dest)
    reseal_local_manifest(dest)
    (dest / 'BINDING_F161.json').write_text(json.dumps(port_f161.make_binding(b160), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = sorted(p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file() and p.name != 'RUNNER_SHA256SUMS_F161.txt'
                  and '__pycache__' not in p.parts)
    (dest / 'RUNNER_SHA256SUMS_F161.txt').write_text(''.join(f'{hashlib.sha256((dest / r).read_bytes()).hexdigest()}  {r}\n' for r in rows),
                                                     encoding='utf-8', newline='\n')
    inv = stage_inventory(a.fq160)['summary']
    print(f'ported F160 -> F161: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {inv["Q1"]} stages (+{inv["Q1_new_over_F160"]} over F160), '
          f'Q2 {inv["Q2"]} (+{inv["Q2_new_over_F160"]}); BINDING_F161.json UNBOUND')
    p = R.root_length_problem(dest)
    if p:
        print('NOTE: ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
