"""R164-05 (V171-05): behavioural red evidence for the 14 runner tests of the internal v1.6.4 corrections.

The recorded red run of tests/test_v164_runner.py on 45b4b87 has 14 failures, but 12 of them fail only because the successor
modules (tools/fq170/f170_root.py, f170_proc.py) do not exist there. This tool asks the question those 12 runs could not
answer: what does the OLD code DO in the same situation? Each of the 14 tests has one behavioural check here, written against
a small interface that both implementations provide:

  old  the runner code of 45b4b87: the preflight of tools/fq163/f163_rules.py, and `command`, `package_evidence`,
       `verify_manifest` and the stage loop of the published v1.5.1 runner body (official SHA-256), which the bound F163
       runner of v1.6.3 carries unchanged (runner.py and combined.py of that runner contain the same text);
  new  the successor modules tools/fq170/f170_root.py and f170_proc.py.

The checks ask for the acceptance behaviour. A check that has no counterpart in the old code raises NoCounterpart and is
never counted as a red run. EXPECTED states the class of every check:

  REPRODUCES_DEFECT  the old code runs and shows the wrong behaviour; the new code does not
  CONTROL            the old code already behaves correctly (or the check measures a fact of the old code); the same result
                     on both
  NEW_CAPABILITY     the old code has no such function; its absence is not a defect reproduction

    python -B r164_05_matrix.py --impl old|new|both --f151-zip <v1.5.1 runner ZIP> --work <short new folder> [--json out.json]

The old `command` needs psutil (as the inherited runner does); without it those checks are NOT_RUN, never passed.
Processes: only the synthetic stage tree each check starts itself; whatever the old code leaves alive is ended by the pids
the synthetic stage wrote.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
import uuid
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
F151_SHA256 = '9a83d3fec89065abe0e2a4b400782e4b03126432a03707c2dc669353cf452a1a'
F151_DIR = 'StatExplore-1.5.1-Qualification-Runner/'
T = 'tests/test_v164_runner.py::test_'
EXPECTED = {   # one row per test of the recorded 14-failure run: check -> (class, original test id)
    'boundary': ('REPRODUCES_DEFECT', T + 'FREEZE163_02_v163_kit_boundary_limit_minus_1_limit_plus_1[False]'),
    'boundary_spaces': ('REPRODUCES_DEFECT', T + 'FREEZE163_02_v163_kit_boundary_limit_minus_1_limit_plus_1[True]'),
    'general_rule': ('CONTROL', T + 'FREEZE163_02_general_rule_without_the_kit_stage_and_owner_bundle_rules_unchanged'),
    'normalisation': ('NEW_CAPABILITY', T + 'FREEZE163_02_root_normalisation'),
    'exact_rule': ('NEW_CAPABILITY', T + 'FREEZE163_02_exact_rule_and_projection'),
    'short_workspace': ('NEW_CAPABILITY', T + 'FREEZE163_02_short_workspace_is_fresh_and_verified'),
    'measured_depth': ('CONTROL', T + 'FREEZE163_02_declared_depth_is_the_measured_assembly_depth'),
    'operator_stop': ('NEW_CAPABILITY', T + 'FREEZE163_03_operator_interrupt_kills_only_the_stage_tree'),
    'observation_failure': ('REPRODUCES_DEFECT', T + 'FREEZE163_03_observation_failure_still_cleans_up'),
    'keyboard_interrupt_timeout': ('CONTROL', T + 'FREEZE163_03_keyboard_interrupt_and_timeout'),
    'lingering_descendants': ('CONTROL', T + 'FREEZE163_03_lingering_descendants_after_normal_exit_are_reported_and_ended'),
    'resume_keeps_attempt': ('REPRODUCES_DEFECT', T + 'FREEZE163_03_interrupt_resume_and_sealed_evidence'),
    'resume_after_runner_death': ('REPRODUCES_DEFECT', T + 'FREEZE163_03_resume_after_runner_death_seals_the_unsealed_attempt'),
    'late_writer': ('REPRODUCES_DEFECT', T + 'FREEZE163_03_late_writer_is_reported_and_package_stays_consistent'),
}
NEEDS_PSUTIL_OLD = ('observation_failure', 'keyboard_interrupt_timeout', 'lingering_descendants')
KIT = ['suite_g1', 'v163_kit', 'v163_time']


class NoCounterpart(Exception):
    """the old code has no function for this check"""


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _f163_rules():
    sys.path.insert(0, str(TOOLS / 'fq162'))
    try:
        return _load(TOOLS / 'fq163' / 'f163_rules.py', '_r16405_f163_rules')
    finally:
        sys.path.remove(str(TOOLS / 'fq162'))


def _cut(text: str, a: str, b: str) -> str:
    if text.count(a) != 1:
        raise SystemExit(f'the published runner body has {text.count(a)} matches of {a!r}')
    i = text.index(a)
    return text[i:text.index(b, i)]


class Old:
    name = 'old'

    def __init__(self, f151_zip):
        raw = Path(f151_zip).read_bytes()
        if hashlib.sha256(raw).hexdigest() != F151_SHA256:
            raise SystemExit('not the published v1.5.1 runner ZIP')
        with zipfile.ZipFile(f151_zip) as z:
            runner, combined = (z.read(F151_DIR + n).decode('utf-8').replace('\r\n', '\n') for n in ('runner.py', 'combined.py'))
        self.ns = {}
        exec('import collections, hashlib, json, os, stat, subprocess, time, uuid, zipfile\nfrom pathlib import Path\n'
             'def require(ok, msg):\n    if not ok: raise ValueError(msg)\n'
             'def sha(p):\n    with open(p, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()\n'
             + _cut(runner, 'def safe_names(', 'def extract(') + _cut(runner, 'def verify_manifest(', 'def local_manifest(')
             + _cut(runner, 'def package_evidence(', 'def environment(') + _cut(runner, 'def command(', 'def compare_roster('), self.ns)
        self.loop_text = _cut(combined, '  for name in selected:\n', '  if not a.only:print(')

    def preflight(self, root, stages):
        return _f163_rules().root_length_problem(root)             # one fixed rule: the stages are not looked at

    def command(self, args, log, cwd, timeout, stop=None, fault=None):
        import psutil
        if stop is None and fault is None:
            return self.ns['command'](args, log, cwd, dict(os.environ), timeout)
        real = psutil.Process.children                              # the observation call of the old code

        def children(proc, recursive=False):
            for f in (stop, fault):
                if f is not None:
                    f()
            return real(proc, recursive=recursive)
        psutil.Process.children = children
        try:
            return self.ns['command'](args, log, cwd, dict(os.environ), timeout)
        finally:
            psutil.Process.children = real

    def loop(self, selected, s, e, dispatch, retry):
        """the stage loop of combined.py, its own text, with every stage routed to `dispatch` (r.run_stage branch)."""
        class R:                                                    # the runner module the loop calls
            live_stat_processes = staticmethod(lambda: [])
            run_stage = staticmethod(lambda name, c, d: dispatch(name, d))
            dump = staticmethod(lambda p, o: Path(p).write_text(json.dumps(o, default=str), encoding='utf-8'))

        class V15:
            NEW_STAGES = ()

        class A:
            retry_blocked = retry
        ns = {'selected': selected, 's': s, 'e': Path(e), 'a': A, 'r': R, 'v15': V15, 'c': None, 'save': lambda: None,
              'require': self.ns['require'], 'uuid': uuid, 'traceback': __import__('traceback')}
        exec('if True:\n' + self.loop_text, ns)

    def attempt_problems(self, e, s):
        return None                                                 # no counterpart: not counted in the old outcome

    def seal(self, e, dst):
        self.ns['package_evidence'](Path(e), Path(dst))
        return []

    def verify(self, z):
        with zipfile.ZipFile(z) as zf:
            return self.ns['verify_manifest'](zf)


class New:
    name = 'new'

    def __init__(self, _f151_zip=None):
        self.R = _load(TOOLS / 'fq170' / 'f170_root.py', '_r16405_root')
        self.P = _load(TOOLS / 'fq170' / 'f170_proc.py', '_r16405_proc')
        self.P.OBSERVATION_FAILURE_LIMIT = 5

    def preflight(self, root, stages):
        return self.R.root_problem(root, stages)

    def command(self, args, log, cwd, timeout, stop=None, fault=None):
        return self.P.run_tree(args, log, cwd, dict(os.environ), timeout, stop=stop, fault=fault)

    def loop(self, selected, s, e, dispatch, retry):
        for name in selected:
            d = self.P.begin_attempt(s['stages'], name, e)
            if d is None:
                continue
            try:
                res = dispatch(name, d)
            except Exception as x:
                res = {'status': 'BLOCKED_OR_INTERRUPTED', 'error': str(x)}
            self.P.finish_attempt(s['stages'], name, res, d, e)

    def attempt_problems(self, e, s):
        return self.P.verify_attempts(e, s['stages'])

    def seal(self, e, dst):
        return self.P.seal_evidence(e, dst)['late_writes']

    def verify(self, z):
        return self.P.verify_sealed(z)


# ---------------------------------------------------------------------------------------------------- synthetic stage
STAGE = r'''
import os, subprocess, sys, time
from pathlib import Path
d, level, mode = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
d.mkdir(parents=True, exist_ok=True)
if level < 2:
    subprocess.Popen([sys.executable, __file__, str(d), str(level + 1), mode])
(d / f"pid_{level}.txt").write_text(str(os.getpid()))
if mode == "exit" and level == 0:
    time.sleep(2.0); sys.exit(0)
end = time.monotonic() + 180
n = 0
while time.monotonic() < end:
    n += 1; (d / f"heartbeat_{level}.txt").write_text(str(n)); time.sleep(0.05)
'''


def _alive(pid: int) -> bool:
    return _load(TOOLS / 'fq170' / 'f170_proc.py', '_r16405_alive').pid_alive(pid) if (TOOLS / 'fq170' / 'f170_proc.py').is_file() \
        else __import__('psutil').pid_exists(pid)


def _pids(d: Path) -> list[int]:
    out = []
    for i in range(3):
        f = d / f'pid_{i}.txt'
        if f.is_file() and f.read_text().strip():
            out.append(int(f.read_text()))
    return out


def _ready(d: Path) -> bool:
    return len(_pids(d)) == 3 and all((d / f'heartbeat_{i}.txt').is_file() for i in range(3))


def _tree(impl, w: Path, mode: str, timeout=60, stop=None, fault=None):
    """run the three-level synthetic stage through impl.command; the outcome plus what is left afterwards."""
    w.mkdir(parents=True)
    (w / 'stage.py').write_text(STAGE, encoding='utf-8')
    d = w / 'ev'
    control = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'])
    rec, raised = None, None
    try:
        args = [sys.executable, '-B', str(w / 'stage.py'), str(d), '0', mode]
        try:
            rec = impl.command(args, w / 'execution.log', w, timeout, stop=stop and (lambda: stop(d)), fault=fault and (lambda: fault(d)))
        except BaseException as x:                                  # KeyboardInterrupt is one of the cases
            raised = x
        time.sleep(0.5)
        pids = _pids(d)
        left = [p for p in pids if _alive(p)]
        b1 = {p.name: p.read_bytes() for p in d.glob('heartbeat_*.txt')}
        time.sleep(0.6)
        writing = sorted(n for n, v in b1.items() if (d / n).read_bytes() != v)
        out = {'raised': type(raised).__name__ if raised else None, 'record': rec, 'tree': len(pids), 'alive_after': len(left),
               'still_writing': writing, 'unrelated_process_survived': control.poll() is None}
        for p in left:                                              # only pids the synthetic stage wrote
            subprocess.run(['taskkill', '/F', '/PID', str(p)], capture_output=True) if os.name == 'nt' else os.kill(p, 9)
        return out
    finally:
        control.kill(); control.wait(10)


def _dead(o) -> list[str]:
    bad = []
    if o['tree'] != 3:
        bad.append(f'the synthetic tree has {o["tree"]} of 3 processes (check not valid)')
    if o['alive_after'] or o['still_writing']:
        bad.append(f'{o["alive_after"]} of 3 stage processes still run after the call; still writing evidence: {o["still_writing"]}')
    if not o['unrelated_process_survived']:
        bad.append('an unrelated process was ended')
    return bad


def _root(n: int, spaces=False) -> str:
    name = ''.join('q' if i % 2 == 0 or not spaces else ' ' for i in range(n - 3))
    return 'E:\\' + 'q' + name[1:-1] + 'q'


# ------------------------------------------------------------------------------------------------ the 14 checks
def _boundary(impl, spaces):
    bad = [f'a {n}-character root is refused' for n in (8, 9) if impl.preflight(_root(n, spaces), KIT) is not None]
    if impl.preflight(_root(10, spaces), KIT) is None:
        bad.append('a 10-character root is accepted although stage v163_kit creates 260-character paths below it')
    return bad


def boundary(impl, w):
    return _boundary(impl, False)


def boundary_spaces(impl, w):
    return _boundary(impl, True)


def general_rule(impl, w):
    other = ['suite_g1', 'v163_time', 'q2_v163_aud162']
    bad = [f'a {n}-character root is refused' for n in (19, 20) if impl.preflight(_root(n), other) is not None]
    if impl.preflight(_root(21), other) is None:
        bad.append('a 21-character root is accepted')
    text = (TOOLS / 'fq163' / 'mk_owner_bundle_f163.py').read_text(encoding='utf-8')
    if '\nBUNDLE_ROOT_MAX = 40' not in text or '\nRUNNER_ROOT_MAX = 20' not in text:
        bad.append('owner-bundle limits differ from 40 / 20')
    return bad


def normalisation(impl, w):
    if impl.name == 'old':
        raise NoCounterpart('root_length_problem counts characters only; roots are not normalised or checked for form')
    return [f'root {r!r} is accepted' for r in ('q3', '\\q3', 'E:q3', 'E:\\q3 ', 'E:\\q3.', 'E:\\a \\b') if impl.preflight(r, KIT) is None] + \
        [f'root {r!r} is refused' for r in ('E:\\12345\\', 'E:\\') if impl.preflight(r, KIT) is not None]


def exact_rule(impl, w):
    if impl.name == 'old':
        raise NoCounterpart('no per-stage depth table and no depth arithmetic')
    R = impl.R
    d = R.stage_depth_of('Q1', 'v163_kit', 'fq1630', 224)
    return [] if (d, R.STAGE_DEPTH['v163_kit'], R.stage_root_max(d)) == (249, 249, 9) else [f'depth {d}']


def short_workspace(impl, w):
    if impl.name == 'old':
        raise NoCounterpart('no short workspace helper')
    w.mkdir(parents=True)
    ws = impl.R.short_workspace(impl.R.WINDOWS_PATH_MAX - 1 - len(str(w)) - 1 - 3, [str(w)], name='ws1')
    try:
        impl.R.short_workspace(10, [str(w)], name='ws1')
        return ['an existing folder is reused']
    except FileExistsError:
        return [] if ws.is_dir() else ['no folder']


def measured_depth(impl, w, f151_zip=None):
    """a measurement, no comparison: both sides measure the OLD assembly (tools/fq163) with the same audit hook of f170_root.py:
    224 characters."""
    R = _load(TOOLS / 'fq170' / 'f170_root.py', '_r16405_measure')
    w.mkdir(parents=True)
    m = R.measure_assembly(TOOLS / 'fq163', 'mk_runner_f163', str(f151_zip), w)
    path = len('E:\\sx163fq') + 1 + len('Q1\\W\\tmp_v163_kit\\fq1630\\') + m['rel_len']
    return [] if m['rc'] == 0 and m['rel_len'] == 224 and path == 260 else [f'measured {m["rel_len"]}, path {path}']


def operator_stop(impl, w):
    if impl.name == 'old':
        raise NoCounterpart('command() has no stop argument; the operator could only end the runner itself (see keyboard_interrupt_timeout)')
    o = _tree(impl, w, 'run', stop=_ready)
    return _dead(o) + ([] if o['raised'] == 'StageInterrupted' else [f'raised {o["raised"]}'])


def observation_failure(impl, w):
    def fault(d):
        if _ready(d):
            raise OSError(22, 'The paging file is too small for this operation to complete', None, 1455)
    return _dead(_tree(impl, w, 'run', fault=fault))


def keyboard_interrupt_timeout(impl, w):
    hit = []

    def stop(d):
        if _ready(d) and not hit:
            hit.append(1)
            raise KeyboardInterrupt
        return False
    o1 = _tree(impl, w / 'k', 'run', stop=stop)
    o2 = _tree(impl, w / 't', 'run', timeout=8)
    bad = _dead(o1) + _dead(o2)
    if o1['raised'] != 'KeyboardInterrupt':
        bad.append(f'interrupt raised {o1["raised"]}')
    if not (o2['record'] or {}).get('timeout'):
        bad.append('the timeout is not recorded')
    return bad


def lingering_descendants(impl, w):
    o = _tree(impl, w, 'exit')
    r = o['record'] or {}
    return _dead(o) + ([] if r.get('exit') == 0 and r.get('owned_descendants_remaining_before_cleanup') else ['leftover descendants are not reported'])


def resume_keeps_attempt(impl, w):
    e, s, n = w / 'Session', {'stages': {}}, []
    e.mkdir(parents=True)

    def dispatch(name, d):
        n.append(1)
        (d / 'out.txt').write_text('partial' if len(n) == 1 else 'complete')
        if len(n) == 1:
            raise RuntimeError('synthetic interruption of attempt 1')
        return {'status': 'PASS_WITHIN_SCOPE'}
    impl.loop(['st'], s, e, dispatch, False)
    first = dict(s['stages']['st'])
    impl.loop(['st'], s, e, dispatch, True)
    bad = []
    if len(n) != 2 or first['status'] != 'BLOCKED_OR_INTERRUPTED' or s['stages']['st']['status'] != 'PASS_WITHIN_SCOPE':
        return ['the interruption / resume sequence did not run (check not valid)']
    if 'synthetic interruption of attempt 1' not in json.dumps(s['stages'], default=str):
        bad.append('after the retry the session record holds no trace of the interrupted attempt')
    (e / 'st' / 'out.txt').write_text('edited later')
    if impl.attempt_problems(e, s) == []:
        bad.append('an edit of the interrupted attempt\'s evidence is not detected')
    return bad


def resume_after_runner_death(impl, w):
    e = w / 'Session'
    (e / 'st').mkdir(parents=True)
    (e / 'st' / 'execution.log').write_text('partial output\n')
    s = {'stages': {'st': {'status': 'BLOCKED_OR_INTERRUPTED', 'evidence': 'st', 'note': 'started; not yet completed'}}}
    impl.loop(['st'], s, e, lambda name, d: {'status': 'PASS_WITHIN_SCOPE'}, True)
    if s['stages']['st']['status'] != 'PASS_WITHIN_SCOPE':
        return ['the resume did not run (check not valid)']
    bad = []
    if 'started; not yet completed' not in json.dumps(s['stages'], default=str):
        bad.append('the record of the attempt that a dead runner left behind is overwritten')
    (e / 'st' / 'execution.log').write_text('edited later')
    if impl.attempt_problems(e, s) == []:
        bad.append('an edit of that attempt\'s evidence is not detected')
    return bad


def late_writer(impl, w):
    e = w / 'Session'
    e.mkdir(parents=True)
    stop = threading.Event()

    def write():
        k = 0
        while not stop.is_set():
            k += 1
            try:
                (e / 'a_orphan.txt').write_text(str(k))
            except OSError:
                pass
            time.sleep(0.01)
    (e / 'b_large.bin').write_bytes(os.urandom(48_000_000))        # hashing takes longer than the writer's period
    t = threading.Thread(target=write, daemon=True); t.start()
    while not (e / 'a_orphan.txt').is_file():
        time.sleep(0.01)
    z, err, late = w / 'S.zip', None, []
    try:
        late = impl.seal(e, z)
    except ValueError as x:
        err = str(x)
    finally:
        stop.set(); t.join(5)
    bad = []
    try:
        impl.verify(z)
    except (ValueError, FileNotFoundError) as x:
        bad.append(f'the package does not verify against its own manifest: {x}')
    if err:
        bad.append(f'packaging ended with: {err}')
    if not bad and 'changed a_orphan.txt' not in late:
        bad.append('the late write is not reported')
    return bad


CHECKS = {k: globals()[k] for k in EXPECTED}


def run_check(impl, name: str, work: Path, f151_zip) -> dict:
    """{'outcome': BEHAVES | WRONG | NO_COUNTERPART | NOT_RUN, 'detail': [...]}"""
    if impl.name == 'old' and name in NEEDS_PSUTIL_OLD and importlib.util.find_spec('psutil') is None:
        return {'outcome': 'NOT_RUN', 'detail': ['psutil is not installed in this interpreter']}
    kw = {'f151_zip': f151_zip} if name == 'measured_depth' else {}
    try:
        bad = CHECKS[name](impl, Path(work) / f'{impl.name[0]}{list(EXPECTED).index(name)}', **kw)
    except NoCounterpart as x:
        return {'outcome': 'NO_COUNTERPART', 'detail': [str(x)]}
    return {'outcome': 'WRONG' if bad else 'BEHAVES', 'detail': bad}


OUTCOME = {'REPRODUCES_DEFECT': ('WRONG', 'BEHAVES'), 'CONTROL': ('BEHAVES', 'BEHAVES'), 'NEW_CAPABILITY': ('NO_COUNTERPART', 'BEHAVES')}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='R164-05 matrix')
    ap.add_argument('--impl', choices=['old', 'new', 'both'], default='both')
    ap.add_argument('--f151-zip', type=Path, required=True); ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--json', type=Path)
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True)
    rows, bad = {}, 0
    for i, cls in enumerate((Old, New)):
        if a.impl not in ('both', cls.name):
            continue
        impl = cls(a.f151_zip)
        for name, (kind, test) in EXPECTED.items():
            r = run_check(impl, name, a.work, a.f151_zip)
            ok = r['outcome'] == OUTCOME[kind][i]
            bad += not ok
            rows.setdefault(name, {'class': kind, 'test': test})[cls.name] = {**r, 'as_classified': ok}
            print(f'{cls.name} {name:28} {r["outcome"]:15} {kind:18} {"" if ok else "UNEXPECTED "}{"; ".join(r["detail"])}', flush=True)
    print(f'{bad} outcome(s) differ from the classification')
    if a.json:
        a.json.write_text(json.dumps({'f151_zip_sha256': F151_SHA256, 'python': sys.version.split()[0], 'checks': rows}, indent=1) + '\n', encoding='utf-8')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
