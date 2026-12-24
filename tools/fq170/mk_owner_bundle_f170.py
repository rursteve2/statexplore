"""Build the portable-first OWNER bundle SX170OB for the owner-attended v1.7.0 checks (G4 offline + matched performance,
the real-Excel checklist §2.23) on the owner's own Windows computer (integrated candidate item 4; OWN-170-08). Successor of
tools/fq163/mk_owner_bundle_f163.py (unchanged), one version further.

    python mk_owner_bundle_f170.py <bundle spec JSON> <out folder>

Standard library only; developer side. The bundle SPEC (developer-only, never copied into the bundle) names every input by
path AND expected SHA-256 (a mismatch refuses): the frozen FINAL v1.7.0 candidate (portable, acceptance kit, source ZIP),
the BOUND F170 runner ZIP, the A1 rehearsal contract + the official v1.6.3 portable / kit it names, the required baselines
v1.4.0 / v1.5.0 / v1.5.1 (portable, kit, official sums; identities retained), the optional historical v1.6.3 block
(OWN-170-08; only v1.6.3: switching an optional baseline needs owner confirmation), the performance inputs
(PERF170-REV-1 + its optional file, SX001, the published v1.5.1 runner ZIP the new-workload driver needs,
Baseline_Assets.csv) and the real-Excel checklist docs/v1.7.0/EXCEL_CHECKLIST_v1.7.0.md (REQUIRED). Cross-checks before
anything is written: the protocol is PERF170-REV-1 and its required / optional baseline hashes equal the inputs; the runner
ZIP holds BINDING_F170.json whose candidate (version, build, portable, kit) is this candidate and the final manifest
RUNNER_SHA256SUMS_F170.txt; the rehearsal contract is the F170 REHEARSAL contract of the given v1.6.3 bytes; the source ZIP
holds the performance harness. Short-path rules: bundle root <= 40 characters, runner root <= the F170 limit of the
owner rounds (f170_rules.root_limit of PERF / PERFNEW / OFFLINE = 20: they run no nested assembly; the Q1 limit is not
an owner rule), deepest staged path <= 259 (checked by the builder and again by the preflight on the owner computer).

Output <out>/SX170OB (refused if it exists): README.md (command sheet: prerequisites, session initialization, preflight,
staging, A offline rehearsal + candidate contracts with the scoped controls and restoration checks, B timing
specification / session init / blocks / calibration / timing / comparison, C real Excel (the bundled checklist),
interruption recovery, evidence collection, baseline and input hashes), BUNDLE.json (the same as data), Preflight.cmd +
Preflight.ps1 (read-only), SetEnv.cmd, Stage.cmd, Session_Init.cmd, Collect_Evidence.cmd, Status.cmd,
tools/sx_owner_f170.py (staging / evidence / status), inputs/ and SHA256SUMS.txt. Owner checks stay PENDING until run.
The builder refuses a bundle whose loose files contain a developer path (E:\\sx_..., C:\\Users\\...).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

VERSION = '1.0.0-F170.0'
BUNDLE_DIR = 'SX170OB'
BUNDLE_ROOT_MAX = 40          # characters of the bundle root on the owner computer (extracted portables are ~150 deep)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import f170_rules as _RULES  # noqa: E402
OWNER_ROUNDS = ('PERF', 'PERFNEW', 'OFFLINE')    # the rounds the owner runs from the runner root (no nested assembly)
RUNNER_ROOT_MAX = _RULES.root_limit(OWNER_ROUNDS)[0]   # FREEZE163-02 successor rule for these rounds (= 20)
CANDIDATE = '1.7.0'
REQUIRED_BASELINES = {'v140': '1.4.0', 'v150': '1.5.0', 'v151': '1.5.1'}
OPTIONAL_BASELINES = {'v163': '1.6.3'}                  # PERF170-REV-1 optional historical block (OWN-170-08)
PERF_PYTHON_VERSION = '3.11'
HARNESS = ('tools/sx_bench_frozen.py', 'tools/perf_block.bat', 'tools/perf_new_block.bat', 'tools/perf_newwl_v160.py')
NEW_WORKLOADS = 'LM-W02,MI-W11,ME-W01,PW-W01'
FORBIDDEN = [re.compile(p, re.I) for p in (r'[A-Z]:[\\/]+sx_', r'[A-Z]:[\\/]+Users[\\/]', r'%USERPROFILE%[\\/]+Desktop',
                                             r'[\\/]mnt[\\/][a-z][\\/]')]
TEXT_SUFFIXES = {'.md', '.txt', '.json', '.cmd', '.bat', '.ps1', '.py', '.csv'}


class Refused(SystemExit):
    pass


def refuse(reason: str, msg: str):
    raise Refused(f'REFUSED[{reason}] {msg}')


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _file(entry, what: str) -> Path:
    if not isinstance(entry, dict) or not entry.get('path') or not re.fullmatch(r'[0-9a-f]{64}', str(entry.get('sha256', ''))):
        refuse('SPEC_MALFORMED', f'{what}: needs {{"path": ..., "sha256": <64 hex>}}')
    p = Path(entry['path'])
    if not p.is_file():
        refuse('INPUT_MISSING', f'{what}: {p} not found')
    if sha(p) != entry['sha256']:
        refuse('ARCHIVE_HASH_MISMATCH', f'{what}: {p.name} is not the declared {entry["sha256"][:12]}...')
    return p


def _zip_names(p: Path) -> list[str]:
    with zipfile.ZipFile(p) as z:
        return z.namelist()


def _top(names: list[str], what: str) -> str:
    tops = {n.split('/')[0] for n in names if n.strip('/')}
    if len(tops) != 1:
        refuse('INPUT_LAYOUT', f'{what}: expected one top folder, found {sorted(tops)[:5]}')
    return tops.pop()


def _portable_layout(p: Path, what: str) -> dict:
    names = _zip_names(p)
    exe = [n for n in names if n.endswith('/StatExplore.exe') and n.count('/') == 1]
    if len(exe) != 1:
        refuse('INPUT_LAYOUT', f'{what}: no single <folder>/StatExplore.exe')
    return {'top': exe[0].split('/')[0], 'max_member': max(len(n) for n in names)}


def _kit_layout(p: Path, what: str) -> dict:
    names = _zip_names(p)
    fx = sorted({n.split('/fixtures/')[0] for n in names if '/fixtures/' in n and n.count('/') >= 2})
    if len(fx) != 1:
        refuse('INPUT_LAYOUT', f'{what}: no single <kit>/fixtures folder')
    return {'fixtures': fx[0] + '/fixtures', 'max_member': max(len(n) for n in names)}


def _bat_path(rel: str) -> str:
    return '%SXB%\\' + rel.replace('/', '\\')


# ======================================================================================================== bundle builder
def build(spec_path: Path, out: Path) -> Path:
    spec = json.loads(Path(spec_path).read_text(encoding='utf-8'))
    root = Path(out) / BUNDLE_DIR
    if root.exists():
        refuse('BUNDLE_EXISTS', f'{root} exists (a bundle is built once)')
    cand = spec.get('candidate') or {}
    if cand.get('version') != CANDIDATE or not re.fullmatch(r'[0-9a-f]{40}', str(cand.get('build_commit', ''))) \
            or not re.fullmatch(r'[0-9a-f]{64}', str(cand.get('exe_sha256', ''))):
        refuse('SPEC_MALFORMED', 'candidate needs version 1.7.0, the 40-hex build commit and the StatExplore.exe SHA-256')
    plan = []                                           # (role, source path, bundle relative path)

    def add(role, entry, rel):
        p = _file(entry, role)
        plan.append((role, p, rel))
        return p

    c_port = add('candidate.portable', cand.get('portable_zip'), f'inputs/candidate/{Path(cand["portable_zip"]["path"]).name}')
    c_kit = add('candidate.kit', cand.get('kit_zip'), f'inputs/candidate/{Path(cand["kit_zip"]["path"]).name}')
    c_src = add('candidate.source', cand.get('source_zip'), f'inputs/candidate/{Path(cand["source_zip"]["path"]).name}')
    if (c_port.name, c_kit.name, c_src.name) != ('StatExplore-1.7.0-portable.zip', 'StatExplore-1.7.0-Acceptance-Kit.zip', 'statexplore-1.7.0-source.zip'):
        refuse('SPEC_MALFORMED', 'candidate archives must carry the 1.7.0 release names')
    src_names = _zip_names(c_src)
    src_top = _top(src_names, 'candidate.source')
    harness = {}
    with zipfile.ZipFile(c_src) as z:
        for h in HARNESS:
            if f'{src_top}/{h}' not in src_names:
                refuse('INPUT_LAYOUT', f'candidate.source has no {h}')
            harness[h] = hashlib.sha256(z.read(f'{src_top}/{h}')).hexdigest()

    # ---- runner (bound F170) ----
    r_zip = add('runner', spec.get('runner_zip'), f'inputs/runner/{Path(spec["runner_zip"]["path"]).name}')
    r_names = _zip_names(r_zip)
    r_top = _top(r_names, 'runner')
    with zipfile.ZipFile(r_zip) as z:
        if f'{r_top}/BINDING_F170.json' not in r_names or f'{r_top}/RUNNER_SHA256SUMS_F170.txt' not in r_names:
            refuse('RUNNER_NOT_BOUND', 'the runner ZIP has no BINDING_F170.json / final manifest RUNNER_SHA256SUMS_F170.txt')
        b = json.loads(z.read(f'{r_top}/BINDING_F170.json').decode('utf-8'))
    bc, bi = b.get('candidate', {}), b.get('inputs', {})
    if (b.get('runner'), bc.get('version'), bc.get('build_commit')) != (VERSION, CANDIDATE, cand['build_commit']) or \
            (bi.get('portable', {}).get('sha256'), bi.get('acceptance_fixtures', {}).get('sha256')) != (cand['portable_zip']['sha256'], cand['kit_zip']['sha256']):
        refuse('RUNNER_CANDIDATE_MISMATCH', 'BINDING_F170.json is not bound to this candidate (runner / version / build / portable / kit)')
    offline_sha = (b.get('offline') or {}).get('contract_sha256')
    if not re.fullmatch(r'[0-9a-f]{64}', str(offline_sha)):
        refuse('RUNNER_NOT_BOUND', 'the runner binding has no sealed offline contract SHA-256')

    # ---- rehearsal (A1, official v1.6.3 bytes) ----
    reh = spec.get('rehearsal') or {}
    rc = add('rehearsal.contract', reh.get('contract'), 'inputs/rehearsal/rehearsal_contract_v163_f170.json')
    rp = add('rehearsal.portable', reh.get('portable_zip'), f'inputs/rehearsal/{Path(reh["portable_zip"]["path"]).name}')
    rk = add('rehearsal.kit', reh.get('kit_zip'), f'inputs/rehearsal/{Path(reh["kit_zip"]["path"]).name}')
    rcon = json.loads(rc.read_text(encoding='utf-8'))
    if rcon.get('status') != 'REHEARSAL' or rcon.get('contract') != 'offline_f170' or \
            (rcon['candidate'].get('portable_zip_sha256'), rcon['candidate'].get('acceptance_fixtures_zip_sha256')) != (sha(rp), sha(rk)):
        refuse('CONTRACT_MISMATCH', 'the rehearsal contract is not the F170 REHEARSAL contract of the given v1.6.3 portable / kit')

    # ---- performance ----
    perf = spec.get('perf') or {}
    proto = add('perf.protocol', perf.get('protocol'), 'inputs/perf/perf_protocol_v170_rev1.json')
    popt = add('perf.protocol_optional', perf.get('protocol_optional'), 'inputs/perf/perf_protocol_v170_rev1_opt_v163.json')
    P, PO = json.loads(proto.read_text(encoding='utf-8')), json.loads(popt.read_text(encoding='utf-8'))
    if P.get('id') != 'PERF170-REV-1' or P['matched']['artifacts'] != ['v140', 'v150', 'v151', 'v170'] or P['matched']['candidate'] != 'v170' \
            or PO.get('id') != 'PERF170-REV-1-OPT163' or PO['matched']['artifacts'] != ['v163', 'v170']:
        refuse('PROTOCOL_REVISION', 'perf protocols must be PERF170-REV-1 (v140 / v150 / v151 / v170) and PERF170-REV-1-OPT163 (v163 / v170)')
    sx001 = add('perf.sx001', perf.get('sx001'), 'inputs/perf/SX001_Independent_Groups.csv')
    f151 = add('perf.f151_runner', perf.get('f151_runner_zip'), f'inputs/perf/{Path(perf["f151_runner_zip"]["path"]).name}')
    f151_top = _top(_zip_names(f151), 'perf.f151_runner')
    extra_sums = []
    for i, e in enumerate(perf.get('extra_sums') or []):
        extra_sums.append(f'inputs/perf/{Path(e["path"]).name}')
        add(f'perf.extra_sums[{i}]', e, extra_sums[-1])

    baselines, labels = [], []
    for bl in spec.get('baselines') or []:
        lab = bl.get('label')
        if lab in REQUIRED_BASELINES:
            want, ver, req = P['baselines_verified'][lab], REQUIRED_BASELINES[lab], True
        elif lab in OPTIONAL_BASELINES:
            want, ver, req = P['optional_historical_block']['artifacts'][lab], OPTIONAL_BASELINES[lab], False
        else:
            refuse('BASELINE_NOT_PREDECLARED', f'baseline {lab!r}: required v140 / v150 / v151; optional only v163 (switching an optional '
                                               'baseline requires owner confirmation, PERF170-C2)')
        if (bl['portable_zip']['sha256'], bl['kit_zip']['sha256']) != (want['portable_zip_sha256'], want['kit_zip_sha256']):
            refuse('ARCHIVE_HASH_MISMATCH', f'baseline {lab}: not the PERF170-REV-1 identity')
        d = f'inputs/baselines/v{ver}'
        pz = add(f'baseline.{lab}.portable', bl['portable_zip'], f'{d}/{Path(bl["portable_zip"]["path"]).name}')
        kz = add(f'baseline.{lab}.kit', bl['kit_zip'], f'{d}/{Path(bl["kit_zip"]["path"]).name}')
        sums = []
        for i, e in enumerate(bl.get('official_sums') or []):
            sums.append(f'{d}/{Path(e["path"]).name}')
            add(f'baseline.{lab}.sums[{i}]', e, sums[-1])
        if not sums:
            refuse('SPEC_MALFORMED', f'baseline {lab}: official sums are required')
        baselines.append({'label': lab, 'version': ver, 'required': req, 'portable_zip': f'{d}/{pz.name}', 'kit_zip': f'{d}/{kz.name}',
                          'portable_zip_sha256': bl['portable_zip']['sha256'], 'kit_zip_sha256': bl['kit_zip']['sha256'],
                          'official_sums': sums, 'portable_layout': _portable_layout(pz, lab), 'kit_layout': _kit_layout(kz, lab)})
        labels.append(lab)
    if sorted(x for x in labels if x in REQUIRED_BASELINES) != sorted(REQUIRED_BASELINES) or len(labels) != len(set(labels)):
        refuse('SPEC_MALFORMED', f'required baselines {sorted(REQUIRED_BASELINES)} exactly once each, got {labels}')
    excel = spec.get('excel_checklist')
    if not excel:
        refuse('SPEC_MALFORMED', 'excel_checklist (docs/v1.7.0/EXCEL_CHECKLIST_v1.7.0.md, real Excel §2.23) is required')
    xl = add('excel.checklist', excel, 'inputs/excel/EXCEL_CHECKLIST_v1.7.0.md')
    if not xl.read_text(encoding='utf-8').startswith('# StatExplore 1.7.0 — real Excel checklist §2.23'):
        refuse('CONTRACT_MISMATCH', 'the Excel checklist is not the generated v1.7.0 §2.23 checklist')

    # ---- write ----
    rels = [r for _role, _p, r in plan]
    if len(rels) != len(set(rels)):
        refuse('SPEC_MALFORMED', f'two inputs map to the same bundle file: {sorted({r for r in rels if rels.count(r) > 1})}')
    root.mkdir(parents=True)
    for _role, p, rel in plan:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, root / rel)
    port_l, kit_l = _portable_layout(c_port, 'candidate.portable'), _kit_layout(c_kit, 'candidate.kit')
    extract = [{'zip': f'inputs/candidate/{c_src.name}', 'dest': 'work/src', 'expect': [f'{src_top}/{h}' for h in HARNESS]},
               {'zip': f'inputs/candidate/{c_port.name}', 'dest': 'work/art/v170', 'expect': [f'{port_l["top"]}/StatExplore.exe']},
               {'zip': f'inputs/candidate/{c_kit.name}', 'dest': 'work/kits/v170', 'expect': [kit_l['fixtures']]},
               {'zip': f'inputs/perf/{f151.name}', 'dest': 'work/f151', 'expect': [f151_top]}]
    for bl in baselines:
        extract += [{'zip': bl['portable_zip'], 'dest': f'work/art/{bl["label"]}', 'expect': [f'{bl["portable_layout"]["top"]}/StatExplore.exe']},
                    {'zip': bl['kit_zip'], 'dest': f'work/kits/{bl["label"]}', 'expect': [bl['kit_layout']['fixtures']]}]
    longest = max([len('work/art/v170/') + port_l['max_member'], len('work/kits/v170/') + kit_l['max_member']] +
                  [len(f'work/art/{bl["label"]}/') + bl['portable_layout']['max_member'] for bl in baselines])
    cand_art = {'label': 'v170', 'portable': f'work/art/v170/{port_l["top"]}', 'kit': f'work/kits/v170/{kit_l["fixtures"]}',
                'zip': f'inputs/candidate/{c_port.name}', 'sha256': cand['portable_zip']['sha256'],
                'kitzip': f'inputs/candidate/{c_kit.name}', 'kitsha256': cand['kit_zip']['sha256']}

    def art(bl):
        return {'label': bl['label'], 'portable': f'work/art/{bl["label"]}/{bl["portable_layout"]["top"]}',
                'kit': f'work/kits/{bl["label"]}/{bl["kit_layout"]["fixtures"]}', 'zip': bl['portable_zip'], 'kitzip': bl['kit_zip']}

    req = [bl for bl in baselines if bl['required']]
    opt = [bl for bl in baselines if not bl['required']]
    tools = f'work/src/{src_top}/tools'
    sums_g4 = extra_sums + [s for bl in req for s in bl['official_sums']]
    sums_opt = [s for bl in opt for s in bl['official_sums']]
    bundle = {
        'bundle': 'SX170-OWNER-BUNDLE', 'builder': f'tools/fq170/mk_owner_bundle_f170.py ({VERSION})', 'format': 1,
        'candidate': {'version': CANDIDATE, 'build_commit': cand['build_commit'], 'exe_sha256': cand['exe_sha256'],
                      'portable_zip': f'inputs/candidate/{c_port.name}', 'portable_zip_sha256': cand['portable_zip']['sha256'],
                      'kit_zip': f'inputs/candidate/{c_kit.name}', 'kit_zip_sha256': cand['kit_zip']['sha256'],
                      'source_zip': f'inputs/candidate/{c_src.name}', 'source_zip_sha256': cand['source_zip']['sha256']},
        'runner': {'zip': f'inputs/runner/{r_zip.name}', 'sha256': spec['runner_zip']['sha256'], 'top': r_top, 'version': VERSION,
                   'binding_status': b.get('binding_status'), 'offline_contract_sha256': offline_sha, 'root_max_chars': RUNNER_ROOT_MAX},
        'rehearsal': {'contract': 'inputs/rehearsal/rehearsal_contract_v163_f170.json', 'contract_sha256': sha(rc),
                      'portable_zip': f'inputs/rehearsal/{rp.name}', 'kit_zip': f'inputs/rehearsal/{rk.name}',
                      'portable_zip_sha256': sha(rp), 'kit_zip_sha256': sha(rk), 'status': 'REHEARSAL (method evidence only)'},
        'baselines': [{k: v for k, v in bl.items() if not k.endswith('_layout')} for bl in baselines],
        'perf': {'protocol': 'inputs/perf/perf_protocol_v170_rev1.json', 'protocol_sha256': sha(proto),
                 'protocol_optional': 'inputs/perf/perf_protocol_v170_rev1_opt_v163.json', 'protocol_optional_sha256': sha(popt),
                 'tools': tools, 'harness_sha256': harness, 'sx001': 'inputs/perf/SX001_Independent_Groups.csv', 'sx001_sha256': sha(sx001),
                 'f151_runner': f'work/f151/{f151_top}', 'official_sums_g4': sums_g4, 'official_sums_optional': sums_opt,
                 'spec_g4': 'work/perf_spec_v170.json', 'artifacts_g4': [art(bl) for bl in req] + [cand_art],
                 'spec_optional': 'work/perf_spec_opt163.json' if opt else None, 'artifacts_optional': [art(bl) for bl in opt] + [cand_art] if opt else [],
                 'pending_owner_confirmations': P.get('pending_owner_confirmations', []), 'new_workloads': NEW_WORKLOADS},
        'timing': P.get('attended_timing_v170'),
        'extract': extract,
        'limits': {'bundle_root_max_chars': BUNDLE_ROOT_MAX, 'runner_root_max_chars': RUNNER_ROOT_MAX, 'longest_extract_rel': longest,
                   'windows_path_max': 259, 'perf_python_version': PERF_PYTHON_VERSION,
                   'disk_free_gb_min': round(3 * sum(p.stat().st_size for _r, p, _x in plan) / 2 ** 30 + 5, 1)},
        'excel_checklist': 'inputs/excel/EXCEL_CHECKLIST_v1.7.0.md',
        'owner_checks': {'G4_offline': 'OWNER_DEFERRED', 'G4_matched_timing': 'PENDING', 'excel_2_23': 'PENDING',
                         'rule': 'PENDING until actually run by the owner on the final Windows portable and reviewed; '
                                 'G4_offline OWNER_DEFERRED by the owner (OWN-170-10, 2026-12-24): a deferral, never a pass'},
        'g4': 'PENDING_OWNER until the owner runs exist and are reviewed; never PASS from this bundle alone; the bundle '
              'itself defers nothing (the offline part is OWNER_DEFERRED by the owner, OWN-170-10)',
        'inputs': [{'role': role, 'path': rel, 'sha256': sha(root / rel), 'bytes': (root / rel).stat().st_size} for role, _p, rel in plan],
    }
    (root / 'BUNDLE.json').write_text(json.dumps(bundle, indent=1) + '\n', encoding='utf-8', newline='\n')
    (root / 'tools').mkdir()
    (root / 'tools' / 'sx_owner_f170.py').write_text(OWNER_PY, encoding='utf-8', newline='\n')
    for name, text in scripts(bundle).items():
        (root / name).write_bytes(text.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8'))
    (root / 'README.md').write_text(readme(bundle), encoding='utf-8', newline='\n')
    leaks = developer_path_hits(root)
    if leaks:
        shutil.rmtree(root)
        refuse('DEVELOPER_PATH', f'developer-specific path(s) in the bundle: {leaks[:5]}')
    files = sorted(p for p in root.rglob('*') if p.is_file())
    (root / 'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(root).as_posix()}\n' for p in files), encoding='utf-8', newline='\n')
    return root


def developer_path_hits(root: Path) -> list[str]:
    """Loose text files of the bundle that contain a developer-specific path (ZIP payloads are verified artifacts)."""
    hits = []
    for p in sorted(Path(root).rglob('*')):
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES:
            t = p.read_text(encoding='utf-8', errors='replace')
            for rx in FORBIDDEN:
                m = rx.search(t)
                if m:
                    hits.append(f'{p.relative_to(root).as_posix()}: {m.group(0)}')
    return hits


# ======================================================================================================== bundle scripts
def scripts(B: dict) -> dict:
    T = B['perf']['tools'].replace('/', '\\')
    g4 = ' '.join(f'--official-sums "{_bat_path(s)}"' for s in B['perf']['official_sums_g4'])
    opt = ' '.join(f'--official-sums "{_bat_path(s)}"' for s in B['perf']['official_sums_optional'])
    head = '@echo off\r\nrem StatExplore v1.7.0 owner bundle (generated by mk_owner_bundle_f170.py); do not edit\r\n'
    s = {}
    s['SetEnv.cmd'] = head + (
        'rem Sets SXB (this bundle folder) and checks the owner settings. Use: call SetEnv.cmd\r\n'
        'set "SXB=%~dp0"\r\nset "SXB=%SXB:~0,-1%"\r\n'
        'if not defined SX_RUNNER_ROOT set "SX_RUNNER_ROOT=%SystemDrive%\\sx170fq"\r\n'
        'if not defined SX_PERF_PYTHON (echo BLOCKED: set SX_PERF_PYTHON=^<full path of the performance python.exe^> first& exit /b 2)\r\n'
        'if not defined SX_FQ_PYEXE set "SX_FQ_PYEXE=%SX_PERF_PYTHON%"\r\n'
        'echo SXB=%SXB%\r\necho SX_RUNNER_ROOT=%SX_RUNNER_ROOT%\r\necho SX_PERF_PYTHON=%SX_PERF_PYTHON%\r\necho SX_FQ_PYEXE=%SX_FQ_PYEXE%\r\n'
        'exit /b 0\r\n')
    s['Preflight.cmd'] = head + (
        'rem Read-only preflight: every input by SHA-256, prerequisites, firewall state, roots. Result in evidence\\preflight.\r\n'
        'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Preflight.ps1" %*\r\nexit /b %ERRORLEVEL%\r\n')
    s['Stage.cmd'] = head + (
        'setlocal EnableExtensions DisableDelayedExpansion\r\ncall "%~dp0SetEnv.cmd" || exit /b 2\r\n'
        '"%SX_FQ_PYEXE%" -B "%SXB%\\tools\\sx_owner_f170.py" stage --bundle "%SXB%" --runner-root "%SX_RUNNER_ROOT%"\r\n'
        'exit /b %ERRORLEVEL%\r\n')
    s['Status.cmd'] = head + (
        'setlocal EnableExtensions DisableDelayedExpansion\r\ncall "%~dp0SetEnv.cmd" || exit /b 2\r\n'
        '"%SX_FQ_PYEXE%" -B "%SXB%\\tools\\sx_owner_f170.py" status --bundle "%SXB%" --runner-root "%SX_RUNNER_ROOT%"\r\n'
        'exit /b %ERRORLEVEL%\r\n')
    s['Collect_Evidence.cmd'] = head + (
        'setlocal EnableExtensions DisableDelayedExpansion\r\ncall "%~dp0SetEnv.cmd" || exit /b 2\r\n'
        '"%SX_FQ_PYEXE%" -B "%SXB%\\tools\\sx_owner_f170.py" collect --bundle "%SXB%" --runner-root "%SX_RUNNER_ROOT%"\r\n'
        'exit /b %ERRORLEVEL%\r\n')
    init = ('setlocal EnableExtensions DisableDelayedExpansion\r\ncall "%~dp0SetEnv.cmd" || exit /b 2\r\n'
            'if not exist "%SXB%\\work\\STAGED.json" (echo BLOCKED: run Stage.cmd first& exit /b 2)\r\n'
            'if not exist "%SXB%\\evidence\\perf" mkdir "%SXB%\\evidence\\perf"\r\n'
            'set "SX_BENCH_LAUNCHER=%SX_PERF_PYTHON%"\r\nset "TEMP=%SXB%\\work\\tmp_init"\r\nset "TMP=%TEMP%"\r\n'
            'if not exist "%TEMP%" mkdir "%TEMP%"\r\nset OPENBLAS_NUM_THREADS=1\r\nset PYTHONIOENCODING=utf-8\r\nset PYTHONPATH=\r\nset QT_QPA_PLATFORM=\r\n'
            f'cd /d "%SXB%\\{T}"\r\n')
    s['Session_Init.cmd'] = head + 'rem B0: initialise the four-version matched session (no timing). Run once.\r\n' + init + (
        '"%SX_PERF_PYTHON%" -B sx_bench_frozen.py init --session "%SXB%\\work\\G4_v170" --spec "%SXB%\\work\\perf_spec_v170.json" '
        f'--candidate v170 --primary v151 {g4} --reps-per-block 7 --sx001 "%SXB%\\inputs\\perf\\SX001_Independent_Groups.csv" '
        '--protocol-revision "%SXB%\\inputs\\perf\\perf_protocol_v170_rev1.json" > "%SXB%\\evidence\\perf\\init_log.txt" 2>&1\r\n'
        'set "RC=%ERRORLEVEL%"\r\ntype "%SXB%\\evidence\\perf\\init_log.txt"\r\necho Session_Init exit %RC%\r\nexit /b %RC%\r\n')
    if B['perf']['spec_optional']:
        s['Session_Init_Optional_v163.cmd'] = head + (
            'rem OPTIONAL historical v1.6.3 block: ONLY after the owner confirmed PERF170-C2. Separate session, never part of G4.\r\n'
            + init.replace('tmp_init', 'tmp_init_opt') +
            '"%SX_PERF_PYTHON%" -B sx_bench_frozen.py init --session "%SXB%\\work\\OPT_v163_v170" --spec "%SXB%\\work\\perf_spec_opt163.json" '
            f'--candidate v170 --primary v163 {opt} --reps-per-block 10 '
            '--protocol-revision "%SXB%\\inputs\\perf\\perf_protocol_v170_rev1_opt_v163.json" > "%SXB%\\evidence\\perf\\init_opt_log.txt" 2>&1\r\n'
            'set "RC=%ERRORLEVEL%"\r\ntype "%SXB%\\evidence\\perf\\init_opt_log.txt"\r\necho Session_Init_Optional exit %RC%\r\nexit /b %RC%\r\n')
    s['Preflight.ps1'] = PREFLIGHT_PS1
    return s


PREFLIGHT_PS1 = r'''# StatExplore v1.7.0 owner bundle - PREFLIGHT (generated by mk_owner_bundle_f170.py; do not edit).
# Read-only: verifies every bundle file by SHA-256 RELATIVE TO THIS FOLDER (no drive or developer path is assumed), the
# prerequisites, the Windows Firewall state (all profiles enabled, no SX170-OFFLINE-* rule left = restoration check) and
# the bundle / runner roots. Writes only evidence\preflight\PREFLIGHT_<stamp>.json. Exit 0 = READY, 1 = NOT READY.
param([string]$PerfPython = $env:SX_PERF_PYTHON, [string]$AuditPython = $env:SX_FQ_PYEXE, [string]$RunnerRoot = $env:SX_RUNNER_ROOT)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path -LiteralPath $PSScriptRoot).ProviderPath.TrimEnd('\')
$B = Get-Content -LiteralPath (Join-Path $Root 'BUNDLE.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$L = $B.limits
$problems = New-Object System.Collections.Generic.List[string]
$warnings = New-Object System.Collections.Generic.List[string]
$info = [ordered]@{}
function P([string]$cat, [string]$msg) { $script:problems.Add("[$cat] $msg") }
function W([string]$cat, [string]$msg) { $script:warnings.Add("[$cat] $msg") }
if (-not $RunnerRoot) { $RunnerRoot = Join-Path $env:SystemDrive 'sx170fq' }
if (-not $AuditPython) { $AuditPython = $PerfPython }

# 1. roots and path lengths
$info.bundle_root = $Root
if ($Root.Length -gt [int]$L.bundle_root_max_chars) { P 'path' "bundle root has $($Root.Length) characters (> $($L.bundle_root_max_chars)): move the folder unchanged to a short root such as C:\SX170OB" }
$deep = $Root.Length + 1 + [int]$L.longest_extract_rel
if ($deep -gt [int]$L.windows_path_max) { P 'path' "the deepest staged file would have $deep characters (> $($L.windows_path_max))" }
$info.runner_root = $RunnerRoot
if ($RunnerRoot.Length -gt [int]$L.runner_root_max_chars) { P 'path' "runner root '$RunnerRoot' has $($RunnerRoot.Length) characters (> $($L.runner_root_max_chars)); set SX_RUNNER_ROOT to e.g. C:\sx170fq" }
if (Test-Path -LiteralPath $RunnerRoot) {
  $items = @(Get-ChildItem -LiteralPath $RunnerRoot -Force)
  if ($items.Count -gt 0 -and -not (Test-Path -LiteralPath (Join-Path $RunnerRoot 'RUNNER_SHA256SUMS_F170.txt'))) { P 'path' "runner root '$RunnerRoot' exists, is not empty and is not a staged F170 runner" }
}

# 2. every bundle file by SHA-256 relative to the bundle root; nothing unlisted outside work\ and evidence\
$listed = @{}
$ok = 0
foreach ($ln in [IO.File]::ReadAllLines((Join-Path $Root 'SHA256SUMS.txt'))) {
  if (-not $ln.Trim()) { continue }
  $h = $ln.Substring(0, 64).ToLowerInvariant(); $rel = $ln.Substring(66)
  $listed[$rel] = $h
  $p = Join-Path $Root ($rel -replace '/', '\')
  if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { P 'inputs' "listed but absent: $rel"; continue }
  if ((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() -ne $h) { P 'inputs' "hash differs: $rel" } else { $ok++ }
}
Get-ChildItem -LiteralPath $Root -Force | Where-Object { $_.Name -notin @('work', 'evidence', 'SHA256SUMS.txt') } | ForEach-Object {
  $files = if ($_.PSIsContainer) { @(Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Force) } else { @($_) }
  foreach ($f in $files) {
    $rel = $f.FullName.Substring($Root.Length + 1) -replace '\\', '/'
    if (-not $listed.ContainsKey($rel)) { P 'inputs' "present but unlisted: $rel" }
  }
}
$info.files_verified = $ok
$info.files_listed = $listed.Count
$info.sha256sums_sha256 = (Get-FileHash -LiteralPath (Join-Path $Root 'SHA256SUMS.txt') -Algorithm SHA256).Hash.ToLowerInvariant()

# 3. prerequisites
$info.os = [Environment]::OSVersion.VersionString
$info.os_64bit = [Environment]::Is64BitOperatingSystem
if (-not [Environment]::Is64BitOperatingSystem) { P 'prereq' 'a 64-bit Windows is required' }
$info.powershell = $PSVersionTable.PSVersion.ToString()
function Probe-Python([string]$exe, [string]$code) {
  try { $o = & $exe -B -c $code 2>&1; if ($LASTEXITCODE -ne 0) { return $null }; return ($o | Select-Object -Last 1).ToString().Trim() } catch { return $null }
}
if (-not $PerfPython -or -not (Test-Path -LiteralPath $PerfPython -PathType Leaf)) { P 'prereq' 'SX_PERF_PYTHON is not set to an existing python.exe (CPython 3.11 x64 with numpy and PyInstaller)' }
else {
  $v = Probe-Python $PerfPython 'import sys, platform, numpy; print(sys.version.split()[0], platform.architecture()[0], numpy.__version__)'
  $info.perf_python = $v
  if (-not $v) { P 'prereq' "performance python cannot import numpy: $PerfPython" }
  elseif (-not $v.StartsWith([string]$L.perf_python_version + '.') -or $v -notmatch ' 64bit ') { P 'prereq' "performance python is '$v' (needs CPython $($L.perf_python_version).x 64-bit)" }
  $pi = Probe-Python $PerfPython 'import PyInstaller; print(PyInstaller.__version__)'
  if (-not $pi) { W 'prereq' 'PyInstaller is not importable by the performance python (the harness launcher expects the build venv)' } else { $info.pyinstaller = $pi }
}
if (-not $AuditPython -or -not (Test-Path -LiteralPath $AuditPython -PathType Leaf)) { P 'prereq' 'SX_FQ_PYEXE (staging / runner python, standard library only) is not an existing python.exe' }
else {
  $v = Probe-Python $AuditPython 'import sys; print(*sys.version_info[:3], sys.version_info >= (3, 11))'
  $info.audit_python = $v
  if (-not $v -or -not $v.EndsWith(' True')) { P 'prereq' "staging / runner python must be Python 3.11 or newer: $AuditPython" }
}
$drive = Get-PSDrive -Name ($Root.Substring(0, 1)) -ErrorAction SilentlyContinue
if ($drive) {
  $free = [math]::Round($drive.Free / 1GB, 1); $info.disk_free_gb = $free
  if ($free -lt [double]$L.disk_free_gb_min) { P 'prereq' "only $free GB free on the bundle drive (needs $($L.disk_free_gb_min) GB)" }
}
$excel = Get-ItemProperty -LiteralPath 'Registry::HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\excel.exe' -ErrorAction SilentlyContinue
$info.excel = [bool]$excel
if (-not $excel) { W 'excel' 'Microsoft Excel (desktop) was not found: needed for part C only' }
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$info.elevated_now = $admin
if ($admin) { W 'prereq' 'this prompt is elevated: start every step from a NORMAL prompt (the offline round asks for elevation itself)' }

# 4. Windows Firewall: general firewall enabled on every profile; no temporary SX170-OFFLINE-* rule left (restoration)
try {
  $prof = @(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop)
  $info.firewall_profiles = @($prof | ForEach-Object { "$($_.Name)=$($_.Enabled)" })
  foreach ($pr in $prof) { if ("$($pr.Enabled)" -ne 'True') { P 'firewall' "the $($pr.Name) firewall profile is not enabled: the general firewall must stay enabled (re-enable it; never disable it for this test)" } }
  $left = @(Get-NetFirewallRule -Name 'SX170-OFFLINE-*' -ErrorAction SilentlyContinue)
  $info.sx170_rules_left = $left.Count
  if ($left.Count -gt 0) { P 'firewall' "$($left.Count) SX170-OFFLINE-* rule(s) left from an interrupted round: run Run_Offline_F170.cmd -cleanup <stamp> in the runner root" }
} catch { P 'firewall' "the firewall state cannot be read: $_" }

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$status = if ($problems.Count -eq 0) { 'READY' } else { 'NOT READY' }
$rec = [ordered]@{ preflight = 'SX170-OWNER-PREFLIGHT'; stamp = $stamp; status = $status; problems = @($problems); warnings = @($warnings); info = $info;
                   candidate = $B.candidate.version; build_commit = $B.candidate.build_commit }
$dir = Join-Path $Root 'evidence\preflight'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$out = Join-Path $dir "PREFLIGHT_$stamp.json"
[IO.File]::WriteAllText($out, ($rec | ConvertTo-Json -Depth 5), (New-Object System.Text.UTF8Encoding($false)))
foreach ($x in $problems) { Write-Output "PROBLEM $x" }
foreach ($x in $warnings) { Write-Output "WARNING $x" }
Write-Output "files verified: $ok of $($listed.Count); SHA256SUMS.txt $($info.sha256sums_sha256)"
Write-Output "record: $out"
Write-Output "PREFLIGHT: $status"
if ($problems.Count -eq 0) { exit 0 } else { exit 1 }
'''


# ======================================================================================================== owner helper
OWNER_PY = r'''"""StatExplore v1.7.0 owner bundle helper (generated by mk_owner_bundle_f170.py; standard library only; do not edit).

    python sx_owner_f170.py verify  --bundle <bundle folder>
    python sx_owner_f170.py stage   --bundle <bundle folder> --runner-root <short root, at most 20 characters>
    python sx_owner_f170.py status  --bundle <bundle folder> --runner-root <runner root>
    python sx_owner_f170.py collect --bundle <bundle folder> --runner-root <runner root>

Every path is taken from the arguments and BUNDLE.json (relative to the bundle); nothing assumes a drive letter.
stage: verifies every bundle file (SHA-256), extracts the frozen source (performance harness), the candidate / baseline
portables and kits and the v1.5.1 runner under work\, the BOUND F170 runner into the runner root (then its own
`bind_f170.py preflight` must print PREFLIGHT CLEAN), writes the performance specs and work\STAGED.json. Refuses a
partial earlier stage (delete only the work folder) and a non-empty runner root.
collect: one ZIP of the evidence (preflight / stage records, performance sessions without the copied application
folders, offline results and session folders, the Excel folder) with its own SHA256SUMS.txt, under evidence\collected.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def stamp():
    return datetime.datetime.now().strftime('%Y%m%d_%H%M%S')


def load(root):
    return json.loads((root / 'BUNDLE.json').read_text(encoding='utf-8'))


def verify(root):
    probs, listed = [], {}
    for ln in (root / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        if ln.strip():
            h, _s, rel = ln.partition('  ')
            listed[rel] = h
            p = root / rel
            if not p.is_file():
                probs.append(f'listed but absent: {rel}')
            elif sha(p) != h:
                probs.append(f'hash differs: {rel}')
    for p in root.rglob('*'):
        rel = p.relative_to(root).as_posix()
        if p.is_file() and rel.split('/')[0] not in ('work', 'evidence') and rel != 'SHA256SUMS.txt' and rel not in listed:
            probs.append(f'present but unlisted: {rel}')
    return probs


def _abs(root, rel):
    return str(root.joinpath(*rel.split('/')))


def stage(root, runner_root):
    B = load(root)
    probs = verify(root)
    if probs:
        print('\n'.join('PROBLEM ' + x for x in probs)); print('STAGE: BLOCKED (bundle files do not verify)'); return 2
    work = root / 'work'
    if (work / 'STAGED.json').is_file():
        print('STAGE: already staged (work\\STAGED.json); nothing done'); return 0
    if work.exists():
        print('STAGE: BLOCKED - a partial earlier stage exists: delete ONLY the folder ' + str(work) + ' and run Stage.cmd again'); return 2
    rr = Path(runner_root)
    if len(str(rr)) > int(B['limits']['runner_root_max_chars']):
        print(f'STAGE: BLOCKED - runner root {rr} is longer than {B["limits"]["runner_root_max_chars"]} characters'); return 2
    if rr.exists() and any(rr.iterdir()):
        print(f'STAGE: BLOCKED - runner root {rr} exists and is not empty (choose another SX_RUNNER_ROOT or empty it)'); return 2
    rec = {'stage': 'SX170-OWNER-STAGE', 'started': stamp(), 'extracted': [], 'runner_root': str(rr)}
    for e in B['extract']:
        dest = root.joinpath(*e['dest'].split('/'))
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(_abs(root, e['zip'])) as z:
            z.extractall(dest)
        miss = [x for x in e['expect'] if not dest.joinpath(*x.split('/')).exists()]
        if miss:
            print(f'STAGE: FAILED - {e["zip"]}: expected {miss}'); return 1
        rec['extracted'].append(e['dest'])
    tools = root.joinpath(*B['perf']['tools'].split('/'))
    for h, want in B['perf']['harness_sha256'].items():
        if sha(tools / Path(h).name) != want:
            print(f'STAGE: FAILED - harness {h} differs from the frozen source'); return 1
    tmp = work / '_runner'
    with zipfile.ZipFile(_abs(root, B['runner']['zip'])) as z:
        z.extractall(tmp)
    rr.mkdir(parents=True, exist_ok=True)
    top = tmp / B['runner']['top']
    for p in top.iterdir():
        shutil.move(str(p), str(rr / p.name))
    shutil.rmtree(tmp)
    pf = subprocess.run([sys.executable, '-B', 'bind_f170.py', 'preflight'], cwd=str(rr), capture_output=True, text=True)
    ev = root / 'evidence' / 'stage'
    ev.mkdir(parents=True, exist_ok=True)
    (ev / f'runner_preflight_{rec["started"]}.txt').write_text(pf.stdout + pf.stderr, encoding='utf-8')
    rec['runner_preflight'] = pf.stdout.strip().splitlines()[-1:] if pf.stdout.strip() else []
    if pf.returncode != 0 or 'PREFLIGHT CLEAN' not in pf.stdout:
        print(pf.stdout[-2000:]); print('STAGE: FAILED - the runner preflight is not clean (see evidence\\stage)'); return 1

    def spec(arts):
        out = []
        for a in arts:
            x = {k: (_abs(root, v) if k in ('portable', 'kit', 'zip', 'kitzip') else v) for k, v in a.items()}
            out.append(x)
        return {'artifacts': out}
    (work / 'perf_spec_v170.json').write_text(json.dumps(spec(B['perf']['artifacts_g4']), indent=1) + '\n', encoding='utf-8')
    if B['perf']['spec_optional']:
        (work / 'perf_spec_opt163.json').write_text(json.dumps(spec(B['perf']['artifacts_optional']), indent=1) + '\n', encoding='utf-8')
    rec['finished'] = stamp()
    (ev / f'STAGE_{rec["started"]}.json').write_text(json.dumps(rec, indent=1) + '\n', encoding='utf-8')
    (work / 'STAGED.json').write_text(json.dumps(rec, indent=1) + '\n', encoding='utf-8')
    print(f'STAGE: DONE ({len(rec["extracted"])} archives under work, runner in {rr}: {rec["runner_preflight"]})')
    return 0


def status(root, runner_root):
    rr = Path(runner_root)
    rows = [('preflight records', len(list((root / 'evidence' / 'preflight').glob('PREFLIGHT_*.json'))) if (root / 'evidence' / 'preflight').is_dir() else 0),
            ('staged', (root / 'work' / 'STAGED.json').is_file()),
            ('G4 session initialised (B0)', (root / 'work' / 'G4_v170' / 'session.json').is_file()),
            ('calibration A summary (B4)', (root / 'work' / 'NW_cal_A' / 'summary.json').is_file()),
            ('timing A folder (B5)', (root / 'work' / 'NW_tim_A').is_dir()),
            ('offline results (runner Results)', len(list((rr / 'Results').glob('SX_F170_OFFLINE_*.zip'))) if (rr / 'Results').is_dir() else 0),
            ('offline rehearsal results', len(list((rr / 'Results' / 'rehearsal').glob('*.zip'))) if (rr / 'Results' / 'rehearsal').is_dir() else 0),
            ('Excel evidence files', len([p for p in (root / 'evidence' / 'excel').rglob('*') if p.is_file()]) if (root / 'evidence' / 'excel').is_dir() else 0),
            ('collected evidence ZIPs', len(list((root / 'evidence' / 'collected').glob('*.zip'))) if (root / 'evidence' / 'collected').is_dir() else 0)]
    for k, v in rows:
        print(f'{k:36s} {v}')
    print('performance block status: "%SX_PERF_PYTHON%" -B sx_bench_frozen.py status --session "%SXB%\\work\\G4_v170" (README B)')
    return 0


SKIP_DIRS = ('host_', 'fixtures', 'tmp_', 'oracle_tmp', 'W_')


def collect(root, runner_root):
    rr = Path(runner_root)
    out_dir = root / 'evidence' / 'collected'
    out_dir.mkdir(parents=True, exist_ok=True)
    st = stamp()
    srcs = [(root / 'evidence', 'evidence'), (root / 'work' / 'G4_v170', 'perf/G4_v170'), (root / 'work' / 'OPT_v163_v170', 'perf/OPT_v163_v170'),
            (root / 'work' / 'NW_cal_A', 'perf/NW_cal_A'), (root / 'work' / 'NW_tim_A', 'perf/NW_tim_A'),
            (rr / 'Results', 'runner/Results'), (rr / 'OfflineRuns', 'runner/OfflineRuns')]
    members = {}
    for base, arc in srcs:
        if not base.is_dir():
            continue
        for p in sorted(base.rglob('*')):
            rel = p.relative_to(base)
            if not p.is_file() or rel.parts[0] == 'collected' or any(part.startswith(SKIP_DIRS) for part in rel.parts[:-1]):
                continue
            members[f'{arc}/{rel.as_posix()}'] = p
    for name in ('BINDING_F170.json', 'RUNNER_SHA256SUMS_F170.txt'):
        if (rr / name).is_file():
            members[f'runner/{name}'] = rr / name
    z = out_dir / f'SX170_OWNER_EVIDENCE_{st}.zip'
    sums = ''.join(f'{sha(p)}  {m}\n' for m, p in sorted(members.items()))
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for m, p in sorted(members.items()):
            zf.write(p, m)
        zf.writestr('SHA256SUMS.txt', sums)
    print(f'EVIDENCE: {z} ({len(members)} files) SHA-256 {sha(z)}')
    print('Send this ZIP (and keep the bundle folder) privately to the developer; nothing is deleted.')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('verify', 'stage', 'status', 'collect'))
    ap.add_argument('--bundle', required=True)
    ap.add_argument('--runner-root')
    a = ap.parse_args(argv)
    root = Path(a.bundle).resolve()
    if a.cmd == 'verify':
        probs = verify(root)
        print('\n'.join('PROBLEM ' + x for x in probs) or 'VERIFY: every bundle file matches SHA256SUMS.txt')
        return 1 if probs else 0
    if not a.runner_root:
        print('BLOCKED: --runner-root is required'); return 2
    return {'stage': stage, 'status': status, 'collect': collect}[a.cmd](root, a.runner_root)


if __name__ == '__main__':
    sys.exit(main())
'''


# ======================================================================================================== README
def readme(B: dict) -> str:
    C, R, P, T = B['candidate'], B['runner'], B['perf'], B['timing'] or {}
    tools = '%SXB%\\' + P['tools'].replace('/', '\\')
    art170 = '%SXB%\\' + [a for a in P['artifacts_g4'] if a['label'] == 'v170'][0]['portable'].replace('/', '\\')
    f151 = '%SXB%\\' + P['f151_runner'].replace('/', '\\')
    reh = B['rehearsal']
    bl_rows = '\n'.join(f'| {b["version"]} ({b["label"]}){"" if b["required"] else " OPTIONAL"} | `{Path(b["portable_zip"]).name}` `{b["portable_zip_sha256"]}` | '
                        f'`{Path(b["kit_zip"]).name}` `{b["kit_zip_sha256"]}` | {", ".join("`" + s.split("/", 2)[-1] + "`" for s in b["official_sums"])} |'
                        for b in B['baselines'])
    in_rows = '\n'.join(f'| {i["role"]} | `{i["path"]}` | `{i["sha256"]}` |' for i in B['inputs'])
    t_rows = '\n'.join(f'| {w["window"]} | {w["steps"]} | {w["estimate_h"][0]}-{w["estimate_h"][1]} h | {w["attended"]} |' for w in T.get('windows', []))
    conf = '\n'.join(f'- **{c["id"]}** {c["item"]}: {c["status"]}' for c in P['pending_owner_confirmations'])
    excel = f'The exact checklist is `{B["excel_checklist"]}` (in this bundle); follow it case by case.'
    opt_cmd = ('`Session_Init_Optional_v163.cmd`, then `"' + tools + '\\perf_block.bat" "%SXB%\\work\\OPT_v163_v170" 1` and `... 2`'
               if P['spec_optional'] else 'not staged in this bundle (no v1.6.3 inputs were included)')
    return f"""# StatExplore {C['version']} - owner bundle for the owner-attended checks (G4 + real Excel)

Private. For the owner's own Windows computer. Every path below is relative to this folder (`%SXB%`, set by `SetEnv.cmd`)
or to the runner root you choose (`%SX_RUNNER_ROOT%`); nothing assumes a drive letter or a developer folder. G4 stays
**PENDING_OWNER** until your runs exist and are reviewed; this bundle never turns anything into PASS by itself.

| Candidate | Value |
|---|---|
| Version / build commit | {C['version']} / `{C['build_commit']}` |
| `{Path(C['portable_zip']).name}` | `{C['portable_zip_sha256']}` |
| `StatExplore.exe` | `{C['exe_sha256']}` |
| `{Path(C['kit_zip']).name}` | `{C['kit_zip_sha256']}` |
| `{Path(C['source_zip']).name}` | `{C['source_zip_sha256']}` |
| Bound runner `{Path(R['zip']).name}` ({R['version']}, binding {R['binding_status']}) | `{R['sha256']}` |
| Sealed offline contract (in the runner) | `{R['offline_contract_sha256']}` |

Before anything else compare the SHA-256 of `SHA256SUMS.txt` (printed by the preflight) with the value in the
developer's delivery note. If it differs, stop.

## 1. Prerequisites

- Windows 10 / 11, 64-bit; Windows PowerShell 5.1 (built in); an account that can approve one UAC prompt (offline round).
- A Python for the performance harness: CPython {B['limits']['perf_python_version']}.x 64-bit with numpy and PyInstaller
  (`SX_PERF_PYTHON`, the full path of its `python.exe`). A Python 3.11+ for staging and the runner (`SX_FQ_PYEXE`, standard
  library only; may be the same one). Nothing is installed by this bundle.
- At least {B['limits']['disk_free_gb_min']} GB free on the drive of this folder.
- Microsoft Excel (desktop) for part C.
- Copy this folder **unchanged** to a short root, e.g. `C:\\SX170OB` (at most {B['limits']['bundle_root_max_chars']} characters). The runner
  needs its own short root (at most {R['root_max_chars']} characters, default `%SystemDrive%\\sx170fq`).
- Close StatExplore, R / RStudio, browsers, emulators and other heavy programs before each step. Use a **normal** (not
  administrator) Command Prompt for every command.

## 2. Session initialization (every new Command Prompt)

```
cd /d <this folder>
set "SX_PERF_PYTHON=<full path of the performance python.exe>"
set "SX_FQ_PYEXE=<full path of the staging python.exe>"
set "SX_RUNNER_ROOT=C:\\sx170fq"
call SetEnv.cmd
```

## 3. Preflight (read-only) and staging

```
Preflight.cmd
Stage.cmd
Preflight.cmd
```

The preflight verifies every file of this folder against `SHA256SUMS.txt` (relative paths), the prerequisites, the
firewall (every profile enabled, no `SX170-OFFLINE-*` rule left) and the roots, and writes
`evidence\\preflight\\PREFLIGHT_<stamp>.json`. It must end with `PREFLIGHT: READY`. `Stage.cmd` extracts the frozen
source (performance harness), the portables and kits under `work\\`, the bound runner into `%SX_RUNNER_ROOT%` (its own
`bind_f170.py preflight` must print `PREFLIGHT CLEAN`) and writes the performance specs. Run the preflight again after
staging (the runner root is then a staged F170 runner).

## A. Offline test G4 (OWN-160-02 method, final v1.7.0 portable) - one UAC prompt per round, attended

**Status: OWNER_DEFERRED** (OWN-170-10: the owner deferred the offline checks on 2026-12-24). The steps stay in this
bundle for when the owner runs them; until then the offline round is recorded as deferred, never as passed.

Scoped offline controls: each round creates temporary Windows Firewall **outbound-block rules scoped to only** the
executables of the portable found on disk (one rule per program, `SX170-OFFLINE-<stamp>-<n>`), checks a **positive
network control** before / during / after (reachable before and after, blocked during), runs the offline workload and
always removes exactly its own rules, writing a cleanup record and a **restoration proof** (unrelated rules, every
firewall profile and the netsh state equal before and after). Declining the UAC prompt gives BLOCKED and creates nothing.
**The general firewall stays enabled; never disable it.** The 20 s GUI smoke: a StatExplore window opens by itself for
about 20 seconds and closes by itself; do not touch it; note whether an error dialog appeared.

### A1. Rehearsal contract (official v1.6.3 bytes; method evidence only, never candidate evidence)

Contract `{reh['contract']}` (`{reh['contract_sha256']}`, status REHEARSAL; v1.6.3 portable `{reh['portable_zip_sha256']}`,
kit `{reh['kit_zip_sha256']}`).

```
cd /d "%SX_RUNNER_ROOT%"
"%SX_FQ_PYEXE%" -B f170_offline.py round --contract "%SXB%\\{reh['contract'].replace('/', chr(92))}" --portable-zip "%SXB%\\{reh['portable_zip'].replace('/', chr(92))}" --kit-zip "%SXB%\\{reh['kit_zip'].replace('/', chr(92))}" --runs-dir "%SX_RUNNER_ROOT%\\OfflineRuns\\rehearsal" --results-dir "%SX_RUNNER_ROOT%\\Results\\rehearsal"
```

### A2. Candidate contract (the qualification run)

The sealed contract `contracts\\offline_f170.json` of the bound runner (`{R['offline_contract_sha256']}`).

```
cd /d "%SX_RUNNER_ROOT%"
Run_Offline_F170.cmd "%SXB%\\{C['portable_zip'].replace('/', chr(92))}" "%SXB%\\{C['kit_zip'].replace('/', chr(92))}"
```

Result line `Status: PASS / FAIL / BLOCKED`; evidence `%SX_RUNNER_ROOT%\\Results\\SX_F170_OFFLINE_<stamp>.zip`. Keep every
result, also FAIL or BLOCKED. Afterwards run `Preflight.cmd` again: it must show every firewall profile enabled and no
`SX170-OFFLINE-*` rule (restoration check).

## B. Matched performance (PERF170-REV-1; OWN-170-08)

Comparison design and thresholds unchanged; required baselines v1.4.0 / v1.5.0 / v1.5.1; the timing target is
this final v1.7.0 portable (optional block v1.6.3). Before running, confirm:

{conf}

### Timing specification (re-estimated for v1.7.0)

{T.get('basis', '')}

| Window | Steps | Estimate | Attended |
|---|---|---|---|
{t_rows}

Required: about {T.get('required_total_h', ['?', '?'])[0]}-{T.get('required_total_h', ['?', '?'])[1]} h in {T.get('required_windows', '?')} windows. Optional historical block: +{(T.get('optional') or {}).get('estimate_h', ['?'])[0]} h in {(T.get('optional') or {}).get('windows', '?')} windows. {T.get('conditional', '')}

### B0. Session initialization (no timing, once)

```
Session_Init.cmd
```

It prints the harness's own block estimate for this computer (log `evidence\\perf\\init_log.txt`). A REFUSED line means
nothing was timed: send the log to the developer.

### B1-B3. Matched four-version blocks (~2.3 h each, one idle window each)

```
"{tools}\\perf_block.bat" "%SXB%\\work\\G4_v170" 1
"{tools}\\perf_block.bat" "%SXB%\\work\\G4_v170" 2
"{tools}\\perf_block.bat" "%SXB%\\work\\G4_v170" 3
```

Each block verifies the artifacts, prints the attestation and waits for **Enter**; then leave the PC idle. **Check the
first run's `loaded=` line before walking away** (it must not say LOADED). Only after a LOADED or killed repetition:
block 4. Status: `"%SX_PERF_PYTHON%" -B "{tools}\\sx_bench_frozen.py" status --session "%SXB%\\work\\G4_v170"`.

### B4. Calibration A, then B5 timing A (new-only workloads; the id list in quotes)

```
"{tools}\\perf_new_block.bat" calibration "{art170}" "%SXB%\\work\\NW_cal_A" "{P['new_workloads']}" "{f151}"
"{tools}\\perf_new_block.bat" timing "{art170}" "%SXB%\\work\\NW_tim_A" "{P['new_workloads']}" "{f151}" "%SXB%\\work\\NW_cal_A\\summary.json"
```

After the last block: `"%SX_PERF_PYTHON%" -B "{tools}\\sx_bench_frozen.py" compare-session --session "%SXB%\\work\\G4_v170"`.

### O. Optional historical v1.6.3 block (only after PERF170-C2; separate, never part of G4)

{opt_cmd}.

## C. Real Excel checks §2.23 (owner-run; PENDING until run)

{excel}

Cases (exact rows, settings and report lines in the checklist; every expected line was produced on the candidate's
source tree): C1 AUD161-001 blank Excel date (numeric coding refused / date coding counts the missing time), C2
AUD162-001 the text "now", C3 fixed-date duplicate control, C4 two distinct dates, C5 clock-dependent origins, C6
AUD163-001 (v1.6.4) invalid UTC offset minutes +01:60 / +00:99 refused before any write and the +02:00 control giving
3,600 seconds. Status of every case: PENDING until you run it on the final portable. Save workbooks, screenshots and
`EXCEL_RESULTS.txt` in `evidence\\excel\\`.

## Interruption recovery

- Offline round interrupted (window closed, PC restarted): from `%SX_RUNNER_ROOT%` run `Run_Offline_F170.cmd -cleanup <stamp>`
  (one more UAC prompt; `<stamp>` names the run folder under `OfflineRuns`), then `Preflight.cmd` (no `SX170-OFFLINE-*` rule,
  every firewall profile enabled). Keep the interrupted run folder (it is evidence).
- Performance block interrupted: do nothing to `work\\G4_v170`; re-run the same block command (the harness resumes whole
  repetitions); a re-run block is never an edit of results. `Status.cmd` lists what exists.
- Staging interrupted: delete only the `work` folder (never `evidence`) and run `Stage.cmd` again; an interrupted runner
  extraction: empty `%SX_RUNNER_ROOT%` first.
- Never delete a session, results ZIP, run folder or preflight record.

## Evidence collection

```
Collect_Evidence.cmd
```

Writes `evidence\\collected\\SX170_OWNER_EVIDENCE_<stamp>.zip` (preflight / stage records, performance sessions without the
copied application folders, offline results and session folders, the Excel folder, the runner binding) with its own
`SHA256SUMS.txt`, and prints its SHA-256. Send it privately to the developer; keep the bundle folder.

## Baseline hashes (PERF170-REV-1; the harness re-verifies them at init and every block)

| Version | Portable | Kit | Official sums |
|---|---|---|---|
{bl_rows}

## Inputs (every file is also in SHA256SUMS.txt)

| Role | File | SHA-256 |
|---|---|---|
{in_rows}

Performance protocol `{P['protocol']}` `{P['protocol_sha256']}`; optional block `{P['protocol_optional']}`
`{P['protocol_optional_sha256']}`; harness (frozen source): {', '.join(f'`{Path(k).name}` `{v}`' for k, v in P['harness_sha256'].items())}.
"""


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__); return 64
    try:
        root = build(Path(argv[0]), Path(argv[1]))
    except Refused as e:
        print(e); return 1
    print(f'BUNDLE: {root} ({sum(1 for p in root.rglob("*") if p.is_file())} files); SHA256SUMS.txt {sha(root / "SHA256SUMS.txt")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
