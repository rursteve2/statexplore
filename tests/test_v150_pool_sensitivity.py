"""V15-PF10 (M11, MI-R21 comparison side): prespecified MNAR delta grids (continuous additive, binary log-odds), the
tipping display, the MAR reference, complete-case comparators and alternative-plan comparison, with adverse controls
(grid tuning, nonfinite / wrong-scale delta, no-missing target, observed values altered, sign reversal)."""
from __future__ import annotations

import csv
import math
from pathlib import Path

import pandas as pd
import pytest

from statexplore.core.importers import import_file
from statexplore.mi import routes as R
from statexplore.mi import sensitivity as S

FX = Path(__file__).parent / "fixtures" / "v150" / "V15-PF10"
EXP: dict[str, dict[str, str]] = {}
for _r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8")):
    EXP.setdefault(_r["config"], {})[_r["key"]] = _r["value"]
LONG = pd.read_csv(FX / "PF10_scenarios.csv")
Y_GRID = (-1.0, -0.5, 0.0, 0.5, 1.0)
B_GRID = (-1.5, 0.0, 1.5)
ANALYSES = {
    "S1": (R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x1", "grp"]}), "grp=B", "y", "outcome_units",
           Y_GRID, "y"),
    "S2": (R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": 0.0}), "mean", "y", "outcome_units", Y_GRID,
           "y"),
    "S3": (R.MIAnalysisSpec("logistic", {"dependent": ["yb"], "predictors": ["x1", "grp"]}), "grp=B", "yb", "log_odds",
           B_GRID, "b"),
}


def _dataset(tmp_path):
    p = tmp_path / "PF10_data.csv"
    p.write_bytes((FX / "PF10_data.csv").read_bytes())
    ds = import_file(p)
    for v, lab in (("grp", {1: "A", 2: "B"}), ("yb", {0: "No", 1: "Yes"})):
        ds.set_variable_field(v, "measure", "nominal")
        ds.var(v).value_labels = dict(lab)
    for v in ("x1", "y", "id"):
        ds.set_variable_field(v, "measure", "continuous")
    return ds


def _frames(ds, scenario):
    out = []
    for i in range(1, 6):
        f = LONG[(LONG.scenario == scenario) & (LONG[".imp"] == i)].drop(columns=["scenario", ".imp", ".id"])
        f = f.reset_index(drop=True)
        f.index = ds.raw.index
        out.append(f)
    return out


def _label(prefix, d):
    return f"{prefix}{d:g}"


def _scenarios(ds, prefix, grid):
    return [S.Scenario(d, _frames(ds, _label(prefix, d)), R.SetIdentity(set_id=f"PF10-{_label(prefix, d)}"))
            for d in grid]


@pytest.fixture(scope="module")
def results(r_worker, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pf10")
    ds = _dataset(tmp)
    out = {}
    for a, (spec, term, target, scale, grid, prefix) in ANALYSES.items():
        plan = S.SensitivityPlan(target=target, scale=scale, deltas=grid, rationale="fixture V15-PF10")
        out[a] = S.delta_sensitivity(r_worker, ds, spec, plan, _scenarios(ds, prefix, grid), term=term,
                                     mar=S.Scenario(0.0, _frames(ds, "MAR"), R.SetIdentity(set_id="PF10-MAR")),
                                     workdir=tmp / a)
        out[a + ".cc"] = R.complete_case(r_worker, ds, spec, workdir=tmp / (a + "cc"))
    return ds, out


def _f(x):
    return math.inf if x == "Inf" else -math.inf if x == "-Inf" else float(x)


def test_MI_R21_known_delta_algebra_of_the_fixture_scenarios():
    """Independent of the app: y(delta) - y(MAR) = delta on every imputed cell and 0 on observed cells; delta = 0
    equals the MAR completion; the imputed 1s of yb grow monotonically with the log-odds delta."""
    obs = pd.read_csv(FX / "PF10_data.csv")
    miss = obs.y.isna().to_numpy()
    for i in range(1, 6):
        mar = LONG[(LONG.scenario == "MAR") & (LONG[".imp"] == i)].y.to_numpy()
        for d in Y_GRID:
            sc = LONG[(LONG.scenario == _label("y", d)) & (LONG[".imp"] == i)].y.to_numpy()
            assert abs((sc - mar)[miss] - d).max() <= 1e-12 and abs((sc - mar)[~miss]).max() == 0
        ones = [set(LONG[(LONG.scenario == _label("b", d)) & (LONG[".imp"] == i) & (LONG.yb == 1)].id) for d in B_GRID]
        assert ones[0] <= ones[1] <= ones[2]
        marb = LONG[(LONG.scenario == "MAR") & (LONG[".imp"] == i)].yb.to_numpy()
        assert (LONG[(LONG.scenario == "b0") & (LONG[".imp"] == i)].yb.to_numpy() == marb).all()


@pytest.mark.parametrize("a", list(ANALYSES))
def test_MI_R21_delta_grid_pooled_results_match_native(results, a):
    _ds, out = results
    rec = out[a]
    e = EXP[a]
    assert rec["status"] == "ok", rec.get("message")
    grid = ANALYSES[a][4]
    assert [r["delta"] for r in rec["scenarios"]] == list(grid)
    for r in rec["scenarios"]:
        k = f"delta={r['delta']:g}"
        se = float(e[f"{k}.se"])
        for key in ("qbar", "ci_low", "ci_high"):
            got = r["estimate"] if key == "qbar" else _f(r[key])
            assert abs(got - float(e[f"{k}.{key}"])) <= 1e-9 * se, (k, key)
        for key in ("se", "df", "fmi"):
            assert r[key] == pytest.approx(float(e[f"{k}.{key}"]), rel=1e-9)
        assert r["log_p"] == pytest.approx(float(e[f"{k}.logp"]), rel=1e-9)
        assert int(r["significant"]) == int(float(e[f"{k}.significant"]))
    assert rec["mar_reference"]["equals_reference_delta"] is True     # delta = 0 reproduces the MAR route exactly
    assert rec["mar_reference"]["estimate"] == pytest.approx(float(e["MAR.qbar"]), rel=1e-12)
    assert rec["sign_reversal"] is bool(int(float(e["sign_reversal"])))
    assert rec["plan"]["plan_hash"] and rec["disclaimer"].startswith("Sensitivity analysis")


@pytest.mark.parametrize("a", list(ANALYSES))
def test_MI_R21_tipping_intervals_match_native(results, a):
    _ds, out = results
    tip = out[a]["tipping"]
    e = EXP[a]
    for name in ("negative", "positive"):
        st = e[f"tip_{name}.status"]
        assert tip[name]["status"] == st
        if st == "bracketed":
            assert tip[name]["from"] == float(e[f"tip_{name}.from"]) and tip[name]["to"] == float(e[f"tip_{name}.to"])
            assert tip[name]["interpolated"] == pytest.approx(float(e[f"tip_{name}.interpolated"]), rel=1e-9)
            assert "not itself an analysed scenario" in tip[name]["interpolation_label"]


@pytest.mark.parametrize("a", list(ANALYSES))
def test_M11_complete_case_comparator_is_a_different_sample(results, a):
    _ds, out = results
    cc = out[a + ".cc"]
    e = EXP[a]
    assert cc["status"] == "ok" and cc["kind"] == "complete_case"
    t = next(x for x in cc["terms"] if x["term"] == ANALYSES[a][1])
    se = float(e["CC.se"])
    assert abs(t["estimate"] - float(e["CC.est"])) <= 1e-9 * se and t["se"] == pytest.approx(se, rel=1e-9)
    for k in ("ci_low", "ci_high"):
        assert abs(t[k] - float(e[f"CC.{k}"])) <= 1e-9 * se
    assert t["log_p"] == pytest.approx(float(e["CC.logp"]), rel=1e-9)
    assert cc["sample"]["analysed"] == int(float(e["CC.n"])) < cc["sample"]["rows_in_view"] == 150
    assert "different" in cc["label"]


def test_M11_alternative_plan_comparison(results, r_worker, tmp_path):
    ds, _out = results
    spec = ANALYSES["S1"][0]
    a = R.run(r_worker, ds, spec, _frames(ds, "MAR"), R.SetIdentity(set_id="MAR"), workdir=tmp_path / "a")
    b = R.run(r_worker, ds, spec, _frames(ds, "y0.5"), R.SetIdentity(set_id="y+0.5"), workdir=tmp_path / "b")
    cmp_ = S.compare_plans(a, b, labels=("MAR", "delta 0.5"))
    assert cmp_["status"] == "ok"
    row = next(r for r in cmp_["terms"] if r["term"] == "grp=B")
    assert row["difference"] == pytest.approx(b["terms"][2]["qbar"] - a["terms"][2]["qbar"], rel=1e-15)
    other = R.run(r_worker, ds, ANALYSES["S2"][0], _frames(ds, "MAR"), workdir=tmp_path / "c")
    assert S.compare_plans(a, other)["reason"] == "different_analysis"


# ------------------------------------------------------------------------------------------------- adverse

def test_MI_R21_grid_must_match_prespecified_plan(tmp_path):
    ds = _dataset(tmp_path)
    spec, term, target, scale, grid, prefix = ANALYSES["S1"]
    plan = S.SensitivityPlan(target=target, scale=scale, deltas=(-0.5, 0.0, 0.5))
    rec = S.delta_sensitivity(None, ds, spec, plan, _scenarios(ds, prefix, grid), term=term)
    assert (rec["status"], rec["reason"]) == ("refused", "grid_mismatch") and "post hoc" in rec["message"]


@pytest.mark.parametrize("plan,reason", [
    (S.SensitivityPlan("y", "outcome_units", (0.0, float("nan"))), "invalid_delta"),
    (S.SensitivityPlan("y", "outcome_units", (0.0, float("inf"))), "invalid_delta"),
    (S.SensitivityPlan("y", "log_odds", (0.0, 1.0)), "delta_scale"),
    (S.SensitivityPlan("yb", "outcome_units", (0.0, 1.0)), "delta_scale"),
    (S.SensitivityPlan("x1", "outcome_units", (0.0, 1.0)), "not_applicable"),
    (S.SensitivityPlan("y", "outcome_units", (0.0, 1.0, 1.0)), "duplicate_delta"),
])
def test_MI_R21_invalid_plans_refused(tmp_path, plan, reason):
    ds = _dataset(tmp_path)
    rec = S.delta_sensitivity(None, ds, ANALYSES["S1"][0], plan, [], term="grp=B")
    assert (rec["status"], rec["reason"]) == ("refused", reason)


def test_MI_R21_observed_alteration_in_a_scenario_is_refused(tmp_path):
    ds = _dataset(tmp_path)
    spec, term, target, scale, grid, prefix = ANALYSES["S1"]
    scen = _scenarios(ds, prefix, grid)
    bad = [f.copy() for f in scen[1].completed]
    obs_row = ds.raw.index[ds.raw["y"].notna()][0]
    bad[0].loc[obs_row, "y"] = bad[0].loc[obs_row, "y"] + 0.25      # an "imputation" that moved an observed value
    r = R.run(None, ds, spec, bad)
    assert (r["status"], r["reason"]) == ("refused", "observed_changed")


def test_MI_R21_sign_reversal_and_reference_handling_in_tipping():
    rows = [dict(delta=d, estimate=e, null=0.0, significant=s, ci_low=lo, ci_high=hi)
            for d, e, s, lo, hi in ((-2, -0.4, True, -0.7, -0.1), (-1, -0.1, False, -0.4, 0.2), (0, 0.3, False, -0.05,
                                                                                                    0.65),
                                    (1, 0.7, True, 0.2, 1.2))]
    tip = S.tipping(rows, 0.0)["tipping"]
    assert tip["positive"]["status"] == "bracketed" and (tip["positive"]["from"], tip["positive"]["to"]) == (0, 1)
    assert tip["positive"]["interpolated"] == pytest.approx(0 + (0 - (-0.05)) * 1 / (0.2 + 0.05))
    assert tip["negative"]["status"] == "bracketed" and tip["negative"]["to"] == -2
    assert S.tipping(rows, 0.5)["tipping"]["status"] == "no_reference"
    signs = {math.copysign(1.0, r["estimate"]) for r in rows}
    assert len(signs) == 2          # the record's sign_reversal flag rule (delta_sensitivity) on these rows
