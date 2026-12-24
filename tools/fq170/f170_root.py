"""FREEZE163-02 successor rule (runner F170 and later): the runner-root limit is derived from the deepest path each
planned stage creates, not from one fixed number.

Standard library only. Reusable by the v1.7.0 kit workstream (runner FQ170); the historical F161..F163 rule
(`f161_rules.ROOT_MAX_CHARS = 20`, re-exported by f162_rules / f163_rules) and the owner-bundle rules of
tools/fq163/mk_owner_bundle_f163.py (bundle root <= 40, runner root <= 20) are unchanged and are NOT read from here.

Why: in the v1.6.3 Q1 session from E:\\sx163fq (10 characters, accepted by the 20-character rule) the v163_kit stage
ERRORED at setup: the kit test's `runner` fixture assembles the runner through the nested F162 / F161 / F160 / F151
scratch folders, and one extracted member reached 260 characters (Windows limit 259). Measured (probe, FREEZE163-02
evidence): below the fixture folder the deepest transient path has 224 characters; the stage puts that folder at
`<root>\\Q1\\W\\tmp_v163_kit\\fq1630\\`, so the stage's deepest path below the root has 25 + 224 = 249 characters and
the root may have at most 259 - 1 - 249 = 9 characters.

Model: a stage path is `<root>` + separator + `<relative part>`; it must have at most WINDOWS_PATH_MAX characters.
`STAGE_DEPTH[stage]` is the measured length of the longest relative part. A stage without a declared depth keeps the
inherited general rule (GENERAL_ROOT_MAX). When no root can satisfy a stage (depth too large), the preflight refuses and
the stage must run in a verified short workspace (`short_workspace`).

API (all pure functions except `short_workspace` / `measure_assembly`):
    normalise(root) -> str                       absolute Windows form without a trailing separator; refuses relative
                                                 roots and components ending in a space or a dot (Windows strips them)
    stage_depth_of(round_, stage, fixture_dir, rel_len) -> int     depth of a fixture path inside a stage's basetemp
    root_limit(stages, depths=None) -> (limit, binding stage or None)
    root_problem(root, stages, depths=None) -> None | refusal text   (the preflight; BLOCKED before any stage)
    short_workspace(depth, bases, name=None) -> Path                  fresh, verified folder for a too-deep stage
    measure_assembly(tools_dir, module, f151_zip, out) -> dict       measured deepest path of a runner assembly
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path, PureWindowsPath

VERSION = '1.0.0-F170.0-root'
WINDOWS_PATH_MAX = 259           # MAX_PATH 260 including the terminating NUL; long-path support is not assumed
GENERAL_ROOT_MAX = 20            # inherited F161..F163 general rule (e.g. E:\sx161fq); unchanged for undeclared stages

# measured deepest relative path below the runner root (characters after the root's separator), per stage
STAGE_DEPTH = {
    'v163_kit': 249,             # Q1\W\tmp_v163_kit\fq1630\ (25) + deepest transient assembly member (224); FREEZE163-02
}


class RootRefused(ValueError):
    pass


def normalise(root) -> str:
    s = str(root)
    p = PureWindowsPath(s)
    if not (p.drive and p.root):
        raise RootRefused(f'runner root {s!r} is not an absolute Windows path (drive and root required)')
    for part in p.parts[1:]:
        if part != part.rstrip(' .'):
            raise RootRefused(f'runner root {s!r}: component {part!r} ends in a space or a dot (Windows strips it, so the '
                              'folder actually used differs from the one checked)')
    return str(p)


def _prefix_len(root: str) -> int:
    """characters before the relative part: the root plus one separator (a drive root already ends in one)."""
    return len(root) if root.endswith('\\') else len(root) + 1


def stage_depth_of(round_: str, stage: str, fixture_dir: str, rel_len: int) -> int:
    """Depth below the runner root of a path `rel_len` characters below a pytest fixture folder `fixture_dir` (e.g.
    'fq1630' = tmp_path_factory.mktemp('fq163')) inside the source-suite stage basetemp <root>\\<round>\\W\\tmp_<stage>."""
    return len(f'{round_}\\W\\tmp_{stage}\\{fixture_dir}\\') + int(rel_len)


def stage_root_max(depth: int) -> int:
    """longest runner root (characters, no trailing separator) for a stage of this depth; < 3 means impossible."""
    return WINDOWS_PATH_MAX - 1 - int(depth)


def root_limit(stages, depths=None):
    """(limit in characters, the stage that sets it or None for the general rule) for the planned stages."""
    depths = STAGE_DEPTH if depths is None else depths
    limit, which = GENERAL_ROOT_MAX, None
    for s in sorted(set(stages)):
        if s in depths and stage_root_max(depths[s]) < limit:
            limit, which = stage_root_max(depths[s]), s
    return limit, which


def root_problem(root, stages, depths=None) -> str | None:
    """None when every planned stage fits below `root`, else the refusal text. Exact rule: for each stage with a
    declared depth d, prefix(root) + d <= WINDOWS_PATH_MAX; every root also obeys GENERAL_ROOT_MAX."""
    try:
        r = normalise(root)
    except RootRefused as x:
        return str(x)
    depths = STAGE_DEPTH if depths is None else depths
    if len(r) > GENERAL_ROOT_MAX:
        return (f'runner root {r!r} has {len(r)} characters (> {GENERAL_ROOT_MAX}, general rule): move the bound runner '
                'unchanged to a short root')
    for s in sorted(set(stages)):
        if s not in depths:
            continue
        full = _prefix_len(r) + depths[s]
        if full > WINDOWS_PATH_MAX:
            mx = stage_root_max(depths[s])
            fix = (f'use a root of at most {mx} characters' if mx >= 3 else
                   'no runner root can hold it: run the stage in a verified short workspace (f170_root.short_workspace)')
            return (f'runner root {r!r} has {len(r)} characters: stage {s} creates paths of {full} characters below it '
                    f'(> {WINDOWS_PATH_MAX}; measured depth {depths[s]}); {fix}')
    return None


def short_workspace(depth: int, bases, name: str | None = None) -> Path:
    """A FRESH folder below the first base that can hold `depth` characters below it, verified by creating (and removing)
    a real file whose full path has exactly prefix + depth characters. Refuses (RootRefused) when no base qualifies."""
    tried = []
    for b in bases:
        try:
            base = normalise(b)
        except RootRefused as x:
            tried.append(str(x)); continue
        ws = PureWindowsPath(base) / (name or ('w' + uuid.uuid4().hex[:6]))
        full = _prefix_len(str(ws)) + int(depth)
        if full > WINDOWS_PATH_MAX:
            tried.append(f'{ws}: {full} > {WINDOWS_PATH_MAX}'); continue
        p = Path(str(ws))
        p.mkdir(parents=False, exist_ok=False)                  # fresh: never reuse another run's folder
        _probe(p, int(depth))
        return p
    raise RootRefused('no short workspace can hold depth %d: %s' % (depth, '; '.join(tried) or 'no base given'))


def _probe(ws: Path, depth: int) -> None:
    """create <ws>\\d\\d\\...\\f with exactly `depth` characters after the separator, then remove it."""
    parts, left = [], depth
    while left > 60:
        parts.append('d' * 50); left -= 51
    parts.append('f' * left)
    dirs = [ws.joinpath(*parts[:i]) for i in range(1, len(parts))]
    target = ws.joinpath(*parts)
    assert len(str(target)) == _prefix_len(str(ws)) + depth, (len(str(target)), depth)
    try:
        for d in dirs:
            d.mkdir()
        target.write_bytes(b'probe')
        if target.read_bytes() != b'probe':
            raise RootRefused(f'short workspace {ws}: probe file unreadable')
    except OSError as x:
        raise RootRefused(f'short workspace {ws}: a path of {len(str(target))} characters cannot be created ({x})') from x
    finally:
        if target.exists():
            target.unlink()
        for d in reversed(dirs):
            if d.exists():
                d.rmdir()


_MEASURE = r"""
import importlib.util, json, os, sys
from pathlib import Path
tools, module, f151, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
best = [0, '']
def hook(ev, args):
    if ev in ('open', 'os.mkdir', 'os.rename', 'os.replace', 'shutil.copyfile', 'shutil.copytree') and args:
        for a in args[:2]:
            if isinstance(a, (str, os.PathLike)):
                s = os.path.abspath(os.fspath(a))
                if len(s) > best[0]:
                    best[0], best[1] = len(s), s
cwd = Path.cwd().resolve()
sys.path[:] = [p for p in sys.path if p and Path(p).resolve() != cwd]
spec = importlib.util.spec_from_file_location(module, tools / (module + '.py'))
m = importlib.util.module_from_spec(spec); sys.modules[module] = m; spec.loader.exec_module(m)
sys.addaudithook(hook)
rc = m.main([f151, str(out)])
prefix = str(out.resolve()) + os.sep
rel = best[1][len(prefix):] if best[1].startswith(prefix) else None
print(json.dumps({'rc': rc, 'max_path': best[1], 'rel': rel, 'rel_len': None if rel is None else len(rel)}))
"""


def measure_assembly(tools_dir, module: str, f151_zip, out, timeout: int = 1800) -> dict:
    """Assemble `module` (e.g. mk_runner_f163) from `tools_dir` into the existing empty folder `out` in a fresh
    interpreter under an audit hook; returns {rc, max_path, rel, rel_len}: the longest path opened or created during
    the assembly, relative to `out` (transient scratch folders included)."""
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    p = subprocess.run([sys.executable, '-B', '-c', _MEASURE, str(tools_dir), module, str(f151_zip), str(out)],
                       cwd=str(out), env=env, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(p.stdout[-2000:] + p.stderr[-4000:])
    return json.loads(p.stdout.strip().splitlines()[-1])
