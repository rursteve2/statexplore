"""Version port of the qualification runner 1.0.0-F170.0 -> 1.0.0-F171.0 (StatExplore v1.7.1 corrective).

Same method as port_f170.py (F163 -> F170), applied once more on top of it, deterministically and reviewably:
  1. TOKENS: mechanical renames (module / binding / contract / manifest file names, runner version, run label, offline rule
     prefix). The v1.6.4 successor modules f170_root.py / f170_proc.py are NOT renamed: F171 uses them unchanged.
  2. PATCHES: exact-match replacements, each must match EXACTLY the declared number of times (else the port refuses), for the
     v1.7.1 semantics (v171_* stages, q2_v171_pre / q2_v171_num, the sealed SX-ACC-1.7.0-1 contract as the inherited one).
  3. APPENDIX: the F171 section appended to f171.py (later definitions override earlier ones in the module namespace). The
     F170 stage loop, sealing, root rule and offline / perf rules need no change: they read the rules module.

Files:
  * TOOL_FILES: the developer-side tools of tools/fq170 -> COMMITTED in tools/fq171; each must equal transform_tool(<fq170
    file>) byte for byte (tests/test_v171_kit_fq171.py). F171 also generates the owner bundle builder and the
    interruption demonstration this way (BLANKET files: every v1.7.0 / F170 name becomes the v1.7.1 / F171 one, except the
    KEEP texts, which name history or owner decisions).
  * RUNNER_FILES: the runner modules port_f170.py produced in the assembled F170 runner; mk_runner_f171.py ports them there.
Every other file (f170_rules.py, f170_root.py, f170_proc.py, every F151 .. F170 file) is reused byte-identical.

    python port_f171.py --check            every committed TOOL_FILES copy equals the port of its fq170 source (exit 0 / 1)
    python port_f171.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f171.py --diff <F170 runner folder> <out.diff>   unified diff F170 -> F171 of the RUNNER_FILES (+ tools)
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ170 = HERE.parent / 'fq170' if (HERE.parent / 'fq170' / 'bind_f170.py').is_file() else HERE   # repository tools/ or a runner folder

TOOL_FILES = {   # tools/fq170 file -> tools/fq171 file (committed, generated)
    'bind_f170.py': 'bind_f171.py', 'roster_freeze_f170.py': 'roster_freeze_f171.py',
    'mk_suite_of_record_f170.py': 'mk_suite_of_record_f171.py', 'check_junit_f170.py': 'check_junit_f171.py',
    'mk_declared_skips_f170.py': 'mk_declared_skips_f171.py', 'f170_offline.py': 'f171_offline.py',
    'offline/SX170_Offline_Firewall.ps1': 'offline/SX171_Offline_Firewall.ps1', 'perf_round_f170.py': 'perf_round_f171.py',
    'Run_Offline_F170.cmd': 'Run_Offline_F171.cmd', 'Run_Performance_F170.bat': 'Run_Performance_F171.bat',
}
DEV_FILES = {    # developer side only: not shipped in the runner folder
    'mk_owner_bundle_f170.py': 'mk_owner_bundle_f171.py', 'demo_interrupt_f170.py': 'demo_interrupt_f171.py',
}
BLANKET = set(DEV_FILES.values())
RUNNER_FILES = {   # assembled F170 runner file -> F171 file
    'f170.py': 'f171.py', 'f170_stages.py': 'f171_stages.py', 'runner.py': 'runner.py', 'combined.py': 'combined.py',
    'q2_extra.py': 'q2_extra.py', 'b3_extra.py': 'b3_extra.py', 'tools/collect_groups_f170.py': 'tools/collect_groups_f171.py',
    'Run_Combined_Qualification.bat': 'Run_Combined_Qualification.bat', 'Run_Unattended.bat': 'Run_Unattended.bat',
}
KEEP = ('f170_proc', 'f170_root')                       # successor modules used unchanged: never renamed
TOKENS = [   # (regex, replacement); `f170.` only as the module name, never inside port_f170. / bind_f170.
    (r'f170_rules', 'f171_rules'), (r'f170_stages', 'f171_stages'), (r'f170_offline', 'f171_offline'),
    (r'_f170_sha256', '_f171_sha256'), (r'perf_round_f170', 'perf_round_f171'), (r'collect_groups_f170', 'collect_groups_f171'),
    (r'bind_f170', 'bind_f171'), (r'import f170(?![_\w])', 'import f171'), (r'(?<![A-Za-z0-9_])f170\.', 'f171.'),
    (r'BINDING_F170', 'BINDING_F171'), (r'_f170\.json', '_f171.json'), (r"'1\.0\.0-F170\.0'", "'1.0.0-F171.0'"),
    (r"LABEL='SX_F170'", "LABEL='SX_F171'"), (r'SX_F170_', 'SX_F171_'), (r'STOP_F170', 'STOP_F171'),
    (r'(?<=newest )SX_F170(?= or| Q)', 'SX_F171'), (r'Run_Offline_F170', 'Run_Offline_F171'),
    (r'Run_Performance_F170', 'Run_Performance_F171'), (r'SX170-OFFLINE-', 'SX171-OFFLINE-'),
    (r'SX170_Offline_Firewall', 'SX171_Offline_Firewall'), (r'SX170 offline qualification', 'SX171 offline qualification'),
    (r'StatExplore v1\.7\.0 offline qualification', 'StatExplore v1.7.1 offline qualification'),
]
TOOL_TOKENS = [   # identity text of the developer tools (docstrings / launcher headers)
    (r'StatExplore v1\.7\.0 qualification runner FQ170', 'StatExplore v1.7.1 qualification runner FQ171'),
    (r'1\.0\.0-F170\.0', '1.0.0-F171.0'), (r'frozen v1\.7\.0 candidate', 'frozen v1.7.1 candidate'),
    (r'pinned v1\.7\.0 candidate', 'pinned v1.7.1 candidate'), (r'SX170 (?=prefix|rule)', 'SX171 '),
    (r'RUNNER_SHA256SUMS_F170', 'RUNNER_SHA256SUMS_F171'), (r'roster_freeze_f170', 'roster_freeze_f171'),
    (r'mk_suite_of_record_f170', 'mk_suite_of_record_f171'), (r'mk_declared_skips_f170', 'mk_declared_skips_f171'),
    (r'check_junit_f170', 'check_junit_f171'), (r'mk_runner_f170', 'mk_runner_f171'),
] + TOKENS
BLANKET_KEEP = KEEP + ('OWN-170-', 'integrated candidate item 4; OWN-170-08')
BLANKET_TOKENS = [(r'SX170', 'SX171'), (r'sx170', 'sx171'), (r'PERF170', 'PERF171'), (r'F170', 'F171'), (r'f170', 'f171'),
                  (r'fq170', 'fq171'), (r'v170', 'v171'), (r'art170', 'art171'), (r'1\.7\.0', '1.7.1')]

PATCHES = {   # F171 file -> [(old, new, count)], applied after the tokens
    'bind_f171.py': [
        ("'the inherited sealed SX-ACC-1.6.3-1 contract file changed'", "'the inherited sealed SX-ACC-1.7.0-1 contract file changed'", 1),
        ("is not an F170 binding'", "is not an F171 binding'", 1),
        ("F170: + q2_v164_aud163, q2_v170_oracle (", "F170: + q2_v164_aud163, q2_v170_oracle; F171: + q2_v171_pre, q2_v171_num (", 1),
    ],
    'roster_freeze_f171.py': [
        ("'v164_', 'v170_'))", "'v164_', 'v170_', 'v171_'))", 1),
        ("+ R.PENDING_WS170\n", "+ R.PENDING_WS170 + R.PENDING_WS171\n", 1),
        ("'v170_other')]", "'v170_other', 'v171_other')]", 1),
    ],
    'mk_suite_of_record_f171.py': [
        ("'rem StatExplore v1.7.0 suite of record", "'rem StatExplore v1.7.1 suite of record", 1),
        ("'the roster is not a clean frozen F170 roster'", "'the roster is not a clean frozen F171 roster'", 1),
    ],
    'mk_owner_bundle_f171.py': [
        ('Successor of\ntools/fq163/mk_owner_bundle_f163.py (unchanged), one version further.',
         'Successor of\ntools/fq170/mk_owner_bundle_f170.py (unchanged), one version further.', 1),
        ("Comparison design and thresholds unchanged; required baselines v1.4.0 / v1.5.0 / v1.5.1; the timing target is\n"
         "this final v1.7.1 portable (optional block v1.6.3). Before running, confirm:",
         "**Do not start any timing run yet: the timing target and the optional block are to be confirmed by the owner.**\n"
         "Comparison design and thresholds unchanged; required baselines v1.4.0 / v1.5.0 / v1.5.1. Proposed target: this final\n"
         "v1.7.1 portable. Proposed optional block: v1.6.3 (skip it unless you want it). To be confirmed by the owner:", 1),
        ("### Timing specification (re-estimated for v1.7.1)", "### Timing specification (estimates carried from v1.7.0)", 1),
    ],
    'f171.py': [
        ('"""StatExplore v1.7.0 Final Qualification runner 1.0.0-F170.0 (port of 1.0.0-F163.0 by tools/fq170/port_f170.py; ',
         '"""StatExplore v1.7.1 Final Qualification runner 1.0.0-F171.0 (port of 1.0.0-F170.0 by tools/fq171/port_f171.py; '
         '1.0.0-F170.0 is the port of 1.0.0-F163.0 by tools/fq170/port_f170.py, ', 1),
    ],
    'f171_stages.py': [
        ("SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES + V163_STAGES + V164_STAGES + V170_STAGES",
         "V171_STAGES = f171.V171_STAGES                 # F171 new: v171_<ws> (f171_rules.WS171) + v171_other\n"
         "SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES + V163_STAGES + V164_STAGES + V170_STAGES "
         "+ V171_STAGES", 1),
        ("'q2_v164_aud163', 'q2_v170_oracle')", "'q2_v164_aud163', 'q2_v170_oracle', 'q2_v171_pre', 'q2_v171_num')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = Q1_NEW + list(f171._R.Q1_NEW_F171)     # F171: v171_*\n"
         "Q2_NEW = Q2_NEW + list(f171._R.Q2_NEW_F171)     # F171: q2_v171_pre, q2_v171_num\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.7.0 CFA/SEM candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.7.1 corrective-candidate Windows session; no acceptance verdict'", 1),
    ],
}
GENERATED = 'GENERATED by tools/fq171/port_f171.py from tools/fq170/{src} (F170 -> F171 token port + patches); do not edit'
F170_GENERATED = re.compile(r'^(#|rem) GENERATED by tools/fq170/port_f170\.py from tools/fq163/\S+ \(F163 -> F170 token port \+ patches; '
                            r'that file is itself generated by tools/fq163/port_f163\.py from tools/fq162\); do not edit\r?\n', re.M)

F171_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F171.0 (StatExplore v1.7.1 corrective): predeclared F171 rules from f171_rules.py (which re-exports the unchanged
# f170_rules.py .. f160_rules.py): v171_* stages, the SX-ACC-1.7.1-1 acceptance rule (the SEALED SX-ACC-1.7.0-1 contract
# unchanged + X171). The per-stage root rule, the contained stage loop, sealing and the REQUIRED perf / offline rounds
# defined in the F170 section above are unchanged.
# ======================================================================================================================
PREDECESSOR = '1.0.0-F170.0'
WS171 = _R.WS171
V171_STAGES = list(_R.V171_STAGES)


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.7.1-1: the sealed SX-ACC-1.7.0-1 unchanged + exactly the new case (f171_rules.NEW_CASE_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)
'''

U = '@@UNBOUND'
V163_BUILD = '45b4b87102fc18c200d890619e0be84f9ed775e1'


def _apply(name: str, text: str, tokens, keep=KEEP) -> str:
    for i, k in enumerate(keep):
        text = text.replace(k, f'\0{i}\0')
    for a, b in tokens:
        text = re.sub(a, b.replace('\\', r'\\'), text)
    for i, k in enumerate(keep):
        text = text.replace(f'\0{i}\0', k)
    for a, b, n in PATCHES.get(name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f171: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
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
    if src in DEV_FILES:
        dst = DEV_FILES[src]
        return _header(src, dst, _apply(dst, text, BLANKET_TOKENS, BLANKET_KEEP))
    dst = TOOL_FILES[src]
    text, n = F170_GENERATED.subn('', text, count=1)
    if n != 1:
        raise SystemExit(f'port_f171: {src} is not a generated F170 tool (no port_f170 GENERATED line)')
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    return text + F171_APPENDIX if dst == 'f171.py' else text


def _read(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    return raw.decode('utf-8').replace('\r\n', '\n'), b'\r\n' in raw


def _write(p: Path, text: str, crlf: bool) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))


def tool_outputs(fq170: Path = FQ170) -> dict:
    out = {}
    for src, dst in {**TOOL_FILES, **DEV_FILES}.items():
        text, crlf = _read(fq170 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f170_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f170_root / src
        if not p.is_file():
            raise SystemExit(f'port_f171: {src} missing in the assembled F170 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f170_root: Path) -> str:
    out = []
    for src, dst in RUNNER_FILES.items():
        a = _read(f170_root / src)[0].splitlines(keepends=True)
        out += difflib.unified_diff(a, transform_runner(src, ''.join(a)).splitlines(keepends=True), 'F170/' + src, 'F171/' + dst)
    for src, dst in TOOL_FILES.items():
        a = _read(FQ170 / src)[0].splitlines(keepends=True)
        out += difflib.unified_diff(a, transform_tool(src, ''.join(a)).splitlines(keepends=True), 'fq170/' + src, 'fq171/' + dst)
    return ''.join(out)


def make_binding(b170: dict) -> dict:
    """BINDING_F171.json from the UNBOUND F170 skeleton of the same assembly: the layout every inherited stage reads is kept;
    the v1.7.1 values are predeclared (f171_rules); the sealed v1.7.0 values are kept read-only as v170_reference (older
    references stay); the PF pins, the BLOCKED PF130 placeholder and the pending PF v0.19.2 record are unchanged."""
    import f171_rules as R
    b = copy.deepcopy(b170)
    if b.get('runner') != '1.0.0-F170.0' or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f171: the F170 binding is not the unbound F170 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v170_reference=copy.deepcopy(R.V170_REFERENCE),
             revision_note='1.0.0-F171.0 (2026-12-25): versioned successor of 1.0.0-F170.0 for the v1.7.1 corrective candidate '
                           '(tools/fq171/port_f171.py); every inherited stage, roster, assertion, tolerance and negative control '
                           'kept; v171_* source stages, q2_v171_pre and q2_v171_num added; acceptance SX-ACC-1.7.1-1 = sealed '
                           'SX-ACC-1.7.0-1 + X171; ATA adapter 0.12.1, contract and runtime rule unchanged; root rule, contained '
                           'stage trees and sealed attempts unchanged; PF records unchanged; performance (PERF171-REV-1) and '
                           'offline REQUIRED, owner-run.',
             placeholder_rule=b170['placeholder_rule'].replace('f170.require_bound', 'f171.require_bound').replace('bind_f170', 'bind_f171')
             .replace('SUMS_F170', 'SUMS_F171'))
    c = b['candidate']
    if c['baseline_build_commit'] != V163_BUILD or not all(c['source_pins'].get(k, '').startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f171: unexpected F170 skeleton (ancestry / source pins)')
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.7.0'],
             additional_ancestors=[V163_BUILD] + list(b170['candidate']['additional_ancestors']),
             baseline_note='v1.7.0 build commit 3d2316f9 (sealed F170 binding, released v1.7.0); v1.6.3 45b4b87, v1.6.2 dc386fb, v1.6.1 '
                           'e23cff2, v1.6.0 3b4309b, v1.5.1 2d8f5fd, v1.5.0 241076d and v1.4.0 fa919a9 must also be ancestors')
    for k, n in (('source', 'source'), ('portable', 'portable'), ('acceptance_fixtures', 'kit'), ('ata', 'ata')):
        b['inputs'][k] = {'name': R.ARCHIVES[n], 'sha256': U + ': hashes'}
    new = {k: len(v) for k, v in R.NEW_CASE_IDS.items()}
    b['acceptance_kit'].update(
        contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
        inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
        inherited_contract_note='the SEALED contracts/acceptance_f170.json of the F170 binding of the v1.7.0 build 3d2316f9 (listed with '
                                'this SHA-256 in the committed v1.7.0 runner manifest RUNNER_SHA256SUMS_F170.txt)',
        inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
        new_case_checks=new, expected_checks=R.INHERITED_CHECKS + sum(new.values()), new_fixture_pins=dict(R.NEW_FIXTURE_PINS),
        checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.7.1-Acceptance-Kit',
        fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.7.0-1 pins (no new substitution)')
    b['ata'].update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
                    runtime_rule=R.ATA_REFERENCE['runtime_rule'], runtime_files_verified=U + ': ata')
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f170_sha256')]:
        S[k.replace('_f170_', '_f171_')] = S.pop(k)
    S['file_rules'] = ('f171_rules.suite_stage / suite_groups: every F170 rule unchanged; test_v171_<ws> -> v171_<ws> ('
                       + ' '.join(R.WS171) + ', else v171_other); the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.7.1 build; tools/fq171/mk_suite_of_record_f171.py with BOTH addition libraries + check_junit_f171.py)'
    keep = {k: v for k, v in b170['contract_files'].items() if re.fullmatch(r'contracts/acceptance_f1(51|6\d)\.json', k)}
    b['contract_files'] = {**keep, R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f171.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v171_rev1.json (PERF171-REV-1)')
    b['offline'].update(contract='contracts/offline_f171.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f170_offline.py', 'f171_offline.py'))
    b['host_path'] = {**b170['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'q1_root_limit': R.root_limit(R.all_planned_stages())[0],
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
        print('port_f171: committed tools equal the port' if not b else f'port_f171: STALE {b}')
        sys.exit(1 if b else 0)
    elif len(sys.argv) == 2 and sys.argv[1] == '--write':
        for dst, data in tool_outputs().items():
            (HERE / dst).parent.mkdir(parents=True, exist_ok=True)
            (HERE / dst).write_bytes(data)
        print('written:', ', '.join(tool_outputs()))
    elif len(sys.argv) == 4 and sys.argv[1] == '--diff':
        Path(sys.argv[3]).write_text(diff(Path(sys.argv[2])), encoding='utf-8', newline='\n')
    else:
        print(__doc__)
