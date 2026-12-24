"""v1.7.0 workstream cfa (group B): app (lavaan 0.7-4 through the SEM engine) vs the independent oracle references
tests/fixtures/v170/oracle (pure NumPy/SciPy, docs/v1.7.0/WS_ORACLE_NOTES.md).

Tolerances (docs/v1.7.0/PLAN.md, predeclared, never widened): algebra 1e-10; ML/MLR point estimates, SE (and the
Wald CI built from them) 1e-6 absolute; fit statistics 1e-6 relative; WLSMV vs the independent DWLS reference 1e-5.
Compared variants (WS_CFA_NOTES.md section 0, predeclared before the first comparison): ML SE = se_observed; MLR SE =
se_robust_huber_white_observed_bread; MLR scaled test = h1_structured_A1_observed; WLSMV = the 'outer' NACOV variant.
Recorded deviations (PLAN.md "Requested deviations": DEV-170-03 oracle correction, DEV-170-B02) are strict xfails: they
the numbers ever start to agree, and the mismatch size is written to the evidence file.

Every comparison stores its max abs diff in <basetemp>/cfa_maxdiff.json (evidence for the notes).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from statexplore.core.importers import import_file
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "v170"
ORA = FIX / "oracle"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
ITEMS = ("a1", "a2", "a3", "b1", "b2", "b3")
EST_TOL, FIT_REL, WLS_TOL, ALG_TOL = 1e-6, 1e-6, 1e-5, 1e-10
DIFFS: dict[str, float] = {}

pytestmark = pytest.mark.r


def _ora(name: str) -> dict:
    return json.loads((ORA / name).read_text(encoding="utf-8"))


def _ds(rel: str, ordinal: bool = False):
    ds = import_file(FIX / rel)
    if ordinal:
        from statexplore.core.variables import Measure

        for n in ITEMS:
            ds.set_variable_field(n, "measure", Measure.ORDINAL)
    return ds


@pytest.fixture(scope="module")
def fitter(tmp_path_factory):
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    w = RWorker()
    w.start()
    sess = RSession(w, tmp_path_factory.mktemp("cfa_oracle"))
    cache: dict = {}

    def fit(key, rel, text, ordinal=False, **opts):
        if key not in cache:
            res, _ = E.fit(sess, _ds(rel, ordinal), parse(text, SemOptions(**opts)))
            assert res.values["sem"]["state"] == "fitted", res.messages
            cache[key] = res
        return cache[key]

    yield fit
    w.stop()
    out = tmp_path_factory.getbasetemp() / "cfa_maxdiff.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    out.write_text(json.dumps({**old, **DIFFS}, indent=1, sort_keys=True), encoding="utf-8")


# ---- helpers --------------------------------------------------------------------------------------------------------

def _record(name: str, diffs: list[float]) -> float:
    m = max(diffs) if diffs else 0.0
    DIFFS[name] = max(DIFFS.get(name, 0.0), m)
    return m


def _key(text: str, lat: set[str]) -> tuple[str, str, str]:
    t = text.split()
    if t[1] == "~1":
        return (t[0], "~1", "")
    if t[1] == "~" and t[0] in lat and t[2] in lat:       # oracle second-order path F ~ G == lavaan G =~ F
        return (t[2], "=~", t[0])
    return (t[0], t[1], t[2])


def _gidx(g, groups) -> int:
    if g == "all":
        return 1
    if isinstance(g, int):
        return g
    return list(groups).index(g) + 1


def _find(params, key, group=1):
    lhs, op, rhs = key
    for p in params:
        if p["op"] == op and p["group"] == group and (
                (p["lhs"], p["rhs"]) == (lhs, rhs) or (op == "~~" and (p["rhs"], p["lhs"]) == (lhs, rhs))):
            return p
    raise AssertionError(f"parameter {key} (group {group}) not in the app result")


def _cmp_params(res, ora_params, groups, se_key, ci_key, name, tol=EST_TOL, model_text=CFA):
    c = res.values["sem"]
    lat = set(parse(model_text).latents())
    de, dse, dci = [], [], []
    n = 0
    for q in ora_params:
        for cell in q["cells"]:
            p = _find(c["parameters"], _key(cell["lavaan"], lat), _gidx(cell["group"], groups))
            de.append(abs(p["est"] - q["est"]))
            if se_key:
                dse.append(abs(p["se"] - q[se_key]))
            if ci_key:
                dci += [abs(p["ci_lower"] - q[ci_key][0]), abs(p["ci_upper"] - q[ci_key][1])]
            n += 1
    assert n >= len(ora_params)
    for lab, d in (("est", de), ("se", dse), ("ci", dci)):
        if d:
            m = _record(f"{name}.{lab}", d)
            assert m <= tol, (name, lab, m)


def _rel(a, b) -> float:
    if a is None or b is None:
        assert a is None and b is None, (a, b)
        return 0.0
    return abs(a - b) / abs(b) if b != 0 else abs(a - b)


def _cmp_fit(res, o, name, mapping):
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    diffs = []
    for app_k, ora_v in mapping.items():
        d = _rel(fm[app_k], ora_v)
        diffs.append(d)
        assert d <= FIT_REL or abs(fm[app_k] - ora_v) <= 1e-10, (name, app_k, fm[app_k], ora_v)
    _record(f"{name}.fit_rel", diffs)


def _std_key(e, obs, lat):
    m, cell = e["matrix"], e["cell"]
    i, j = (cell + [0])[:2]
    return {"LY": lambda: (lat[j], "=~", obs[i]), "BE": lambda: (lat[j], "=~", lat[i]),
            "PS": lambda: (lat[i], "~~", lat[j]), "TE": lambda: (obs[i], "~~", obs[j]),
            "NU": lambda: (obs[i], "~1", "")}[m]()


def _cmp_std(res, ora_std, groups, name, model_text=CFA):
    m = parse(model_text)
    obs, lat = m.observed(), m.latents()
    c = res.values["sem"]
    diffs = []
    for k, gs in enumerate(ora_std):
        g = k + 1                                         # oracle lists the groups in model order
        for e in gs["std_all"]:
            if e["matrix"] == "NU":
                continue                      # intercepts: lavaan std.all of an intercept is mean / sd (not in oracle)
            key = _std_key(e, obs, lat)
            p = _find(c["parameters"], key, g)
            if e["matrix"] == "TE" and key[0] != key[2]:
                # convention: the oracle standardizes a residual covariance by the model-implied TOTAL variances
                # (theta_ij / sqrt(sigma_ii sigma_jj)); lavaan's std.all is the residual correlation
                # (theta_ij / sqrt(theta_ii theta_jj)). Compared on the oracle's definition from the app's estimate
                # and implied matrix; lavaan's definition is checked against the app's own residual variances.
                imp = c["blocks"]["implied"][g - 1]["cov"]
                ix = {n: i for i, n in enumerate(imp["rnames"])}
                sii, sjj = imp["rows"][ix[key[0]]][ix[key[0]]], imp["rows"][ix[key[2]]][ix[key[2]]]
                diffs.append(abs(p["est"] / (sii * sjj) ** 0.5 - e["std_all"]))
                ti = _find(c["parameters"], (key[0], "~~", key[0]), g)["est"]
                tj = _find(c["parameters"], (key[2], "~~", key[2]), g)["est"]
                assert abs(p["std_all"] - p["est"] / (ti * tj) ** 0.5) <= ALG_TOL
                continue
            diffs.append(abs(p["std_all"] - e["std_all"]))
        r2 = {x["variable"]: x["r2"] for x in c["blocks"]["rsquare"] if x["group"] == g}
        for v, val in (gs.get("r2_observed") or {}).items():
            diffs.append(abs(r2[v] - val))
        for v, val in (gs.get("r2_latent") or {}).items():
            diffs.append(abs(r2[v] - val))
    mx = _record(f"{name}.std_all_r2", diffs)
    assert mx <= EST_TOL, mx


def _ml_fit_map(o, ll=True):
    m = {"chisq": o["chisq"], "df": o["df"], "pvalue": o["pvalue"], "baseline.chisq": o["baseline_chisq"],
         "baseline.df": o["baseline_df"], "cfi": o["cfi"], "tli": o["tli"], "rmsea": o["rmsea_N"],
         "rmsea.ci.lower": o["rmsea_N_ci90"]["lower"], "rmsea.ci.upper": o["rmsea_N_ci90"]["upper"]}
    if "npar" in o:
        m["npar"] = o["npar"]
    if ll:
        m.update({"logl": o["loglik"], "unrestricted.logl": o["loglik_saturated"]})
        if "aic_all_params" in o:
            m.update({"aic": o["aic_all_params"], "bic": o["bic_all_params"], "bic2": o["sabic_all_params"],
                      "srmr": o["srmr_bentler_with_means_weighted"], "rmsea.pvalue": o["rmsea_pclose_N"]})
        else:
            m.update({"aic": o["aic"], "bic": o["bic"], "bic2": o["sabic"]})
    return m


# ---- B01 ------------------------------------------------------------------------------------------------------------

B01_MODEL = ("A =~ 0.8*a1 + 0.7*a2 + 0.6*a3\nB =~ 0.85*b1 + 0.75*b2 + 0.65*b3\nA ~~ 1*A\nB ~~ 1*B\nA ~~ 0.4*B\n"
             + "".join(f"{v} ~~ {1 - l * l!r}*{v}\n" for v, l in
                       zip(ITEMS, (0.8, 0.7, 0.6, 0.85, 0.75, 0.65))))


def test_B01_implied_matrix_all_entries(fitter):
    """population_cov.csv: all 21 implied entries incl. a1,a2 = .56 and a1,b1 = .272 (algebra 1e-10), from the app's
    `implied` block of a model whose covariance parameters are all fixed at the README values (data only supply the
    saturated means)."""
    import csv

    res = fitter("b01", "inputs/continuous.csv", B01_MODEL)
    imp = res.values["sem"]["blocks"]["implied"][0]["cov"]
    with open(FIX / "inputs" / "population_cov.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    names = rows[0][1:]
    pop = {(r[0], names[j]): float(x) for r in rows[1:] for j, x in enumerate(r[1:])}
    idx = {n: i for i, n in enumerate(imp["rnames"])}
    o = _ora("b01_d01_population.json")
    diffs = []
    for e in o["entries_lower_triangle"]:
        a, b = e["row"], e["col"]
        from fractions import Fraction

        app = imp["rows"][idx[a]][idx[b]]
        diffs += [abs(app - pop[(a, b)]), abs(app - float(Fraction(e["hand_exact"])))]
    assert len(o["entries_lower_triangle"]) == 21
    assert _record("B01.implied_vs_csv_and_hand", diffs) <= ALG_TOL
    assert abs(imp["rows"][idx["a2"]][idx["a1"]] - 0.56) <= ALG_TOL
    assert abs(imp["rows"][idx["b1"]][idx["a1"]] - 0.272) <= ALG_TOL
    # negative control: a changed factor correlation moves exactly the cross-factor entries
    res2 = fitter("b01_neg", "inputs/continuous.csv", B01_MODEL.replace("A ~~ 0.4*B", "A ~~ 0.5*B"))
    imp2 = res2.values["sem"]["blocks"]["implied"][0]["cov"]
    assert abs(imp2["rows"][idx["b1"]][idx["a1"]] - 0.34) <= ALG_TOL           # .8 * .5 * .85
    assert abs(imp2["rows"][idx["a2"]][idx["a1"]] - 0.56) <= ALG_TOL


# ---- B02 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("variant,scaling", [("single_marker", "marker"), ("single_stdlv", "unit_variance")])
def test_B02_ml_estimates_se_ci_std_fit(fitter, variant, scaling):
    o = _ora("b02_continuous.json")[variant]
    res = fitter(f"b02_ml_{scaling}", "inputs/continuous.csv", CFA, scaling=scaling)
    _cmp_params(res, o["parameters"], o["groups"], "se_observed", "ci95_observed", f"B02.ML.{variant}")
    _cmp_std(res, o["standardized"], o["groups"], f"B02.ML.{variant}")
    _cmp_fit(res, o, f"B02.ML.{variant}", _ml_fit_map(o))
    assert res.values["sem"]["admissibility"]["interpretable"] is True


def test_B02_mlr_robust_se_and_standard_fit(fitter):
    o = _ora("b02_continuous.json")["single_marker"]
    res = fitter("b02_mlr", "inputs/continuous.csv", CFA, estimator="MLR")
    _cmp_params(res, o["parameters"], o["groups"], "se_robust_huber_white_observed_bread",
                "ci95_robust_observed_bread", "B02.MLR")
    _cmp_fit(res, o, "B02.MLR.standard", _ml_fit_map(o))
    lo = res.values["sem"]["lavaan_options"]
    assert lo["se"] == "robust.huber.white" and "yuan.bentler.mplus" in lo["test"]
    assert lo["information"] == ["observed", "observed"] and lo["meanstructure"] is True


@pytest.mark.xfail(strict=True, reason="DEV-170-03 (history): the predeclared oracle variant is not lavaan's "
                                       "yuan.bentler.mplus statistic (lavaan forces unstructured h1 for A1/B1 and uses "
                                       "the observed h0 Hessian); compared with the corrected variant instead")
def test_B02_mlr_scaled_test_vs_predeclared_variant(fitter):
    o = _ora("b02_continuous.json")["single_marker"]["mlr"]["scaling_variants"]["h1_structured_A1_observed"]
    res = fitter("b02_mlr", "inputs/continuous.csv", CFA, estimator="MLR")
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    d = {"scaling": abs(fm["chisq.scaling.factor"] - o["scaling_factor"]),
         "chisq_scaled": abs(fm["chisq.scaled"] - o["chisq_scaled"]), "cfi_scaled": abs(fm["cfi.scaled"] -
                                                                                        o["cfi_scaled"])}
    _record("B02.MLR.scaled_vs_predeclared(DEV-170-03)", list(d.values()))
    for k, v in d.items():
        assert v <= FIT_REL * max(1.0, abs(o.get(k, 1.0) or 1.0)), (k, v)


@pytest.mark.parametrize("variant,eq", [("mg_configural", ()), ("mg_metric", ("loadings",)),
                                        ("mg_scalar", ("loadings", "intercepts")),
                                        ("mg_strict", ("loadings", "intercepts", "residuals"))])
def test_B02_two_group_ml_fits(fitter, variant, eq):
    o = _ora("b02_continuous.json")[variant]
    res = fitter(f"b02_{variant}", "inputs/continuous.csv", CFA, group="group", group_equal=eq)
    _cmp_params(res, o["parameters"], o["groups"], "se_observed", "ci95_observed", f"B02.ML.{variant}")
    _cmp_fit(res, o, f"B02.ML.{variant}", _ml_fit_map(o))


# ---- B03 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("variant,opts", [
    ("single_listwise_ML", {}), ("single_fiml_ML", {"missing": "fiml"}),
    ("two_group_listwise_ML", {"group": "group"}), ("two_group_fiml_ML", {"group": "group", "missing": "fiml"})])
def test_B03_missing_listwise_1080_and_fiml_1200(fitter, variant, opts):
    o = _ora("b03_missing.json")
    v = o[variant]
    res = fitter(f"b03_{variant}", "inputs/missing.csv", CFA, **opts)
    c = res.values["sem"]
    n = 1200 if "fiml" in variant else 1080
    assert c["sample"]["analysis_n"] == res.n_used == v["N"] == n
    if opts.get("group"):
        per = o["counts"]["fiml_usable_per_group" if "fiml" in variant else "listwise_per_group"]
        assert c["sample"]["nobs"] == [per["A"], per["B"]]
    groups = ["A", "B"] if opts.get("group") else ["all"]
    _cmp_params(res, v["parameters"], groups, "se_observed", "ci95_observed", f"B03.{variant}")
    _cmp_std(res, v["standardized"], groups, f"B03.{variant}")
    _cmp_fit(res, v, f"B03.{variant}", _ml_fit_map(v))
    asm = c["assumptions"]
    assert ("MAR" in asm["missing_text"]) if "fiml" in variant else ("MCAR" in asm["missing_text"])
    if "listwise" in variant:
        assert any("120 rows with a missing value" in r for r in asm["excluded"])


def test_B03_mlr_fiml_robust_se(fitter):
    v = _ora("b03_missing.json")["single_fiml_ML"]
    res = fitter("b03_fiml_mlr", "inputs/missing.csv", CFA, missing="fiml", estimator="MLR")
    assert res.n_used == 1200
    _cmp_params(res, v["parameters"], ["all"], "se_robust_huber_white_observed_bread", None, "B03.MLR_fiml")
    # the scaled FIML test has no independent reference: labelled, not compared
    assert res.values["sem"]["fit_report"]["tests"][1]["variant"] == "scaled"


# ---- B04 ------------------------------------------------------------------------------------------------------------

def _wlsmv(fitter):
    return fitter("b04", "inputs/ordinal.csv", CFA, ordinal=True, estimator="WLSMV", ordered=ITEMS,
                  scaling="unit_variance")


def test_B04_ordinal_five_levels_thresholds_and_dwls_estimates(fitter):
    o = _ora("b04_ordinal.json")
    out = o["wlsmv_variants"]["outer"]                      # predeclared (WS_CFA_NOTES.md 0.1)
    res = _wlsmv(fitter)
    c = res.values["sem"]
    od = c["ordinal"]
    assert od["link"] == "probit" and od["parameterization"] == "delta" and od["thresholds_increasing"]
    assert "listwise" in od["missing"] and "pairwise" in od["missing"]
    th = {t["variable"]: t for t in out["thresholds"]}
    dth, dl = [], []
    for it in od["items"]:
        assert it["levels"] == ["1", "2", "3", "4", "5"] == [str(x) for x in o["levels_present"][it["variable"]]]
        assert it["n_thresholds"] == 4 and not it["binary"]
        est = [t["est"] for t in it["per_group"][0]["thresholds"]]
        assert [t["between"] for t in it["per_group"][0]["thresholds"]] == [["1", "2"], ["2", "3"], ["3", "4"],
                                                                           ["4", "5"]]
        dth += [abs(a - b) for a, b in zip(est, th[it["variable"]]["thresholds"])]
        dth += [abs(a - b) for a, b in zip(est, o["thresholds_pooled"][it["variable"]]["tau"])]
    assert _record("B04.thresholds_est", dth) <= WLS_TOL
    for q in out["parameters_stdlv"]:
        lab = q["label"]
        key = ("A" if lab[-2] == "a" else "B", "=~", lab[-2:]) if lab.startswith("lambda") else ("A", "~~", "B")
        p = _find(c["parameters"], key)
        dl.append(abs(p["est"] - q["est"]))
        if q.get("residual_variance_implied") is not None:
            r = _find(c["parameters"], (lab[-2:], "~~", lab[-2:]))
            dl.append(abs(r["est"] - q["residual_variance_implied"]))
    assert _record("B04.dwls_est_and_residual_variances", dl) <= WLS_TOL
    assert c["fit_report"]["likelihood"]["valid"] is False and c["fit_report"]["df"] == 8
    lo = c["lavaan_options"]
    assert lo["estimator"] == "DWLS" and lo["parameterization"] == "delta" and lo["se"] == "robust.sem"


def test_B04_scaled_shifted_correction_terms(fitter):
    """a (1/scaling factor) and the shift agree with the outer variant; they depend only on U Gamma."""
    out = _ora("b04_ordinal.json")["wlsmv_variants"]["outer"]
    res = _wlsmv(fitter)
    t = next(x for x in res.values["sem"]["blocks"]["fit_full"]["tests"] if x["test"] == "scaled.shifted")
    d = [abs(t["scaling_factor"] - out["scaled_shifted"]["scaling_factor_1_over_a"]),
         abs(t["shift"] - out["scaled_shifted"]["shift"]), abs(t["trace_UGamma"] - out["trace_UGamma"])]
    assert _record("B04.scaled_shifted_a_shift_trUG", d) <= WLS_TOL


def test_B04_wlsmv_se_and_test_statistics_vs_lavaan_convention_variant(fitter):
    """DEV-170-B02 resolved (review B P2-2): the app reports lavaan 0.7-4's WLSMV convention, made explicit
    (information.bread = "observed" pinned and recorded); compared with the oracle variant lavaan_wlsmv_observed_bread
    (N-1 objective, observed-Hessian bread, vcov / (N - G); case_b04_d03.wlsmv_lavaan) at the WLSMV tolerance."""
    o = _ora("b04_ordinal.json")["wlsmv_variants"]["lavaan_wlsmv_observed_bread"]
    res = _wlsmv(fitter)
    c = res.values["sem"]
    assert c["lavaan_options"]["information.bread"] == "observed" and 'information.bread = "observed"' in res.script
    fm = c["blocks"]["fit_full"]["measures"]
    # chi-squares: fit statistics, 1e-6 relative (PLAN); indices, SEs and CIs: WLSMV tolerance 1e-5 absolute
    rel = [_rel(fm["chisq"], o["chisq"]), _rel(fm["chisq.scaled"], o["scaled_shifted"]["chisq"]),
           _rel(fm["baseline.chisq"], o["baseline"]["chisq"]),
           _rel(fm["baseline.chisq.scaled"], o["baseline"]["scaled_shifted_chisq"])]
    assert _record("B04.chisq_vs_lavaan_wlsmv_observed_bread_rel", rel) <= FIT_REL, rel
    d = [abs(fm["cfi.scaled"] - o["cfi_scaled"]), abs(fm["tli.scaled"] - o["tli_scaled"]),
         abs(fm["rmsea.scaled"] - o["rmsea_scaled"]), abs(fm["tli"] - o["tli"])]
    for q in o["parameters_stdlv"]:
        lab = q["label"]
        key = ("A" if lab[-2] == "a" else "B", "=~", lab[-2:]) if lab.startswith("lambda") else ("A", "~~", "B")
        p = _find(c["parameters"], key)
        d += [abs(p["se"] - q["se_robust"]), abs(p["ci_lower"] - q["ci95"][0]), abs(p["ci_upper"] - q["ci95"][1])]
    for t in o["thresholds"]:
        app = sorted((p for p in c["parameters"] if p["op"] == "|" and p["lhs"] == t["variable"]),
                     key=lambda p: int(p["rhs"][1:]))
        d += [abs(p["se"] - s) for p, s in zip(app, t["se_robust"])]
    assert _record("B04.se_and_tests_vs_lavaan_wlsmv_observed_bread", d) <= WLS_TOL, max(d)


def test_B04_lavaan_nacov_equals_outer_variant(fitter, tmp_path):
    """Direct check of the WS_CFA_NOTES.md 0.1 reading: lavaan's NACOV (lavInspect 'gamma') and DWLS weights
    ('wls.v') equal the oracle's 'outer' variant (polychoric SE = sqrt(diag / N), weights), not 'hessian'."""
    import os
    import subprocess

    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    res = _wlsmv(fitter)
    out = tmp_path / "g.json"
    script = tmp_path / "g.R"
    script.write_text(res.script + "\nsx_G <- lavaan::lavInspect(sx_fit, 'gamma'); sx_W <- lavaan::lavInspect(sx_fit, "
                      "'wls.v')\nwriteLines(jsonlite::toJSON(list(g = diag(sx_G), w = diag(sx_W), n = "
                      f"lavaan::nobs(sx_fit)), digits = I(17)), {json.dumps(out.as_posix())})\n", encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True, text=True,
                          timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    g = json.loads(out.read_text(encoding="utf-8"))
    n = g["n"][0]
    ov = _ora("b04_ordinal.json")["wlsmv_variants"]
    se = [(x / n) ** 0.5 for x in g["g"][24:]]
    w = g["w"][24:]
    d_out = [abs(a - b) for a, b in zip(se, ov["outer"]["polychoric_se"])] + \
            [abs(a - b) for a, b in zip(w, ov["outer"]["dwls_weights_rho"])]
    d_hes = [abs(a - b) for a, b in zip(se, ov["hessian"]["polychoric_se"])]
    assert _record("B04.nacov_weights_vs_outer", d_out) <= WLS_TOL
    assert max(d_hes) > 1e-4                          # negative control: the other variant does not match


# ---- B06 ------------------------------------------------------------------------------------------------------------

def test_B06_heywood_flagged_and_matches_closed_form(fitter):
    o = _ora("b06_b08_models.json")["b06_heywood"]
    res = fitter("b06_hey", "inputs_oracle/b06_heywood.csv", "F =~ x1 + x2 + x3", scaling="unit_variance")
    c = res.values["sem"]
    ad = c["admissibility"]
    assert res.status.value == "warning" and ad["interpretable"] is False and ad["admissible"] is False
    neg = ad["negative_residual_variances"]
    assert [x["variable"] for x in neg] == ["x1"]
    d = _record("B06.heywood_theta_x1", [abs(neg[0]["est"] - o["theta_x1_ml"])])
    assert d <= EST_TOL
    assert any("Heywood" in e for e in ad["explanations"]) and res.messages[0].startswith("NOT INTERPRETABLE")
    assert c["fit_report"]["zero_df"] is True and c["fit_report"]["judgment"] is None
    assert "NOT INTERPRETABLE" in res.tables[1].name and res.tables[0].name == "Admissibility"
    _cmp_params(res, o["ml_fit_stdlv_unbounded"]["parameters"], ["all"], "se_observed", None, "B06.heywood",
                model_text="F =~ x1 + x2 + x3")


def test_B06_underidentified_flagged_before_interpretation(fitter):
    o = _ora("b06_b08_models.json")["b06_underidentified"]
    res = fitter("b06_und", "inputs_oracle/b06_underidentified.csv", "F =~ u1 + u2", scaling="unit_variance")
    ad = res.values["sem"]["admissibility"]
    assert ad["identified"] is False and ad["interpretable"] is False
    assert ad["df"] == o["df"] == -1
    assert res.values["sem"]["fit_report"]["judgment"] is None and "not identified" in \
        res.values["sem"]["fit_report"]["judgment_note"]
    assert res.messages[0].startswith("NOT INTERPRETABLE: The model is not identified")


def test_B06_nonpd_refused_without_ridge_or_dropping(fitter):
    from statexplore.analysis.session import RSession  # noqa: F401  (no R needed: refused in the preflight)

    o = _ora("b06_b08_models.json")["b06_nonpd"]
    res, _ = E.fit(None, _ds("inputs_oracle/b06_nonpd.csv"), parse("F =~ v1 + v2 + v3 + v4"))
    assert o["exact_linear_dependency_v4_eq_v1_plus_v2"] and res.status.value == "invalid"
    assert res.values["refusal"]["id"] == "sem.data.not_positive_definite"
    pre = res.values["sem"]["preflight"]
    assert pre["covariance"][0]["status"] == "not positive definite" and pre["analysis_n"] == 300


def test_B06_designed_nonconvergence_flagged(fitter):
    """Designed failure: iteration limit 2 (an explicit option, recorded in the model and the script). No oracle
    value exists (WS_ORACLE_NOTES: optimizer-dependent): the flag is checked, not numbers."""
    res = fitter("b06_nc", "inputs/continuous.csv", CFA, iter_max=2)
    c = res.values["sem"]
    assert "maxit = 2L" in res.script
    assert c["convergence"]["converged"] is False and c["admissibility"]["interpretable"] is False
    from statexplore.analysis.sem import cfa as CF

    assert res.status.value == "warning" and CF.NONCONV_TEXT in c["admissibility"]["explanations"]   # B's own text
    assert c["admissibility"]["reasons"] == c["admissibility"]["explanations"]
    assert c["fit_report"]["judgment"] is None and c["fit_report"]["judgment_note"].startswith("Not interpretable")


# ---- B08 ------------------------------------------------------------------------------------------------------------

SO = "F1 =~ p1 + p2 + p3\nF2 =~ q1 + q2 + q3\nF3 =~ r1 + r2 + r3\nG =~ F1 + F2 + F3"
CL = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3 + a3"
RC = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\na2 ~~ b2"


@pytest.mark.parametrize("case,key,rel,text", [
    ("b08_second_order", "second_order", "inputs_oracle/b08_second_order.csv", SO),
    ("b08_cross_loading", "with_cross_loading", "inputs_oracle/b08_cross_loading.csv", CL),
    ("b08_residual_cov", "with_residual_cov", "inputs_oracle/b08_residual_cov.csv", RC)])
def test_B08_additional_models(fitter, case, key, rel, text):
    o = _ora("b06_b08_models.json")[case][key]
    res = fitter(case, rel, text)
    _cmp_params(res, o["parameters"], ["all"], "se_observed", "ci95_observed", f"B08.{case}", model_text=text)
    _cmp_std(res, o["standardized"], ["all"], f"B08.{case}", model_text=text)
    _cmp_fit(res, o, f"B08.{case}", _ml_fit_map(o))
    spec = res.values["sem"]["specification"]
    if case == "b08_second_order":
        assert spec["form"] == "second-order (higher-order) CFA" and spec["higher_order"] == ["G"]
        eq = _ora("b06_b08_models.json")[case]["correlated_first_order_equivalent"]
        res2 = fitter("b08_so_corr", rel, "F1 =~ p1 + p2 + p3\nF2 =~ q1 + q2 + q3\nF3 =~ r1 + r2 + r3")
        fm2 = res2.values["sem"]["blocks"]["fit_full"]["measures"]
        assert _rel(fm2["chisq"], eq["chisq"]) <= FIT_REL and fm2["df"] == eq["df"] == 24
    elif case == "b08_cross_loading":
        assert spec["cross_loadings"] == [{"indicator": "a3", "factors": ["A", "B"]}]
    else:
        assert spec["residual_covariances"] == [{"lhs": "a2", "rhs": "b2"}]
    assert [s["marker"] for s in spec["scaling"]][:2] in (["p1", "q1"], ["a1", "b1"])


@pytest.mark.parametrize("case,without,lr", [("b08_cross_loading", "without_cross_loading", "lr_cross_loading"),
                                             ("b08_residual_cov", "without_residual_cov", "lr_residual_cov")])
def test_B08_without_the_extra_parameter(fitter, case, without, lr):
    o = _ora("b06_b08_models.json")[case]
    rel = f"inputs_oracle/{case}.csv"
    res = fitter(f"{case}_without", rel, CFA)
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    with_fm = fitter(case, rel, CL if "cross" in case else RC).values["sem"]["blocks"]["fit_full"]["measures"]
    d = [_rel(fm["chisq"], o[without]["chisq"]), _rel(fm["logl"], o[without]["loglik"]),
         _rel(fm["chisq"] - with_fm["chisq"], o[lr])]
    assert _record(f"B08.{case}.without_and_lr_rel", d) <= FIT_REL



MLR_MAP = {"scaling": ("chisq.scaling.factor", "scaling_factor"), "chisq_scaled": ("chisq.scaled", "chisq_scaled"),
           "pvalue_scaled": ("pvalue.scaled", "pvalue_scaled"),
           "baseline_scaling": ("baseline.chisq.scaling.factor", "baseline_scaling_factor"),
           "baseline_chisq_scaled": ("baseline.chisq.scaled", "baseline_chisq_scaled"),
           "cfi_scaled": ("cfi.scaled", "cfi_scaled"), "tli_scaled": ("tli.scaled", "tli_scaled"),
           "rmsea_scaled": ("rmsea.scaled", "rmsea_scaled_N")}


@pytest.mark.parametrize("variant,opts", [("single_marker", {}), ("mg_configural", {"group": "group"}),
                                          ("mg_metric", {"group": "group", "group_equal": ("loadings",)}),
                                          ("mg_scalar", {"group": "group", "group_equal": ("loadings", "intercepts")}),
                                          ("mg_strict", {"group": "group",
                                                         "group_equal": ("loadings", "intercepts", "residuals")})])
def test_B02_mlr_scaled_test_vs_corrected_oracle_variant(fitter, variant, opts):
    """DEV-170-03 (oracle correction): the oracle's `lavaan_yb_mplus` variant (semcore.yb_scaling_lavaan, derived from
    first principles with lavaan 0.7-4's information choices read from its source) at the predeclared fit tolerance."""
    o = _ora("b02_continuous.json")[variant]["mlr"]["scaling_variants"]["lavaan_yb_mplus"]
    res = fitter(f"b02_mlr_{variant}", "inputs/continuous.csv", CFA, estimator="MLR", **opts)
    fm = res.values["sem"]["blocks"]["fit_full"]["measures"]
    t = next(x for x in res.values["sem"]["blocks"]["fit_full"]["tests"] if x["test"] == "yuan.bentler.mplus")
    d = [_rel(fm[a], o[b]) for a, b in MLR_MAP.values()] + [_rel(t["trace_UGamma"], o["trace_UGamma"])]
    assert _record(f"B02.MLR.{variant}.scaled_vs_lavaan_yb_mplus_rel(DEV-170-03)", d) <= FIT_REL, d
