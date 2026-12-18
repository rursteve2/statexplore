"""Qualification runner 1.0.0-F161.0 (StatExplore v1.6.1 corrective): the PREDECLARED rules that are new over runner
1.0.0-F160.0.

Standard library only. Design: the F160 rules module `f160_rules.py` (tools/fq160, unchanged, shipped in the same runner
folder) stays the single source of everything F161 inherits; this module re-exports it and overrides ONLY what v1.6.1
changes. The inherited objects are the same objects (`Refused` included), so `except f161_rules.Refused` also catches a
refusal raised by an inherited helper. Everything here is fixed BEFORE a v1.6.1 candidate exists; a candidate value that
differs is a refusal, never a rebind.

What F161 changes (and nothing else):
  * identity: runner 1.0.0-F161.0 (predecessor 1.0.0-F160.0), candidate 1.6.1, source root statexplore-1.6.1, the 1.6.1
    archive names; the v1.6.0 build 3b4309b joins the required ancestors; worker.R / packages.lock.json pins unchanged.
  * source-suite stages: every F160 stage and file rule unchanged + NEW v161_<ws> stages for tests/test_v161_*.py
    (WS161; pf / records may be empty until merged, not a refusal). test_v161_* files leave the suite_g round-robin pool,
    so suite_g1..8 are exactly the F160 lists of the same tree without them.
  * acceptance kit SX-ACC-1.6.1-1 = the SEALED SX-ACC-1.6.0-1 contract of the v1.6.0 binding (483 checks, 12 measurements,
    fixture pins incl. the OWN-160-14 sanitized 50S / 52S, case fixtures, manual fixtures: all byte-for-byte unchanged)
    + exactly one new case X161 (X161_IDS, in this order; no measurement, no fixture).
  * ATA reference: adapter 0.11.1 (candidate version 1.6.1), ATA-CONTRACT-1.10.0 unchanged, runtime rule
    CANDIDATE_INVENTORY_1.6.0 unchanged (no R package changed); the configured suite must not run fewer testcases than
    the accounted v1.6.0 configured run (447).
  * PF: PF v0.19.0 (workstream pf, merged) pinned (PF019_SHA256 / PF019_PUBLIC_SHA256); the pf019 stage REPLACES the
    inherited pf018 stage in Q1 and Q2: archive identity, the complete v0.19.0 manifest, every v0.18.0 member
    byte-identical, the campaign inventory's reference-rerun statuses; outcome REVIEW, never PASS on the inventory alone.
    PF v0.18.0 stays bound as the parent identity (inputs.pf018).
  * dispositions: performance and offline REQUIRED, run by the owner personally; never DEFERRED (G4 stays PENDING_OWNER
    until the owner's runs exist).
  * Q1 = F160 Q1 with pf019 in place of pf018 + the v161_* stages; Q2 = F160 Q2 with pf019 in place of pf018 +
    q2_v161_aud160 (the AUD160 regression file again under Q2 conditions).
  * host path: the bound runner must live under a short root (the v1.6.0 Q1 attempt 2 was BLOCKED by PathTooLongError
    under a 70-character root); a longer root is refused before any stage runs.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq160'):           # runner folder (both modules side by side) or the repository tools/
    if (_p / 'f160_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
import f160_rules as F160  # noqa: E402
from f160_rules import (  # noqa: E402,F401  (inherited unchanged: re-exported)
    ATA_SUITE_STAGE, FIXTURE_SUBSTITUTION, NODE_ID, NOOP_CONTROL, PENDING_WS160, PF018_PUBLIC_SHA256, PF018_SHA256,
    REASON_CATEGORY, RUNTIME_ADDITION, SANITIZED_PINS, SKIP_CATEGORIES, SUITE_GROUPS, V150_STAGES, V151_STAGES,
    V160_STAGES, WS150, WS151, WS160, Refused, _workstream, category_of, contract_from_module, load_declared,
    match_skips, refuse, sha)

VERSION = '1.0.0-F161.0'
PREDECESSOR = '1.0.0-F160.0'
CANDIDATE_VERSION = '1.6.1'
SOURCE_ROOT = 'statexplore-1.6.1'
ARCHIVES = {'source': 'statexplore-1.6.1-source.zip', 'portable': 'StatExplore-1.6.1-portable.zip',
            'kit': 'StatExplore-1.6.1-Acceptance-Kit.zip', 'ata': 'StatExplore-1.6.1-ATA-Pilot-Kit.zip',
            'pf018': 'StatExplore_Permanent_Fixtures_v0.18.0.zip', 'pf018_public': 'StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip',
            'pf019': 'StatExplore_Permanent_Fixtures_v0.19.0.zip', 'pf019_public': 'StatExplore_Permanent_Fixtures_v0.19.0.public-1.zip'}
# PF v0.19.0 (workstream pf, merged; re-cut 418f3c2 after the withdrawn first cut 3b521b36... (FREEZE161-02); tools/pf019/expected_zip.sha256 / expected_public_zip.sha256, docs/v1.6.1/
# WS_PF_NOTES.md section 5): set before the build commit. `bind_f161.py hashes --pf019` accepts only these bytes.
PF019_SHA256: str | None = '269f2d378453a22df3feb30a43788de757cc57bc2b1f35ea55ad436e30569128'
PF019_PUBLIC_SHA256: str | None = 'f706523e5717144e6ca08f3d5c2bb4e67ae6550d5b762e6fb3c2a60f4c6f6d7a'
PF019_ROOT = 'StatExplore_Permanent_Fixtures_v0.19.0'
PF019_MANIFEST = 'SHA256SUMS_v0190.txt'                 # complete manifest of v0.19.0 (every member but itself)
PF019_PARENT_MANIFEST = 'SHA256SUMS_v0180.txt'          # the v0.18.0 members, carried byte-identical (append-only)
PF019_INVENTORY = 'PF105_130/CAMPAIGN_INVENTORY_v0190.csv'
PF019_RERUN_ACCEPTED = ('REFERENCE_PASS', 'REFERENCE_PASS_WITH_DEFERRALS', 'NO_REFERENCE_SCRIPT')
PF019_PENDING = {'PF130': 'PENDING_CANDIDATE'}          # bound after the gates (bind_pf130.py -> PF v0.19.1)
# F161: the pf019 stage replaces the inherited pf018 stage in Q1 and Q2 (v0.19.0 contains every v0.18.0 member
# byte-identical, checked by the stage); inputs.pf018 stays bound as the parent's identity.
REPLACED_STAGES = {'pf018': 'pf019'}
ANCESTORS = {'v1.6.0': '3b4309b47641b6deb65977f7d58f5e85f158ab63', **F160.ANCESTORS}
SOURCE_PINS = dict(F160.SOURCE_PINS)                 # worker.R / r/packages.lock.json unchanged (hard constraint)

# the sealed values of the v1.6.0 binding (E:\sx160fq\BINDING_F160.json, read only; history)
V160_REFERENCE = {
    'runner': '1.0.0-F160.0', 'build_commit': '3b4309b47641b6deb65977f7d58f5e85f158ab63',
    'portable_sha256': '92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647',
    'exe_sha256': '5066ef9837fd266c8868e7cd1d446da342b28b727076dcff70af185609dddf15',
    'source_sha256': 'b6f3f2be14b7e87c09c4ddd1e606926e948712d20a1991cadf971568280b525e',
    'kit_sha256': '9aa72e7a559eec840ed4b30f4964017f1b5145b0e606ce7f1933d28255148e5c',
    'ata_kit_sha256': 'e15a8ca34e9cb2e07107b1fba765b0e932636741b9773f15299ee069f6acc2d5',
    'acceptance_contract_sha256': 'a95b7aa84f1fc7936fb7605c17dc76fb069000a3da82f4db1004d93c8c16ac61',
    'offline_contract_sha256': '2451d0cfd57e33eaecbe4f5900d8f677e39d72384090242f163ec231927da6a4',
    'ata': {'adapter': '0.11.0', 'contract': 'ATA-CONTRACT-1.10.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.6.0',
            'controller_digest': 'd4fda1f6073061ae4281ba5eda3b785761ed642460136db4ad3213cbb56c5656', 'configured_testcases': 447,
            'configured_subtests': 15}}

# ---------------------------------------------------------------------------------------------- source-suite stages
WS161 = ('aud160', 'trace', 'kit', 'pf019', 'records')   # pf019: tests/test_v161_pf019.py (workstream pf, merged)
PENDING_WS161: tuple = ()                            # every v1.6.1 workstream is merged (pf: cd91a53)
V161_STAGES = [f'v161_{w}' for w in WS161] + ['v161_other']
SOURCE_STAGES = SUITE_GROUPS + V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES


def suite_stage(rel: str) -> str | None:
    """F160 file rule unchanged; tests/test_v161_<ws>_*.py -> v161_<ws> (else v161_other); None for a suite_g file."""
    if rel.startswith('tests/test_v161_'):
        return 'v161_' + _workstream(rel, 'tests/test_v161_', WS161)
    return F160.suite_stage(rel)


def suite_groups(files) -> dict:
    files = sorted(files)
    if len(files) != len(set(files)) or not all(f.startswith('tests/test_') and f.endswith('.py') and f.count('/') == 1 for f in files):
        refuse('BINDING_MALFORMED', 'source test files must be unique tests/test_*.py paths')
    legacy = [f for f in files if suite_stage(f) is None]
    groups = {g: legacy[i::8] for i, g in enumerate(SUITE_GROUPS)}
    for s in V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES:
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
ACCEPTANCE_CONTRACT = 'SX-ACC-1.6.1-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.6.0-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f160.json'     # the SEALED contract file of the v1.6.0 binding
INHERITED_ACCEPTANCE_SHA256 = V160_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 483, 12
X161_IDS = ['X161.inspect.aud001_example', 'X161.inspect.aud002_nested_declared', 'X161.inspect.duplicates_conflict',
            'X161.inspect.missing_and_outcomes', 'X161.inspect.oracle_grid', 'X161.inspect.ambiguous_key',
            'X161.time.nonfinite_refused', 'X161.time.nonnumeric_refused', 'X161.time.downstream_refused',
            'X161.time.valid_controls', 'X161.visit.text_ordered', 'X161.gui.inspector']
NEW_CASE_IDS = {'X161': X161_IDS}
NEW_CASES = list(NEW_CASE_IDS)
PENDING_CASES: list = []


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """Bind-time rule for SX-ACC-1.6.1-1. `new` = contract_from_module(candidate contract.py) (case_order optional);
    `inherited` = the sealed contracts/acceptance_f160.json (SX-ACC-1.6.0-1). Every inherited case / id / measurement,
    every fixture pin, manual fixture and inherited case-fixture list unchanged; exactly one new case X161 with exactly
    X161_IDS (order included), no measurement, no fixture; no new fixture pin."""
    if new.get('contract') != ACCEPTANCE_CONTRACT or inherited.get('contract') != INHERITED_ACCEPTANCE:
        refuse('CONTRACT_MISMATCH', f'contracts {new.get("contract")} / {inherited.get("contract")}')
    inv, meas = new['inventory'], new['measurements']
    if sum(map(len, inherited['inventory'].values())) != INHERITED_CHECKS or sum(map(len, inherited['measurements'].values())) != INHERITED_MEASUREMENTS:
        refuse('CONTRACT_MISMATCH', 'the inherited contract is not the 483 / 12 of SX-ACC-1.6.0-1')
    for c, ks in inherited['inventory'].items():
        if inv.get(c) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited case {c} changed')
    for c, ks in inherited['measurements'].items():
        if meas.get(c, []) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited measurements of {c} changed')
    if new['fixtures'] != inherited['fixtures'] or new.get('manual_fixtures') != inherited.get('manual_fixtures'):
        refuse('CONTRACT_MISMATCH', 'fixture pins or manual fixtures differ from the sealed SX-ACC-1.6.0-1 ones')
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
        refuse('CONTRACT_MISMATCH', 'X161 is not in the contract case order')
    if set(PENDING_CASES) & set(inv):
        refuse('CONTRACT_MISMATCH', 'a reserved case is in the inventory without a contract revision')
    return {'checks': sum(map(len, inv.values())), 'measurements': sum(map(len, meas.values())),
            'inherited_checks': INHERITED_CHECKS, 'new': {c: len(ids) for c, ids in NEW_CASE_IDS.items()}}


# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_REFERENCE = {**F160.ATA_REFERENCE, 'adapter': '0.11.1', 'pilot_kit_dir': 'StatExplore-1.6.1-ATA-Pilot-Kit',
                 'inherited_configured_inventory': V160_REFERENCE['ata']['configured_testcases']}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'OWN-160-03 / -12 / -20 / -21 (PERF-REV-1 / -2), re-confirmed by OWN-161-02; '
                                                        'protocol tools/perf_protocol_v161_rev1.json; run personally by the owner '
                                                        '(G4 PENDING_OWNER until then); never DEFERRED, no pass transferred from v1.6.0'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02, re-confirmed by OWN-161-02: program-path outbound block of every '
                                                           'bundled executable of the v1.6.1 portable, one elevation; run personally by the '
                                                           'owner (G4 PENDING_OWNER until then); never DEFERRED'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F161 = list(V161_STAGES)          # + pf019 in place of pf018 (REPLACED_STAGES)
Q2_NEW_F161 = ['q2_v161_aud160']         # + pf019 in place of pf018 (REPLACED_STAGES)
Q2_SUITES = {   # predeclared file selections of the Q2-only suite stages (substrings of the test file names)
    'q2_v160_adversarial': ('refus', 'leakage', 'adverse', 'boundary', 'privacy_gate'),
    'q2_v160_independent_seeds': ('calibrat', 'power_engine', 'efa_rng', 'mi_pmm'),
    'q2_v161_aud160': ('aud160',),
}
Q2_SUITE_STAGES = {'q2_v160_adversarial': V160_STAGES, 'q2_v160_independent_seeds': V160_STAGES, 'q2_v161_aud160': V161_STAGES}
SEPARATE_ROUNDS = ['PERF', 'PERFNEW', 'OFFLINE']

# ------------------------------------------------------------------------------------------------ host path
ROOT_MAX_CHARS = 20          # e.g. E:\sx161fq (10); the v1.6.0 attempt-2 root had 70 characters (PathTooLongError)


def root_length_problem(root) -> str | None:
    """None when the runner root is short enough, else the refusal text (BLOCKED before any stage)."""
    s = str(root)
    if len(s) <= ROOT_MAX_CHARS:
        return None
    return (f'runner root {s!r} has {len(s)} characters (> {ROOT_MAX_CHARS}): the kit and stages create deep work folders '
            'and Windows refuses paths over 259 characters (v1.6.0 Q1 attempt 2, PathTooLongError); move the bound runner '
            'unchanged to a short root such as E:\\sx161fq')
