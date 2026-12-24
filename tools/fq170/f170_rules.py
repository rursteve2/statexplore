"""Qualification runner 1.0.0-F170.0 (StatExplore v1.7.0 CFA/SEM integrated candidate, with the internal v1.6.4
corrections): the PREDECLARED rules that are new over runner 1.0.0-F163.0.

Standard library only. Design (as F163 over F162): the F163 rules module `f163_rules.py` (tools/fq163, unchanged, shipped
in the same runner folder; it re-exports f162_rules / f161_rules / f160_rules) stays the single source of everything F170
inherits; this module re-exports it (explicitly below, every other public F163 name through the module `__getattr__`) and
overrides ONLY what v1.7.0 changes. Everything here is fixed BEFORE a v1.7.0 candidate exists; a candidate value that
differs is a refusal, never a rebind.

What F170 changes (and nothing else):
  * identity: runner 1.0.0-F170.0 (predecessor 1.0.0-F163.0), candidate 1.7.0, source root statexplore-1.7.0, the 1.7.0
    archive names; the v1.6.3 build 45b4b87 joins the required ancestors; worker.R / r/packages.lock.json pins unchanged;
    the v1.7.0 additions lock r/packages_v170_additions.lock.json (lavaan 0.7-4, semTools, pbivnorm, quadprog; OWN-170-05)
    is predeclared as an additional source pin.
  * source-suite stages: every F163 stage (and the FREEZE162-01 placement) unchanged + NEW v164_<ws> stages for
    tests/test_v164_*.py (internal v1.6.4 corrections) and v170_<ws> stages for tests/test_v170_*.py; both leave the
    suite_g pool (under the F163 rule they were round-robin suite_g files). v164_other / v170_other must stay empty.
  * acceptance kit SX-ACC-1.7.0-1 = the SEALED SX-ACC-1.6.3-1 contract of the v1.6.3 binding (509 checks, 12 measurements,
    every pin byte-for-byte unchanged; inherited/acceptance_f163.json 542fddbe... = the sealed contracts/acceptance_f163.json
    listed in the committed v1.6.3 evidence manifest) + exactly the new case(s) NEW_CASE_IDS (CFA/SEM, tracker rows
    A01..E03), with exactly the predeclared new fixture pins NEW_FIXTURE_PINS (inherited pins unchanged).
  * ATA reference: the successor adapter / contract (ATA_REFERENCE): inherited ATA-CONTRACT-1.10.0 cases preserved, new
    SEM capture cases appended; runtime rule CANDIDATE_INVENTORY_1.7.0 (the R additions change the runtime inventory);
    the configured suite must not run fewer testcases than the accounted v1.6.3 configured run (471).
  * PF: the PF v0.19.0 / v0.19.1 pins and the BLOCKED PF130 placeholder of F162 / F163 unchanged; the pending cumulative
    PF v0.19.2 is tracked separately (PF0192_PENDING, unique ids, never a round input).
  * dispositions: performance (PERF170-REV-1: target = the final v1.7.0 portable; optional block v1.6.3, OWN-170-08;
    required baselines v1.4.0 / v1.5.0 / v1.5.1) and offline REQUIRED, run by the owner personally; never DEFERRED.
  * Q1 = F163 Q1 + v164_* + v170_*; Q2 = F163 Q2 + q2_v164_aud163 (the AUD163 correction regressions under Q2
    conditions) + q2_v170_oracle (the independent numerical suites under Q2 conditions).
  * host path (FREEZE163-02 successor): the runner-root limit is derived per planned stage from MEASURED depths
    (STAGE_DEPTH, tools/fq170/f170_root.py) instead of one fixed number; GENERAL_ROOT_MAX (20) still applies to every root.
  * stage processes / evidence (FREEZE163-03 successor): runner.command delegates to f170_proc.run_tree (Job Object
    stage trees), resume keeps every attempt append-only and seals it (begin_attempt / finish_attempt), the round's
    evidence ZIP is written by f170_proc.seal_evidence (wired by tools/fq170/port_f170.py).
  * suite of record: STATEXPLORE_R_LIB_EXTRA is a path-separator list that REPLACES both addition libraries; the
    suite-of-record script must therefore receive BOTH (v1.6.0 additions and v1.7.0 additions; LATER.md INFRA).
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq163'):           # runner folder (modules side by side) or the repository tools/
    if (_p / 'f163_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import f163_rules as F163  # noqa: E402
import f170_root as ROOTRULE  # noqa: E402
from f163_rules import (  # noqa: E402,F401  (inherited unchanged: re-exported)
    ATA_SUITE_STAGE, FIXTURE_SUBSTITUTION, NODE_ID, NOOP_CONTROL, PENDING_WS160, PENDING_WS161, PENDING_WS162,
    PENDING_WS163, PF018_PUBLIC_SHA256, PF018_SHA256, PF019_INVENTORY, PF019_MANIFEST, PF019_PARENT_MANIFEST, PF019_PENDING,
    PF019_PUBLIC_SHA256, PF019_RERUN_ACCEPTED, PF019_ROOT, PF019_SHA256, PF0191_PUBLIC_SHA256, PF0191_SHA256,
    PF130_V162_ARCHIVE, PF130_V162_PUBLIC_SHA256, PF130_V162_SHA256, PF130_V162_STATUS, Q1_NEW_F161, Q1_NEW_F162,
    Q1_NEW_F163, Q2_NEW_F161, Q2_NEW_F162, Q2_NEW_F163, REASON_CATEGORY, REPLACED_STAGES, RUNTIME_ADDITION, SANITIZED_PINS,
    SEPARATE_ROUNDS, SKIP_CATEGORIES, SUITE_GROUPS, V150_STAGES, V151_STAGES, V160_REFERENCE, V160_STAGES,
    V161_FILE_STAGES, V161_REFERENCE, V161_STAGES, V162_REFERENCE, V162_STAGES, V163_STAGES, WS150, WS151, WS160, WS161,
    WS162, WS163, X161_IDS, X162_IDS, X163_IDS, Refused, _workstream, category_of, contract_from_module, load_declared,
    match_skips, refuse, sha)


def __getattr__(name):           # every other public F163 name (and through it F162 / F161 / F160) is inherited unchanged
    if name.startswith('__'):
        raise AttributeError(name)
    return getattr(F163, name)


VERSION = '1.0.0-F170.0'
PREDECESSOR = '1.0.0-F163.0'
CANDIDATE_VERSION = '1.7.0'
SOURCE_ROOT = 'statexplore-1.7.0'
ARCHIVES = {**F163.ARCHIVES,
            'source': 'statexplore-1.7.0-source.zip', 'portable': 'StatExplore-1.7.0-portable.zip',
            'kit': 'StatExplore-1.7.0-Acceptance-Kit.zip', 'ata': 'StatExplore-1.7.0-ATA-Pilot-Kit.zip'}
ANCESTORS = {'v1.6.3': '45b4b87102fc18c200d890619e0be84f9ed775e1', **F163.ANCESTORS}
SOURCE_PINS = dict(F163.SOURCE_PINS)                 # worker.R / r/packages.lock.json unchanged (hard constraint)
# v1.7.0 additions lock (OWN-170-05; written by workstream infra): predeclared; a different candidate file is a refusal
SOURCE_PINS_NEW = {'r/packages_v170_additions.lock.json': 'bbc53b47a0fa22615244152677302781bbc0aa9458ec37f39eddf5c61f471ccc'}
RUNTIME_ADDITION_V170 = {'lavaan': '0.7-4', 'pbivnorm': '0.6.0', 'quadprog': '1.5-8', 'semTools': '0.5-10'}

# the sealed values of the v1.6.3 binding (the evidence copy
# tests/fixtures/v163/PF130_candidate/bound_v1.6.3-45b4b87/runner/BINDING_F163.json e2e60d5c...; read only; history;
# binding_status PARTIAL = the owner-run perf placeholders, as sealed)
V163_REFERENCE = {
    'runner': '1.0.0-F163.0', 'build_commit': '45b4b87102fc18c200d890619e0be84f9ed775e1',
    'binding_sha256': 'e2e60d5c5171cf8863faaafdad8dd0276b3fb7c6356679ea2f432fe46690be15',
    'portable_sha256': 'e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f',
    'source_sha256': 'a2c5354fc6b0b1ff1c313dcb69d5202f745aa27141eb886d5aa04f3cda6fc361',
    'kit_sha256': '2e569348ac122ce1c82813def6af8f672363c63ccb7b616aa9af21acf098863c',
    'ata_kit_sha256': '6d642d07f6803d02bb30b731e19c1bdec27f4d51d33641e8e63164465b2a0dce',
    'acceptance_contract_sha256': '542fddbe28a6365246f0f48d0269ac92d892df010c9abafd32ea07fe4db8d719',
    'offline_contract_sha256': 'c28463abff4795843060b06a79b1a22dcbf4dd7aeae4f74c7e6accac8ccd4390',
    'ata': {'adapter': '0.11.3', 'contract': 'ATA-CONTRACT-1.10.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.6.0',
            'configured_testcases': 471, 'configured_subtests': 15},
    'runtime_inventory': {'rule': 'CANDIDATE_INVENTORY_1.6.0', 'files': 8882, 'packages': 159}}
EVIDENCE_V163_BINDING = 'tests/fixtures/v163/PF130_candidate/bound_v1.6.3-45b4b87/runner/BINDING_F163.json'
EVIDENCE_V163_MANIFEST = 'tests/fixtures/v163/PF130_candidate/bound_v1.6.3-45b4b87/runner/RUNNER_SHA256SUMS_F163.txt'

# ---------------------------------------------------------------------------------------------- source-suite stages
WS164 = ('aud163', 'runner')                       # internal v1.6.4 corrections (v164/fix, v164/run)
WS170 = ('cfa', 'gui', 'integ', 'kit', 'meas', 'oracle', 'path', 'register', 'res', 'sem')
PENDING_WS170 = ()                                # written in parallel: may be empty until merged; () before the build commit
V164_STAGES = [f'v164_{w}' for w in WS164] + ['v164_other']
V170_STAGES = [f'v170_{w}' for w in WS170] + ['v170_other']
SOURCE_STAGES = list(F163.SOURCE_STAGES) + V164_STAGES + V170_STAGES


def suite_stage(rel: str) -> str | None:
    """F163 file rule unchanged; tests/test_v164_<ws>_*.py -> v164_<ws>, tests/test_v170_<ws>_*.py -> v170_<ws>
    (else v164_other / v170_other)."""
    if rel.startswith('tests/test_v164_'):
        return 'v164_' + _workstream(rel, 'tests/test_v164_', WS164)
    if rel.startswith('tests/test_v170_'):
        return 'v170_' + _workstream(rel, 'tests/test_v170_', WS170)
    return F163.suite_stage(rel)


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
ACCEPTANCE_CONTRACT = 'SX-ACC-1.7.0-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.6.3-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f163.json'     # the SEALED contract file of the v1.6.3 binding
INHERITED_ACCEPTANCE_SHA256 = V163_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 509, 12
# the kit case ids (src/statexplore/acceptance/cases_v170.py, kit fork of this workstream), in this order: one per tracker
# row A01..E03 + the input-regeneration guard (no measurement)
S170_IDS = ['S170.inputs.regenerated',
            'S170.A01.efa_copy_recorded',
            'S170.A02.builder_refusals',
            'S170.A03.roundtrip_stale_export',
            'S170.B01.implied_matrix',
            'S170.B02.ml_mlr_estimates_fit',
            'S170.B03.fiml_listwise_samples',
            'S170.B04.wlsmv_thresholds',
            'S170.B05.ordinal_refusals_binary',
            'S170.B06.designed_failures_flagged',
            'S170.B07.nested_comparisons',
            'S170.B08.additional_models',
            'S170.C05.observed_mediation_exact',
            'S170.C06.latent_mediation',
            'S170.C07.bootstrap_seed_failures',
            'S170.C08.latent_interaction_refused',
            'S170.D01.reliability_ave_htmt',
            'S170.D02.invariance_partial',
            'S170.D03.ordinal_threshold_shift',
            'S170.D04.group_structural_paths',
            'S170.E01.outputs_agree',
            'S170.E02.projects_recovery_replay',
            'S170.E03.stress_cancel_no_orphans']
NEW_CASE_IDS = {'S170': S170_IDS}
NEW_CASES = list(NEW_CASE_IDS)
NEW_FIXTURE_PINS: dict = {}                        # new kit fixture name -> SHA-256 (only these may be added)
# S170 consumes exactly one INHERITED pinned fixture (the older project of E02); its inputs are regenerated in the case
NEW_CASE_FIXTURES: dict = {'S170': ['StatExplore_Test52S_Persistence.sxp']}
PENDING_CASES: list = []


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """Bind-time rule for SX-ACC-1.7.0-1 (the F163 rule one version further). `new` = contract_from_module(candidate
    contract.py) (case_order optional); `inherited` = the sealed contracts/acceptance_f163.json (SX-ACC-1.6.3-1). Every
    inherited case / id / measurement, every inherited fixture pin, manual fixture and inherited case-fixture list
    unchanged; exactly the new cases NEW_CASE_IDS (ids and order), no new measurement; the only new fixture pins are
    NEW_FIXTURE_PINS (exact SHA-256) and the new case consumes exactly NEW_CASE_FIXTURES."""
    if new.get('contract') != ACCEPTANCE_CONTRACT or inherited.get('contract') != INHERITED_ACCEPTANCE:
        refuse('CONTRACT_MISMATCH', f'contracts {new.get("contract")} / {inherited.get("contract")}')
    if not all(NEW_CASE_IDS.values()):
        refuse('UNBOUND_PLACEHOLDER', 'the new case ids are not predeclared yet (f170_rules.NEW_CASE_IDS)')
    inv, meas = new['inventory'], new['measurements']
    if sum(map(len, inherited['inventory'].values())) != INHERITED_CHECKS or sum(map(len, inherited['measurements'].values())) != INHERITED_MEASUREMENTS:
        refuse('CONTRACT_MISMATCH', f'the inherited contract is not the {INHERITED_CHECKS} / {INHERITED_MEASUREMENTS} of {INHERITED_ACCEPTANCE}')
    for c, ks in inherited['inventory'].items():
        if inv.get(c) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited case {c} changed')
    for c, ks in inherited['measurements'].items():
        if meas.get(c, []) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited measurements of {c} changed')
    if {n: h for n, h in new['fixtures'].items() if n in inherited['fixtures']} != inherited['fixtures']:
        refuse('CONTRACT_MISMATCH', f'inherited fixture pins differ from the sealed {INHERITED_ACCEPTANCE} ones')
    if {n: h for n, h in new['fixtures'].items() if n not in inherited['fixtures']} != NEW_FIXTURE_PINS:
        refuse('CONTRACT_MISMATCH', 'new fixture pins differ from the predeclared NEW_FIXTURE_PINS')
    if new.get('manual_fixtures') != inherited.get('manual_fixtures'):
        refuse('CONTRACT_MISMATCH', 'manual fixtures changed')
    for n, h in SANITIZED_PINS.items():
        if new['fixtures'].get(n) != h:
            refuse('CONTRACT_MISMATCH', f'{n} is not pinned to the sanitized fixture {h[:12]}')
    if 'case_fixtures' in new and 'case_fixtures' in inherited:
        if {c: v for c, v in new['case_fixtures'].items() if c in inherited['case_fixtures']} != inherited['case_fixtures']:
            refuse('CONTRACT_MISMATCH', 'inherited case fixture lists changed')
        for c in NEW_CASES:
            if list(new['case_fixtures'].get(c) or []) != list(NEW_CASE_FIXTURES.get(c) or []):
                refuse('CONTRACT_MISMATCH', f'{c} fixture list differs from the predeclared one')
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
        refuse('CONTRACT_MISMATCH', 'the new case is not in the contract case order')
    if set(PENDING_CASES) & set(inv):
        refuse('CONTRACT_MISMATCH', 'a reserved case is in the inventory without a contract revision')
    return {'checks': sum(map(len, inv.values())), 'measurements': sum(map(len, meas.values())),
            'inherited_checks': INHERITED_CHECKS, 'new': {c: len(ids) for c, ids in NEW_CASE_IDS.items()}}


# ----------------------------------------------------------------------------------------------- ATA / runtime
# @@ATA: the successor adapter's new SEM capture cases (qa/ata_adapter, contract ATA_REFERENCE['contract'])
ATA_NEW_CASES = ['ATA-228', 'ATA-229', 'ATA-230', 'ATA-231', 'ATA-232', 'ATA-233']   # A1 capture only (no GUI route)
ATA_NEW_REFUSAL_CASES: list = []                # ATA-230 / ATA-233 refusals are scored as contract checks (CONTRACT_PASS)
ATA_V0120_TESTCASES = 21                        # qa/ata_adapter/tests/test_v0120.py (ATA_X21_LIVE=1, ATA_LEGACY113_ZIPS set)
ATA_REFERENCE = {**F163.ATA_REFERENCE, 'adapter': '0.12.0', 'contract': 'ATA-CONTRACT-1.11.0',
                 'inherited_contract': 'ATA-CONTRACT-1.10.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.7.0',
                 'inherited_runtime_rule': 'CANDIDATE_INVENTORY_1.6.0',
                 'packages': F163.ATA_REFERENCE['packages'] + len(RUNTIME_ADDITION_V170),
                 'pilot_kit_dir': 'StatExplore-1.7.0-ATA-Pilot-Kit', 'new_cases_v170': ATA_NEW_CASES,
                 'new_refusal_cases_v170': ATA_NEW_REFUSAL_CASES,
                 'inherited_configured_inventory': V163_REFERENCE['ata']['configured_testcases'],
                 # F170: the configured suite must also run the successor adapter's own tests (471 + 21 = 492)
                 'configured_inventory_min': V163_REFERENCE['ata']['configured_testcases'] + ATA_V0120_TESTCASES,
                 'controller_source_digest': '2d9f1d7cdd0ff2c051c26e48fdbb54d0a2264380394811ea62fbf8293cd196b4',   # freeze: INVENTORY_BOUND_170 = True and x21 reference copies refreshed (b04 + fix2 provenance re-pin) (was 01de5ee8…)
                 'legacy_adapter': {'adapter': '0.11.3', 'controller_digest_prefix': '09fc05e2', 'runtime_rule': 'CANDIDATE_INVENTORY_1.6.0'}}

# --------------------------------------------------------------------------------------------- PF
# PF v0.19.0 / v0.19.1 pins and the BLOCKED PF130 placeholder are inherited unchanged (f163_rules re-exports them).
# The pending cumulative PF v0.19.2 is tracked separately; its ids are unique and never reused by a v1.7.0 kit fixture.
PF0192_PENDING = {'id': 'PF-0.19.2-PENDING', 'status': 'PENDING_CUMULATIVE_NOT_A_ROUND_INPUT',
                  'item_ids': ['PF192-P01', 'PF192-P02', 'PF192-P03'],   # = tools/release/mk_release_v170.py defaults
                  'note': 'cumulative PF v0.19.2 (PF130 bindings of the v1.6.2 dc386fb, v1.6.3 45b4b87 and frozen v1.7.0 '
                          'builds) is built after finalization; until then it is a tracked PENDING item, never bound and never '
                          'a round input; new v1.7.0 kit fixtures use their own FX170-* ids'}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'OWN-160-03 / -12 / -20 / -21 (PERF-REV-1 / -2), re-confirmed for the v1.6.x '
                                                        'correctives and by OWN-170-08 for v1.7.0: target = the final v1.7.0 '
                                                        'portable, optional block v1.6.3, required baselines v1.4.0 / v1.5.0 / '
                                                        'v1.5.1; protocol tools/perf_protocol_v170_rev1.json; run personally by '
                                                        'the owner (G4 PENDING_OWNER until then); never DEFERRED, no pass '
                                                        'transferred from v1.6.3'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02 method (program-path outbound block of every bundled executable '
                                                           'of the final v1.7.0 portable, one elevation, the general firewall stays '
                                                           'enabled); run personally by the owner (G4 PENDING_OWNER until then); '
                                                           'never DEFERRED'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F170 = list(V164_STAGES) + list(V170_STAGES)
Q2_NEW_F170 = ['q2_v164_aud163', 'q2_v170_oracle']
Q2_SUITES = {**F163.Q2_SUITES, 'q2_v164_aud163': ('aud163',), 'q2_v170_oracle': ('oracle', 'cfa_oracle')}
Q2_SUITE_STAGES = {**F163.Q2_SUITE_STAGES, 'q2_v164_aud163': V164_STAGES, 'q2_v170_oracle': V170_STAGES}

# ------------------------------------------------------------------------------------------------ host path
GENERAL_ROOT_MAX = ROOTRULE.GENERAL_ROOT_MAX       # 20 (inherited general rule)
ROOT_MAX_CHARS = GENERAL_ROOT_MAX                  # the inherited name (stages without a declared depth)
# Measured deepest relative path below the runner root of every stage that runs a nested runner assembly
# (f170_root.measure_assembly; WS_KIT_NOTES.md, evidence ev/kit/depth). A stage missing here keeps the general rule.
STAGE_DEPTH = {
    **ROOTRULE.STAGE_DEPTH,      # v163_kit 249: Q1\W\tmp_v163_kit\fq1630\ (25) + F163 assembly (224), FREEZE163-02
    'v160_kit': 205,             # Q1\W\tmp_v160_kit\fq160b0\ (26) + F160 assembly mk_runner.py (179, measured)
    'v161_kit': 219,             # Q1\W\tmp_v161_kit\fq1610\ (25) + F161 assembly (194, measured)
    'v162_kit': 234,             # Q1\W\tmp_v162_kit\fq1620\ (25) + F162 assembly (209, measured)
    'v164_runner': 248,          # Q1\W\tmp_v164_runner\m0\ (24) + F163 assembly (224) (test_v164_runner measured assembly)
    'v170_kit': 252,             # Q1\W\tmp_v170_kit\fq1700\ (25) + F170 assembly (227, measured); see WS_KIT_NOTES.md
}
TARGET_ROOT = 'E:\\q7'                             # 5 characters; any root of at most root_limit(Q1)[0] characters works


def root_limit(stages):
    return ROOTRULE.root_limit(stages, STAGE_DEPTH)


def root_problem(root, stages) -> str | None:
    """FREEZE163-02 successor preflight: None when every planned stage fits below `root`, else the refusal text."""
    return ROOTRULE.root_problem(root, stages, STAGE_DEPTH)


def root_length_problem(root, stages=None) -> str | None:
    """Inherited call signature (combined.py / mk_runner): with no stage list, every Q1 + Q2 stage is planned."""
    return root_problem(root, list(stages) if stages is not None else all_planned_stages())


def all_planned_stages() -> list[str]:
    return sorted(set(SOURCE_STAGES) | set(Q2_NEW_F170) | set(STAGE_DEPTH))


# ------------------------------------------------------------------------------------------------ suite of record
R_LIB_EXTRA_LIBRARIES = ('v1.6.0 additions (r/library_v160 target, r/packages_v160_additions.lock.json)',
                         'v1.7.0 additions (r/library_v170 target, r/packages_v170_additions.lock.json)')


def r_lib_extra(libs, sep=';') -> str:
    """STATEXPLORE_R_LIB_EXTRA for the suite of record: BOTH addition libraries, in search order, joined by the
    Windows path separator. One library (the F163 --extra-lib) would silently drop the other (LATER.md INFRA)."""
    libs = [str(x) for x in (libs or [])]
    if len(libs) != len(R_LIB_EXTRA_LIBRARIES) or len(set(libs)) != len(libs) or any(not x or sep in x for x in libs):
        refuse('BINDING_MALFORMED', f'the suite of record needs exactly {len(R_LIB_EXTRA_LIBRARIES)} distinct addition libraries '
                                    f'({"; ".join(R_LIB_EXTRA_LIBRARIES)}), got {libs}')
    return sep.join(libs)


# ------------------------------------------------------------------------------------------------ runner manifest
MANIFEST_FINAL = 'RUNNER_SHA256SUMS_F170.txt'
MANIFEST_ASSEMBLY = 'RUNNER_SHA256SUMS_F170_ASSEMBLY.txt'
MANIFEST_OUTPUT_DIRS = tuple(F163.MANIFEST_OUTPUT_DIRS)
MANIFEST_LATE_OWNERS = F163.MANIFEST_LATE_OWNERS


def manifest_rows(root: Path) -> list[str]:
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


def manifest_problems(root: Path, must_list=('BINDING_F170.json', 'contracts/offline_f170.json')) -> list[str]:
    root = Path(root)
    m = root / MANIFEST_FINAL
    if not m.is_file():
        return [f'{MANIFEST_FINAL} missing (run bind_f170.py manifest after binding / sealing)']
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
