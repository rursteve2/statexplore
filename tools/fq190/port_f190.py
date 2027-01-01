"""Version port of the qualification runner 1.0.0-F181.0 -> 1.0.0-F190.0 (StatExplore v1.9.0), the method of port_f181.py once more:
token renames, exact-count patches (a patch that does not match exactly refuses the port) and a short appendix to f190.py. The
machinery is port_f181.py / port_f171.py (unchanged); only the tables below are new.

    python port_f190.py --check            every committed copy equals the port of its fq181 source (exit 0 / 1)
    python port_f190.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f190.py --diff <F181 runner folder> <out.diff>
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ181 = HERE.parent / 'fq181' if (HERE.parent / 'fq181' / 'bind_f181.py').is_file() else HERE   # repository tools/ or a runner folder
sys.path.insert(0, str(FQ181))
import port_f181 as P181  # noqa: E402

P171 = P181.P171
_up = lambda n: n.replace('f181', 'f190').replace('F181', 'F190').replace('SX181', 'SX190')      # noqa: E731
TOOL_FILES = {v: _up(v) for v in P181.TOOL_FILES.values()}
DEV_FILES = {v: _up(v) for v in P181.DEV_FILES.values()}
BLANKET = set(DEV_FILES.values())
RUNNER_FILES = {v: _up(v) for v in P181.RUNNER_FILES.values()}


def _shift(p: str) -> str:
    """A pattern or replacement of port_f181.py (F180 -> F181) one version further (F181 -> F190)."""
    for a, b in (('181', '\0'), ('180', '181'), ('\0', '190'), ('v1.8.1', '\1'), (r'v1\.8\.0', r'v1\.8\.1'), ('v1.8.0', 'v1.8.1'), ('\1', 'v1.9.0')):
        p = p.replace(a, b)
    return p


TOKENS = [(_shift(a), _shift(b)) for a, b in P181.TOKENS]
TOOL_TOKENS = [(_shift(a), _shift(b)) for a, b in P181.TOOL_TOKENS]
BLANKET_TOKENS = [(r'SX181', 'SX190'), (r'sx181', 'sx190'), (r'PERF181', 'PERF190'), (r'F181', 'F190'), (r'f181', 'f190'), (r'fq181', 'fq190'),
                  (r'v181', 'v190'), (r'art181', 'art190'), (r'1\.8\.1', '1.9.0')]
KEEP = P171.KEEP
BLANKET_KEEP = P181.BLANKET_KEEP + ('OWN-190-',)

PATCHES = {   # F190 file -> [(old, new, count)], applied after the tokens
    'bind_f190.py': [
        ("'the inherited sealed SX-ACC-1.8.0-1 contract file changed'", "'the inherited sealed SX-ACC-1.8.1-1 contract file changed'", 1),
        ("is not an F181 binding'", "is not an F190 binding'", 1),
        ("F181: + q2_v181_audit (", "F181: + q2_v181_audit; F190: + q2_v190_reference (", 1),
    ],
    'roster_freeze_f190.py': [
        ("'v180_', 'v181_'))", "'v180_', 'v181_', 'v190_'))", 1),
        ("+ R.PENDING_WS181\n", "+ R.PENDING_WS181 + R.PENDING_WS190\n", 1),
        ("'v181_other')]", "'v181_other', 'v190_other')]", 1),
    ],
    'mk_declared_skips_f190.py': [
        ("'tests/test_v180_', 'tests/test_v181_'))", "'tests/test_v180_', 'tests/test_v181_', 'tests/test_v190_'))", 1),
    ],
    'mk_suite_of_record_f190.py': [
        ("'rem StatExplore v1.8.1 suite of record", "'rem StatExplore v1.9.0 suite of record", 1),
        ("'the roster is not a clean frozen F181 roster'", "'the roster is not a clean frozen F190 roster'", 1),
        ("# F180: exactly the v1.6.0, v1.7.0 and v1.8.0 additions are required (a missing one would drop GLMMadaptive, lavaan or metafor)",
         "# F190: exactly the v1.6.0, v1.7.0, v1.8.0 and v1.9.0 additions are required (a missing one would drop GLMMadaptive, lavaan, metafor or pscl)", 1),
        ("F180: give it THREE times, '\n                   'the v1.6.0, v1.7.0 and v1.8.0 additions (targets of r/library_v160, r/library_v170, r/library_v180), in this order')",
         "F190: give it FOUR times, '\n                   'the v1.6.0, v1.7.0, v1.8.0 and v1.9.0 additions (targets of r/library_v160, r/library_v170, r/library_v180, r/library_v190), in this order')", 1),
    ],
    'mk_offline_rehearsal_f190.py': [
        ("REHEARSAL contract of the F181 offline round", "REHEARSAL contract of the F190 offline round", 1),
        ("The F181 offline contract", "The F190 offline contract", 1), ("= the F181 PowerShell stage", "= the F190 PowerShell stage", 1),
        ("\nv1.8.1 candidate (no pass", "\nv1.9.0 candidate (no pass", 1), ("never a v1.8.1 G4 result", "never a v1.9.0 G4 result", 1),
        ("meta_page and aud180_corrections topics removed (the v1.6.3 kit has none of S170, X171, X180, P180, X181)",
         "meta_page, aud180_corrections and time_counts_accuracy topics removed (the v1.6.3 kit has none of S170, X171, X180, P180, X181, X190)", 1),
        ("'meta_page', 'aud180_corrections')}", "'meta_page', 'aud180_corrections', 'time_counts_accuracy')}", 1),
        ("'sem_preflight_aud170', 'meta_analysis')}", "'sem_preflight_aud170', 'meta_analysis', 'time_counts_accuracy')}", 1),
    ],
    'mk_owner_bundle_f190.py': [
        ('Successor of\ntools/fq180/mk_owner_bundle_f180.py (unchanged), one version further.',
         'Successor of\ntools/fq181/mk_owner_bundle_f181.py (unchanged), one version further.', 1),
    ],
    'f190.py': [
        ('"""StatExplore v1.8.1 Final Qualification runner 1.0.0-F181.0 (port of 1.0.0-F180.0 by tools/fq181/port_f181.py; ',
         '"""StatExplore v1.9.0 Final Qualification runner 1.0.0-F190.0 (port of 1.0.0-F181.0 by tools/fq190/port_f190.py; '
         '1.0.0-F181.0 is the port of 1.0.0-F180.0 by tools/fq181/port_f181.py; ', 1),
    ],
    'f190_stages.py': [
        ("+ V181_STAGES", "+ V181_STAGES + V190_STAGES", 1),
        ("V181_STAGES = f190.V181_STAGES ", "V190_STAGES = f190.V190_STAGES                 # F190 new: v190_<ws> (f190_rules.WS190) + v190_other\nV181_STAGES = f190.V181_STAGES ", 1),
        ("'q2_v180_fix', 'q2_v181_audit')", "'q2_v180_fix', 'q2_v181_audit', 'q2_v190_reference')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = Q1_NEW + list(f190._R.Q1_NEW_F190)     # F190: v190_*\n"
         "Q2_NEW = Q2_NEW + list(f190._R.Q2_NEW_F190)     # F190: q2_v190_reference\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.8.1 corrective-candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.9.0 candidate Windows session; no acceptance verdict'", 1),
    ],
}
GENERATED = 'GENERATED by tools/fq190/port_f190.py from tools/fq181/{src} (F181 -> F190 token port + patches); do not edit'
F181_GENERATED = re.compile(r'^(#|rem) GENERATED by tools/fq181/port_f181\.py from tools/fq180/\S+ \(F180 -> F181 token port \+ patches\); do not edit\r?\n', re.M)
NOT_GENERATED = ()                                       # every ported tool of fq181 is generated

F190_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F190.0 (StatExplore v1.9.0): predeclared F190 rules from f190_rules.py: v190_* stages, the SX-ACC-1.9.0-1 acceptance
# rule (the SEALED SX-ACC-1.8.1-1 contract unchanged + X190). Root rule, contained stage loop and sealing are unchanged.
# ======================================================================================================================
PREDECESSOR = '1.0.0-F181.0'
WS190 = _R.WS190
V190_STAGES = list(_R.V190_STAGES)


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.9.0-1: the sealed SX-ACC-1.8.1-1 unchanged + exactly the new case (f190_rules.NEW_CASE_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)
'''
U = '@@UNBOUND'
V180_BUILD = 'e94dbf2e511112e0f571900303e607ea3c8c30d4'
_read, _write = P171._read, P171._write


def _apply(name: str, text: str, tokens, keep=KEEP) -> str:
    for i, k in enumerate(keep):
        text = text.replace(k, f'\0{i}\0')
    for a, b in tokens:
        text = re.sub(a, b.replace('\\', r'\\'), text)
    for i, k in enumerate(keep):
        text = text.replace(f'\0{i}\0', k)
    for a, b, n in PATCHES.get(name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f190: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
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
    text, n = F181_GENERATED.subn('', text, count=1)
    if n != (0 if src in NOT_GENERATED else 1):
        raise SystemExit(f'port_f190: {src}: {n} port_f181 GENERATED line(s)')
    if src in DEV_FILES:
        dst = DEV_FILES[src]
        return _header(src, dst, _apply(dst, text, BLANKET_TOKENS, BLANKET_KEEP))
    dst = TOOL_FILES[src]
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    return text + F190_APPENDIX if dst == 'f190.py' else text


def tool_outputs(fq181: Path = FQ181) -> dict:
    out = {}
    for src, dst in {**TOOL_FILES, **DEV_FILES}.items():
        text, crlf = _read(fq181 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f181_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f181_root / src
        if not p.is_file():
            raise SystemExit(f'port_f190: {src} missing in the assembled F181 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f181_root: Path) -> str:
    out = []
    for files, base, fn, tag in ((RUNNER_FILES, f181_root, transform_runner, 'F181/'), (TOOL_FILES, FQ181, transform_tool, 'fq181/')):
        for src, dst in files.items():
            a = _read(base / src)[0].splitlines(keepends=True)
            out += difflib.unified_diff(a, fn(src, ''.join(a)).splitlines(keepends=True), tag + src, tag.replace('181', '190') + dst)
    return ''.join(out)


def make_binding(b181: dict) -> dict:
    """BINDING_F190.json from the UNBOUND F181 skeleton of the same assembly: layout kept; the v1.9.0 values are predeclared
    (f190_rules); the sealed v1.8.1 values are kept read-only as v181_reference (older references stay)."""
    import f190_rules as R
    b = copy.deepcopy(b181)
    if b.get('runner') != R.PREDECESSOR or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f190: the F181 binding is not the unbound F181 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v181_reference=copy.deepcopy(R.V181_REFERENCE),
             revision_note='1.0.0-F190.0 (2027-01-01): versioned successor of 1.0.0-F181.0 for the v1.9.0 candidate (tools/fq190/port_f190.py); every '
                           'inherited stage, roster, assertion, tolerance and negative control kept; v190_* source stages and q2_v190_reference added; '
                           'four R addition libraries; acceptance SX-ACC-1.9.0-1 = sealed SX-ACC-1.8.1-1 + X190; ATA adapter 0.14.0, contract '
                           'unchanged, runtime rule CANDIDATE_INVENTORY_1.9.0; performance and offline REQUIRED, owner-run.',
             placeholder_rule=b181['placeholder_rule'].replace('f181.require_bound', 'f190.require_bound').replace('bind_f181', 'bind_f190')
             .replace('SUMS_F181', 'SUMS_F190'))
    c = b['candidate']
    if c['baseline_build_commit'] != V180_BUILD or not all(c['source_pins'].get(k, '').startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f190: unexpected F181 skeleton (ancestry / source pins)')
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.8.1'],
             source_pins={**c['source_pins'], **R.SOURCE_PINS_NEW}, additional_ancestors=[V180_BUILD] + list(b181['candidate']['additional_ancestors']),
             baseline_note='v1.8.1 build commit d0d2b185 (sealed F181 binding, released v1.8.1); every earlier released build commit named in '
                           'additional_ancestors must also be an ancestor')
    for k, n in (('source', 'source'), ('portable', 'portable'), ('acceptance_fixtures', 'kit'), ('ata', 'ata')):
        b['inputs'][k] = {'name': R.ARCHIVES[n], 'sha256': U + ': hashes'}
    new = {k: len(v) for k, v in R.NEW_CASE_IDS.items()}
    b['acceptance_kit'].update(
        contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
        inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
        inherited_contract_note='the SEALED contracts/acceptance_f181.json of the F181 binding of the v1.8.1 build d0d2b185 (listed with this '
                                'SHA-256 in the published v1.8.1 runner manifest RUNNER_SHA256SUMS_F181.txt)',
        inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
        new_case_checks=new, expected_checks=R.INHERITED_CHECKS + sum(new.values()), new_fixture_pins=dict(R.NEW_FIXTURE_PINS),
        checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.9.0-Acceptance-Kit',
        fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.8.1-1 pins (no new substitution)')
    b['ata'].update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
                    runtime_rule=R.ATA_REFERENCE['runtime_rule'], runtime_files_verified=U + ': ata')
    b['runtime_inventory'].update(rule=R.ATA_REFERENCE['runtime_rule'], packages=R.ATA_REFERENCE['packages'])
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f181_sha256')]:
        S[k.replace('_f181_', '_f190_')] = S.pop(k)
    S['file_rules'] = ('f190_rules.suite_stage / suite_groups: every F181 rule unchanged; test_v190_<ws> -> v190_<ws> ('
                       + ' '.join(R.WS190) + ', else v190_other); the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.9.0 build; tools/fq190/mk_suite_of_record_f190.py with ALL FOUR addition libraries + check_junit_f190.py)'
    keep = {k: v for k, v in b181['contract_files'].items() if re.fullmatch(r'contracts/acceptance_f1(51|6\d|7\d|80)\.json', k)}
    b['contract_files'] = {**keep, R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f190.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v190_rev1.json (PERF190-REV-1)')
    b['offline'].update(contract='contracts/offline_f190.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f181_offline.py', 'f190_offline.py'))
    b['host_path'] = {**b181['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'q1_root_limit': R.root_limit(R.all_planned_stages())[0],
                      'target_root': R.TARGET_ROOT}
    return b


def check() -> list[str]:
    return [dst for dst, data in tool_outputs().items() if not (HERE / dst).is_file() or (HERE / dst).read_bytes() != data]


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == '--check':
        b = check()
        print('port_f190: committed tools equal the port' if not b else f'port_f190: STALE {b}')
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
