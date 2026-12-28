"""Version port of the qualification runner 1.0.0-F171.0 -> 1.0.0-F180.0 (StatExplore v1.8.0), the method of port_f171.py once more:
token renames, exact-count patches (a patch that does not match exactly refuses the port) and a short appendix to f180.py. The
machinery is port_f171.py itself (tools/fq171, unchanged); only the tables below are new.

    python port_f180.py --check            every committed copy equals the port of its fq171 source (exit 0 / 1)
    python port_f180.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f180.py --diff <F171 runner folder> <out.diff>
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ171 = HERE.parent / 'fq171' if (HERE.parent / 'fq171' / 'bind_f171.py').is_file() else HERE   # repository tools/ or a runner folder
sys.path.insert(0, str(FQ171))
import port_f171 as P171  # noqa: E402

TOOL_FILES = {v: v.replace('f171', 'f180').replace('F171', 'F180').replace('SX171', 'SX180')
              for v in [*P171.TOOL_FILES.values(), 'review_gate_f171.py', 'plugins/xfail_roster_f171.py']}
DEV_FILES = {'mk_owner_bundle_f171.py': 'mk_owner_bundle_f180.py', 'demo_interrupt_f171.py': 'demo_interrupt_f180.py'}
BLANKET = set(DEV_FILES.values())
RUNNER_FILES = {'f171.py': 'f180.py', 'f171_stages.py': 'f180_stages.py', 'runner.py': 'runner.py', 'combined.py': 'combined.py',
                'q2_extra.py': 'q2_extra.py', 'b3_extra.py': 'b3_extra.py', 'tools/collect_groups_f171.py': 'tools/collect_groups_f180.py',
                'Run_Combined_Qualification.bat': 'Run_Combined_Qualification.bat', 'Run_Unattended.bat': 'Run_Unattended.bat'}


def _shift(p: str) -> str:
    """A pattern or replacement of port_f171.py (F170 -> F171) one version further (F171 -> F180)."""
    for a, b in (('171', '\0'), ('170', '171'), ('\0', '180'), (r'v1\.7\.1', '\1'), (r'v1\.7\.0', r'v1\.7\.1'), ('\1', 'v1.8.0'),
                 ('v1.7.1', 'v1.8.0'), ('v1.7.0', 'v1.7.1')):
        p = p.replace(a, b)
    return p


TOKENS = [(_shift(a), _shift(b)) for a, b in P171.TOKENS]
TOOL_TOKENS = [(_shift(a), _shift(b)) for a, b in P171.TOOL_TOKENS] + [
    (r'xfail_roster_f171', 'xfail_roster_f180'), (r'review_gate_f171', 'review_gate_f180'), (r'review_expected_f171', 'review_expected_f180'),
    (r'F171-REVIEW-EXPECTED/1', 'F180-REVIEW-EXPECTED/1')]
BLANKET_TOKENS = [(r'SX171', 'SX180'), (r'sx171', 'sx180'), (r'PERF171', 'PERF180'), (r'F171', 'F180'), (r'f171', 'f180'), (r'fq171', 'fq180'),
                  (r'v171', 'v180'), (r'art171', 'art180'), (r'1\.7\.1', '1.8.0')]
BLANKET_KEEP = P171.BLANKET_KEEP + ('OWN-171-', 'OWN-180-')

PATCHES = {   # F180 file -> [(old, new, count)], applied after the tokens
    'bind_f180.py': [
        ("'the inherited sealed SX-ACC-1.7.0-1 contract file changed'", "'the inherited sealed SX-ACC-1.7.1-1 contract file changed'", 1),
        ("is not an F171 binding'", "is not an F180 binding'", 1),
        ("q2_v171_num, q2_v171_stop (", "q2_v171_num, q2_v171_stop; F180: + q2_v180_meta, q2_v180_fix (", 1),
    ],
    'roster_freeze_f180.py': [
        ("'v170_', 'v171_'))", "'v170_', 'v171_', 'v180_'))", 1),
        ("+ R.PENDING_WS171\n", "+ R.PENDING_WS171 + R.PENDING_WS180\n", 1),
        ("'v171_other')]", "'v171_other', 'v180_other')]", 1),
    ],
    'mk_declared_skips_f180.py': [
        ("n.startswith('tests/test_v171_')", "n.startswith(('tests/test_v171_', 'tests/test_v180_'))", 1),
    ],
    'mk_suite_of_record_f180.py': [
        ("'rem StatExplore v1.7.1 suite of record", "'rem StatExplore v1.8.0 suite of record", 1),
        ("'the roster is not a clean frozen F171 roster'", "'the roster is not a clean frozen F180 roster'", 1),
        ("list that REPLACES both addition libraries;\n    # exactly the v1.6.0 and the v1.7.0 additions are required (one library would drop lavaan / GLMMadaptive)",
         "list that REPLACES the program's own list;\n    # F180: exactly the v1.6.0, v1.7.0 and v1.8.0 additions are required (a missing one would drop GLMMadaptive, lavaan or metafor)", 1),
        ("F170: give it TWICE, '\n                   'the v1.6.0 additions (r/library_v160 target) then the v1.7.0 additions (r/library_v170 target)')",
         "F180: give it THREE times, '\n                   'the v1.6.0, v1.7.0 and v1.8.0 additions (targets of r/library_v160, r/library_v170, r/library_v180), in this order')", 1),
    ],
    'mk_owner_bundle_f180.py': [
        ('Successor of\ntools/fq170/mk_owner_bundle_f170.py (unchanged), one version further.',
         'Successor of\ntools/fq171/mk_owner_bundle_f171.py (unchanged), one version further.', 1),
    ],
    'f180.py': [
        ('"""StatExplore v1.7.1 Final Qualification runner 1.0.0-F171.0 (port of 1.0.0-F170.0 by tools/fq171/port_f171.py; ',
         '"""StatExplore v1.8.0 Final Qualification runner 1.0.0-F180.0 (port of 1.0.0-F171.0 by tools/fq180/port_f180.py; '
         '1.0.0-F171.0 is the port of 1.0.0-F170.0 by tools/fq171/port_f171.py; ', 1),
    ],
    'f180_stages.py': [
        ("+ V171_STAGES", "+ V171_STAGES + V180_STAGES", 1),
        ("V171_STAGES = f180.V171_STAGES ", "V180_STAGES = f180.V180_STAGES                 # F180 new: v180_<ws> (f180_rules.WS180) + v180_other\nV171_STAGES = f180.V171_STAGES ", 1),
        ("'q2_v171_num', 'q2_v171_stop')", "'q2_v171_num', 'q2_v171_stop', 'q2_v180_meta', 'q2_v180_fix')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = Q1_NEW + list(f180._R.Q1_NEW_F180)     # F180: v180_*\n"
         "Q2_NEW = Q2_NEW + list(f180._R.Q2_NEW_F180)     # F180: q2_v180_meta, q2_v180_fix\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.7.1 corrective-candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.8.0 candidate Windows session; no acceptance verdict'", 1),
    ],
}
GENERATED = 'GENERATED by tools/fq180/port_f180.py from tools/fq171/{src} (F171 -> F180 token port + patches); do not edit'
F171_GENERATED = re.compile(r'^(#|rem) GENERATED by tools/fq171/port_f171\.py from tools/fq170/\S+ \(F170 -> F171 token port \+ patches\); do not edit\r?\n', re.M)
NOT_GENERATED = ('review_gate_f171.py', 'plugins/xfail_roster_f171.py')         # written by hand for F171, ported from here on

F180_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F180.0 (StatExplore v1.8.0): predeclared F180 rules from f180_rules.py: v180_* stages, the SX-ACC-1.8.0-1 acceptance
# rule (the SEALED SX-ACC-1.7.1-1 contract unchanged + X180). Root rule, contained stage loop and sealing are unchanged.
# ======================================================================================================================
PREDECESSOR = '1.0.0-F171.0'
WS180 = _R.WS180
V180_STAGES = list(_R.V180_STAGES)


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.8.0-1: the sealed SX-ACC-1.7.1-1 unchanged + exactly the new case (f180_rules.NEW_CASE_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)
'''
U = '@@UNBOUND'
V170_BUILD = '3d2316f9c3df75801374d7aa395372003e86a318'
_read, _write = P171._read, P171._write


def _apply(name: str, text: str, tokens, keep=P171.KEEP) -> str:
    for i, k in enumerate(keep):
        text = text.replace(k, f'\0{i}\0')
    for a, b in tokens:
        text = re.sub(a, b.replace('\\', r'\\'), text)
    for i, k in enumerate(keep):
        text = text.replace(f'\0{i}\0', k)
    for a, b, n in PATCHES.get(name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f180: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
        text = text.replace(a, b)
    return text


def _header(src: str, dst: str, text: str) -> str:
    g, old = GENERATED.format(src=src), P171.GENERATED
    P171.GENERATED = g.replace('{', '{{').replace('}', '}}')
    try:
        return P171._header(src, dst, text)
    finally:
        P171.GENERATED = old


def transform_tool(src: str, text: str) -> str:
    text, n = F171_GENERATED.subn('', text, count=1)
    if n != (0 if src in NOT_GENERATED else 1):
        raise SystemExit(f'port_f180: {src}: {n} port_f171 GENERATED line(s)')
    if src in DEV_FILES:
        dst = DEV_FILES[src]
        return _header(src, dst, _apply(dst, text, BLANKET_TOKENS, BLANKET_KEEP))
    dst = TOOL_FILES[src]
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    return text + F180_APPENDIX if dst == 'f180.py' else text


def tool_outputs(fq171: Path = FQ171) -> dict:
    out = {}
    for src, dst in {**TOOL_FILES, **DEV_FILES}.items():
        text, crlf = _read(fq171 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f171_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f171_root / src
        if not p.is_file():
            raise SystemExit(f'port_f180: {src} missing in the assembled F171 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f171_root: Path) -> str:
    out = []
    for files, base, fn, tag in ((RUNNER_FILES, f171_root, transform_runner, 'F171/'), (TOOL_FILES, FQ171, transform_tool, 'fq171/')):
        for src, dst in files.items():
            a = _read(base / src)[0].splitlines(keepends=True)
            out += difflib.unified_diff(a, fn(src, ''.join(a)).splitlines(keepends=True), tag + src, tag.replace('171', '180') + dst)
    return ''.join(out)


def make_binding(b171: dict) -> dict:
    """BINDING_F180.json from the UNBOUND F171 skeleton of the same assembly: layout kept; the v1.8.0 values are predeclared
    (f180_rules); the sealed v1.7.1 values are kept read-only as v171_reference (older references stay)."""
    import f180_rules as R
    b = copy.deepcopy(b171)
    if b.get('runner') != R.PREDECESSOR or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f180: the F171 binding is not the unbound F171 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v171_reference=copy.deepcopy(R.V171_REFERENCE),
             revision_note='1.0.0-F180.0 (2026-12-27): versioned successor of 1.0.0-F171.0 for the v1.8.0 candidate (tools/fq180/port_f180.py); every '
                           'inherited stage, roster, assertion, tolerance and negative control kept; v180_* source stages, q2_v180_meta and q2_v180_fix '
                           'added; three R addition libraries; acceptance SX-ACC-1.8.0-1 = sealed SX-ACC-1.7.1-1 + X180; ATA adapter 0.13.0, contract '
                           'unchanged, runtime rule CANDIDATE_INVENTORY_1.8.0; performance and offline REQUIRED, owner-run.',
             placeholder_rule=b171['placeholder_rule'].replace('f171.require_bound', 'f180.require_bound').replace('bind_f171', 'bind_f180')
             .replace('SUMS_F171', 'SUMS_F180'))
    c = b['candidate']
    if c['baseline_build_commit'] != V170_BUILD or not all(c['source_pins'].get(k, '').startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f180: unexpected F171 skeleton (ancestry / source pins)')
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.7.1'],
             source_pins={**c['source_pins'], **R.SOURCE_PINS_NEW}, additional_ancestors=[V170_BUILD] + list(b171['candidate']['additional_ancestors']),
             baseline_note='v1.7.1 build commit ce067660 (sealed F171 binding, released v1.7.1); every earlier released build commit named in '
                           'additional_ancestors must also be an ancestor')
    for k, n in (('source', 'source'), ('portable', 'portable'), ('acceptance_fixtures', 'kit'), ('ata', 'ata')):
        b['inputs'][k] = {'name': R.ARCHIVES[n], 'sha256': U + ': hashes'}
    new = {k: len(v) for k, v in R.NEW_CASE_IDS.items()}
    b['acceptance_kit'].update(
        contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
        inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
        inherited_contract_note='the SEALED contracts/acceptance_f171.json of the F171 binding of the v1.7.1 build ce067660 (listed with this '
                                'SHA-256 in the published v1.7.1 runner manifest RUNNER_SHA256SUMS_F171.txt)',
        inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
        new_case_checks=new, expected_checks=R.INHERITED_CHECKS + sum(new.values()), new_fixture_pins=dict(R.NEW_FIXTURE_PINS),
        checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.8.0-Acceptance-Kit',
        fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.7.1-1 pins (no new substitution)')
    b['ata'].update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
                    runtime_rule=R.ATA_REFERENCE['runtime_rule'], runtime_files_verified=U + ': ata')
    b['runtime_inventory'].update(rule=R.ATA_REFERENCE['runtime_rule'], packages=R.ATA_REFERENCE['packages'])
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f171_sha256')]:
        S[k.replace('_f171_', '_f180_')] = S.pop(k)
    S['file_rules'] = ('f180_rules.suite_stage / suite_groups: every F171 rule unchanged; test_v180_<ws> -> v180_<ws> ('
                       + ' '.join(R.WS180) + ', else v180_other); the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.8.0 build; tools/fq180/mk_suite_of_record_f180.py with ALL THREE addition libraries + check_junit_f180.py)'
    keep = {k: v for k, v in b171['contract_files'].items() if re.fullmatch(r'contracts/acceptance_f1(51|6\d|70)\.json', k)}
    b['contract_files'] = {**keep, R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f180.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v180_rev1.json (PERF180-REV-1)')
    b['offline'].update(contract='contracts/offline_f180.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f171_offline.py', 'f180_offline.py'))
    b['host_path'] = {**b171['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'q1_root_limit': R.root_limit(R.all_planned_stages())[0],
                      'target_root': R.TARGET_ROOT}
    return b


def check() -> list[str]:
    return [dst for dst, data in tool_outputs().items() if not (HERE / dst).is_file() or (HERE / dst).read_bytes() != data]


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == '--check':
        b = check()
        print('port_f180: committed tools equal the port' if not b else f'port_f180: STALE {b}')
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
