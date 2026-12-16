"""Version port of the qualification runner 1.0.0-F151.0 -> 1.0.0-F160.0 (StatExplore v1.6.0).

The F151 runner itself was produced from F150.2 as a renamed, minimally patched copy (its binding_F151.diff). This module
does the same for F160, DETERMINISTICALLY and reviewably: every F151 module that carries the version in its name or text
is copied under its F160 name with
  1. TOKENS: the mechanical renames (module / binding / contract file names, runner version, run label), applied in order;
  2. PATCHES: exact-match replacements (each must match EXACTLY the declared number of times, else the port refuses) for
     the v1.6.0 semantics: the F160 stage rules / acceptance rule / ATA reference values from f160_rules.py, the v160_*
     source stages and the new stages, the non-deferred perf / offline rounds, the v1.5.1 reference values;
  3. APPENDIX: F160 sections appended to a module (later definitions override earlier ones in the module namespace).
mk_runner.py applies it after extracting the published F151 runner; the assembled folder holds F151 files (history,
untouched) and their F160 counterparts. `python port_f160.py --diff <F151 runner folder> <out.diff>` writes the
unified diff F151 -> F160 for review (the successor of binding_F151.diff).
"""
from __future__ import annotations

import difflib
import sys
from pathlib import Path

FILES = {   # F151 file -> F160 file
    'f151.py': 'f160.py', 'f151_stages.py': 'f160_stages.py', 'runner.py': 'runner.py', 'combined.py': 'combined.py',
    'q2_extra.py': 'q2_extra.py', 'b3_extra.py': 'b3_extra.py', 'tools/collect_groups_f151.py': 'tools/collect_groups_f160.py',
    'Run_Combined_Qualification.bat': 'Run_Combined_Qualification.bat', 'Run_Unattended.bat': 'Run_Unattended.bat',
}
# NOT ported yet (kept as the F151 originals; see docs/v1.6.0/WS_KIT_NOTES.md 3.6): selftest_f151.py and
# tools/selftest_bind_f151.py (their negative controls are written against the F151 offline / perf-deferral / X151 design)
# and tools/bind_f151.py (its groups / recovery / acceptance / ata / perf subcommands generate the F151 contract files);
# the F160 binding is made with tools/fq160 (roster_freeze.py, bind steps listed in the notes) until they are ported.
TOKENS = [
    ('f151_stages', 'f160_stages'), ('f151_offline', 'f160_offline'), ('perf_prepare_f151', 'perf_round_f160'),
    ('collect_groups_f151', 'collect_groups_f160'), ('selftest_bind_f151', 'selftest_bind_f160'), ('bind_f151', 'bind_f160'),
    ('selftest_f151', 'selftest_f160'), ('import f151', 'import f160'), ('f151.', 'f160.'), ('BINDING_F151', 'BINDING_F160'),
    ('_f151.json', '_f160.json'), ("'1.0.0-F151.0'", "'1.0.0-F160.0'"), ("LABEL='SX_F151'", "LABEL='SX_F160'"),
    ('SX_F151_', 'SX_F160_'), ('Run_Offline_F151', 'Run_Offline_F160'), ('Run_Performance_F151', 'Run_Performance_F160'),
    ('Run_Selftest_F151', 'Run_Selftest_F160'),
]
F160_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F160.0 (StatExplore v1.6.0): predeclared F160 rules from f160_rules.py override the F151 definitions above
# (stage rules incl. the v160_* stages, the SX-ACC-1.6.0-1 acceptance rule with the OWN-160-14 fixture substitution,
# the non-deferred perf / offline rounds). f160_rules is stdlib only and ships in the same folder.
# ======================================================================================================================
import f160_rules as _R

PREDECESSOR = '1.0.0-F151.0'
WS160 = _R.WS160
V160_STAGES = list(_R.V160_STAGES)
SOURCE_STAGES = list(_R.SOURCE_STAGES)
PERF_CONTRACT = 'contracts/perf_f160.json'
INHERITED_CONTRACT_FILE = 'contracts/acceptance_f151.json'     # the SEALED SX-ACC-1.5.1-1 contract of the v1.5.1 binding
NEW_CASES = list(_R.NEW_CASES)
NEW_CASE_IDS = {k: list(v) for k, v in _R.NEW_CASE_IDS.items()}


def _rule(fn, *a):
    try:
        return fn(*a)
    except _R.Refused as e:
        refuse(e.reason if e.reason in REASONS else 'CONTRACT_MISMATCH', e.detail)


def suite_stage(rel: str):
    return _R.suite_stage(rel)


def suite_groups(files) -> dict:
    return _rule(_R.suite_groups, files)


def check_suite_files(stage_files: dict) -> int:
    return _rule(_R.check_suite_files, stage_files)


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.6.0-1: the sealed SX-ACC-1.5.1-1 unchanged (+ the OWN-160-14 fixture substitution) + exactly the
    predeclared new cases (f160_rules.NEW_CASE_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)


def perf_deferred(binding=None) -> bool:
    """F160: performance is REQUIRED (OWN-160-03 / -12); a deferral disposition in an F160 binding is malformed."""
    b = B if binding is None else binding
    if ((b.get('perf') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F160: performance cannot be deferred (OWN-160-03 / OWN-160-12); a new owner decision is a new runner revision')
    return False


def offline_deferred(binding=None) -> bool:
    """F160: the offline round is REQUIRED (OWN-160-02); a deferral disposition in an F160 binding is malformed."""
    b = B if binding is None else binding
    if ((b.get('offline') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F160: the offline round cannot be deferred (OWN-160-02)')
    return False
'''
PATCHES = {
    # f160.py: the module docstring / version identity (the rules come from the appendix)
    'f160.py': [
        ('"""StatExplore v1.5.1 Final Qualification runner 1.0.0-F151.0:', '"""StatExplore v1.6.0 Final Qualification runner 1.0.0-F160.0 (port of 1.0.0-F151.0, tools/fq160/port_f160.py):', 1),
        ("VERSION = '1.0.0-F160.0'\nPREDECESSOR = '1.0.0-F150.2'", "VERSION = '1.0.0-F160.0'\nPREDECESSOR = '1.0.0-F151.0'", 1),
        # F160: performance is REQUIRED (not deferred) and is bound only before the PERF round (owner-attended, after Q1 / Q2
        # may have run on the same bytes, protocol 11 "may be distinct runs"): the perf contract file may stay a placeholder
        # for every other round; the PERF round requires it bound and sealed.
        ("    holes = [p for s in sections for p in unbound_paths(b[s], s)]",
         "    late = () if round_or_sections == 'PERF' else (PERF_CONTRACT,)   # F160: perf binds only before the PERF round\n"
         "    holes = [p for s in sections for p in unbound_paths(b[s], s) if not (s == 'contract_files' and p[len('contract_files.'):] in late)]", 1),
        ("    for name, h in b['contract_files'].items():\n        f = root / name",
         "    for name, h in b['contract_files'].items():\n        if name in late and is_unbound(h):\n            continue\n        f = root / name", 1),
    ],
    'f160_stages.py': [
        ("SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES", "V160_STAGES = f160.V160_STAGES                 # F160 new: v160_<ws> (f160_rules.WS160) + v160_other\n"
                                                         "SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES", 1),
        ("Q1_NEW = F150_Q1_NEW + V151_STAGES\nQ2_NEW = F150_Q2_NEW + ['v151_mcar', 'v151_routes']",
         "Q1_NEW = F150_Q1_NEW + V151_STAGES + V160_STAGES + ['identity_g0', 'route_registry_crosswalk', 'pf018']\n"
         "Q2_NEW = F150_Q2_NEW + ['v151_mcar', 'v151_routes', 'pf018', 'v160_rel', 'v160_agree', 'v160_efa', 'v160_mixed', 'v160_long',\n"
         "                        'v160_power', 'v160_med', 'v160_mi', 'v160_amd', 'q2_v160_adversarial', 'q2_v160_independent_seeds']\n"
         "Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds')   # predeclared file selections (contracts/source_suites_f160.json)", 1),
        # an empty predeclared stage (v160_other: every v1.6.0 test file is in a named workstream stage) collects nothing;
        # without this guard pytest got no file argument and collected the whole tree (ROSTER_EXTRA_ROW, found at the freeze)
        ("    spec = suite_spec(name); src = c['source']\n",
         "    spec = suite_spec(name); src = c['source']\n"
         "    if not spec['files'] and not spec['synthetic_canonical']:\n"
         "        r.dump(d / 'planned.json', spec)\n"
         "        return {'status': PASS, 'counts': {}, 'total': 0, 'scope': f'empty predeclared stage {name}: no test file is "
         "assigned to it by the frozen stage rule, nothing to run (not a test result)'}\n", 1),
        ("    if name in SOURCE_SUITE_STAGES:\n        return v150_suite(name, c, d)",
         "    if name in SOURCE_SUITE_STAGES or name in Q2_SUITES:\n        return v150_suite(name, c, d)\n"
         "    if name == 'identity_g0':\n        return identity_g0(c, d)\n"
         "    if name == 'route_registry_crosswalk':\n        return route_registry_crosswalk(c, d)\n"
         "    if name == 'pf018':\n        return pf018(c, d)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.5.1 final-candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.6.0 final-candidate Windows session; no acceptance verdict'", 1),
    ],
}
STAGES_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F160.0 new stages (predeclared in contracts/stage_inventory_f160.json)
# ======================================================================================================================
def identity_g0(c, d):
    """G0: the extracted candidate is exactly the bound one: StatExplore.exe and every bound runtime file, _build.json
    (version, candidate null, clean, build commit), the predeclared source pins (worker.R, historical lock)."""
    import json as _json
    app = c['exe'].parent
    seen = f160.verify_runtime(app, f160.B['runtime'])
    bj = _json.loads((app / '_internal/statexplore/_build.json').read_text(encoding='utf-8'))
    cand = f160.B['candidate']
    checks = {'version': bj.get('version') == cand['version'], 'candidate_label_null': bj.get('candidate') is None,
              'clean': bj.get('clean') is True, 'commit': str(bj.get('commit', ''))[:12] == cand['build_commit'][:12]}
    for rel, h in cand['source_pins'].items():
        checks['source_pin:' + rel] = r.sha(c['source'] / rel) == h
    r.dump(d / 'identity.json', {'runtime': seen, 'build_json': bj, 'checks': checks})
    ok = all(checks.values())
    return {'status': PASS if ok else 'FAIL', 'scope': 'G0 identity of the bound candidate (runtime files, _build.json, source pins)',
            'checks': checks}


def route_registry_crosswalk(c, d):
    """G1 / 11 Regression: every production route of docs/v1.6.0/binding/ROUTE_ROSTER.csv has a disposition and an
    evidence reference in the candidate source (a test, PF campaign or refusal id that names it), and every inherited
    registry row of INHERITED_CROSSWALK.csv has a v1.6 disposition. Missing evidence is REVIEW_REQUIRED (listed), never PASS."""
    import csv as _csv
    src = c['source']
    roster = list(_csv.DictReader((src / 'docs/v1.6.0/binding/ROUTE_ROSTER.csv').open(encoding='utf-8')))
    cross = list(_csv.DictReader((src / 'docs/v1.6.0/binding/INHERITED_CROSSWALK.csv').open(encoding='utf-8')))
    text = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in sorted((src / 'tests').rglob('test_*.py')))
    no_disp = [x['route_id'] for x in roster if not (x.get('planned_disposition') or '').strip()]
    no_evid = [x['route_id'] for x in roster if x['route_id'] not in text and not (x.get('pf_campaign') or '').strip()
               and not ((x.get('refusal_or_flag_id') or '').strip() and x['refusal_or_flag_id'] in text)]
    no_v16 = [x['inherited_id'] for x in cross if not (x.get('v16_disposition') or '').strip()]
    r.dump(d / 'crosswalk.json', {'routes': len(roster), 'inherited_rows': len(cross), 'routes_without_disposition': no_disp,
                                  'routes_without_evidence_reference': no_evid, 'inherited_without_v16_disposition': no_v16})
    status = PASS if not (no_disp or no_evid or no_v16) else REVIEW
    return {'status': status, 'scope': f'{len(roster)} production routes / {len(cross)} inherited registry rows mapped to evidence',
            'routes_without_disposition': len(no_disp), 'routes_without_evidence_reference': len(no_evid),
            'inherited_without_v16_disposition': len(no_v16)}


def pf018(c, d):
    """PF v0.18.0 (PF105-PF130): the private archive's complete manifest and its public-1 derivative, when bound.
    Until the archive exists and is bound (inputs.pf018), the stage is BLOCKED with that reason (never PASS)."""
    pin = (f160.B['inputs'].get('pf018') or {}).get('sha256')
    if pin is None or f160.is_unbound(pin):
        return {'status': 'BLOCKED', 'scope': 'PF v0.18.0', 'reason': 'PF v0.18.0 archive not bound (inputs.pf018)'}
    arc = c['found'].get('pf018')          # the discovered input archive (the context has no 'inputs'; found at the freeze)
    if arc is None:
        return {'status': 'BLOCKED', 'scope': 'PF v0.18.0', 'reason': 'PF v0.18.0 archive not found in the inputs folder'}
    f160.verify_archive(arc, pin, 'PF v0.18.0')
    return {'status': REVIEW, 'scope': 'PF v0.18.0 archive identity verified; comparator re-execution per campaign is reviewed with the PF acceptance addendum'}
'''


U = '@@UNBOUND'


def make_binding(f151: dict, ata: dict) -> dict:
    """BINDING_F160.json in the F151 layout (every inherited stage reads it unchanged): candidate-specific values become
    placeholders, the v1.6.0 values are predeclared (f160_rules), PF v0.17.0 stays bound (same archive), the sealed
    v1.5.1 values are kept read-only as v151_reference. `ata` = {'cases': [...], 'gui_cases': [...]} from the adapter."""
    import copy
    import f160_rules as R
    b = copy.deepcopy(f151)
    ref151 = {'note': 'the sealed F151 values of the v1.5.1 build 2d8f5fd (read only; history)', 'build_commit': f151['candidate']['build_commit'],
              'runtime': dict(f151['runtime']), 'runtime_inventory': dict(f151['runtime_inventory']),
              'ata': {k: f151['ata'][k] for k in ('adapter', 'contract', 'runtime_rule', 'anchors', 'configured_testcases')}}
    b.pop('v150_reference', None)
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v151_reference=ref151,
             revision_note='1.0.0-F160.0 (2026-12-15): versioned successor of 1.0.0-F151.0 for the v1.6.0 feature candidate '
                           '(tools/fq160/port_f160.py); every inherited stage, roster, assertion, tolerance and negative control '
                           'kept; v160_* source stages, identity_g0, route_registry_crosswalk, pf018 and the Q2 v1.6 stages added; '
                           'performance and offline REQUIRED (OWN-160-02 / -03 / -12).',
             placeholder_rule='Every value that starts with @@UNBOUND is a placeholder. f160.require_bound() refuses every real '
                              'stage while a value it depends on is unbound.')
    c = b['candidate']
    c.update(version=R.CANDIDATE_VERSION, candidate_label_in_build_json=None, source_root=R.SOURCE_ROOT,
             build_commit=U + ': provenance', src_digest=U + ': provenance', src_digest_files=U + ': provenance',
             ancestry_checked=U + ': provenance', baseline_build_commit=f151['candidate']['build_commit'],
             additional_ancestors=[f151['candidate']['baseline_build_commit']] + list(f151['candidate']['additional_ancestors']),
             baseline_note='v1.5.1 build commit (sealed F151 binding, released v1.5.1); v1.5.0 241076d and v1.4.0 fa919a9 must also be ancestors')
    for k, n in (('source', R.ARCHIVES['source']), ('portable', R.ARCHIVES['portable']), ('acceptance_fixtures', R.ARCHIVES['kit']), ('ata', R.ARCHIVES['ata'])):
        b['inputs'][k] = {'name': n, 'sha256': U + ': hashes'}
    b['inputs']['pf018'] = {'name': R.ARCHIVES['pf018'], 'sha256': U + ': pf018 (PF v0.18.0; the pf018 stage is BLOCKED while unbound)'}
    for k in list(b['runtime']):
        if k != '_internal/statexplore/r/worker.R':
            b['runtime'][k] = U + ': hashes'
    b['runtime_inventory'] = {'rule': R.ATA_REFERENCE['runtime_rule'], 'files': U + ': inventory', 'packages': R.ATA_REFERENCE['packages'],
                              'sha256': U + ': inventory', 'portable_files': U + ': hashes', 'python': '3.11.1'}
    K = b['acceptance_kit']
    for k in ('x151_checks',):
        K.pop(k, None)
    K.update(contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file='contracts/acceptance_f151.json',
             inherited_contract_sha256=f151['contract_files']['contracts/acceptance_f151.json'],
             inherited_contract_note='the BOUND contracts/acceptance_f151.json of the sealed F151 binding of the v1.5.1 build 2d8f5fd',
             inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
             new_case_checks={k: len(v) for k, v in R.NEW_CASE_IDS.items()},
             expected_checks=R.INHERITED_CHECKS + sum(len(v) for v in R.NEW_CASE_IDS.values()),
             checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.6.0-Acceptance-Kit',
             fixture_substitution={k: list(v) for k, v in R.FIXTURE_SUBSTITUTION.items()})
    A = b['ata']
    A.update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
             runtime_rule=R.ATA_REFERENCE['runtime_rule'], cases=list(ata['cases']), refusal_cases=list(R.ATA_REFERENCE['refusal_cases']),
             gui_cases=list(ata['gui_cases']), anchors=R.ATA_REFERENCE['anchors'], runtime_files_verified=U + ': ata',
             configured_env_bat_sha256=U + ': ata', configured_testcases=U + ': ata', configured_subtests=U + ': ata')
    S = b['source_suites']
    for k in list(S):
        if k.endswith('_sha256') or k in ('total_nodes', 'developer_declared_skips', 'developer_declared_skips_of_record'):
            S.pop(k)
    S.update({'b3_source_groups_f160_sha256': U + ': seal', 'source_suites_f160_sha256': U + ': seal', 'q2_recovery_f160_sha256': U + ': seal',
              'total_nodes': U + ': groups', 'developer_declared_skips': U + ': groups', 'developer_declared_skips_of_record': U + ': groups',
              'file_rules': 'f160_rules.suite_stage / suite_groups: v150_* / v151_* unchanged; test_v160_<ws> -> v160_<ws> '
                            '(' + ' '.join(R.WS160) + ', else v160_other); the rest round-robin into suite_g1..8'})
    S['of_record_note'] = U + ': groups (the suite of record of the v1.6.0 build; tools/fq160/mk_suite_of_record.py + check_junit.py)'
    b['contract_files'] = {'contracts/acceptance_f151.json': f151['contract_files']['contracts/acceptance_f151.json'],
                           **{f'contracts/{n}_f160.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'] = {'harness': 'SX-BENCH-FROZEN 1.1.0', 'harness_file': 'tools/sx_bench_frozen.py', 'harness_sha256': U + ': perf',
                 'session_sha256': U + ': perf', 'artifacts': U + ': perf', 'seed': 20261214, 'warmup': 2, 'reps': 20,
                 'thresholds': f151['perf'].get('thresholds'), 'new_workload_driver': 'tools/perf_newwl_v160.py',
                 'new_workload_driver_sha256': U + ': perf', 'new_workload_calibration_sha256': U + ': perf',
                 'new_workload_budgets_calibrated': U + ': perf', 'disposition_note': R.DISPOSITIONS['perf']['basis']}
    b['offline'] = {'method': 'OWN-160-02: temporary Windows Firewall outbound-block rules for every bundled executable (disk inventory), '
                              'one elevation, three-step positive control, ActiveStore record, rules removed in finally (f160_offline.py)',
                    'contract': 'contracts/offline_f160.json', 'contract_sha256': U + ': offline', 'programs': U + ': offline',
                    'disposition_note': R.DISPOSITIONS['offline']['basis']}
    return b


def transform(name: str, text: str) -> str:
    for a, b in TOKENS:
        text = text.replace(a, b)
    out_name = FILES[name]
    for a, b, n in PATCHES.get(out_name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f160: patch anchor in {out_name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
        text = text.replace(a, b)
    if out_name == 'f160.py':
        text += F160_APPENDIX
    if out_name == 'f160_stages.py':
        text += STAGES_APPENDIX
    return text


def port(f151_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in FILES.items():
        p = f151_root / src
        if not p.is_file():
            raise SystemExit(f'port_f160: {src} missing in the F151 runner')
        raw = p.read_bytes()
        crlf = b'\r\n' in raw
        text = raw.decode('utf-8').replace('\r\n', '\n')
        new = transform(src, text)
        (dest / dst).parent.mkdir(parents=True, exist_ok=True)
        (dest / dst).write_bytes((new.replace('\n', '\r\n') if crlf else new).encode('utf-8'))
        done.append(dst)
    return done


def diff(f151_root: Path) -> str:
    out = []
    for src, dst in FILES.items():
        a = (f151_root / src).read_text(encoding='utf-8').replace('\r\n', '\n').splitlines(keepends=True)
        b = transform(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'F151/' + src, 'F160/' + dst)
    return ''.join(out)


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--diff':
        Path(sys.argv[3]).write_text(diff(Path(sys.argv[2])), encoding='utf-8')
    else:
        print(__doc__)
