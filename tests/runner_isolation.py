"""v1.6.3 FREEZE162-05: assemble a qualification runner in a FRESH interpreter that can only import the source tools.

In the v1.6.2 Q1 session the runner process had already imported its own copies of f160_rules / f161_rules / f162_rules
(and f162) from the bound runner folder before pytest collected tests/test_v162_kit_fq162.py. The `runner` fixture's
in-process `import mk_runner_f162` then resolved its rule modules from sys.modules -- the runner's copies, whose folder
has no `inherited/acceptance_f161.json` -- and the three fixture users ERRORED at setup (FileNotFoundError). The suite of
record (no preloaded runner modules) passed the same nodes.

`assemble` runs the assembly in a subprocess with no PYTHONPATH, without the working directory on sys.path, loads the
assembler by its explicit source path and returns the resolved file of every runner module it imported; the caller
asserts they all live under the repository's tools/ folder, so a preloaded or shadowing runner module can never be used.
`prefer_source` (review REV1-P3-1) covers the module-level and function-level imports of the same test files: for the
lifetime of a test module, a preloaded copy of a source tool module that lives outside the repository is set aside, the
source tool folders go first on sys.path, and the copies are put back when the module's tests are done.
This module holds no tests.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PREFIXES = ("mk_runner_f1", "f15", "f16", "port_f1", "bind_f1")

_ASSEMBLE = r"""
import importlib.util, json, sys
from pathlib import Path
tools, name, f151, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
cwd = Path.cwd().resolve()
sys.path[:] = [p for p in sys.path if p and Path(p).resolve() != cwd]
spec = importlib.util.spec_from_file_location(name, tools / (name + '.py'))
MR = importlib.util.module_from_spec(spec)
sys.modules[name] = MR
spec.loader.exec_module(MR)
rc = [MR.main([f151, out]), MR.main([f151, out])]
mods = {m: str(Path(sys.modules[m].__file__).resolve()) for m in sorted(sys.modules)
        if m.startswith(%r) and getattr(sys.modules[m], '__file__', None)}
print(json.dumps({'rc': rc, 'runner_dir': MR.RUNNER_DIR, 'modules': mods, 'sys_path': sys.path}))
""" % (PREFIXES,)


def assemble(tools_dir: Path, module: str, f151_zip: str, out: Path, *, timeout: int = 1800) -> tuple[Path, dict]:
    """Assemble `module` (e.g. mk_runner_f162) from `tools_dir` into `out` in a fresh interpreter; returns the runner
    folder and the record {rc, runner_dir, modules: {name: resolved file}, sys_path}, which is also written to
    `out/assembly_modules.json`. Asserts the assembly ran once (0) and was refused the second time (1)."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    p = subprocess.run([sys.executable, "-B", "-c", _ASSEMBLE, str(tools_dir), module, str(f151_zip), str(out)],
                       cwd=str(out), env=env, capture_output=True, text=True, timeout=timeout)
    assert p.returncode == 0, (p.stdout[-2000:], p.stderr[-4000:])
    info = json.loads(p.stdout.strip().splitlines()[-1])
    (Path(out) / "assembly_modules.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    assert info["rc"] == [0, 1], info["rc"]                                    # assembled once
    check_source_modules(info, tools_dir.parent, module)
    return Path(out) / info["runner_dir"], info


def check_source_modules(info: dict, tools_root: Path, module: str) -> None:
    """Every runner module the assembly imported resolved under the repository's tools/ (never a runner copy)."""
    root = Path(tools_root).resolve()
    assert module in info["modules"], info["modules"]
    wrong = {m: f for m, f in info["modules"].items() if not Path(f).is_relative_to(root)}
    assert not wrong, f"runner modules resolved outside {root}: {wrong}"



def prefer_source(tools_root: Path, dirs: list[Path]):
    """REV1-P3-1: make plain `import <tool module>` resolve to the source copy under `tools_root` even when the calling
    process (the Q1 worker) has already loaded runner copies of the same names. Returns a restore function."""
    root = Path(tools_root).resolve()
    names = {p.stem for d in dirs for p in Path(d).glob("*.py")}
    stash = {}
    for n in list(sys.modules):
        f = getattr(sys.modules[n], "__file__", None)
        if n in names and f and not Path(f).resolve().is_relative_to(root):
            stash[n] = sys.modules.pop(n)
    for d in reversed([str(Path(d)) for d in dirs]):
        while d in sys.path:
            sys.path.remove(d)
        sys.path.insert(0, d)

    def restore() -> None:
        for n, m in stash.items():
            sys.modules[n] = m
    restore.stashed = sorted(stash)
    return restore


def assert_source(modules, tools_root: Path) -> None:
    root = Path(tools_root).resolve()
    wrong = {m.__name__: m.__file__ for m in modules if not Path(m.__file__).resolve().is_relative_to(root)}
    assert not wrong, f"tool modules resolved outside {root}: {wrong}"
