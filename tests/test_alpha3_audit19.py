"""ALPHA3-AUD19 corrections (docs/w1/W1_08_09_REPORT.md, "AUD19 corrections"). Each AUD19-01..04 test failed on
c7d2574 and passes now; the AUD19-05 tests kill the auditor's surviving mutants (Y09, Y10, W02-W04, W06, W08, W09,
W14, W16, W18, W28, W30; W11 targeted code that is now removed as redundant).

Oracles: a FRESH Rscript (R's own format(signif(v, 4)); a refit with CENTRED time, whose design is well conditioned,
for the bands); exact rational arithmetic (fractions) for "within half a unit of the 4th significant digit"; tampers
whose effect is known by construction.
"""
from __future__ import annotations

import copy
import math
import os
import subprocess
from decimal import Context, Decimal
from fractions import Fraction
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.core.schema import Status  # noqa: E402


def _load(tmp_path, df, name, cont=()):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in cont:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _frame(seed=1, n=40, T=4, binary=False, times=None, glev=("ctl", "trt"), hlev=("a", "b"), x=None):
    rng = np.random.default_rng(seed)
    ids = np.repeat(np.arange(1, n + 1), T)
    tt = np.tile(np.arange(T), n).astype(float)
    g = np.repeat(rng.choice(list(glev), n), T)
    h = rng.choice(list(hlev), n * T)
    xv = rng.normal(2, 1, n * T).round(3) if x is None else np.asarray(x, dtype=float)
    site = np.repeat(rng.integers(1, 7, n), T)
    eta = 0.1 + 0.3 * tt + 0.6 * (g == glev[1]) + 0.2 * (xv - xv.mean()) + 0.3 * (h == hlev[1]) \
        + np.repeat(rng.normal(0, 1, n), T)
    y = ((rng.uniform(size=n * T) < 1 / (1 + np.exp(-(eta - 1.5)))).astype(float) if binary
         else (eta + rng.normal(0, 1, n * T)).round(4))
    t = tt if times is None else np.array(times, dtype=object)[tt.astype(int)]
    return pd.DataFrame({"id": ids, "t": t, "g": g, "h": h, "x": xv, "site": site, "y": y})


def _fit(r_session, tmp_path, name, df, kind="lme4", time_type="continuous", predictors=("g", "x"), text_time=False,
         ok=True, **kw):
    from statexplore.analysis import mixed

    binary = kind == "glmer" or kw.pop("binary", False)
    cont = ["x"] + ([] if binary else ["y"]) + ([] if text_time else ["t"])
    ds = _load(tmp_path, df, name, cont=cont)
    spec = mixed.MixedSpec("y", "id", "t", predictors=list(predictors), time_type=time_type,
                           family="binomial" if binary else "gaussian", event=1.0 if binary else None,
                           **{"interactions": "none", **kw})
    if kind == "gee":
        spec = mixed.normalize_gee(mixed.MixedSpec(**{**spec.to_dict(), "estimator": "gee"}))
    res, _ = mixed.run(r_session, ds, spec)
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert res.values["plot_data"]["status"] == "ok", res.values["plot_data"]
    if ok:
        assert std.verify(res) == [], std.verify(res)
    return res


def _flagged(res, edit):
    bad = copy.deepcopy(res)
    edit(bad.values["plot_data"])
    return std.verify(bad)


def _claimed(res):
    return [d for d in std.verify_report(res)[1] if not d.startswith("NOT")]


def _rscript(work: Path, code: str) -> None:
    from statexplore.rbridge.locate import find_rscript

    (work / "o.R").write_text(code, encoding="utf-8")
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    run = subprocess.run([str(find_rscript()), "--vanilla", "o.R"], cwd=work, capture_output=True, text=True,
                         timeout=600, env=dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib)))
    assert run.returncode == 0, run.stderr[-2000:]


# ---- AUD19-01 (P2): the held-at number is R's 4-significant-digit rounding of the design value --------------------------
def _held_x(res):
    pd_ = res.values["plot_data"]
    xi = pd_["held_names"].index("x")
    j = pd_["traj"]["X_names"].index("x")
    return pd_["held"][xi], pd_["traj"]["X"][0][j], xi


@pytest.mark.parametrize("target", [3.0785, 3.1235])            # R rounds the first down, the second up
def test_aud19_01_tie_mean_is_not_a_failure(r_session, tmp_path, target):
    x = _frame().x.to_numpy().copy()
    x[0] += round(target * len(x) - x.sum(), 3)                 # mean(x) at a 5th-digit tie
    res = _fit(r_session, tmp_path, f"tie{target}.csv", _frame(x=x))
    shown, v, xi = _held_x(res)
    assert shown != f"{v:.4g}", (shown, v)                      # the case really is one where R and Python differ
    assert any("held-at values" in d for d in _claimed(res))
    step = 10 ** (math.floor(math.log10(abs(v))) - 3)          # one unit in the last shown digit is still caught
    assert _flagged(res, lambda p: p["held"].__setitem__(xi, f"{float(shown) + 2 * step:.4g}"))
    assert _flagged(res, lambda p: p["held"].__setitem__(xi, f"{float(shown) - 2 * step:.4g}"))


@pytest.mark.parametrize("total", [4812, 4836])                 # mean 30.075 (R 30.08) / 30.225 (R 30.22), n = 160
def test_aud19_01_integer_covariate(r_session, tmp_path, total):
    rng = np.random.default_rng(5)
    x = rng.integers(20, 41, 160).astype(float)
    x[0] += total - x.sum()
    res = _fit(r_session, tmp_path, f"int{total}.csv", _frame(x=x))
    shown, v, _ = _held_x(res)
    assert v == total / 160 and shown != f"{v:.4g}", (shown, v)
    assert any("held-at values" in d for d in _claimed(res))


def _within_half_unit(v: float, s: str) -> bool:
    """Independent oracle (decimal module, exact): s is a 4-significant-digit rounding (half up or half down) of v or
    of v moved by 1e-9 of half a unit (the binary representation of a 5th-digit tie). AUD20-02: the rounding decides
    the text's own decade (9.9996 -> "10", 100.04 -> "100.0", never "99.99")."""
    from decimal import ROUND_HALF_DOWN, ROUND_HALF_UP, Context

    big = Context(prec=2000)
    dv = Decimal(v)                                            # the exact binary value
    eps = Decimal(5).scaleb(dv.adjusted() - 13)                # 1e-9 x half a unit of v's 4th digit
    return Decimal(s) in {Context(prec=4, rounding=r).plus(w) for w in (big.subtract(dv, eps), dv, big.add(dv, eps))
                          for r in (ROUND_HALF_UP, ROUND_HALF_DOWN)}


def test_aud19_01_property_sweep_against_r_and_exact_arithmetic(tmp_path):
    rng = np.random.default_rng(19)
    vals = []
    for n in (40, 160, 200, 400, 1000):                         # means of integer and 1- / 3-decimal data
        vals += list(rng.integers(20 * n, 80 * n, 400) / n)
        vals += list(rng.integers(10 * n, 50 * n, 300) / (10 * n))
        vals += list(rng.integers(1000 * n, 5000 * n, 200) / (1000 * n))
    vals += [3.0785, 3.1235, 2.0785, 12.345, 1.0125, 30.075, 9.99951, 0.0012345, -4.5675, 123456.5, 9.9995]
    vals += list(rng.normal(0, 1, 500) * 10.0 ** rng.integers(-4, 6, 500))
    vals = [float(v) for v in vals if v != 0]
    (tmp_path / "v.txt").write_text("\n".join(repr(v) for v in vals) + "\n", encoding="utf-8")
    _rscript(tmp_path, "v <- as.numeric(readLines('v.txt'))\n"
                       "writeLines(vapply(v, function(x) format(signif(x, 4)), ''), 's.txt')\n")
    shown = (tmp_path / "s.txt").read_text(encoding="utf-8").split()
    assert len(shown) == len(vals)
    xn = ["(Intercept)", "x"]
    differ = 0

    def ok(v, s):
        pd_ = {"held_names": ["x"], "held": [s], "held_levels": [[]], "traj": {"X_names_raw": xn}}
        bad: list[str] = []
        assert std._check_held(pd_, [[1.0, v]], xn, bad)
        return not bad

    for v, s in zip(vals, shown):
        differ += s != f"{v:.4g}"
        assert _within_half_unit(v, s), (v, s)                 # R's string is a correct rounding (oracle)
        assert ok(v, s), (v, s)                                 # and the verifier accepts it
        unit = Decimal(1).scaleb(math.floor(math.log10(abs(v))) - 3)
        near = [Decimal(s) + unit, Decimal(s) - unit] + [Decimal(s) + k * unit / 10 for k in (-3, -2, -1, 1, 2, 3)]
        four = Context(prec=4)                                  # every 4-digit text one unit off, including the
        for t in (x for x in near if x != 0 and four.plus(x) == x):     # finer units of the decade below (AUD20-02)
            assert ok(v, str(t)) == _within_half_unit(v, str(t)), (v, s, t)
    assert differ > 50                                          # the sweep contains many R / Python disagreements


# ---- AUD19-02 (P3): a cluster without its own variance is not part of the grouping fingerprint ---------------------------
def test_aud19_02_cluster_without_cluster_variance(r_session, tmp_path):
    res = _fit(r_session, tmp_path, "n5.csv", _frame(), cluster="site", cluster_random=False)
    assert any("participants" in d for d in _claimed(res))
    ids = res.values["plot_data"]["id"]
    other = next(i for i in ids if i != ids[0])
    assert any("participants" in b for b in _flagged(res, lambda p: p["id"].__setitem__(0, other)))


# ---- AUD19-03 (P3): ':' inside level labels ----------------------------------------------------------------------------
@pytest.mark.parametrize("inter", ["none", "time"])
def test_aud19_03_colon_in_time_levels(r_session, tmp_path, inter):
    times = ["09:00", "12:00", "15:00", "18:00"]
    res = _fit(r_session, tmp_path, f"clock_{inter}.csv", _frame(times=times), time_type="categorical",
               text_time=True, interactions=inter)
    assert any("x positions" in d for d in _claimed(res))
    pd_ = res.values["plot_data"]
    val = dict(zip(pd_["time_levels"], pd_["time_level_values"]))
    a, b = val["12:00"], val["15:00"]
    assert _flagged(res, lambda p: p["traj"].__setitem__("x", [b if x == a else a if x == b else x
                                                               for x in p["traj"]["x"]]))
    assert any("time columns are not the stored time levels" in m for m in                       # W09
               _flagged(res, lambda p: p["time_levels"].__setitem__(1, "12:30")))


@pytest.mark.parametrize("kind", ["lme4", "glmer"])
def test_aud19_03_colon_in_series_and_held_levels(r_session, tmp_path, kind):
    df = _frame(binary=kind == "glmer", glev=("1:1", "2:1"), hlev=("lo:1", "hi:2"))
    res = _fit(r_session, tmp_path, f"ratio_{kind}.csv", df, kind=kind, predictors=("g", "x", "h"))
    claimed = " ".join(_claimed(res))
    assert "series labels" in claimed and "held-at values" in claimed
    assert _flagged(res, lambda p: p["traj"].__setitem__("series", ["2:1" if s == "1:1" else "1:1"
                                                                     for s in p["traj"]["series"]]))
    pd_ = res.values["plot_data"]
    hi = pd_["held_names"].index("h")
    other = next(lv for lv in pd_["held_levels"][hi] if lv != pd_["held"][hi])
    assert any("not the level the prediction used" in m
               for m in _flagged(res, lambda p: p["held"].__setitem__(hi, other)))


# ---- AUD19-04 (P3): Wald bands on an ill-conditioned design ------------------------------------------------------------
BAND_ORACLE = """
d <- read.csv('d.csv'); d$g <- factor(d$g); d$id <- factor(d$id); d <- d[order(d$id, d$t), ]
d$tidx <- as.integer(factor(d$t)); c0 <- mean(range(d$t)); d$tc <- d$t - c0
X <- as.matrix(read.csv('X.csv', header = FALSE)); tg <- X[, 2]
quad <- {quad}; kind <- '{kind}'; z <- qnorm((1 + {conf}) / 2)
Xc <- if (quad) cbind(1, tg - c0, (tg - c0)^2, X[, 4], X[, 5]) else cbind(1, tg - c0, X[, 3], X[, 4])
fr <- if (quad) y ~ poly(t, 2, raw = TRUE) + g + x else y ~ t + g + x
fc <- if (quad) y ~ poly(tc, 2, raw = TRUE) + g + x else y ~ tc + g + x
fit <- function(f) if (kind == 'lme4') lme4::lmer(update(f, . ~ . + (1 | id)), data = d, REML = TRUE) else
  geepack::geeglm(f, id = id, data = d, corstr = 'exchangeable', waves = tidx)
V <- function(m) if (kind == 'lme4') as.matrix(vcov(m)) else as.matrix(m$geese$vbeta)
b <- function(m) if (kind == 'lme4') lme4::fixef(m) else coef(m)
mc <- fit(fc); mr <- suppressWarnings(fit(fr))
band <- function(X, m) {{ e <- drop(X %*% b(m)); s <- sqrt(pmax(rowSums((X %*% V(m)) * X), 0)); cbind(e - z * s, e + z * s) }}
out <- cbind(band(Xc, mc), band(X, mr))
write.table(format(out, digits = 17), 'band.csv', sep = ',', quote = FALSE, row.names = FALSE, col.names = FALSE)
"""


@pytest.mark.parametrize("kind,time_type,offset,withheld", [
    ("lme4", "quadratic", 2015.0, True), ("gee", "quadratic", 2015.0, True),
    ("gee", "continuous", 2015.0, False), ("lme4", "quadratic", 0.0, False)])
def test_aud19_04_band_withheld_only_when_ill_conditioned_vs_centred_refit(r_session, tmp_path, kind, time_type,
                                                                           offset, withheld):
    df = _frame(seed=19, T=5)
    df["t"] = df["t"] + offset
    res = _fit(r_session, tmp_path, f"yr_{kind}_{time_type}_{int(offset)}.csv", df, kind=kind, time_type=time_type)
    tr = res.values["plot_data"]["traj"]
    work = tmp_path / "oracle"
    work.mkdir()
    df.to_csv(work / "d.csv", index=False)
    pd.DataFrame(tr["X"]).to_csv(work / "X.csv", index=False, header=False)
    _rscript(work, BAND_ORACLE.format(quad="TRUE" if time_type == "quadratic" else "FALSE", kind=kind, conf=0.95))
    ob = np.loadtxt(work / "band.csv", delimiter=",")       # centred refit lo, hi; raw refit lo, hi
    width = ob[:, 1] - ob[:, 0]
    if withheld:
        assert all(v is None for v in tr["lo"] + tr["hi"])       # no band drawn ...
        assert np.max(np.abs((ob[:, 3] - ob[:, 2]) - width) / width) > 1e-3   # ... where the raw-basis band is wrong
        tab = next((t for t in res.tables if t.name == "Population-level trajectory"), None)
        if tab is not None:
            assert all(r[tab.columns.index("ci_low")] is None for r in tab.rows)
            assert "ill-conditioned" in (tab.notes or "")
        assert any("absence of the interval band" in d for d in _claimed(res))
        assert any("cannot be computed reliably" in m for m in _flagged(        # a band drawn there is refused
            res, lambda p: p["traj"].update(lo=list(p["traj"]["fit"]), hi=list(p["traj"]["fit"]))))
    else:
        assert all(v is not None for v in tr["lo"] + tr["hi"])
        np.testing.assert_allclose(np.array(tr["hi"]) - np.array(tr["lo"]), width, rtol=1e-5)
        assert any("interval band from the stored coefficient covariance" in d for d in _claimed(res))
        assert any("missing although its Wald variance is well conditioned" in m
                   for m in _flagged(res, lambda p: p["traj"].update(lo=[None] * len(p["traj"]["lo"]),
                                                                     hi=[None] * len(p["traj"]["hi"]))))


# ---- AUD19-05 (P3): tests for the surviving mutants -------------------------------------------------------------------
def test_aud19_05_band_level_tolerance_and_hi(r_session, tmp_path):
    res = _fit(r_session, tmp_path, "g90.csv", _frame(binary=True), kind="glmer", conf=0.9)   # W02: z from 0.90
    assert any("interval band from the stored coefficient covariance" in d for d in _claimed(res))
    tr = res.values["plot_data"]["traj"]
    assert not any(t.name == "Population-level trajectory" for t in res.tables)              # only the recompute
    assert _flagged(res, lambda p: p["traj"]["hi"].__setitem__(2, tr["hi"][2] * (1 + 1e-7)))  # W03: hi compared
    assert _flagged(res, lambda p: p["traj"]["lo"].__setitem__(2, tr["lo"][2] * (1 + 1e-6)))  # W04: tight tolerance


def test_aud19_05_legacy_band_without_covariance(r_session, tmp_path):
    res = _fit(r_session, tmp_path, "leg.csv", _frame(binary=True), kind="glmer")
    old = copy.deepcopy(res)
    del old.values["plot_data"]["traj"]["V"]                    # fitted before V was stored
    bad, done = std.verify_report(old)
    assert bad == []
    assert any(d.startswith("NOT checked: the interval band beyond containing the fit") for d in done)       # Y10
    assert not any("interval band from the stored" in d or "against the result's 'Population-level" in d
                   for d in done)                                                                         # W06
    tr = old.values["plot_data"]["traj"]
    tr["lo"][3] = tr["fit"][3] + 0.01                                                                     # Y09
    assert any("does not contain the plotted fit" in b for b in std.verify(old))


def test_aud19_05_w08_other_time_dummies_must_be_zero():
    pd_ = {"time_categorical": True, "time_levels": ["0", "1", "2"], "time_level_values": [0.0, 1.0, 2.0]}
    xn = raw = ["(Intercept)", "sx_time1", "sx_time2"]
    tr = {"X_names_raw": raw, "x": [0.0, 1.0, 2.0]}
    bad: list[str] = []
    assert std._check_x(pd_, [[1, 0, 0], [1, 1, 0], [1, 0, 1]], xn, dict(tr), bad) and bad == []
    assert std._check_x(pd_, [[1, 0, 0], [1, 1, 0.5], [1, 0, 1]], xn, dict(tr), bad) and bad


def test_aud19_03_time_columns_beyond_the_stored_levels_are_flagged():
    """X08: a main-effect time column for a level that is not stored is flagged; interactions of stored levels
    (joined with ':', levels containing ':') are not."""
    pd_ = {"time_categorical": True, "time_levels": ["09:00", "12:00"], "time_level_values": [0.0, 1.0]}
    raw = ["(Intercept)", "sx_time12:00", "v003trt", "sx_time12:00:v003trt"]
    xn = ["(Intercept)", "t12:00", "g=trt", "t12:00:g=trt"]
    tr = {"X_names_raw": raw, "x": [0.0, 1.0]}
    bad: list[str] = []
    assert std._check_x(pd_, [[1, 0, 0, 0], [1, 1, 1, 1]], xn, dict(tr), bad) and bad == []
    raw2, xn2 = raw + ["sx_time15:00"], xn + ["t15:00"]
    assert std._check_x(pd_, [[1, 0, 0, 0, 0], [1, 1, 1, 1, 0]], xn2, dict(tr, X_names_raw=raw2), bad)
    assert bad == ["the trajectory design's time columns are not the stored time levels"]


def test_aud19_05_declarations_held_cluster_series(r_session, tmp_path):
    res = _fit(r_session, tmp_path, "decl.csv", _frame(), cluster="site")
    pd_ = res.values["plot_data"]
    xi = pd_["held_names"].index("x")

    def report(edit):
        r = copy.deepcopy(res)
        edit(r.values["plot_data"])
        return std.verify_report(r)
    bad, done = report(lambda p: p["held_names"].__setitem__(xi, "not_a_design_column"))      # W14
    assert "NOT checked: the held-at values" in done and not any("held-at values" in d for d in done
                                                                 if not d.startswith("NOT"))
    bad, done = report(lambda p: p.__setitem__("cluster", "omitted"))                         # W16
    assert "NOT checked: the participants of the grey observed trajectories" in done
    bad, done = report(lambda p: p.pop("series_levels"))                                      # W18
    assert "NOT checked: the series labels" in done and not any("series labels" in d for d in done
                                                                if not d.startswith("NOT"))


def test_aud19_05_w30_reference_series_renamed_to_a_non_level(r_session, tmp_path):
    res = _fit(r_session, tmp_path, "w30.csv", _frame())
    assert any("plotted series label placebo" in m for m in _flagged(
        res, lambda p: p["traj"].__setitem__("series", ["placebo" if s == "ctl" else s for s in p["traj"]["series"]])))


def test_aud19_05_w28_builder_comparison_records_the_level(r_session, tmp_path):
    from statexplore.analysis import compare_approaches as ca
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    rng = np.random.default_rng(3)
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, 30), rng.normal(11, 3, 30)].round(4), "g": ["a"] * 30 + ["b"] * 30})
    ds = _load(tmp_path, df, "w28.csv", cont=("y",))
    src, _ = run_analysis(r_session, ds, BY_KEY["t_welch"], {"dependent": ["y"], "group": ["g"]}, {"conf": 0.9})
    assert src.status in (Status.OK, Status.WARNING), src.messages
    cmp = ca.run(r_session, ca.plan(src, ds))[-1][0]
    assert cmp.inputs["options"]["conf"] == 0.9
