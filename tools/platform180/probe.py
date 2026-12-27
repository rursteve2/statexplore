"""Runs actions with the program code INSIDE a StatExplore.exe (never the source tree), in one isolated profile.

    python probe.py <program folder> <actions.json> <out.json>

The statexplore modules are read from the PyInstaller archive of the executable, so an older published program can be asked how it
reads a project, a setting or a refused file without a window. numpy, pandas and Qt come from the interpreter that runs
this file (Python 3.11 with PyInstaller). R is not started here; trial.py starts the real executable for that.
Refuses to run without STATEXPLORE_PROFILE_DIR, so it can never read or write a user's own settings.
"""
import hashlib
import importlib.abc
import importlib.util
import json
import os
import sys
from pathlib import Path


def install(app: Path) -> int:
    from PyInstaller.archive.readers import CArchiveReader

    car = CArchiveReader(str(app / "StatExplore.exe"))
    pyz = car.open_embedded_archive(next(n for n in car.toc if n.upper().endswith(".PYZ")))
    names = [n for n in pyz.toc if n.split(".")[0] == "statexplore"]

    class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
        def find_spec(self, name, path=None, target=None):
            if name.split(".")[0] != "statexplore":
                return None
            if name not in names:                        # never fall back to a source tree on sys.path
                raise ModuleNotFoundError(f"{name} is not in this executable", name=name)
            pkg = any(k.startswith(name + ".") for k in names) or pyz.toc[name][0] in (1, 3)
            base = app / "_internal" / Path(*name.split("."))
            origin = base / "__init__.py" if pkg else base.with_suffix(".py")
            spec = importlib.util.spec_from_loader(name, self, origin=str(origin), is_package=pkg)
            if pkg:
                spec.submodule_search_locations = [str(base)]
            spec.has_location = True
            return spec

        def create_module(self, spec):
            return None

        def exec_module(self, module):
            exec(pyz.extract(module.__name__), module.__dict__)

    sys.meta_path.insert(0, Finder())
    return len(names)


def _hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")).hexdigest()


def _file(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def describe(path: str) -> dict:
    """What the program reads from a project: enough to see a lost or changed result, value or data cell."""
    from statexplore.core.project import Project, ProjectError

    before = _file(path)
    try:
        p = Project.open(path)
    except ProjectError as e:
        return {"opened": False, "message": str(e), "unchanged": _file(path) == before}
    import pandas as pd

    raw = p.dataset.raw
    results = []
    for r in p.results:
        d = r.to_dict()
        results.append({"id": r.id, "kind": d.get("kind"), "status": str(r.status.value),
                        "tables": _hash([[t.name, t.columns, t.rows] for t in r.tables]), "values": _hash(d.get("values"))})
    meta = getattr(p, "meta", None)
    return {"opened": True, "format": p.loaded_version, "rows": len(raw), "columns": [str(c) for c in raw.columns],
            "data": hashlib.sha256(pd.util.hash_pandas_object(raw.astype(str), index=False).values.tobytes()).hexdigest(),
            "results": results, "artifacts": {k: hashlib.sha256(v).hexdigest() for k, v in sorted(p.artifacts.items())},
            "searches": len(p.searches), "syntheses": len(meta) if meta is not None else 0, "unchanged": _file(path) == before}


def add_synthesis(path: str, study_csv: str) -> dict:
    """Open `path`, add one meta-analysis definition and save over it: the first save in the new format keeps a backup."""
    from statexplore.analysis.meta.model import Synthesis
    from statexplore.analysis.meta.state import MetaSlot
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project

    p = Project.open(path)
    header = import_file(study_csv)                      # the column names of the example; only the definition is stored
    cols = dict(zip(("study", "event_t", "total_t", "event_c", "total_c"),
                    ("study", "event_T", "total_T", "event_C", "total_C")))
    assert set(cols.values()) <= {str(c) for c in header.raw.columns}
    p.meta.add(MetaSlot(Synthesis(columns=cols, direction_confirmed=True), "Trial synthesis"))
    p.save(path)
    b = p.backup_path
    return {"backup": str(b) if b else None, "backup_sha256": _file(b) if b else None, "sha256": _file(path)}


def settings(write: dict | None = None) -> dict:
    from statexplore.gui.settings import app_settings

    s = app_settings()
    for k, v in (write or {}).items():
        s.setValue(k, v)
    s.sync()
    return {"file": s.fileName(), "values": {k: str(s.value(k)) for k in sorted(s.allKeys())}}


def main() -> int:
    app, actions, out = Path(sys.argv[1]).resolve(), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), Path(sys.argv[3])
    if not os.environ.get("STATEXPLORE_PROFILE_DIR"):
        print("REFUSED: no isolated profile (STATEXPLORE_PROFILE_DIR)")
        return 2
    n = install(app)
    import statexplore

    res = {"version": statexplore.__version__, "modules": n,
           "build": json.loads((app / "_internal/statexplore/_build.json").read_text(encoding="utf-8")), "answers": []}
    for a in actions:
        kind, args = a[0], a[1:]
        try:
            res["answers"].append({"describe": describe, "add_synthesis": add_synthesis, "settings": settings}[kind](*args))
        except Exception as e:  # noqa: BLE001 - an unexpected failure is an answer of its own, never a refusal
            res["answers"].append({"error": f"{type(e).__name__}: {e}"})
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
