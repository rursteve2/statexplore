"""v1.7.0 workstream cfa (group B): CFA routes, refusals, specification / fit / admissibility reporting, modification
indices (exploratory, confirmation required), nested tests and the EFA -> CFA copy.

Tracker rows: A01 (EFA copy), B05 (ordinal FIML refusal, empty level, binary handling), B07 (nested tests), plus
route checks for B02/B04/B06/B08 reporting. Numerical oracle comparisons: test_v170_cfa_oracle.py (B07 numbers here).
Oracles: the frozen B07 references (LR difference); lavaan itself only where stated as "R-replay verified only"
(fresh `Rscript --vanilla` replay of the recorded script); hand-written expected refusal ids and texts.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import binding as B
from statexplore.analysis.sem import cfa as CF
from statexplore.analysis.sem import cfa_copy as CC
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import modindex as MI
from statexplore.analysis.sem import nested as N
from statexplore.analysis.sem import state as S
from statexplore.core.importers import import_file
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "v170"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
ITEMS = ("a1", "a2", "a3", "b1", "b2", "b3")


def _ds(rel="inputs/continuous.csv", ordinal=False):
    ds = import_file(FIX / rel)
    if ordinal:
        _ordinal(ds)
    return ds


def _ordinal(ds, items=ITEMS):
    from statexplore.core.variables import Measure

    for n in items:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    return ds


def _copy(tmp_path, rel, edit):
    """Copy-only mutation (the reference input is never changed)."""
    df = pd.read_csv(FIX / rel)
    df = edit(df)
    p = tmp_path / f"mut_{Path(rel).name}"
    df.to_csv(p, index=False)
    return import_file(p)


@pytest.fixture(scope="module")
def rs(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    w = RWorker()
    w.start()
    yield RSession(w, tmp_path_factory.mktemp("cfa_routes"))
    w.stop()


def _replay(res, tmp_path, expr: str):
    """Run the recorded script in a fresh Rscript --vanilla and return the JSON of `expr` (R-replay check)."""
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    out, script = tmp_path / "replay.json", tmp_path / "replay.R"
    script.write_text(res.script + f"\nwriteLines(jsonlite::toJSON({expr}, digits = I(17), na = 'null'), "
                      f"{json.dumps(out.as_posix())})\n", encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True, text=True,
                          timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(out.read_text(encoding="utf-8"))


# ---- refusals (no R) ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("opts,rid", [
    (dict(estimator="WLSMV", ordered=ITEMS, missing="fiml"), "sem.options.ordinal_fiml"),
    (dict(estimator="ML", ordered=ITEMS), "sem.options.ordered_requires_wlsmv"),
    (dict(estimator="WLSMV"), "sem.options.unsupported"),                      # WLSMV needs ordered indicators
    (dict(estimator="ML", parameterization="theta"), "sem.cfa.bad_parameterization"),
    (dict(estimator="WLSMV", ordered=ITEMS, parameterization="logit"), "sem.cfa.bad_parameterization"),
    (dict(cluster="group"), "sem.options.design_not_supported"),
    (dict(weights="id"), "sem.options.design_not_supported"),
    (dict(imputation="pooled"), "sem.options.design_not_supported"),
    (dict(iter_max=0), "sem.options.unsupported"),
])
def test_B05_option_refusals_never_fit(opts, rid):
    with pytest.raises(SemRefused) as e:
        parse(CFA, SemOptions(**opts))
    assert e.value.rid == rid


def test_B05_ordinal_fiml_refused_through_the_engine():
    m = parse(CFA)
    bad = m.with_options(estimator="WLSMV", ordered=ITEMS, missing="fiml")
    res, _ = E.fit(None, _ds("inputs/ordinal.csv", ordinal=True), bad)
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.options.ordinal_fiml"
    assert "WLSMV with complete cases" in res.values["refusal"]["alternative"]
    assert res.values["sem"]["state"] == "refused" and res.script == ""


def test_B05_mixed_ordered_and_continuous_refused():
    ds = _ds("inputs/ordinal.csv", ordinal=True)
    m = parse(CFA, SemOptions(estimator="WLSMV", ordered=("a1", "a2", "a3"), treat_continuous=("b1", "b2", "b3")))
    res, _ = E.fit(None, ds, m)
    assert res.values["refusal"]["id"] == "sem.cfa.mixed_indicators"
    assert "b1" in res.values["refusal"]["detail"]


def test_B05_empty_declared_level_blocks_and_is_never_merged(tmp_path):
    def drop5(df):
        df.loc[df["a2"] == 5, "a2"] = 4
        return df

    ds = _ordinal(_copy(tmp_path, "inputs/ordinal.csv", drop5))
    for n in ITEMS:
        ds.var(n).value_labels = {float(k): str(k) for k in range(1, 6)}      # declared 5-point scale
    res, _ = E.fit(None, ds, parse(CFA, SemOptions(estimator="WLSMV", ordered=ITEMS)))
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.data.empty_category"
    assert res.values["sem"]["preflight"]["empty_categories"] == [{"variable": "a2", "group": "", "category": "5"}]
    # negative control: the unmodified file has all five levels of every item -> not blocked
    assert not E.prepare(_ds("inputs/ordinal.csv", ordinal=True),
                         parse(CFA, SemOptions(estimator="WLSMV", ordered=ITEMS)))[2].blocked


def test_B05_binary_indicator_undeclared_is_refused(tmp_path):
    from statexplore.core.variables import Measure

    ds = _copy(tmp_path, "inputs/ordinal.csv", lambda df: df.assign(a1=(df["a1"] > 3).astype(int) + 1))
    ds.set_variable_field("a1", "measure", Measure.BINARY)
    _ordinal(ds, ITEMS[1:])
    with pytest.raises(SemRefused) as e:
        E.prepare(ds, parse(CFA, SemOptions(estimator="ML", treat_continuous=ITEMS[1:])))
    assert e.value.rid == "sem.model.ordinal_undeclared" and "binary" in e.value.detail


# ---- B05 / B04 routes with R ----------------------------------------------------------------------------------------

@pytest.mark.r
def test_B05_binary_indicator_handled_distinctly_without_recoding(rs, tmp_path):
    from statexplore.core.variables import Measure

    ds = _copy(tmp_path, "inputs/ordinal.csv", lambda df: df.assign(a1=(df["a1"] > 3).astype(int) + 1))
    ds.set_variable_field("a1", "measure", Measure.BINARY)
    _ordinal(ds, ITEMS[1:])
    res, _ = E.fit(rs, ds, parse(CFA, SemOptions(estimator="WLSMV", ordered=ITEMS)))
    c = res.values["sem"]
    assert res.status.value == "ok", res.messages
    od = c["ordinal"]
    a1 = next(x for x in od["items"] if x["variable"] == "a1")
    assert a1["binary"] and a1["levels"] == ["1", "2"] and a1["n_thresholds"] == 1
    assert [t["between"] for t in a1["per_group"][0]["thresholds"]] == [["1", "2"]]
    assert od["binary"] == ["a1"] and "tetrachoric" in od["binary_text"] and "never recoded" in od["binary_text"]
    assert 'levels = c(1, 2)' in res.script or 'levels = c("1", "2")' in res.script
    assert [t.name for t in res.tables if t.name.startswith("Thresholds")]


@pytest.mark.r
def test_B04_theta_parameterization_route_and_equivalence(rs, tmp_path):
    ds = _ds("inputs/ordinal.csv", ordinal=True)
    rd, _ = E.fit(rs, ds, parse(CFA, SemOptions(estimator="WLSMV", ordered=ITEMS)))
    rt, _ = E.fit(rs, ds, parse(CFA, SemOptions(estimator="WLSMV", ordered=ITEMS, parameterization="theta")))
    cd, ct = rd.values["sem"], rt.values["sem"]
    assert ct["lavaan_options"]["parameterization"] == "theta" and ct["ordinal"]["parameterization"] == "theta"
    assert 'parameterization = "theta"' in rt.script and 'parameterization = "delta"' in rd.script
    fd, ft = cd["blocks"]["fit_full"]["measures"], ct["blocks"]["fit_full"]["measures"]
    assert abs(fd["chisq"] - ft["chisq"]) <= 1e-6 * fd["chisq"] and fd["df"] == ft["df"]   # equivalent models
    # theta: residual variances of the latent responses are fixed to 1
    assert all(p["est"] == 1 and p["free"] == 0 for p in ct["parameters"] if p["op"] == "~~" and p["lhs"] == p["rhs"]
               and p["lhs"] in ITEMS)
    # R-replay: the recorded WLSMV script reproduces the scaled-shifted statistic exactly in a fresh R
    rep = _replay(rd, tmp_path, "as.list(lavaan::fitMeasures(sx_fit, c('chisq.scaled', 'cfi.robust', "
                                "'rmsea.robust')))")
    assert rep["chisq.scaled"][0] == fd["chisq.scaled"] and rep["cfi.robust"][0] == fd["cfi.robust"]


# ---- reporting -------------------------------------------------------------------------------------------------------

@pytest.mark.r
def test_B02_reporting_variants_likelihood_and_specification(rs, tmp_path):
    ds = _ds()
    r_ml, _ = E.fit(rs, ds, parse(CFA))
    r_mlr, _ = E.fit(rs, ds, parse(CFA, SemOptions(estimator="MLR", scaling="unit_variance")))
    f_ml, f_mlr = r_ml.values["sem"]["fit_report"], r_mlr.values["sem"]["fit_report"]
    assert [t["variant"] for t in f_ml["tests"]] == ["standard"] and set(f_ml["indices"]) == {"standard"}
    assert [t["variant"] for t in f_mlr["tests"]] == ["standard", "scaled"]
    assert set(f_mlr["indices"]) == {"standard", "scaled", "robust"}
    assert "Yuan-Bentler" in f_mlr["tests"][1]["label"] and f_mlr["tests"][1]["scaling_factor"] > 0
    assert "R-replay verified only" in f_mlr["index_variants"]["robust"]
    assert any("scaled / robust" in u["quantity"] for u in f_ml["unavailable"])
    assert f_ml["likelihood"]["valid"] and f_ml["likelihood"]["aic"] is not None
    assert f_ml["judgment"] == "descriptive" and "no universal cutoffs" in f_ml["judgment_note"]
    s_ml, s_mlr = r_ml.values["sem"]["specification"], r_mlr.values["sem"]["specification"]
    assert s_ml["form"] == "correlated-factor CFA"
    assert [x["marker"] for x in s_ml["scaling"]] == ["a1", "b1"]
    assert all("unit variance" in x["rule"] for x in s_mlr["scaling"])
    assert "meanstructure = TRUE" in s_ml["means"]["rule"]
    # standardized solution with SE / CI, residuals, R2 blocks present and named back to model names
    blk = r_ml.values["sem"]["blocks"]
    std = {(x["lhs"], x["op"], x["rhs"]): x for x in blk["std_solution"]["std.all"]}
    assert std[("A", "=~", "a2")]["se"] > 0 and std[("A", "=~", "a2")]["ci_lower"] < std[("A", "=~", "a2")]["est"]
    assert set(blk["residuals"]["cor"][0]["rnames"]) == set(ITEMS) and blk["residuals"]["type"] == "cor.bentler"
    assert blk["residuals"]["z"][0] is not None
    assert {x["variable"] for x in blk["rsquare"]} == set(ITEMS)
    assert r_ml.values["sem"]["assumptions"]["distribution"].startswith("multivariate normal")
    # MLR robust indices: R-replay verified only (exact fresh-session replay)
    rep = _replay(r_mlr, tmp_path, "as.list(lavaan::fitMeasures(sx_fit, c('cfi.robust', 'rmsea.robust', "
                                   "'chisq.scaled')))")
    fm = r_mlr.values["sem"]["blocks"]["fit_full"]["measures"]
    assert rep["cfi.robust"][0] == fm["cfi.robust"] and rep["chisq.scaled"][0] == fm["chisq.scaled"]


@pytest.mark.r
def test_B02_one_factor_fixed_free_and_equality_constraints(rs):
    ds = _ds()
    res, _ = E.fit(rs, ds, parse("G =~ a1 + l*a2 + l*a3 + NA*b1 + b2\nG ~~ 1*G\nb2 ~~ 0.5*b2"))
    c = res.values["sem"]
    sp = c["specification"]
    assert sp["form"] == "one-factor CFA"
    assert sp["equality_labels"] == [{"label": "l", "parameters": ["G =~ a2", "G =~ a3"], "occurrences": 2}]
    assert {"parameter": "G ~~ G", "value": [1.0]} in sp["fixed_parameters"]
    assert "G =~ b1" in sp["explicitly_freed"]
    ps = {(p["lhs"], p["op"], p["rhs"]): p for p in c["parameters"]}
    assert abs(ps[("G", "=~", "a2")]["est"] - ps[("G", "=~", "a3")]["est"]) <= 1e-12   # equality constraint
    assert ps[("b2", "~~", "b2")]["est"] == 0.5 and ps[("b2", "~~", "b2")]["free"] == 0
    assert ps[("G", "=~", "b1")]["free"] > 0 and c["admissibility"]["checks"][2]["ok"]
    assert res.status.value == "ok", res.messages            # the modindices equality warning is disclosed, not raised
    assert "equality constraints" in c["blocks"]["modindices"]["equality_note"]
    xl = next(t for t in res.tables if t.name.startswith("Cross-loading prompts"))     # group D's table (review B P4)
    assert "equality constraints" in xl.notes


@pytest.mark.r
def test_B06_factor_correlation_out_of_range_flagged(rs, tmp_path):
    """Designed: A ~~ B fixed beyond 1 in a std.lv model -> |r| >= 1 flagged, not interpretable."""
    res, _ = E.fit(rs, _ds(), parse(CFA + "A ~~ 1.2*B", SemOptions(scaling="unit_variance")))
    ad = res.values["sem"]["admissibility"]
    assert ad["interpretable"] is False and ad["factor_correlations_out_of_range"][0]["r"] == pytest.approx(1.2)
    assert any("factor correlation" in e for e in ad["explanations"])
    fr = res.values["sem"]["fit_report"]                                       # review B P3-1: df > 0, still none
    assert fr["df"] > 0 and fr["judgment"] is None and fr["judgment_note"].startswith("Not interpretable")
    assert "descriptive" not in next(t for t in res.tables if t.name.startswith("Fit statistics")).notes


# ---- modification indices --------------------------------------------------------------------------------------------

@pytest.mark.r
def test_MI_exploratory_only_and_apply_requires_confirmation(rs):
    ds = _ds("inputs_oracle/b08_residual_cov.csv")
    slot = S.SemSlot(parse(CFA))
    res, _ = E.fit(rs, ds, slot.model)
    assert slot.record_fit(res, ds)
    mi = res.values["sem"]["blocks"]["modindices"]
    assert mi["exploratory"] is True and "Nothing is applied automatically" in mi["note"]
    top = mi["rows"][0]
    assert (top["lhs"], top["op"], top["rhs"]) in (("a2", "~~", "b2"), ("b2", "~~", "a2"))   # the designed omission
    assert top["mi"] > 30 and top["epc"] is not None
    assert any(t.name.startswith("Modification indices (exploratory") for t in res.tables)
    h0 = slot.model.model_hash()
    for bad in (False, None, "yes", 1):
        with pytest.raises(SemRefused) as e:
            MI.apply_modification(slot, res, ds, top, confirmed=bad)
        assert e.value.rid == "sem.cfa.modification_unconfirmed"
    assert slot.model.model_hash() == h0                                       # nothing changed
    with pytest.raises(SemRefused) as e:
        MI.apply_modification(slot, res, ds, dict(top, rhs="zz"), confirmed=True)
    assert e.value.rid == "sem.cfa.modification_stale"
    new = MI.apply_modification(slot, res, ds, top, confirmed=True)
    assert new.model_hash() != h0 and slot.undo_stack[-1].model_hash() == h0  # new version; old one kept for undo
    assert new.meta["modifications"][0]["parameter"] in ("a2 ~~ b2", "b2 ~~ a2")
    assert "exploratory" in new.meta["modifications"][0]["note"]
    assert slot.status(ds).state == "stale" and not slot.result_status(res, ds).current
    with pytest.raises(SemRefused) as e:                                       # the old result cannot apply again
        MI.apply_modification(slot, res, ds, top, confirmed=True)
    assert e.value.rid == "sem.cfa.modification_stale"


# ---- B07 nested tests -------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def mg(rs):
    ds = _ds()
    out = {}
    for est in ("ML", "MLR"):
        for name, eq in (("configural", ()), ("metric", ("loadings",)), ("scalar", ("loadings", "intercepts")),
                         ("strict", ("loadings", "intercepts", "residuals"))):
            out[(est, name)] = E.fit(rs, ds, parse(CFA, SemOptions(estimator=est, group="group",
                                                                   group_equal=eq)))[0]
    return ds, out


B07 = json.loads((FIX / "oracle" / "b07_nested.json").read_text(encoding="utf-8"))["comparisons"]
PAIRS = [("metric_vs_configural", "metric", "configural"), ("scalar_vs_metric", "scalar", "metric"),
         ("strict_vs_scalar", "strict", "scalar")]


@pytest.mark.r
@pytest.mark.parametrize("key,r0,r1", PAIRS)
def test_B07_ml_lr_difference_vs_oracle(rs, mg, key, r0, r1):
    ds, fits = mg
    res, _ = N.compare(rs, ds, fits[("ML", r0)], fits[("ML", r1)])
    p = res.values[N.KIND]
    o = B07[key]
    assert p["state"] == "computed" and p["method"] == "standard" and p["nesting"]["verified"], res.messages
    lv = p["lavaan"]
    d = [abs(lv["diff"] - o["lr_chisq"]) / o["lr_chisq"], abs(lv["pvalue"] - o["lr_pvalue"])]
    d += [abs(p["recomputed"]["lr_chisq"] - o["lr_chisq"]) / o["lr_chisq"]]
    print(f"MAXDIFF B07.ML.{key} {max(d):.3g}")
    assert lv["df_diff"] == o["df"] and max(d) <= 1e-6, d
    assert "Satorra" not in res.tables[0].rows[0][0]


@pytest.mark.r
@pytest.mark.parametrize("key,r0,r1", PAIRS)
def test_B07_mlr_scaled_difference_is_sb2001_never_a_robust_subtraction(rs, mg, key, r0, r1):
    ds, fits = mg
    res, _ = N.compare(rs, ds, fits[("MLR", r0)], fits[("MLR", r1)])
    p = res.values[N.KIND]
    assert p["state"] == "computed" and p["method"] == "satorra.bentler.2001", res.messages
    lv, rc = p["lavaan"], p["recomputed"]
    # lavaan's lavTestLRT and the Python SB2001 recomputation from the stored statistics agree (R-replay consistency)
    assert abs(lv["diff"] - rc["scaled_chisq"]) <= 1e-8 * max(1, rc["scaled_chisq"])
    assert lv["df_diff"] == B07[key]["df"]
    f0 = fits[("MLR", r0)].values["sem"]["blocks"]["fit_full"]["measures"]
    f1 = fits[("MLR", r1)].values["sem"]["blocks"]["fit_full"]["measures"]
    naive = f0["chisq.scaled"] - f1["chisq.scaled"]                           # negative control: never used
    assert abs(lv["diff"] - naive) > 1e-6
    assert p["never"].startswith("robust (scaled) chi-squares are never subtracted")


@pytest.mark.r
@pytest.mark.parametrize("key,r0,r1", PAIRS)
def test_B07_mlr_sb2001_vs_corrected_oracle_variant(rs, mg, key, r0, r1):
    """DEV-170-03: SB2001 with the oracle's lavaan_yb_mplus scaling factors, predeclared fit tolerance 1e-6 rel."""
    ds, fits = mg
    res, _ = N.compare(rs, ds, fits[("MLR", r0)], fits[("MLR", r1)])
    o = B07[key]["sb2001"]["lavaan_yb_mplus"]
    p = res.values[N.KIND]
    d = [abs(p["lavaan"]["diff"] - o["T_scaled_diff"]) / o["T_scaled_diff"], abs(p["lavaan"]["pvalue"] - o["pvalue"]),
         abs(p["recomputed"]["cd"] - o["cd"]) / abs(o["cd"])]
    print(f"MAXDIFF B07.MLR.{key} {max(d):.3g}")
    assert max(d) <= 1e-6, d


@pytest.mark.r
@pytest.mark.xfail(strict=True, reason="DEV-170-03 (history): the predeclared oracle variant is not lavaan's "
                                       "statistic")
@pytest.mark.parametrize("key,r0,r1", PAIRS)
def test_B07_mlr_sb2001_vs_predeclared_oracle_variant(rs, mg, key, r0, r1):
    ds, fits = mg
    res, _ = N.compare(rs, ds, fits[("MLR", r0)], fits[("MLR", r1)])
    o = B07[key]["sb2001"]["h1_structured_A1_observed"]
    assert abs(res.values[N.KIND]["lavaan"]["diff"] - o["T_scaled_diff"]) <= 1e-6 * o["T_scaled_diff"]


@pytest.mark.r
def test_B07_wlsmv_difftest_route(rs):
    ds = _ds("inputs/ordinal.csv", ordinal=True)
    o = SemOptions(estimator="WLSMV", ordered=ITEMS)
    r1, _ = E.fit(rs, ds, parse(CFA, o))
    r0, _ = E.fit(rs, ds, parse("A =~ a1 + la*a2 + la*a3\nB =~ b1 + lb*b2 + lb*b3", o))
    res, _ = N.compare(rs, ds, r0, r1)
    p = res.values[N.KIND]
    assert p["state"] == "computed" and p["method"] == "satorra.2000", res.messages
    assert p["lavaan"]["df_diff"] == 2 and 0 <= p["lavaan"]["pvalue"] <= 1
    assert p["reference"].startswith("R-replay verified only") and p["recomputed"] is None
    assert "DIFFTEST" in res.tables[0].rows[0][0]


@pytest.mark.r
def test_B07_incompatible_samples_and_non_nested_models_blocked(rs, mg, tmp_path):
    ds, fits = mg
    dm = _ds("inputs/missing.csv")
    lw, _ = E.fit(rs, dm, parse(CFA, SemOptions(group="group", group_equal=("loadings",))))
    fi, _ = E.fit(rs, dm, parse(CFA, SemOptions(group="group", missing="fiml")))
    # different data (missing.csv listwise 1080 vs continuous.csv 1200)
    res, _ = N.compare(rs, ds, lw, fits[("ML", "configural")])
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.nested.incompatible"
    assert "different data" in res.values["refusal"]["detail"] and "different analysed cases" in \
        res.values["refusal"]["detail"]
    # same data, listwise (1080) vs FIML (1200)
    res, _ = N.compare(rs, dm, lw, fi)
    assert res.values["refusal"]["id"] == "sem.nested.incompatible" and "missing-data" in \
        res.values["refusal"]["detail"]
    # different estimator
    res, _ = N.compare(rs, ds, fits[("ML", "metric")], fits[("MLR", "configural")])
    assert "different estimator" in res.values["refusal"]["detail"]
    # wrong direction (df difference not positive)
    res, _ = N.compare(rs, ds, fits[("ML", "configural")], fits[("ML", "metric")])
    assert res.values["refusal"]["id"] == "sem.nested.not_nested"
    # not nested although df0 > df1: restricted frees B =~ a3, which the unrestricted model does not have
    dr = _ds("inputs_oracle/b08_residual_cov.csv")
    u, _ = E.fit(rs, dr, parse(CFA + "a2 ~~ b2"))
    r, _ = E.fit(rs, dr, parse("A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3 + a3\nA ~~ 0*B"))
    assert r.values["sem"]["fit"]["df"] > u.values["sem"]["fit"]["df"]
    res, _ = N.compare(rs, dr, r, u)
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.nested.not_nested", res.messages
    assert res.values[N.KIND]["nesting"]["net"]["nested"] is False and res.tables == []
    assert "lavaan" not in res.values[N.KIND]                                  # no statistic is shown


@pytest.mark.r
def test_B07_grouping_difference_is_named(rs, mg):
    ds, fits = mg
    single, _ = E.fit(rs, ds, parse(CFA, SemOptions(estimator="ML")))
    res, _ = N.compare(rs, ds, single, fits[("ML", "configural")])
    det = res.values["refusal"]["detail"]
    assert "split into groups differently" in det and "different grouping variable" in det
    assert "not the same rows" not in det


@pytest.mark.r
def test_B07_non_positive_sb2001_scaling_is_refused(rs, mg, monkeypatch):
    """Review B P3-2: a non-positive cd is never shown as a statistic (injected: real data rarely produce it)."""
    ds, fits = mg
    real = N.recompute
    monkeypatch.setattr(N, "recompute", lambda c0, c1: dict(real(c0, c1), cd=-0.2, cd_negative=True))
    res, _ = N.compare(rs, ds, fits[("MLR", "metric")], fits[("MLR", "configural")])
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.nested.negative_scaling"
    assert res.tables == [] and "lavaan" not in res.values[N.KIND]


@pytest.mark.r
def test_B07_inadmissible_model_not_compared(rs):
    ds = _ds()
    bad, _ = E.fit(rs, ds, parse(CFA + "A ~~ 1.2*B", SemOptions(scaling="unit_variance")))
    ok, _ = E.fit(rs, ds, parse(CFA, SemOptions(scaling="unit_variance")))
    res, _ = N.compare(rs, ds, bad, ok)
    assert res.values["refusal"]["id"] == "sem.nested.not_interpretable"


# ---- A01 EFA -> CFA ---------------------------------------------------------------------------------------------------

def _efa(rs, ds, items=ITEMS):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res = run_analysis(rs, ds, BY_KEY["fa_efa"], {"items": list(items)}, {"n_factors": 2, "rotation": "oblimin"})[0]
    assert res.status.value in ("ok", "warning"), res.messages
    return res


@pytest.mark.r
def test_A01_efa_copy_is_explicit_recorded_and_warns_on_same_cases(rs):
    ds = _ds()
    before = B.data_identity(ds)
    efa = _efa(rs, ds)
    pat = CC.efa_pattern(efa)
    assert pat["items"] == list(ITEMS) and pat["m"] == 2 and "SUGGESTION ONLY" in pat["suggestion_note"]
    assert sorted(map(sorted, pat["suggested"].values())) == [["a1", "a2", "a3"], ["b1", "b2", "b3"]]
    # never silently dropped: an item neither assigned nor excluded is refused
    with pytest.raises(SemRefused) as e:
        CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "a3"], "B": ["b1", "b2"]})
    assert e.value.rid == "sem.cfa.efa_copy_incomplete" and e.value.detail == "b3"
    with pytest.raises(SemRefused) as e:
        CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "zz"]})
    assert e.value.rid == "sem.cfa.efa_copy_invalid"
    m = CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3"]})
    assert m.model_hash() == parse(CFA).model_hash()                          # explicit mapping, nothing else added
    src = m.meta["efa_source"]
    assert src["result_id"] == efa.id and src["items"] == list(ITEMS) and src["excluded"] == []
    assert src["efa_data_identity"]["content_id"] == before["content_id"]
    assert src["cfa_data_identity_at_copy"] == before and len(src["case_rows"]) == 1200
    assert "reconstructed" in src["case_rows_basis"] and len(src["pattern"]) == 6
    assert B.data_identity(ds) == before                                       # no input changes
    res, _ = E.fit(rs, ds, m)
    ex = res.values["sem"]["exploration"]
    assert ex["overlap_n"] == 1200 and "same cases were used for exploration and confirmation" in ex["warning"]
    assert any("exploration and confirmation" in x for x in res.messages)
    # explicit exclusion and an explicit cross-loading are recorded
    m2 = CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "a3"]}, excluded=("b3",))
    assert m2.meta["efa_source"]["excluded"] == ["b3"] and m2.meta["efa_source"]["cross_loadings"] == ["a3"]
    assert "b3" not in m2.observed()


@pytest.mark.r
def test_A01_disjoint_exploration_and_confirmation_cases_no_warning(rs):
    """Negative control: EFA on rows id <= 600, CFA on rows id > 600 of the same file -> overlap 0, no warning."""
    from statexplore.core.derive import FilterSpec

    ds = _ds()
    ds.add_filter(FilterSpec("id", "<=", 600))
    efa = _efa(rs, ds)
    m = CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3"]})
    assert len(m.meta["efa_source"]["case_rows"]) == 600
    ds.remove_filter(0)
    ds.add_filter(FilterSpec("id", ">", 600))
    res, _ = E.fit(rs, ds, m)
    ex = res.values["sem"]["exploration"]
    assert ex["overlap_n"] == 0 and "warning" not in ex and res.n_used == 600
    assert not any("exploration and confirmation" in x for x in res.messages)


@pytest.mark.r
def test_A01_overlap_still_warned_after_a_value_edit(rs):
    """Review B P4: cases are matched by their row in the imported data, so editing a value after the EFA (new
    content identity) does not hide the exploration / confirmation overlap."""
    ds = _ds()
    efa = _efa(rs, ds)
    m = CC.copy_efa_to_cfa(efa, ds, {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3"]})
    before = B.data_identity(ds)["content_id"]
    raw = ds.raw.copy()
    raw.loc[raw.index[0], "a1"] = float(raw.loc[raw.index[0], "a1"]) + 0.5
    ds.raw = raw
    assert B.data_identity(ds)["content_id"] != before
    res, _ = E.fit(rs, ds, m)
    ex = res.values["sem"]["exploration"]
    assert ex["same_data_content"] is False and ex["overlap_n"] == 1200 and "warning" in ex
    assert "matched by their row" in ex["note"]


def test_A01_non_efa_result_refused():
    class R:
        kind, values, inputs, id = "fa_pca", {}, {}, "x"

    with pytest.raises(SemRefused) as e:
        CC.efa_pattern(R())
    assert e.value.rid == "sem.cfa.efa_source_invalid"


def test_registrations_are_single_and_delimited():
    assert {"fit_full", "admissibility", "rsquare", "residuals", "implied", "std_solution", "modindices"} <= \
        set(E.OUTPUT_BLOCKS)
    assert E.POST_FIT.count(CF.enrich) == 1
    assert E.TABLE_BUILDERS[0] is CF._adm_table and E.TABLE_BUILDERS.count(MI._mi_table) == 1
