"""Version port of the qualification runner 1.0.0-F180.0 -> 1.0.0-F181.0 (StatExplore v1.8.1), the method of port_f180.py once more:
token renames, exact-count patches (a patch that does not match exactly refuses the port) and a short appendix to f181.py. The
machinery is port_f180.py / port_f171.py (unchanged); only the tables below are new.

    python port_f181.py --check            every committed copy equals the port of its fq180 source (exit 0 / 1)
    python port_f181.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f181.py --diff <F180 runner folder> <out.diff>
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ180 = HERE.parent / 'fq180' if (HERE.parent / 'fq180' / 'bind_f180.py').is_file() else HERE   # repository tools/ or a runner folder
sys.path.insert(0, str(FQ180))
import port_f180 as P180  # noqa: E402

P171 = P180.P171
_up = lambda n: n.replace('f180', 'f181').replace('F180', 'F181').replace('SX180', 'SX181')      # noqa: E731
TOOL_FILES = {v: _up(v) for v in [*P180.TOOL_FILES.values(), 'mk_offline_rehearsal_f180.py']}
DEV_FILES = {v: _up(v) for v in P180.DEV_FILES.values()}
BLANKET = set(DEV_FILES.values())
RUNNER_FILES = {v: _up(v) for v in P180.RUNNER_FILES.values()}


def _shift(p: str) -> str:
    """A pattern or replacement of port_f180.py (F171 -> F180) one version further (F180 -> F181)."""
    for a, b in (('180', '\0'), ('171', '180'), ('\0', '181'), ('v1.8.0', '\1'), (r'v1\.7\.1', r'v1\.8\.0'), ('v1.7.1', 'v1.8.0'), ('\1', 'v1.8.1')):
        p = p.replace(a, b)
    return p


TOKENS = [(_shift(a), _shift(b)) for a, b in P180.TOKENS]
TOOL_TOKENS = [(_shift(a), _shift(b)) for a, b in P180.TOOL_TOKENS] + [(r'mk_offline_rehearsal_f180', 'mk_offline_rehearsal_f181')]
BLANKET_TOKENS = [(r'SX180', 'SX181'), (r'sx180', 'sx181'), (r'PERF180', 'PERF181'), (r'F180', 'F181'), (r'f180', 'f181'), (r'fq180', 'fq181'),
                  (r'v180', 'v181'), (r'art180', 'art181'), (r'1\.8\.0', '1.8.1')]
KEEP = P171.KEEP
BLANKET_KEEP = P180.BLANKET_KEEP + ('OWN-181-',)

PATCHES = {   # F181 file -> [(old, new, count)], applied after the tokens
    'bind_f181.py': [
        ("'the inherited sealed SX-ACC-1.7.1-1 contract file changed'", "'the inherited sealed SX-ACC-1.8.0-1 contract file changed'", 1),
        ("is not an F180 binding'", "is not an F181 binding'", 1),
        ("q2_v180_meta, q2_v180_fix (", "q2_v180_meta, q2_v180_fix; F181: + q2_v181_audit (", 1),
    ],
    'roster_freeze_f181.py': [
        ("'v171_', 'v180_'))", "'v171_', 'v180_', 'v181_'))", 1),
        ("+ R.PENDING_WS180\n", "+ R.PENDING_WS180 + R.PENDING_WS181\n", 1),
        ("'v180_other')]", "'v180_other', 'v181_other')]", 1),
    ],
    'mk_declared_skips_f181.py': [
        ("'tests/test_v171_', 'tests/test_v180_'))", "'tests/test_v171_', 'tests/test_v180_', 'tests/test_v181_'))", 1),
    ],
    'mk_suite_of_record_f181.py': [
        ("'rem StatExplore v1.8.0 suite of record", "'rem StatExplore v1.8.1 suite of record", 1),
        ("'the roster is not a clean frozen F180 roster'", "'the roster is not a clean frozen F181 roster'", 1),
    ],
    'mk_offline_rehearsal_f181.py': [
        ("REHEARSAL contract of the F180 offline round", "REHEARSAL contract of the F181 offline round", 1),
        ("The F180 offline contract", "The F181 offline contract", 1), ("= the F180 PowerShell stage", "= the F181 PowerShell stage", 1),
        ("\nv1.8.0 candidate (no pass", "\nv1.8.1 candidate (no pass", 1), ("never a v1.8.0 G4 result", "never a v1.8.1 G4 result", 1),
        ("aud170_preflight, meta_analysis and meta_page topics removed (the v1.6.3 kit has none of S170, X171, X180, P180)",
         "aud170_preflight, meta_analysis, meta_page and aud180_corrections topics removed (the v1.6.3 kit has none of S170, X171, X180, P180, X181)", 1),
        ("'meta_analysis', 'meta_page')}", "'meta_analysis', 'meta_page', 'aud180_corrections')}", 1),
    ],
    'mk_owner_bundle_f181.py': [
        ('Successor of\ntools/fq171/mk_owner_bundle_f171.py (unchanged), one version further.',
         'Successor of\ntools/fq180/mk_owner_bundle_f180.py (unchanged), one version further.', 1),
    ],
    'f181.py': [
        ('"""StatExplore v1.8.0 Final Qualification runner 1.0.0-F180.0 (port of 1.0.0-F171.0 by tools/fq180/port_f180.py; ',
         '"""StatExplore v1.8.1 Final Qualification runner 1.0.0-F181.0 (port of 1.0.0-F180.0 by tools/fq181/port_f181.py; '
         '1.0.0-F180.0 is the port of 1.0.0-F171.0 by tools/fq180/port_f180.py; ', 1),
    ],
    'f181_stages.py': [
        ("+ V180_STAGES", "+ V180_STAGES + V181_STAGES", 1),
        ("V180_STAGES = f181.V180_STAGES ", "V181_STAGES = f181.V181_STAGES                 # F181 new: v181_<ws> (f181_rules.WS181) + v181_other\nV180_STAGES = f181.V180_STAGES ", 1),
        ("'q2_v180_meta', 'q2_v180_fix')", "'q2_v180_meta', 'q2_v180_fix', 'q2_v181_audit')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = Q1_NEW + list(f181._R.Q1_NEW_F181)     # F181: v181_*\n"
         "Q2_NEW = Q2_NEW + list(f181._R.Q2_NEW_F181)     # F181: q2_v181_audit\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.8.0 candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.8.1 corrective-candidate Windows session; no acceptance verdict'", 1),
    ],
}
GENERATED = 'GENERATED by tools/fq181/port_f181.py from tools/fq180/{src} (F180 -> F181 token port + patches); do not edit'
F180_GENERATED = re.compile(r'^(#|rem) GENERATED by tools/fq180/port_f180\.py from tools/fq171/\S+ \(F171 -> F180 token port \+ patches\); do not edit\r?\n', re.M)
NOT_GENERATED = ('mk_offline_rehearsal_f180.py',)         # written by hand for F180, ported from here on

F181_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F181.0 (StatExplore v1.8.1): predeclared F181 rules from f181_rules.py: v181_* stages, the SX-ACC-1.8.1-1 acceptance
# rule (the SEALED SX-ACC-1.8.0-1 contract unchanged + X181). Root rule, contained stage loop and sealing are unchanged.
# ======================================================================================================================
PREDECESSOR = '1.0.0-F180.0'
WS181 = _R.WS181
V181_STAGES = list(_R.V181_STAGES)


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.8.1-1: the sealed SX-ACC-1.8.0-1 unchanged + exactly the new case (f181_rules.NEW_CASE_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)
'''
U = '@@UNBOUND'
V171_BUILD = 'ce067660949b6f176dba1c6e7307e3dbba4a9e8f'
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
            raise SystemExit(f'port_f181: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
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
    text, n = F180_GENERATED.subn('', text, count=1)
    if n != (0 if src in NOT_GENERATED else 1):
        raise SystemExit(f'port_f181: {src}: {n} port_f180 GENERATED line(s)')
    if src in DEV_FILES:
        dst = DEV_FILES[src]
        return _header(src, dst, _apply(dst, text, BLANKET_TOKENS, BLANKET_KEEP))
    dst = TOOL_FILES[src]
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    return text + F181_APPENDIX if dst == 'f181.py' else text


def tool_outputs(fq180: Path = FQ180) -> dict:
    out = {}
    for src, dst in {**TOOL_FILES, **DEV_FILES}.items():
        text, crlf = _read(fq180 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f180_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f180_root / src
        if not p.is_file():
            raise SystemExit(f'port_f181: {src} missing in the assembled F180 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f180_root: Path) -> str:
    out = []
    for files, base, fn, tag in ((RUNNER_FILES, f180_root, transform_runner, 'F180/'), (TOOL_FILES, FQ180, transform_tool, 'fq180/')):
        for src, dst in files.items():
            a = _read(base / src)[0].splitlines(keepends=True)
            out += difflib.unified_diff(a, fn(src, ''.join(a)).splitlines(keepends=True), tag + src, tag.replace('180', '181') + dst)
    return ''.join(out)


def make_binding(b180: dict) -> dict:
    """BINDING_F181.json from the UNBOUND F180 skeleton of the same assembly: layout kept; the v1.8.1 values are predeclared
    (f181_rules); the sealed v1.8.0 values are kept read-only as v180_reference (older references stay)."""
    import f181_rules as R
    b = copy.deepcopy(b180)
    if b.get('runner') != R.PREDECESSOR or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f181: the F180 binding is not the unbound F180 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v180_reference=copy.deepcopy(R.V180_REFERENCE),
             revision_note='1.0.0-F181.0 (2026-12-30): versioned successor of 1.0.0-F180.0 for the v1.8.1 corrective candidate (tools/fq181/port_f181.py); '
                           'every inherited stage, roster, assertion, tolerance and negative control kept; v181_* source stages and q2_v181_audit added; '
                           'acceptance SX-ACC-1.8.1-1 = sealed SX-ACC-1.8.0-1 + X181; ATA adapter 0.13.1, contract and runtime rule '
                           'CANDIDATE_INVENTORY_1.8.0 unchanged; performance and offline REQUIRED, owner-run.',
             placeholder_rule=b180['placeholder_rule'].replace('f180.require_bound', 'f181.require_bound').replace('bind_f180', 'bind_f181')
             .replace('SUMS_F180', 'SUMS_F181'))
    c = b['candidate']
    if c['baseline_build_commit'] != V171_BUILD or not all(c['source_pins'].get(k, '').startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f181: unexpected F180 skeleton (ancestry / source pins)')
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.8.0'],
             additional_ancestors=[V171_BUILD] + list(b180['candidate']['additional_ancestors']),
             baseline_note='v1.8.0 build commit e94dbf2e (sealed F180 binding, released v1.8.0); every earlier released build commit named in '
                           'additional_ancestors must also be an ancestor')
    for k, n in (('source', 'source'), ('portable', 'portable'), ('acceptance_fixtures', 'kit'), ('ata', 'ata')):
        b['inputs'][k] = {'name': R.ARCHIVES[n], 'sha256': U + ': hashes'}
    new = {k: len(v) for k, v in R.NEW_CASE_IDS.items()}
    b['acceptance_kit'].update(
        contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
        inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
        inherited_contract_note='the SEALED contracts/acceptance_f180.json of the F180 binding of the v1.8.0 build e94dbf2e (listed with this '
                                'SHA-256 in the published v1.8.0 runner manifest RUNNER_SHA256SUMS_F180.txt)',
        inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
        new_case_checks=new, expected_checks=R.INHERITED_CHECKS + sum(new.values()), new_fixture_pins=dict(R.NEW_FIXTURE_PINS),
        checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.8.1-Acceptance-Kit',
        fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.8.0-1 pins (no new substitution)')
    b['ata'].update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
                    runtime_rule=R.ATA_REFERENCE['runtime_rule'], runtime_files_verified=U + ': ata')
    b['runtime_inventory'].update(rule=R.ATA_REFERENCE['runtime_rule'], packages=R.ATA_REFERENCE['packages'])
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f180_sha256')]:
        S[k.replace('_f180_', '_f181_')] = S.pop(k)
    S['file_rules'] = ('f181_rules.suite_stage / suite_groups: every F180 rule unchanged; test_v181_<ws> -> v181_<ws> ('
                       + ' '.join(R.WS181) + ', else v181_other); the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.8.1 build; tools/fq181/mk_suite_of_record_f181.py with ALL THREE addition libraries + check_junit_f181.py)'
    keep = {k: v for k, v in b180['contract_files'].items() if re.fullmatch(r'contracts/acceptance_f1(51|6\d|7\d)\.json', k)}
    b['contract_files'] = {**keep, R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f181.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v181_rev1.json (PERF181-REV-1)')
    b['offline'].update(contract='contracts/offline_f181.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f180_offline.py', 'f181_offline.py'))
    b['host_path'] = {**b180['host_path'], 'stage_depth': dict(R.STAGE_DEPTH), 'q1_root_limit': R.root_limit(R.all_planned_stages())[0],
                      'target_root': R.TARGET_ROOT}
    return b


def check() -> list[str]:
    return [dst for dst, data in tool_outputs().items() if not (HERE / dst).is_file() or (HERE / dst).read_bytes() != data]


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == '--check':
        b = check()
        print('port_f181: committed tools equal the port' if not b else f'port_f181: STALE {b}')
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
