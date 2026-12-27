"""Qualification runner 1.0.0-F171.0 (StatExplore v1.7.1 corrective): the PREDECLARED rules that are new over runner
1.0.0-F170.0.

Standard library only. Design (as F170 over F163): the F170 rules module `f170_rules.py` (tools/fq170, unchanged, shipped in
the same runner folder; it re-exports f163_rules .. f160_rules) stays the single source of everything F171 inherits; this
module re-exports it through the module `__getattr__` and overrides ONLY what v1.7.1 changes. Everything here is fixed
BEFORE a v1.7.1 candidate exists; a candidate value that differs is a refusal, never a rebind.

What F171 changes (and nothing else):
  * identity: runner 1.0.0-F171.0 (predecessor 1.0.0-F170.0), candidate 1.7.1, source root statexplore-1.7.1, the 1.7.1
    archive names; the v1.7.0 build 3d2316f9 joins the required ancestors; worker.R and every R lock pin unchanged (the
    v1.7.0 additions lock is now an inherited pin).
  * source-suite stages: every F170 stage unchanged + NEW v171_<ws> stages for tests/test_v171_*.py (WS171), which leave the
    suite_g pool; v171_other must stay empty.
  * acceptance kit SX-ACC-1.7.1-1 = the SEALED SX-ACC-1.7.0-1 contract of the v1.7.0 binding (532 checks, 12 measurements,
    every pin unchanged; inherited/acceptance_f170.json 2c9db4df... = the sealed contracts/acceptance_f170.json listed in the
    committed v1.7.0 runner manifest) + exactly the case X171 (no measurement, no fixture).
  * ATA reference: adapter 0.12.1 (candidate 1.7.1); ATA-CONTRACT-1.11.0 and the runtime rule CANDIDATE_INVENTORY_1.7.0
    unchanged; the configured suite must run at least the accounted v1.7.0 number (492) + the successor adapter's own tests.
  * dispositions: performance (PERF171-REV-1; the timing target and the optional block are to be confirmed by the owner before
    any run) and offline REQUIRED, run by the owner personally; never DEFERRED by the runner. The owner's own deferral of the
    offline round (OWN-170-10) is recorded in the owner bundle and the registers as OWNER_DEFERRED: an open item, no pass.
  * Q1 = F170 Q1 + v171_*; Q2 = F170 Q2 + q2_v171_pre (the AUD170-001 / -002 regressions under Q2 conditions) + q2_v171_num
    (the independent numerical references of v1.7.1) + q2_v171_stop (Stop life cycle and large diagram), under Q2 conditions.
  * open deviations: category OPEN_DEVIATION, counted apart from PASS and SKIP; the review gate review_gate_f171.py passes a
    round only when every stage that is not PASS is on the predeclared list contracts/review_expected_f171.json.
  * host path: the F170 per-stage rule and every measured depth unchanged + the measured depth of the v171_kit stage. The F171
    assembly adds no folder level (mk_runner_f171.py), so the Q1 root limit stays 6 characters.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'fq170'):           # runner folder (modules side by side) or the repository tools/
    if (_p / 'f170_rules.py').is_file() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break
import f170_rules as F170  # noqa: E402
from f170_rules import (  # noqa: E402,F401  (inherited unchanged: the names the functions below or a plain import * reader need)
    MANIFEST_LATE_OWNERS, ROOTRULE, SANITIZED_PINS, SUITE_GROUPS, Refused, _workstream, contract_from_module, refuse, sha)


def __getattr__(name):           # every other public F170 name (and through it F163 .. F160) is inherited unchanged
    if name.startswith('__'):
        raise AttributeError(name)
    return getattr(F170, name)


VERSION = '1.0.0-F171.0'
PREDECESSOR = '1.0.0-F170.0'
CANDIDATE_VERSION = '1.7.1'
SOURCE_ROOT = 'statexplore-1.7.1'
ARCHIVES = {**F170.ARCHIVES,
            'source': 'statexplore-1.7.1-source.zip', 'portable': 'StatExplore-1.7.1-portable.zip',
            'kit': 'StatExplore-1.7.1-Acceptance-Kit.zip', 'ata': 'StatExplore-1.7.1-ATA-Pilot-Kit.zip'}
ANCESTORS = {'v1.7.0': '3d2316f9c3df75801374d7aa395372003e86a318', **F170.ANCESTORS}
SOURCE_PINS = {**F170.SOURCE_PINS, **F170.SOURCE_PINS_NEW}   # worker.R and every R lock unchanged (hard constraint)
SOURCE_PINS_NEW: dict = {}

# the sealed values of the v1.7.0 binding (tests/fixtures/v171/bound_v1.7.0-3d2316f9/BINDING_F170.json a06dcd33... = the copy in
# the published v1.7.0 runner archive; read only; history; PARTIAL = the owner-run perf placeholders, as sealed)
V170_REFERENCE = {
    'runner': '1.0.0-F170.0', 'build_commit': '3d2316f9c3df75801374d7aa395372003e86a318',
    'binding_sha256': 'a06dcd33ac54a8a3c814c7edcf9766e943e3c5a3055d6afc5c5106f63b4fb208',
    'portable_sha256': '7850e9094d9d2570feeeef426c93d3c070045716ee20ac6e1eaf10e672213ecf',
    'source_sha256': 'fa49daa0f5af319736dddd5aba20aadbe36ae11e05d1983356f29986ab59dd30',
    'kit_sha256': '20953966ac37d1e3d76a02621f8afd35214bd497648bbf6e751b4f4d37f2500a',
    'ata_kit_sha256': 'ed8517c57b839348d1648ff0d41f7e1a356986fbcf2f10368c846e72b9976dfd',
    'acceptance_contract_sha256': '2c9db4df60093431e2063040b15147f032b4d43f21d700bdc26ab9540944f40e',
    'offline_contract_sha256': '01775589c6377e622b687fba3812b33432ba6fd216e5a85dc34faa5bef44430a',
    'ata': {'adapter': '0.12.0', 'contract': 'ATA-CONTRACT-1.11.0', 'runtime_rule': 'CANDIDATE_INVENTORY_1.7.0',
            'configured_testcases': 492, 'configured_subtests': 15},
    'runtime_inventory': {'rule': 'CANDIDATE_INVENTORY_1.7.0', 'files': 8957, 'packages': 163}}
EVIDENCE_V170_BINDING = 'tests/fixtures/v171/bound_v1.7.0-3d2316f9/BINDING_F170.json'
EVIDENCE_V170_MANIFEST = 'tests/fixtures/v171/bound_v1.7.0-3d2316f9/RUNNER_SHA256SUMS_F170.txt'

# ---------------------------------------------------------------------------------------------- source-suite stages
WS171 = ('kit', 'num', 'pre', 'rec', 'stop')       # tests/test_v171_<ws>_*.py
PENDING_WS171 = ()                               # every v1.7.1 workstream is merged
V171_STAGES = [f'v171_{w}' for w in WS171] + ['v171_other']
SOURCE_STAGES = list(F170.SOURCE_STAGES) + V171_STAGES


def suite_stage(rel: str) -> str | None:
    """F170 file rule unchanged; tests/test_v171_<ws>_*.py -> v171_<ws> (else v171_other)."""
    if rel.startswith('tests/test_v171_'):
        return 'v171_' + _workstream(rel, 'tests/test_v171_', WS171)
    return F170.suite_stage(rel)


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


def require_merged(what: str) -> None:
    """F171: nothing of a candidate is bound, frozen or passed as clean while a parallel workstream is not merged."""
    if PENDING_WS171:
        refuse('ROSTER_INVALID', f'{what}: workstream(s) {list(PENDING_WS171)} are not merged yet (f171_rules.PENDING_WS171 must be ())')


# ------------------------------------------------------------------------------- declared skips and open deviations
# F171: a known deviation that is still open is neither a skip nor an approval. It has its own category, valid only for a
# STRICT xfail of a v171_* stage, with one exact node id, the finding and the owner decision (which must be pending). It is
# counted apart from PASS and SKIP everywhere; an unexpected pass, a plain skip or a missing test is a problem.
OPEN_DEVIATION = 'OPEN_DEVIATION'
SKIP_CATEGORIES = {**F170.SKIP_CATEGORIES,
                   OPEN_DEVIATION: 'a known open deviation (strict xfail) waiting for an owner decision: not a pass, not a skip, not approved'}
_OPEN_NODE = re.compile(r'^tests/test_v171_[A-Za-z0-9_]+\.py::\S+$')
_FINDING, _DECISION = re.compile(r'^[A-Z][A-Z0-9]*(-[A-Z0-9]+)+$'), re.compile(r'^OWN-171-\d{2}$')
OPEN_REASON = re.compile(r'OPEN DEVIATION (\S+), owner decision (OWN-171-\d{2})\b')     # the text every such xfail reason carries


# the only other xfails that may exist: the five strict history xfails of v1.7.0 (DEV-170-03 / DEV-170-D01), declared SUPERSEDED.
# They are the complete list of `pytest.xfail` outcomes in the sealed v1.7.0 suite of record, Q1 and Q2.
_B07 = 'tests/test_v170_cfa_routes.py::test_B07_mlr_sb2001_vs_predeclared_oracle_variant'
HISTORY_XFAILS = (
    'tests/test_v170_cfa_oracle.py::test_B02_mlr_scaled_test_vs_predeclared_variant',
    f'{_B07}[metric_vs_configural-metric-configural]', f'{_B07}[scalar_vs_metric-scalar-metric]', f'{_B07}[strict_vs_scalar-strict-scalar]',
    'tests/test_v170_meas_invariance.py::test_D02_mlr_scaled_difference_vs_oracle_predeclared_variant')


def junit_id(node: str) -> str:
    """tests/test_x.py::name -> tests.test_x::name (class name and name of the JUnit testcase, as the source stages write it)."""
    f, _s, rest = node.partition('::')
    return f.removesuffix('.py').replace('/', '.') + '::' + rest


def xfail_problem(node: str, category: str | None) -> str | None:
    """`node` ended as an expected failure (mark, pytest.xfail() in the body, or added at run time). Only an OPEN_DEVIATION row
    or one of the five history xfails with its SUPERSEDED row explains that; no other skip declaration does."""
    if category == OPEN_DEVIATION or (category == 'SUPERSEDED' and node in HISTORY_XFAILS):
        return None
    return f'expected failure (xfail) that is neither an open deviation nor a history xfail (declared: {category})'


def load_declared(path) -> dict:
    """The F160-SKIPS/1 roster with the F160 row rules + OPEN_DEVIATION rows {node, category, justification, max: 1, finding,
    decision}: exact node id of a v171_* stage only. (A reader older than F171 refuses such a row.)"""
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    if d.get('version') != 'F160-SKIPS/1' or not isinstance(d.get('skips'), list):
        refuse('BINDING_MALFORMED', 'declared skips: version / skips')
    seen = set()
    for s in d['skips']:
        is_open = s.get('category') == OPEN_DEVIATION
        keys = {'node', 'category', 'justification', 'max'} | ({'finding', 'decision'} if is_open else set())
        if set(s) != keys or s['category'] not in SKIP_CATEGORIES or not str(s['justification']).strip() \
                or type(s['max']) is not int or s['max'] < 1 or s['node'] in seen:
            refuse('BINDING_MALFORMED', f'declared skip row invalid: {s}')
        if s['category'] == 'OWNER_APPROVED' and not re.search(r'OWN-\d{3}-\d{2}', s['justification']):
            refuse('BINDING_MALFORMED', f'OWNER_APPROVED skip without an owner decision id: {s["node"]}')
        if is_open and not (s['max'] == 1 and _OPEN_NODE.match(s['node']) and not re.search(r'[*?]', s['node'])
                            and _FINDING.match(str(s['finding'])) and _DECISION.match(str(s['decision']))):
            refuse('BINDING_MALFORMED', f'OPEN_DEVIATION needs one exact v171 node id, a finding id and an OWN-171 decision id: {s}')
        seen.add(s['node'])
    return d


def open_rows(declared: dict) -> dict:
    return {r['node']: r for r in declared['skips'] if r['category'] == OPEN_DEVIATION}


def match_skips(skipped: list[str], declared: dict, collected: set[str] | None = None) -> dict:
    """F160 rule; an OPEN_DEVIATION row matches its exact node id only (a parametrized id is never read as a pattern)."""
    is_open = open_rows(declared)
    rest = {**declared, 'skips': [r for r in declared['skips'] if r['node'] not in is_open]}
    m = F170.match_skips([n for n in skipped if n not in is_open], rest, collected)
    hit = [n for n in skipped if n in is_open]
    m['declared'].update({n: is_open[n] for n in hit})
    m['undeclared'] = sorted(set(m['undeclared']) | {n for n in hit if collected is not None and n not in collected})
    m['over_max'] = sorted(set(m['over_max']) | {n for n in hit if hit.count(n) > 1})
    m['unused'] = sorted(set(m['unused']) | (set(is_open) - set(hit)))
    return m


def open_problem(outcome: str, xfail: bool, message: str, row: dict) -> str | None:
    """Why the recorded outcome of a declared open deviation is not the expected strict xfail (None = as declared)."""
    if outcome == 'PASS':
        return 'unexpected pass'
    if outcome != 'SKIP' or not xfail:
        return f'{outcome}, not an expected failure'
    if (row['finding'], row['decision']) not in OPEN_REASON.findall(message):
        return f'the xfail reason does not name {row["finding"]} and {row["decision"]}'
    return None


def open_text(row: dict) -> str:
    """The declaration text in the bound source contract (read back by open_from_text in the source stages)."""
    return f'[{OPEN_DEVIATION}] {row["finding"]} {row["decision"]}: {row["justification"]}'


def category_in_text(text: str | None) -> str | None:
    m = re.match(r'\[(\w+)\] ', text or '')
    return m.group(1) if m else None


def open_from_text(text: str) -> dict | None:
    m = re.match(rf'\[{OPEN_DEVIATION}\] (\S+) (\S+): ', text or '')
    return {'finding': m.group(1), 'decision': m.group(2)} if m else None


def xfail_marker_problems(declared: dict, markers: dict) -> list[str]:
    """`markers`: {node: [{strict, run, conditional, reason}]} of the collected xfail marks (xfail_roster_f171.py). Every
    declared open deviation must be one strict, unconditional, really executed xfail; no other test may carry the mark, except the five history xfails."""
    out, rows = [], open_rows(declared)
    for n, r in rows.items():
        ms = markers.get(n, [])
        if len(ms) != 1 or ms[0]['strict'] is not True or ms[0]['run'] is not True or ms[0]['conditional']:
            out.append(f'{n}: not exactly one strict, unconditional, executed xfail mark: {ms}')
        elif (r['finding'], r['decision']) not in OPEN_REASON.findall(ms[0]['reason']):
            out.append(f'{n}: the xfail reason does not name {r["finding"]} and {r["decision"]}')
    return out + [f'{n}: xfail mark without an OPEN_DEVIATION declaration' for n in sorted(markers)
                  if n not in rows and n not in HISTORY_XFAILS]


DECISION_REGISTER = 'docs/v1.7.1/decision_register_v1.7.1.csv'
OPEN_DECISION_STATUS = 'PROPOSED / PENDING_OWNER'
ACCEPTED_TEXT = re.compile(r'Accepted by the owner on \d{4}-\d{2}-\d{2} for v1\.7\.1:')      # the only wording of an acceptance


def open_decision_problems(declared: dict, src: Path) -> list[str]:
    """Every declared open deviation has its decision row in the register of the same tree, and that row is
    either still open or says that the owner accepted it for v1.7.1 (after the build ce067660). The deviation stays an open deviation in both cases."""
    rows = open_rows(declared)
    if not rows:
        return []
    with open(Path(src) / DECISION_REGISTER, encoding='utf-8-sig', newline='') as f:
        reg = {r['decision_id']: r for r in csv.DictReader(f)}
    out = []
    for r in rows.values():
        d = reg.get(r['decision'])
        ok = d is not None and r['finding'] in d['decision'] and (
            d['status'] == OPEN_DECISION_STATUS or (d['status'] == 'DECIDED' and ACCEPTED_TEXT.search(d['decision'])))
        if not ok:
            out.append(f'{r["node"]}: {r["decision"]} is not an open ({OPEN_DECISION_STATUS}) row naming {r["finding"]}, nor one that the owner accepted')
    return out


# ------------------------------------------------------------------------------------------------- acceptance kit
ACCEPTANCE_CONTRACT = 'SX-ACC-1.7.1-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.7.0-1'
INHERITED_ACCEPTANCE_FILE = 'contracts/acceptance_f170.json'     # the SEALED contract file of the v1.7.0 binding
INHERITED_ACCEPTANCE_SHA256 = V170_REFERENCE['acceptance_contract_sha256']
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 532, 12
X171_IDS = ['X171.inputs.regenerated', 'X171.coverage.item_absent_in_group', 'X171.coverage.one_value_blocks',
            'X171.coverage.overlap_control', 'X171.magnitude.large_small', 'X171.magnitude.genuine_singularity',
            'X171.recovery.fit_after_refusal',
            'X171.stop.queued', 'X171.stop.starting_r', 'X171.stop.preparing_data', 'X171.stop.active_fit',
            'X171.stop.finished_not_shown', 'X171.stop.invariance', 'X171.stop.refit_identical', 'X171.stop.saved_project',
            'X171.diagram.six_factor_view', 'X171.diagram.controls', 'X171.diagram.exports', 'X171.diagram.small_control']     # = src/statexplore/acceptance/cases_v171.py CHECK_IDS, in this order
NEW_CASE_IDS = {'X171': X171_IDS}
NEW_CASES = list(NEW_CASE_IDS)
NEW_FIXTURE_PINS: dict = {}
NEW_CASE_FIXTURES: dict = {'X171': []}
PENDING_CASES: list = []


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """Bind-time rule for SX-ACC-1.7.1-1 (the F170 rule one version further). `new` = contract_from_module(candidate
    contract.py) (case_order optional); `inherited` = the sealed contracts/acceptance_f170.json (SX-ACC-1.7.0-1). Every
    inherited case / id / measurement, fixture pin, manual fixture and case-fixture list unchanged; exactly the new case
    NEW_CASE_IDS (ids and order), no measurement, exactly the fixtures NEW_FIXTURE_PINS / NEW_CASE_FIXTURES."""
    def no(msg):
        refuse('CONTRACT_MISMATCH', msg)
    if new.get('contract') != ACCEPTANCE_CONTRACT or inherited.get('contract') != INHERITED_ACCEPTANCE:
        no(f'contracts {new.get("contract")} / {inherited.get("contract")}')
    if not all(NEW_CASE_IDS.values()):
        refuse('UNBOUND_PLACEHOLDER', 'the new case ids are not predeclared yet (f171_rules.NEW_CASE_IDS)')
    inv, meas = new['inventory'], new['measurements']
    if (sum(map(len, inherited['inventory'].values())), sum(map(len, inherited['measurements'].values()))) != (INHERITED_CHECKS, INHERITED_MEASUREMENTS):
        no(f'the inherited contract is not the {INHERITED_CHECKS} / {INHERITED_MEASUREMENTS} of {INHERITED_ACCEPTANCE}')
    for c, ks in inherited['inventory'].items():
        if inv.get(c) != ks:
            no(f'inherited case {c} changed')
    for c, ks in inherited['measurements'].items():
        if meas.get(c, []) != ks:
            no(f'inherited measurements of {c} changed')
    old = inherited['fixtures']
    if {n: h for n, h in new['fixtures'].items() if n in old} != old:
        no(f'inherited fixture pins differ from the sealed {INHERITED_ACCEPTANCE} ones')
    if {n: h for n, h in new['fixtures'].items() if n not in old} != NEW_FIXTURE_PINS:
        no('new fixture pins differ from the predeclared NEW_FIXTURE_PINS')
    if new.get('manual_fixtures') != inherited.get('manual_fixtures'):
        no('manual fixtures changed')
    for n, h in SANITIZED_PINS.items():
        if new['fixtures'].get(n) != h:
            no(f'{n} is not pinned to the sanitized fixture {h[:12]}')
    if 'case_fixtures' in new and 'case_fixtures' in inherited:
        if {c: v for c, v in new['case_fixtures'].items() if c in inherited['case_fixtures']} != inherited['case_fixtures']:
            no('inherited case fixture lists changed')
        for c in NEW_CASES:
            if list(new['case_fixtures'].get(c) or []) != list(NEW_CASE_FIXTURES.get(c) or []):
                no(f'{c} fixture list differs from the predeclared one')
    added = [c for c in inv if c not in inherited['inventory']]
    if added != NEW_CASES:
        no(f'new cases {added} differ from the predeclared {NEW_CASES}')
    for c, ids in NEW_CASE_IDS.items():
        if list(inv[c]) != list(ids):
            no(f'{c} ids differ: missing {sorted(set(ids) - set(inv[c]))}, extra {sorted(set(inv[c]) - set(ids))}'
               + ('' if set(inv[c]) != set(ids) else ', order differs'))
        if meas.get(c):
            no(f'{c} declares measurements (predeclared: none)')
    if 'case_order' in new and [c for c in new['case_order'] if c in NEW_CASES] != NEW_CASES:
        no('the new case is not in the contract case order')
    if set(PENDING_CASES) & set(inv):
        no('a reserved case is in the inventory without a contract revision')
    return {'checks': sum(map(len, inv.values())), 'measurements': sum(map(len, meas.values())),
            'inherited_checks': INHERITED_CHECKS, 'new': {c: len(ids) for c, ids in NEW_CASE_IDS.items()}}


# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_NEW_CASES: list = []                        # no new case: ATA-CONTRACT-1.11.0 unchanged
ATA_NEW_REFUSAL_CASES: list = []
ATA_V0121_TESTCASES = 8                         # qa/ata_adapter/tests/test_v0121.py (ATA_LEGACY120_ZIPS set)
ATA_REFERENCE = {**F170.ATA_REFERENCE, 'adapter': '0.12.1', 'inherited_contract': 'ATA-CONTRACT-1.11.0',
                 'inherited_runtime_rule': 'CANDIDATE_INVENTORY_1.7.0', 'pilot_kit_dir': 'StatExplore-1.7.1-ATA-Pilot-Kit',
                 'inherited_configured_inventory': V170_REFERENCE['ata']['configured_testcases'],
                 # F171: the configured suite must also run the successor adapter's own tests (492 + 8 = 500)
                 'configured_inventory_min': V170_REFERENCE['ata']['configured_testcases'] + ATA_V0121_TESTCASES,
                 'controller_source_digest': '413cdf03b00bfbd1d55a62b4b088cfaf19187a12ba0efcc808b5b67610cc3a50',
                 'legacy_adapter': {'adapter': '0.12.0', 'controller_digest_prefix': '2d9f1d7c', 'runtime_rule': 'CANDIDATE_INVENTORY_1.7.0'}}

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'OWN-160-03 / -12 / -20 / -21 (PERF-REV-1 / -2) and OWN-170-08, carried to the v1.7.1 '
                                                        'corrective: proposed target = the final v1.7.1 portable, proposed optional block '
                                                        'v1.6.3, both TO BE CONFIRMED BY THE OWNER before any timing run; required baselines '
                                                        'v1.4.0 / v1.5.0 / v1.5.1; protocol tools/perf_protocol_v171_rev1.json; run personally '
                                                        'by the owner (G4 PENDING_OWNER until then); never DEFERRED, no pass transferred from '
                                                        'v1.7.0'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02 method (program-path outbound block of every bundled executable '
                                                           'of the final v1.7.1 portable, one elevation, the general firewall stays '
                                                           'enabled); run personally by the owner (G4 PENDING_OWNER until then); '
                                                           'never DEFERRED by the runner (the owner deferred the run itself, OWN-170-10: '
                                                           'OWNER_DEFERRED in the records, never a pass)'}}

# --------------------------------------------------------------------------------------- Q1 / Q2 step lists
Q1_NEW_F171 = list(V171_STAGES)
Q2_NEW_F171 = ['q2_v171_pre', 'q2_v171_num', 'q2_v171_stop']
Q2_SUITES = {**F170.Q2_SUITES, 'q2_v171_pre': ('pre',), 'q2_v171_num': ('num',), 'q2_v171_stop': ('stop',)}
Q2_SUITE_STAGES = {**F170.Q2_SUITE_STAGES, 'q2_v171_pre': V171_STAGES, 'q2_v171_num': V171_STAGES, 'q2_v171_stop': V171_STAGES}

# ------------------------------------------------------------------------------------------------ host path
STAGE_DEPTH = {**F170.STAGE_DEPTH,
               'v171_kit': 252}      # Q1\W\tmp_v171_kit\fq1710\ (25) + F171 assembly (227, measured; no level added over F170)
TARGET_ROOT = 'E:\\q8'               # 5 characters; any root of at most root_limit(Q1)[0] characters works


def root_limit(stages):
    return ROOTRULE.root_limit(stages, STAGE_DEPTH)


def root_problem(root, stages) -> str | None:
    """FREEZE163-02 rule: None when every planned stage fits below `root`, else the refusal text."""
    return ROOTRULE.root_problem(root, stages, STAGE_DEPTH)


def all_planned_stages() -> list[str]:
    return sorted(set(SOURCE_STAGES) | set(F170.Q2_NEW_F170) | set(Q2_NEW_F171) | set(STAGE_DEPTH))


def root_length_problem(root, stages=None) -> str | None:
    """Inherited call signature: with no stage list, every Q1 + Q2 stage is planned."""
    return root_problem(root, list(stages) if stages is not None else all_planned_stages())


# ------------------------------------------------------------------------------------------------ runner manifest
MANIFEST_FINAL = 'RUNNER_SHA256SUMS_F171.txt'
MANIFEST_ASSEMBLY = 'RUNNER_SHA256SUMS_F171_ASSEMBLY.txt'
MANIFEST_OUTPUT_DIRS = tuple(F170.MANIFEST_OUTPUT_DIRS)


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


def manifest_problems(root: Path, must_list=('BINDING_F171.json', 'contracts/offline_f171.json')) -> list[str]:
    root = Path(root)
    m = root / MANIFEST_FINAL
    if not m.is_file():
        return [f'{MANIFEST_FINAL} missing (run bind_f171.py manifest after binding / sealing)']
    listed = {}
    for ln in m.read_text(encoding='utf-8').splitlines():
        if ln.strip():
            h, _s, rel = ln.partition('  ')
            listed[rel] = h
    have = manifest_rows(root)
    probs = [f'listed but absent: {r}' for r in sorted(set(listed) - set(have))]
    probs += [f'present but unlisted: {r}' for r in have if r not in listed]
    probs += [f'hash differs: {r}' for r in have if r in listed and sha(root / r) != listed[r]]
    probs += [f'not listed: {r}' for r in must_list if r not in listed]
    return probs
