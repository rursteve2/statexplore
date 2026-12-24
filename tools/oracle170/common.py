"""Shared helpers for the v1.7.0 independent oracle (NumPy/SciPy only; no lavaan, no statexplore)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import platform
import sys
from pathlib import Path

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT_DIR = REPO / "tests" / "fixtures" / "v170" / "oracle"
INPUTS_ORACLE = REPO / "tests" / "fixtures" / "v170" / "inputs_oracle"
# Delivered owner fixtures (read-only).  Override with SX170_FIXTURES; the repo byte copies in
# tests/fixtures/v170/inputs are accepted too (matched by SHA-256).
_CANDIDATES = [os.environ.get("SX170_FIXTURES", ""), r"E:\sx_v170_work\in\fixtures",
               "/mnt/e/sx_v170_work/in/fixtures", str(REPO / "tests" / "fixtures" / "v170" / "inputs")]


def fixture_dir() -> Path:
    for c in _CANDIDATES:
        if c and (Path(c) / "continuous.csv").is_file():
            return Path(c)
    raise FileNotFoundError("v1.7.0 fixture directory not found; set SX170_FIXTURES")


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    """Return (header, rows) with raw string cells."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def numeric_matrix(rows, cols_idx):
    """Float matrix; empty cells -> nan."""
    return np.array([[float(r[j]) if r[j] != "" else np.nan for j in cols_idx] for r in rows], dtype=float)


def provenance(script_file, inputs: dict, extra_modules=()):
    mods = {Path(script_file).name: sha256_file(script_file)}
    for m in ("common.py", "semcore.py", "ordcore.py") + tuple(extra_modules):
        p = HERE / m
        if p.is_file():
            mods[m] = sha256_file(p)
    return {
        "generator": "tools/oracle170/" + Path(script_file).name,
        "script_sha256": mods,
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.system(),
        "inputs": {k: {"file": Path(v).name, "sha256": sha256_file(v)} for k, v in inputs.items()},
        "independence": "pure NumPy/SciPy + hand calculation; lavaan, semTools and statexplore NOT imported",
    }


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        if math.isnan(o) or math.isinf(o):
            return None if math.isnan(o) else ("inf" if o > 0 else "-inf")
        return o
    return o


def write_json(name, obj):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    data = json.dumps(_clean(obj), indent=1, sort_keys=False, allow_nan=False) + "\n"
    path.write_bytes(data.encode("utf-8"))
    print("wrote", path.relative_to(REPO), len(data), "bytes")
    return path


def write_csv_bytes(path, rows):
    """LF line endings, byte-stable across platforms."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    import io
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    path.write_bytes(buf.getvalue().encode("utf-8"))
    return path
