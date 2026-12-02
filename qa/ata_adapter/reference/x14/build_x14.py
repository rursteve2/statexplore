"""Build the frozen ATA-X14 reference (ATA-CONTRACT-1.4 oracle values) from the two independent legs.

  python build_x14.py <StatExplore_Permanent_Fixtures_v0.16.0.zip> <Rscript.exe> <rlib>

1. Extract the pinned dataset members of X14_Case_Map.csv from the verified fixture archive (SHA-256 per member).
2. Leg 1: generate_x14.R (fresh Rscript, accepted runtime) -> values, rosters, bootstrap draws.
3. Leg 2: verify_x14.compute (NumPy / SciPy / statsmodels, own R-RNG implementation).
4. Require identical key inventories, every key within its class tolerance (classes_x14.py), identical rosters and
   identical draws; cross-check every archived PF key bound by the contract (PFX:) against leg 1 within the archive's
   own tolerance.
5. Write ATA_X14_expected.csv (leg-1 value), ATA_X14_rosters.csv, ATA_X14_boot_draws.csv, x14_R_output.csv and the
   build log build_x14_output.txt. Nothing is written when any comparison fails.
No application code or output is used.
"""
import csv, hashlib, io, json, math, os, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import classes_x14  # noqa: E402
import verify_x14   # noqa: E402
from verify_design import verify, PIN  # noqa: E402

PREFIX = 'StatExplore_Permanent_Fixtures_v0.16.0/'


def rows(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def case_map():
    return rows(HERE / 'X14_Case_Map.csv')


def main(fixtures, rscript, rlib):
    verify(Path(fixtures)); log = []
    say = lambda *a: (log.append(' '.join(str(x) for x in a)), print(*a))
    say('fixture archive', PIN, 'verified')
    with tempfile.TemporaryDirectory(prefix='x14-') as td, zipfile.ZipFile(fixtures) as z:
        td = Path(td); members = sorted({r['dataset_member']: r['dataset_sha256'] for r in case_map()}.items())
        for m, h in members:
            b = z.read(PREFIX + m); require(hashlib.sha256(b).hexdigest() == h, 'member hash ' + m)
            (td / m).parent.mkdir(parents=True, exist_ok=True); (td / m).write_bytes(b); say('member', m, h[:16])
        env = dict(os.environ, R_LIBS=rlib, R_LIBS_USER=rlib, R_LIBS_SITE=rlib)
        outs = [td / n for n in ('r_values.csv', 'r_rosters.csv', 'r_draws.csv')]
        p = subprocess.run([rscript, '--vanilla', str(HERE / 'generate_x14.R'), str(td), *map(str, outs)], capture_output=True, text=True, env=env)
        say('leg 1 (R):', p.stdout.strip(), p.stderr.strip()); require(p.returncode == 0, 'leg 1 failed')
        r_values = {(r['case_id'], r['key']): r['value'].strip() for r in rows(outs[0])}
        r_rost = {}
        for r in rows(outs[1]):
            r_rost.setdefault(r['case_id'], []).append(int(r['csv_data_row_1based']))
        r_draws = [float(r['value']) for r in rows(outs[2])]
        py, py_rost, py_draws = verify_x14.compute(td)
        data = {m: list(csv.DictReader(io.StringIO((td / m).read_text(encoding='utf-8')))) for m, _ in members}
    bad = []
    if set(r_values) != set(py):
        bad.append(('inventory', sorted(set(r_values) ^ set(py))))
    worst = {}
    for key in sorted(r_values):
        if key not in py:
            continue
        rv, pv = r_values[key], py[key]; k, at, rt, _ = classes_x14.tolerance(*key)
        if rv in ('TRUE', 'FALSE'):
            ok = isinstance(pv, bool) and (rv == 'TRUE') == pv; err = 0.0
        else:
            err = abs(float(rv) - float(pv)); ok = math.isfinite(float(rv)) and err <= at + rt * abs(float(rv))
            worst[k] = max(worst.get(k, (0, 0)), (err / (abs(float(rv)) or 1), err))
        if not ok:
            bad.append((key, f'R {rv} python {pv!r} err {err:.3g} class {k}'))
    say('keys', len(r_values), 'agree within class:', len(r_values) - len(bad))
    for k, (rel, ab) in sorted(worst.items()):
        say(f'  class {k:<8} largest leg disagreement rel {rel:.3g} abs {ab:.3g}')
    for c in sorted(r_rost):
        if r_rost[c] != py_rost.get(c):
            bad.append(('roster ' + c, len(r_rost[c]), len(py_rost.get(c, []))))
    say('rosters', {c: len(v) for c, v in sorted(r_rost.items())}, 'identical in both legs' if all(r_rost[c] == py_rost.get(c) for c in r_rost) else 'DIFFER')
    dmax = max(abs(a - b) for a, b in zip(r_draws, py_draws)) if len(r_draws) == len(py_draws) else float('inf')
    say('ATA-109 draws', len(r_draws), 'max |R - Python| =', dmax)
    if not dmax <= 1e-12:
        bad.append(('draws', dmax))
    # archived PF keys bound by the contract: leg 1 must agree within the archive's own tolerance
    sys.path.insert(0, str(HERE.parent / 'contracts'))
    import build_contract_x14 as bc
    bc._E = {key: {'expected': v, 'class': classes_x14.klass(*key)} for key, v in r_values.items()}
    with zipfile.ZipFile(fixtures) as z:
        for pfx, (case, key) in bc.pf_bindings():
            arch = bc.pf_value(z, pfx); rv = r_values.get((case, key))
            if rv is None:
                bad.append(('pf binding without leg-1 key', pfx, key)); continue
            e, at, rt = arch
            if rv in ('TRUE', 'FALSE'):
                ok = (rv == 'TRUE') == (float(e) == 1)
            else:
                ok = abs(float(rv) - float(e)) <= at + rt * abs(float(e))
            say(f'  {pfx:<60} archive {e:<24} leg1 {rv:<24} {"agree" if ok else "DISAGREE"}')
            if not ok:
                bad.append((pfx, e, rv))
    for b in bad:
        say('DISAGREE', b)
    if bad:
        say(f'{len(bad)} disagreements: nothing written'); return 1
    with open(HERE / 'x14_R_output.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['case_id', 'key', 'value'])
        for key in sorted(r_values):
            w.writerow([*key, r_values[key]])
    with open(HERE / 'ATA_X14_expected.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['case_id', 'key', 'expected', 'abs_tol', 'rel_tol', 'class', 'oracle'])
        for key in sorted(r_values):
            k, at, rt, _ = classes_x14.tolerance(*key)
            w.writerow([*key, r_values[key], repr(at), repr(rt), k, 'R direct (leg 1) verified by NumPy/SciPy/statsmodels (leg 2)'])
    cm = {r['case_id']: r for r in case_map()}
    with open(HERE / 'ATA_X14_rosters.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['case_id', 'reference_position', 'csv_data_row_1based', 'identity_json'])
        for c in sorted(r_rost):
            ids = json.loads(cm[c]['identity_columns']); rows_ = data[cm[c]['dataset_member']]
            for i, rr in enumerate(r_rost[c], 1):
                w.writerow([c, i, rr, json.dumps({k: rows_[rr - 1][k] for k in ids}, separators=(',', ':'))])
    with open(HERE / 'ATA_X14_boot_draws.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['case_id', 'draw', 'value'])
        for i, v in enumerate(r_draws, 1):
            w.writerow(['ATA-109', i, repr(v)])
    (HERE / 'build_x14_output.txt').write_text('\n'.join(log) + '\n', encoding='utf-8')
    print('written'); return 0


def require(b, msg):
    if not b:
        raise SystemExit('build_x14: ' + msg)


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
