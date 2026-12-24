"""Version port of the qualification runner 1.0.0-F163.0 -> 1.0.0-F170.0 (StatExplore v1.7.0 CFA/SEM candidate).

Same method as port_f163.py (F162 -> F163), applied once more on top of it, deterministically and reviewably:
  1. TOKENS: mechanical renames (module / binding / contract / manifest file names, runner version, run label, offline
     rule prefix);
  2. PATCHES: exact-match replacements, each must match EXACTLY the declared number of times (else the port refuses), for
     the v1.7.0 semantics (v164_* / v170_* stages, q2_v164_aud163 / q2_v170_oracle, the sealed SX-ACC-1.6.3-1 contract as
     the inherited one, both R addition libraries in the suite of record) and for the WIRING of the v1.6.4 runner
     corrections into the runner modules:
       * FREEZE163-02: combined.py's root preflight is f170.root_problem(ROOT, <planned stages>) (per-stage measured depth,
         f170_rules.STAGE_DEPTH over tools/fq170/f170_root.py) instead of the single 20-character rule;
       * FREEZE163-03: runner.command delegates to f170_proc.run_tree (Job-Object stage tree, verified cleanup, operator
         stop file STOP_F170); the stage loop is f170.stage_loop (begin_attempt / finish_attempt: every attempt kept
         append-only and sealed; StageInterrupted / KeyboardInterrupt recorded with the process record); the round's
         evidence ZIP is written by f170_proc.seal_evidence after verify_attempts (no hash-then-zip window).
  3. APPENDIX: F170 sections appended to f170.py (later definitions override earlier ones in the module namespace).

Two kinds of files (as F163):
  * TOOL_FILES: the developer-side F163 tools of tools/fq163 (themselves generated from tools/fq162 by port_f163.py). Their
    F170 counterparts are COMMITTED in tools/fq170 and must equal transform_tool(<fq163 file>) byte for byte
    (tests/test_v170_kit_fq170.py). The F163 "GENERATED" header line is replaced by the F170 one.
  * RUNNER_FILES: the runner modules port_f163.py produced in the assembled F163 runner; mk_runner_f170.py ports them in
    the assembled folder.
Files reused byte-identical (no port): f163_rules.py (re-exported by f170_rules.py) and every older rules module,
f170_root.py / f170_proc.py (the v1.6.4 successor modules, copied unchanged), every inherited F151..F163 file.

    python port_f170.py --check            every committed TOOL_FILES copy equals the port of its fq163 source (exit 0 / 1)
    python port_f170.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f170.py --diff <F163 runner folder> <out.diff>   unified diff F163 -> F170 of the RUNNER_FILES (+ tools)
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ163 = HERE.parent / 'fq163' if (HERE.parent / 'fq163' / 'bind_f163.py').is_file() else HERE   # repository tools/ or a runner folder

TOOL_FILES = {   # tools/fq163 file -> tools/fq170 file (committed, generated)
    'bind_f163.py': 'bind_f170.py', 'roster_freeze_f163.py': 'roster_freeze_f170.py',
    'mk_suite_of_record_f163.py': 'mk_suite_of_record_f170.py', 'check_junit_f163.py': 'check_junit_f170.py',
    'mk_declared_skips_f163.py': 'mk_declared_skips_f170.py', 'f163_offline.py': 'f170_offline.py',
    'offline/SX163_Offline_Firewall.ps1': 'offline/SX170_Offline_Firewall.ps1', 'perf_round_f163.py': 'perf_round_f170.py',
    'Run_Offline_F163.cmd': 'Run_Offline_F170.cmd', 'Run_Performance_F163.bat': 'Run_Performance_F170.bat',
}
RUNNER_FILES = {   # assembled F163 runner file -> F170 file
    'f163.py': 'f170.py', 'f163_stages.py': 'f170_stages.py', 'runner.py': 'runner.py', 'combined.py': 'combined.py',
    'q2_extra.py': 'q2_extra.py', 'b3_extra.py': 'b3_extra.py', 'tools/collect_groups_f163.py': 'tools/collect_groups_f170.py',
    'Run_Combined_Qualification.bat': 'Run_Combined_Qualification.bat', 'Run_Unattended.bat': 'Run_Unattended.bat',
}
TOKENS = [
    ('f163_rules', 'f170_rules'), ('f163_stages', 'f170_stages'), ('f163_offline', 'f170_offline'),
    ('_f163_sha256', '_f170_sha256'), ('perf_round_f163', 'perf_round_f170'), ('collect_groups_f163', 'collect_groups_f170'), ('bind_f163', 'bind_f170'),
    ('import f163', 'import f170'), ('f163.', 'f170.'), ('BINDING_F163', 'BINDING_F170'), ('_f163.json', '_f170.json'),
    ("'1.0.0-F163.0'", "'1.0.0-F170.0'"), ("LABEL='SX_F163'", "LABEL='SX_F170'"), ('SX_F163_', 'SX_F170_'),
    ('Run_Offline_F163', 'Run_Offline_F170'), ('Run_Performance_F163', 'Run_Performance_F170'),
    ('SX163-OFFLINE-', 'SX170-OFFLINE-'), ('SX163_Offline_Firewall', 'SX170_Offline_Firewall'),
    ('SX163 offline qualification', 'SX170 offline qualification'),
    ('StatExplore v1.6.3 offline qualification', 'StatExplore v1.7.0 offline qualification'),
]
TOOL_TOKENS = [   # identity text of the developer tools (docstrings / launcher headers)
    ('StatExplore v1.6.3 qualification runner FQ163 1.0.0-F163.0', 'StatExplore v1.7.0 qualification runner FQ170 1.0.0-F170.0'),
    ('runner 1.0.0-F163.0', 'runner 1.0.0-F170.0'), ('frozen v1.6.3 candidate', 'frozen v1.7.0 candidate'),
    ('pinned v1.6.3 candidate', 'pinned v1.7.0 candidate'),
    ('StatExplore v1.6.3 qualification runner FQ163', 'StatExplore v1.7.0 qualification runner FQ170'),
    ('$StageVersion = "1.0.0-F163.0"', '$StageVersion = "1.0.0-F170.0"'),
    ('the SX163 prefix', 'the SX170 prefix'), ('other SX163 rules', 'other SX170 rules'), ('an SX163 rule', 'an SX170 rule'),
    ('no other SX163 rule', 'no other SX170 rule'), ('RUNNER_SHA256SUMS_F163', 'RUNNER_SHA256SUMS_F170'),
] + TOKENS + [
    ('roster_freeze_f163', 'roster_freeze_f170'), ('mk_suite_of_record_f163', 'mk_suite_of_record_f170'),
    ('mk_declared_skips_f163', 'mk_declared_skips_f170'), ('check_junit_f163', 'check_junit_f170'), ('mk_runner_f163', 'mk_runner_f170'),
]

_LOOP_F163 = (
    "  for name in selected:\n"
    "   prior=s['stages'].get(name,{}); status=prior.get('status');\n"
    "   if status and not (a.retry_blocked and status in ('BLOCKED_OR_INTERRUPTED','NOT_RUN')):continue\n"
    "   require(not r.live_stat_processes(),'Unexpected live R/StatExplore process; close it before resuming')\n"
    "   d=e/name;d.mkdir(exist_ok=True)\n"
    "   if any(d.iterdir()):d=d/('retry_'+uuid.uuid4().hex[:8]);d.mkdir()\n"
    "   s['stages'][name]={'status':'BLOCKED_OR_INTERRUPTED','evidence':str(d.relative_to(e)),'note':'started; not yet completed'};save()\n"
    "   try:\n"
    "    if name in ('matched_power','ata_adverse','ata_timeout','q2_recovery','portable_relocated'):res=q2.run(name,c,d,s,e,paths)\n"
    "    elif name in ('a6_boundaries','a6_numerical'):res=a6_source(name,c,d)\n"
    "    elif name.startswith('suite_g'):res=b3.suite(name,c,d)\n"
    "    elif name=='d14_oracle_diagnostic':res=b3.d14_diagnostic(c,d)\n"
    "    elif name=='aud23_03':res=b3.aud23(c,d)\n"
    "    elif name=='b3_independent_stats':res=b3.independent_stats(c,d)\n"
    "    elif name=='b1_methods':res=b1_methods(c,d)\n"
    "    elif name in ('native_prediction','typed_history'):res=a6_regression(name,c,d)\n"
    "    elif name=='ata':res=ata(c,d)\n"
    "    elif name.startswith('path_'):res=paths(name,c,d)\n"
    "    elif name in v15.NEW_STAGES:res=v15.run(name,c,d,s,e)\n"
    "    else:res=r.run_stage(name,c,d)\n"
    "   except Exception as x:res={'status':'BLOCKED_OR_INTERRUPTED','error':str(x),'trace':traceback.format_exc()}\n"
    "   s['stages'][name]=dict(res,evidence=str(d.relative_to(e)));r.dump(d/'stage.json',s['stages'][name]);save();print(name,res['status'],flush=True)\n")
_LOOP_F170 = (
    "  def dispatch(name,d):  # F170: the inherited stage dispatch, unchanged; the loop around it is f170.stage_loop\n"
    "   if name in ('matched_power','ata_adverse','ata_timeout','q2_recovery','portable_relocated'):return q2.run(name,c,d,s,e,paths)\n"
    "   elif name in ('a6_boundaries','a6_numerical'):return a6_source(name,c,d)\n"
    "   elif name.startswith('suite_g'):return b3.suite(name,c,d)\n"
    "   elif name=='d14_oracle_diagnostic':return b3.d14_diagnostic(c,d)\n"
    "   elif name=='aud23_03':return b3.aud23(c,d)\n"
    "   elif name=='b3_independent_stats':return b3.independent_stats(c,d)\n"
    "   elif name=='b1_methods':return b1_methods(c,d)\n"
    "   elif name in ('native_prediction','typed_history'):return a6_regression(name,c,d)\n"
    "   elif name=='ata':return ata(c,d)\n"
    "   elif name.startswith('path_'):return paths(name,c,d)\n"
    "   elif name in v15.NEW_STAGES:return v15.run(name,c,d,s,e)\n"
    "   else:return r.run_stage(name,c,d)\n"
    "  f170.stage_loop(selected,s,e,save,dispatch,a.retry_blocked,r.live_stat_processes)  # FREEZE163-03: attempts kept + sealed\n")

PATCHES = {   # F170 file -> [(old, new, count)], applied after the tokens
    # ---------------------------------------------------------------------------------------------- developer tools
    'bind_f170.py': [
        ("'the inherited sealed SX-ACC-1.6.2-1 contract file changed'", "'the inherited sealed SX-ACC-1.6.3-1 contract file changed'", 1),
        ("is not an F163 binding'", "is not an F170 binding'", 1),
        ("    need(RT.RULE_CURRENT == b['runtime_inventory']['rule'] and RT.INVENTORY_BOUND_160 is True,\n"
         "         f'the candidate adapter rule {RT.RULE_CURRENT} / bound {RT.INVENTORY_BOUND_160} is not the bound 1.6.0 rule')",
         "    tag = b['runtime_inventory']['rule'].rsplit('_', 1)[-1].replace('.', '')     # F170: CANDIDATE_INVENTORY_1.7.0 -> 170\n"
         "    need(RT.RULE_CURRENT == b['runtime_inventory']['rule'] and getattr(RT, 'INVENTORY_BOUND_' + tag, None) is True,\n"
         "         f'the candidate adapter rule {RT.RULE_CURRENT} / bound {getattr(RT, \"INVENTORY_BOUND_\" + tag, None)} is not the bound '\n"
         "         f'{b[\"runtime_inventory\"][\"rule\"]} rule')", 1),
        ("int(rec.get('testcases', 0)) >= R.ATA_REFERENCE['inherited_configured_inventory']",
         "int(rec.get('testcases', 0)) >= R.ATA_REFERENCE['configured_inventory_min']", 1),   # F170: 471 + the 21 successor tests
        ("put(b, 'runtime_inventory.sha256', RT.INVENTORY_PIN_160)", "put(b, 'runtime_inventory.sha256', getattr(RT, 'INVENTORY_PIN_' + tag))", 1),
        ("Q2_SUITES = R.Q2_SUITES   # F161: + q2_v161_aud160; F162: + q2_v162_aud161; F163: + q2_v163_aud162 (f170_rules.Q2_SUITES / Q2_SUITE_STAGES)",
         "Q2_SUITES = R.Q2_SUITES   # F161: + q2_v161_aud160; F162: + q2_v162_aud161; F163: + q2_v163_aud162; F170: + q2_v164_aud163, q2_v170_oracle (f170_rules.Q2_SUITES / Q2_SUITE_STAGES)", 1),
    ],
    'roster_freeze_f170.py': [
        ("    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith(('v160_', 'v161_', 'v162_', 'v163_'))\n"
         "                       and s[5:] not in R.PENDING_WS160 + R.PENDING_WS161 + R.PENDING_WS162 + R.PENDING_WS163\n"
         "                       and s not in ('v160_other', 'v161_other', 'v162_other', 'v163_other')]",
         "    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith(('v160_', 'v161_', 'v162_', 'v163_', 'v164_', 'v170_'))\n"
         "                       and s[5:] not in R.PENDING_WS160 + R.PENDING_WS161 + R.PENDING_WS162 + R.PENDING_WS163 + R.PENDING_WS170\n"
         "                       and s not in ('v160_other', 'v161_other', 'v162_other', 'v163_other', 'v164_other', 'v170_other')]", 1),
    ],
    'mk_suite_of_record_f170.py': [
        ("'rem StatExplore v1.6.3 suite of record (runner 1.0.0-F170.0)", "'rem StatExplore v1.7.0 suite of record (runner 1.0.0-F170.0)", 1),
        ("'the roster is not a clean frozen F163 roster'", "'the roster is not a clean frozen F170 roster'", 1),
        ("    if extra:\n        out.append(f'set \"STATEXPLORE_R_LIB_EXTRA={extra}\"')",
         "    # F170 (LATER.md INFRA): STATEXPLORE_R_LIB_EXTRA is a path-separator list that REPLACES both addition libraries;\n"
         "    # exactly the v1.6.0 and the v1.7.0 additions are required (one library would drop lavaan / GLMMadaptive)\n"
         "    out.append(f'set \"STATEXPLORE_R_LIB_EXTRA={R.r_lib_extra(extra)}\"')", 1),
        ("    a.add_argument('--extra-lib', type=Path, help='the approved-additions R library (r/library_v160 target; GLMMadaptive only)')",
         "    a.add_argument('--extra-lib', type=Path, action='append', help='an approved-additions R library; F170: give it TWICE, '\n"
         "                   'the v1.6.0 additions (r/library_v160 target) then the v1.7.0 additions (r/library_v170 target)')", 1),
    ],
    # ---------------------------------------------------------------------------------------------- runner modules
    'f170.py': [
        ('"""StatExplore v1.6.3 Final Qualification runner 1.0.0-F163.0 (port of 1.0.0-F162.0 by tools/fq163/port_f170.py; '
         '1.0.0-F162.0 is the port of 1.0.0-F161.0 by tools/fq162/port_f162.py, 1.0.0-F161.0 the port of 1.0.0-F160.0 by '
         'tools/fq161/port_f161.py, itself the port of 1.0.0-F151.0 by tools/fq160/port_f160.py):',
         '"""StatExplore v1.7.0 Final Qualification runner 1.0.0-F170.0 (port of 1.0.0-F163.0 by tools/fq170/port_f170.py; '
         '1.0.0-F163.0 is the port of 1.0.0-F162.0 by tools/fq163/port_f163.py, 1.0.0-F162.0 the port of 1.0.0-F161.0 by '
         'tools/fq162/port_f162.py, 1.0.0-F161.0 the port of 1.0.0-F160.0 by tools/fq161/port_f161.py, itself the port of '
         '1.0.0-F151.0 by tools/fq160/port_f160.py):', 1),
    ],
    'f170_stages.py': [
        ("SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES + V163_STAGES",
         "V164_STAGES = f170.V164_STAGES                 # F170 new: v164_<ws> (f170_rules.WS164) + v164_other\n"
         "V170_STAGES = f170.V170_STAGES                 # F170 new: v170_<ws> (f170_rules.WS170) + v170_other\n"
         "SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES + V163_STAGES + V164_STAGES + V170_STAGES", 1),
        ("Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds', 'q2_v161_aud160', 'q2_v162_aud161', 'q2_v163_aud162')",
         "Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds', 'q2_v161_aud160', 'q2_v162_aud161', 'q2_v163_aud162', "
         "'q2_v164_aud163', 'q2_v170_oracle')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = Q1_NEW + list(f170._R.Q1_NEW_F170)     # F170: v164_*, v170_*\n"
         "Q2_NEW = Q2_NEW + list(f170._R.Q2_NEW_F170)     # F170: q2_v164_aud163, q2_v170_oracle\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
    ],
    'runner.py': [
        ('def command(args,log,cwd,env,timeout):\n """Track only owned descendants. No global image-name kill. Report containment gaps."""\n',
         'def command(args,log,cwd,env,timeout):\n'
         ' """F170 (FREEZE163-03): every stage process tree runs in its own Windows Job Object (f170_proc.run_tree: root started\n'
         ' suspended, KILL_ON_JOB_CLOSE, verified cleanup of that tree only; the operator stop file STOP_F170 interrupts the\n'
         ' stage). The inherited sampled-psutil body is kept below as _command_f151 (history; never called)."""\n'
         ' import f170_proc\n'
         ' return f170_proc.run_tree(args,log,cwd,env,timeout,stop=f170.operator_stop)\n'
         '\n'
         'def _command_f151(args,log,cwd,env,timeout):\n'
         ' """Track only owned descendants. No global image-name kill. Report containment gaps."""\n', 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.6.3 corrective-candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.7.0 CFA/SEM candidate Windows session; no acceptance verdict'", 1),
        ("require(f170.root_length_problem(ROOT) is None,str(f170.root_length_problem(ROOT)))",
         "require(f170.root_problem(ROOT,a.only or planned) is None,str(f170.root_problem(ROOT,a.only or planned)))", 1),
        (_LOOP_F163, _LOOP_F170, 1),
        ("r.package_evidence(e,z);print('Return privately:',z,flush=True)",
         "s['attempt_verification']=f170.verify_attempts(e,s['stages']);save();seal=f170.seal_round(e,z);"
         "print('Return privately:',z,seal['status'],flush=True)", 1),
    ],
}
GENERATED = ('GENERATED by tools/fq170/port_f170.py from tools/fq163/{src} (F163 -> F170 token port + patches; that file is '
             'itself generated by tools/fq163/port_f163.py from tools/fq162); do not edit')
F163_GENERATED = re.compile(r'^(#|rem) GENERATED by tools/fq163/port_f163\.py from tools/fq162/\S+ \(F162 -> F163 token port \+ patches; '
                            r'that file is itself generated by tools/fq162/port_f162\.py from tools/fq161\); do not edit\r?\n', re.M)

F170_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F170.0 (StatExplore v1.7.0 CFA/SEM candidate): predeclared F170 rules from f170_rules.py (which re-exports the
# unchanged f163_rules.py .. f160_rules.py) override the F163 definitions above: v164_* / v170_* stages, the
# SX-ACC-1.7.0-1 acceptance rule (the SEALED SX-ACC-1.6.3-1 contract unchanged + the new CFA/SEM case), the per-stage
# root rule (FREEZE163-02), the contained stage loop and sealed evidence (FREEZE163-03), perf / offline REQUIRED.
# ======================================================================================================================
import f170_proc as _P  # noqa: E402  (v1.6.4 successor module, copied unchanged into the runner folder)
import traceback as _tb  # noqa: E402

PREDECESSOR = '1.0.0-F163.0'
WS164 = _R.WS164
WS170 = _R.WS170
V164_STAGES = list(_R.V164_STAGES)
V170_STAGES = list(_R.V170_STAGES)
SOURCE_STAGES = list(_R.SOURCE_STAGES)
INHERITED_CONTRACT_FILE = _R.INHERITED_ACCEPTANCE_FILE     # the SEALED SX-ACC-1.6.3-1 contract of the v1.6.3 binding
NEW_CASES = list(_R.NEW_CASES)
NEW_CASE_IDS = {k: list(v) for k, v in _R.NEW_CASE_IDS.items()}
STAGE_DEPTH = dict(_R.STAGE_DEPTH)
STOP_FILE = 'STOP_F170'


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.7.0-1: the sealed SX-ACC-1.6.3-1 unchanged + exactly the new case(s) (f170_rules.NEW_CASE_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)


def root_problem(root, stages):
    """FREEZE163-02 successor: None when every planned stage's measured depth fits below `root` (f170_rules.STAGE_DEPTH;
    general limit 20 for every root), else the refusal text (BLOCKED before any stage)."""
    return _R.root_problem(root, list(stages))


def root_length_problem(root=None, stages=None):
    return _R.root_length_problem(ROOT if root is None else root, stages)


def operator_stop() -> bool:
    """FREEZE163-03: the operator interrupts the RUNNING stage by creating <runner root>\\STOP_F170 (the stage tree is
    killed and verified dead, the attempt sealed as adverse evidence, no further stage starts). Remove it to resume."""
    return (ROOT / STOP_FILE).exists()


def stage_loop(selected, s, e, save, dispatch, retry_blocked, live=lambda: []):
    """FREEZE163-03 successor of the inherited combined.py loop. A completed stage is never re-run; an earlier blocked /
    interrupted attempt (or one left 'started' by a dead runner) is kept append-only in prior_attempts and sealed
    (f170_proc.begin_attempt); each new attempt gets a fresh folder; a blocked or interrupted result is sealed as adverse
    evidence (finish_attempt). OPERATOR_STOP ends the loop; KeyboardInterrupt is recorded, then re-raised."""
    if operator_stop():
        refuse('BINDING_MALFORMED', f'{STOP_FILE} exists in the runner root: remove it to start or resume the round')
    for name in selected:
        prior = s['stages'].get(name, {})
        if prior.get('status') and not (retry_blocked and prior.get('status') in _P.RETRYABLE):
            continue
        if live():
            raise ValueError('Unexpected live R/StatExplore process; close it before resuming')
        d = _P.begin_attempt(s['stages'], name, e)
        if d is None:
            continue
        save()
        try:
            res = dispatch(name, d)
        except _P.StageInterrupted as x:
            res = {'status': 'BLOCKED_OR_INTERRUPTED', 'error': f'stage interrupted: {x.reason}', 'interrupted': x.reason,
                   'process': x.process}
        except KeyboardInterrupt as x:
            res = {'status': 'BLOCKED_OR_INTERRUPTED', 'error': 'stage interrupted: KEYBOARD_INTERRUPT',
                   'interrupted': 'KEYBOARD_INTERRUPT', 'process': getattr(x, 'sx_process', None)}
            _dump_stage(d, e, res)
            _P.finish_attempt(s['stages'], name, res, d, e); save()
            raise
        except Exception as x:
            res = {'status': 'BLOCKED_OR_INTERRUPTED', 'error': str(x), 'trace': _tb.format_exc()}
        _dump_stage(d, e, res)                                       # before the seal: part of the sealed attempt
        rec = _P.finish_attempt(s['stages'], name, res, d, e); save()
        print(name, rec['status'], flush=True)
        if res.get('interrupted') == 'OPERATOR_STOP':
            s['operator_stop'] = {'stage': name, 'note': f'{STOP_FILE} present: no further stage started'}; save()
            break


def _dump_stage(d, e, res):
    (Path(d) / 'stage.json').write_text(json.dumps(dict(res, evidence=Path(d).relative_to(e).as_posix()), indent=1, default=str),
                                        encoding='utf-8')


def verify_attempts(e, stages) -> list:
    return _P.verify_attempts(e, stages)


def seal_round(e, z) -> dict:
    """FREEZE163-03: the round's evidence ZIP (manifest and ZIP from the same bytes; <zip>.seal.json reports late writes)."""
    return _P.seal_evidence(e, z)


def perf_deferred(binding=None) -> bool:
    """F170: performance is REQUIRED and run by the owner; a deferral disposition in an F170 binding is malformed."""
    b = B if binding is None else binding
    if ((b.get('perf') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F170: performance cannot be deferred (REQUIRED, owner-run; G4 PENDING_OWNER until it exists)')
    return False


def offline_deferred(binding=None) -> bool:
    """F170: the offline round is REQUIRED and run by the owner."""
    b = B if binding is None else binding
    if ((b.get('offline') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F170: the offline round cannot be deferred (REQUIRED, owner-run)')
    return False
'''

U = '@@UNBOUND'
V162_BUILD = 'dc386fb082df73dd2606428cc3751da6a4de9b12'


def _apply(name: str, text: str, tokens) -> str:
    for a, b in tokens:
        text = text.replace(a, b)
    for a, b, n in PATCHES.get(name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f170: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
        text = text.replace(a, b)
    return text


def _header(src: str, dst: str, text: str) -> str:
    g = GENERATED.format(src=src)
    if dst.endswith('.py'):
        if text.startswith('"""'):
            end = text.index('"""', 3) + 3
            nl = text.index('\n', end) + 1
            return text[:nl] + f'# {g}\n' + text[nl:]
        return f'# {g}\n' + text
    if dst.endswith('.ps1'):
        return f'# {g}\n' + text
    first, _, rest = text.partition('\n')               # .cmd / .bat: after '@echo off'
    return f'{first}\nrem {g}\n{rest}'


def transform_tool(src: str, text: str) -> str:
    dst = TOOL_FILES[src]
    text, n = F163_GENERATED.subn('', text, count=1)
    if n != 1:
        raise SystemExit(f'port_f170: {src} is not a generated F163 tool (no port_f163 GENERATED line)')
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    if dst == 'f170.py':
        text += F170_APPENDIX
    return text


def _read(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    return raw.decode('utf-8').replace('\r\n', '\n'), b'\r\n' in raw


def _write(p: Path, text: str, crlf: bool) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))


def tool_outputs(fq163: Path = FQ163) -> dict:
    out = {}
    for src, dst in TOOL_FILES.items():
        text, crlf = _read(fq163 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f163_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f163_root / src
        if not p.is_file():
            raise SystemExit(f'port_f170: {src} missing in the assembled F163 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f163_root: Path) -> str:
    out = []
    for src, dst in RUNNER_FILES.items():
        a = _read(f163_root / src)[0].splitlines(keepends=True)
        b = transform_runner(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'F163/' + src, 'F170/' + dst)
    for src, dst in TOOL_FILES.items():
        a = _read(FQ163 / src)[0].splitlines(keepends=True)
        b = transform_tool(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'fq163/' + src, 'fq170/' + dst)
    return ''.join(out)


def make_binding(b163: dict) -> dict:
    """BINDING_F170.json from the UNBOUND F163 skeleton of the same assembly (port_f163.make_binding over the F162 skeleton
    ...): the layout every inherited stage reads is kept; the v1.7.0 values are predeclared (f170_rules); the sealed v1.6.3
    values are kept read-only as v163_reference (older references stay); the PF v0.19.1 pin and the BLOCKED PF130
    placeholder are kept unchanged; the pending cumulative PF v0.19.2 is recorded separately (never an input)."""
    import f170_rules as R
    b = copy.deepcopy(b163)
    if b.get('runner') != '1.0.0-F163.0' or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f170: the F163 binding is not the unbound F163 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v163_reference=copy.deepcopy(R.V163_REFERENCE),
             pf0192_pending=copy.deepcopy(R.PF0192_PENDING),
             revision_note='1.0.0-F170.0 (2026-12-24): versioned successor of 1.0.0-F163.0 for the v1.7.0 CFA/SEM candidate '
                           '(tools/fq170/port_f170.py); every inherited stage, roster, assertion, tolerance and negative control '
                           'kept; v164_* / v170_* source stages, q2_v164_aud163 and q2_v170_oracle added; acceptance '
                           'SX-ACC-1.7.0-1 = sealed SX-ACC-1.6.3-1 + the CFA/SEM case; ATA successor adapter / contract; '
                           'FREEZE163-02 per-stage root rule and FREEZE163-03 contained stage trees / sealed attempts wired; '
                           'PF v0.19.1 pin and PF130 placeholder unchanged, PF v0.19.2 pending separately; performance '
                           '(PERF170-REV-1) and offline REQUIRED, owner-run.',
             placeholder_rule='Every value that starts with @@UNBOUND is a placeholder. f170.require_bound() refuses every real '
                              'stage while a value it depends on is unbound. inputs.pf130_v162.sha256 = null is the declared PF130 '
                              're-bind PLACEHOLDER inherited from F162 / F163 (BLOCKED; not a round input). pf0192_pending is a '
                              'tracked PENDING item, never an input. RUNNER_SHA256SUMS_F170.txt is written by `bind_f170.py '
                              'manifest` after binding / sealing; RUNNER_SHA256SUMS_F170_ASSEMBLY.txt is the assembly manifest.')
    c = b['candidate']
    if b163['candidate']['baseline_build_commit'] != V162_BUILD or not all(
            c['source_pins'][k].startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f170: unexpected F163 skeleton (ancestry / source pins)')
    c['source_pins'].update(R.SOURCE_PINS_NEW)
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.6.3'],
             additional_ancestors=[V162_BUILD] + list(b163['candidate']['additional_ancestors']),
             baseline_note='v1.6.3 build commit 45b4b87 (sealed F163 binding, released v1.6.3); v1.6.2 dc386fb, v1.6.1 e23cff2, '
                           'v1.6.0 3b4309b, v1.5.1 2d8f5fd, v1.5.0 241076d and v1.4.0 fa919a9 must also be ancestors')
    for k, n in (('source', R.ARCHIVES['source']), ('portable', R.ARCHIVES['portable']), ('acceptance_fixtures', R.ARCHIVES['kit']), ('ata', R.ARCHIVES['ata'])):
        b['inputs'][k] = {'name': n, 'sha256': U + ': hashes'}
    K = b['acceptance_kit']
    K.update(contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
             inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
             inherited_contract_note='the SEALED contracts/acceptance_f163.json of the F163 binding of the v1.6.3 build 45b4b87 '
                                     '(listed with this SHA-256 in the committed v1.6.3 evidence manifest RUNNER_SHA256SUMS_F163.txt)',
             inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
             new_case_checks={k: len(v) for k, v in R.NEW_CASE_IDS.items()},
             expected_checks=R.INHERITED_CHECKS + sum(len(v) for v in R.NEW_CASE_IDS.values()),
             new_fixture_pins=dict(R.NEW_FIXTURE_PINS),
             checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.7.0-Acceptance-Kit',
             fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.6.3-1 pins (no new substitution)')
    A = b['ata']
    A.update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
             runtime_rule=R.ATA_REFERENCE['runtime_rule'],
             cases=list(A['cases']) + [x for x in R.ATA_NEW_CASES if x not in A['cases']],
             refusal_cases=list(A['refusal_cases']) + [x for x in R.ATA_NEW_REFUSAL_CASES if x not in A['refusal_cases']],
             runtime_files_verified=U + ': ata')
    RI = b['runtime_inventory']
    RI.update(rule=R.ATA_REFERENCE['runtime_rule'], packages=R.ATA_REFERENCE['packages'])
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f163_sha256')]:
        S[k.replace('_f163_', '_f170_')] = S.pop(k)
    S['file_rules'] = ('f170_rules.suite_stage / suite_groups: v150_* .. v163_* unchanged (+ tests/test_v161_pf0191.py -> '
                       'v161_pf019, FREEZE162-01); test_v164_<ws> -> v164_<ws> (' + ' '.join(R.WS164) + ', else v164_other); '
                       'test_v170_<ws> -> v170_<ws> (' + ' '.join(R.WS170) + ', else v170_other); the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.7.0 build; tools/fq170/mk_suite_of_record_f170.py with BOTH addition libraries + check_junit_f170.py)'
    keep = {k: v for k, v in b163['contract_files'].items()
            if k in ('contracts/acceptance_f151.json', 'contracts/acceptance_f160.json', 'contracts/acceptance_f161.json',
                     'contracts/acceptance_f162.json')}
    b['contract_files'] = {**keep, R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f170.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v170_rev1.json (PERF170-REV-1)')
    b['offline'].update(contract='contracts/offline_f170.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f163_offline.py', 'f170_offline.py'))
    b['host_path'] = {'rule': 'FREEZE163-02 successor: per planned stage, prefix(root) + STAGE_DEPTH[stage] <= 259; every root <= 20',
                      'stage_depth': dict(R.STAGE_DEPTH), 'q1_root_limit': R.root_limit(R.all_planned_stages())[0],
                      'target_root': R.TARGET_ROOT}
    return b


def check() -> list[str]:
    bad = []
    for dst, data in tool_outputs().items():
        p = HERE / dst
        if not p.is_file() or p.read_bytes() != data:
            bad.append(dst)
    return bad


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == '--check':
        b = check()
        print('port_f170: committed tools equal the port' if not b else f'port_f170: STALE {b}')
        sys.exit(1 if b else 0)
    elif len(sys.argv) == 2 and sys.argv[1] == '--write':
        for dst, data in tool_outputs().items():
            (HERE / dst).parent.mkdir(parents=True, exist_ok=True)
            (HERE / dst).write_bytes(data)
        print('written:', ', '.join(TOOL_FILES.values()))
    elif len(sys.argv) == 4 and sys.argv[1] == '--diff':
        Path(sys.argv[3]).write_text(diff(Path(sys.argv[2])), encoding='utf-8', newline='\n')
    else:
        print(__doc__)
