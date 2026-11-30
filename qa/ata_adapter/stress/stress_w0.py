"""W0 stress runner (docs/w0/W0_stress_plan.md): repeat the frozen pilot, sample new processes, check determinism,
orphans and memory. Windows only (tasklist). Standard library only.

  python stress_w0.py --cycles 3 --tag sr02 --out E:\\...\\stress -- <controller command ...>
The controller command must write its evidence under --out of the controller; the runner passes --out itself.
"""
import argparse, csv, io, json, subprocess, sys, threading, time, zipfile
from pathlib import Path

IMAGES = ('StatExplore.exe', 'Rscript.exe', 'Rterm.exe', 'R.exe')   # R.exe / Rterm.exe: FABLE-W0C-10


def snapshot():
    out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace').stdout
    procs = {}
    for row in csv.reader(io.StringIO(out)):
        if len(row) >= 5 and row[0] in IMAGES:
            kb = int(''.join(ch for ch in row[4] if ch.isdigit()) or 0)
            procs[int(row[1])] = (row[0], kb)
    return procs


def observations(zip_path):
    """Every observed value of every contract / display check, keyed by case and check (timestamps excluded)."""
    obs, status = {}, {}
    with zipfile.ZipFile(zip_path) as z:
        for s in json.loads(z.read([n for n in z.namelist() if n.endswith('summary.json')][0])):
            status[s['case_id']] = (s['status'], (s.get('gui') or {}).get('status'))
        for n in z.namelist():
            if n.endswith(('contract_checks.json', 'gui_checks.json', 'observations.json')):
                for r in json.loads(z.read(n)):
                    obs[(n.split('/')[-2], n.split('/')[-1], r.get('check_id') or r.get('reference_key'))] = repr(r.get('observed', r.get('value')))
    return status, obs


def cycle(cmd, out, tag, i):
    before = set(snapshot())
    samples, stop = [], threading.Event()

    def poll():
        while not stop.is_set():
            snap = {p: v for p, v in snapshot().items() if p not in before}
            samples.append((time.time(), len(snap), sum(kb for _, kb in snap.values())))
            stop.wait(1.0)
    th = threading.Thread(target=poll, daemon=True); th.start()
    d = out / f'{tag}_{i}'; d.mkdir(parents=True)
    t0 = time.time()
    with (d / 'controller.log').open('wb') as log:
        rc = subprocess.run(cmd + ['--out', str(d)], stdout=log, stderr=subprocess.STDOUT).returncode
    elapsed = time.time() - t0
    stop.set(); th.join()
    time.sleep(10)
    orphans = {p: v for p, v in snapshot().items() if p not in before}
    zips = sorted(d.glob('ATA_Pilot_*.zip'))
    res = {'cycle': i, 'rc': rc, 'elapsed_s': round(elapsed, 1), 'peak_new_processes': max((s[1] for s in samples), default=0),
           'peak_working_set_mb': round(max((s[2] for s in samples), default=0) / 1024, 1), 'orphans_after_10s': len(orphans),
           'orphan_detail': [f'{v[0]}:{p}' for p, v in orphans.items()], 'evidence': str(zips[-1]) if zips else None}
    (d / 'samples.csv').write_text('t,new_processes,working_set_kb\n' + ''.join(f'{a:.1f},{b},{c}\n' for a, b, c in samples), encoding='utf-8')
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cycles', type=int, required=True); ap.add_argument('--tag', required=True); ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--compare-to', type=Path, help='evidence ZIP whose results this run must reproduce (SR08 recovery)')
    ap.add_argument('cmd', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == '--' else a.cmd
    results = [cycle(cmd, a.out, a.tag, i) for i in range(1, a.cycles + 1)]
    ref = observations(Path(a.compare_to)) if a.compare_to else None
    for r in results:
        if r['evidence']:
            st, ob = observations(Path(r['evidence']))
            if ref is None:
                ref = (st, ob); r['identical_to_first'] = True
            else:
                r['identical_status'] = st == ref[0]; r['identical_observations'] = ob == ref[1]
                r['differing_observations'] = [k for k in set(ob) | set(ref[1]) if ob.get(k) != ref[1].get(k)][:20]
                r['identical_to_first'] = r['identical_status'] and r['identical_observations']
            r['statuses'] = st
    el = [r['elapsed_s'] for r in results]
    summary = {'tag': a.tag, 'cycles': results, 'elapsed_ratio': round(max(el) / min(el), 3) if el else None}
    (a.out / f'{a.tag}_stress.json').write_text(json.dumps(summary, indent=2, default=str), encoding='utf-8')
    print(json.dumps(summary, indent=1, default=str)[:4000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
