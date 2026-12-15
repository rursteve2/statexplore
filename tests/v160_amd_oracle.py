"""Independent oracle for workstream V (PF125 / PF126): the documented partition contract rebuilt from scratch in numpy
(NOT importing statexplore), plus closed-form helpers. Written from the contract text in
docs/v1.6.0/WS_AMD_NOTES.md (V02), not from the application code.

Contract: units = text keys of the grouping values (integer-valued numbers without decimals), sorted as text;
perm = numpy PCG64([seed, stream]).permutation(n_units); unit at permutation position r -> fold r % K + 1;
stream = repeat (cluster / crossed A), 1000 + repeat (crossed B). Forecast: part k tests c_k <= t < c_(k+1) (last:
t >= c_K), trains t < c_k, test rows of subjects without a training row excluded.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np


def key(x: str) -> str:
    v = float(x)
    return str(int(v)) if v.is_integer() else repr(v)


def read(path: Path) -> list[dict[str, str]]:
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def folds(units: list[str], k: int, seed: int, stream: int) -> dict[str, int]:
    u = sorted(set(units))
    perm = np.random.Generator(np.random.PCG64([seed, stream])).permutation(len(u))
    out = {}
    for pos in range(len(u)):
        out[u[int(perm[pos])]] = pos % k + 1
    return out


def cluster_parts(rows: list[dict[str, str]], unit: str, k: int, seed: int, repeat: int = 1) -> list[dict]:
    keys = [key(r[unit]) for r in rows]
    f = folds(keys, k, seed, repeat)
    parts = []
    for j in range(1, k + 1):
        test = [i + 1 for i, kk in enumerate(keys) if f[kk] == j]
        train = [i + 1 for i, kk in enumerate(keys) if f[kk] != j]
        parts.append({"part": j, "train": train, "test": test})
    return parts


def forecast_parts(rows: list[dict[str, str]], unit: str, time: str, origins: list[float]) -> list[dict]:
    c = sorted(origins)
    parts = []
    for j, cj in enumerate(c):
        hi = c[j + 1] if j + 1 < len(c) else math.inf
        train = [i + 1 for i, r in enumerate(rows) if float(r[time]) < cj]
        seen = {key(rows[i - 1][unit]) for i in train}
        test = [i + 1 for i, r in enumerate(rows) if cj <= float(r[time]) < hi and key(r[unit]) in seen]
        parts.append({"part": j + 1, "train": train, "test": test})
    return parts


def crossed_parts(rows: list[dict[str, str]], a: str, b: str, k: int, seed: int, scenario: str,
                  repeat: int = 1) -> list[dict]:
    ka = [key(r[a]) for r in rows]
    kb = [key(r[b]) for r in rows]
    fa = folds(ka, k, seed, repeat)
    fb = folds(kb, k, seed, 1000 + repeat)
    parts = []
    for j in range(1, k + 1):
        if scenario == "new_a":
            test = [i + 1 for i in range(len(rows)) if fa[ka[i]] == j]
            train = [i + 1 for i in range(len(rows)) if fa[ka[i]] != j]
        else:
            test = [i + 1 for i in range(len(rows)) if fa[ka[i]] == j and fb[kb[i]] == j]
            train = [i + 1 for i in range(len(rows)) if fa[ka[i]] != j and fb[kb[i]] != j]
        parts.append({"part": j, "train": train, "test": test})
    return parts


def write_folds(path: Path, parts: list[dict]) -> None:
    lines = ["part,row_id,role"]
    for p in parts:
        lines += [f"{p['part']},{r},train" for r in p["train"]]
        lines += [f"{p['part']},{r},test" for r in p["test"]]
    path.write_bytes(("\n".join(lines) + "\n").encode())


# Declared PF125 cases: (name, csv, kind, parameters). Folds are written by `python v160_amd_oracle.py`.
CASES = {
    "gauss_cluster": ("long_gauss.csv", "cluster", {"unit": "subj", "k": 5, "seed": 125}),
    "gauss_forecast": ("long_gauss.csv", "forecast", {"unit": "subj", "time": "time", "origins": [3.0, 4.0]}),
    "binary_cluster": ("clustered_binary.csv", "cluster", {"unit": "clinic", "k": 5, "seed": 125}),
    "ordinal_cluster": ("clustered_ordinal.csv", "cluster", {"unit": "clinic", "k": 5, "seed": 125}),
    "count_cluster": ("long_count.csv", "cluster", {"unit": "subj", "k": 4, "seed": 7}),
    "crossed_new_a": ("crossed.csv", "crossed", {"a": "rater", "b": "item", "k": 4, "seed": 125,
                                                 "scenario": "new_a"}),
    "crossed_new_both": ("crossed.csv", "crossed", {"a": "rater", "b": "item", "k": 3, "seed": 125,
                                                    "scenario": "new_both"}),
    "mmrm_cluster": ("long_gauss.csv", "cluster", {"unit": "subj", "k": 5, "seed": 31}),
}


def case_parts(folder: Path, name: str) -> list[dict]:
    csv_name, kind, p = CASES[name]
    rows = read(folder / csv_name)
    if kind == "cluster":
        return cluster_parts(rows, p["unit"], p["k"], p["seed"])
    if kind == "forecast":
        return forecast_parts(rows, p["unit"], p["time"], p["origins"])
    return crossed_parts(rows, p["a"], p["b"], p["k"], p["seed"], p["scenario"])


if __name__ == "__main__":
    here = Path(__file__).parent / "fixtures" / "v160" / "PF125_amd_group_time"
    for n in CASES:
        write_folds(here / f"folds_{n}.csv", case_parts(here, n))
