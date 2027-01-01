"""Qualification runner 1.0.0-F190.0 (StatExplore v1.9.0, count and survival models): the PREDECLARED rules that are new over runner 1.0.0-F181.0.

Standard library only. f181_rules.py (tools/fq181, unchanged, shipped in the same runner folder; it re-exports f180_rules .. f160_rules)
stays the single source of everything inherited. This module sets the values that v1.9.0 changes; the inherited functions that
read those values run unchanged on them (`_on_these_values`). Everything here is fixed BEFORE a v1.9.0 candidate exists; a
candidate value that differs is a refusal, never a rebind.

What F190 changes (and nothing else):
  * identity: runner 1.0.0-F190.0, candidate 1.9.0, archive names; the v1.8.1 build d0d2b185 joins the required ancestors; worker.R and
    every earlier R lock pinned as before; the lock of the v1.9.0 addition (pscl, OWN-190-03) is a new source pin.
  * source-suite stages: every F181 stage + v190_<ws> for tests/test_v190_*.py (WS190); v190_other must stay empty.
  * the suite of record needs FOUR addition libraries (r/library_v160, _v170, _v180, _v190), in this order.
  * acceptance kit SX-ACC-1.9.0-1 = the SEALED SX-ACC-1.8.1-1 (589 checks, 12 measurements) + exactly the case X190 (10).
  * ATA adapter 0.14.0 (candidate 1.9.0), contract unchanged, runtime rule CANDIDATE_INVENTORY_1.9.0 (169 packages).
  * Q1 = F181 Q1 + v190_*; Q2 = F181 Q2 + q2_v190_reference.
  * the review list names the TEMP length 148 of the stage path_long from the start (for v1.8.1 it was corrected after Q2, INT-181-05).
  * NUM-3 stays an open deviation (strict xfails, counted apart, never a pass). Its decision OWN-171-11 is read from the published
    v1.8.0 decision register, as for v1.8.1 (DECISION_REGISTER).
  * performance (PERF190-REV-1) and offline: REQUIRED, run by the owner; neither is authorized by this file.
"""
from __future__ import annotations

import re
import sys
import types
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq181'):           # runner folder (modules side by side) or the repository tools/
    if (_p / 'f181_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
import csv  # noqa: E402,F401  (read by the inherited functions)
import json  # noqa: E402,F401

import f181_rules as F181  # noqa: E402
from f181_rules import (  # noqa: E402,F401  (inherited unchanged)
    F170, F171, F180, MANIFEST_LATE_OWNERS, OPEN_DECISION_STATUS, OPEN_DEVIATION, ROOTRULE, SANITIZED_PINS, SUITE_GROUPS, Refused, _workstream,
    category_in_text, contract_from_module, junit_id, open_from_text, open_text, refuse, sha, xfail_problem)


def __getattr__(name):           # every other public F181 name (and through it F180 .. F160) is inherited unchanged
    if name.startswith('__'):
        raise AttributeError(name)
    return getattr(F181, name)


def _on_these_values(name: str):
    """The inherited function `name`, same code, reading the values of THIS module."""
    f = getattr(F181, name)
    g = types.FunctionType(f.__code__, globals(), f.__name__, f.__defaults__, f.__closure__)
    g.__kwdefaults__, g.__doc__, g.__annotations__ = f.__kwdefaults__, f.__doc__, dict(f.__annotations__)
    return g


VERSION = '1.0.0-F190.0'
PREDECESSOR = '1.0.0-F181.0'
CANDIDATE_VERSION = '1.9.0'
SOURCE_ROOT = 'statexplore-1.9.0'
ARCHIVES = {**F181.ARCHIVES,
            'source': 'statexplore-1.9.0-source.zip', 'portable': 'StatExplore-1.9.0-portable.zip',
            'kit': 'StatExplore-1.9.0-Acceptance-Kit.zip', 'ata': 'StatExplore-1.9.0-ATA-Pilot-Kit.zip'}
ANCESTORS = {'v1.8.1': 'd0d2b185e13403be314f3ccc2cd767d976f616a4', **F181.ANCESTORS}
SOURCE_PINS = {**F181.SOURCE_PINS, **F181.SOURCE_PINS_NEW}   # worker.R and the earlier R locks unchanged (hard constraint)
SOURCE_PINS_NEW = {'r/packages_v190_additions.lock.json': '4d0e2a604766098eaacd7d6f82ccb577f77a3f5108a66b434e3210169c216f0d'}
RUNTIME_ADDITION_V190 = {'pscl': '1.5.9'}

# the sealed values of the v1.8.1 binding (tests/fixtures/v190/bound_v1.8.1-d0d2b185 = the copy in the published v1.8.1 runner; history)
V181_REFERENCE = {
    'runner': '1.0.0-F181.0', 'build_commit': 'd0d2b185e13403be314f3ccc2cd767d976f616a4',
    'binding_sha256': '8e865ab87e21d5e7bf18e529db77441b3d9f8b7ee42482262e3a71fe7709aad4',
    'portable_sha256': '109340467d9967074e9efc0a94c7a3d5abe4bc05a0a91d5e6abc93bab7898e95',
    'source_sha256': 'f88baec395c10b70311172d812b2a6fb19edbcaf7750c186fa2ed343d3ba0917',
    'kit_sha256': '8cbdde85aa2b888a4debac244623852a333433a1204162a1bebf9ee3e73b51cd',
    'ata_kit_sha256': '56eeb685146098d4f519b35966c5e1cd2479408cca2b5e44be8b5c15cb571af7',
    'acceptance_contract_sha256': 'a6c2676ef28e22b316febb7bc315163571dbf0ad394d53e289574cb87f3ca8b4',
    'offline_contract_sha256': 'f9fd8f2ba12d04a0cc9c7ae171ebd0bfe282ab612bc36122043ade5155142bda',
    'ata': {'adapter': '0.13.1', 'contract': 'ATA-CONTRACT-1.11.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.8.0',
            'configured_testcases': 514, 'configured_subtests': 15},
    'runtime_inventory': {'rule': 'CANDIDATE_INVENTORY_1.8.0', 'files': 9060, 'packages': 168}}
EVIDENCE_V181_BINDING = 'tests/fixtures/v190/bound_v1.8.1-d0d2b185/BINDING_F181.json'
EVIDENCE_V181_MANIFEST = 'tests/fixtures/v190/bound_v1.8.1-d0d2b185/RUNNER_SHA256SUMS_F181.txt'

# ---------------------------------------------------------------------------------------------- source-suite stages
WS190 = ('acceptance', 'accuracy', 'assistant', 'counts', 'extensions', 'kit', 'out_of_date', 'project', 'records', 'session', 'survival')       # tests/test_v190_<ws>*.py (counts: also counts_accuracy_*)
# Nothing is bound, frozen or passed as clean while one of these is listed (branches not merged). The integrator sets ().
PENDING_WS190 = ()
V190_STAGES = [f'v190_{w}' for w in WS190] + ['v190_other']
SOURCE_STAGES = list(F181.SOURCE_STAGES) + V190_STAGES


def suite_stage(rel: str) -> str | None:
    """F181 file rule unchanged; tests/test_v190_<ws>*.py -> v190_<ws> (else v190_other)."""
    if rel.startswith('tests/test_v190_'):
        return 'v190_' + _workstream(rel, 'tests/test_v190_', WS190)
    return F181.suite_stage(rel)


suite_groups = _on_these_values('suite_groups')
check_suite_files = _on_these_values('check_suite_files')


def require_merged(what: str) -> None:
    if PENDING_WS190:
        refuse('ROSTER_INVALID', f'{what}: {list(PENDING_WS190)} not merged or not written yet (f190_rules.PENDING_WS190 must be ())')


R_LIB_EXTRA_LIBRARIES = (*F181.R_LIB_EXTRA_LIBRARIES, 'v1.9.0 additions (r/library_v190 target, r/packages_v190_additions.lock.json)')
r_lib_extra = _on_these_values('r_lib_extra')       # the suite of record: all four addition libraries, in search order


# ------------------------------------------------------------------------------- declared skips and open deviations
SKIP_CATEGORIES = dict(F181.SKIP_CATEGORIES)
HISTORY_XFAILS = F181.HISTORY_XFAILS
_OPEN_NODE = re.compile(r'^tests/test_v1(?:71|80|81|90)_[A-Za-z0-9_]+\.py::\S+$')
_FINDING, _DECISION = F181._FINDING, re.compile(r'^OWN-1(?:71|80|81|90)-\d{2}$')
OPEN_REASON = re.compile(r'OPEN DEVIATION (\S+), owner decision (OWN-1(?:71|80|81|90)-\d{2})\b')
DECISION_REGISTER = F181.DECISION_REGISTER     # docs/v1.8.0, published; v1.9.0 opens no deviation of its own
ACCEPTED_TEXT = re.compile(r'Accepted by the owner on \d{4}-\d{2}-\d{2} for v1\.(?:7\.1|8\.0|8\.1|9\.0):')
load_declared = _on_these_values('load_declared')
open_rows = _on_these_values('open_rows')
match_skips = _on_these_values('match_skips')
open_problem = _on_these_values('open_problem')
xfail_marker_problems = _on_these_values('xfail_marker_problems')
open_decision_problems = _on_these_values('open_decision_problems')

# ------------------------------------------------------------------------------------------------- acceptance kit
ACCEPTANCE_CONTRACT = 'SX-ACC-1.9.0-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.8.1-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f181.json'     # the SEALED contract file of the v1.8.1 binding
INHERITED_ACCEPTANCE_SHA256 = V181_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 589, 12
X190_IDS = [f'X190.{x}' for x in ('packages.bundled', 'examples.time', 'examples.counts', 'examples.accuracy', 'finegray.groups', 'units.independent',
                                  'refused.before_r', 'withheld.edges', 'script.replays', 'project.format7')]     # = src/statexplore/acceptance/cases_v190.py CHECK_IDS, in this order
NEW_CASE_IDS = {'X190': X190_IDS}
NEW_CASES = list(NEW_CASE_IDS)
NEW_FIXTURE_PINS: dict = {}
NEW_CASE_FIXTURES: dict = {'X190': []}
PENDING_CASES: list = []
check_acceptance_contract = _on_these_values('check_acceptance_contract')

# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_NEW_CASES: list = []                        # no new case: ATA-CONTRACT-1.11.0 unchanged
ATA_NEW_REFUSAL_CASES: list = []
ATA_V0140_TESTCASES = 8                         # qa/ata_adapter/tests/test_v0140.py (ATA_LEGACY131_ZIPS set)
ATA_REFERENCE = {**F181.ATA_REFERENCE, 'adapter': '0.14.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.9.0', 'packages': 169,
                 'inherited_runtime_rule': 'CANDIDATE_INVENTORY_1.8.0', 'pilot_kit_dir': 'StatExplore-1.9.0-ATA-Pilot-Kit',
                 'inherited_configured_inventory': V181_REFERENCE['ata']['configured_testcases'],
                 'configured_inventory_min': V181_REFERENCE['ata']['configured_testcases'] + ATA_V0140_TESTCASES,
                 'controller_source_digest': '3a81c69a95e2cbadcde131a4b55c8e25119b0f934e84a6b8d8c90976588f2488',
                 'legacy_adapter': {'adapter': '0.13.1', 'controller_digest_prefix': 'b4e4518e', 'runtime_rule': 'CANDIDATE_INVENTORY_1.8.0'}}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'carried method (PERF-REV-1 / -2, OWN-160-03 / -12 / -20 / -21) for v1.9.0; the target (the final '
                                                        'v1.9.0 portable), the baselines and the optional block are PROPOSALS, TO BE CONFIRMED BY THE '
                                                        'OWNER; protocol tools/perf_protocol_v190_rev1.json; run personally by the owner; never '
                                                        'DEFERRED, no pass transferred from v1.8.1'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02 method (program-path outbound block of every bundled executable of the final '
                                                           'v1.9.0 portable, one elevation, the general firewall stays enabled); run personally by the '
                                                           'owner; never DEFERRED by the runner (the deferral OWN-170-10 is an open item, never a pass)'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F190 = list(V190_STAGES)
Q2_NEW_F190 = ['q2_v190_reference']
# the comparisons with the independent reference values (written before the code) and the findings of the independent reviews
Q2_SUITES = {**F181.Q2_SUITES, 'q2_v190_reference': ('_reference.py', '_review.py', 'v190_counts.py', 'v190_accuracy.py', 'v190_extensions.py')}
Q2_SUITE_STAGES = {**F181.Q2_SUITE_STAGES, 'q2_v190_reference': V190_STAGES}

# ------------------------------------------------------------------------------------------------ host path
STAGE_DEPTH = {**F181.STAGE_DEPTH, 'v190_kit': 252}      # as v181_kit: Q1\W\tmp_v190_kit\fq1900\ (25) + 227 (the F181 assembly runs in the same folder; no level added)
TARGET_ROOT = 'E:\\q11'                                  # 6 characters: exactly the limit of the nested assembly stages
root_limit = _on_these_values('root_limit')
root_problem = _on_these_values('root_problem')
root_length_problem = _on_these_values('root_length_problem')


def all_planned_stages() -> list[str]:
    return sorted(set(F181.all_planned_stages()) | set(SOURCE_STAGES) | set(Q2_NEW_F190) | set(STAGE_DEPTH))


# ------------------------------------------------------------------------------------------------ runner manifest
MANIFEST_FINAL = 'RUNNER_SHA256SUMS_F190.txt'
MANIFEST_ASSEMBLY = 'RUNNER_SHA256SUMS_F190_ASSEMBLY.txt'
MANIFEST_OUTPUT_DIRS = tuple(F181.MANIFEST_OUTPUT_DIRS)
manifest_rows = _on_these_values('manifest_rows')
manifest_text = _on_these_values('manifest_text')


def manifest_problems(root: Path, must_list=('BINDING_F190.json', 'contracts/offline_f190.json')) -> list[str]:
    return [p.replace('bind_f171.py', 'bind_f190.py') for p in _manifest_problems(root, must_list)]


_manifest_problems = _on_these_values('_manifest_problems')
