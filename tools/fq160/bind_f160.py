"""Bind / seal runner 1.0.0-F160.0 to the frozen v1.6.0 candidate (successor of tools/bind_f151.py; same principles).

    python bind_f160.py <subcommand> [options]          (run in the assembled runner folder; BINDING_F160.json there)

Principles (inherited): every value is computed from artifacts, cross-checked, then BINDING_F160.json is written ONCE at
the end of a subcommand; a refusal prints REFUSED[<reason>] and writes nothing; a bound value is never replaced by a
different one (that is a REBIND: start from a fresh runner copy and record why); re-running with the same artifacts
changes nothing; the application is never run; git is read-only.

Subcommands (dependency order; `coverage` lists placeholder -> subcommand):
  coverage                     placeholder table; must end "N placeholders; 0 without an owning subcommand"
  hashes     --source Z --portable Z --kit Z --ata Z [--pf018 Z --pf018-public Z]
                               archive names (predeclared) + SHA-256, the exe / Rscript / _build.json members
  provenance --source Z --portable Z --git <git command> --repo <repo>
                               ZIP comment = build commit = _build.json commit; worker.R / packages.lock.json pins;
                               ancestry: v1.5.1 2d8f5fd, v1.5.0 241076d, v1.4.0 fa919a9 are ancestors
  acceptance --contract <candidate src/statexplore/acceptance/contract.py> --inherited <contracts/acceptance_f151.json>
                               f160_rules.check_acceptance_contract; writes contracts/acceptance_f160.json (BOUND)
  ata        --ata Z --pilot-run <ATA_Pilot_*.zip> --configured-recon <recon.json> --env-bat <private env.bat>
                               adapter 0.11.0 / ATA-CONTRACT-1.10.0 / 48 cases / 2 refusals / 32 GUI / 55 anchors /
                               CANDIDATE_INVENTORY_1.6.0; configured suite ACCOUNTED + RECONCILED (inherited 429 kept)
  groups     --roster <roster.json> --declared <declared_skips.json>
                               the frozen roster (roster_freeze.py) and the predeclared skips
  perf       --session <session.json of sx_bench_frozen 1.1.0> --harness <tools/sx_bench_frozen.py>
                               the 4 artifacts (official v1.4.0 / v1.5.0 / v1.5.1 hashes + this candidate), seed, blocks
  offline    --contract <contracts/offline_f160.json bound copy>
                               the program inventory of the candidate portable (f160_offline.py inventory)
  seal                         SHA-256 of every contract file (refused while any has a placeholder)
  evidence   --q1 <SX_F160_Q1_*.zip> --after-review
                               the reviewed Q1 archive (Q2 then refuses any other)
  status                       the remaining placeholders
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import f160_rules as R  # noqa: E402

MARK = '@@UNBOUND'
BINDING = HERE / 'BINDING_F160.json'
OWNERS = {  # placeholder path prefix -> owning subcommand
    'inputs.': 'hashes', 'runtime.': 'hashes', 'candidate.build_commit': 'provenance', 'candidate.src_digest': 'provenance',
    'candidate.ancestry_checked': 'provenance', 'acceptance_kit.': 'acceptance', 'ata.': 'ata', 'source_suites.': 'groups',
    'perf.': 'perf', 'offline.': 'offline', 'contract_files.': 'seal', 'evidence.': 'evidence'}


def skeleton() -> dict:
    u = lambda what: f'{MARK}: {what}'  # noqa: E731
    return {
        'type': 'SX-FQ-BINDING', 'runner': R.VERSION, 'predecessor_runner': R.PREDECESSOR, 'binding_status': 'UNBOUND',
        'placeholder_rule': f'values starting with {MARK} are placeholders; every real stage refuses while one it needs remains',
        'candidate': {'version': R.CANDIDATE_VERSION, 'candidate_label_in_build_json': None, 'source_root': R.SOURCE_ROOT,
                      'build_commit': u('provenance'), 'src_digest': u('provenance'), 'ancestors': R.ANCESTORS,
                      'ancestry_checked': u('provenance'), 'source_pins': R.SOURCE_PINS},
        'inputs': {k: {'name': n, 'sha256': u('hashes')} for k, n in R.ARCHIVES.items()},
        'runtime': {'StatExplore.exe': u('hashes'), 'R/bin/x64/Rscript.exe': u('hashes'), '_internal/statexplore/_build.json': u('hashes')},
        'acceptance_kit': {'contract': R.ACCEPTANCE_CONTRACT, 'inherited_contract': R.INHERITED_ACCEPTANCE,
                           'inherited_contract_file': 'contracts/acceptance_f151.json', 'checks': u('acceptance'),
                           'measurements': u('acceptance'), 'new_cases': R.NEW_CASES, 'v16_ids': R.V16_IDS,
                           'fixture_substitution': {k: list(v) for k, v in R.FIXTURE_SUBSTITUTION.items()}},
        'ata': {**R.ATA_REFERENCE, 'kit_sha256': u('ata'), 'pilot_run_sha256': u('ata'), 'runtime_files_verified': u('ata'),
                'configured_testcases': u('ata'), 'configured_subtests': u('ata'), 'configured_env_bat_sha256': u('ata')},
        'source_suites': {'stages': R.SOURCE_STAGES + [R.ATA_SUITE_STAGE], 'roster_sha256': u('groups'), 'total_nodes': u('groups'),
                          'tree_sha256': u('groups'), 'declared_skips_sha256': u('groups'), 'declared_skips': u('groups')},
        'perf': {'disposition': R.DISPOSITIONS['perf'], 'harness': 'SX-BENCH-FROZEN 1.1.0', 'harness_sha256': u('perf'),
                 'session_sha256': u('perf'), 'seed': 20261214, 'warmups': 2, 'repeats': 20, 'artifacts': u('perf')},
        'offline': {'disposition': R.DISPOSITIONS['offline'], 'contract_sha256': u('offline'), 'programs': u('offline')},
        'contract_files': {'contracts/acceptance_f160.json': u('seal'), 'contracts/stage_inventory_f160.json': u('seal'),
                           'contracts/offline_f160.json': u('seal'), 'contracts/declared_skips_f160.json': u('seal')},
        'evidence': {'q1_zip_name': u('evidence'), 'q1_zip_sha256': u('evidence')}}


def placeholders(obj, prefix='') -> list[str]:
    if isinstance(obj, dict):
        return [p for k, v in obj.items() for p in placeholders(v, f'{prefix}{k}.')]
    if isinstance(obj, list):
        return [p for i, v in enumerate(obj) for p in placeholders(v, f'{prefix}{i}.')]
    return [prefix[:-1]] if isinstance(obj, str) and obj.startswith(MARK) else []


def owner(path: str) -> str | None:
    return next((s for p, s in OWNERS.items() if path.startswith(p) or path == p), None)


def load(path=BINDING) -> dict:
    if not path.is_file():
        return skeleton()
    b = json.loads(path.read_text(encoding='utf-8'))
    if b.get('runner') != R.VERSION:
        R.refuse('BINDING_MALFORMED', f'{path.name} is a binding of runner {b.get("runner")}, not {R.VERSION}')
    return b


def put(b: dict, dotted: str, value):
    """Set a placeholder; an already bound DIFFERENT value is a rebind (refused); the same value is a no-op."""
    keys = dotted.split('.'); d = b
    for k in keys[:-1]:
        d = d[k]
    old = d[keys[-1]]
    if isinstance(old, str) and old.startswith(MARK):
        d[keys[-1]] = value
    elif old != value:
        R.refuse('REBIND', f'{dotted} is bound to {str(old)[:40]!r}; refusing {str(value)[:40]!r} (start from a fresh runner copy)')


def save(b: dict, path=BINDING):
    b['binding_status'] = 'BOUND' if not placeholders(b) else 'PARTIAL'
    path.write_text(json.dumps(b, indent=1, sort_keys=False) + '\n', encoding='utf-8')


def zsha(z: zipfile.ZipFile, suffix: str) -> tuple[str, bytes]:
    names = [n for n in z.namelist() if n.endswith(suffix)]
    if len(names) != 1:
        R.refuse('ARCHIVE_HASH_MISMATCH', f'{suffix}: {len(names)} members')
    data = z.read(names[0]); return hashlib.sha256(data).hexdigest(), data


# ------------------------------------------------------------------------------------------------ subcommands
def cmd_hashes(b, a):
    for key, p in (('source', a.source), ('portable', a.portable), ('kit', a.kit), ('ata', a.ata), ('pf018', a.pf018),
                   ('pf018_public', a.pf018_public)):
        if p is None:
            continue
        if p.name != R.ARCHIVES[key]:
            R.refuse('ARCHIVE_HASH_MISMATCH', f'{p.name} is not the predeclared {R.ARCHIVES[key]}')
        put(b, f'inputs.{key}.sha256', R.sha(p))
    with zipfile.ZipFile(a.portable) as z:
        for member in ('StatExplore.exe', 'R/bin/x64/Rscript.exe', '_internal/statexplore/_build.json'):
            h, data = zsha(z, 'StatExplore/' + member)
            put(b, f'runtime.{member}', h)
        bj = json.loads(data.decode('utf-8'))
        if bj.get('version') != R.CANDIDATE_VERSION or bj.get('candidate') is not None or bj.get('clean') is not True:
            R.refuse('CONTRACT_MISMATCH', f'_build.json version {bj.get("version")} candidate {bj.get("candidate")} clean {bj.get("clean")}')


def cmd_provenance(b, a):
    with zipfile.ZipFile(a.source) as z:
        commit = z.comment.decode('ascii', 'replace').strip()
        for rel, pre in R.SOURCE_PINS.items():
            if not hashlib.sha256(z.read(f'{R.SOURCE_ROOT}/{rel}')).hexdigest().startswith(pre):
                R.refuse('RUNTIME_HASH_MISMATCH', f'{rel} differs from its predeclared pin {pre}')
    with zipfile.ZipFile(a.portable) as z:
        bj = json.loads(z.read('StatExplore/_internal/statexplore/_build.json').decode('utf-8'))
    if not commit or bj.get('commit', '')[:12] != commit[:12]:
        R.refuse('CONTRACT_MISMATCH', f'source ZIP comment {commit[:12]!r} != _build.json commit {bj.get("commit", "")[:12]!r}')
    full = subprocess.run(a.git.split() + ['-C', str(a.repo), 'rev-parse', commit], capture_output=True, text=True).stdout.strip()
    for tag, anc in R.ANCESTORS.items():
        rc = subprocess.run(a.git.split() + ['-C', str(a.repo), 'merge-base', '--is-ancestor', anc, full], capture_output=True).returncode
        if rc != 0:
            R.refuse('CONTRACT_MISMATCH', f'{tag} {anc[:12]} is not an ancestor of the build {full[:12]} (rc {rc})')
    put(b, 'candidate.build_commit', full); put(b, 'candidate.src_digest', bj.get('src_digest'))
    put(b, 'candidate.ancestry_checked', sorted(R.ANCESTORS))


def _contract_module(path: Path):
    import importlib.util
    spec = importlib.util.spec_from_file_location('candidate_contract', path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)   # the contract module is data + stdlib only
    return m


def cmd_acceptance(b, a):
    new = R.contract_from_module(_contract_module(a.contract))
    inh = json.loads(a.inherited.read_text(encoding='utf-8'))
    inh.setdefault('case_fixtures', None)
    if inh.get('case_fixtures') is None:
        inh.pop('case_fixtures'); new_cf = new.pop('case_fixtures')
    else:
        new_cf = None
    res = R.check_acceptance_contract(new, inh)
    if new_cf is not None:
        new['case_fixtures'] = new_cf
    put(b, 'acceptance_kit.checks', res['checks']); put(b, 'acceptance_kit.measurements', res['measurements'])
    out = HERE / 'contracts' / 'acceptance_f160.json'
    out.write_text(json.dumps({'status': 'BOUND', **new}, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def cmd_ata(b, a):
    A = R.ATA_REFERENCE
    put(b, 'ata.kit_sha256', R.sha(a.ata)); put(b, 'ata.pilot_run_sha256', R.sha(a.pilot_run))
    with zipfile.ZipFile(a.pilot_run) as z:
        m = json.loads(z.read('run_manifest.json')); s = json.loads(z.read('summary.json'))
    if (m['adapter'], m['contract'], m['runtime_rule'], m['mode']) != (A['adapter'], A['contract'], A['runtime_rule'], 'FROZEN_QA_PILOT_UNACCEPTED_HOST'):
        R.refuse('CONTRACT_MISMATCH', f'pilot run {m["adapter"]} / {m["contract"]} / {m["runtime_rule"]} / {m["mode"]}')
    ids = [x['case_id'] for x in s]
    if len(ids) != A['cases'] or not set(A['new_cases']) <= set(ids):
        R.refuse('CONTRACT_MISMATCH', f'pilot planned {len(ids)} cases')
    st = {x['case_id']: x['status'] for x in s}
    bad = [c for c, v in st.items() if v != ('REFUSAL_PASS' if c in A['refusal_cases'] else 'CONTRACT_PASS')]
    gui = [x['case_id'] for x in s if x.get('gui', {}).get('status') == 'GUI_PASS']
    if bad or len(gui) != A['gui_cases']:
        R.refuse('CONTRACT_MISMATCH', f'pilot not all pass: {bad[:5]}; GUI_PASS {len(gui)}')
    put(b, 'ata.runtime_files_verified', m['runtime_files_verified'])
    rec = json.loads(a.configured_recon.read_text(encoding='utf-8'))
    if rec.get('status') not in ('ACCOUNTED', 'RECONCILED') or rec.get('testcases', 0) < A['inherited_configured_inventory']:
        R.refuse('CONTRACT_MISMATCH', f'configured suite {rec.get("status")} {rec.get("testcases")} (inherited inventory {A["inherited_configured_inventory"]})')
    put(b, 'ata.configured_testcases', rec['testcases']); put(b, 'ata.configured_subtests', rec.get('subtests', 0))
    text = a.env_bat.read_text(encoding='utf-8', errors='replace')
    if 'set ATA_REQUIRE_FROZEN=1' not in text.replace('\r', ''):
        R.refuse('CONTRACT_MISMATCH', 'env.bat does not set ATA_REQUIRE_FROZEN=1')
    put(b, 'ata.configured_env_bat_sha256', R.sha(a.env_bat))


def cmd_groups(b, a):
    r = json.loads(a.roster.read_text(encoding='utf-8'))
    if r.get('runner') != R.VERSION or r.get('collect_errors') or r.get('declarations_matching_nothing') or r.get('mandatory_stages_empty'):
        R.refuse('ROSTER_INVALID', 'not a clean frozen roster')
    if sorted(r['stages']) != sorted(R.SOURCE_STAGES + [R.ATA_SUITE_STAGE]):
        R.refuse('CONTRACT_MISMATCH', 'roster stages differ from the predeclared ones')
    R.check_suite_files({s: v['files'] for s, v in r['stages'].items() if s != R.ATA_SUITE_STAGE})
    if R.sha(a.declared) != r['declared_skips_sha256']:
        R.refuse('ROSTER_MISMATCH', 'declared skips differ from the frozen ones')
    d = R.load_declared(a.declared)
    put(b, 'source_suites.roster_sha256', R.sha(a.roster)); put(b, 'source_suites.total_nodes', r['total'])
    put(b, 'source_suites.tree_sha256', r['tree_sha256']); put(b, 'source_suites.declared_skips_sha256', R.sha(a.declared))
    put(b, 'source_suites.declared_skips', len(d['skips']))
    (HERE / 'contracts' / 'declared_skips_f160.json').write_bytes(a.declared.read_bytes())


def cmd_perf(b, a):
    s = json.loads(a.session.read_text(encoding='utf-8'))
    if 'SX-BENCH-FROZEN 1.1.0' not in json.dumps(s)[:2000] and s.get('harness') != 'SX-BENCH-FROZEN 1.1.0':
        R.refuse('CONTRACT_MISMATCH', 'the session was not written by SX-BENCH-FROZEN 1.1.0')
    put(b, 'perf.harness_sha256', R.sha(a.harness)); put(b, 'perf.session_sha256', R.sha(a.session))
    put(b, 'perf.artifacts', s.get('artifacts'))


def cmd_offline(b, a):
    c = json.loads(a.contract.read_text(encoding='utf-8'))
    if placeholders(c) or any(isinstance(v, str) and v.startswith(MARK) for v in json.dumps(c).split('"')):
        R.refuse('UNBOUND_PLACEHOLDER', 'the offline contract still has placeholders')
    put(b, 'offline.contract_sha256', R.sha(a.contract)); put(b, 'offline.programs', c.get('programs'))
    (HERE / 'contracts' / 'offline_f160.json').write_bytes(a.contract.read_bytes())


def cmd_seal(b, a):
    for rel in list(b['contract_files']):
        p = HERE / rel
        if not p.is_file():
            R.refuse('UNBOUND_PLACEHOLDER', f'{rel} missing')
        if MARK in p.read_text(encoding='utf-8'):
            R.refuse('UNBOUND_PLACEHOLDER', f'{rel} still has a placeholder')
        put(b, f'contract_files.{rel}', R.sha(p))


def cmd_evidence(b, a):
    if not a.after_review:
        R.refuse('BINDING_MALFORMED', 'evidence binds only after the Q1 review (--after-review)')
    if not a.q1.name.startswith('SX_F160_Q1_'):
        R.refuse('CONTRACT_MISMATCH', f'{a.q1.name} is not a Q1 archive of this runner')
    put(b, 'evidence.q1_zip_name', a.q1.name); put(b, 'evidence.q1_zip_sha256', R.sha(a.q1))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(); sp = p.add_subparsers(dest='cmd', required=True)
    sp.add_parser('coverage'); sp.add_parser('status'); sp.add_parser('seal')
    h = sp.add_parser('hashes')
    for k in ('source', 'portable', 'kit', 'ata'):
        h.add_argument('--' + k, type=Path, required=True)
    h.add_argument('--pf018', type=Path); h.add_argument('--pf018-public', type=Path)
    v = sp.add_parser('provenance'); v.add_argument('--source', type=Path, required=True); v.add_argument('--portable', type=Path, required=True)
    v.add_argument('--git', default='git'); v.add_argument('--repo', type=Path, required=True)
    c = sp.add_parser('acceptance'); c.add_argument('--contract', type=Path, required=True); c.add_argument('--inherited', type=Path, required=True)
    t = sp.add_parser('ata')
    for k in ('ata', 'pilot-run', 'configured-recon', 'env-bat'):
        t.add_argument('--' + k, type=Path, required=True)
    g = sp.add_parser('groups'); g.add_argument('--roster', type=Path, required=True); g.add_argument('--declared', type=Path, required=True)
    f = sp.add_parser('perf'); f.add_argument('--session', type=Path, required=True); f.add_argument('--harness', type=Path, required=True)
    o = sp.add_parser('offline'); o.add_argument('--contract', type=Path, required=True)
    e = sp.add_parser('evidence'); e.add_argument('--q1', type=Path, required=True); e.add_argument('--after-review', action='store_true')
    a = p.parse_args(argv)
    try:
        b = load()
        if a.cmd in ('coverage', 'status'):
            ph = placeholders(b); orphans = [x for x in ph if owner(x) is None]
            for x in ph:
                print(f'{x:55s} -> {owner(x)}')
            print(f'{len(ph)} placeholders; {len(orphans)} without an owning subcommand {orphans}')
            return 0 if not orphans else 1
        fn = {'hashes': cmd_hashes, 'provenance': cmd_provenance, 'acceptance': cmd_acceptance, 'ata': cmd_ata, 'groups': cmd_groups,
              'perf': cmd_perf, 'offline': cmd_offline, 'seal': cmd_seal, 'evidence': cmd_evidence}[a.cmd]
        fn(b, a)
        save(b)
    except R.Refused as e:
        print(e); return 1
    print(f'{a.cmd}: bound; {len(placeholders(b))} placeholders remain')
    return 0


if __name__ == '__main__':
    sys.exit(main())
