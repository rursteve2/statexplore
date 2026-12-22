"""Qualification runner 1.0.0-F162.0 (StatExplore v1.6.2 corrective): the PREDECLARED rules that are new over runner
1.0.0-F161.0.

Standard library only. Design (as F161 over F160): the F161 rules module `f161_rules.py` (tools/fq161, unchanged, shipped
in the same runner folder; it re-exports the unchanged `f160_rules.py`) stays the single source of everything F162
inherits; this module re-exports it and overrides ONLY what v1.6.2 changes. The inherited objects are the same objects
(`Refused` included). Everything here is fixed BEFORE a v1.6.2 candidate exists; a candidate value that differs is a
refusal, never a rebind.

What F162 changes (and nothing else):
  * identity: runner 1.0.0-F162.0 (predecessor 1.0.0-F161.0), candidate 1.6.2, source root statexplore-1.6.2, the 1.6.2
    archive names; the v1.6.1 build e23cff2 joins the required ancestors; worker.R / packages.lock.json pins unchanged.
  * source-suite stages: every F161 stage unchanged + NEW v162_<ws> stages for tests/test_v162_*.py (WS162: aud161, kit,
    records; else v162_other). test_v162_* files leave the suite_g round-robin pool, so suite_g1..8 are exactly the F161
    lists of the same tree without them. FREEZE162-01: tests/test_v161_pf0191.py was added after the v1.6.1 build
    (a0d69ea4) and has no stage under the F161 file rule (it fell into v161_other); F162 names it explicitly in the
    v161_pf019 stage it belongs to (V161_FILE_STAGES) - no other v1.6.1 file moves.
  * acceptance kit SX-ACC-1.6.2-1 = the SEALED SX-ACC-1.6.1-1 contract of the v1.6.1 binding (495 checks, 12
    measurements, every fixture pin, case fixture and manual fixture byte-for-byte unchanged; inherited/acceptance_f161.json
    7ae91df5... = its regeneration from e23cff2:src/statexplore/acceptance/contract.py) + exactly one new case X162
    (X162_IDS, in this order; no measurement, no fixture) = 502 / 12.
  * ATA reference: adapter 0.11.2 (candidate version 1.6.2), ATA-CONTRACT-1.10.0 unchanged, runtime rule
    CANDIDATE_INVENTORY_1.6.0 unchanged; the configured suite must not run fewer testcases than the accounted v1.6.1
    configured run (455).
  * PF: every PF stage unchanged (pf019 verifies the immutable PF v0.19.0 archive, as in F161). PF v0.19.1 (PF130 bound to
    the v1.6.1 candidate e23cff2, a0d69ea4) is the current fixture archive: pinned (PF0191_SHA256 / PF0191_PUBLIC_SHA256 =
    tools/pf019/expected_*_v0191.sha256) and bound as inputs.pf0191 (`bind_f162.py hashes --pf0191`). The re-bind of PF130
    to the v1.6.2 candidate is a PLACEHOLDER (PF130_V162_SHA256 is None, like F161's PF019 pins before its build):
    `hashes --pf130-v162` is refused (UNBOUND_PLACEHOLDER) and the binding records it BLOCKED until the pin is set.
  * dispositions: performance and offline REQUIRED, run by the owner personally; never DEFERRED.
  * Q1 = F161 Q1 + the v162_* stages; Q2 = F161 Q2 + q2_v162_aud161 (the AUD161 regression file under Q2 conditions).
  * host path: the short-root rule of F161 unchanged (20 characters; target root E:\\sx162fq).
  * runner manifest (audit finding on RUNNER_SHA256SUMS_F161.txt): the assembly manifest is history; the FINAL manifest
    RUNNER_SHA256SUMS_F162.txt is written by `bind_f162.py manifest` after binding / sealing and checked by
    `bind_f162.py preflight` (MANIFEST_* below).
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq161'):           # runner folder (modules side by side) or the repository tools/
    if (_p / 'f161_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
import f161_rules as F161  # noqa: E402
from f161_rules import (  # noqa: E402,F401  (inherited unchanged: re-exported)
    ATA_SUITE_STAGE, FIXTURE_SUBSTITUTION, NODE_ID, NOOP_CONTROL, PENDING_WS160, PENDING_WS161, PF018_PUBLIC_SHA256,
    PF018_SHA256, PF019_INVENTORY, PF019_MANIFEST, PF019_PARENT_MANIFEST, PF019_PENDING, PF019_PUBLIC_SHA256,
    PF019_RERUN_ACCEPTED, PF019_ROOT, PF019_SHA256, Q1_NEW_F161, Q2_NEW_F161, REASON_CATEGORY, REPLACED_STAGES,
    RUNTIME_ADDITION, SANITIZED_PINS, SEPARATE_ROUNDS, SKIP_CATEGORIES, SUITE_GROUPS, V150_STAGES, V151_STAGES,
    V160_REFERENCE, V160_STAGES, V161_STAGES, WS150, WS151, WS160, WS161, X161_IDS, Refused, _workstream, category_of,
    contract_from_module, load_declared, match_skips, refuse, sha)

VERSION = '1.0.0-F162.0'
PREDECESSOR = '1.0.0-F161.0'
CANDIDATE_VERSION = '1.6.2'
SOURCE_ROOT = 'statexplore-1.6.2'
ARCHIVES = {**F161.ARCHIVES,
            'source': 'statexplore-1.6.2-source.zip', 'portable': 'StatExplore-1.6.2-portable.zip',
            'kit': 'StatExplore-1.6.2-Acceptance-Kit.zip', 'ata': 'StatExplore-1.6.2-ATA-Pilot-Kit.zip',
            'pf0191': 'StatExplore_Permanent_Fixtures_v0.19.1.zip', 'pf0191_public': 'StatExplore_Permanent_Fixtures_v0.19.1.public-1.zip'}
# PF v0.19.1 (a0d69ea4: PF130 bound from the frozen v1.6.1 candidate e23cff2; tools/pf019/expected_zip_v0191.sha256 /
# expected_public_zip_v0191.sha256): the current fixture archive, append-only over v0.19.0. `hashes --pf0191` accepts only these bytes.
PF0191_SHA256 = 'a0b17d28cec64f9736d247b5957869d4b6109ede210907b37cbbfcebf6f7f881'
PF0191_PUBLIC_SHA256 = 'c6ed26c9463d0c5fba04a60c89aa094f99286e58e2fb34dd90134d9bce41f168'
# PF130 re-bound to the v1.6.2 candidate (after its gates, as v1.6.1 phase B step 10): PLACEHOLDER until the pf work binds
# it (archive name and both pins set together, before that archive is bound into a runner). BLOCKED while None.
PF130_V162_ARCHIVE: str | None = None
PF130_V162_SHA256: str | None = None
PF130_V162_PUBLIC_SHA256: str | None = None
PF130_V162_STATUS = ('BLOCKED: PLACEHOLDER - PF130 is bound to the v1.6.1 candidate in PF v0.19.1; its re-bind to the v1.6.2 '
                     'candidate happens after the v1.6.2 gates (f162_rules.PF130_V162_*; bind_f162.py hashes --pf130-v162)')
ANCESTORS = {'v1.6.1': 'e23cff25a7e8afa05b87ae0aad8d3f8ae00e6e69', **F161.ANCESTORS}
SOURCE_PINS = dict(F161.SOURCE_PINS)                 # worker.R / r/packages.lock.json unchanged (hard constraint)

# the sealed values of the v1.6.1 binding (E:\sx161fq\BINDING_F161.json = the evidence copy
# tests/fixtures/v161/PF130_candidate/bound_v1.6.1-e23cff2/runner/BINDING_F161.json 7c2c7d92...; read only; history)
V161_REFERENCE = {
    'runner': '1.0.0-F161.0', 'build_commit': 'e23cff25a7e8afa05b87ae0aad8d3f8ae00e6e69',
    'binding_sha256': '7c2c7d92add9e05bfc0b7a6355c784890406b709d2316581bc076fcc38c65531',
    'portable_sha256': '6a86f9a05f3ab59912f741eb78b85fbd4aedbc52682c73d50dd4d17f5c9b0b42',
    'source_sha256': '9ead5e0eb3be7e0c9409aab7d99b2c1d249a9aebf1e664d5c4db82907092cb0f',
    'kit_sha256': '48b6e43ad3f3e78f9c3c1b812c24e29f5665a0e49311b2ee055bd8db81289edb',
    'ata_kit_sha256': '59c21b7741c466f6e5221322058e4d6afd54fccda362d80e32ffee8041148a6b',
    'acceptance_contract_sha256': '7ae91df5ab21a574094cda5e46cf93e7cf89299a04ab36c02323f1940772fb71',
    'offline_contract_sha256': '87971ad49239483ffbbcdf23ed9227b66aae5d56ae8eeb387b780e210aec8e39',
    'ata': {'adapter': '0.11.1', 'contract': 'ATA-CONTRACT-1.10.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.6.0',
            'configured_testcases': 455, 'configured_subtests': 15}}

# ---------------------------------------------------------------------------------------------- source-suite stages
WS162 = ('aud161', 'kit', 'records')
PENDING_WS162 = ()                                  # records merged (v162/rec) before the build commit: no stage may be empty
V162_STAGES = [f'v162_{w}' for w in WS162] + ['v162_other']
SOURCE_STAGES = SUITE_GROUPS + V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES
# FREEZE162-01: v1.6.1 test files added after the v1.6.1 build whose name the F161 rule does not place; named explicitly
V161_FILE_STAGES = {'tests/test_v161_pf0191.py': 'v161_pf019'}


def suite_stage(rel: str) -> str | None:
    """F161 file rule unchanged (+ V161_FILE_STAGES); tests/test_v162_<ws>_*.py -> v162_<ws> (else v162_other)."""
    if rel.startswith('tests/test_v162_'):
        return 'v162_' + _workstream(rel, 'tests/test_v162_', WS162)
    if rel in V161_FILE_STAGES:
        return V161_FILE_STAGES[rel]
    return F161.suite_stage(rel)


def suite_groups(files) -> dict:
    files = sorted(files)
    if len(files) != len(set(files)) or not all(f.startswith('tests/test_') and f.endswith('.py') and f.count('/') == 1 for f in files):
        refuse('BINDING_MALFORMED', 'source test files must be unique tests/test_*.py paths')
    legacy = [f for f in files if suite_stage(f) is None]
    groups = {g: legacy[i::8] for i, g in enumerate(SUITE_GROUPS)}
    for s in V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES:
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
ACCEPTANCE_CONTRACT = 'SX-ACC-1.6.2-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.6.1-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f161.json'     # the SEALED contract file of the v1.6.1 binding
INHERITED_ACCEPTANCE_SHA256 = V161_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 495, 12
X162_IDS = ['X162.date.excel_blank_refused', 'X162.date.positive_control', 'X162.date.oracle_grid', 'X162.date.type_safety',
            'X162.reshape.declared_coding', 'X162.inspect.decimal_spacing', 'X162.gui.inspector_dates']
NEW_CASE_IDS = {'X162': X162_IDS}
NEW_CASES = list(NEW_CASE_IDS)
PENDING_CASES: list = []


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """Bind-time rule for SX-ACC-1.6.2-1 (the F161 rule one version further). `new` = contract_from_module(candidate
    contract.py) (case_order optional); `inherited` = the sealed contracts/acceptance_f161.json (SX-ACC-1.6.1-1). Every
    inherited case / id / measurement, every fixture pin, manual fixture and inherited case-fixture list unchanged;
    exactly one new case X162 with exactly X162_IDS (order included), no measurement, no fixture; no new fixture pin."""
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
        refuse('CONTRACT_MISMATCH', 'X162 is not in the contract case order')
    if set(PENDING_CASES) & set(inv):
        refuse('CONTRACT_MISMATCH', 'a reserved case is in the inventory without a contract revision')
    return {'checks': sum(map(len, inv.values())), 'measurements': sum(map(len, meas.values())),
            'inherited_checks': INHERITED_CHECKS, 'new': {c: len(ids) for c, ids in NEW_CASE_IDS.items()}}


# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_REFERENCE = {**F161.ATA_REFERENCE, 'adapter': '0.11.2', 'pilot_kit_dir': 'StatExplore-1.6.2-ATA-Pilot-Kit',
                 'inherited_configured_inventory': V161_REFERENCE['ata']['configured_testcases']}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'OWN-160-03 / -12 / -20 / -21 (PERF-REV-1 / -2), re-confirmed by OWN-161-02 for the '
                                                        'v1.6.x correctives; protocol tools/perf_protocol_v162_rev1.json; run personally by '
                                                        'the owner (G4 PENDING_OWNER until then); never DEFERRED, no pass transferred from v1.6.1'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02, re-confirmed by OWN-161-02 for the v1.6.x correctives: program-path '
                                                           'outbound block of every bundled executable of the v1.6.2 portable, one elevation; '
                                                           'run personally by the owner (G4 PENDING_OWNER until then); never DEFERRED'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F162 = list(V162_STAGES)
Q2_NEW_F162 = ['q2_v162_aud161']
Q2_SUITES = {**F161.Q2_SUITES, 'q2_v162_aud161': ('aud161',)}
Q2_SUITE_STAGES = {**F161.Q2_SUITE_STAGES, 'q2_v162_aud161': V162_STAGES}

# ------------------------------------------------------------------------------------------------ host path
ROOT_MAX_CHARS = F161.ROOT_MAX_CHARS          # unchanged (20); target root E:\sx162fq (10)


def root_length_problem(root) -> str | None:
    """None when the runner root is short enough, else the refusal text (BLOCKED before any stage)."""
    p = F161.root_length_problem(root)
    return None if p is None else p.replace('E:\\sx161fq', 'E:\\sx162fq')


# ------------------------------------------------------------------------------------------------ runner manifest
# Audit finding (v1.6.1): RUNNER_SHA256SUMS_F161.txt was written once at assembly (mk_runner_f161.py), before `bind` /
# `seal` and the offline fill rewrote BINDING_F161.json and contracts/offline_f161.json, so those two rows (and only
# those of the listed files) no longer matched the shipped runner. F162: the assembly manifest is kept as history
# (MANIFEST_ASSEMBLY, written by mk_runner_f162.py and never rewritten); the FINAL manifest MANIFEST_FINAL is written by
# `bind_f162.py manifest` after binding / sealing (and again after any later bind step) and verified by
# `bind_f162.py preflight` (every row equal, every runner file listed, nothing extra).
MANIFEST_FINAL = 'RUNNER_SHA256SUMS_F162.txt'
MANIFEST_ASSEMBLY = 'RUNNER_SHA256SUMS_F162_ASSEMBLY.txt'
MANIFEST_OUTPUT_DIRS = ('Q1', 'Q2', 'Results')    # top-level run output folders (each archive has its own SHA256SUMS)
MANIFEST_LATE_OWNERS = ('perf', 'evidence')       # placeholders that may stay open when the final manifest is written


def manifest_rows(root: Path) -> list[str]:
    """Relative paths of every runner file the final manifest lists (sorted; the top-level run output folders, any
    __pycache__ and the final manifest itself excluded; the assembly manifest is listed as history)."""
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


def manifest_problems(root: Path, must_list=('BINDING_F162.json', 'contracts/offline_f162.json')) -> list[str]:
    """[] when MANIFEST_FINAL exists and equals the runner folder exactly (preflight), else the differences."""
    root = Path(root)
    m = root / MANIFEST_FINAL
    if not m.is_file():
        return [f'{MANIFEST_FINAL} missing (run bind_f162.py manifest after binding / sealing)']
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
