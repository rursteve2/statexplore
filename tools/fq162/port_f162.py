"""Version port of the qualification runner 1.0.0-F161.0 -> 1.0.0-F162.0 (StatExplore v1.6.2 corrective).

Same method as port_f161.py (F160 -> F161), applied once more on top of it, deterministically and reviewably:
  1. TOKENS: mechanical renames (module / binding / contract file names, runner version, run label, offline rule prefix);
  2. PATCHES: exact-match replacements, each must match EXACTLY the declared number of times (else the port refuses), for
     the v1.6.2 semantics (v162_* stages, q2_v162_aud161, the sealed SX-ACC-1.6.1-1 contract as the inherited one, the
     PF v0.19.1 pin and the PF130 re-bind placeholder, the final runner manifest written after binding + its preflight);
  3. APPENDIX: F162 sections appended to a module (later definitions override earlier ones in the module namespace).

Two kinds of files:
  * TOOL_FILES: the developer-side F161 tools of tools/fq161 (themselves generated from tools/fq160 by port_f161.py).
    Their F162 counterparts are COMMITTED in tools/fq162 and must equal transform_tool(<fq161 file>) byte for byte
    (tests/test_v162_kit_fq162.py): the committed copy is exactly the reviewed mechanical delta, never a hand edit. The
    F161 "GENERATED" header line is replaced by the F162 one (it names both steps).
  * RUNNER_FILES: the runner modules that port_f161.py produced in the assembled F161 runner (f161.py, f161_stages.py,
    runner.py, combined.py, ...). mk_runner_f162.py ports them in the assembled folder (as F161 did for F160).
Files reused byte-identical (no port): f161_rules.py (re-exported by f162_rules.py), f160_rules.py, every inherited F151 /
F160 / F161 file of the assembled runner, the repository perf tools (version-neutral).

    python port_f162.py --check            every committed TOOL_FILES copy equals the port of its fq161 source (exit 0 / 1)
    python port_f162.py --write            regenerate the committed copies (review the git diff afterwards)
    python port_f162.py --diff <F161 runner folder> <out.diff>   unified diff F161 -> F162 of the RUNNER_FILES (+ tools)
"""
from __future__ import annotations

import copy
import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FQ161 = HERE.parent / 'fq161' if (HERE.parent / 'fq161' / 'bind_f161.py').is_file() else HERE   # repository tools/ or a runner folder

TOOL_FILES = {   # tools/fq161 file -> tools/fq162 file (committed, generated)
    'bind_f161.py': 'bind_f162.py', 'roster_freeze_f161.py': 'roster_freeze_f162.py',
    'mk_suite_of_record_f161.py': 'mk_suite_of_record_f162.py', 'check_junit_f161.py': 'check_junit_f162.py',
    'mk_declared_skips_f161.py': 'mk_declared_skips_f162.py', 'f161_offline.py': 'f162_offline.py',
    'offline/SX161_Offline_Firewall.ps1': 'offline/SX162_Offline_Firewall.ps1', 'perf_round_f161.py': 'perf_round_f162.py',
    'Run_Offline_F161.cmd': 'Run_Offline_F162.cmd', 'Run_Performance_F161.bat': 'Run_Performance_F162.bat',
}
RUNNER_FILES = {   # assembled F161 runner file -> F162 file
    'f161.py': 'f162.py', 'f161_stages.py': 'f162_stages.py', 'runner.py': 'runner.py', 'combined.py': 'combined.py',
    'q2_extra.py': 'q2_extra.py', 'b3_extra.py': 'b3_extra.py', 'tools/collect_groups_f161.py': 'tools/collect_groups_f162.py',
    'Run_Combined_Qualification.bat': 'Run_Combined_Qualification.bat', 'Run_Unattended.bat': 'Run_Unattended.bat',
}
TOKENS = [
    ('f161_rules', 'f162_rules'), ('f161_stages', 'f162_stages'), ('f161_offline', 'f162_offline'),
    ('_f161_sha256', '_f162_sha256'), ('perf_round_f161', 'perf_round_f162'), ('collect_groups_f161', 'collect_groups_f162'), ('bind_f161', 'bind_f162'),
    ('import f161', 'import f162'), ('f161.', 'f162.'), ('BINDING_F161', 'BINDING_F162'), ('_f161.json', '_f162.json'),
    ("'1.0.0-F161.0'", "'1.0.0-F162.0'"), ("LABEL='SX_F161'", "LABEL='SX_F162'"), ('SX_F161_', 'SX_F162_'),
    ('Run_Offline_F161', 'Run_Offline_F162'), ('Run_Performance_F161', 'Run_Performance_F162'),
    ('SX161-OFFLINE-', 'SX162-OFFLINE-'), ('SX161_Offline_Firewall', 'SX162_Offline_Firewall'),
    ('SX161 offline qualification', 'SX162 offline qualification'),
    ('StatExplore v1.6.1 offline qualification', 'StatExplore v1.6.2 offline qualification'),
]
TOOL_TOKENS = [   # identity text of the developer tools (docstrings / launcher headers)
    ('StatExplore v1.6.1 qualification runner FQ161 1.0.0-F161.0', 'StatExplore v1.6.2 qualification runner FQ162 1.0.0-F162.0'),
    ('runner 1.0.0-F161.0', 'runner 1.0.0-F162.0'), ('frozen v1.6.1 candidate', 'frozen v1.6.2 candidate'),
    ('pinned v1.6.1 candidate', 'pinned v1.6.2 candidate'),
    ('StatExplore v1.6.1 qualification runner FQ161', 'StatExplore v1.6.2 qualification runner FQ162'),
    ('$StageVersion = "1.0.0-F161.0"', '$StageVersion = "1.0.0-F162.0"'),
    ('the SX161 prefix', 'the SX162 prefix'), ('other SX161 rules', 'other SX162 rules'), ('an SX161 rule', 'an SX162 rule'),
    ('no other SX161 rule', 'no other SX162 rule'),
] + TOKENS + [
    ('roster_freeze_f161', 'roster_freeze_f162'), ('mk_suite_of_record_f161', 'mk_suite_of_record_f162'),
    ('mk_declared_skips_f161', 'mk_declared_skips_f162'), ('check_junit_f161', 'check_junit_f162'), ('mk_runner_f161', 'mk_runner_f162'),
]

# ---------------------------------------------------------------------------------------------- bind: manifest / preflight
BIND_MANIFEST = r'''

def assembly_drift(b) -> list[str]:
    """F162: files of the assembly manifest (history, mk_runner_f162.py) that binding may NOT change, changed or absent."""
    p = ROOT / R.MANIFEST_ASSEMBLY
    if not p.is_file():
        return [f'{R.MANIFEST_ASSEMBLY} missing (assemble the runner with mk_runner_f162.py)']
    rewritten = {BF.name, b['offline']['contract']}          # the only assembled files a bind step rewrites
    out = []
    for ln in p.read_text(encoding='utf-8').splitlines():
        h, _s, rel = ln.partition('  ')
        if ln.strip() and rel not in rewritten and (not (ROOT / rel).is_file() or R.sha(ROOT / rel) != h):
            out.append(f'changed since assembly: {rel}')
    return out


def sealed_problems(b) -> list[str]:
    """Placeholders outside the late owners (perf / evidence), an unbound or unpinned offline contract, a sealed contract
    file that changed after `seal`."""
    out = [f'placeholder: {x}' for x in placeholders(b) if owner(x) not in R.MANIFEST_LATE_OWNERS and x != f'contract_files.{PERF_LATE}']
    off = ROOT / b['offline']['contract']
    if not off.is_file() or open_placeholders(json.loads(off.read_text(encoding='utf-8'))):
        out.append(f'{off.name} is not bound')
    elif b['offline'].get('contract_sha256') != R.sha(off):
        out.append(f'{off.name} differs from offline.contract_sha256')
    for rel, h in b['contract_files'].items():
        if isinstance(h, str) and not h.startswith(MARK) and (not (ROOT / rel).is_file() or R.sha(ROOT / rel) != h):
            out.append(f'{rel} differs from its sealed SHA-256')
    return out


def cmd_manifest(b) -> int:
    """F162 (audit finding: RUNNER_SHA256SUMS_F161.txt was written at assembly, before bind / seal / the offline fill
    rewrote BINDING_F161.json and contracts/offline_f161.json): write the FINAL runner manifest AFTER binding and sealing.
    The assembly manifest stays unchanged as history. Run again after every later bind step (perf, evidence)."""
    probs = sealed_problems(b) + assembly_drift(b)
    need(not probs, f'the runner is not sealed / not the assembled code: {probs[:5]}', 'UNBOUND_PLACEHOLDER')
    (ROOT / R.MANIFEST_FINAL).write_text(R.manifest_text(ROOT), encoding='utf-8', newline='\n')
    left = R.manifest_problems(ROOT)
    need(not left, f'final manifest does not verify: {left[:5]}', 'BINDING_MALFORMED')
    print(f'manifest: {R.MANIFEST_FINAL} written after binding ({len(R.manifest_rows(ROOT))} files; binding {b["binding_status"]}, '
          f'{len(placeholders(b))} late placeholder(s); history {R.MANIFEST_ASSEMBLY} unchanged)')
    return 0


def cmd_preflight(b) -> int:
    """F162 clean preflight (before Q1 / Q2 / a release copy): the final manifest verifies against the folder (every row
    equal, every runner file listed, BINDING_F162.json and the offline contract included), the binding is sealed, the
    sealed contract files are unchanged and nothing but the binding / offline contract changed since assembly."""
    probs = R.manifest_problems(ROOT) + sealed_problems(b) + assembly_drift(b)
    for x in probs:
        print('PREFLIGHT ' + x)
    if probs:
        print(f'PREFLIGHT NOT CLEAN: {len(probs)} problem(s)')
        return 1
    print(f'PREFLIGHT CLEAN: {R.MANIFEST_FINAL} verifies ({len(R.manifest_rows(ROOT))} files; binding {b["binding_status"]})')
    return 0

'''

PATCHES = {   # F162 file -> [(old, new, count)], applied after the tokens
    # ---------------------------------------------------------------------------------------------- developer tools
    'bind_f162.py': [
        ("  hashes      --source Z --portable Z --kit Z --ata Z [--pf018 Z]\n",
         "  hashes      --source Z --portable Z --kit Z --ata Z [--pf018 Z] [--pf019 Z] [--pf0191 Z] [--pf130-v162 Z]\n", 1),
        ("  evidence    --q1 <SX_F162_Q1_*.zip> --after-review\n",
         "  evidence    --q1 <SX_F162_Q1_*.zip> --after-review\n"
         "  manifest    F162: the FINAL runner manifest RUNNER_SHA256SUMS_F162.txt, written AFTER binding / sealing (again after\n"
         "              perf / evidence); the assembly manifest RUNNER_SHA256SUMS_F162_ASSEMBLY.txt stays as history\n"
         "  preflight   F162: clean preflight - the final manifest verifies, binding sealed, nothing changed since assembly\n", 1),
        ("    for key, p in (('source', a.source), ('portable', a.portable), ('acceptance_fixtures', a.kit), ('ata', a.ata), ('pf018', a.pf018),\n"
         "                   ('pf019', a.pf019)):",
         "    for key, p in (('source', a.source), ('portable', a.portable), ('acceptance_fixtures', a.kit), ('ata', a.ata), ('pf018', a.pf018),\n"
         "                   ('pf019', a.pf019), ('pf0191', a.pf0191), ('pf130_v162', a.pf130_v162)):", 1),
        ("        need(p.name == b['inputs'][key]['name'],",
         "        if key == 'pf130_v162':  # F162: PF130 re-bound to the v1.6.2 candidate - refused while its pin is a PLACEHOLDER\n"
         "            need(R.PF130_V162_SHA256 is not None and R.PF130_V162_ARCHIVE is not None, R.PF130_V162_STATUS, 'UNBOUND_PLACEHOLDER')\n"
         "        need(p.name == b['inputs'][key]['name'],", 1),
        ("        put(b, f'inputs.{key}.sha256', R.sha(p))",
         "        if key == 'pf0191':     # F162: PF v0.19.1 (PF130 bound to v1.6.1, a0d69ea4), the current fixture archive\n"
         "            need(R.sha(p) == R.PF0191_SHA256, f'{p.name} is not the assembled PF v0.19.1 ({R.PF0191_SHA256[:12]}...)',\n"
         "                 'ARCHIVE_HASH_MISMATCH')\n"
         "        if key == 'pf130_v162':\n"
         "            need(R.sha(p) == R.PF130_V162_SHA256, f'{p.name} is not the predeclared PF130 v1.6.2 archive', 'ARCHIVE_HASH_MISMATCH')\n"
         "        put(b, f'inputs.{key}.sha256', R.sha(p))", 1),
        ("h.add_argument('--pf018', type=Path); h.add_argument('--pf019', type=Path)",
         "h.add_argument('--pf018', type=Path); h.add_argument('--pf019', type=Path)\n"
         "    h.add_argument('--pf0191', type=Path); h.add_argument('--pf130-v162', type=Path)", 1),
        ("'the inherited sealed SX-ACC-1.6.0-1 contract file changed'", "'the inherited sealed SX-ACC-1.6.1-1 contract file changed'", 1),
        ("is not an F161 binding'", "is not an F162 binding'", 1),
        ("Q2_SUITES = R.Q2_SUITES   # F161: + q2_v161_aud160 (f162_rules.Q2_SUITES / Q2_SUITE_STAGES)",
         "Q2_SUITES = R.Q2_SUITES   # F161: + q2_v161_aud160; F162: + q2_v162_aud161 (f162_rules.Q2_SUITES / Q2_SUITE_STAGES)", 1),
        ("\n\nCMDS = {", BIND_MANIFEST + "\nCMDS = {", 1),
        ("    for n in ('coverage', 'status', 'seal'):", "    for n in ('coverage', 'status', 'seal', 'manifest', 'preflight'):", 1),
        ("        if a.cmd in ('coverage', 'status'):",
         "        if a.cmd in ('manifest', 'preflight'):           # F162: read-only on the binding (never rewrites it)\n"
         "            return cmd_manifest(b) if a.cmd == 'manifest' else cmd_preflight(b)\n"
         "        if a.cmd in ('coverage', 'status'):", 1),
    ],
    'roster_freeze_f162.py': [
        ("    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith(('v160_', 'v161_'))\n"
         "                       and s[5:] not in R.PENDING_WS160 + R.PENDING_WS161 and s not in ('v160_other', 'v161_other')]",
         "    mandatory_empty = [s for s, v in stages.items() if not v['files'] and s.startswith(('v160_', 'v161_', 'v162_'))\n"
         "                       and s[5:] not in R.PENDING_WS160 + R.PENDING_WS161 + R.PENDING_WS162\n"
         "                       and s not in ('v160_other', 'v161_other', 'v162_other')]", 1),
    ],
    'mk_suite_of_record_f162.py': [
        ("'rem StatExplore v1.6.1 suite of record (runner 1.0.0-F162.0)", "'rem StatExplore v1.6.2 suite of record (runner 1.0.0-F162.0)", 1),
        ("'the roster is not a clean frozen F161 roster'", "'the roster is not a clean frozen F162 roster'", 1),
    ],
    # ---------------------------------------------------------------------------------------------- runner modules
    'f162.py': [
        ('"""StatExplore v1.6.1 Final Qualification runner 1.0.0-F161.0 (port of 1.0.0-F160.0 by tools/fq161/port_f162.py, itself '
         'the port of 1.0.0-F151.0 by tools/fq160/port_f160.py):',
         '"""StatExplore v1.6.2 Final Qualification runner 1.0.0-F162.0 (port of 1.0.0-F161.0 by tools/fq162/port_f162.py; '
         '1.0.0-F161.0 is the port of 1.0.0-F160.0 by tools/fq161/port_f161.py, itself the port of 1.0.0-F151.0 by '
         'tools/fq160/port_f160.py):', 1),
        # FREEZE162-04: the BLOCKED PF130 placeholder input (inputs.pf130_v162, name / sha256 null until f162_rules.PF130_V162_*
        # is set) is not an input a round can resolve; as a pin it crashed the round's input scan (None.casefold) before any
        # stage ran (Q1 / Q2 of dc386fb BLOCKED). pins() leaves an unbound placeholder input out of PINS['inputs'].
        ("    for k, v in b['inputs'].items():\n        if k in p['inputs']:\n",
         "    for k, v in b['inputs'].items():\n"
         "        if v.get('name') is None and v.get('sha256') is None and str(v.get('status', '')).startswith('BLOCKED: PLACEHOLDER'):\n"
         "            continue                    # F162 (FREEZE162-04): an unbound placeholder input is not a round input\n"
         "        if k in p['inputs']:\n", 1),
    ],
    'f162_stages.py': [
        ("SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES",
         "V162_STAGES = f162.V162_STAGES                 # F162 new: v162_<ws> (f162_rules.WS162) + v162_other\n"
         "SOURCE_SUITE_STAGES = V150_STAGES + V151_STAGES + V160_STAGES + V161_STAGES + V162_STAGES", 1),
        ("Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds', 'q2_v161_aud160')",
         "Q2_SUITES = ('q2_v160_adversarial', 'q2_v160_independent_seeds', 'q2_v161_aud160', 'q2_v162_aud161')", 1),
        ("NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)",
         "Q1_NEW = Q1_NEW + list(f162._R.Q1_NEW_F162)     # F162: v162_*\n"
         "Q2_NEW = Q2_NEW + list(f162._R.Q2_NEW_F162)     # F162: q2_v162_aud161\n"
         "NEW_STAGES = set(Q1_NEW) | set(Q2_NEW)", 1),
    ],
    'combined.py': [
        ("'scope':'distinct independent v1.6.1 corrective-candidate Windows session; no acceptance verdict'",
         "'scope':'distinct independent v1.6.2 corrective-candidate Windows session; no acceptance verdict'", 1),
    ],
}
GENERATED = ('GENERATED by tools/fq162/port_f162.py from tools/fq161/{src} (F161 -> F162 token port + patches; that file is '
             'itself generated by tools/fq161/port_f161.py from tools/fq160); do not edit')
F161_GENERATED = re.compile(r'^(#|rem) GENERATED by tools/fq161/port_f161\.py from tools/fq160/\S+ \(F160 -> F161 token port \+ patches\); do not edit\n',
                            re.M)

F162_APPENDIX = r'''

# ======================================================================================================================
# 1.0.0-F162.0 (StatExplore v1.6.2 corrective): predeclared F162 rules from f162_rules.py (which re-exports the unchanged
# f161_rules.py / f160_rules.py) override the F161 definitions above: v162_* stages, the SX-ACC-1.6.2-1 acceptance rule
# (the SEALED SX-ACC-1.6.1-1 contract unchanged + X162), the short-root refusal, perf / offline REQUIRED.
# ======================================================================================================================
PREDECESSOR = '1.0.0-F161.0'
WS162 = _R.WS162
V162_STAGES = list(_R.V162_STAGES)
SOURCE_STAGES = list(_R.SOURCE_STAGES)
INHERITED_CONTRACT_FILE = _R.INHERITED_ACCEPTANCE_FILE     # the SEALED SX-ACC-1.6.1-1 contract of the v1.6.1 binding
NEW_CASES = list(_R.NEW_CASES)
NEW_CASE_IDS = {k: list(v) for k, v in _R.NEW_CASE_IDS.items()}


def check_acceptance_contract(new: dict, inherited: dict) -> dict:
    """SX-ACC-1.6.2-1: the sealed SX-ACC-1.6.1-1 unchanged + exactly X162 (f162_rules.X162_IDS)."""
    return _rule(_R.check_acceptance_contract, new, inherited)


def perf_deferred(binding=None) -> bool:
    """F162: performance is REQUIRED and run by the owner; a deferral disposition in an F162 binding is malformed."""
    b = B if binding is None else binding
    if ((b.get('perf') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F162: performance cannot be deferred (REQUIRED, owner-run; G4 PENDING_OWNER until it exists)')
    return False


def offline_deferred(binding=None) -> bool:
    """F162: the offline round is REQUIRED and run by the owner."""
    b = B if binding is None else binding
    if ((b.get('offline') or {}).get('disposition') or {}).get('status') == DEFERRED:
        refuse('BINDING_MALFORMED', 'F162: the offline round cannot be deferred (REQUIRED, owner-run)')
    return False
'''

U = '@@UNBOUND'
V160_BUILD = '3b4309b47641b6deb65977f7d58f5e85f158ab63'


def _apply(name: str, text: str, tokens) -> str:
    for a, b in tokens:
        text = text.replace(a, b)
    for a, b, n in PATCHES.get(name, []):
        if text.count(a) != n:
            raise SystemExit(f'port_f162: patch anchor in {name} found {text.count(a)} times, expected {n}: {a[:70]!r}')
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
    text, n = F161_GENERATED.subn('', text, count=1)
    if n != 1:
        raise SystemExit(f'port_f162: {src} is not a generated F161 tool (no port_f161 GENERATED line)')
    return _header(src, dst, _apply(dst, text, TOOL_TOKENS))


def transform_runner(src: str, text: str) -> str:
    dst = RUNNER_FILES[src]
    text = _apply(dst, text, TOKENS)
    if dst == 'f162.py':
        text += F162_APPENDIX
    return text


def _read(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    return raw.decode('utf-8').replace('\r\n', '\n'), b'\r\n' in raw


def _write(p: Path, text: str, crlf: bool) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))


def tool_outputs(fq161: Path = FQ161) -> dict:
    """{fq162 relative path: (bytes)} of every generated developer tool."""
    out = {}
    for src, dst in TOOL_FILES.items():
        text, crlf = _read(fq161 / src)
        new = transform_tool(src, text)
        out[dst] = (new.replace('\n', '\r\n') if crlf else new).encode('utf-8')
    return out


def port_runner(f161_root: Path, dest: Path) -> list[str]:
    done = []
    for src, dst in RUNNER_FILES.items():
        p = f161_root / src
        if not p.is_file():
            raise SystemExit(f'port_f162: {src} missing in the assembled F161 runner')
        text, crlf = _read(p)
        _write(dest / dst, transform_runner(src, text), crlf)
        done.append(dst)
    return done


def diff(f161_root: Path) -> str:
    out = []
    for src, dst in RUNNER_FILES.items():
        a = _read(f161_root / src)[0].splitlines(keepends=True)
        b = transform_runner(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'F161/' + src, 'F162/' + dst)
    for src, dst in TOOL_FILES.items():
        a = _read(FQ161 / src)[0].splitlines(keepends=True)
        b = transform_tool(src, ''.join(a)).splitlines(keepends=True)
        out += difflib.unified_diff(a, b, 'fq161/' + src, 'fq162/' + dst)
    return ''.join(out)


def make_binding(b161: dict) -> dict:
    """BINDING_F162.json from the UNBOUND F161 skeleton of the same assembly (port_f161.make_binding over the F160 skeleton
    over the published F151 binding): the layout every inherited stage reads is kept; the v1.6.2 values are predeclared
    (f162_rules); the sealed v1.6.1 values are kept read-only as v161_reference (v160_reference stays); PF v0.19.1 is
    pinned (inputs.pf0191, bound by `hashes --pf0191`); the PF130 v1.6.2 re-bind is an explicit placeholder (None, not
    '@@UNBOUND', so the rounds can run; BLOCKED until f162_rules.PF130_V162_* are set)."""
    import f162_rules as R
    b = copy.deepcopy(b161)
    if b.get('runner') != '1.0.0-F161.0' or b.get('binding_status') != 'UNBOUND':
        raise SystemExit('port_f162: the F161 binding is not the unbound F161 skeleton of this assembly')
    b.update(runner=R.VERSION, predecessor_runner=R.PREDECESSOR, binding_status='UNBOUND', v161_reference=copy.deepcopy(R.V161_REFERENCE),
             revision_note='1.0.0-F162.0 (2026-12-21): versioned successor of 1.0.0-F161.0 for the v1.6.2 corrective candidate '
                           '(tools/fq162/port_f162.py); every inherited stage, roster, assertion, tolerance and negative control '
                           'kept; v162_* source stages and q2_v162_aud161 added; tests/test_v161_pf0191.py placed in v161_pf019 '
                           '(FREEZE162-01); acceptance SX-ACC-1.6.2-1 = sealed SX-ACC-1.6.1-1 + X162; ATA adapter 0.11.2; PF v0.19.1 '
                           'pinned, PF130 v1.6.2 re-bind placeholder; final runner manifest written after binding (bind_f162.py '
                           'manifest / preflight); performance and offline REQUIRED, owner-run.',
             placeholder_rule='Every value that starts with @@UNBOUND is a placeholder. f162.require_bound() refuses every real '
                              'stage while a value it depends on is unbound. inputs.pf130_v162.sha256 = null is the declared PF130 '
                              're-bind PLACEHOLDER (BLOCKED; bound by `bind_f162.py hashes --pf130-v162` once f162_rules.PF130_V162_* '
                              'exist). RUNNER_SHA256SUMS_F162.txt is written by `bind_f162.py manifest` after binding / sealing; '
                              'RUNNER_SHA256SUMS_F162_ASSEMBLY.txt is the assembly manifest (history).')
    c = b['candidate']
    if b161['candidate']['baseline_build_commit'] != V160_BUILD or not all(
            c['source_pins'][k].startswith(v) for k, v in R.SOURCE_PINS.items()):
        raise SystemExit('port_f162: unexpected F161 skeleton (ancestry / source pins)')
    c.update(version=R.CANDIDATE_VERSION, source_root=R.SOURCE_ROOT, baseline_build_commit=R.ANCESTORS['v1.6.1'],
             additional_ancestors=[V160_BUILD] + list(b161['candidate']['additional_ancestors']),
             baseline_note='v1.6.1 build commit e23cff2 (sealed F161 binding, released v1.6.1); v1.6.0 3b4309b, v1.5.1 2d8f5fd, '
                           'v1.5.0 241076d and v1.4.0 fa919a9 must also be ancestors')
    for k, n in (('source', R.ARCHIVES['source']), ('portable', R.ARCHIVES['portable']), ('acceptance_fixtures', R.ARCHIVES['kit']), ('ata', R.ARCHIVES['ata'])):
        b['inputs'][k] = {'name': n, 'sha256': U + ': hashes'}
    b['inputs']['pf0191'] = {'name': R.ARCHIVES['pf0191'], 'sha256': U + ': hashes --pf0191'}
    b['inputs']['pf130_v162'] = ({'name': R.PF130_V162_ARCHIVE, 'sha256': U + ': hashes --pf130-v162'} if R.PF130_V162_SHA256 else
                                 {'name': R.PF130_V162_ARCHIVE, 'sha256': None, 'status': R.PF130_V162_STATUS})
    K = b['acceptance_kit']
    K.update(contract=R.ACCEPTANCE_CONTRACT, inherited_contract=R.INHERITED_ACCEPTANCE, inherited_contract_file=R.INHERITED_ACCEPTANCE_FILE,
             inherited_contract_sha256=R.INHERITED_ACCEPTANCE_SHA256,
             inherited_contract_note='the SEALED contracts/acceptance_f161.json of the F161 binding of the v1.6.1 build e23cff2 '
                                     '(byte-identical to its regeneration from e23cff2:src/statexplore/acceptance/contract.py)',
             inherited_checks=R.INHERITED_CHECKS, inherited_measurements=R.INHERITED_MEASUREMENTS, new_cases=list(R.NEW_CASES),
             new_case_checks={k: len(v) for k, v in R.NEW_CASE_IDS.items()},
             expected_checks=R.INHERITED_CHECKS + sum(len(v) for v in R.NEW_CASE_IDS.values()),
             checks=U + ': acceptance', measurements=U + ': acceptance', kit_dir='StatExplore-1.6.2-Acceptance-Kit',
             fixture_substitution_note='OWN-160-14 substitution is part of the inherited SX-ACC-1.6.1-1 pins (no new substitution)')
    A = b['ata']
    A.update(adapter=R.ATA_REFERENCE['adapter'], contract=R.ATA_REFERENCE['contract'], pilot_kit_dir=R.ATA_REFERENCE['pilot_kit_dir'],
             runtime_rule=R.ATA_REFERENCE['runtime_rule'])
    S = b['source_suites']
    for k in [k for k in S if k.endswith('_f161_sha256')]:
        S[k.replace('_f161_', '_f162_')] = S.pop(k)
    S['file_rules'] = ('f162_rules.suite_stage / suite_groups: v150_* / v151_* / v160_* / v161_* unchanged (+ tests/test_v161_pf0191.py '
                       '-> v161_pf019, FREEZE162-01); test_v162_<ws> -> v162_<ws> (' + ' '.join(R.WS162) + ', else v162_other); '
                       'the rest round-robin into suite_g1..8')
    S['of_record_note'] = U + ': groups (the suite of record of the v1.6.2 build; tools/fq162/mk_suite_of_record_f162.py + check_junit_f162.py)'
    keep = {k: v for k, v in b161['contract_files'].items() if k in ('contracts/acceptance_f151.json', 'contracts/acceptance_f160.json')}
    b['contract_files'] = {**keep, R.INHERITED_ACCEPTANCE_FILE: R.INHERITED_ACCEPTANCE_SHA256,
                           **{f'contracts/{n}_f162.json': U + ': seal' for n in ('acceptance', 'b3_source_groups', 'source_suites',
                                                                                 'q2_recovery', 'stage_inventory', 'perf', 'offline')}}
    b['evidence'] = {'q1_zip_name': U + ': evidence', 'q1_zip_sha256': U + ': evidence'}
    b['perf'].update(disposition_note=R.DISPOSITIONS['perf']['basis'], protocol_revision='tools/perf_protocol_v162_rev1.json (PERF162-REV-1)')
    b['offline'].update(contract='contracts/offline_f162.json', disposition_note=R.DISPOSITIONS['offline']['basis'],
                        method=b['offline']['method'].replace('f161_offline.py', 'f162_offline.py'))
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
        print('port_f162: committed tools equal the port' if not b else f'port_f162: STALE {b}')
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