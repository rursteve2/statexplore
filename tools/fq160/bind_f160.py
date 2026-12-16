"""Bind / seal runner 1.0.0-F160.0 to the frozen v1.6.0 candidate (run in the ASSEMBLED runner folder: mk_runner.py writes
an UNBOUND BINDING_F160.json in the inherited F151 layout, which every ported stage reads).

    python bind_f160.py <subcommand> [options]

Principles (inherited from bind_f151): values are computed from artifacts and cross-checked; BINDING_F160.json and any
contract file are written ONCE at the end of a subcommand; a refusal prints REFUSED[<reason>] and writes nothing; a
bound value is never replaced by a different one (REBIND refused: start from a fresh runner copy); git is read-only; the
application is never run.

  coverage / status            remaining placeholders -> owning subcommand ("N placeholders; 0 without an owning subcommand")
  hashes      --source Z --portable Z --kit Z --ata Z [--pf018 Z]
  provenance  --source Z --portable Z --repo R [--git git]     ancestry 2d8f5fd (v1.5.1) + 241076d + fa919a9
  inventory   --portable-dir D --ata-root <qa/ata_adapter of the candidate source> --a2-portable <Alpha.2 portable ZIP>
  acceptance  --contract <candidate src/statexplore/acceptance/contract.py>
  ata         --pilot-run <ATA_Pilot_*.zip> --configured-recon <recon.json> --env-bat <private env.bat>
  groups      --collect <collect JSON of tools/collect_groups_f160.py> --declared <F160-SKIPS/1 JSON> --source-dir <src root>
  recovery    --source-dir <candidate source root>
  perf        --session <sx_bench_frozen 1.1.0 session.json> --source-dir <src root> --calibration <PERFNEW calibration JSON>
  offline     --contract <bound offline_f160.json>
  seal        contract files -> SHA-256
  evidence    --q1 <SX_F160_Q1_*.zip> --after-review
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import f160_rules as R  # noqa: E402

MARK = '@@UNBOUND'
BF = ROOT / 'BINDING_F160.json'
TYPE = 'StatExplore final qualification binding'
OWNERS = {'candidate.': 'provenance', 'inputs.pf018': 'hashes (--pf018)', 'inputs.': 'hashes', 'runtime.': 'hashes',
          'runtime_inventory.portable_files': 'hashes', 'runtime_inventory.': 'inventory', 'acceptance_kit.': 'acceptance',
          'ata.': 'ata', 'source_suites.of_record_note': 'groups', 'source_suites.total_nodes': 'groups',
          'source_suites.developer_declared_skips': 'groups', 'source_suites.': 'seal', 'contract_files.': 'seal',
          'perf.': 'perf', 'offline.': 'offline', 'evidence.': 'evidence'}
PERF_LATE = 'contracts/perf_f160.json'   # the only contract file that may be sealed after Q1 / Q2 (bound by `perf`)
FNV_NOTE = 'FNV-1a 64 over the node ids in UTF-16 order (= b3_extra.fnv)'
Q2_SUITES = {   # predeclared file selections of the two Q2-only v1.6 stages (substrings of tests/test_v160_*.py names)
    'q2_v160_adversarial': ('refus', 'leakage', 'adverse', 'boundary', 'privacy_gate'),
    'q2_v160_independent_seeds': ('calibrat', 'power_engine', 'efa_rng', 'mi_pmm'),
}


def refuse(reason: str, detail: str):
    raise R.Refused(reason, detail)


def need(ok, detail, reason='CONTRACT_MISMATCH'):
    if not ok:
        refuse(reason, detail)


def placeholders(o, p='') -> list[str]:
    if isinstance(o, dict):
        return [x for k, v in o.items() for x in placeholders(v, f'{p}{k}.')]
    if isinstance(o, list):
        return [x for i, v in enumerate(o) for x in placeholders(v, f'{p}{i}.')]
    return [p[:-1]] if isinstance(o, str) and o.startswith(MARK) else []


def open_placeholders(o) -> list[str]:
    """Placeholder VALUES of a contract file (keys named reference_* are history and exempt, as f160_offline.py's rule;
    text that merely mentions the marker, e.g. a binding_rule sentence, is not a placeholder)."""
    return [p for p in placeholders(o) if not p.split('.')[0].startswith('reference_')]


def is_skeleton(p: Path) -> bool:
    try:
        return bool(open_placeholders(json.loads(p.read_text(encoding='utf-8'))))
    except ValueError:
        return MARK in p.read_text(encoding='utf-8')


def owner(path: str):
    return next((s for k, s in OWNERS.items() if path.startswith(k)), None)


def load() -> dict:
    need(BF.is_file(), f'{BF.name} missing (assemble the runner with mk_runner.py)', 'BINDING_MALFORMED')
    b = json.loads(BF.read_text(encoding='utf-8'))
    need(b.get('type') == TYPE and b.get('runner') == R.VERSION, f'{BF.name} is not an F160 binding', 'BINDING_MALFORMED')
    return b


def split_path(d: dict, dotted: str) -> list[str]:
    """Split a dotted binding path into keys; a key that itself contains dots (a file name such as runtime.StatExplore.exe
    or contract_files.contracts/acceptance_f160.json) is matched against the keys that exist at its level."""
    keys, rest = [], dotted
    while '.' in rest:
        if isinstance(d, dict) and rest in d:
            break
        parts = rest.split('.')
        hit = next((i for i in range(len(parts) - 1, 0, -1) if isinstance(d, dict) and '.'.join(parts[:i]) in d
                    and isinstance(d['.'.join(parts[:i])], dict)), 1)
        head = '.'.join(parts[:hit]); keys.append(head); rest = '.'.join(parts[hit:])
        d = d.get(head, {}) if isinstance(d, dict) else {}
    return keys + [rest]


def put(b: dict, dotted: str, value):
    keys = split_path(b, dotted); d = b
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    old = d.get(keys[-1])
    if old is None or (isinstance(old, str) and old.startswith(MARK)):
        d[keys[-1]] = value
    elif old != value:
        refuse('REBIND', f'{dotted} is bound to {str(old)[:40]!r}; refusing {str(value)[:40]!r} (start from a fresh runner copy)')


def dump_bytes(o) -> bytes:
    return (json.dumps(o, indent=1, sort_keys=True) + '\n').encode('utf-8')


def commit(b: dict, files: dict | None = None):
    """Write the contract files and the binding once (everything was computed before)."""
    for rel, data in (files or {}).items():
        p = ROOT / rel
        if p.is_file() and not is_skeleton(p) and p.read_bytes() != data:
            refuse('REBIND', f'{rel} is already bound with other bytes')
    for rel, data in (files or {}).items():
        (ROOT / rel).parent.mkdir(parents=True, exist_ok=True); (ROOT / rel).write_bytes(data)
    b['binding_status'] = 'BOUND' if not placeholders(b) else 'PARTIAL'
    BF.write_text(json.dumps(b, indent=1) + '\n', encoding='utf-8', newline='\n')


def zmember(z, suffix):
    names = [n for n in z.namelist() if n.endswith(suffix)]
    need(len(names) == 1, f'{suffix}: {len(names)} members', 'ARCHIVE_HASH_MISMATCH')
    return z.read(names[0])


def fnv(ids):
    h = 14695981039346656037
    for byte in ('\n'.join(sorted(ids, key=lambda x: x.encode('utf-16-be', errors='surrogatepass'))) + '\n').encode('utf-8'):
        h = ((h ^ byte) * 1099511628211) & ((1 << 64) - 1)
    return f'{h:016x}'


# ---------------------------------------------------------------------------------------------------- subcommands
def cmd_hashes(b, a):
    for key, p in (('source', a.source), ('portable', a.portable), ('acceptance_fixtures', a.kit), ('ata', a.ata), ('pf018', a.pf018)):
        if p is None:
            continue
        need(p.name == b['inputs'][key]['name'], f'{p.name} is not the predeclared {b["inputs"][key]["name"]}', 'ARCHIVE_HASH_MISMATCH')
        if key == 'pf018':      # the assembled PF v0.18.0 (tools/pf018/build_pf018.py), pinned in f160_rules
            need(R.sha(p) == R.PF018_SHA256, f'{p.name} is not the assembled PF v0.18.0 ({R.PF018_SHA256[:12]}...)',
                 'ARCHIVE_HASH_MISMATCH')
        put(b, f'inputs.{key}.sha256', R.sha(p))
    with zipfile.ZipFile(a.portable) as z:
        for rel in [k for k in b['runtime'] if k != '_internal/statexplore/r/worker.R']:
            put(b, f'runtime.{rel}', hashlib.sha256(zmember(z, 'StatExplore/' + rel)).hexdigest())
        need(hashlib.sha256(zmember(z, 'StatExplore/_internal/statexplore/r/worker.R')).hexdigest() == b['runtime']['_internal/statexplore/r/worker.R'],
             'bundled worker.R differs from the predeclared pin', 'RUNTIME_HASH_MISMATCH')
        bj = json.loads(zmember(z, 'StatExplore/_internal/statexplore/_build.json'))
        need(bj.get('version') == R.CANDIDATE_VERSION and bj.get('candidate') is None and bj.get('clean') is True,
             f'_build.json version {bj.get("version")} candidate {bj.get("candidate")} clean {bj.get("clean")}')
        put(b, 'runtime_inventory.portable_files', len([i for i in z.infolist() if not i.is_dir()]))


def cmd_provenance(b, a):
    with zipfile.ZipFile(a.source) as z:
        commit_id = z.comment.decode('ascii', 'replace').strip()
        for rel, h in b['candidate']['source_pins'].items():
            need(hashlib.sha256(z.read(f'{R.SOURCE_ROOT}/{rel}')).hexdigest() == h, f'{rel} differs from its predeclared pin', 'RUNTIME_HASH_MISMATCH')
    with zipfile.ZipFile(a.portable) as z:
        bj = json.loads(zmember(z, 'StatExplore/_internal/statexplore/_build.json'))
    need(len(commit_id) == 40 and bj.get('commit', '')[:12] == commit_id[:12], f'source ZIP comment {commit_id[:12]!r} != _build.json commit')
    for anc in [b['candidate']['baseline_build_commit']] + list(b['candidate']['additional_ancestors']):
        rc = subprocess.run(a.git.split() + ['-C', str(a.repo), 'merge-base', '--is-ancestor', anc, commit_id], capture_output=True).returncode
        need(rc == 0, f'{anc[:12]} is not an ancestor of the build {commit_id[:12]}')
    put(b, 'candidate.build_commit', commit_id); put(b, 'candidate.src_digest', bj.get('src_digest'))
    put(b, 'candidate.src_digest_files', bj.get('src_files')); put(b, 'candidate.ancestry_checked', True)


def cmd_inventory(b, a):
    sys.path.insert(0, str(a.ata_root))
    from controller import runtime as RT
    need(RT.RULE_CURRENT == b['runtime_inventory']['rule'] and RT.INVENTORY_BOUND_160 is True,
         f'the candidate adapter rule {RT.RULE_CURRENT} / bound {RT.INVENTORY_BOUND_160} is not the bound 1.6.0 rule')
    n = RT.verify_candidate(a.a2_portable, a.portable_dir / 'R/bin/x64/Rscript.exe', a.portable_dir / 'rlib', RT.RULE_CURRENT)
    inv = RT.inventory(RT.RULE_CURRENT)
    need(len(inv['packages']) == b['runtime_inventory']['packages'], f'{len(inv["packages"])} packages, predeclared {b["runtime_inventory"]["packages"]}')
    put(b, 'runtime_inventory.files', n); put(b, 'runtime_inventory.sha256', RT.INVENTORY_PIN_160)


def cmd_acceptance(b, a):
    import importlib.util
    spec = importlib.util.spec_from_file_location('candidate_contract', a.contract)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    new = R.contract_from_module(m)
    K = b['acceptance_kit']
    need(R.sha(ROOT / K['inherited_contract_file']) == K['inherited_contract_sha256'], 'the inherited sealed SX-ACC-1.5.1-1 contract file changed')
    inh = json.loads((ROOT / K['inherited_contract_file']).read_text(encoding='utf-8'))
    cf = new.pop('case_fixtures'); new.pop('case_order', None)
    res = R.check_acceptance_contract(new, inh)
    need(res['checks'] == K['expected_checks'], f'{res["checks"]} checks, predeclared {K["expected_checks"]}')
    put(b, 'acceptance_kit.checks', res['checks']); put(b, 'acceptance_kit.measurements', res['measurements'])
    return {'contracts/acceptance_f160.json': dump_bytes({'status': 'BOUND', **new, 'case_fixtures': cf})}


def cmd_ata(b, a):
    A = b['ata']
    with zipfile.ZipFile(a.pilot_run) as z:
        m = json.loads(z.read('run_manifest.json')); s = json.loads(z.read('summary.json'))
    need((m['adapter'], m['contract'], m['runtime_rule'], m['mode']) == (A['adapter'], A['contract'], A['runtime_rule'], 'FROZEN_QA_PILOT_UNACCEPTED_HOST'),
         f'pilot run {m["adapter"]} / {m["contract"]} / {m["runtime_rule"]} / {m["mode"]}')
    need([x['case_id'] for x in s] == A['cases'], 'pilot case roster differs from the bound one')
    bad = [x['case_id'] for x in s if x['status'] != ('REFUSAL_PASS' if x['case_id'] in A['refusal_cases'] else 'CONTRACT_PASS')]
    gui = [x['case_id'] for x in s if (x.get('gui') or {}).get('status') == 'GUI_PASS']
    need(not bad and gui == A['gui_cases'], f'pilot not all pass {bad[:5]} / GUI {len(gui)}')
    need(m['runtime_files_verified'] == b['runtime_inventory']['files'], 'pilot runtime files != bound inventory')
    put(b, 'ata.runtime_files_verified', m['runtime_files_verified'])
    rec = json.loads(a.configured_recon.read_text(encoding='utf-8'))
    need(rec.get('status') in ('ACCOUNTED', 'RECONCILED') and int(rec.get('testcases', 0)) >= R.ATA_REFERENCE['inherited_configured_inventory'],
         f'configured suite {rec.get("status")} {rec.get("testcases")}')
    need('set ATA_REQUIRE_FROZEN=1' in a.env_bat.read_text(encoding='utf-8', errors='replace').replace('\r', ''), 'env.bat without ATA_REQUIRE_FROZEN=1')
    sub = rec.get('subtests', 0)       # run_configured_suite writes {'passed': n, 'failed': n, 'skipped': n} (found at the freeze)
    if isinstance(sub, dict):
        need(not sub.get('failed') and not sub.get('skipped'), f'configured suite subtests not all passed: {sub}')
        sub = sub.get('passed', 0)
    put(b, 'ata.configured_testcases', int(rec['testcases'])); put(b, 'ata.configured_subtests', int(sub))
    put(b, 'ata.configured_env_bat_sha256', R.sha(a.env_bat))


def groups_contracts(col: dict, decl: dict, src: Path) -> tuple[dict, dict, int, int]:
    """(b3_source_groups, source_suites, total nodes, declared skips) from a collect JSON (tools/collect_groups_f160.py:
    {stage: {exit, selected, canonical, excluded_real_data, files: {path: sha}}}) and the F160-SKIPS/1 declarations."""
    R.check_suite_files({g: list(c.get('files', {})) for g, c in col.items()})
    allnodes = sorted({n for c in col.values() for n in c['canonical'] + c['excluded_real_data']})
    hit = R.match_skips(allnodes, decl, set(allnodes))
    declared = {n: f'[{r["category"]}] {r["justification"]}' for n, r in hit['declared'].items()}
    unmatched = [r['node'] for r in decl['skips'] if r['node'] not in allnodes and not any(fnmatch.fnmatchcase(n, r['node']) for n in allnodes)]
    need(not unmatched, f'declared skip(s) matching no collected node: {unmatched[:5]}', 'ROSTER_INVALID')
    groups = {'_status': 'BOUND', '_rule': 'tests/test_*.py except tests/test_v150_* / v151_* / v160_*, sorted, round-robin into 8 groups'}
    suites = {'status': 'BOUND', 'rule': 'f160_rules.suite_stage: v150_* / v151_* (inherited) and v160_<ws> (new); every collected '
                                          'node accounted (canonical + excluded real-data = tests, ' + FNV_NOTE + '); declared skips F160-SKIPS/1',
              'suites': {}}
    total = skips = 0
    for g in R.SOURCE_STAGES:
        c = col[g]
        need(c['exit'] == 0 and len(c['selected']) == len(set(c['selected'])), f'{g}: collection failed or duplicate nodes')
        ids = c['canonical'] + c['excluded_real_data']
        spec = {'tests': len(ids), 'collection_fnv64': fnv(ids), 'files': c['files'], 'synthetic_canonical': c['canonical'],
                'excluded_real_data': c['excluded_real_data']}
        mine = {n: v for n, v in declared.items() if n.split('::', 1)[0] in c['files']}
        total += len(ids); skips += len(mine)
        if g.startswith('suite_g'):
            groups[g] = {**spec, 'developer_declared_skips': len(mine)}
        else:
            suites['suites'][g] = {'file_rule': f'f160_rules.suite_stage -> {g}', **spec, 'declared_skips': mine}
    for q, pats in Q2_SUITES.items():
        files = {f: R.sha(src / f) for st in R.V160_STAGES for f in col[st]['files'] if any(p in f for p in pats)}
        ids = [n for st in R.V160_STAGES for n in col[st]['canonical'] if n.split('::', 1)[0] in files]
        suites['suites'][q] = {'file_rule': 'tests/test_v160_*{' + ','.join(pats) + '}* (predeclared Q2 repeat selection)', 'tests': len(ids),
                               'collection_fnv64': fnv(ids), 'files': files, 'synthetic_canonical': ids, 'excluded_real_data': [],
                               'declared_skips': {n: v for n, v in declared.items() if n in ids}}
    return groups, suites, total, skips


def cmd_groups(b, a):
    col = json.loads(a.collect.read_text(encoding='utf-8'))
    groups, suites, total, skips = groups_contracts(col, R.load_declared(a.declared), a.source_dir)
    put(b, 'source_suites.total_nodes', total); put(b, 'source_suites.developer_declared_skips', skips)
    put(b, 'source_suites.developer_declared_skips_of_record', skips)
    put(b, 'source_suites.of_record_note', f'F160-SKIPS/1 roster {R.sha(a.declared)[:16]}: {skips} declared skips of {total} collected nodes')
    return {'contracts/b3_source_groups_f160.json': dump_bytes(groups), 'contracts/source_suites_f160.json': dump_bytes(suites),
            'contracts/declared_skips_f160.json': a.declared.read_bytes()}


def cmd_recovery(b, a):
    sk = json.loads((ROOT / 'contracts/q2_recovery_f151.json').read_text(encoding='utf-8'))
    out = {'status': 'BOUND', 'base_nodes': sk['base_nodes'], 'files': {}, 'inherited_files_v140': sk['inherited_files_v140']}
    for f in sk['inherited_files_v140']:
        need((a.source_dir / f).is_file(), f'recovery test file {f} absent in the candidate')
        out['files'][f] = R.sha(a.source_dir / f)
    return {'contracts/q2_recovery_f160.json': dump_bytes(out)}


def cmd_perf(b, a):
    s = json.loads(a.session.read_text(encoding='utf-8'))
    need(b['perf']['harness'] in json.dumps(s)[:4000], 'the session was not written by ' + b['perf']['harness'])
    cal = json.loads(a.calibration.read_text(encoding='utf-8'))
    need(bool(cal.get('budgets')) and not cal.get('flags'), 'the new-workload calibration has no budgets or carries flags')
    put(b, 'perf.harness_sha256', R.sha(a.source_dir / b['perf']['harness_file'])); put(b, 'perf.session_sha256', R.sha(a.session))
    put(b, 'perf.artifacts', s.get('artifacts')); put(b, 'perf.new_workload_driver_sha256', R.sha(a.source_dir / b['perf']['new_workload_driver']))
    put(b, 'perf.new_workload_calibration_sha256', R.sha(a.calibration)); put(b, 'perf.new_workload_budgets_calibrated', True)
    return {'contracts/perf_f160.json': dump_bytes({'status': 'BOUND', 'session_sha256': R.sha(a.session), 'budgets': cal['budgets']})}


def cmd_offline(b, a):
    data = a.contract.read_bytes()
    need(not open_placeholders(json.loads(data)), 'the offline contract still has placeholders', 'UNBOUND_PLACEHOLDER')
    put(b, 'offline.contract_sha256', hashlib.sha256(data).hexdigest()); put(b, 'offline.programs', json.loads(data).get('programs'))
    return {'contracts/offline_f160.json': data}


def cmd_seal(b, a):
    import mk_runner
    inv = dump_bytes(mk_runner.stage_inventory())
    p = ROOT / 'contracts/stage_inventory_f160.json'
    need(not p.is_file() or p.read_bytes() == inv, 'contracts/stage_inventory_f160.json differs from the predeclared stage inventory')
    for rel in list(b['contract_files']):
        q = ROOT / rel
        if rel == PERF_LATE and not q.is_file():
            continue        # performance binds later (owner-attended); `seal` is run again after `perf` to seal it
        need(q.is_file() and not open_placeholders(json.loads(q.read_text(encoding='utf-8'))), f'{rel} missing or still a skeleton', 'UNBOUND_PLACEHOLDER')
        put(b, f'contract_files.{rel}', R.sha(q))
    for key, rel in (('b3_source_groups_f160_sha256', 'contracts/b3_source_groups_f160.json'), ('source_suites_f160_sha256', 'contracts/source_suites_f160.json'),
                     ('q2_recovery_f160_sha256', 'contracts/q2_recovery_f160.json')):
        put(b, f'source_suites.{key}', R.sha(ROOT / rel))


def cmd_evidence(b, a):
    need(a.after_review, 'evidence binds only after the Q1 review (--after-review)', 'BINDING_MALFORMED')
    need(a.q1.name.startswith('SX_F160_Q1_'), f'{a.q1.name} is not a Q1 archive of this runner')
    put(b, 'evidence.q1_zip_name', a.q1.name); put(b, 'evidence.q1_zip_sha256', R.sha(a.q1))


CMDS = {'hashes': cmd_hashes, 'provenance': cmd_provenance, 'inventory': cmd_inventory, 'acceptance': cmd_acceptance, 'ata': cmd_ata,
        'groups': cmd_groups, 'recovery': cmd_recovery, 'perf': cmd_perf, 'offline': cmd_offline, 'seal': cmd_seal, 'evidence': cmd_evidence}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(); sp = p.add_subparsers(dest='cmd', required=True)
    for n in ('coverage', 'status', 'seal'):
        sp.add_parser(n)
    h = sp.add_parser('hashes')
    for k in ('source', 'portable', 'kit', 'ata'):
        h.add_argument('--' + k, type=Path, required=True)
    h.add_argument('--pf018', type=Path)
    v = sp.add_parser('provenance'); v.add_argument('--source', type=Path, required=True); v.add_argument('--portable', type=Path, required=True)
    v.add_argument('--repo', type=Path, required=True); v.add_argument('--git', default='git')
    i = sp.add_parser('inventory'); i.add_argument('--portable-dir', type=Path, required=True); i.add_argument('--ata-root', type=Path, required=True)
    i.add_argument('--a2-portable', type=Path, required=True)
    c = sp.add_parser('acceptance'); c.add_argument('--contract', type=Path, required=True)
    t = sp.add_parser('ata')
    for k in ('pilot-run', 'configured-recon', 'env-bat'):
        t.add_argument('--' + k, type=Path, required=True)
    g = sp.add_parser('groups'); g.add_argument('--collect', type=Path, required=True); g.add_argument('--declared', type=Path, required=True)
    g.add_argument('--source-dir', type=Path, required=True)
    rc = sp.add_parser('recovery'); rc.add_argument('--source-dir', type=Path, required=True)
    f = sp.add_parser('perf'); f.add_argument('--session', type=Path, required=True); f.add_argument('--source-dir', type=Path, required=True)
    f.add_argument('--calibration', type=Path, required=True)
    o = sp.add_parser('offline'); o.add_argument('--contract', type=Path, required=True)
    e = sp.add_parser('evidence'); e.add_argument('--q1', type=Path, required=True); e.add_argument('--after-review', action='store_true')
    a = p.parse_args(argv)
    try:
        b = load()
        if a.cmd in ('coverage', 'status'):
            ph = placeholders(b); orphans = [x for x in ph if owner(x) is None]
            for x in ph:
                print(f'{x:60s} -> {owner(x)}')
            print(f'{len(ph)} placeholders; {len(orphans)} without an owning subcommand {orphans}')
            return 0 if not orphans else 1
        files = CMDS[a.cmd](b, a)                    # computes everything; may refuse (nothing written)
        commit(b, files or {})
    except R.Refused as e:
        print(e); return 1
    print(f'{a.cmd}: bound; {len(placeholders(b))} placeholders remain')
    return 0


if __name__ == '__main__':
    sys.exit(main())
