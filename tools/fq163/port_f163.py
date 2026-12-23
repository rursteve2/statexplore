"""Version port of the qualification runner 1.0.0-F162.0 -> 1.0.0-F163.0 (StatExplore v1.6.3 corrective).

Same method as port_f162.py (F161 -> F162), applied once more on top of it, deterministically and reviewably:
  1. TOKENS: mechanical renames (module / binding / contract / manifest file names, runner version, run label, offline
     rule prefix);
  2. PATCHES: exact-match replacements, each must match EXACTLY the declared number of times (else the port refuses), for
     the v1.6.3 semantics (v163_* stages, q2_v163_aud162, the sealed SX-ACC-1.6.2-1 contract as the inherited one);
  3. APPENDIX: F163 sections appended to a module (later definitions override earlier ones in the module namespace).

Two kinds of files:
  * TOOL_FILES: the developer-side F162 tools of tools/fq162 (themselves generated from tools/fq161 by port_f162.py).
    Their F163 counterparts are COMMITTED in tools/fq163 and must equal transform_tool(<fq162 file>) byte for byte
    (tests/test_v163_kit_fq163.py): the committed copy is exactly the reviewed mechanical delta, never a hand edit. The
    F162 "GENERATED" header line is replaced by the F163 one (it names both steps).
  * RUNNER_FILES: the runner modules that port_f162.py produced in the assembled F162 runner (f162.py, f162_stages.py,
    runner.py, combined.py, ...). mk_runner_f163.py ports them in the assembled folder (as F162 did for F161). The
    FREEZE162-04 fix (f162.pins: an unbound placeholder input is not a round input) is part of f162.py and is carried
    into f163.py unchanged (test).
Files reused byte-identical (no port): f162_rules.py (re-exported by f163_rules.py), f161_rules.py, f160_rules.py, every
inherited F151 / F160 / F161 / F162 file of the assembled runner, the repository perf tools (version-neutral).

    python port_f163.py --check            every committed TOOL_FILES copy equals the port of its fq162 source (exit 0 / 1)
    python port_f163.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f163.py --diff <F162 runner folder> <out.diff>   unified diff F162 -> F163 of the RUNNER_FILES (+ tools)
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ162 = HERE.parent / 'fq162' if (HERE.parent / 'fq162' / 'bind_f162.py').is_file() else HERE   # repository tools/ or a runner folder

TOOL_FILES = {   # tools/fq162 file -> tools/fq163 file (committed, generated)
    'bind_f162.py': 'bind_f163.py', 'roster_freeze_f162.py': 'roster_freeze_f163.py',
    'mk_suite_of_record_f162.py': 'mk_suite_of_record_f163.py', 'check_junit_f162.py': 'check_junit_f163.py',
    'mk_declared_skips_f162.py': 'mk_declared_skips_f163.py', 'f162_offline.py': 'f163_offline.py',
    'offline/SX162_Offline_Firewall.ps1': 'offline/SX163_Offline_Firewall.ps1', 'perf_round_f162.py': 'perf_round_f163.py',
    'Run_Offline_F162.cmd': 'Run_Offline_F163.cmd', 'Run_Performance_F162.bat': 'Run_Performance_F163.bat',
}
RUNNER_FILES = {   # assembled F162 runner file -> F163 file
    'f162.py': 'f163.py', 'f162_stages.py': 'f163_stages.py', 'runner.py': 'runner.py', 'combined.py': 'combined.py',
    'q2_extra.py': 'q2_extra.py', 'b3_extra.py': 'b3_extra.py', 'tools/collect_groups_f162.py': 'tools/collect_groups_f163.py',
    'Run_Combined_Qualification.bat': 'Run_Combined_Qualification.bat', 'Run_Unattended.bat': 'Run_Unattended.bat',
}
TOKENS = [
    ('f162_rules', 'f163_rules'), ('f162_stages', 'f163_stages'), ('f162_offline', 'f163_offline'),
    ('_f162_sha256', '_f163_sha256'), ('perf_round_f162', 'perf_round_f163'), ('collect_groups_f162', 'collect_groups_f163'), ('bind_f162', 'bind_f163'),
    ('import f162', 'import f163'), ('f162.', 'f163.'), ('BINDING_F162', 'BINDING_F163'), ('_f162.json', '_f163.json'),
    ("'1.0.0-F162.0'", "'1.0.0-F163.0'"), ("LABEL='SX_F162'", "LABEL='SX_F163'"), ('SX_F162_', 'SX_F163_'),
    ('Run_Offline_F162', 'Run_Offline_F163'), ('Run_Performance_F162', 'Run_Performance_F163'),
    ('SX162-OFFLINE-', 'SX163-OFFLINE-'), ('SX162_Offline_Firewall', 'SX163_Offline_Firewall'),
    ('SX162 offline qualification', 'SX163 offline qualification'),
    ('StatExplore v1.6.2 offline qualification', 'StatExplore v1.6.3 offline qualification'),
]
TOOL_TOKENS = [   # identity text of the developer tools (docstrings / launcher headers)
    ('StatExplore v1.6.2 qualification runner FQ162 1.0.0-F162.0', 'StatExplore v1.6.3 qualification runner FQ163 1.0.0-F163.0'),
    ('runner 1.0.0-F162.0', 'runner 1.0.0-F163.0'), ('frozen v1.6.2 candidate', 'frozen v1.6.3 candidate'),
    ('pinned v1.6.2 candidate', 'pinned v1.6.3 candidate'),
    ('StatExplore v1.6.2 qualification runner FQ162', 'StatExplore v1.6.3 qualification runner FQ163'),
    ('$StageVersion = "1.0.0-F162.0"', '$StageVersion = "1.0.0-F163.0"'),
    ('the SX162 prefix', 'the SX163 prefix'), ('other SX162 rules', 'other SX163 rules'), ('an SX162 rule', 'an SX163 rule'),
    ('no other SX162 rule', 'no other SX163 rule'), ('RUNNER_SHA256SUMS_F162', 'RUNNER_SHA256SUMS_F163'),
] + TOKENS + [
    ('roster_freeze_f162', 'roster_freeze_f163'), ('mk_suite_of_record_f162', 'mk_suite_of_record_f163'),
    ('mk_declared_skips_f162', 'mk_declared_skips_f163'), ('check_junit_f162', 'check_junit_f163'), ('mk_runner_f162', 'mk_runner_f163'),
]

PATCHES = {   # F163 file -> [(old, new, count)], applied after the tokens
    # ---------------------------------------------------------------------------------------------- developer tools
    'bind_f163.py': [
        ("'the inherited sealed SX-ACC-1.6.1-1 contract file changed'", "'the inherited sealed SX-ACC-1.6.2-1 contract file changed'", 1),
        ("is not an F162 binding'", "is not an F163 binding'", 1),
        ("Q2_SUITES = R.Q2_SUITES   # F161: + q2_v161_aud160; F162: + q2_v162_aud161 (f163_rules.Q2_SUITES / Q2_SUITE_STAGES)",
         "Q2_SUITES = R.Q2_SUITES   # F161: + q2_v161_aud160; F162: + q2_v162_aud161; F163: + q2_v163_aud162 (f163_rules.Q2_SUITES / Q2_SUITE_STAGES)", 1),
    ],
    'roster_freeze_f163.py': [
        ("    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith(('v160_', 'v161_', 'v162_'))\n"
         "                       and s[5:] not in R.PENDING_WS160 + R.PENDING_WS161 + R.PENDING_WS162\n"
         "                       and s not in ('v160_other', 'v161_other', 'v162_other')]",
         "    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith(('v160_', 'v161_', 'v162_', 'v163_'))\n"
         "                       and s[5:] not in R.PENDING_WS160 + R.PENDING_WS161 + R.PENDING_WS162 + R.PENDING_WS163\n"
         "                       and s not in ('v160_other', 'v161_other', 'v162_other', 'v163_other')]", 1),
    ],
    'mk_suite_of_record_f163.py': [
        ("'rem StatExplore v1.6.2 suite of record (runner 1.0.0-F163.0)", "'rem StatExplore v1.6.3 suite of record (runner 1.0.0-F163.0)", 1),
        ("'the roster is not a clean frozen F162 roster'", "'the roster is not a clean frozen F163 roster'", 1),
    ],
    # ---------------------------------------------------------------------------------------------- runner modules
    'f163.py': [
        ('"""StatExplore v1.6.2 Final Qualification runner 1.0.0-F162.0 (port of 1.0.0-F161.0 by tools/fq162/port_f163.py; '
         '1.0.0-F161.0 is the port of 1.0.0-F160.0 by tools/fq161/port_f161.py, itself the port of 1.0.0-F151.0 by '
         'tools/fq160/port_f160.py):',
         '"""StatExplore v1.6.3 Final Qualification runner 1.0.0-F163.0 (port of 1.0.0-F162.0 by tools/fq163/port_f163.py; '
         '1.0.0-F162.0 is the port of 1.0.0-F161.0 by tools/fq162/port_f162.py, 1.0.0-F161.0 the port of 1.0.0-F160.0 by '
         'tools/fq161/port_f161.py, itself the port of 1.0.0-F151.0 by tools/fq160/port_f160.py):', 1),
    ],
    'f163_stages.py': [
        ("SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES",
         "V163_STAGES = f163.V163_STAGES                 # F163 new: v163_<ws> (f163_rules.WS163) + v163_other\n"
         "SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES + V163_STAGES", 1),
        ("Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds', 'q2_v161_aud160', 'q2_v162_aud161')",
         "Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds', 'q2_v161_aud160', 'q2_v162_aud161', 'q2_v163_aud162')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = Q1_NEW + list(f163._R.Q1_NEW_F163)     # F163: v163_*\n"
         "Q2_NEW = Q2_NEW + list(f163._R.Q2_NEW_F163)     # F163: q2_v163_aud162\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.6.2 corrective-candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.6.3 corrective-candidate Windows session; no acceptance verdict'", 1),
    ],
}
GENERATED = ('GENERATED by tools/fq163/port_f163.py from tools/fq162/{src} (F162 -> F163 token port + patches; that file is '
             'itself generated by tools/fq162/port_f162.py from tools/fq161); do not edit')
F162_GENERATED = re.compile(r'^(#|rem) GENERATED by tools/fq162/port_f162\.py from tools/fq161/\S+ \(F161 -> F162 token port \+ patches; '
                            r'that file is itself generated by tools/fq161/port_f161\.py from tools/fq160\); do not edit\r?\n', re.M)

F163_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F163.0 (StatExplore v1.6.3 corrective): predeclared F163 rules from f163_rules.py (which re-exports the unchanged
# f162_rules.py / f161_rules.py / f160_rules.py) override the F162 definitions above: v163_* stages, the SX-ACC-1.6.3-1
# acceptance rule (the SEALED SX-ACC-1.6.2-1 contract unchanged + X163), the short-root refusal, perf / offline REQUIRED.
# ======================================================================================================================
PREDECESSOR = '1.0.0-F162.0'
WS163 = _R.WS163
V163_STAGES = list(_R.V163_STAGES)
SOURCE_STAGES = list(_R.SOURCE_STAGES)
INHERITED_CONTRACT_FILE = _R.INHERITED_ACCEPTANCE_FILE     # the SEALED SX-ACC-1.6.2-1 contract of the v1.6.2 binding
NEW_CASES = list(_R.NEW_CASES)
NEW_CASE_IDS = {k: list(v) for k, v in _R.NEW_CASE_IDS.items()}


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.6.3-1: the sealed SX-ACC-1.6.2-1 unchanged + exactly X163 (f163_rules.X163_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)


def perf_deferred(binding=None) -> bool:
    """F163: performance is REQUIRED and run by the owner; a deferral disposition in an F163 binding is malformed."""
    b = B if binding is None else binding
    if ((b.get('perf') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F163: performance cannot be deferred (REQUIRED, owner-run; G4 PENDING_OWNER until it exists)')
    return False


def offline_deferred(binding=None) -> bool:
    """F163: the offline round is REQUIRED and run by the owner."""
    b = B if binding is None else binding
    if ((b.get('offline') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F163: the offline round cannot be deferred (REQUIRED, owner-run)')
    return False
'''

U = '@@UNBOUND'
V161_BUILD = 'e23cff25a7e8afa05b87ae0aad8d3f8ae00e6e69'


def _apply(name: str, text: str, tokens) -> str:
    for a, b in tokens:
        text = text.replace(a, b)
    for a, b, n in PATCHES.get(name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f163: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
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
    text, n = F162_GENERATED.subn('', text, count=1)
    if n != 1:
        raise SystemExit(f'port_f163: {src} is not a generated F162 tool (no port_f162 GENERATED line)')
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    if dst == 'f163.py':
        text += F163_APPENDIX
    return text


def _read(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    return raw.decode('utf-8').replace('\r\n', '\n'), b'\r\n' in raw


def _write(p: Path, text: str, crlf: bool) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))


def tool_outputs(fq162: Path = FQ162) -> dict:
    """{fq163 relative path: (bytes)} of every generated developer tool."""
    out = {}
    for src, dst in TOOL_FILES.items():
        text, crlf = _read(fq162 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f162_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f162_root / src
        if not p.is_file():
            raise SystemExit(f'port_f163: {src} missing in the assembled F162 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f162_root: Path) -> str:
    out = []
    for src, dst in RUNNER_FILES.items():
        a = _read(f162_root / src)[0].splitlines(keepends=True)
        b = transform_runner(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'F162/' + src, 'F163/' + dst)
    for src, dst in TOOL_FILES.items():
        a = _read(FQ162 / src)[0].splitlines(keepends=True)
        b = transform_tool(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'fq162/' + src, 'fq163/' + dst)
    return ''.join(out)


def make_binding(b162: dict) -> dict:
    """BINDING_F163.json from the UNBOUND F162 skeleton of the same assembly (port_f162.make_binding over the F161 skeleton
    ...): the layout every inherited stage reads is kept; the v1.6.3 values are predeclared (f163_rules); the sealed v1.6.2
    values are kept read-only as v162_reference (v161_reference / v160_reference stay); the PF v0.19.1 pin and the BLOCKED
    PF130 v1.6.2 placeholder of F162 are kept unchanged."""
    import f163_rules as R
    b = copy.deepcopy(b162)
    if b.get('runner') != '1.0.0-F162.0' or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f163: the F162 binding is not the unbound F162 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v162_reference=copy.deepcopy(R.V162_REFERENCE),
             revision_note='1.0.0-F163.0 (2026-12-22): versioned successor of 1.0.0-F162.0 for the v1.6.3 corrective candidate '
                           '(tools/fq163/port_f163.py); every inherited stage, roster, assertion, tolerance and negative control '
                           'kept (FREEZE162-04 placeholder-input rule included); v163_* source stages and q2_v163_aud162 added; '
                           'acceptance SX-ACC-1.6.3-1 = sealed SX-ACC-1.6.2-1 + X163; ATA adapter 0.11.3; PF v0.19.1 pin and PF130 '
                           'v1.6.2 placeholder unchanged; final runner manifest written after binding (bind_f163.py manifest / '
                           'preflight); performance (PERF163-REV-1) and offline REQUIRED, owner-run.',
             placeholder_rule='Every value that starts with @@UNBOUND is a placeholder. f163.require_bound() refuses every real '
                              'stage while a value it depends on is unbound. inputs.pf130_v162.sha256 = null is the declared PF130 '
                              're-bind PLACEHOLDER inherited from F162 (BLOCKED; not a round input, FREEZE162-04). '
                              'RUNNER_SHA256SUMS_F163.txt is written by `bind_f163.py manifest` after binding / sealing; '
                              'RUNNER_SHA256SUMS_F163_ASSEMBLY.txt is the assembly manifest (history).')
    c = b['candidate']
    if b162['candidate']['baseline_build_commit'] != V161_BUILD or not all(
            c['source_pins'][k].startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f163: unexpected F162 skeleton (ancestry / source pins)')
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.6.2'],
             additional_ancestors=[V161_BUILD] + list(b162['candidate']['additional_ancestors']),
             baseline_note='v1.6.2 build commit dc386fb (sealed F162 binding, released v1.6.2); v1.6.1 e23cff2, v1.6.0 3b4309b, '
                           'v1.5.1 2d8f5fd, v1.5.0 241076d and v1.4.0 fa919a9 must also be ancestors')
    for k, n in (('source', R.ARCHIVES['source']), ('portable', R.ARCHIVES['portable']), ('acceptance_fixtures', R.ARCHIVES['kit']), ('ata', R.ARCHIVES['ata'])):
        b['inputs'][k] = {'name': n, 'sha256': U + ': hashes'}
    K = b['acceptance_kit']
    K.update(contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
             inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
             inherited_contract_note='the SEALED contracts/acceptance_f162.json of the F162 binding of the v1.6.2 build dc386fb '
                                     '(byte-identical to its regeneration from dc386fb:src/statexplore/acceptance/contract.py)',
             inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
             new_case_checks={k: len(v) for k, v in R.NEW_CASE_IDS.items()},
             expected_checks=R.INHERITED_CHECKS + sum(len(v) for v in R.NEW_CASE_IDS.values()),
             checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.6.3-Acceptance-Kit',
             fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.6.2-1 pins (no new substitution)')
    A = b['ata']
    A.update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
             runtime_rule=R.ATA_REFERENCE['runtime_rule'])
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f162_sha256')]:
        S[k.replace('_f162_', '_f163_')] = S.pop(k)
    S['file_rules'] = ('f163_rules.suite_stage / suite_groups: v150_* / v151_* / v160_* / v161_* / v162_* unchanged (+ '
                       'tests/test_v161_pf0191.py -> v161_pf019, FREEZE162-01); test_v163_<ws> -> v163_<ws> (' + ' '.join(R.WS163) +
                       ', else v163_other); the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.6.3 build; tools/fq163/mk_suite_of_record_f163.py + check_junit_f163.py)'
    keep = {k: v for k, v in b162['contract_files'].items()
            if k in ('contracts/acceptance_f151.json', 'contracts/acceptance_f160.json', 'contracts/acceptance_f161.json')}
    b['contract_files'] = {**keep, R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f163.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v163_rev1.json (PERF163-REV-1)')
    b['offline'].update(contract='contracts/offline_f163.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f162_offline.py', 'f163_offline.py'))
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
        print('port_f163: committed tools equal the port' if not b else f'port_f163: STALE {b}')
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
