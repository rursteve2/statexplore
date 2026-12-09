"""Generate GENUINE schema-0.11 typed records made at fit time by 78eeac9 (beta.3, C23: assoc_table records carry
descriptives.adjusted_residuals), the 0.11 genuine fixture of the versioning rule (ALPHA3-AUD18-01): one result of EVERY
typed kind (core.typed_adapters.ADAPTERS and the C01-C04 t-tests) with the same data and jobs as
rfde7ec8/make_fde7ec8_records.py, plus the Beta.2 association jobs of ree01adb/make_ee01adb_assoc_records.py (same data,
every assoc_table request variant and assoc_2x2), plus a 3 x 4 table with zero cells. Run with PYTHONPATH pointing at a
`git archive 78eeac9` export of the source (its own r\\library junction). Writes 78eeac9_records.json next to this file:
{case: {"kind", "result", "typed"}}. Synthetic data only."""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.core.typed_adapters import ADAPTERS
from statexplore.core.typed_result import _TEST_TABLE, TYPED_SCHEMA
from statexplore.rbridge.worker import RWorker

assert TYPED_SCHEMA == "sx-typed-result/0.11-provisional", TYPED_SCHEMA
import statexplore
print("statexplore imported from", statexplore.__file__)
tmp = Path(tempfile.mkdtemp(dir=sys.argv[1] if len(sys.argv) > 1 else None))
w = RWorker()
w.start()
s = RSession(w, tmp / "rs")


def load(df, measures, name):
    p = tmp / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v, m in measures.items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, "measure", m)
    return ds


rng = np.random.default_rng(1801)
n = 60
d = pd.DataFrame({"x": rng.normal(0, 1, n), "z": rng.normal(0, 1, n), "m": rng.choice(["p", "q", "r"], n),
                  "g": rng.choice(["a", "b", "c"], n), "a": rng.choice(["a1", "a2"], n)})
d["y"] = 1 + 0.5 * d.x + (d.m == "r") * d.x + rng.normal(0, 1, n)
d["w"] = d.y + rng.normal(0.3, 1, n)
d["v"] = d.y + rng.normal(0.1, 1, n)
d["cnt"] = rng.poisson(np.exp(0.3 + 0.4 * d.x))
d["nb"] = rng.negative_binomial(2, 2 / (2 + np.exp(0.5 + 0.4 * d.x)))
d["pos"] = rng.gamma(2.0, np.exp(0.2 + 0.3 * d.x) / 2.0)
d["ev"] = (rng.random(n) < 1 / (1 + np.exp(-d.x))).astype(int)
d["ord"] = np.digitize(d.x + rng.logistic(size=n), [-1, 0, 1]) + 1
d["lik"] = d["ord"]
for e in ("e1", "e2", "e3"):
    d[e] = rng.choice(["yes", "no"], n)
d["expo"] = rng.uniform(0.5, 3.0, n)            # drawn after the af23913 columns of d (their values are unchanged)
meas = {"expo": "continuous", "x": "continuous", "z": "continuous", "y": "continuous", "w": "continuous", "v": "continuous",
        "cnt": "continuous", "nb": "continuous", "pos": "continuous", "ord": "ordinal", "lik": "ordinal"}
ds = load(d, meas, "d.csv")
long = pd.DataFrame({"id": np.repeat(np.arange(15), 3), "t": np.tile(["c1", "c2", "c3"], 15),
                     "grp": np.repeat(np.where(np.arange(15) < 7, "p", "q"), 3)})
long["y"] = np.repeat(rng.normal(0, 2, 15), 3) + np.tile([0.0, 0.5, 1.2], 15) + rng.normal(0, 1, 45)
dl = load(long, {"y": "continuous"}, "long.csv")
two = long[long.t != "c3"]
d2 = load(two, {"y": "continuous"}, "two.csv")
V = {"dependent": ["y"]}
jobs = {
    "t_one_sample": (ds, "t_one_sample", V, {"mu": 0.5}),
    "t_independent": (ds, "t_independent", {"dependent": ["y"], "group": ["a"]}, {}),
    "t_welch": (ds, "t_welch", {"dependent": ["y"], "group": ["a"]}, {}),
    "t_paired": (ds, "t_paired", {"first": ["w"], "second": ["y"]}, {}),
    "anova_oneway": (ds, "anova_oneway", {"dependent": ["y"], "factors": ["g"]}, {}),
    "anova_factorial": (ds, "anova_factorial", {"dependent": ["y"], "factors": ["g", "a"]}, {"ss_type": "2"}),
    "ancova": (ds, "ancova", {"dependent": ["y"], "factors": ["g"], "covariates": ["x"]}, {}),
    "anova_welch": (ds, "anova_welch", {"dependent": ["y"], "factor": ["g"]}, {}),
    "anova_rm": (dl, "anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["t"]}, {}),
    "anova_rm_two_level": (d2, "anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["t"]}, {}),
    "anova_mixed": (dl, "anova_mixed", {"dependent": ["y"], "id": ["id"], "within": ["t"], "between": ["grp"]}, {}),
    "lm": (ds, "lm", {"dependent": ["y"], "predictors": ["x", "m"]}, {"interactions": "two_way", "predict_at": "x = 0, 1"}),
    "lm_hierarchical": (ds, "lm_hierarchical", {"dependent": ["y"], "block1": ["x"], "block2": ["z", "m"]}, {}),
    "cor_pair": (ds, "cor_pair", {"x": ["x"], "y": ["y"]}, {}),
    "cor_partial": (ds, "cor_partial", {"x": ["x"], "y": ["y"], "controls": ["z"]}, {}),
    "cor_matrix": (ds, "cor_matrix", {"variables": ["x", "y", "z"]}, {}),
    "logistic": (ds, "logistic", {"dependent": ["ev"], "predictors": ["x"]}, {"event": 1.0}),
    "ordinal_reg": (ds, "ordinal_reg", {"dependent": ["ord"], "predictors": ["x"]}, {}),
    "multinom_reg": (ds, "multinom_reg", {"dependent": ["g"], "predictors": ["x"]}, {}),
    "likert_sensitivity": (ds, "likert_sensitivity", {"dependent": ["lik"], "predictors": ["x"]}, {}),
    "glm_poisson": (ds, "glm_poisson", {"dependent": ["cnt"], "predictors": ["x"]}, {}),
    "glm_nb2": (ds, "glm_nb2", {"dependent": ["nb"], "predictors": ["x"]}, {}),
    "glm_quasipoisson": (ds, "glm_quasipoisson", {"dependent": ["nb"], "predictors": ["x"]}, {}),
    "glm_gamma": (ds, "glm_gamma", {"dependent": ["pos"], "predictors": ["x"]}, {}),
    "wilcoxon_one_sample": (ds, "wilcoxon_one_sample", V, {}),
    "wilcoxon_paired": (ds, "wilcoxon_paired", {"first": ["w"], "second": ["y"]}, {}),
    "mann_whitney": (ds, "mann_whitney", {"dependent": ["y"], "group": ["a"]}, {"group1": "a1", "group2": "a2"}),
    "kruskal_wallis": (ds, "kruskal_wallis", {"dependent": ["y"], "group": ["g"]}, {}),
    "friedman": (ds, "friedman", {"conditions": ["y", "w", "v"]}, {}),
    "gof_chisq": (ds, "gof_chisq", {"variable": ["g"]}, {}),
    "prop_two": (ds, "prop_two", {"outcome": ["e1"], "group": ["a"]}, {"event": "yes", "group1": "a1", "group2": "a2"}),
    "sign_one_sample": (ds, "sign_one_sample", V, {}),
    "sign_paired": (ds, "sign_paired", {"first": ["w"], "second": ["y"]}, {}),
    "binom_exact": (ds, "binom_exact", {"outcome": ["e1"]}, {"event": "yes"}),
    "prop_one": (ds, "prop_one", {"outcome": ["e1"]}, {"event": "yes"}),
    "mcnemar": (ds, "mcnemar", {"first": ["e1"], "second": ["e2"]}, {"event": "yes"}),
    "cochran_q": (ds, "cochran_q", {"conditions": ["e1", "e2", "e3"]}, {"event": "yes", "pairwise": "mcnemar_exact"}),
    "ks_two_sample": (ds, "ks_two_sample", {"dependent": ["y"], "group": ["a"]}, {"group1": "a1", "group2": "a2"}),
    "dunn": (ds, "dunn", {"dependent": ["y"], "group": ["g"]}, {}),
    "pairwise_wilcoxon": (ds, "pairwise_wilcoxon", {"conditions": ["y", "w", "v"]}, {"design": "paired"}),
    "equivalence_tost": (ds, "equivalence_tost", V, {"design": "one_sample", "lower": -0.5, "upper": 2.0}),
    "noninferiority": (ds, "noninferiority", V, {"design": "one_sample", "margin": -0.4, "direction": "higher_better"}),
    "glm_poisson_exposure": (ds, "glm_poisson", {"dependent": ["cnt"], "predictors": ["x"], "exposure": ["expo"]}, {}),
    "lm_robust": (ds, "lm_robust", {"dependent": ["y"], "predictors": ["x", "m"]}, {"hc_type": "HC3"}),
    "boot_mean": (ds, "boot_mean", V, {"boot_draws": 1000, "seed": 11}),
    "boot_paired": (ds, "boot_paired", {"first": ["w"], "second": ["y"]}, {"boot_draws": 1000, "seed": 12}),
    "boot_two_group": (ds, "boot_two_group", {"dependent": ["y"], "group": ["a"]}, {"boot_draws": 1000, "seed": 13}),
    "lm_pi_extrapolated": (ds, "lm", {"dependent": ["y"], "predictors": ["x"]}, {"predict_at": "x = 0, 9"}),
}
# ---- the Beta.2 association jobs (ree01adb data, seed 2611) and a sparse 3 x 4 table (C23 residuals, zero cells)
rng2 = np.random.default_rng(2611)
na = 90
da = pd.DataFrame({"r3": rng2.choice(["a", "b", "c"], na), "c3": rng2.choice(["u", "v", "w"], na),
                   "y": rng2.choice(["yes", "no"], na), "g": rng2.choice(["A", "B"], na)})
dsa = load(da, {"r3": "nominal", "c3": "nominal", "y": "nominal", "g": "nominal"}, "assoc.csv")
sparse = [[0, 2, 1, 3], [4, 0, 0, 1], [1, 2, 3, 0]]
dsp = load(pd.DataFrame([(f"r{i + 1}", f"c{j + 1}") for i, r in enumerate(sparse) for j, k in enumerate(r)
                         for _ in range(k)], columns=["r", "c"]), {"r": "nominal", "c": "nominal"}, "sparse.csv")
jobs.update({
    "assoc_table_chisq_rxc": (dsa, "assoc_table", {"row": ["r3"], "col": ["c3"]}, {"test": "chisq"}),
    "assoc_table_chisq_yates_2x2": (dsa, "assoc_table", {"row": ["g"], "col": ["y"]}, {"test": "chisq_yates"}),
    "assoc_table_fisher_2x2": (dsa, "assoc_table", {"row": ["g"], "col": ["y"]}, {"test": "fisher"}),
    "assoc_table_fisher_mc_rxc": (dsa, "assoc_table", {"row": ["r3"], "col": ["c3"]}, {"test": "fisher_mc", "seed": 5}),
    "assoc_2x2": (dsa, "assoc_2x2", {"outcome": ["y"], "group": ["g"]},
                  {"event": "yes", "outcome_ref": "no", "exposed": "A", "comparison": "B"}),
    "assoc_table_chisq_3x4_zero_cells": (dsp, "assoc_table", {"row": ["r"], "col": ["c"]}, {"test": "chisq"}),
})
kinds = set(ADAPTERS) | set(_TEST_TABLE)
assert kinds <= {k for _, k, _, _ in jobs.values()}, sorted(kinds - {k for _, k, _, _ in jobs.values()})
out = {}
for name, (dsx, key, v, o) in jobs.items():
    proj = Project(dsx)
    r, _ = run_analysis(s, dsx, BY_KEY[key], v, o)
    proj.add_result(r)
    print(name, r.status, r.id in proj.typed)
    assert r.id in proj.typed, name
    out[name] = {"kind": key, "result": r.to_dict(), "typed": proj.typed[r.id]}
    if key == "assoc_table":
        print("  adjusted residuals:", proj.typed[r.id]["descriptives"]["adjusted_residuals"]["status"])
    if key == "lm" and proj.typed[r.id].get("predictions"):
        print("  prediction-interval screens:", [x["prediction_interval"].get("status")
                                                 for x in proj.typed[r.id]["predictions"]["rows"]])
w.stop()
Path(__file__).with_name("78eeac9_records.json").write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
