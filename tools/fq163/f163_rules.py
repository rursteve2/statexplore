"""Qualification runner 1.0.0-F163.0 (StatExplore v1.6.3 corrective): the PREDECLARED rules that are new over runner
1.0.0-F162.0.

Standard library only. Design (as F162 over F161): the F162 rules module `f162_rules.py` (tools/fq162, unchanged, shipped
in the same runner folder; it re-exports the unchanged `f161_rules.py` / `f160_rules.py`) stays the single source of
everything F163 inherits; this module re-exports it (explicitly below, and every other public F162 name through the
module `__getattr__`) and overrides ONLY what v1.6.3 changes. The inherited objects are the same objects (`Refused`
included). Everything here is fixed BEFORE a v1.6.3 candidate exists; a candidate value that differs is a refusal,
never a rebind.

What F163 changes (and nothing else):
  * identity: runner 1.0.0-F163.0 (predecessor 1.0.0-F162.0), candidate 1.6.3, source root statexplore-1.6.3, the 1.6.3
    archive names; the v1.6.2 build dc386fb joins the required ancestors (with e23cff2, 3b4309b, 2d8f5fd, 241076d,
    fa919a9); worker.R / packages.lock.json pins unchanged.
  * source-suite stages: every F162 stage (and the FREEZE162-01 named placement) unchanged + NEW v163_<ws> stages for
    tests/test_v163_*.py (WS163: aud162, time, kit, records; else v163_other). test_v163_* files leave the suite_g pool.
  * acceptance kit SX-ACC-1.6.3-1 = the SEALED SX-ACC-1.6.2-1 contract of the v1.6.2 binding (502 checks, 12
    measurements, every fixture pin, case fixture and manual fixture byte-for-byte unchanged; inherited/acceptance_f162.json
    1bd97e9b... = its regeneration from dc386fb:src/statexplore/acceptance/contract.py) + exactly one new case X163
    (X163_IDS, in this order; no measurement, no fixture) = 509 / 12.
  * ATA reference: adapter 0.11.3 (candidate version 1.6.3), ATA-CONTRACT-1.10.0 unchanged, runtime rule
    CANDIDATE_INVENTORY_1.6.0 unchanged; the configured suite must not run fewer testcases than the accounted v1.6.2
    configured run (463).
  * PF: every PF stage, the PF v0.19.1 pin (inputs.pf0191) and the BLOCKED PF130 v1.6.2 placeholder of F162 unchanged.
    PF v0.19.2 (owner decision 7) is built after v1.6.3 is finalized: its pins are a later runner-only rules change.
  * dispositions: performance (PERF163-REV-1) and offline REQUIRED, run by the owner personally; never DEFERRED.
  * Q1 = F162 Q1 + the v163_* stages; Q2 = F162 Q2 + q2_v163_aud162 (the AUD162 regression file under Q2 conditions).
  * host path: the short-root rule unchanged (20 characters; target root E:\\sx163fq).
  * runner manifest: the F162 method (assembly manifest = history; the FINAL RUNNER_SHA256SUMS_F163.txt is written by
    `bind_f163.py manifest` after binding / sealing and checked by `bind_f163.py preflight`), with the F163 names.
    The top-level OfflineRuns folder (default runs folder of f163_offline.py) is run output, like Q1 / Q2 / Results.
  * FREEZE162-04 (an unbound placeholder input is not a round input) is part of the F162 runner module f162.py and is
    carried unchanged into f163.py by the port; FREEZE162-05 (assembly isolation) is a test-fixture rule
    (tests/runner_isolation.py), not a runner change.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq162'):           # runner folder (modules side by side) or the repository tools/
    if (_p / 'f162_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
import f162_rules as F162  # noqa: E402
from f162_rules import (  # noqa: E402,F401  (inherited unchanged: re-exported)
    ARCHIVES as _ARCHIVES_F162, ATA_SUITE_STAGE, FIXTURE_SUBSTITUTION, NODE_ID, NOOP_CONTROL, PENDING_WS160, PENDING_WS161,
    PENDING_WS162, PF018_PUBLIC_SHA256, PF018_SHA256, PF019_INVENTORY, PF019_MANIFEST, PF019_PARENT_MANIFEST, PF019_PENDING,
    PF019_PUBLIC_SHA256, PF019_RERUN_ACCEPTED, PF019_ROOT, PF019_SHA256, PF0191_PUBLIC_SHA256, PF0191_SHA256,
    PF130_V162_ARCHIVE, PF130_V162_PUBLIC_SHA256, PF130_V162_SHA256, PF130_V162_STATUS, Q1_NEW_F161, Q1_NEW_F162,
    Q2_NEW_F161, Q2_NEW_F162, REASON_CATEGORY, REPLACED_STAGES, RUNTIME_ADDITION, SANITIZED_PINS, SEPARATE_ROUNDS,
    SKIP_CATEGORIES, SUITE_GROUPS, V150_STAGES, V151_STAGES, V160_REFERENCE, V160_STAGES, V161_FILE_STAGES,
    V161_REFERENCE, V161_STAGES, V162_STAGES, WS150, WS151, WS160, WS161, WS162, X161_IDS, X162_IDS, Refused, _workstream,
    category_of, contract_from_module, load_declared, match_skips, refuse, sha)


def __getattr__(name):           # every other public F162 name (and through it F161 / F160) is inherited unchanged
    if name.startswith('__'):
        raise AttributeError(name)
    return getattr(F162, name)


VERSION = '1.0.0-F163.0'
PREDECESSOR = '1.0.0-F162.0'
CANDIDATE_VERSION = '1.6.3'
SOURCE_ROOT = 'statexplore-1.6.3'
ARCHIVES = {**_ARCHIVES_F162,
            'source': 'statexplore-1.6.3-source.zip', 'portable': 'StatExplore-1.6.3-portable.zip',
            'kit': 'StatExplore-1.6.3-Acceptance-Kit.zip', 'ata': 'StatExplore-1.6.3-ATA-Pilot-Kit.zip'}
ANCESTORS = {'v1.6.2': 'dc386fb082df73dd2606428cc3751da6a4de9b12', **F162.ANCESTORS}
SOURCE_PINS = dict(F162.SOURCE_PINS)                 # worker.R / r/packages.lock.json unchanged (hard constraint)

# the sealed values of the v1.6.2 binding (E:\sx162fq\BINDING_F162.json = the evidence copy
# tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb/runner/BINDING_F162.json b64eac2b...; read only; history;
# binding_status PARTIAL = the owner-run perf placeholders, as sealed)
V162_REFERENCE = {
    'runner': '1.0.0-F162.0', 'build_commit': 'dc386fb082df73dd2606428cc3751da6a4de9b12',
    'binding_sha256': 'b64eac2bc1f8ff4fcdb82390b2e81dc86c18a849940c2c1477dd3d49127d5f8b',
    'portable_sha256': 'b6af3ebfbab77a69d2ddcec6138aef6f89ddc8bc866e6895e6e383991a9afd4a',
    'source_sha256': '23a94134412e6d521c4b63360b531d99cd7943ae819fd47840df3e63562d80b7',
    'kit_sha256': '1a27a8b892b073db1fa268852bdc13c67fb9a6a3f75cc1cce20a8ce535ae9f08',
    'ata_kit_sha256': '6ea68dd88ea4fcbf7dcecabeda0a811c97469fd441277f5fb1a5d4b2b175c4aa',
    'acceptance_contract_sha256': '1bd97e9b87b9e94967633b5a24dae48299e9aa51682c30821f75cef29cff4848',
    'offline_contract_sha256': 'b680113b97cb76daf594a4c1316c22fe39455f1cfcc4637b75938a1e9005d94f',
    'ata': {'adapter': '0.11.2', 'contract': 'ATA-CONTRACT-1.10.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.6.0',
            'configured_testcases': 463, 'configured_subtests': 15}}

# ---------------------------------------------------------------------------------------------- source-suite stages
WS163 = ('aud162', 'time', 'kit', 'records')        # time: tests/test_v163_time_audit.py (time-handling audit, OWN 11)
PENDING_WS163 = ('time', 'records')                 # written in parallel: may be empty until merged; () before the build commit
V163_STAGES = [f'v163_{w}' for w in WS163] + ['v163_other']
SOURCE_STAGES = list(F162.SOURCE_STAGES) + V163_STAGES


def suite_stage(rel: str) -> str | None:
    """F162 file rule unchanged; tests/test_v163_<ws>_*.py -> v163_<ws> (else v163_other)."""
    if rel.startswith('tests/test_v163_'):
        return 'v163_' + _workstream(rel, 'tests/test_v163_', WS163)
    return F162.suite_stage(rel)


def suite_groups(files) -> dict:
    files = sorted(files)
    if len(files) != len(set(files)) or not all(f.startswith('tests/test_') and f.endswith('.py') and f.count('/') == 1 for f in files):
        refuse('BINDING_MALFORMED', 'source test files must be unique tests/test_*.py paths')
    legacy = [f for f in files if suite_stage(f) is None]
    groups = {g: legacy[i::8] for i, g in enumerate(SUITE_GROUPS)}
    for s in SOURCE_STAGES[len(SUITE_GROUPS):]:
        groups[s] = [f for f in files if suite_stage(f) == s]
    return groups


def check_suite_files(stage_files: dict) -> int:
    if sorted(stage_files) != sorted(SOURCE_STAGES):
        refuse('CONTRACT_MISMATCH', f'source stages differ from the predeclared ones: {sorted(set(stage_files) ^ set(SOURCE_STAGES))}')
    allf = [f for fs in stage_files.values() for f in fs]
    dup = sorted({f for f in allf if allf.count(f) > 1})
    if dup:
        refuse('ROSTER_DUPLICATE_ROW', f'test file(s) in more than one stage: {dup[:5]}')
    if {g: sorted(fs) for g, fs in stage_files.items()} != suite_groups(allf):
        refuse('CONTRACT_MISMATCH', 'a file is not in the stage its file rule names (or suite_g1..8 are not the round-robin)')
    return len(allf)


# ------------------------------------------------------------------------------------------------- acceptance kit
ACCEPTANCE_CONTRACT = 'SX-ACC-1.6.3-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.6.2-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f162.json'     # the SEALED contract file of the v1.6.2 binding
INHERITED_ACCEPTANCE_SHA256 = V162_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 502, 12
X163_IDS = ['X163.date.relative_text_refused', 'X163.date.origin_fixed', 'X163.date.fixed_duplicate_control',
            'X163.date.excel_blank_control', 'X163.reshape.numeric_schedule_refused', 'X163.reshape.iso_replay',
            'X163.preflight.ar1_date_note']
NEW_CASE_IDS = {'X163': X163_IDS}
NEW_CASES = list(NEW_CASE_IDS)
PENDING_CASES: list = []


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """Bind-time rule for SX-ACC-1.6.3-1 (the F162 rule one version further). `new` = contract_from_module(candidate
    contract.py) (case_order optional); `inherited` = the sealed contracts/acceptance_f162.json (SX-ACC-1.6.2-1). Every
    inherited case / id / measurement, every fixture pin, manual fixture and inherited case-fixture list unchanged;
    exactly one new case X163 with exactly X163_IDS (order included), no measurement, no fixture; no new fixture pin."""
    if new.get('contract') != ACCEPTANCE_CONTRACT or inherited.get('contract') != INHERITED_ACCEPTANCE:
        refuse('CONTRACT_MISMATCH', f'contracts {new.get("contract")} / {inherited.get("contract")}')
    inv, meas = new['inventory'], new['measurements']
    if sum(map(len, inherited['inventory'].values())) != INHERITED_CHECKS or sum(map(len, inherited['measurements'].values())) != INHERITED_MEASUREMENTS:
        refuse('CONTRACT_MISMATCH', f'the inherited contract is not the {INHERITED_CHECKS} / {INHERITED_MEASUREMENTS} of {INHERITED_ACCEPTANCE}')
    for c, ks in inherited['inventory'].items():
        if inv.get(c) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited case {c} changed')
    for c, ks in inherited['measurements'].items():
        if meas.get(c, []) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited measurements of {c} changed')
    if new['fixtures'] != inherited['fixtures'] or new.get('manual_fixtures') != inherited.get('manual_fixtures'):
        refuse('CONTRACT_MISMATCH', f'fixture pins or manual fixtures differ from the sealed {INHERITED_ACCEPTANCE} ones')
    for n, h in SANITIZED_PINS.items():
        if new['fixtures'].get(n) != h:
            refuse('CONTRACT_MISMATCH', f'{n} is not pinned to the sanitized fixture {h[:12]}')
    if 'case_fixtures' in new and 'case_fixtures' in inherited:
        if {c: v for c, v in new['case_fixtures'].items() if c in inherited['case_fixtures']} != inherited['case_fixtures']:
            refuse('CONTRACT_MISMATCH', 'inherited case fixture lists changed')
        for c in NEW_CASES:
            if new['case_fixtures'].get(c):
                refuse('CONTRACT_MISMATCH', f'{c} consumes pinned fixtures (predeclared: none)')
    added = [c for c in inv if c not in inherited['inventory']]
    if added != NEW_CASES:
        refuse('CONTRACT_MISMATCH', f'new cases {added} differ from the predeclared {NEW_CASES}')
    for c, ids in NEW_CASE_IDS.items():
        if list(inv[c]) != list(ids):
            refuse('CONTRACT_MISMATCH', f'{c} ids differ: missing {sorted(set(ids) - set(inv[c]))}, extra {sorted(set(inv[c]) - set(ids))}'
                                        + ('' if set(inv[c]) != set(ids) else ', order differs'))
        if meas.get(c):
            refuse('CONTRACT_MISMATCH', f'{c} declares measurements (predeclared: none)')
    if 'case_order' in new and [c for c in new['case_order'] if c in NEW_CASES] != NEW_CASES:
        refuse('CONTRACT_MISMATCH', 'X163 is not in the contract case order')
    if set(PENDING_CASES) & set(inv):
        refuse('CONTRACT_MISMATCH', 'a reserved case is in the inventory without a contract revision')
    return {'checks': sum(map(len, inv.values())), 'measurements': sum(map(len, meas.values())),
            'inherited_checks': INHERITED_CHECKS, 'new': {c: len(ids) for c, ids in NEW_CASE_IDS.items()}}


# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_REFERENCE = {**F162.ATA_REFERENCE, 'adapter': '0.11.3', 'pilot_kit_dir': 'StatExplore-1.6.3-ATA-Pilot-Kit',
                 'inherited_configured_inventory': V162_REFERENCE['ata']['configured_testcases']}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'OWN-160-03 / -12 / -20 / -21 (PERF-REV-1 / -2), re-confirmed by OWN-161-02 for the '
                                                        'v1.6.x correctives and postponed to v1.6.3 by owner decision 5 (v1.6.3 record); '
                                                        'protocol tools/perf_protocol_v163_rev1.json; run personally by the owner (G4 '
                                                        'PENDING_OWNER until then); never DEFERRED, no pass transferred from v1.6.2'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02, re-confirmed by OWN-161-02 and postponed to the final v1.6.3 portable '
                                                           'by owner decision 6: program-path outbound block of every bundled executable of '
                                                           'the v1.6.3 portable, one elevation, the general firewall stays enabled; run '
                                                           'personally by the owner (G4 PENDING_OWNER until then); never DEFERRED'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F163 = list(V163_STAGES)
Q2_NEW_F163 = ['q2_v163_aud162']
Q2_SUITES = {**F162.Q2_SUITES, 'q2_v163_aud162': ('aud162',)}
Q2_SUITE_STAGES = {**F162.Q2_SUITE_STAGES, 'q2_v163_aud162': V163_STAGES}

# ------------------------------------------------------------------------------------------------ host path
ROOT_MAX_CHARS = F162.ROOT_MAX_CHARS          # unchanged (20); target root E:\sx163fq (10)


def root_length_problem(root) -> str | None:
    """None when the runner root is short enough, else the refusal text (BLOCKED before any stage)."""
    p = F162.root_length_problem(root)
    return None if p is None else p.replace('E:\\sx162fq', 'E:\\sx163fq')


# ------------------------------------------------------------------------------------------------ runner manifest
# The F162 method with the F163 names (the F162 functions read the F162 module globals, so they are restated here).
MANIFEST_FINAL = 'RUNNER_SHA256SUMS_F163.txt'
MANIFEST_ASSEMBLY = 'RUNNER_SHA256SUMS_F163_ASSEMBLY.txt'
# F163: + OfflineRuns, the default run folder of f163_offline.py (run output like Q1 / Q2 / Results; under the F162 rule an
# offline round in the runner root would have made the final manifest / preflight unclean)
MANIFEST_OUTPUT_DIRS = tuple(F162.MANIFEST_OUTPUT_DIRS) + ('OfflineRuns',)
MANIFEST_LATE_OWNERS = F162.MANIFEST_LATE_OWNERS


def manifest_rows(root: Path) -> list[str]:
    """Relative paths of every runner file the final manifest lists (sorted; the top-level run output folders, any
    __pycache__ and the final manifest itself excluded; the assembly manifests are listed as history)."""
    root = Path(root)
    out = []
    for p in root.rglob('*'):
        parts = p.relative_to(root).parts
        if p.is_file() and parts != (MANIFEST_FINAL,) and parts[0] not in MANIFEST_OUTPUT_DIRS and '__pycache__' not in parts:
            out.append('/'.join(parts))
    return sorted(out)


def manifest_text(root: Path) -> str:
    root = Path(root)
    return ''.join(f'{sha(root / r)}  {r}\n' for r in manifest_rows(root))


def manifest_problems(root: Path, must_list=('BINDING_F163.json', 'contracts/offline_f163.json')) -> list[str]:
    """[] when MANIFEST_FINAL exists and equals the runner folder exactly (preflight), else the differences."""
    root = Path(root)
    m = root / MANIFEST_FINAL
    if not m.is_file():
        return [f'{MANIFEST_FINAL} missing (run bind_f163.py manifest after binding / sealing)']
    listed = {}
    for ln in m.read_text(encoding='utf-8').splitlines():
        if ln.strip():
            h, _s, rel = ln.partition('  ')
            listed[rel] = h
    probs = []
    have = manifest_rows(root)
    probs += [f'listed but absent: {r}' for r in sorted(set(listed) - set(have))]
    probs += [f'present but unlisted: {r}' for r in have if r not in listed]
    probs += [f'hash differs: {r}' for r in have if r in listed and sha(root / r) != listed[r]]
    probs += [f'not listed: {r}' for r in must_list if r not in listed]
    return probs
