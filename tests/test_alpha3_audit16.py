"""ALPHA3-AUD16 corrections (docs/w1/W1_02_06_REPORT.md, AUD16 section); each fails on 686c4a6 unless marked as a
guard. Includes the schema-versioning rule: a typed-record layout fingerprint per schema version."""
from __future__ import annotations

import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from statexplore.core import typed_result as tr
from statexplore.core.schema import AnalysisResult, Status
from statexplore.core.typed_adapters import MAUCHLY_ALGORITHM
from statexplore.core.typed_result import typed_record, verify_stored
from w103_util import A3, errors, load, run, tab

B015 = A3 / "rb01506e" / "b01506e_records.json"
B015_SHA = "7465ceb1673f77a47261a3415e5a6296b3a0e7ac710c5788c37e9af910b1df76"
R577 = A3 / "r577908e" / "r577908e_records.json"


def ok(res):
    assert res.status in (Status.OK, Status.WARNING), errors(res)
    return res


def b015(case):
    assert hashlib.sha256(B015.read_bytes()).hexdigest() == B015_SHA, "fixture bytes changed"
    d = json.loads(B015.read_text(encoding="utf-8"))[case]
    return AnalysisResult.from_dict(d["result"]), d["typed"]


# ------------------------------------------------------------------------------------------------ AUD16-01

@pytest.mark.parametrize("case", ["mcnemar_b0_c5", "mcnemar_b0_c1"])
def test_aud16_01_n19_genuine_b01506e_mcnemar_b_zero_verifies(case):
    res, rec = b015(case)
    row = next(r for r in tab(res, "Paired effect measures") if r["measure"] == "Matched odds ratio")
    assert row["estimate"] == 0 and row["status"] == "ok"                       # what b01506e displayed and stored
    fresh = verify_stored(rec, res)
    e = next(x for x in fresh["effects"] if x["effect_id"] == "ratio.matched_or")
    assert e["status"] == "nonestimable" and "b = 0" in e["reason"]


def _mauchly_oracle(tmp_path, Y, g):
    from statexplore.rbridge.locate import find_rscript

    np.savetxt(tmp_path / "w.csv", Y, delimiter=",")
    pd.DataFrame({"g": g}).to_csv(tmp_path / "g.csv", index=False)
    k = Y.shape[1]
    script = tmp_path / "m.R"
    script.write_text(
        f'Y <- as.matrix(read.csv("{(tmp_path / "w.csv").as_posix()}", header = FALSE))\n'
        f'g <- factor(read.csv("{(tmp_path / "g.csv").as_posix()}")$g)\n'
        f'C <- contr.helmert({k}); C <- sweep(C, 2, sqrt(colSums(C^2)), "/")\n'
        't <- stats::mauchly.test(lm(Y %*% C ~ g)); cat(format(t$statistic, digits = 17), format(t$p.value, digits = 17))\n',
        encoding="utf-8")
    out = subprocess.run([str(find_rscript()), "--vanilla", str(script)], capture_output=True, text=True, timeout=120)
    return list(map(float, out.stdout.split()))


def test_aud16_01_k05_mixed_mauchly_uses_n_minus_groups(r_session, tmp_path):
    rng = np.random.default_rng(1605)
    g = np.repeat(["p", "q", "r"], [6, 7, 8])
    n, k = len(g), 4
    Y = rng.normal(0, 2, (n, 1)) + (g == "q")[:, None] + rng.normal(0, 1, (n, k)) * np.array([0.5, 1.0, 2.0, 1.5])
    d = pd.DataFrame({"id": np.repeat(np.arange(n), k), "t": np.tile([f"c{j}" for j in range(k)], n),
                      "g": np.repeat(g, k), "y": Y.ravel()})
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_mixed",
                 {"dependent": ["y"], "id": ["id"], "within": ["t"], "between": ["g"]}))
    W, p = _mauchly_oracle(tmp_path, Y, g)
    sph = {r["effect"]: r for r in tab(res, "Sphericity (Mauchly) and corrections")}
    assert sph["t"]["mauchly_W"] == pytest.approx(W, rel=1e-9) and sph["t"]["mauchly_p"] == pytest.approx(p, rel=1e-9)


def test_aud16_01_k18_k20_every_noncomputable_term_is_listed(r_session, tmp_path):
    rng = np.random.default_rng(1618)
    n = 2                                                     # fewer participants than cells: no sphericity anywhere
    cells = [(i, j) for i in range(3) for j in range(3)]
    Y = rng.normal(0, 1, (n, 1)) + rng.normal(0, 1, (n, 9))
    d = pd.DataFrame({"id": np.repeat(np.arange(n), 9), "A": np.tile([f"a{i}" for i, _ in cells], n),
                      "B": np.tile([f"b{j}" for _, j in cells], n), "y": Y.ravel()})
    res = ok(run(r_session, load(tmp_path, d, {"y": "continuous"}), "anova_rm",
                 {"dependent": ["y"], "id": ["id"], "within": ["A", "B"]}))
    msg = next(m for m in res.messages if "could not be computed" in m)
    note = next(t.notes for t in res.tables if t.name == "ANOVA table")
    assert "for: A, B, A:B" in msg and "UNCORRECTED df and p for A, B, A:B" in note
    assert res.status is Status.WARNING


# ------------------------------------------------------------------------------------------------ AUD16-02

def test_aud16_02_mauchly_provenance_of_old_and_new_records(r_session, tmp_path):
    res, rec = b015("rm_3x3")
    assert rec["schema"] == tr.SCHEMA_07
    fresh = verify_stored(rec, res)                            # the b01506e record verifies under its own schema
    assert fresh["mauchly_method"] == "car"
    old = [x for x in fresh["assessment"] if x["check"].startswith("Sphericity")]
    assert old and all(x["algorithm"].startswith("Mauchly W and p from car (summary.Anova.mlm), as computed before") for x in old)
    new = typed_record(ok(run(r_session, load(tmp_path, pd.DataFrame({k: v for k, v in zip(
        ("id", "A", "B", "y"), (np.repeat(np.arange(20), 9), np.tile([f"a{i}" for i in range(3) for _ in range(3)], 20),
                                np.tile([f"b{j}" for _ in range(3) for j in range(3)], 20),
                                np.random.default_rng(7).normal(0, 1, 180)))}), {"y": "continuous"}), "anova_rm",
        {"dependent": ["y"], "id": ["id"], "within": ["A", "B"]})))
    assert new["schema"] == tr.TYPED_SCHEMA and new["mauchly_method"] == "stats_contrasts"
    label = MAUCHLY_ALGORITHM["stats_contrasts"]                # exact: both labels mention stats::mauchly.test (AUD18-02)
    assert {x["algorithm"] for x in new["assessment"] if x["check"].startswith("Sphericity")} == {label}
    assert {x["algorithm"] for x in new["diagnostics"] if x["check"].startswith("Mauchly")} == {label}


def _paths(obj, prefix=""):
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(f"{prefix}.{k}")
            out |= _paths(v, f"{prefix}.{k}")
    elif isinstance(obj, list):
        for v in obj:
            out |= _paths(v, f"{prefix}[]")
    return out


# The rule (report section 12): every change of the typed-record LAYOUT gets its own schema version with a reader for
# the previous one. The fingerprint is the set of key paths of fresh records for a fixed corpus of genuine stored
# results (20 kinds from the 577908e fixture, the b01506e McNemar / RM records); a layout change without a schema bump
# changes the fingerprint and fails here.
LAYOUT_FINGERPRINTS = {
    "sx-typed-result/0.8-provisional": "af75664166f013e658c6682696ebb9cdad54f2195d158eafbcdf4bef58ca8b16",
    # 0.9 only added kinds (C13 / C14, ATA-X14): this corpus has none of them, so its layout is that of 0.8
    "sx-typed-result/0.9-provisional": "af75664166f013e658c6682696ebb9cdad54f2195d158eafbcdf4bef58ca8b16",
    # 0.10 (EXT-A5-03): every lm prediction interval carries status / review (this corpus has lm predictions)
    "sx-typed-result/0.10-provisional": "e05b0a4b4f6e7e92add9176baed25c1e5a6d05c5f47e40aa16e6ea3e4061920d",
    # 0.11 (beta.3, C23): only assoc_table records changed; this corpus has none, so its layout is that of 0.10
    "sx-typed-result/0.11-provisional": "e05b0a4b4f6e7e92add9176baed25c1e5a6d05c5f47e40aa16e6ea3e4061920d",
}


def test_aud16_02_layout_fingerprint_per_schema_version():
    corpus = [AnalysisResult.from_dict(d["result"]) for d in json.loads(R577.read_text(encoding="utf-8")).values()]
    corpus += [b015(c)[0] for c in ("mcnemar_b0_c5", "rm_3x3")]
    paths = set()
    for r in corpus:
        paths |= _paths(typed_record(r, origin="migrated"))
    fp = hashlib.sha256("\n".join(sorted(paths)).encode()).hexdigest()
    assert tr.TYPED_SCHEMA in LAYOUT_FINGERPRINTS, "new schema version without a recorded layout fingerprint"
    assert fp == LAYOUT_FINGERPRINTS[tr.TYPED_SCHEMA], f"typed-record layout changed without a schema bump: {fp}"
    assert tr.READABLE_SCHEMAS[0] == tr.TYPED_SCHEMA and len(set(tr.READABLE_SCHEMAS)) == len(tr.READABLE_SCHEMAS)
