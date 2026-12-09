"""Beta.2 statistical coverage, directive section 6: C55 / C-06 (survey-page Rao-Scott test) and G19 / C-06 (finite
population correction), plus correction B2-STAT-D04 (FPC / categorical-coded numeric design columns).

The app's values come from analysis.survey.run (the Survey page calls exactly this: gui/pages/survey.py). Oracles:
  - the ARCHIVED Permanent Fixtures references on the pinned SX010_Survey.csv (cc0507437e..., PF v0.16.0):
    PF019 expected.csv (mean / fpc.mean) and PF032_041 accepted_comparisons.csv (PF036 rao_scott_2x2, weighted_rank,
    lonely_psu_fail_remove), each with its own archived atol / rtol;
  - own Python implementations (Taylor-linearised stratified PSU variance with FPC; survey::svychisq's second-order
    Rao-Scott F re-derived in numpy) -- independent of the survey package;
  - a FRESH R process with the survey package (native reference for configurations without an archived value).
Tolerance: the archived PF019 / PF036 per-key atol / rtol (PF019 2e-9 / 2e-6; PF036 1e-8 / 2e-6), applied to the
same estimand class for the derived configurations (survey Taylor estimates), never loosened.
"""
from __future__ import annotations

import csv
import math

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from b2_stat_util import check, control, load, rjson, rpath, runtime, sha256, table
from statexplore.analysis import survey as S
from w103_util import pf_keys, pinned

pytestmark = pytest.mark.r

SX010 = "PF019_031/SX010_Survey.csv"
SX010_SHA = "cc0507437e9319dfbae51005b73f2a9e7ee91228b52b4d377f22583f0d17321b"
PF19_SRC = "PF019 expected.csv per-key atol 2e-9 / rtol 2e-6 (Permanent Fixtures v0.16.0)"
PF36_SRC = "PF036 accepted_comparisons.csv per-key atol 1e-8 / rtol 2e-6 (Permanent Fixtures v0.16.0)"
DES = dict(weight="weight", psu="psu", strata="stratum")


def _sx010() -> pd.DataFrame:
    import hashlib
    import pathlib

    p = pathlib.Path(__file__).parent / "fixtures" / "a3" / SX010
    assert hashlib.sha256(p.read_bytes()).hexdigest() == SX010_SHA, "SX010 bytes changed"
    return pd.read_csv(p)


def _pf036() -> dict[str, tuple[float, float, float]]:
    out = {}
    with open(pinned("PF032_041/accepted_comparisons.csv"), newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["campaign"] == "PF036":
                out[f"{r['case']}:{r['key']}"] = (float(r["expected"]), float(r["atol"]), float(r["rtol"]))
    return out


def _ds(tmp_path, d, name="s.csv", continuous=("y", "x"), nominal=("event", "domain")):
    ds, path = load(tmp_path, d, name)
    for v in continuous:
        if v in d and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    for v in nominal:
        if v in d and ds.var(v).measure.value != "nominal":
            ds.set_variable_field(v, "measure", "nominal")
    return ds, path


def _run(session, ds, kind, variables, outcome=None, **design):
    res, _ = S.run(session, ds, S.SurveyDesign(**design), kind, list(variables), outcome)
    return res


# ------------------------------------------------------------------------------------- independent Python oracles

def _taylor_var(U: np.ndarray, d: pd.DataFrame, fpc: np.ndarray | None = None) -> np.ndarray:
    """Stratified with-replacement PSU variance of totals of the influence values U (rows x k), first-stage FPC
    factor (1 - n_h / N_h) when population counts are given (fractions f_h used directly)."""
    U = np.atleast_2d(U.T).T
    V = np.zeros((U.shape[1], U.shape[1]))
    for h, part in d.groupby("stratum"):
        T = pd.DataFrame(U[part.index]).groupby(part["psu"].to_numpy()).sum().to_numpy()
        n = T.shape[0]
        f = 0.0
        if fpc is not None:
            v = float(fpc[part.index][0])
            f = n / v if v > 1 else v
        D = T - T.mean(axis=0)
        V += (1 - f) * n / (n - 1) * D.T @ D
    return V


def _wmean_se(d, y, fpc=None):
    w = d.weight.to_numpy()
    mu = np.sum(w * d[y]) / w.sum()
    U = (w * (d[y] - mu) / w.sum()).to_numpy()
    return mu, math.sqrt(_taylor_var(U, d, fpc)[0, 0])


def _rao_scott_F(d: pd.DataFrame, r: str, c: str) -> dict[str, float]:
    """survey::svychisq(statistic = 'F') re-derived: cell proportions p (interaction order, rows fastest), their Taylor
    covariance V, C = residual of the interaction contrasts on the main-effects design, Delta = (C' D^-1 C / N)^-1
    C' D^-1 V D^-1 C, F = X2 / tr(Delta), d0 = tr(Delta)^2 / tr(Delta^2), df = (d0, d0 * nu)."""
    rl, cl = sorted(d[r].unique()), sorted(d[c].unique())
    nr, nc = len(rl), len(cl)
    w = d.weight.to_numpy()
    Z = np.column_stack([((d[r] == a) & (d[c] == b)).to_numpy(float) for b in cl for a in rl])
    p = w @ Z / w.sum()
    V = _taylor_var((Z - p) * w[:, None] / w.sum(), d)
    rows = np.repeat(np.arange(nc), nr) * 0 + np.tile(np.arange(nr), nc)
    cols = np.repeat(np.arange(nc), nr)
    X1 = np.column_stack([np.ones(nr * nc)] + [(rows == i).astype(float) for i in range(1, nr)]
                         + [(cols == j).astype(float) for j in range(1, nc)])
    X12 = np.column_stack([((rows == i) & (cols == j)).astype(float) for j in range(1, nc) for i in range(1, nr)])
    C = X12 - X1 @ np.linalg.lstsq(X1, X12, rcond=None)[0]
    N = len(d)
    iD = np.diag(np.where(p == 0, 0.0, 1 / np.where(p == 0, 1, p)))
    Delta = np.linalg.solve(C.T @ (iD / N) @ C, C.T @ iD @ V @ iD @ C)
    P = p.reshape(nc, nr).T
    E = np.outer(P.sum(1), P.sum(0))
    X2 = N * np.sum((P - E) ** 2 / E)
    tr = np.trace(Delta)
    d0 = tr ** 2 / np.trace(Delta @ Delta)
    nu = d.groupby("stratum").psu.nunique().sum() - d.stratum.nunique()
    F = X2 / tr
    return {"F": F, "df1": d0, "df2": d0 * nu, "p": st.f.sf(F, d0, d0 * nu)}


def _cuts(d: pd.DataFrame) -> pd.DataFrame:
    """Synthetic 3-category variables derived from the pinned SX010 values (fixed cut points)."""
    return d.assign(xcat=pd.cut(d.x, [-np.inf, -0.4, 0.5, np.inf], labels=["xl", "xm", "xh"]).astype(str),
                    ycat=pd.cut(d.y, [-np.inf, 5.0, 6.5, np.inf], labels=["yl", "ym", "yh"]).astype(str))


# ============================================================================================== C55 Rao-Scott

def test_c55_rao_scott_2x2_matches_archived_pf036(r_session, tmp_path, request):
    ref = _pf036()
    ds, path = _ds(tmp_path, _sx010())
    res = _run(r_session, ds, "crosstab", ["event", "domain"], **DES)
    t = table(res, "Design-adjusted test of independence").iloc[0]
    common = dict(fixture="PF019_031/SX010_Survey.csv (PF v0.16.0)", fixture_sha256=sha256(path),
                  options="crosstab event x domain; weights, PSU, strata, nest, lonely fail", rt=runtime(res),
                  node=request.node.nodeid, tol_source=PF36_SRC,
                  oracle="archived PF036 rao_scott_2x2 (independent R formula, PF032_041 R results)")
    for i, col in enumerate(("F", "df1", "df2", "p"), 1):
        v, atol, rtol = ref[f"rao_scott_2x2:F_df_p.{i}"]
        check("C55", f"Rao-Scott {col}", t[col], v, atol=atol, rtol=rtol, **common)
    o = _rao_scott_F(_sx010(), "event", "domain")
    for col in ("F", "df1", "df2", "p"):
        v, atol, rtol = ref[f"rao_scott_2x2:F_df_p.{('F', 'df1', 'df2', 'p').index(col) + 1}"]
        check("C55", f"Rao-Scott {col} (own numpy)", t[col], o[col], atol=atol, rtol=rtol,
              **dict(common, oracle="own numpy Rao-Scott second-order (svychisq 'F' definition)"))


@pytest.mark.parametrize("config", ["3x3", "3x3_domain_missing", "sparse_zero_cell"])
def test_c55_rao_scott_rxc_vs_own_numpy_and_native_survey(r_session, tmp_path, request, config):
    d = _cuts(_sx010())
    if config == "3x3_domain_missing":
        d.loc[d.id % 7 == 0, "xcat"] = np.nan
    if config == "sparse_zero_cell":     # empty cell (xh, yl) and a cell with one row
        d = d[~((d.xcat == "xh") & (d.ycat == "yl"))].reset_index(drop=True)
    ds, path = _ds(tmp_path, d, nominal=("xcat", "ycat"))
    res = _run(r_session, ds, "crosstab", ["xcat", "ycat"], **DES)
    assert res.status.value in ("ok", "warning"), res.messages
    t = table(res, "Design-adjusted test of independence").iloc[0]
    common = dict(fixture=f"SX010 (pinned) + derived xcat / ycat cut points, {config}", fixture_sha256=sha256(path),
                  options="crosstab xcat x ycat; weights, PSU, strata, nest, lonely fail", rt=runtime(res),
                  node=request.node.nodeid, tol_source=PF36_SRC + " (same estimand class)")
    csvp = rpath(path)
    o = rjson("library(survey)\n"
              f"d <- read.csv('{csvp}', na.strings = c('', 'NA'))\n"
              "des <- svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, data = d)\n"
              "sub <- subset(des, !is.na(xcat) & !is.na(ycat))\n"
              "z <- svychisq(~xcat + ycat, sub, statistic = 'F')\n"
              "out <- list(F = unname(z$statistic), df1 = unname(z$parameter[1]), df2 = unname(z$parameter[2]),\n"
              "  p = z$p.value, ver = paste(R.version.string, 'survey', packageVersion('survey')))", tmp_path, "rs.R")
    for col in ("F", "df1", "df2", "p"):
        check("C55", f"Rao-Scott {col} (native)", t[col], o[col], atol=1e-8, rtol=2e-6,
              oracle=f"fresh R survey::svychisq(statistic = 'F') on subset() of the full design [{o['ver']}]", **common)
    if config != "3x3_domain_missing":   # own derivation: full-sample design (no domain)
        own = _rao_scott_F(d, "xcat", "ycat")
        for col in ("F", "df1", "df2", "p"):
            check("C55", f"Rao-Scott {col} (own numpy)", t[col], own[col], atol=1e-8, rtol=2e-6,
                  oracle="own numpy Rao-Scott second-order (svychisq 'F' definition, independent of survey)", **common)
    raw = table(res, "Raw (unweighted) counts")
    if config == "sparse_zero_cell":
        control("C55", "sparse: zero cell kept in the raw table, test still design-based", int(raw.loc["xh", "yl"]) == 0,
                expected="raw count (xh, yl) = 0", observed=str(raw.loc["xh"].tolist()), oracle="input",
                kind="adverse", **{k: v for k, v in common.items() if k != "tol_source"})


def test_c55_rank_and_lonely_psu_vs_archived_pf036(r_session, tmp_path, request):
    ref = _pf036()
    d = _sx010()
    ds, path = _ds(tmp_path, d)
    res = _run(r_session, ds, "rank", ["y", "event"], outcome="y", **DES)
    rk = res.values["rank_test"]
    common = dict(fixture="PF019_031/SX010_Survey.csv", fixture_sha256=sha256(path), rt=runtime(res),
                  node=request.node.nodeid, tol_source=PF36_SRC, oracle="archived PF036 weighted_rank")
    for i, k in enumerate(("estimate", "t", "df", "p"), 1):
        v, atol, rtol = ref[f"weighted_rank:difference_t_df_p.{i}"]
        check("C-06", f"design-based rank {k}", rk[k], v, atol=atol, rtol=rtol, options="rank y by event (Wilcoxon)",
              **common)
    first = d.loc[d.stratum == 1, "psu"].min()
    d1 = d[(d.stratum != 1) | (d.psu == first)].reset_index(drop=True)
    ds1, p1 = _ds(tmp_path, d1, "lonely.csv")
    common.update(fixture="SX010 with stratum 1 reduced to one PSU (PF036 lonely_psu_fail_remove)",
                  fixture_sha256=sha256(p1), oracle="archived PF036 lonely_psu_fail_remove")
    with pytest.raises(S.SurveyInputError, match="single PSU") as e:
        _run(r_session, ds1, "mean", ["y"], **DES)
    control("C-06", "lonely PSU, policy fail: refused", True, expected="SurveyInputError 'single PSU'",
            observed=str(e.value), options="mean y; lonely fail", kind="adverse",
            **{k: v for k, v in common.items() if k != "tol_source"})
    res = _run(r_session, ds1, "mean", ["y"], lonely_psu="remove", **DES)
    m = table(res, "Weighted means").iloc[0]
    for i, k in enumerate(("mean", "se"), 1):
        v, atol, rtol = ref[f"lonely_psu_fail_remove:remove_mean_se.{i}"]
        check("C-06", f"lonely PSU remove {k}", m[k], v, atol=atol, rtol=rtol, options="mean y; lonely remove",
              **dict(common, rt=runtime(res)))


def test_c06_design_misdeclaration_detectable_vs_valid_but_mistaken(r_session, tmp_path, request):
    """Detectable inconsistencies are refused (or stopped by survey with its reason); a VALID but substantively wrong
    declaration (PSU omitted) is computed exactly as declared -- it cannot be detected from the data."""
    d = _sx010()
    common = dict(fixture="PF019_031/SX010_Survey.csv (+ adverse edits)", node=request.node.nodeid,
                  oracle="survey.check_design / survey::svydesign refusal")
    bad = d.assign(weight=np.where(d.id == 3, -1.0, d.weight))
    ds, p = _ds(tmp_path, bad, "neg.csv")
    with pytest.raises(S.SurveyInputError, match="negative") as e:
        _run(r_session, ds, "mean", ["y"], **DES)
    control("C-06", "negative weight refused", True, expected="negative", observed=str(e.value), options="mean y",
            fixture_sha256=sha256(p), rt="check_design (no R)", kind="adverse", **common)
    txt = d.assign(wt=np.where(d.id % 2 == 0, "a", "b"))
    ds, p = _ds(tmp_path, txt, "txtw.csv")
    with pytest.raises(S.SurveyInputError, match="not numeric") as e:
        _run(r_session, ds, "mean", ["y"], weight="wt", psu="psu", strata="stratum")
    control("C-06", "text weight refused", True, expected="not numeric", observed=str(e.value), options="mean y",
            fixture_sha256=sha256(p), rt="check_design (no R)", kind="adverse", **common)
    # PSU codes repeated across strata declared as NOT nested: survey refuses (stated reason, no estimate)
    rep = d.assign(psu=d.psu % 10)
    ds, p = _ds(tmp_path, rep, "nest.csv")
    res = _run(r_session, ds, "mean", ["y"], nest=False, **DES)
    control("C-06", "PSU ids repeated across strata with nest = FALSE: stopped with survey's reason",
            res.status.value == "failed" and "not nested" in " ".join(res.messages) and not table_names(res),
            expected="failed, 'Clusters not nested in strata', no tables", observed=f"{res.status.value}: "
            f"{' '.join(res.messages)[:120]}", options="mean y; nest = FALSE", fixture_sha256=sha256(p),
            rt=runtime(res), kind="adverse", **common)
    res2 = _run(r_session, ds, "mean", ["y"], nest=True, **DES)       # same file, correctly declared nested
    ok = _wmean_se(rep, "y")
    check("C-06", "same file with nest = TRUE: correct SE", table(res2, "Weighted means").iloc[0]["se"], ok[1],
          atol=2e-9, rtol=2e-6, tol_source=PF19_SRC + " (same estimand class)",
          oracle="own Taylor variance (strata x PSU)", options="mean y; nest = TRUE", fixture_sha256=sha256(p),
          rt=runtime(res2), node=request.node.nodeid, fixture=common["fixture"])
    # valid but mistaken: PSU omitted -> computed as declared (rows independent within strata), smaller SE
    ds, p = _ds(tmp_path, d, "nopsu.csv")
    res3 = _run(r_session, ds, "mean", ["y"], weight="weight", strata="stratum")
    se_decl = math.sqrt(_taylor_var((d.weight * (d.y - _wmean_se(d, "y")[0]) / d.weight.sum()).to_numpy(),
                                    d.assign(psu=d.id))[0, 0])
    got = table(res3, "Weighted means").iloc[0]["se"]
    check("C-06", "PSU omitted: SE of the DECLARED design (undetectable mistake)", got, se_decl, atol=2e-9, rtol=2e-6,
          tol_source=PF19_SRC + " (same estimand class)", oracle="own Taylor variance, every row its own PSU",
          options="mean y; weight + strata only", fixture_sha256=sha256(p), rt=runtime(res3),
          node=request.node.nodeid, fixture=common["fixture"], kind="adverse",
          note=f"correct-design SE {_wmean_se(d, 'y')[1]:.6g} differs; the design explanation warns that standard errors "
               "will be too small without a PSU")
    control("C-06", "explanation states the consequence", any("too small" in x for x in res3.values["design"]),
            expected="'standard errors will be too small'", observed=str(res3.values["design"][1])[:120],
            options="weight + strata only", fixture_sha256=sha256(p), rt=runtime(res3), kind="adverse", **common)


def table_names(res) -> list[str]:
    return [t.name for t in res.tables]


# ============================================================================================== G19 FPC

@pytest.mark.parametrize("coding", ["count_continuous", "count_nominal", "fraction_continuous"])
def test_g19_fpc_mean_matches_archived_pf019(r_session, tmp_path, request, coding):
    """PF019 fpc.mean.1 / .2: constant first-stage FPC of 20 PSUs per stratum (4 sampled). B2-STAT-D04: beta.1 failed
    every FPC design whose column imported as categorical ('missing value where TRUE/FALSE needed')."""
    keys = pf_keys("PF019_031/expected.csv", "PF019")
    d = _sx010().assign(Npsu=0.2 if coding.startswith("fraction") else 20)
    ds, path = _ds(tmp_path, d, continuous=("y", "x") + (("Npsu",) if coding.endswith("continuous") else ()),
                   nominal=("event", "domain") + (("Npsu",) if coding.endswith("nominal") else ()))
    res = _run(r_session, ds, "mean", ["y"], fpc="Npsu", **DES)
    common = dict(fixture=f"SX010 + Npsu ({coding})", fixture_sha256=sha256(path),
                  options=f"mean y; weights, PSU, strata, FPC = Npsu ({coding}); nest; lonely fail", rt=runtime(res),
                  node=request.node.nodeid)
    req = "B2-STAT-D04" if coding == "count_nominal" else "G19"
    control(req, "FPC design runs", res.status.value == "ok", expected="ok", observed=f"{res.status.value} "
            f"{res.messages}", oracle="PF019 executes this design", kind="adverse" if req != "G19" else "positive",
            **common)
    m = table(res, "Weighted means").iloc[0]
    for col, key in (("mean", "fpc.mean.1"), ("se", "fpc.mean.2")):
        v, atol, rtol = keys[key]
        check(req, f"{key} ({col})", m[col], v, atol=atol, rtol=rtol, tol_source=PF19_SRC,
              oracle="archived PF019 survey::svydesign(fpc = ~Npsu) svymean", **common)
    own = _wmean_se(d, "y", d.Npsu.to_numpy())
    check(req, "FPC SE (own numpy)", m["se"], own[1], atol=2e-9, rtol=2e-6, tol_source=PF19_SRC,
          oracle="own Taylor variance x (1 - n_h / N_h)", **common)
    z = st.norm.ppf(0.975)
    check(req, "CI low = mean - z se", m["ci_low"], m["mean"] - z * m["se"], atol=2e-9, rtol=2e-6,
          tol_source=PF19_SRC, oracle="normal-quantile interval (declared)", **common)
    info = table(res, "Survey design").iloc[0]
    v, _, _ = keys["design.df"]
    check(req, "design df", info["design_df"], v, tol_source="PF019 design.df exact", oracle="archived PF019", **common)


def test_g19_no_fpc_control_and_fpc_domain_proportion_lonely_vs_native(r_session, tmp_path, request):
    keys = pf_keys("PF019_031/expected.csv", "PF019")
    d = _sx010().assign(Npsu=20.0)
    d.loc[d.id % 9 == 0, "y"] = np.nan                     # domain: rows missing y (subset of the full design)
    ds, path = _ds(tmp_path, d, continuous=("y", "x", "Npsu"))
    common = dict(fixture="SX010 + Npsu = 20, y missing where id % 9 == 0", fixture_sha256=sha256(path),
                  node=request.node.nodeid)
    full, fp = _ds(tmp_path, _sx010(), "full.csv")
    r0 = _run(r_session, full, "mean", ["y"], **DES)
    for col, key in (("mean", "mean.1"), ("se", "mean.2")):
        v, atol, rtol = keys[key]
        check("G19", f"no-FPC control {key}", table(r0, "Weighted means").iloc[0][col], v, atol=atol, rtol=rtol,
              tol_source=PF19_SRC, oracle="archived PF019 svymean without FPC", fixture="PF019_031/SX010_Survey.csv",
              fixture_sha256=sha256(fp), options="mean y; no FPC", rt=runtime(r0), node=request.node.nodeid)
    rm = _run(r_session, ds, "mean", ["y"], fpc="Npsu", **DES)
    rp = _run(r_session, ds, "proportion", ["event"], fpc="Npsu", **DES)
    d1 = d[(d.stratum != 1) | (d.psu.isin(sorted(d.loc[d.stratum == 1, "psu"].unique())[:1]))]
    ds1, p1 = _ds(tmp_path, d1.reset_index(drop=True), "lonely_fpc.csv", continuous=("y", "x", "Npsu"))
    rl = _run(r_session, ds1, "mean", ["y"], fpc="Npsu", lonely_psu="adjust", **DES)
    o = rjson("library(survey)\n"
              f"d <- read.csv('{rpath(path)}'); d1 <- read.csv('{rpath(p1)}')\n"
              "des <- svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, fpc = ~Npsu, nest = TRUE, data = d)\n"
              "m <- svymean(~y, subset(des, !is.na(y)))\n"
              "pr <- svymean(~factor(event), subset(des, !is.na(event)))\n"
              "options(survey.lonely.psu = 'adjust')\n"
              "des1 <- svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, fpc = ~Npsu, nest = TRUE, data = d1)\n"
              "ml <- svymean(~y, subset(des1, !is.na(y)))\n"
              "out <- list(m = unname(coef(m)), mse = as.numeric(SE(m)), p = unname(coef(pr)), pse = as.numeric(SE(pr)),\n"
              "  df = degf(subset(des, !is.na(y))), ml = unname(coef(ml)), mlse = as.numeric(SE(ml)),\n"
              "  ver = paste(R.version.string, 'survey', packageVersion('survey')))", tmp_path, "fpc.R")
    ro = f"fresh R survey::svydesign(fpc = ~Npsu) on subset() of the full design [{o['ver']}]"
    src = PF19_SRC + " (same estimand class)"
    m = table(rm, "Weighted means").iloc[0]
    check("G19", "FPC domain mean", m["mean"], o["m"], atol=2e-9, rtol=2e-6, tol_source=src, oracle=ro,
          options="mean y (domain); FPC count", rt=runtime(rm), **common)
    check("G19", "FPC domain SE", m["se"], o["mse"], atol=2e-9, rtol=2e-6, tol_source=src, oracle=ro,
          options="mean y (domain); FPC count", rt=runtime(rm), **common)
    check("G19", "FPC domain design df", table(rm, "Survey design").iloc[0]["design_df"], o["df"], tol_source="exact",
          oracle=ro, options="mean y (domain)", rt=runtime(rm), **common)
    pt = next(t for t in rp.tables if t.name.startswith("Weighted proportions"))
    prop = pd.DataFrame(pt.rows, columns=pt.columns)
    for i in range(2):
        check("G19", f"FPC proportion {i}", prop.loc[i, "proportion"], o["p"][i], atol=2e-9, rtol=2e-6,
              tol_source=src, oracle=ro, options="proportion event; FPC", rt=runtime(rp), **common)
        check("G19", f"FPC proportion SE {i}", prop.loc[i, "se"], o["pse"][i], atol=2e-9, rtol=2e-6, tol_source=src,
              oracle=ro, options="proportion event; FPC", rt=runtime(rp), **common)
    ml = table(rl, "Weighted means").iloc[0]
    for col, k in (("mean", "ml"), ("se", "mlse")):
        check("G19", f"FPC + lonely PSU adjust {col}", ml[col], o[k], atol=2e-9, rtol=2e-6, tol_source=src,
              oracle=ro, options="mean y; FPC; stratum 1 single PSU, policy adjust", rt=runtime(rl),
              **dict(common, fixture="SX010 lonely-PSU edit + Npsu", fixture_sha256=sha256(p1)))


def test_g19_invalid_or_inconsistent_fpc_refused(r_session, tmp_path, request):
    d = _sx010()
    cases = {
        "varies_within_stratum": (d.assign(N=np.where(d.psu % 2 == 0, 20.0, 30.0)), "varies within stratum"),
        "mixed_fraction_and_count": (d.assign(N=np.where(d.stratum == 1, 0.2, 20.0)), "mixes sampling fractions"),
        "zero": (d.assign(N=np.where(d.stratum == 1, 0.0, 20.0)), "<= 0"),
        "text": (d.assign(N="twenty"), "not numeric"),
    }
    for name, (frame, msg) in cases.items():
        ds, p = _ds(tmp_path, frame, f"{name}.csv", continuous=("y", "x") + (("N",) if name != "text" else ()))
        with pytest.raises(S.SurveyInputError, match=msg) as e:
            _run(r_session, ds, "mean", ["y"], fpc="N", **DES)
        control("B2-STAT-D04" if name == "varies_within_stratum" else "G19", f"FPC {name} refused before R",
                e.value.capability == "survey.design.fpc_invalid", expected=f"SurveyInputError ~ {msg!r} "
                "[survey.design.fpc_invalid]", observed=f"{e.value} [{e.value.capability}]", oracle="check_design",
                fixture=f"SX010 + N ({name})", fixture_sha256=sha256(p), options="mean y; FPC = N",
                rt="check_design (no R)", node=request.node.nodeid, kind="adverse")
    ds, p = _ds(tmp_path, d.assign(N=3.0), "small.csv", continuous=("y", "x", "N"))
    res = _run(r_session, ds, "mean", ["y"], fpc="N", **DES)
    control("G19", "FPC smaller than the sampled PSUs: stopped with survey's reason", res.status.value == "failed"
            and ">100% sampling" in " ".join(res.messages) and not res.tables,
            expected="failed, 'FPC implies >100% sampling', no tables", observed=f"{res.status.value} {res.messages}",
            oracle="survey::svydesign", fixture="SX010 + N = 3 (< 4 sampled PSUs)", fixture_sha256=sha256(p),
            options="mean y; FPC = 3", rt=runtime(res), node=request.node.nodeid, kind="adverse")


def test_b2_stat_d04_categorical_coded_numeric_weight_vs_native(r_session, tmp_path, request):
    """B2-STAT-D04: a numeric weight with few distinct values imports as nominal and reached R as a factor."""
    d = _sx010().assign(w3=lambda f: np.where(f.id % 3 == 0, 1.0, 2.5))
    ds, path = _ds(tmp_path, d)
    assert ds.var("w3").is_categorical
    res = _run(r_session, ds, "mean", ["y"], weight="w3", psu="psu", strata="stratum")
    m = table(res, "Weighted means").iloc[0] if res.status.value == "ok" else {"mean": None, "se": None}
    own = _wmean_se(d.assign(weight=d.w3), "y")
    common = dict(fixture="SX010 + w3 (two weight values; imports nominal)", fixture_sha256=sha256(path),
                  options="mean y; weight w3 (categorical measure), PSU, strata", rt=runtime(res),
                  node=request.node.nodeid, kind="adverse")
    check("B2-STAT-D04", "mean with categorical-coded weight", m["mean"], own[0], atol=2e-9, rtol=2e-6,
          tol_source=PF19_SRC + " (same estimand class)", oracle="own weighted mean", **common)
    check("B2-STAT-D04", "SE with categorical-coded weight", m["se"], own[1], atol=2e-9, rtol=2e-6,
          tol_source=PF19_SRC + " (same estimand class)", oracle="own Taylor variance", **common)
