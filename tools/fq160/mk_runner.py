"""Assemble the qualification runner folder 1.0.0-F160.0 (StatExplore v1.6.0) from the PUBLISHED v1.5.1 runner and this overlay.

    python mk_runner.py <StatExplore-1.5.1-Qualification-Runner.zip> <out folder>

1. Verifies the inherited runner ZIP against its official SHA-256 (References/Baseline_Assets.csv) and extracts it: every
   inherited stage, roster, contract, component and negative control stays byte-identical (history: F151 is the
   predecessor; its BINDING_F151.json remains as the record of the v1.5.1 binding, never reused for v1.6.0).
2. Adds the F160 overlay (this folder: f160_rules.py, roster_freeze.py, mk_suite_of_record.py, check_junit.py,
   mk_declared_skips.py, bind_f160.py, f160_offline.py, offline/, Run_Offline_F160.cmd, contracts/*_f160.json) and writes
   contracts/stage_inventory_f160.json (Q1 / Q2 step lists per handoff 11, the separate PERF / PERFNEW / OFFLINE rounds,
   what changed from F151), an UNBOUND BINDING_F160.json (bind_f160.py skeleton) and RUNNER_SHA256SUMS_F160.txt.
3. Refuses when the output folder exists (a runner copy is bound once; a rebind starts from a fresh copy).
Deterministic: same inputs -> same files (sorted keys, LF).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import port_f160  # noqa: E402
import f160_rules as R  # noqa: E402

F151_ZIP_SHA256 = '9a83d3fec89065abe0e2a4b400782e4b03126432a03707c2dc669353cf452a1a'   # official v1.5.1 release asset
F151_ROOT = 'StatExplore-1.5.1-Qualification-Runner'
RUNNER_DIR = 'StatExplore-1.6.0-Qualification-Runner'
OVERLAY = ['f160_rules.py', 'roster_freeze.py', 'mk_suite_of_record.py', 'check_junit.py', 'mk_declared_skips.py',
           'f160_offline.py', 'Run_Offline_F160.cmd', 'mk_runner.py', 'port_f160.py', 'perf_round_f160.py', 'bind_f160.py',
           'Run_Performance_F160.bat']
OVERLAY_DIRS = ['offline', 'contracts']

# Q1 / Q2 per handoff 11 §Q1 / Q2: Q1 = full statistical source and native reference suite, frozen real display, all new
# methods and refusals, PF, ATA, historical projects / reporting precision, full identity; Q2 = complementary (independent
# seeds / datasets, adversarial extremes, group leakage, corrupted project, cancellation / stale worker, relocation, long
# paths, native dialogs, historical replay, repeat critical positive checks), Q1 archive pinned unchanged.
INHERITED_Q1 = ['matched_power', 'a6_boundaries', 'typed_history', 'b1_methods', 'a6_numerical', 'advanced_source', 'path_short',
                'frozen_acceptance', 'ata', 'aud23_03', 'b3_independent_stats', 'd12_d14_native', 'cd_native', 'native_prediction',
                'stress_native'] + R.SUITE_GROUPS + ['native_dialogs', 'ata_configured', 'pf017', 'pf042_044'] + R.V150_STAGES + R.V151_STAGES
INHERITED_Q2 = ['frozen_acceptance', 'ata', 'ata_adverse', 'ata_timeout', 'portable_relocated', 'path_long', 'q2_recovery',
                'matched_power', 'd14_oracle_diagnostic', 'aud23_03', 'b3_independent_stats', 'a6_boundaries', 'typed_history',
                'native_prediction', 'stress_native', 'suite_g1', 'suite_g2', 'suite_g4', 'suite_g5', 'suite_g6', 'suite_g8',
                'native_dialogs', 'pf017', 'pf042_044', 'v150_mi', 'v150_pool', 'v151_mcar', 'v151_routes']
Q2_V160 = ('v160_rel', 'v160_agree', 'v160_efa', 'v160_mixed', 'v160_long', 'v160_power', 'v160_med', 'v160_mi', 'v160_amd')
NEW_STAGES = {
    'identity_g0': {'rounds': ['Q1'], 'what': 'G0: source / portable / exe / runtime / PF / roster / runner manifests, ancestry 2d8f5fd / 241076d / fa919a9, clean _build.json, no stale PENDING identity (bind_f160 hashes + provenance re-checked at run time)'},
    'route_registry_crosswalk': {'rounds': ['Q1'], 'what': 'G1 / 11 §Regression: every prior 299 registry row and every new production route (docs/v1.6.0/binding/ROUTE_ROSTER.csv, INHERITED_CROSSWALK.csv) mapped to evidence; CORE / VERIFY dispositions'},
    'pf018': {'rounds': ['Q1', 'Q2'], 'what': 'PF v0.18.0 private archive manifest + comparator re-execution of PF105-PF130, the public-1 derivative proven (exclusion / changed-member ledger); PF v0.17.0 stage kept (pf017)'},
    'q2_v160_adversarial': {'rounds': ['Q2'], 'what': 'numerical extremes / boundary / adverse controls of the v1.6 families (the workstreams\' *_refusals / boundary tests re-run on independent seeds)'},
    'q2_v160_independent_seeds': {'rounds': ['Q2'], 'what': 'independent seeds / datasets for the simulation-based v1.6 routes (bootstrap, PA, power, MC calibrations): re-run with seeds declared in contracts/q2_seeds_f160.json'},
    **{s: {'rounds': ['Q1'] + (['Q2'] if s in Q2_V160 else []),
           'what': f'source suite of record, stage {s} (f160_rules.suite_stage); empty until merged for med / mi / amd' if s[5:] in R.PENDING_WS160
           else f'source suite of record, stage {s} (f160_rules.suite_stage)'} for s in R.V160_STAGES},
}
REBOUND = {
    'frozen_acceptance': 'SX-ACC-1.6.0-1 (439 checks / 12 measurements; real display; N1 + V16), fixture set 50S / 52S',
    'ata': 'adapter 0.11.0, ATA-CONTRACT-1.10.0, 48 cases (43 inherited + ATA-220..224), 2 refusals, 32 A3 routes, 55 anchors, CANDIDATE_INVENTORY_1.6.0',
    'ata_configured': 'configured adapter suite incl. test_v0110 (inherited 429 configured inventory kept + 0.11.0 tests), ATA_LEGACY101_ZIPS',
    'matched_power': 'environment / roster unchanged; candidate identities from BINDING_F160.json',
}
SEPARATE_ROUNDS = {
    'PERF': {'status': 'REQUIRED', 'basis': 'OWN-160-03 / OWN-160-12; PERF_OFFLINE_PROTOCOL.md Part A (A1-A6)', 'tool': 'tools/sx_bench_frozen.py 1.1.0 + tools/perf_block.bat',
             'blocks': '~3 owner-attended idle blocks of ~2 h, whole randomized repetition sets (seed 20261214), 2 warm-ups per block + 20 measured repeats per artifact; 4 artifacts'},
    'PERFNEW': {'status': 'REQUIRED', 'basis': 'PERF_OFFLINE_PROTOCOL.md A7 (calibration 2 + 5, timing 2 + 10, budget rule, ceilings, 2.5 h cap)', 'tool': 'tools/perf_newwl_v160.py + tools/perf_new_block.bat',
                'blocks': '1-2 short owner-attended blocks'},
    'OFFLINE': {'status': 'REQUIRED', 'basis': 'OWN-160-02; PERF_OFFLINE_PROTOCOL.md Part B', 'tool': 'f160_offline.py + offline/SX160_Offline_Firewall.ps1 + Run_Offline_F160.cmd',
                'blocks': 'one elevation (owner), rules removed in finally; BLOCKED without elevation'},
}


def stage_inventory() -> dict:
    # the order of the ported f160_stages.Q1_NEW / Q2_NEW (combined.py appends them to the inherited lists)
    q1 = INHERITED_Q1 + R.V160_STAGES + ['identity_g0', 'route_registry_crosswalk', 'pf018']
    q2 = INHERITED_Q2 + ['pf018'] + list(Q2_V160) + ['q2_v160_adversarial', 'q2_v160_independent_seeds']
    return {'runner': R.VERSION, 'predecessor': R.PREDECESSOR, 'Q1': q1, 'Q2': q2,
            'stages': {**{s: {'kind': 'inherited unchanged' if s not in REBOUND else 'rebound', 'change': REBOUND.get(s, 'code, roster, assertions and tolerances unchanged since F151.0 (identities from BINDING_F160.json)')}
                          for s in dict.fromkeys(INHERITED_Q1 + INHERITED_Q2)},
                       **{s: {'kind': 'new', **v} for s, v in NEW_STAGES.items()}},
            'separate_rounds': SEPARATE_ROUNDS, 'dispositions': R.DISPOSITIONS,
            'q2_subset_rule': 'Q2 = the F151 Q2 list unchanged + pf018 + the v1.6 method stages (rel, agree, efa, mixed, long, power, med, mi, amd) + the two Q2-only v1.6 stages; Q2 refuses unless the newest SX_F160_Q1_*.zip is the pinned, reviewed archive (bind_f160.py evidence --after-review)',
            'summary': {'Q1': len(q1), 'Q2': len(q2), 'Q1_new': len(q1) - len(INHERITED_Q1), 'Q2_new': len(q2) - len(INHERITED_Q2)}}


def ata_reference() -> dict:
    """The ATA-CONTRACT-1.10.0 plan of THIS repository's adapter (the case roster and A3 routes the binding predeclares)."""
    qa = HERE.parents[1] / 'qa' / 'ata_adapter'
    sys.path.insert(0, str(qa))
    from controller import adapter as A
    return {'cases': list(A.PLANNED), 'gui_cases': [c for c in A.PLANNED if A.gui_planned(c)]}


def reseal_local_manifest(dest: Path) -> int:
    """runner.local_manifest() requires every file listed in SHA256SUMS.txt to be unchanged; the F151 list names the
    modules the port rewrites (runner.py, combined.py, ... Run_Combined_Qualification.bat), so the first real Q1 was
    BLOCKED 'Runner file changed'. Keep the inherited list (history copy SHA256SUMS_F151.txt) and restate the hashes of
    the assembled F160 files; binding outputs (BINDING_F160.json, contracts/*_f160.json) are not in the list."""
    m = dest / 'SHA256SUMS.txt'
    rows = [ln.partition('  ') for ln in m.read_text(encoding='utf-8').splitlines() if ln.strip()]
    (dest / 'SHA256SUMS_F151.txt').write_bytes(m.read_bytes())
    m.write_text(''.join(f'{hashlib.sha256((dest / n).read_bytes()).hexdigest()}  {n}\n' for _h, _s, n in rows),
                 encoding='utf-8', newline='\n')
    return len(rows)


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__); return 64
    zpath, out = Path(argv[0]), Path(argv[1])
    if R.sha(zpath) != F151_ZIP_SHA256:
        print(f'REFUSED[ARCHIVE_HASH_MISMATCH] {zpath.name} is not the official v1.5.1 runner ({F151_ZIP_SHA256[:12]})'); return 1
    dest = out / RUNNER_DIR
    if dest.exists():
        print(f'REFUSED[BINDING_MALFORMED] {dest} exists (a runner copy is assembled once)'); return 1
    tmp = out / '_f151_extract'
    with zipfile.ZipFile(zpath) as z:
        z.extractall(tmp)
    shutil.move(str(tmp / F151_ROOT), str(dest)); shutil.rmtree(tmp)
    for f in OVERLAY:
        shutil.copy2(HERE / f, dest / f)
    for d in OVERLAY_DIRS:
        for p in (HERE / d).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                (dest / d / p.relative_to(HERE / d)).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest / d / p.relative_to(HERE / d))
    (dest / 'contracts' / 'stage_inventory_f160.json').write_text(json.dumps(stage_inventory(), indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    (dest / 'binding_F160.diff').write_text(port_f160.diff(dest), encoding='utf-8', newline='\n')   # review diff F151 -> F160 (before the in-place port)
    ported = port_f160.port(dest, dest)                          # F151 modules -> their F160 counterparts (token + patch port)
    reseal_local_manifest(dest)                                  # runner.py's self-check reads SHA256SUMS.txt (found at the freeze)
    f151b = json.loads((dest / 'BINDING_F151.json').read_text(encoding='utf-8'))
    (dest / 'BINDING_F160.json').write_text(json.dumps(port_f160.make_binding(f151b, ata_reference()), indent=1) + '\n', encoding='utf-8', newline='\n')
    rows = sorted(p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file() and p.name != 'RUNNER_SHA256SUMS_F160.txt')
    (dest / 'RUNNER_SHA256SUMS_F160.txt').write_text(''.join(f'{hashlib.sha256((dest / r).read_bytes()).hexdigest()}  {r}\n' for r in rows), encoding='utf-8', newline='\n')
    inv = stage_inventory()['summary']
    print(f'ported: {", ".join(ported)}')
    print(f'RUNNER ASSEMBLED: {dest} ({len(rows)} files); Q1 {inv["Q1"]} stages ({inv["Q1_new"]} new), Q2 {inv["Q2"]} ({inv["Q2_new"]} new); BINDING_F160.json UNBOUND')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
