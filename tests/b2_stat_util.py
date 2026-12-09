"""Beta.2 statistical coverage (directive section 6): shared helpers for tests/test_b2_stat*.py.

Every comparison goes through `check()`, which (1) compares the APP's observed value with an INDEPENDENT expected value
under an existing, named tolerance, (2) appends one evidence row (fixture + SHA-256, options, oracle, tolerance and its
source, expected, observed, runtime, outcome) to the JSON-lines file named by the environment variable
SX_B2_STAT_EVIDENCE (nothing is written when it is unset), and (3) asserts. docs/v1.4.0-beta.2/STAT_COVERAGE.csv is
generated from these rows, so a row exists only for a comparison that was actually executed.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
from pathlib import Path
from typing import Any

import pandas as pd

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(tmp_path: Path, df: pd.DataFrame, name: str = "d.csv", measures: dict[str, str] | None = None):
    """Write the synthetic frame, import it with the production importer; returns (dataset, csv path)."""
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for k, v in (measures or {}).items():
        if ds.var(k).measure.value != v:
            ds.set_variable_field(k, "measure", v)
    return ds, p


def fit(session, ds, key: str, opts: dict | None = None, **vars_):
    """The Analysis Builder's own entry point (gui/pages/analysis_builder.py calls run_analysis the same way)."""
    vv = {k: (list(v) if isinstance(v, (list, tuple)) else [v]) for k, v in vars_.items()}
    return run_analysis(session, ds, BY_KEY[key], vv, opts or {})[0]


def table(res, name: str) -> pd.DataFrame:
    hits = [t for t in res.tables if t.name == name]
    assert len(hits) == 1, f"table {name!r} not unique in {[t.name for t in res.tables]}"
    t = hits[0]
    return pd.DataFrame(t.rows, columns=t.columns, index=t.row_names or None)


def runtime(res) -> str:
    pk = res.engine.packages or {}
    return "; ".join([res.engine.version] + [f"{k} {v}" for k, v in sorted(pk.items())])


def _jsonable(v: Any) -> Any:
    if isinstance(v, float) and not math.isfinite(v):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    return v


def record(**row: Any) -> None:
    out = os.environ.get("SX_B2_STAT_EVIDENCE")
    if not out:
        return
    row = {k: _jsonable(v) for k, v in row.items()}
    with open(out, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True, default=str) + "\n")


def close(observed: Any, expected: Any, rtol: float = 0.0, atol: float = 0.0) -> bool:
    if expected is None or (isinstance(expected, float) and math.isnan(expected)):
        return observed is None or (isinstance(observed, float) and math.isnan(observed))
    if isinstance(expected, (str, bool)) or observed is None:
        return observed == expected
    return math.isfinite(observed) and abs(observed - expected) <= atol + rtol * abs(expected)


def check(req: str, quantity: str, observed: Any, expected: Any, *, rtol: float = 0.0, atol: float = 0.0,
          tol_source: str, oracle: str, fixture: str, fixture_sha256: str, options: str, rt: str, node: str,
          kind: str = "positive", seed: str = "", note: str = "") -> None:
    ok = close(observed, expected, rtol, atol)
    record(requirement=req, quantity=quantity, kind=kind, fixture=fixture, fixture_sha256=fixture_sha256,
           options=options, oracle=oracle, rtol=rtol, atol=atol, tolerance_source=tol_source, expected=expected,
           observed=observed, runtime=rt, seed=seed, node=node, outcome="pass" if ok else "FAIL", note=note)
    assert ok, f"{req} {quantity}: observed {observed!r} vs expected {expected!r} (rtol {rtol}, atol {atol})"


def control(req: str, quantity: str, passed: bool, *, expected: str, observed: str, oracle: str, fixture: str,
            fixture_sha256: str, options: str, rt: str, node: str, kind: str = "adverse", note: str = "",
            seed: str = "") -> None:
    """A non-numerical control (refusal text, status, label, identity): exact expectation, no tolerance."""
    record(requirement=req, quantity=quantity, kind=kind, fixture=fixture, fixture_sha256=fixture_sha256,
           options=options, oracle=oracle, rtol="exact", atol="exact", tolerance_source="exact (non-numerical)",
           expected=expected, observed=observed, runtime=rt, seed=seed, node=node,
           outcome="pass" if passed else "FAIL", note=note)
    assert passed, f"{req} {quantity}: observed {observed!r}, expected {expected!r}"


def rscript(code: str, cwd: Path, name: str = "oracle.R", timeout: int = 900) -> subprocess.CompletedProcess:
    """A FRESH R process (not the app's worker) with the bundled library only."""
    from statexplore.rbridge.locate import find_rscript

    lib = ROOT / "r" / "library"
    if not lib.is_dir():      # a copy of these tests run against another source tree (red runs on beta.1)
        import statexplore

        lib = Path(statexplore.__file__).resolve().parents[2] / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")
    (cwd / name).write_text(code, encoding="utf-8")
    r = subprocess.run([str(find_rscript()), "--vanilla", str(cwd / name)], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    return r


def rjson(code: str, cwd: Path, name: str = "oracle.R") -> dict:
    """Run `code` (which must assign a list `out`) in fresh R; return it parsed from JSON at full precision."""
    full = code + "\ncat(jsonlite::toJSON(out, digits = I(17), auto_unbox = TRUE, na = 'null'), file = 'oracle.json')\n"
    rscript(full, cwd, name)
    return json.loads((cwd / "oracle.json").read_text(encoding="utf-8"))


def rpath(p: Path) -> str:
    return str(p).replace("\\", "/")
