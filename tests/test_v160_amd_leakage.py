"""v1.6.0 workstream V - V03 training-only MI, scaling and factor scoring inside validation parts (PF126).

Oracles (independent of the application): PF126 perturbation datasets and the native mice adverse control
(reference_r.json: pmm / norm isolated, polyreg leaks; committed in 702a3ae before these runs); numpy training means /
SDs; an independent one-factor ML fit by lavaan (oracle library, never on the application's path) on the training
rows. Tiers: training artefacts under perturbation EXACT (hex identity); z-score parameters CF; factor loadings and
weights PAR (abs 1e-4)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import model_builder as MB
from statexplore.core.derive import DerivedSpec
from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused
from statexplore.discovery import amd16_cv as CV

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF126_amd_leakage"
NATIVE = json.loads((FIX / "reference_r.json").read_text())
HELD = [int(x) for x in (FIX / "perturb_subjects.txt").read_text().split()]
RSCRIPT = r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe"
REDGREEN = Path(r"E:\sx_v160_work\amd\redgreen")


def load(tmp_path, name, derived=("fscore",)):
    p = tmp_path / name
    shutil.copyfile(FIX / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if c in ("subj", "grp") else "continuous")
    if "fscore" in derived:
        ds.add_derived(DerivedSpec("fscore", "mean_items", ["q1", "q2", "q3", "q4"], {"min_valid": 4}),
                       confirmed=True)
    if "z_x2" in derived:
        ds.add_derived(DerivedSpec("z_x2", "zscore", ["x2"]), confirmed=True)
    return ds


def model(preds=("x1", "x2", "fscore", "time")):
    return MB.guided("y", predictors=list(preds), groups=[{"group": ["subj"]}], method="ML",
                     inference="satterthwaite")


SPEC = CV.ValidationSpec(target="cluster", k=5, seed=126,
                         preprocess=({"op": "zscore", "var": "x2"},
                                     {"op": "factor_score", "var": "fscore", "items": ["q1", "q2", "q3", "q4"]}),
                         mi={"targets": ["x1"], "method": "pmm", "m": 2, "maxit": 5, "seed": 7})


def part1(res):
    rec = res.values["validation"]
    p = rec["parts"][0]
    assert p["part"] == 1 and p["status"] == "scored", p
    return rec, p


def artefacts(p):
    """Every training artefact of a part: preprocessing parameters, training-row imputations, fitted estimates."""
    out = []
    for imp in p["imputations"]:
        mi = {t: {"rows": [r for r, tr in zip(a["rows"], a["train"]) if tr],
                  "values": [v for v, tr in zip(a["values"], a["train"]) if tr]} for t, a in (imp["mi"] or {}).items()}
        out.append({"pre": imp["pre"], "mi_train": mi,
                    "fits": {k: {f: v for f, v in fit.items() if f != "checks"} for k, fit in imp["fits"].items()}})
    return out


# ------------------------------------------------------------------------------------------------ native evidence

def test_V03_native_mice_ignore_evidence():
    assert NATIVE["x1_pmm"]["identical_under_x_perturbation"] and NATIVE["x1_pmm"]["identical_under_y_perturbation"]
    assert NATIVE["x1_norm"]["identical_under_x_perturbation"] and NATIVE["x1_norm"]["identical_under_y_perturbation"]
    assert NATIVE["grp_polyreg"]["identical_under_x_perturbation"] is False          # the categorical leak
    assert NATIVE["versions"]["mice"] == "3.20.0"


def test_V03_heldout_subjects_are_fold_1_of_the_declared_partition(tmp_path):
    ds = load(tmp_path, "base.csv")
    u = CV.unit_frame(ds, [(1, model())], SPEC)
    parts = CV.partitions(u, SPEC)
    test_units = sorted({int(x) for x in u.set_index("row_id").loc[parts[0]["test"], "unit"]})
    assert test_units == HELD


# ------------------------------------------------------------------------------------------------ refusals

def test_V03_refusals(tmp_path):
    ds = load(tmp_path, "base.csv", derived=("fscore", "z_x2"))
    m = model()
    with pytest.raises(Refused) as e:        # categorical imputation target
        CV.check_config(ds, [(1, MB.guided("y", predictors=["x1", "grp"], groups=[{"group": ["subj"]}],
                                           method="ML", inference="satterthwaite"))],
                        CV.ValidationSpec(mi={"targets": ["grp"], "method": "pmm"}))
    assert e.value.rid == "v03.mi.ignore_categorical_leak"
    with pytest.raises(Refused) as e:        # a variable learned on all rows, not re-derived
        CV.check_config(ds, [(1, model(("x1", "z_x2", "time")))], CV.ValidationSpec())
    assert e.value.rid == "v03.preprocess.full_data_learned"
    CV.check_config(ds, [(1, model(("x1", "z_x2", "time")))],
                    CV.ValidationSpec(preprocess=({"op": "zscore", "var": "z_x2"},)))
    with pytest.raises(Refused) as e:        # pooled selection with MI
        CV.check_config(ds, [(1, m), (2, m)], CV.ValidationSpec(pipeline="pipeline", mi={"targets": ["x1"]}))
    assert e.value.rid == "mi.route.r18.refused"


# ------------------------------------------------------------------------------------------------ perturbation (R)

@pytest.fixture(scope="module")
def runs(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    tmp = tmp_path_factory.mktemp("amd_pf126")
    s = RSession(r_worker, tmp / "rs")
    out = {}
    for name in ("base.csv", "perturbed_y.csv", "perturbed_x.csv"):
        ds = load(tmp, name)
        out[name] = (ds, CV.run_validation(s, ds, model(), SPEC)[0])
    return out


@pytest.mark.r
def test_V03_training_artefacts_identical_under_heldout_perturbation(runs):
    _, base = runs["base.csv"]
    rb, pb = part1(base)
    assert rb["counts"]["failed"] == 0
    ab = artefacts(pb)
    assert ab[0]["pre"]["x2"]["op"] == "zscore" and ab[0]["pre"]["fscore"]["op"] == "factor_score"
    assert ab[0]["mi_train"] and all(x["rows"] for x in ab[0]["mi_train"].values())   # training imputations exist
    for name in ("perturbed_y.csv", "perturbed_x.csv"):
        _, r = runs[name]
        _, p = part1(r)
        assert artefacts(p) == ab, name                                               # EXACT (hex)
    # held-out predictions: unchanged when only held-out OUTCOMES change (they are masked); changed for covariates
    pred = lambda res: [x["predicted"] for x in res.values["validation"]["predictions"] if x["part"] == 1]  # noqa: E731
    assert pred(runs["perturbed_y.csv"][1]) == pred(base)
    assert pred(runs["perturbed_x.csv"][1]) != pred(base)
    REDGREEN.mkdir(parents=True, exist_ok=True)
    (REDGREEN / "V03_perturbation_green.json").write_text(json.dumps(
        {"declared": "part 1 training artefacts identical under held-out perturbation", "identical": True,
         "n_imputations": len(ab), "artefact_digest": __import__("hashlib").sha256(
             json.dumps(ab, sort_keys=True).encode()).hexdigest()}, indent=1))


@pytest.mark.r
def test_V03_red_control_full_data_scaling_leaks(r_worker, tmp_path, monkeypatch):
    """Power of the perturbation check: the refused configuration (z-score learned on ALL rows, not re-derived) run
    with the guard bypassed changes the training fit when only held-out covariates change."""
    from statexplore.analysis.session import RSession

    s = RSession(r_worker, tmp_path / "rs")
    orig = CV.check_config

    def no_guard(ds, models, v, rule="AIC"):
        try:
            orig(ds, models, v, rule)
        except Refused as e:
            if e.rid != "v03.preprocess.full_data_learned":
                raise
    monkeypatch.setattr(CV, "check_config", no_guard)
    v = CV.ValidationSpec(target="cluster", k=5, seed=126)
    fits = {}
    for name in ("base.csv", "perturbed_x.csv"):
        sub = tmp_path / name.split(".")[0]
        sub.mkdir()
        ds = load(sub, name, derived=("z_x2",))
        res, _ = CV.run_validation(s, ds, model(("z_x2", "time")), v)
        fits[name] = part1(res)[1]["imputations"][0]["fits"][1]["beta"]
    assert fits["base.csv"] != fits["perturbed_x.csv"]                                # RED: the leak is visible
    REDGREEN.mkdir(parents=True, exist_ok=True)
    (REDGREEN / "V03_full_data_scaling_red.json").write_text(json.dumps(
        {"declared": "z-score learned on all rows (guard bypassed): part 1 training betas change under held-out "
                     "covariate perturbation", "base": fits["base.csv"], "perturbed_x": fits["perturbed_x.csv"]},
        indent=1))


@pytest.mark.r
def test_V03_scaling_parameters_vs_numpy(runs):
    ds, res = runs["base.csv"]
    rec, p = part1(res)
    d = pd.read_csv(FIX / "base.csv")
    parts = CV.partitions(CV.unit_frame(ds, [(1, model())], SPEC), SPEC)
    tr = np.array(parts[0]["train"]) - 1
    for imp in p["imputations"]:
        a = imp["pre"]["x2"]
        x = d["x2"].to_numpy()[tr]
        assert abs(CV._hexf(a["mean"]) - x.mean()) <= 1e-12 * max(1, abs(x.mean()))
        assert abs(CV._hexf(a["sd"]) - x.std(ddof=1)) <= 1e-12 * x.std(ddof=1)


@pytest.mark.r
def test_V03_factor_weights_vs_independent_lavaan(runs, tmp_path):
    ds, res = runs["base.csv"]
    rec, p = part1(res)
    parts = CV.partitions(CV.unit_frame(ds, [(1, model())], SPEC), SPEC)
    rows = parts[0]["train"]
    (tmp_path / "rows.txt").write_text(" ".join(map(str, rows)))
    script = tmp_path / "fa.R"
    script.write_text(
        ".libPaths(c('E:/sx_v160_work/rlib_oracle', 'E:/sx_v16_amd/r/library'))\n"
        "suppressPackageStartupMessages(library(lavaan))\n"
        f"d <- read.csv('{(FIX / 'base.csv').as_posix()}')\n"
        f"r <- scan('{(tmp_path / 'rows.txt').as_posix()}', quiet = TRUE)\n"
        "x <- d[r, c('q1', 'q2', 'q3', 'q4')]; x <- x[complete.cases(x), ]\n"
        "f <- cfa('F =~ q1 + q2 + q3 + q4', data = x, std.lv = TRUE)\n"
        "s <- standardizedSolution(f); l <- s$est.std[s$op == '=~']\n"
        "cat(sprintf('%.17g', l), '\\n')\n")
    out = subprocess.run([RSCRIPT, "--vanilla", str(script)], capture_output=True, text=True, timeout=300)
    lam = np.array([float(x) for x in out.stdout.split()])
    if lam.sum() < 0:
        lam = -lam
    psi = 1 - lam ** 2
    W = np.linalg.solve(np.outer(lam, lam) + np.diag(psi), lam)
    a = p["imputations"][0]["pre"]["fscore"]
    assert np.max(np.abs(np.array(CV._hexv(a["loadings"])) - lam)) <= 1e-4
    assert np.max(np.abs(np.array(CV._hexv(a["weights"])) - W)) <= 1e-4
