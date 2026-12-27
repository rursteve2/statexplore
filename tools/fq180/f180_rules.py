"""Qualification runner 1.0.0-F180.0 (StatExplore v1.8.0, meta-analysis): the PREDECLARED rules that are new over runner 1.0.0-F171.0.

Standard library only. f171_rules.py (tools/fq171, unchanged, shipped in the same runner folder; it re-exports f170_rules .. f160_rules)
stays the single source of everything inherited. This module sets the values that v1.8.0 changes; the inherited functions that
read those values run unchanged on them (`_on_these_values`). Everything here is fixed BEFORE a v1.8.0 candidate exists; a
candidate value that differs is a refusal, never a rebind.

What F180 changes (and nothing else):
  * identity: runner 1.0.0-F180.0, candidate 1.8.0, archive names; the v1.7.1 build ce067660 joins the required ancestors; worker.R and
    every earlier R lock pinned as before; the lock of the v1.8.0 additions (metafor, OWN-180-05) is a new source pin.
  * source-suite stages: every F171 stage + v180_<ws> for tests/test_v180_*.py (WS180); v180_other must stay empty.
  * the suite of record needs THREE addition libraries (r/library_v160, _v170, _v180), in this order.
  * acceptance kit SX-ACC-1.8.0-1 = the SEALED SX-ACC-1.7.1-1 (551 checks, 12 measurements) + exactly the cases X180 (20) and P180 (10).
  * ATA adapter 0.13.0 (candidate 1.8.0), contract unchanged, runtime rule CANDIDATE_INVENTORY_1.8.0 (168 packages).
  * Q1 = F171 Q1 + v180_*; Q2 = F171 Q2 + q2_v180_meta + q2_v180_fix.
  * open deviations NUM-3 and NUM-7 stay open deviations (strict xfails, counted apart, never a pass). Their decisions are read
    from the v1.8.0 decision register, which carries them on.
  * performance (PERF180-REV-1) and offline: REQUIRED, run by the owner; neither is authorized by this file.
"""
from __future__ import annotations

import re
import sys
import types
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq171'):           # runner folder (modules side by side) or the repository tools/
    if (_p / 'f171_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
import csv  # noqa: E402,F401  (read by the inherited functions)
import json  # noqa: E402,F401

import f171_rules as F171  # noqa: E402
from f171_rules import (  # noqa: E402,F401  (inherited unchanged)
    F170, MANIFEST_LATE_OWNERS, OPEN_DECISION_STATUS, OPEN_DEVIATION, ROOTRULE, SANITIZED_PINS, SUITE_GROUPS, Refused, _workstream,
    category_in_text, contract_from_module, junit_id, open_from_text, open_text, refuse, sha, xfail_problem)


def __getattr__(name):           # every other public F171 name (and through it F170 .. F160) is inherited unchanged
    if name.startswith('__'):
        raise AttributeError(name)
    return getattr(F171, name)


def _on_these_values(name: str):
    """The inherited function `name`, same code, reading the values of THIS module."""
    f = getattr(F171, name)
    g = types.FunctionType(f.__code__, globals(), f.__name__, f.__defaults__, f.__closure__)
    g.__kwdefaults__, g.__doc__, g.__annotations__ = f.__kwdefaults__, f.__doc__, dict(f.__annotations__)
    return g


VERSION = '1.0.0-F180.0'
PREDECESSOR = '1.0.0-F171.0'
CANDIDATE_VERSION = '1.8.0'
SOURCE_ROOT = 'statexplore-1.8.0'
ARCHIVES = {**F171.ARCHIVES,
            'source': 'statexplore-1.8.0-source.zip', 'portable': 'StatExplore-1.8.0-portable.zip',
            'kit': 'StatExplore-1.8.0-Acceptance-Kit.zip', 'ata': 'StatExplore-1.8.0-ATA-Pilot-Kit.zip'}
ANCESTORS = {'v1.7.1': 'ce067660949b6f176dba1c6e7307e3dbba4a9e8f', **F171.ANCESTORS}
SOURCE_PINS = {**F171.SOURCE_PINS, **F171.SOURCE_PINS_NEW}   # worker.R and the earlier R locks unchanged (hard constraint)
SOURCE_PINS_NEW = {'r/packages_v160_additions.lock.json': '5114f1a2a6bab8fdeb37be86865e558375f367b119c8d6a1a6d9443dcb9b2b84',
                   'r/packages_v180_additions.lock.json': '4e3fea8d243bd051a96e57adb4eda6aa0dd4716ffff77cebf857a6498f2f92af'}
RUNTIME_ADDITION_V180 = {'digest': '0.6.39', 'mathjaxr': '2.0-0', 'metadat': '1.6-0', 'metafor': '5.2-1', 'pbapply': '1.7-5'}

# the sealed values of the v1.7.1 binding (tests/fixtures/v180/bound_v1.7.1-ce067660 = the copy in the published v1.7.1 runner; history)
V171_REFERENCE = {
    'runner': '1.0.0-F171.0', 'build_commit': 'ce067660949b6f176dba1c6e7307e3dbba4a9e8f',
    'binding_sha256': '84ad66dcd271a3bb8ff567bcc8dc23c81eb5590e4761d45549d09093c3260024',
    'portable_sha256': 'bd150adcc73e69fc8eb80e1be84d55662b2b9d33d8ccc2848816ce1af4df683c',
    'source_sha256': 'fa6811c5a3a0cc7be9cdda3ca6b0ad75adfeb29f8d6361f71dd0ab4df320cd0a',
    'kit_sha256': '086f6afa54ce3088185355b4410f590f4069e271e99ca5bcc11bd6c95e71f81f',
    'ata_kit_sha256': '4e8647b2f355ee98c452d029973045e95af0299e2a8e237fbc1d53492b6432ee',
    'acceptance_contract_sha256': '779835884880e35b71b84e911f19b954ba607b3e1a4a3d8838f6fcb19290bdbe',
    'offline_contract_sha256': '7d3a48ca53e4eeb7784d2a1493a99c7b687a82de404ee752e6bbbc26cf97f9d7',
    'ata': {'adapter': '0.12.1', 'contract': 'ATA-CONTRACT-1.11.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.7.0',
            'configured_testcases': 500, 'configured_subtests': 15},
    'runtime_inventory': {'rule': 'CANDIDATE_INVENTORY_1.7.0', 'files': 8957, 'packages': 163}}
EVIDENCE_V171_BINDING = 'tests/fixtures/v180/bound_v1.7.1-ce067660/BINDING_F171.json'
EVIDENCE_V171_MANIFEST = 'tests/fixtures/v180/bound_v1.7.1-ce067660/RUNNER_SHA256SUMS_F171.txt'

# ---------------------------------------------------------------------------------------------- source-suite stages
WS180 = ('disp', 'fix', 'infra', 'kit', 'meta')       # tests/test_v180_<ws>*.py (meta: engine, page, plots, teaching, exports)
# Nothing is bound, frozen or passed as clean while one of these is listed (branches not merged). The integrator sets ().
PENDING_WS180 = ('disp', 'fix')
V180_STAGES = [f'v180_{w}' for w in WS180] + ['v180_other']
SOURCE_STAGES = list(F171.SOURCE_STAGES) + V180_STAGES


def suite_stage(rel: str) -> str | None:
    """F171 file rule unchanged; tests/test_v180_<ws>*.py -> v180_<ws> (else v180_other)."""
    if rel.startswith('tests/test_v180_'):
        return 'v180_' + _workstream(rel, 'tests/test_v180_', WS180)
    return F171.suite_stage(rel)


suite_groups = _on_these_values('suite_groups')
check_suite_files = _on_these_values('check_suite_files')


def require_merged(what: str) -> None:
    if PENDING_WS180:
        refuse('ROSTER_INVALID', f'{what}: {list(PENDING_WS180)} not merged or not written yet (f180_rules.PENDING_WS180 must be ())')


R_LIB_EXTRA_LIBRARIES = (*F171.R_LIB_EXTRA_LIBRARIES, 'v1.8.0 additions (r/library_v180 target, r/packages_v180_additions.lock.json)')


def r_lib_extra(libs, sep=';') -> str:
    """STATEXPLORE_R_LIB_EXTRA for the suite of record: all three addition libraries, in search order. The variable replaces
    the program's own list, so a library left out here would be missing in every test."""
    libs = [str(x) for x in (libs or [])]
    if len(libs) != len(R_LIB_EXTRA_LIBRARIES) or len(set(libs)) != len(libs) or any(not x or sep in x for x in libs):
        refuse('BINDING_MALFORMED', f'the suite of record needs exactly {len(R_LIB_EXTRA_LIBRARIES)} distinct addition libraries '
                                    f'({"; ".join(R_LIB_EXTRA_LIBRARIES)}), got {libs}')
    return sep.join(libs)


# ------------------------------------------------------------------------------- declared skips and open deviations
SKIP_CATEGORIES = dict(F171.SKIP_CATEGORIES)
HISTORY_XFAILS = F171.HISTORY_XFAILS
_OPEN_NODE = re.compile(r'^tests/test_v1(?:71|80)_[A-Za-z0-9_]+\.py::\S+$')
_FINDING, _DECISION = F171._FINDING, re.compile(r'^OWN-1(?:71|80)-\d{2}$')
OPEN_REASON = re.compile(r'OPEN DEVIATION (\S+), owner decision (OWN-1(?:71|80)-\d{2})\b')
DECISION_REGISTER = 'docs/v1.8.0/decision_register_v1.8.0.csv'
ACCEPTED_TEXT = re.compile(r'Accepted by the owner on \d{4}-\d{2}-\d{2} for v1\.(?:7\.1|8\.0):')
load_declared = _on_these_values('load_declared')
open_rows = _on_these_values('open_rows')
match_skips = _on_these_values('match_skips')
open_problem = _on_these_values('open_problem')
xfail_marker_problems = _on_these_values('xfail_marker_problems')
open_decision_problems = _on_these_values('open_decision_problems')

# ------------------------------------------------------------------------------------------------- acceptance kit
ACCEPTANCE_CONTRACT = 'SX-ACC-1.8.0-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.7.1-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f171.json'     # the SEALED contract file of the v1.7.1 binding
INHERITED_ACCEPTANCE_SHA256 = V171_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 551, 12
X180_IDS = [f'X180.{x}' for x in (
    'inputs.pinned', 'packages.bundled', 'effects.direct', 'pool.random', 'pool.comparisons', 'pool.few_studies', 'pool.tail', 'mh.estimates',
    'sparse.pause', 'edge.refused', 'edge.zero_variance', 'edge.single_study', 'edge.reversed', 'moderators', 'withheld_tests', 'leave_one_out',
    'egger', 'failure.recovers', 'script.replays', 'project.format6')]     # = src/statexplore/acceptance/cases_v180.py CHECK_IDS, in this order
P180_IDS = [f'P180.{x}' for x in ('page.example', 'page.zero_cell', 'plots.drawn', 'state.out_of_date', 'export.current_only', 'project.reopen',
                                  'stop.queued', 'stop.active', 'stop.finished', 'stop.next_fit')]     # = cases_v180_gui.py CHECK_IDS
NEW_CASE_IDS = {'X180': X180_IDS, 'P180': P180_IDS}
NEW_CASES = list(NEW_CASE_IDS)
NEW_FIXTURE_PINS: dict = {}
NEW_CASE_FIXTURES: dict = {'X180': [], 'P180': []}
PENDING_CASES: list = []
check_acceptance_contract = _on_these_values('check_acceptance_contract')

# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_NEW_CASES: list = []                        # no new case: ATA-CONTRACT-1.11.0 unchanged
ATA_NEW_REFUSAL_CASES: list = []
ATA_V0130_TESTCASES = 8                         # qa/ata_adapter/tests/test_v0130.py (ATA_LEGACY121_ZIPS set)
ATA_REFERENCE = {**F171.ATA_REFERENCE, 'adapter': '0.13.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.8.0', 'packages': 168,
                 'inherited_runtime_rule': 'CANDIDATE_INVENTORY_1.7.0', 'pilot_kit_dir': 'StatExplore-1.8.0-ATA-Pilot-Kit',
                 'inherited_configured_inventory': V171_REFERENCE['ata']['configured_testcases'],
                 'configured_inventory_min': V171_REFERENCE['ata']['configured_testcases'] + ATA_V0130_TESTCASES,
                 'controller_source_digest': '9f70ba20a0932e8f2b3f4fea3cd63ce18a574ea3b350c6586b678d93bab95bd5',
                 'legacy_adapter': {'adapter': '0.12.1', 'controller_digest_prefix': '413cdf03', 'runtime_rule': 'CANDIDATE_INVENTORY_1.7.0'}}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'carried method (PERF-REV-1 / -2, OWN-160-03 / -12 / -20 / -21) for v1.8.0; the target (the final '
                                                        'v1.8.0 portable), the baselines and the optional block are PROPOSALS, TO BE CONFIRMED BY THE '
                                                        'OWNER; protocol tools/perf_protocol_v180_rev1.json; run personally by the owner; never '
                                                        'DEFERRED, no pass transferred from v1.7.1 (its own timing, OWN-180-01, is separate)'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02 method (program-path outbound block of every bundled executable of the final '
                                                           'v1.8.0 portable, one elevation, the general firewall stays enabled); run personally by the '
                                                           'owner; never DEFERRED by the runner (the deferral OWN-170-10 is an open item, never a pass)'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F180 = list(V180_STAGES)
Q2_NEW_F180 = ['q2_v180_meta', 'q2_v180_fix']
Q2_SUITES = {**F171.Q2_SUITES, 'q2_v180_meta': ('meta',), 'q2_v180_fix': ('fix',)}
Q2_SUITE_STAGES = {**F171.Q2_SUITE_STAGES, 'q2_v180_meta': V180_STAGES, 'q2_v180_fix': V180_STAGES}

# ------------------------------------------------------------------------------------------------ host path
STAGE_DEPTH = {**F171.STAGE_DEPTH, 'v180_kit': 252}      # as v171_kit: Q1\W\tmp_v180_kit\fq1800\ (25) + F180 assembly (227, measured; no level added)
TARGET_ROOT = 'E:\\q9'
root_limit = _on_these_values('root_limit')
root_problem = _on_these_values('root_problem')
root_length_problem = _on_these_values('root_length_problem')


def all_planned_stages() -> list[str]:
    return sorted(set(F171.all_planned_stages()) | set(SOURCE_STAGES) | set(Q2_NEW_F180) | set(STAGE_DEPTH))


# ------------------------------------------------------------------------------------------------ runner manifest
MANIFEST_FINAL = 'RUNNER_SHA256SUMS_F180.txt'
MANIFEST_ASSEMBLY = 'RUNNER_SHA256SUMS_F180_ASSEMBLY.txt'
MANIFEST_OUTPUT_DIRS = tuple(F171.MANIFEST_OUTPUT_DIRS)
manifest_rows = _on_these_values('manifest_rows')
manifest_text = _on_these_values('manifest_text')


def manifest_problems(root: Path, must_list=('BINDING_F180.json', 'contracts/offline_f180.json')) -> list[str]:
    return [p.replace('bind_f171.py', 'bind_f180.py') for p in _manifest_problems(root, must_list)]


_manifest_problems = _on_these_values('manifest_problems')
