"""FREEZE163-03 demonstration on a REAL stage through the ASSEMBLED runner F170 modules (no mock of the runner path).

    python demo_interrupt_f170.py <assembled F170 runner folder> <source tree> <work folder (new)> [--stage v164_runner]
                                  [--file tests/test_v164_runner.py] [--stop-after 8]

What runs: the runner's own f170.stage_loop with a dispatch that executes the stage's real pytest file through the
runner's own runner.command (= f170_proc.run_tree, Job-Object stage tree, operator stop file STOP_F170), exactly as the
source-suite stages do (python -m pytest --junitxml --basetemp <work>\\W\\tmp_<stage>).
Sequence (all recorded in <work>\\DEMO_F170.json):
  1. an unrelated control process is started (must survive everything);
  2. attempt 1 starts; after --stop-after seconds the operator stop file is created -> the stage tree is killed and
     verified dead, the attempt sealed as adverse evidence (ATTEMPT.json + ATTEMPT_SHA256SUMS.txt), no further stage;
  3. the round evidence is sealed (seal_round -> SX_F170_DEMO_1_*.zip + .seal.json);
  4. the stop file is removed; resume with retry: the prior attempt stays append-only in prior_attempts, attempt 2 runs to
     completion in a fresh retry_<hex> folder;
  5. the evidence is sealed again (SX_F170_DEMO_2_*.zip); checks: the first ZIP unchanged, both ZIPs verify, the adverse
     attempt is inside the second ZIP, verify_attempts == [], every PID of attempt 1 dead, the control process alive.
Exit 0 only when every check holds. Synthetic data only (the stage file is a developer test of this tree).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def junit_counts(p: Path) -> dict:
    if not p.is_file():
        return {}
    r = ET.parse(p).getroot()
    suites = [r] if r.tag == 'testsuite' else list(r)
    out = {'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0}
    for s in suites:
        for k in out:
            out[k] += int(s.get(k, 0))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('runner', type=Path); ap.add_argument('source', type=Path); ap.add_argument('work', type=Path)
    ap.add_argument('--stage', default='v164_runner'); ap.add_argument('--file', default='tests/test_v164_runner.py')
    ap.add_argument('--stop-after', type=float, default=8.0)
    a = ap.parse_args(argv)
    runner, src, work = a.runner.resolve(), a.source.resolve(), a.work
    if work.exists():
        print(f'REFUSED: {work} exists (fresh work folder required)'); return 1
    sys.path.insert(0, str(runner))
    import f170                    # noqa: E402  (the assembled runner modules)
    import runner as rn            # noqa: E402
    import f170_proc as P          # noqa: E402
    assert Path(f170.__file__).resolve().parent == runner and Path(rn.__file__).resolve().parent == runner
    assert 'f170_proc.run_tree' in (rn.command.__doc__ or ''), 'runner.command is not the F170 contained command'
    stop = runner / f170.STOP_FILE
    if stop.exists():
        print(f'REFUSED: {stop} exists'); return 1
    e = work / 'Q1' / 'Session'; e.mkdir(parents=True); results = work / 'Results'; results.mkdir()
    s = {'runner': f170.VERSION, 'round': 'Q1', 'demo': 'FREEZE163-03 real-stage interruption', 'stages': {}}
    save = lambda: (e / 'session.json').write_text(json.dumps(s, indent=1, default=str), encoding='utf-8')  # noqa: E731
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH',)}
    env.update(PYTHONPATH=str(src / 'src'), PYTHONNOUSERSITE='1', PYTHONUTF8='1', QT_QPA_PLATFORM='offscreen',
               PYTHONDONTWRITEBYTECODE='1')
    attempts = []

    def dispatch(name, d):
        bt = work / 'W' / f'tmp_{name}'          # the runner's own basetemp layout (STAGE_DEPTH is measured for it)
        bt.parent.mkdir(parents=True, exist_ok=True)
        args = [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-o', 'junit_family=xunit2',
                '--junitxml', d / 'junit.xml', '--basetemp', bt, a.file]
        p = rn.command(args, d / 'execution.log', src, env, 1800)
        attempts.append(p)
        c = junit_counts(d / 'junit.xml')
        ok = p['exit'] == 0 and not p['timeout'] and not p['owned_descendants_remaining_before_cleanup'] and c.get('tests', 0) > 0 \
            and not (c.get('failures') or c.get('errors'))
        return {'status': 'PASS_WITHIN_SCOPE' if ok else 'REVIEW_REQUIRED', 'counts': c, 'process': p}

    control = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])
    rep = {'runner': str(runner.name), 'runner_version': f170.VERSION, 'stage': a.stage, 'file': a.file,
           'control_pid': control.pid, 'checks': {}}
    try:
        timer = threading.Timer(a.stop_after, lambda: stop.write_text('operator stop (demo)\n', encoding='utf-8'))
        timer.start()
        t0 = time.monotonic()
        f170.stage_loop([a.stage], s, e, save, dispatch, False)
        timer.cancel()
        rec1 = s['stages'][a.stage]
        rep['attempt1'] = {'status': rec1['status'], 'interrupted': rec1.get('interrupted'), 'elapsed_s': round(time.monotonic() - t0, 1),
                           'evidence': rec1['evidence'], 'attempt_sums_sha256': rec1.get('attempt_sums_sha256'),
                           'tree_pids_seen': (rec1.get('process') or {}).get('tree_pids_seen'),
                           'remaining_after_cleanup': (rec1.get('process') or {}).get('remaining_after_cleanup'),
                           'operator_stop': s.get('operator_stop')}
        pids1 = list((rec1.get('process') or {}).get('tree_pids_seen') or [])
        time.sleep(1.0)
        rep['checks']['attempt1_interrupted_by_operator_stop'] = rec1['status'] == 'BLOCKED_OR_INTERRUPTED' and rec1.get('interrupted') == 'OPERATOR_STOP'
        rep['checks']['attempt1_tree_seen_and_dead'] = bool(pids1) and not any(P.pid_alive(x) for x in pids1)
        rep['checks']['attempt1_cleanup_verified'] = (rec1.get('process') or {}).get('remaining_after_cleanup') == []
        rep['checks']['attempt1_sealed'] = (e / rec1['evidence'] / P.ATTEMPT_SUMS).is_file() and bool(rec1.get('attempt_sums_sha256'))
        rep['checks']['control_alive_after_interrupt'] = control.poll() is None
        try:                                                   # a resume while the stop file exists is refused
            f170.stage_loop([a.stage], s, e, save, dispatch, True)
            rep['checks']['resume_refused_while_stop_file_exists'] = False
        except ValueError as x:
            rep['checks']['resume_refused_while_stop_file_exists'] = 'STOP_F170' in str(x)
        z1 = results / f'SX_F170_DEMO_1_{uuid.uuid4().hex[:8]}.zip'
        seal1 = f170.seal_round(e, z1)
        h1 = sha(z1)
        rep['seal1'] = seal1
        if not rep['checks']['attempt1_interrupted_by_operator_stop']:
            raise SystemExit('attempt 1 was not interrupted by the operator stop (see DEMO_F170.json)')
        stop.unlink()
        f170.stage_loop([a.stage], s, e, save, dispatch, True)            # resume (--retry-blocked)
        rec2 = s['stages'][a.stage]
        rep['attempt2'] = {'status': rec2['status'], 'evidence': rec2['evidence'], 'counts': rec2.get('counts'),
                           'prior_attempts': [{k: v for k, v in x.items() if k in ('status', 'evidence', 'interrupted', 'attempt_sums_sha256')}
                                              for x in rec2.get('prior_attempts', [])]}
        rep['checks']['attempt2_passed_in_fresh_folder'] = rec2['status'] == 'PASS_WITHIN_SCOPE' and rec2['evidence'] != rec1['evidence'] \
            and '/retry_' in rec2['evidence']
        rep['checks']['attempt1_kept_append_only'] = [x.get('evidence') for x in rec2.get('prior_attempts', [])] == [rec1['evidence']]
        probs = f170.verify_attempts(e, s['stages'])
        rep['verify_attempts'] = probs
        rep['checks']['verify_attempts_clean'] = probs == []
        save()
        z2 = results / f'SX_F170_DEMO_2_{uuid.uuid4().hex[:8]}.zip'
        seal2 = f170.seal_round(e, z2)
        rep['seal2'] = seal2
        rep['checks']['seal1_unchanged'] = sha(z1) == h1
        rep['checks']['both_zips_verify'] = P.verify_sealed(z1) > 0 and P.verify_sealed(z2) > 0
        rep['checks']['seals_without_late_writes'] = seal1['status'] == 'SEALED' and seal2['status'] == 'SEALED'
        with zipfile.ZipFile(z2) as z:
            names = set(z.namelist())
        rep['checks']['adverse_attempt_in_second_zip'] = f'{rec1["evidence"]}/ATTEMPT.json' in names and f'{rec1["evidence"]}/{P.ATTEMPT_SUMS}' in names
        rep['checks']['control_alive_at_end'] = control.poll() is None
    except SystemExit as x:
        rep['aborted'] = str(x)
    finally:
        if stop.exists():
            stop.unlink()
        control.kill(); control.wait(10)
    rep['ok'] = all(rep['checks'].values())
    (work / 'DEMO_F170.json').write_text(json.dumps(rep, indent=1, default=str), encoding='utf-8')
    for k, v in rep['checks'].items():
        print(('OK   ' if v else 'FAIL ') + k)
    print('DEMO F170 FREEZE163-03:', 'PASS' if rep['ok'] else 'FAIL', work / 'DEMO_F170.json')
    return 0 if rep['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
