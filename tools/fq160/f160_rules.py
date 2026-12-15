"""Qualification runner 1.0.0-F160.0 (StatExplore v1.6.0): the PREDECLARED rules that are new over runner 1.0.0-F151.0.

Standard library only. Imported by roster_freeze.py, mk_suite_of_record.py, check_junit.py, bind_f160.py and (once the
runner folder is assembled by mk_runner.py) by the runner's own stages. Everything here is fixed BEFORE a v1.6.0
candidate exists; a candidate value that differs is a refusal, never a rebind (handoff 11 §Regression: freeze the test
inventory before runs; PERF_OFFLINE_PROTOCOL.md: no change after the first candidate measurement).

Contents
  * source-suite stage rules: suite_g1..8 (inherited round-robin of the files that are not v150 / v151 / v160 files),
    v150_<ws> / v151_<ws> (inherited F150 / F151 rules, unchanged) and NEW v160_<ws> for the v1.6.0 workstreams.
    Workstreams G (med), I (mi) and V (amd) are declared now: their stages exist (empty until merged) so adding their
    test files later is a data change, not a rule change.
  * acceptance kit SX-ACC-1.6.0-1: the sealed SX-ACC-1.5.1-1 contract (408 checks, 12 measurements) unchanged with the
    OWN-160-14 fixture substitution (50 / 52D -> 50S / 52S, same check ids) + exactly one new case V16 (V16_IDS).
  * ATA / runtime references of v1.6.0: adapter 0.11.0, ATA-CONTRACT-1.10.0 = 43 inherited cases + ATA-220..227 (51),
    2 refusal cases, 32 A3 routes, 55 anchors; runtime rule CANDIDATE_INVENTORY_1.6.0, 159 packages.
  * dispositions: performance and offline are REQUIRED (OWN-160-03 / -12, OWN-160-02); the v1.5.1 deferrals do not carry.
  * declared-skip rule: every skip of the suite of record must be a predeclared node id with a justification of an
    allowed category; NOT_RUN, SKIP and FAIL are distinct and never promoted.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import re
from pathlib import Path

VERSION = '1.0.0-F160.0'
PREDECESSOR = '1.0.0-F151.0'
CANDIDATE_VERSION = '1.6.0'
SOURCE_ROOT = 'statexplore-1.6.0'
ARCHIVES = {'source': 'statexplore-1.6.0-source.zip', 'portable': 'StatExplore-1.6.0-portable.zip',
            'kit': 'StatExplore-1.6.0-Acceptance-Kit.zip', 'ata': 'StatExplore-1.6.0-ATA-Pilot-Kit.zip',
            'pf018': 'StatExplore_Permanent_Fixtures_v0.18.0.zip', 'pf018_public': 'StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip'}
# PF v0.18.0 (tools/pf018/build_pf018.py, reproducible; pins tools/pf018/expected_zip.sha256 and
# expected_public_zip.sha256): `bind_f160.py hashes --pf018` accepts only these bytes
PF018_SHA256 = '606117b21798343dfcb1500d9f07a2e4c427eae78bebce9495fdf082ad6ba4d2'
PF018_PUBLIC_SHA256 = '0b954b22e746c628551d168fe9ea59b388ab1548de2e078fadca6f120238c21e'
# ancestry: the v1.5.1 build, the v1.5.0 build and v1.4.0 final must all be ancestors of the candidate build commit
ANCESTORS = {'v1.5.1': '2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15', 'v1.5.0': '241076d', 'v1.4.0': 'fa919a9'}
SOURCE_PINS = {'src/statexplore/r/worker.R': 'd7fe1f46', 'r/packages.lock.json': '812edbf6'}   # prefixes; unchanged (hard constraint)


class Refused(Exception):
    def __init__(self, reason: str, detail: str):
        super().__init__(f'REFUSED[{reason}] {detail}')
        self.reason, self.detail = reason, detail


def refuse(reason: str, detail: str):
    raise Refused(reason, detail)


def sha(p) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------- source-suite stages
WS150 = ('mi', 'pool', 'teach', 'rcode', 'prec', 'carry', 'migui')            # F150 rule (inherited, unchanged)
WS151 = ('mcar', 'routes', 'store', 'teach', 'kit', 'evid')                    # F151 rule (inherited, unchanged)
# F160: the v1.6.0 workstreams. Longest names first where one is a prefix of another (infra2 before infra).
WS160 = ('infra2', 'infra', 'rel', 'agree', 'efa', 'mixed', 'long', 'power', 'ifix', 'close', 'kit',
         'med', 'mi', 'amd',                                                   # med / mi / amd: G / I / V, declared now
         'integ2', 'prefreeze')                                                # integration round 2 / pre-freeze (2026-12-15)
PENDING_WS160 = ('med', 'mi', 'amd')                                           # may be empty until merged (not a refusal)
V150_STAGES = [f'v150_{w}' for w in WS150] + ['v150_other']
V151_STAGES = [f'v151_{w}' for w in WS151] + ['v151_other']
V160_STAGES = [f'v160_{w}' for w in WS160] + ['v160_other']
SUITE_GROUPS = [f'suite_g{i}' for i in range(1, 9)]
SOURCE_STAGES = SUITE_GROUPS + V150_STAGES + V151_STAGES + V160_STAGES
ATA_SUITE_STAGE = 'ata_configured'      # qa/ata_adapter/tests (configured with the ATA env; its own stage, unchanged)


def _workstream(rel: str, prefix: str, ws: tuple) -> str:
    n = rel[len(prefix):]
    return next((w for w in ws if n.startswith(w + '_') or n == w + '.py'), 'other')


def suite_stage(rel: str) -> str | None:
    """The v150_* / v151_* / v160_* stage of a test file by the predeclared file rule; None for a suite_g file."""
    for ver, ws in (('150', WS150), ('151', WS151), ('160', WS160)):
        if rel.startswith(f'tests/test_v{ver}_'):
            return f'v{ver}_' + _workstream(rel, f'tests/test_v{ver}_', ws)
    return None


def suite_groups(files) -> dict:
    files = sorted(files)
    if len(files) != len(set(files)) or not all(f.startswith('tests/test_') and f.endswith('.py') and f.count('/') == 1 for f in files):
        refuse('BINDING_MALFORMED', 'source test files must be unique tests/test_*.py paths')
    legacy = [f for f in files if suite_stage(f) is None]
    groups = {g: legacy[i::8] for i, g in enumerate(SUITE_GROUPS)}
    for s in V150_STAGES + V151_STAGES + V160_STAGES:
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
ACCEPTANCE_CONTRACT = 'SX-ACC-1.6.0-1'
INHERITED_ACCEPTANCE = 'SX-ACC-1.5.1-1'
INHERITED_CHECKS, INHERITED_MEASUREMENTS = 408, 12
V16_IDS = (['V16.fixtures'] + [f'V16.{f}.{k}' for f in ('rel', 'agree', 'fa', 'mixed', 'long')
                               for k in ('result', 'typed', 'refusal', 'report', 'edu')]
           + ['V16.gui.workspaces', 'V16.gui.fa_refusal', 'V16.lineage.stale', 'V16.power.cancel', 'V16.runtime.glmmadaptive'])
# round 2 (G / I / V merged): G16 / I16 / A16 (+ W16 workspace workflows when wired); ids exactly as below, in order
NEW_CASE_IDS = {'V16': V16_IDS,
                'G16': ['G16.result', 'G16.typed', 'G16.refusal', 'G16.report', 'G16.edu'],
                'I16': ['I16.result', 'I16.reader', 'I16.display', 'I16.refusal'],
                'A16': ['A16.partitions', 'A16.refusal'],
                'W16': ["W16.fixtures", "W16.scale.score_confirm", "W16.scale.refusal", "W16.rel.alpha", "W16.rel.refusal", "W16.rel.edu_fresh", "W16.rel.switch_discards", "W16.agree.kappa", "W16.agree.icc_plot", "W16.agree.refusal", "W16.fa.pca", "W16.fa.efa_heatmap", "W16.fa.compare_select", "W16.mixed.guided_preview", "W16.mixed.fit", "W16.mixed.typed", "W16.mixed.free_form", "W16.long.fit", "W16.long.typed", "W16.long.refusal", "W16.power.planning", "W16.power.sim", "W16.power.cancel", "W16.power.refusal", "W16.power.code", "W16.med.within_between", "W16.med.refusal", "W16.amd.search", "W16.amd.refusal", "W16.amd.transfer", "W16.mi.contrast", "W16.mi.contrast_refusal", "W16.mi.contrast_switch"]}
NEW_CASES = list(NEW_CASE_IDS)
PENDING_CASES: list = []                          # nothing reserved any more
FIXTURE_SUBSTITUTION = {   # OWN-160-14: new id -> (inherited id, inherited SHA-256); the new SHA-256 is bound from the kit
    'StatExplore_Test50S_Reproducibility.sxp': ('StatExplore_Test50_Reproducibility.sxp',
                                                '2a1733cb0f1f60773a9856707b2fb93e496f1be53b39094acb1362251aa99ad4'),
    'StatExplore_Test52S_Persistence.sxp': ('StatExplore_Test52D_Persistence.sxp',
                                            '2d7e6b80d26b135aaf4f66bd0f8a07747d86c702f9f81f1146c5dff73b743f89')}
SANITIZED_PINS = {'StatExplore_Test50S_Reproducibility.sxp': '120f3e93f3f5aa2840725b5698030c2c08c28334cc2c6355daf761cd82dd6d9d',
                  'StatExplore_Test52S_Persistence.sxp': 'e2ed978d6628461f184511ec4a7b5aa19e5cdf1560709f139da9580dc5eda856'}


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """Bind-time rule for SX-ACC-1.6.0-1. `new` / `inherited` = {'contract', 'inventory', 'measurements', 'fixtures',
    'case_fixtures', 'manual_fixtures'} (the F151 contract JSON layout + case_fixtures). Every inherited case / id /
    measurement unchanged; the fixture pins equal the inherited ones after undoing exactly the OWN-160-14 substitution
    (and the new pins are the sanitized fixtures' SHA-256); the case fixture lists likewise; exactly one new case V16 with
    exactly V16_IDS (order included), no measurement; no pending case present."""
    if new.get('contract') != ACCEPTANCE_CONTRACT or inherited.get('contract') != INHERITED_ACCEPTANCE:
        refuse('CONTRACT_MISMATCH', f'contracts {new.get("contract")} / {inherited.get("contract")}')
    inv, meas = new['inventory'], new['measurements']
    for c, ks in inherited['inventory'].items():
        if inv.get(c) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited case {c} changed')
    for c, ks in inherited['measurements'].items():
        if meas.get(c, []) != ks:
            refuse('CONTRACT_MISMATCH', f'inherited measurements of {c} changed')
    if sum(map(len, inherited['inventory'].values())) != INHERITED_CHECKS or sum(map(len, inherited['measurements'].values())) != INHERITED_MEASUREMENTS:
        refuse('CONTRACT_MISMATCH', 'the inherited contract is not the 408 / 12 of SX-ACC-1.5.1-1')
    undo = {FIXTURE_SUBSTITUTION.get(k, (k, v))[0]: FIXTURE_SUBSTITUTION.get(k, (k, v))[1] for k, v in new['fixtures'].items()}
    if undo != inherited['fixtures'] or new.get('manual_fixtures') != inherited.get('manual_fixtures'):
        refuse('CONTRACT_MISMATCH', 'fixture pins differ from the inherited ones beyond the OWN-160-14 substitution')
    for n, h in SANITIZED_PINS.items():
        if new['fixtures'].get(n) != h:
            refuse('CONTRACT_MISMATCH', f'{n} is not pinned to the sanitized fixture {h[:12]}')
    if 'case_fixtures' in new and 'case_fixtures' in inherited:
        cf = {c: [FIXTURE_SUBSTITUTION.get(n, (n,))[0] for n in v] for c, v in new['case_fixtures'].items() if c in inherited['case_fixtures']}
        if cf != inherited['case_fixtures']:
            refuse('CONTRACT_MISMATCH', 'case fixture lists differ beyond the OWN-160-14 substitution')
    added = [c for c in inv if c not in inherited['inventory']]
    if added != NEW_CASES:   # contract order
        refuse('CONTRACT_MISMATCH', f'new cases {added} differ from the predeclared {NEW_CASES}')
    for c, ids in NEW_CASE_IDS.items():
        if list(inv[c]) != list(ids):
            refuse('CONTRACT_MISMATCH', f'{c} ids differ: missing {sorted(set(ids) - set(inv[c]))}, extra {sorted(set(inv[c]) - set(ids))}')
        if meas.get(c):
            refuse('CONTRACT_MISMATCH', f'{c} declares measurements (predeclared: none)')
    if set(PENDING_CASES) & set(inv):
        refuse('CONTRACT_MISMATCH', 'a reserved case is in the inventory without a contract revision')
    return {'checks': sum(map(len, inv.values())), 'measurements': sum(map(len, meas.values())),
            'inherited_checks': INHERITED_CHECKS, 'new': {c: len(ids) for c, ids in NEW_CASE_IDS.items()}}


def contract_from_module(contract) -> dict:
    """The contract JSON of a loaded acceptance.contract module (the runner's layout)."""
    return {'contract': contract.CONTRACT_VERSION, 'inventory': {c: list(v) for c, v in contract.INVENTORY.items()},
            'measurements': {c: list(v) for c, v in contract.MEASUREMENTS.items()}, 'fixtures': dict(contract.PINNED_FIXTURES),
            'case_fixtures': {c: list(v) for c, v in contract.CASE_FIXTURES.items()},
            'manual_fixtures': dict(contract.MANUAL_FIXTURES), 'case_order': list(contract.CASE_ORDER)}


# ----------------------------------------------------------------------------------------------- ATA / runtime
ATA_REFERENCE = {'adapter': '0.11.0', 'contract': 'ATA-CONTRACT-1.10.0', 'cases': 51, 'refusal_cases': ['ATA-R01', 'ATA-R02'],
                 'gui_cases': 32, 'anchors': 55, 'new_cases': ['ATA-220', 'ATA-221', 'ATA-222', 'ATA-223', 'ATA-224', 'ATA-225', 'ATA-226', 'ATA-227'],
                 'runtime_rule': 'CANDIDATE_INVENTORY_1.6.0', 'packages': 159, 'pilot_kit_dir': 'StatExplore-1.6.0-ATA-Pilot-Kit',
                 'inherited_configured_inventory': 429}
RUNTIME_ADDITION = {'GLMMadaptive': '0.9-9'}       # the only new R package (OWN-160-05)

# --------------------------------------------------------------------------------------------- dispositions
DISPOSITIONS = {'perf': {'status': 'REQUIRED', 'basis': 'OWN-160-03 / OWN-160-12: owner-attended idle blocks; the v1.5.1 deferral OWN-151-01 does not carry'},
                'offline': {'status': 'REQUIRED', 'basis': 'OWN-160-02: program-path outbound block of every bundled executable, one elevation; OWN-151-02 does not carry'}}

# ------------------------------------------------------------------------------------------------ declared skips
SKIP_CATEGORIES = {
    'ENV_ATA_EVIDENCE': 'needs a configured ATA evidence variable (run in the ata_configured stage)',
    'ENV_PRIVATE': 'needs a private, locally authorized input (identity file, private parents, HRS) never in public evidence',
    'REAL_DISPLAY': 'needs the real Windows display (offscreen suite of record)',
    'PLATFORM': 'platform-specific branch that cannot apply on this host (e.g. non-Windows path)',
    'HISTORICAL_BINDING': 'historical record bound to an older build source (docs/v1.5.0 / v1.6.0 HISTORICAL_TEST_BINDING.md)',
    'OPTIONAL_DEPENDENCY': 'an optional dependency the release does not bundle (predeclared)',
    'RUNTIME_CONDITION': 'applies only to a runtime the release does not bundle (e.g. pandas >= 3) or is a parametrized no-op on it',
    'SUPERSEDED': 'superseded by a versioned successor test (docs/v1.5.1/SUPERSEDED_TESTS.md, docs/v1.6.0 supersessions)',
    'OWNER_APPROVED': 'an explicit owner decision (cite its id)'}
# inherited reason text (developer skip roster of v1.5.0 / v1.5.1) -> category; first matching prefix wins
REASON_CATEGORY = [('pandas >= 3', 'RUNTIME_CONDITION'), ('mu exists only', 'RUNTIME_CONDITION'),
                   ('historical v1.', 'HISTORICAL_BINDING'), ('superseded', 'SUPERSEDED'), ('opt-in real-display', 'REAL_DISPLAY'),
                   ('screenshots only', 'ENV_PRIVATE'), ('declared skip: SX_PRIVACY_IDENTITY_FILE', 'ENV_PRIVATE'),
                   ('declared skip: SX_OWN16014_PARENTS', 'ENV_PRIVATE'), ('ATA_', 'ENV_ATA_EVIDENCE')]
NOOP_CONTROL = ' does not change a writeable frame here (no-op control)'


def category_of(reason: str) -> str | None:
    if reason.endswith(NOOP_CONTROL):
        return 'RUNTIME_CONDITION'
    return next((c for p, c in REASON_CATEGORY if reason.startswith(p) or p in reason[:80]), None)
NODE_ID = re.compile(r'^tests/test_[A-Za-z0-9_]+\.py::[^\s]+$|^qa/ata_adapter/tests/test_[A-Za-z0-9_]+\.py::[^\s]+$')


def load_declared(path) -> dict:
    """The predeclared skip roster: {"version": "F160-SKIPS/1", "skips": [{"node": <exact node id or fnmatch pattern over node
    ids>, "category": <SKIP_CATEGORIES key>, "justification": <text>, "max": <int, how many nodes it may match>}]}."""
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    if d.get('version') != 'F160-SKIPS/1' or not isinstance(d.get('skips'), list):
        refuse('BINDING_MALFORMED', 'declared skips: version / skips')
    seen = set()
    for s in d['skips']:
        if set(s) != {'node', 'category', 'justification', 'max'} or s['category'] not in SKIP_CATEGORIES \
                or not str(s['justification']).strip() or type(s['max']) is not int or s['max'] < 1 or s['node'] in seen:
            refuse('BINDING_MALFORMED', f'declared skip row invalid: {s}')
        if s['category'] == 'OWNER_APPROVED' and not re.search(r'OWN-\d{3}-\d{2}', s['justification']):
            refuse('BINDING_MALFORMED', f'OWNER_APPROVED skip without an owner decision id: {s["node"]}')
        seen.add(s['node'])
    return d


def match_skips(skipped: list[str], declared: dict, collected: set[str] | None = None) -> dict:
    """Map every skipped node id to its declaration. Returns {'declared': {node: row}, 'undeclared': [...],
    'over_max': [...], 'unused': [...]} - undeclared / over_max are failures of the suite of record; unused declarations
    are reported (a predeclared skip that did not happen is not a failure, it just ran)."""
    rows = declared['skips']; hits = {r['node']: 0 for r in rows}; out = {}; und = []
    for n in skipped:
        r = next((r for r in rows if r['node'] == n), None) or next((r for r in rows if fnmatch.fnmatchcase(n, r['node'])), None)
        if r is None:
            und.append(n); continue
        hits[r['node']] += 1; out[n] = r
    if collected is not None:
        und += [n for n in skipped if n not in collected and n not in und]      # a skip of an uncollected node is invalid
    return {'declared': out, 'undeclared': sorted(set(und)), 'over_max': sorted(k for k, v in hits.items() if v > next(r['max'] for r in rows if r['node'] == k)),
            'unused': sorted(k for k, v in hits.items() if v == 0)}


# --------------------------------------------------------------------------------------- Q1 / Q2 step lists (11)
# Inherited F151 stages keep their names and code; the F160 changes are listed in contracts/stage_inventory_f160.json.
Q1_NEW = ['frozen_acceptance', 'ata', 'ata_configured'] + V160_STAGES + ['pf018', 'route_registry_crosswalk', 'identity_g0']
Q2_NEW = ['frozen_acceptance', 'ata', 'v160_rel', 'v160_agree', 'v160_efa', 'v160_mixed', 'v160_long', 'v160_power',
          'q2_v160_adversarial', 'q2_v160_independent_seeds']
SEPARATE_ROUNDS = ['PERF', 'PERFNEW', 'OFFLINE']        # bound to the same candidate; distinct runs; never omitted
