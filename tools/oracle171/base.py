"""Shared helpers of the v1.7.1 numerical references (docs/v1.7.1/NUMERICAL_PROTOCOL.md). NumPy / SciPy only.

Reused from the validated v1.7.0 oracle (tools/oracle170): semcore (likelihood, analytic gradient, complex-step Hessian,
casewise scores, optimizer, RMSEA CI), ordcore (thresholds, polychorics, NACOV), common (CSV / JSON helpers) and the EM of
case_b03. New here: everything about missing-data scaled tests, robust indices and multigroup ordinal models."""
from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools" / "oracle170"))
from common import _clean, numeric_matrix, read_csv  # noqa: E402

OUT = REPO / "tests" / "fixtures" / "v171" / "num" / "expected"
INPUTS = {n: REPO / "tests" / "fixtures" / d / f"{n}.csv" for n, d in (
    ("continuous", "v170/inputs"), ("missing", "v170/inputs"), ("ordinal", "v170/inputs"),
    ("ordinal_shift", "v170/inputs"), ("num_fiml", "v171/num/inputs"), ("num_ordinal", "v171/num/inputs"),
    ("num_fiml3", "v171/num/inputs"), ("num_ordinal3", "v171/num/inputs"))}
OV = ["a1", "a2", "a3", "b1", "b2", "b3"]
FAC = {"A": OV[:3], "B": OV[3:]}
GROUPS = ["A", "B", "C"]


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_sha(path) -> str:
    """Independent of the checkout's line endings."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load(name, dtype=float):
    """One matrix per group present, in the order of GROUPS (empty cell -> nan)."""
    hdr, rows = read_csv(INPUTS[name])
    X = numeric_matrix(rows, [hdr.index(v) for v in OV])
    g = np.array([r[hdr.index("group")] for r in rows])
    out = [X[g == k] for k in GROUPS if (g == k).any()]
    return [x.astype(dtype) for x in out] if dtype is not float else out


def provenance(script, names):
    mods = [HERE / "base.py", Path(script), *(p for p in (HERE / "contcore.py", HERE / "ordinal.py") if p.is_file()),
            *(REPO / "tools" / "oracle170" / m for m in ("common.py", "semcore.py", "ordcore.py", "case_b03.py"))]
    return {"generator": "tools/oracle171/" + Path(script).name,
            "script_sha256_lf": {p.parent.name + "/" + p.name: text_sha(p) for p in dict.fromkeys(mods)},
            "inputs": {n: sha(INPUTS[n]) for n in names}, "python": sys.version.split()[0], "numpy": np.__version__,
            "scipy": scipy.__version__, "platform": platform.system(),
            "independence": "NumPy / SciPy only; lavaan, semTools and statexplore are not imported"}


def write(name, obj, out_dir=None):
    d = Path(out_dir) if out_dir else OUT
    d.mkdir(parents=True, exist_ok=True)
    data = json.dumps(_clean(obj), indent=1, allow_nan=False) + "\n"
    (d / name).write_bytes(data.encode("utf-8"))
    print("wrote", name, len(data))
