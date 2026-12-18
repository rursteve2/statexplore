"""Version port of the qualification runner 1.0.0-F160.0 -> 1.0.0-F161.0 (StatExplore v1.6.1 corrective).

Same method as port_f160.py (F151 -> F160), applied once more on top of it, deterministically and reviewably:
  1. TOKENS: mechanical renames (module / binding / contract file names, runner version, run label, offline rule prefix);
  2. PATCHES: exact-match replacements, each must match EXACTLY the declared number of times (else the port refuses), for
     the v1.6.1 semantics (v161_* stages, pf019, q2_v161_aud160, the sealed SX-ACC-1.6.0-1 contract as the inherited
     one, the short-root refusal);
  3. APPENDIX: F161 sections appended to a module (later definitions override earlier ones in the module namespace).

Two kinds of files:
  * TOOL_FILES: the developer-side F160 tools of tools/fq160 (bind, roster freeze, suite of record, JUnit reconciliation,
    declared-skip proposal, offline round + its PowerShell stage, perf round, launchers). Their F161 counterparts are
    COMMITTED in tools/fq161 and must equal transform_tool(<fq160 file>) byte for byte (tests/test_v161_kit_fq161.py):
    the committed copy is exactly the reviewed mechanical delta, never a hand edit.
  * RUNNER_FILES: the runner modules that port_f160.py produced from the published F151 runner (f160.py, f160_stages.py,
    runner.py, combined.py, ...). mk_runner_f161.py ports them in the assembled folder (as F160 did for F151).
Files reused byte-identical (no port): f160_rules.py (re-exported by f161_rules.py), every inherited F151 / F160 file of
the assembled runner, tools/sx_bench_frozen.py / perf_block.bat / perf_newwl_v160.py / perf_new_block.bat (repository
tools, version-neutral).

    python port_f161.py --check            every committed TOOL_FILES copy equals the port of its fq160 source (exit 0 / 1)
    python port_f161.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f161.py --diff <F160 runner folder> <out.diff>   unified diff F160 -> F161 of the RUNNER_FILES
"""
from __future__ import annotations

import copy
import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ160 = HERE.parent / 'fq160' if (HERE.parent / 'fq160' / 'bind_f160.py').is_file() else HERE   # repository tools/ or a runner folder

TOOL_FILES = {   # tools/fq160 file -> tools/fq161 file (committed, generated)
    'bind_f160.py': 'bind_f161.py', 'roster_freeze.py': 'roster_freeze_f161.py',
    'mk_suite_of_record.py': 'mk_suite_of_record_f161.py', 'check_junit.py': 'check_junit_f161.py',
    'mk_declared_skips.py': 'mk_declared_skips_f161.py', 'f160_offline.py': 'f161_offline.py',
    'offline/SX160_Offline_Firewall.ps1': 'offline/SX161_Offline_Firewall.ps1', 'perf_round_f160.py': 'perf_round_f161.py',
    'Run_Offline_F160.cmd': 'Run_Offline_F161.cmd', 'Run_Performance_F160.bat': 'Run_Performance_F161.bat',
}
RUNNER_FILES = {   # assembled F160 runner file -> F161 file
    'f160.py': 'f161.py', 'f160_stages.py': 'f161_stages.py', 'runner.py': 'runner.py', 'combined.py': 'combined.py',
    'q2_extra.py': 'q2_extra.py', 'b3_extra.py': 'b3_extra.py', 'tools/collect_groups_f160.py': 'tools/collect_groups_f161.py',
    'Run_Combined_Qualification.bat': 'Run_Combined_Qualification.bat', 'Run_Unattended.bat': 'Run_Unattended.bat',
}
TOKENS = [
    ('f160_rules', 'f161_rules'), ('f160_stages', 'f161_stages'), ('f160_offline', 'f161_offline'),
    ('_f160_sha256', '_f161_sha256'), ('perf_round_f160', 'perf_round_f161'), ('collect_groups_f160', 'collect_groups_f161'), ('bind_f160', 'bind_f161'),
    ('import f160', 'import f161'), ('f160.', 'f161.'), ('BINDING_F160', 'BINDING_F161'), ('_f160.json', '_f161.json'),
    ("'1.0.0-F160.0'", "'1.0.0-F161.0'"), ("LABEL='SX_F160'", "LABEL='SX_F161'"), ('SX_F160_', 'SX_F161_'),
    ('Run_Offline_F160', 'Run_Offline_F161'), ('Run_Performance_F160', 'Run_Performance_F161'),
    ('SX160-OFFLINE-', 'SX161-OFFLINE-'), ('SX160_Offline_Firewall', 'SX161_Offline_Firewall'),
    ('SX160 offline qualification', 'SX161 offline qualification'),
    ('StatExplore v1.6.0 offline qualification', 'StatExplore v1.6.1 offline qualification'),
]
TOOL_TOKENS = [   # identity text of the developer tools (docstrings / launcher headers)
    ('StatExplore v1.6.0 qualification runner FQ160 1.0.0-F160.0', 'StatExplore v1.6.1 qualification runner FQ161 1.0.0-F161.0'),
    ('runner 1.0.0-F160.0', 'runner 1.0.0-F161.0'), ('frozen v1.6.0 candidate', 'frozen v1.6.1 candidate'),
    ('pinned v1.6.0 candidate', 'pinned v1.6.1 candidate'),
    ('StatExplore v1.6.0 qualification runner FQ160', 'StatExplore v1.6.1 qualification runner FQ161'),
    ('$StageVersion = "1.0.0-F160.0"', '$StageVersion = "1.0.0-F161.0"'),
    ('the SX160 prefix', 'the SX161 prefix'), ('other SX160 rules', 'other SX161 rules'), ('an SX160 rule', 'an SX161 rule'),
] + TOKENS + [   # the generic developer tools keep their F160 names in the runner folder: F161 copies get a suffix
    ('roster_freeze', 'roster_freeze_f161'), ('mk_suite_of_record', 'mk_suite_of_record_f161'),
    ('mk_declared_skips', 'mk_declared_skips_f161'), ('check_junit', 'check_junit_f161'),
]

PATCHES = {   # F161 file -> [(old, new, count)], applied after the tokens
    # ---------------------------------------------------------------------------------------------- developer tools
    'bind_f161.py': [
        ("    for key, p in (('source', a.source), ('portable', a.portable), ('acceptance_fixtures', a.kit), ('ata', a.ata), ('pf018', a.pf018)):",
         "    for key, p in (('source', a.source), ('portable', a.portable), ('acceptance_fixtures', a.kit), ('ata', a.ata), ('pf018', a.pf018),\n"
         "                   ('pf019', a.pf019)):", 1),
        ("        put(b, f'inputs.{key}.sha256', R.sha(p))",
         "        if key == 'pf019':      # F161: PF v0.19.0 (workstream pf) - refused while its pin is a PLACEHOLDER\n"
         "            need(R.PF019_SHA256 is not None, 'PF v0.19.0 pin is a PLACEHOLDER (f161_rules.PF019_SHA256 is None)', 'UNBOUND_PLACEHOLDER')\n"
         "            need(R.sha(p) == R.PF019_SHA256, f'{p.name} is not the assembled PF v0.19.0 ({R.PF019_SHA256[:12]}...)',\n"
         "                 'ARCHIVE_HASH_MISMATCH')\n"
         "        put(b, f'inputs.{key}.sha256', R.sha(p))", 1),
        ("    h.add_argument('--pf018', type=Path)", "    h.add_argument('--pf018', type=Path); h.add_argument('--pf019', type=Path)", 1),
        ("'the inherited sealed SX-ACC-1.5.1-1 contract file changed'", "'the inherited sealed SX-ACC-1.6.0-1 contract file changed'", 1),
        ("is not an F160 binding'", "is not an F161 binding'", 1),
        ("Q2_SUITES = {   # predeclared file selections of the two Q2-only v1.6 stages (substrings of tests/test_v160_*.py names)\n"
         "    'q2_v160_adversarial': ('refus', 'leakage', 'adverse', 'boundary', 'privacy_gate'),\n"
         "    'q2_v160_independent_seeds': ('calibrat', 'power_engine', 'efa_rng', 'mi_pmm'),\n}",
         "Q2_SUITES = R.Q2_SUITES   # F161: + q2_v161_aud160 (f161_rules.Q2_SUITES / Q2_SUITE_STAGES)", 1),
        ("        files = {f: R.sha(src / f) for st in R.V160_STAGES for f in col[st]['files'] if any(p in f for p in pats)}\n"
         "        ids = [n for st in R.V160_STAGES for n in col[st]['canonical'] if n.split('::', 1)[0] in files]\n"
         "        suites['suites'][q] = {'file_rule': 'tests/test_v160_*{' + ','.join(pats) + '}* (predeclared Q2 repeat selection)', 'tests': len(ids),",
         "        stq = R.Q2_SUITE_STAGES[q]\n"
         "        files = {f: R.sha(src / f) for st in stq for f in col[st]['files'] if any(p in f for p in pats)}\n"
         "        ids = [n for st in stq for n in col[st]['canonical'] if n.split('::', 1)[0] in files]\n"
         "        suites['suites'][q] = {'file_rule': 'tests/test_v' + stq[0][1:4] + '_*{' + ','.join(pats) + '}* (predeclared Q2 repeat selection)', 'tests': len(ids),", 1),
        ("    import mk_runner\n", "    import mk_runner_f161 as mk_runner\n", 1),
    ],
    'roster_freeze_f161.py': [
        ("    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith('v160_')\n"
         "                       and s[5:] not in R.PENDING_WS160 and s != 'v160_other']",
         "    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith(('v160_', 'v161_'))\n"
         "                       and s[5:] not in R.PENDING_WS160 + R.PENDING_WS161 and s not in ('v160_other', 'v161_other')]", 1),
    ],
    'mk_suite_of_record_f161.py': [
        ("'rem StatExplore v1.6.0 suite of record (runner 1.0.0-F161.0)", "'rem StatExplore v1.6.1 suite of record (runner 1.0.0-F161.0)", 1),
        ("'the roster is not a clean frozen F160 roster'", "'the roster is not a clean frozen F161 roster'", 1),
    ],
    # ---------------------------------------------------------------------------------------------- runner modules
    'f161.py': [
        ('"""StatExplore v1.6.0 Final Qualification runner 1.0.0-F160.0 (port of 1.0.0-F151.0, tools/fq160/port_f161.py):',
         '"""StatExplore v1.6.1 Final Qualification runner 1.0.0-F161.0 (port of 1.0.0-F160.0 by tools/fq161/port_f161.py, itself '
         'the port of 1.0.0-F151.0 by tools/fq160/port_f160.py):', 1),
    ],
    'f161_stages.py': [
        ("SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES",
         "V161_STAGES = f161.V161_STAGES                 # F161 new: v161_<ws> (f161_rules.WS161) + v161_other\n"
         "SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES", 1),
        ("Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds')",
         "Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds', 'q2_v161_aud160')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = [f161._R.REPLACED_STAGES.get(s, s) for s in Q1_NEW] + list(f161._R.Q1_NEW_F161)   # F161: pf019 for pf018; v161_*\n"
         "Q2_NEW = [f161._R.REPLACED_STAGES.get(s, s) for s in Q2_NEW] + list(f161._R.Q2_NEW_F161)   # F161: pf019 for pf018; q2_v161_aud160\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
        ("    if name == 'pf018':\n        return pf018(c, d)",
         "    if name == 'pf018':\n        return pf018(c, d)\n    if name == 'pf019':\n        return pf019(c, d)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.6.0 final-candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.6.1 corrective-candidate Windows session; no acceptance verdict'", 1),
        ("require(not sys.flags.optimize and sys.version_info>=(3,11),'Python 3.11+ required');",
         "require(not sys.flags.optimize and sys.version_info>=(3,11),'Python 3.11+ required');"
         "require(f161.root_length_problem(ROOT) is None,str(f161.root_length_problem(ROOT)));", 1),
    ],
}
GENERATED = 'GENERATED by tools/fq161/port_f161.py from tools/fq160/{src} (F160 -> F161 token port + patches); do not edit'

F161_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F161.0 (StatExplore v1.6.1 corrective): predeclared F161 rules from f161_rules.py (which re-exports the unchanged
# f160_rules.py) override the F160 definitions above: v161_* stages, the SX-ACC-1.6.1-1 acceptance rule (the SEALED
# SX-ACC-1.6.0-1 contract unchanged + X161), PF v0.19.0 placeholder, the short-root refusal, perf / offline REQUIRED.
# ======================================================================================================================
import f161_rules as _R

PREDECESSOR = '1.0.0-F160.0'
WS161 = _R.WS161
V161_STAGES = list(_R.V161_STAGES)
SOURCE_STAGES = list(_R.SOURCE_STAGES)
INHERITED_CONTRACT_FILE = _R.INHERITED_ACCEPTANCE_FILE     # the SEALED SX-ACC-1.6.0-1 contract of the v1.6.0 binding
NEW_CASES = list(_R.NEW_CASES)
NEW_CASE_IDS = {k: list(v) for k, v in _R.NEW_CASE_IDS.items()}
ROOT_MAX_CHARS = _R.ROOT_MAX_CHARS


def root_length_problem(root=None):
    return _R.root_length_problem(ROOT if root is None else root)


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.6.1-1: the sealed SX-ACC-1.6.0-1 unchanged + exactly X161 (f161_rules.X161_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)


def perf_deferred(binding=None) -> bool:
    """F161: performance is REQUIRED and run by the owner (OWN-160-03 / -12 / -20 / -21, OWN-161-02); a deferral
    disposition in an F161 binding is malformed."""
    b = B if binding is None else binding
    if ((b.get('perf') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F161: performance cannot be deferred (REQUIRED, owner-run; G4 PENDING_OWNER until it exists)')
    return False


def offline_deferred(binding=None) -> bool:
    """F161: the offline round is REQUIRED and run by the owner (OWN-160-02, OWN-161-02)."""
    b = B if binding is None else binding
    if ((b.get('offline') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F161: the offline round cannot be deferred (REQUIRED, owner-run)')
    return False
'''
STAGES_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F161.0 new stages (predeclared in contracts/stage_inventory_f161.json)
# ======================================================================================================================
def pf019(c, d):
    """PF v0.19.0 (workstream pf: PF121 / PF128 / PF130 practical fill, OWN-161-01; replaces the inherited pf018 stage):
    the archive identity against f161_rules.PF019_SHA256 and inputs.pf019, its complete manifest SHA256SUMS_v0190.txt
    (every member but the manifest itself listed and equal, nothing extra), every v0.18.0 member byte-identical
    (SHA256SUMS_v0180.txt), and the campaign inventory's reference-rerun statuses (each in PF019_RERUN_ACCEPTED, PF130
    PENDING_CANDIDATE until bound). Outcome REVIEW at best: a reference re-run is not an application PASS, and the
    inventory alone never gives PASS."""
    import hashlib as _h
    import io as _io
    import zipfile as _z
    R_ = f161._R
    pin = (f161.B['inputs'].get('pf019') or {}).get('sha256')
    if R_.PF019_SHA256 is None or pin is None or f161.is_unbound(pin):
        return {'status': 'BLOCKED', 'scope': 'PF v0.19.0',
                'reason': 'PF v0.19.0 pin is a PLACEHOLDER (f161_rules.PF019_SHA256 / inputs.pf019 not bound)'}
    if pin != R_.PF019_SHA256:
        return {'status': 'FAIL', 'scope': 'PF v0.19.0', 'reason': 'inputs.pf019 differs from the predeclared PF019_SHA256'}
    arc = c['found'].get('pf019')
    if arc is None:
        return {'status': 'BLOCKED', 'scope': 'PF v0.19.0', 'reason': 'PF v0.19.0 archive not found in the inputs folder'}
    f161.verify_archive(arc, pin, 'PF v0.19.0')
    problems, root = [], R_.PF019_ROOT + '/'
    with _z.ZipFile(arc) as z:
        names = {n for n in z.namelist() if not n.endswith('/')}
        def sums(member):
            out = {}
            for ln in z.read(root + member).decode('utf-8').splitlines():
                if ln.strip():
                    h, _s, rel = ln.partition('  ')
                    out[rel.strip()] = h.strip()
            return out
        full = sums(R_.PF019_MANIFEST)
        want = {n[len(root):] for n in names if n.startswith(root)} - {R_.PF019_MANIFEST}
        if set(full) != want or len(names) != len(want) + 1:
            problems.append(f'manifest: {len(set(full) - want)} listed but absent, {len(want - set(full))} present but unlisted')
        bad = [r for r, h in full.items() if root + r in names and _h.sha256(z.read(root + r)).hexdigest() != h]
        if bad:
            problems.append(f'manifest: {len(bad)} member(s) differ, e.g. {bad[:3]}')
        parent = sums(R_.PF019_PARENT_MANIFEST)
        pbad = [r for r, h in parent.items() if full.get(r) != h]
        if not parent or pbad:
            problems.append(f'v0.18.0 parent: {len(pbad)} of {len(parent)} member(s) not byte-identical, e.g. {pbad[:3]}')
        rows = list(csv.DictReader(_io.StringIO(z.read(root + R_.PF019_INVENTORY).decode('utf-8'))))
    counts = collections.Counter(r['reference_rerun_status'] for r in rows)
    off = [f"{r['pf']}/{r['folder']}={r['reference_rerun_status']}" for r in rows
           if r['reference_rerun_status'] not in R_.PF019_RERUN_ACCEPTED]
    pend = {r['pf']: r['status'] for r in rows if r['pf'] in R_.PF019_PENDING}
    if off:
        problems.append(f'inventory: reference re-run status not accepted: {off[:5]}')
    if pend != R_.PF019_PENDING:
        problems.append(f'inventory: pending campaigns {pend} differ from {R_.PF019_PENDING}')
    r.dump(d / 'pf019.json', {'archive': Path(arc).name, 'sha256': pin, 'manifest_members': len(full),
                              'parent_members': len(parent), 'inventory_rows': len(rows),
                              'reference_rerun_status': dict(counts), 'pending': pend, 'problems': problems})
    if problems:
        return {'status': 'FAIL', 'scope': 'PF v0.19.0', 'reason': '; '.join(problems)}
    return {'status': REVIEW, 'scope': f'PF v0.19.0 archive identity, complete manifest ({len(full)} members), {len(parent)} '
                                       f'v0.18.0 members byte-identical, {len(rows)} inventory rows '
                                       f'{dict(counts)}; PF130 PENDING_CANDIDATE; reference re-runs are not application '
                                       f'PASS (comparator re-execution reviewed with the PF acceptance addendum)'}
'''

U = '@@UNBOUND'
V151_BUILD = '2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15'


def _apply(name: str, text: str, tokens) -> str:
    for a, b in tokens:
        text = text.replace(a, b)
    for a, b, n in PATCHES.get(name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f161: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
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
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    if dst == 'f161.py':
        text += F161_APPENDIX
    if dst == 'f161_stages.py':
        text += STAGES_APPENDIX
    return text


def _read(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    return raw.decode('utf-8').replace('\r\n', '\n'), b'\r\n' in raw


def _write(p: Path, text: str, crlf: bool) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))


def tool_outputs(fq160: Path = FQ160) -> dict:
    """{fq161 relative path: (bytes)} of every generated developer tool."""
    out = {}
    for src, dst in TOOL_FILES.items():
        text, crlf = _read(fq160 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f160_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f160_root / src
        if not p.is_file():
            raise SystemExit(f'port_f161: {src} missing in the assembled F160 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f160_root: Path) -> str:
    out = []
    for src, dst in RUNNER_FILES.items():
        a = _read(f160_root / src)[0].splitlines(keepends=True)
        b = transform_runner(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'F160/' + src, 'F161/' + dst)
    for src, dst in TOOL_FILES.items():
        a = _read(FQ160 / src)[0].splitlines(keepends=True)
        b = transform_tool(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'fq160/' + src, 'fq161/' + dst)
    return ''.join(out)


def make_binding(b160: dict) -> dict:
    """BINDING_F161.json from the UNBOUND F160 skeleton of the same assembly (port_f160.make_binding over the published
    F151 binding): the layout every inherited stage reads is kept; the v1.6.1 values are predeclared (f161_rules); the
    sealed v1.6.0 values are kept read-only as v160_reference; PF v0.19.0 is an explicit placeholder (None, not
    '@@UNBOUND', so the rounds can run and the pf019 stage alone is BLOCKED until the pin exists)."""
    import f161_rules as R
    b = copy.deepcopy(b160)
    if b.get('runner') != '1.0.0-F160.0' or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f161: the F160 binding is not the unbound F160 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v160_reference=copy.deepcopy(R.V160_REFERENCE),
             revision_note='1.0.0-F161.0 (2026-12-17): versioned successor of 1.0.0-F160.0 for the v1.6.1 corrective candidate '
                           '(tools/fq161/port_f161.py); every inherited stage, roster, assertion, tolerance and negative control '
                           'kept; v161_* source stages, pf019 (placeholder) and q2_v161_aud160 added; acceptance SX-ACC-1.6.1-1 = '
                           'sealed SX-ACC-1.6.0-1 + X161; ATA adapter 0.11.1; performance and offline REQUIRED, owner-run.',
             placeholder_rule='Every value that starts with @@UNBOUND is a placeholder. f161.require_bound() refuses every real '
                              'stage while a value it depends on is unbound. inputs.pf019.sha256 = null is the declared PF v0.19.0 '
                              'PLACEHOLDER (bound by `bind_f161.py hashes --pf019` once f161_rules.PF019_SHA256 exists); the pf019 '
                              'stage is BLOCKED while it is null.')
    c = b['candidate']
    if b160['candidate']['baseline_build_commit'] != V151_BUILD or not all(
            c['source_pins'][k].startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f161: unexpected F160 skeleton (ancestry / source pins)')
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.6.0'],
             additional_ancestors=[V151_BUILD] + list(b160['candidate']['additional_ancestors']),
             baseline_note='v1.6.0 build commit 3b4309b (sealed F160 binding, released v1.6.0); v1.5.1 2d8f5fd, v1.5.0 241076d and '
                           'v1.4.0 fa919a9 must also be ancestors')
    for k, n in (('source', R.ARCHIVES['source']), ('portable', R.ARCHIVES['portable']), ('acceptance_fixtures', R.ARCHIVES['kit']), ('ata', R.ARCHIVES['ata'])):
        b['inputs'][k] = {'name': n, 'sha256': U + ': hashes'}
    b['inputs']['pf019'] = ({'name': R.ARCHIVES['pf019'], 'sha256': U + ': hashes --pf019'} if R.PF019_SHA256 else
                            {'name': R.ARCHIVES['pf019'], 'sha256': None,
                             'status': 'PLACEHOLDER: bound when PF v0.19.0 is merged (f161_rules.PF019_SHA256; bind_f161.py hashes --pf019)'})
    K = b['acceptance_kit']
    K.update(contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
             inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
             inherited_contract_note='the SEALED contracts/acceptance_f160.json of the F160 binding of the v1.6.0 build 3b4309b '
                                     '(byte-identical to its regeneration from 3b4309b:src/statexplore/acceptance/contract.py)',
             inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
             new_case_checks={k: len(v) for k, v in R.NEW_CASE_IDS.items()},
             expected_checks=R.INHERITED_CHECKS + sum(len(v) for v in R.NEW_CASE_IDS.values()),
             checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.6.1-Acceptance-Kit',
             fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.6.0-1 pins (no new substitution)')
    A = b['ata']
    A.update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
             runtime_rule=R.ATA_REFERENCE['runtime_rule'])
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f160_sha256')]:
        S[k.replace('_f160_', '_f161_')] = S.pop(k)
    S['file_rules'] = ('f161_rules.suite_stage / suite_groups: v150_* / v151_* / v160_* unchanged; test_v161_<ws> -> v161_<ws> '
                       '(' + ' '.join(R.WS161) + ', else v161_other); the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.6.1 build; tools/fq161/mk_suite_of_record_f161.py + check_junit_f161.py)'
    b['contract_files'] = {'contracts/acceptance_f151.json': b160['contract_files']['contracts/acceptance_f151.json'],
                           R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f161.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v161_rev1.json (PERF161-REV-1)')
    b['offline'].update(contract='contracts/offline_f161.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f160_offline.py', 'f161_offline.py'))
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
        print('port_f161: committed tools equal the port' if not b else f'port_f161: STALE {b}')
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
