"""Generator of the v1.5.0 missing-data / MI reference inputs (V15-PF01..PF05, PF13, PF16, PF17).

Pinned BEFORE the implementation (BRIEF_COMMON "pin before implementing"). Synthetic data only. Every numeric value is
a dyadic rational (k / 1024) or a small integer, so the decimal text written here is the exact binary value in every
reader (Python float(), R read.csv / strtod): the app and the independent R reference scripts see bit-identical inputs.
The PF042/PF044 anchor data (SX009) is copied byte-for-byte from the Permanent Fixtures v0.16.0 and its SHA-256 is
checked against the accepted manifest.

Run:  python generate_mi_fixtures.py <fixtures/v150 folder> [<path to SX009_Missingness.csv>]
Deterministic: numpy.random.default_rng with the per-case seeds below; rerunning writes byte-identical files.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np

SX009_SHA256 = "409dc68572c9bb900fb0069b36fd9afb78b5607d12305186c9bb08733c8eba15"   # PF042_048/SHA256SUMS.txt


def dy(x: np.ndarray) -> np.ndarray:
    """Round to a multiple of 1/1024 (exact in binary and in short decimal text)."""
    return np.round(np.asarray(x, dtype=float) * 1024.0) / 1024.0


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    f = float(v)
    if np.isnan(f):
        return ""
    if np.isinf(f):
        return "inf" if f > 0 else "-inf"
    if f.is_integer():
        return str(int(f))
    return repr(f)        # dyadic: repr is the exact value


def write_csv(path: Path, cols: dict[str, list]) -> None:
    names = list(cols)
    n = len(cols[names[0]])
    lines = [",".join(names)]
    for i in range(n):
        lines.append(",".join(fmt(cols[c][i]) for c in names))
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pf01(out: Path) -> None:
    """40 rows = 20 participants x 2 waves, 4 sites. States: blank, declared code 999 (score, declared in the case
    dictionary only), nonfinite inf/-inf (weight_kg), structural rule (preg not applicable when sex == 1), structural code
    -8 (mood), one observed value in a not-applicable cell (preg, sex == 1, row 6)."""
    rng = np.random.default_rng(150001)
    n = 40
    pid = np.repeat(np.arange(1, 21), 2)
    wave = np.tile([1, 2], 20)
    site = np.repeat([1, 2, 3, 4], 10)
    sex = np.repeat(rng.integers(0, 2, 20), 2)
    age = dy(rng.normal(45, 10, n)).astype(object)
    for i in (2, 9, 17, 30):
        age[i] = None
    score = dy(rng.normal(50, 8, n)).astype(object)
    for i in (1, 4, 12, 21, 33):
        score[i] = None
    for i in (7, 13, 26):
        score[i] = 999
    weight = dy(rng.normal(70, 12, n)).astype(object)
    weight[3] = float("inf")
    weight[28] = float("-inf")
    weight[15] = None
    preg = rng.integers(0, 4, n).astype(object)
    for i in range(n):
        if sex[i] == 1:
            preg[i] = None
    male_rows = [i for i in range(n) if sex[i] == 1]
    preg[male_rows[2]] = 1                      # observed in a not-applicable cell (inconsistency)
    fem_rows = [i for i in range(n) if sex[i] == 0]
    for i in fem_rows[1:4]:
        preg[i] = None                          # ordinary missing among applicable cells
    mood = rng.integers(1, 5, n).astype(object)
    for i in (0, 11, 19):
        mood[i] = -8
    for i in (5, 24):
        mood[i] = None
    write_csv(out / "pf01_states.csv", {"row_id": list(range(1, n + 1)), "pid": pid.tolist(), "wave": wave.tolist(),
                                       "site": site.tolist(), "sex": sex.tolist(), "age": age.tolist(),
                                       "score": score.tolist(), "weight_kg": weight.tolist(), "preg": preg.tolist(),
                                       "mood": mood.tolist()})


def pf02(out: Path) -> None:
    rng = np.random.default_rng(150002)
    mu = np.array([1.0, 2.0, 3.0])
    sig = np.array([[1.0, 0.5, 0.25], [0.5, 2.0, 0.5], [0.25, 0.5, 1.5]])
    L = np.linalg.cholesky(sig)

    def mvn(n):
        return dy(mu + rng.standard_normal((n, 3)) @ L.T)

    # (a) MAR-type missingness (x2 depends on observed x1) and MCAR x3
    X = mvn(200)
    u = rng.uniform(size=(200, 3))
    pmar = 1 / (1 + np.exp(-(-1.5 + 1.2 * (X[:, 0] - 1))))
    M = np.zeros_like(X, dtype=bool)
    M[:, 1] = u[:, 1] < pmar
    M[:, 2] = u[:, 2] < 0.15
    M[:, 0] = u[:, 0] < 0.05
    M[M.all(axis=1), 0] = False
    A = X.astype(object)
    A[M] = None
    write_csv(out / "pf02_mar.csv", {"x1": A[:, 0].tolist(), "x2": A[:, 1].tolist(), "x3": A[:, 2].tolist()})
    # (b) MCAR missingness
    X = mvn(200)
    u = rng.uniform(size=(200, 3))
    M = u < np.array([0.10, 0.20, 0.15])
    M[M.all(axis=1), 0] = False
    B = X.astype(object)
    B[M] = None
    write_csv(out / "pf02_mcar.csv", {"x1": B[:, 0].tolist(), "x2": B[:, 1].tolist(), "x3": B[:, 2].tolist()})
    # (c) adverse: singular (x3 = x1 + x2 exactly), categorical code, complete data, all-missing variable, too few rows
    X = mvn(60)
    s3 = X[:, 0] + X[:, 1]                     # exact sum of dyadics with small magnitude
    S = np.column_stack([X[:, 0], X[:, 1], s3]).astype(object)
    S[rng.uniform(size=60) < 0.2, 1] = None
    write_csv(out / "pf02_singular.csv", {"x1": S[:, 0].tolist(), "x2": S[:, 1].tolist(), "x3": S[:, 2].tolist()})
    X = mvn(60)
    cat = rng.integers(1, 4, 60)
    C = X.astype(object)
    C[rng.uniform(size=60) < 0.2, 1] = None
    write_csv(out / "pf02_categorical.csv", {"x1": C[:, 0].tolist(), "x2": C[:, 1].tolist(), "region": cat.tolist()})
    X = mvn(30)
    write_csv(out / "pf02_complete.csv", {"x1": X[:, 0].tolist(), "x2": X[:, 1].tolist(), "x3": X[:, 2].tolist()})
    X = mvn(30).astype(object)
    X[:, 2] = None
    X[rng.uniform(size=30) < 0.2, 1] = None
    write_csv(out / "pf02_allmissing.csv", {"x1": X[:, 0].tolist(), "x2": X[:, 1].tolist(), "x3": X[:, 2].tolist()})
    X = mvn(4).astype(object)
    X[0, 1] = None
    write_csv(out / "pf02_toofew.csv", {"x1": X[:, 0].tolist(), "x2": X[:, 1].tolist(), "x3": X[:, 2].tolist()})
    (out / "pf02_known_params.json").write_bytes(json.dumps(
        {"mu": mu.tolist(), "sigma": sig.tolist(), "note": "population parameters of the generator (exact dyadics)"},
        indent=1).encode())


def pf04(out: Path) -> None:
    rng = np.random.default_rng(150004)
    n = 240
    x = dy(rng.normal(0, 1, n))
    grp = rng.integers(1, 4, n)
    eta = -0.3 + 1.1 * x + 0.4 * (grp == 2)
    b = (rng.uniform(size=n) < 1 / (1 + np.exp(-eta))).astype(int)
    lat = 0.8 * x + rng.logistic(size=n)
    o = 1 + (lat > -1.0).astype(int) + (lat > 0.3).astype(int) + (lat > 1.5).astype(int)
    sc = np.column_stack([np.zeros(n), 0.9 * x, -0.7 * x + 0.5 * (grp == 3)])
    pr = np.exp(sc) / np.exp(sc).sum(axis=1, keepdims=True)
    c = np.array([1 + rng.choice(3, p=p) for p in pr])
    z = dy(0.5 * x + rng.normal(0, 1, n))
    pm = 1 / (1 + np.exp(-(-1.4 + 0.6 * x)))
    cols = {"x": x.tolist(), "grp": grp.tolist()}
    for name, v in (("b", b), ("c", c), ("o", o), ("z", z)):
        a = v.astype(object)
        a[rng.uniform(size=n) < pm] = None
        cols[name] = a.tolist()
    write_csv(out / "pf04_categorical.csv", cols)
    # adverse: complete separation of b by x (b = 1 exactly when x > 0), sparse category of c (level 3 observed twice)
    xs = dy(rng.normal(0, 1, 80))
    bs = (xs > 0).astype(int).astype(object)
    bs[rng.uniform(size=80) < 0.2] = None
    cs = rng.integers(1, 3, 80).astype(object)
    cs[[5, 40]] = 3
    cs[rng.uniform(size=80) < 0.15] = None
    cs[[5, 40]] = 3
    write_csv(out / "pf04_adverse.csv", {"x": xs.tolist(), "b": bs.tolist(), "c": cs.tolist()})


def pf05(out: Path) -> None:
    rng = np.random.default_rng(150005)
    n = 150
    w = dy(rng.normal(72, 11, n))
    h = np.round(rng.normal(1.70, 0.09, n) * 64) / 64           # multiples of 1/64 m
    x = dy(rng.normal(0, 1, n))
    z = dy(0.4 * x + rng.normal(0, 1, n))
    sex = rng.integers(0, 2, n)
    y = dy(5 + 0.05 * w + 0.8 * x + 0.5 * z + 0.6 * x * z + rng.normal(0, 1, n))
    site = rng.integers(1, 6, n)
    wt = 1 + rng.integers(0, 3, n)
    W = w.astype(object)
    H = h.astype(object)
    Z = z.astype(object)
    W[rng.uniform(size=n) < 0.15] = None
    H[rng.uniform(size=n) < 0.10] = None
    Z[rng.uniform(size=n) < 0.20] = None
    bmi = [None if (a is None or b is None) else a / (b * b) for a, b in zip(W, H)]
    xz = [None if b is None else a * b for a, b in zip(x, Z)]
    preg = rng.integers(0, 3, n).astype(object)
    preg[sex == 1] = None
    preg[(sex == 0) & (rng.uniform(size=n) < 0.2)] = None
    idv = np.arange(1, n + 1).astype(object)
    write_csv(out / "pf05_passive.csv", {"id": idv.tolist(), "site": site.tolist(), "wt": wt.tolist(),
                                        "sex": sex.tolist(), "w": W.tolist(), "h": H.tolist(),
                                        "bmi": bmi, "x": x.tolist(), "z": Z.tolist(), "xz": xz, "y": y.tolist(),
                                        "preg": preg.tolist()})
    # adverse: an observed bmi inconsistent with w / h^2 (row 3), a missing site (design key) and a missing id
    bad_bmi = list(bmi)
    k = next(i for i, v in enumerate(bad_bmi) if v is not None)
    bad_bmi[k] = bad_bmi[k] + 1.0
    site_m = site.astype(object)
    site_m[7] = None
    id_m = idv.copy()
    id_m[9] = None
    write_csv(out / "pf05_adverse.csv", {"id": id_m.tolist(), "site": site_m.tolist(), "wt": wt.tolist(),
                                        "sex": sex.tolist(), "w": W.tolist(), "h": H.tolist(), "bmi": bad_bmi,
                                        "x": x.tolist(), "z": Z.tolist(), "xz": xz, "y": y.tolist(),
                                        "preg": preg.tolist()})


def pf13(out: Path) -> None:
    rng = np.random.default_rng(150013)
    n = 100
    x = dy(rng.normal(0, 1, n))
    y = dy(1 + 0.8 * x + rng.normal(0, 1, n))
    Y = y.astype(object)
    Y[rng.uniform(size=n) < 1 / (1 + np.exp(-(-0.8 + 0.9 * x)))] = None
    write_csv(out / "pf13_mc.csv", {"x": x.tolist(), "y": Y.tolist()})


def main(root: Path, sx009: Path | None) -> None:
    cases = {"V15-PF01": pf01, "V15-PF02": pf02, "V15-PF04": pf04, "V15-PF05": pf05, "V15-PF13": pf13}
    for cid, fn in cases.items():
        d = root / cid
        d.mkdir(parents=True, exist_ok=True)
        fn(d)
    d3 = root / "V15-PF03"
    d3.mkdir(parents=True, exist_ok=True)
    if sx009 is not None:
        if sha(sx009) != SX009_SHA256:
            raise SystemExit("SX009_Missingness.csv does not match the accepted PF042-048 SHA-256")
        shutil.copyfile(sx009, d3 / "SX009_Missingness.csv")
        (root / "V15-PF01").joinpath("SX009_Missingness.csv").write_bytes(sx009.read_bytes())
    for cid in sorted(list(cases) + ["V15-PF03"]):
        d = root / cid
        files = sorted(p for p in d.iterdir() if p.suffix in (".csv", ".json") and p.name != "expected.json")
        (d / "INPUTS.sha256").write_bytes("".join(f"{sha(p)}  {p.name}\n" for p in files).encode())


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
