"""Qualification runner 1.0.0-F181.0 (StatExplore v1.8.1, corrective): the PREDECLARED rules that are new over runner 1.0.0-F180.0.

Standard library only. f180_rules.py (tools/fq180, unchanged, shipped in the same runner folder; it re-exports f171_rules .. f160_rules)
stays the single source of everything inherited. This module sets the values that v1.8.1 changes; the inherited functions that
read those values run unchanged on them (`_on_these_values`). Everything here is fixed BEFORE a v1.8.1 candidate exists; a
candidate value that differs is a refusal, never a rebind.

What F181 changes (and nothing else):
  * identity: runner 1.0.0-F181.0, candidate 1.8.1, archive names; the v1.8.0 build e94dbf2e joins the required ancestors; worker.R and
    every R lock pinned as before (v1.8.1 changes no R package).
  * source-suite stages: every F180 stage + v181_<ws> for tests/test_v181_*.py (WS181); v181_other must stay empty.
  * acceptance kit SX-ACC-1.8.1-1 = the SEALED SX-ACC-1.8.0-1 (581 checks, 12 measurements) + exactly the case X181 (8).
  * ATA adapter 0.13.1 (candidate 1.8.1), contract and runtime rule CANDIDATE_INVENTORY_1.8.0 (168 packages) unchanged.
  * Q1 = F180 Q1 + v181_*; Q2 = F180 Q2 + q2_v181_audit.
  * the review list names the one declared skip of the stage v180_infra from the start (for v1.8.0 it was added after Q1, INT-180-09).
  * open deviations NUM-3 and NUM-7 stay open deviations (strict xfails, counted apart, never a pass). Their decisions are read
    from the published v1.8.0 decision register (DECISION_REGISTER).
  * performance (PERF181-REV-1) and offline: REQUIRED, run by the owner; neither is authorized by this file.
"""
from __future__ import annotations

import re
import sys
import types
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq180'):           # runner folder (modules side by side) or the repository tools/
    if (_p / 'f180_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
import csv  # noqa: E402,F401  (read by the inherited functions)
import json  # noqa: E402,F401

import f180_rules as F180  # noqa: E402
from f180_rules import (  # noqa: E402,F401  (inherited unchanged)
    F170, F171, MANIFEST_LATE_OWNERS, OPEN_DECISION_STATUS, OPEN_DEVIATION, ROOTRULE, SANITIZED_PINS, SUITE_GROUPS, Refused, _workstream,
    category_in_text, contract_from_module, junit_id, open_from_text, open_text, r_lib_extra, refuse, sha, xfail_problem)


def __getattr__(name):           # every other public F180 name (and through it F171 .. F160) is inherited unchanged
    if name.startswith('__'):
        raise AttributeError(name)
    return getattr(F180, name)


def _on_these_values(name: str):
    """The inherited function `name`, same code, reading the values of THIS module."""
    f = getattr(F180, name)
    g = types.FunctionType(f.__code__, globals(), f.__name__, f.__defaults__, f.__closure__)
    g.__kwdefaults__, g.__doc__, g.__annotations__ = f.__kwdefaults__, f.__doc__, dict(f.__annotations__)
    return g


VERSION = '1.0.0-F181.0'
PREDECESSOR = '1.0.0-F180.0'
CANDIDATE_VERSION = '1.8.1'
SOURCE_ROOT = 'statexplore-1.8.1'
ARCHIVES = {**F180.ARCHIVES,
            'source': 'statexplore-1.8.1-source.zip', 'portable': 'StatExplore-1.8.1-portable.zip',
            'kit': 'StatExplore-1.8.1-Acceptance-Kit.zip', 'ata': 'StatExplore-1.8.1-ATA-Pilot-Kit.zip'}
ANCESTORS = {'v1.8.0': 'e94dbf2e511112e0f571900303e607ea3c8c30d4', **F180.ANCESTORS}
SOURCE_PINS = {**F180.SOURCE_PINS, **F180.SOURCE_PINS_NEW}   # worker.R and every R lock unchanged (hard constraint)
SOURCE_PINS_NEW: dict = {}

# the sealed values of the v1.8.0 binding (tests/fixtures/v181/bound_v1.8.0-e94dbf2e = the copy in the published v1.8.0 runner; history)
V180_REFERENCE = {
    'runner': '1.0.0-F180.0', 'build_commit': 'e94dbf2e511112e0f571900303e607ea3c8c30d4',
    'binding_sha256': '8e53e8419375b03d59e8aa1abb051713601ead56363bf03037491fc71d218b86',
    'portable_sha256': '74d5e809c9957295e4c57957624126f8611c721132ede6fde44fc33c0c67b5f4',
    'source_sha256': '14956ee741179a2c8f5c1315366fa5f031ff61b1a1c27323aeb8d0ceabfb359e',
    'kit_sha256': '5d962a6f965898f348698689d7bd7ef540ede40ad0237c0ea52c598b3296be01',
    'ata_kit_sha256': 'cedab6b161fae953455a460f47ed02b0c4e7c1a597489ee80e8c48f09a76ce27',
    'acceptance_contract_sha256': '4ed173f0de220dfd24286b6dd2ba2c55e831071c306bdc0f682b07c4365fbef0',
    'offline_contract_sha256': '26d7f5dc6e5e339ebf3945498fb42cd25e656b1823b2ec052edb6aa03604d234',
    'ata': {'adapter': '0.13.0', 'contract': 'ATA-CONTRACT-1.11.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.8.0',
            'configured_testcases': 508, 'configured_subtests': 15},
    'runtime_inventory': {'rule': 'CANDIDATE_INVENTORY_1.8.0', 'files': 9060, 'packages': 168}}
EVIDENCE_V180_BINDING = 'tests/fixtures/v181/bound_v1.8.0-e94dbf2e/BINDING_F180.json'
EVIDENCE_V180_MANIFEST = 'tests/fixtures/v181/bound_v1.8.0-e94dbf2e/RUNNER_SHA256SUMS_F180.txt'

# ---------------------------------------------------------------------------------------------- source-suite stages
WS181 = ('audit', 'evidence', 'gui', 'kit', 'layout', 'plan')       # tests/test_v181_<ws>*.py (audit, gui, layout: corrections; plan: open checks of v1.8.0)
# Nothing is bound, frozen or passed as clean while one of these is listed (branches not merged). The integrator sets ().
PENDING_WS181 = ('evidence', 'gui', 'layout', 'plan')
V181_STAGES = [f'v181_{w}' for w in WS181] + ['v181_other']
SOURCE_STAGES = list(F180.SOURCE_STAGES) + V181_STAGES


def suite_stage(rel: str) -> str | None:
    """F180 file rule unchanged; tests/test_v181_<ws>*.py -> v181_<ws> (else v181_other)."""
    if rel.startswith('tests/test_v181_'):
        return 'v181_' + _workstream(rel, 'tests/test_v181_', WS181)
    return F180.suite_stage(rel)


suite_groups = _on_these_values('suite_groups')
check_suite_files = _on_these_values('check_suite_files')


def require_merged(what: str) -> None:
    if PENDING_WS181:
        refuse('ROSTER_INVALID', f'{what}: {list(PENDING_WS181)} not merged or not written yet (f181_rules.PENDING_WS181 must be ())')


# ------------------------------------------------------------------------------- declared skips and open deviations
SKIP_CATEGORIES = dict(F180.SKIP_CATEGORIES)
HISTORY_XFAILS = F180.HISTORY_XFAILS
_OPEN_NODE = re.compile(r'^tests/test_v1(?:71|80|81)_[A-Za-z0-9_]+\.py::\S+$')
_FINDING, _DECISION = F180._FINDING, re.compile(r'^OWN-1(?:71|80|81)-\d{2}$')
OPEN_REASON = re.compile(r'OPEN DEVIATION (\S+), owner decision (OWN-1(?:71|80|81)-\d{2})\b')
DECISION_REGISTER = 'docs/v1.8.0/decision_register_v1.8.0.csv'     # published; v1.8.1 opens no deviation of its own
ACCEPTED_TEXT = re.compile(r'Accepted by the owner on \d{4}-\d{2}-\d{2} for v1\.(?:7\.1|8\.0|8\.1):')
load_declared = _on_these_values('load_declared')
open_rows = _on_these_values('open_rows')
match_skips = _on_these_values('match_skips')
open_problem = _on_these_values('open_problem')
xfail_marker_problems = _on_these_values('xfail_marker_problems')
open_decision_problems = _on_these_values('open_decision_problems')

# ------------------------------------------------------------------------------------------------- acceptance kit
ACCEPTANCE_CONTRACT = 'SX-ACC-1.8.1-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.8.0-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f180.json'     # the SEALED contract file of the v1.8.0 binding
INHERITED_ACCEPTANCE_SHA256 = V180_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 581, 12
X181_IDS = [f'X181.{x}' for x in ('arms.refused', 'arms.allowed', 'decimals.csv', 'decimals.excel', 'stored.flagged', 'limits.grid', 'export.private',
                                  'save.interrupted')]     # = src/statexplore/acceptance/cases_v181.py CHECK_IDS, in this order
NEW_CASE_IDS = {'X181': X181_IDS}
NEW_CASES = list(NEW_CASE_IDS)
NEW_FIXTURE_PINS: dict = {}
NEW_CASE_FIXTURES: dict = {'X181': []}
PENDING_CASES: list = []
check_acceptance_contract = _on_these_values('check_acceptance_contract')

# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_NEW_CASES: list = []                        # no new case: ATA-CONTRACT-1.11.0 unchanged
ATA_NEW_REFUSAL_CASES: list = []
ATA_V0131_TESTCASES = 6                         # qa/ata_adapter/tests/test_v0131.py (ATA_LEGACY130_ZIPS set)
ATA_REFERENCE = {**F180.ATA_REFERENCE, 'adapter': '0.13.1', 'inherited_runtime_rule': 'CANDIDATE_INVENTORY_1.8.0', 'pilot_kit_dir': 'StatExplore-1.8.1-ATA-Pilot-Kit',
                 'inherited_configured_inventory': V180_REFERENCE['ata']['configured_testcases'],
                 'configured_inventory_min': V180_REFERENCE['ata']['configured_testcases'] + ATA_V0131_TESTCASES,
                 'controller_source_digest': 'b4e4518e2e3cfb189cf91f74d295d87e99e2826adc9b2fd1ce7c55c260214d2b',
                 'legacy_adapter': {'adapter': '0.13.0', 'controller_digest_prefix': '38f30eeb', 'runtime_rule': 'CANDIDATE_INVENTORY_1.8.0'}}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'carried method (PERF-REV-1 / -2, OWN-160-03 / -12 / -20 / -21) for v1.8.1; the target (the final '
                                                        'v1.8.1 portable), the baselines and the optional block are PROPOSALS, TO BE CONFIRMED BY THE '
                                                        'OWNER; protocol tools/perf_protocol_v181_rev1.json; run personally by the owner; never '
                                                        'DEFERRED, no pass transferred from v1.8.0'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02 method (program-path outbound block of every bundled executable of the final '
                                                           'v1.8.1 portable, one elevation, the general firewall stays enabled); run personally by the '
                                                           'owner; never DEFERRED by the runner (the deferral OWN-170-10 is an open item, never a pass)'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F181 = list(V181_STAGES)
Q2_NEW_F181 = ['q2_v181_audit']
Q2_SUITES = {**F180.Q2_SUITES, 'q2_v181_audit': ('audit', 'gui', 'layout')}
Q2_SUITE_STAGES = {**F180.Q2_SUITE_STAGES, 'q2_v181_audit': V181_STAGES}

# ------------------------------------------------------------------------------------------------ host path
STAGE_DEPTH = {**F180.STAGE_DEPTH, 'v181_kit': 252}      # as v180_kit: Q1\W\tmp_v181_kit\fq1810\ (25) + F181 assembly (227, measured; no level added)
TARGET_ROOT = 'E:\\q10'                                  # 6 characters: exactly the limit of the nested assembly stages
root_limit = _on_these_values('root_limit')
root_problem = _on_these_values('root_problem')
root_length_problem = _on_these_values('root_length_problem')


def all_planned_stages() -> list[str]:
    return sorted(set(F180.all_planned_stages()) | set(SOURCE_STAGES) | set(Q2_NEW_F181) | set(STAGE_DEPTH))


# ------------------------------------------------------------------------------------------------ runner manifest
MANIFEST_FINAL = 'RUNNER_SHA256SUMS_F181.txt'
MANIFEST_ASSEMBLY = 'RUNNER_SHA256SUMS_F181_ASSEMBLY.txt'
MANIFEST_OUTPUT_DIRS = tuple(F180.MANIFEST_OUTPUT_DIRS)
manifest_rows = _on_these_values('manifest_rows')
manifest_text = _on_these_values('manifest_text')


def manifest_problems(root: Path, must_list=('BINDING_F181.json', 'contracts/offline_f181.json')) -> list[str]:
    return [p.replace('bind_f171.py', 'bind_f181.py') for p in _manifest_problems(root, must_list)]


_manifest_problems = _on_these_values('_manifest_problems')
