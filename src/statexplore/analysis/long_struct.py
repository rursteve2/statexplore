"""v1.6.0 L06-L08 (workstream F): within/between and contextual effects, linear / quadratic / piecewise / spline
growth, verified nonlinear (nlme SSasymp / SSlogis) growth and Gaussian residual covariance structures, built on the
structured mixed-model route of workstream E (model_builder.StructuredModel + mixed_struct.run).

Binding: docs/v1.6.0/binding/CONTRACTS.md section 5 (L06-L09), ROUTE_ROSTER.csv workstream F rows. Pinned conventions
(decided before the comparisons; docs/v1.6.0/WS_LONG_NOTES.md repeats them per requirement id):

L06 within / between
  - The decomposition uses D04 derived variables only (x_w = x - xbar_i by `center_within`, xbar_i by `group_mean`
    or `between_grand`) with their recorded eligible rows and grand-mean weighting; the model never recentres. A
    declaration `{"x", "within", "between", "group", "param"}` binds them: param "wb" (x_w and xbar entered: within
    = b_w, between = b_b, contextual = b_b - b_w) or "mundlak" (x and xbar entered: within = b_x, contextual = b_xbar,
    between = b_x + b_xbar). All three are explicit contrasts L b with SE sqrt(L V L') from the full fixed-effect
    covariance and the model's df method (Satterthwaite / Kenward-Roger contrast df, z for GLMMs / nlme engines).
  - The decomposition group must be the grouping factor of a random block (or the residual subject); both derived
    variables must come from the same source, group and eligible rows (l06.wb.inconsistent). A centred variable
    whose recorded sample no longer matches the current rows is refused as l06.wb.recentered_subset (never
    recomputed silently). Declared level-2 predictors must be exactly constant within their group on the analysed
    rows (tolerance 0): l06.l2_not_constant (l09.l2_varies_within when the variable is in an interaction).
L07 growth
  - Time is a declared numeric variable with units and origin (never inferred from row order). Linear: (t - o);
    quadratic: (t - o) and (t - o)^2 with the default origin = mean analysed time to 6 significant digits (AUD19-04);
    piecewise: (t - o) and (t - k)_+ per declared knot (continuous at every knot by construction); slopes per segment
    = b_t + sum of the hinge coefficients of the knots passed; change at a knot = its hinge coefficient. Knots must
    lie strictly inside the analysed time range (l07.knot_outside_range); duplicate times within a subject are
    refused (l07.duplicate_time); curve values and derivatives only at declared times inside the analysed range
    (l07.extrapolation). Derivative d mu / dt = L b with L = d x(t) / dt (exact basis derivative); at a knot of a
    piecewise curve the derivative is reported from both sides.
L08 splines / nonlinear / residual covariance
  - Splines: splines::ns / splines::bs with explicit knots and boundary knots (default boundary = analysed range,
    recorded in the tokens; never recomputed at prediction).
  - Nonlinear: nlme::nlme with SSasymp (Asym, R0, lrc) or SSlogis (Asym, xmid, scal), fixed parameters ~ 1, random
    effect on the asymptote only, start values from stats::getInitial on the analysed rows (recorded); every other
    nonlinear form or random part is refused (l08.nonlinear.generic). Inference: Wald z.
  - Residual covariance: occasions are the distinct analysed time values (sorted); no random effects: mmrm
    (cs, csh, ar1, ar1h, toep, us; continuous-time AR(1) as sp_exp on the actual times) with Satterthwaite (default)
    / Kenward-Roger (REML) / z inference; heterogeneous independent variances: nlme::gls varIdent (z); a random
    intercept or random slopes on the subject with AR(1) or CAR(1) residuals: nlme::lme (z). AR(1)-type lag
    structures (ar1, ar1h, toep) need equally spaced occasions (l08.resid.ar1_irregular -> use car1); unstructured
    needs every occasion pair observed together in >= 5 subjects (l08.resid.us_sparse); per-occasion parameters need
    >= 5 subjects per occasion (l08.resid.sparse_occasion); duplicate times within a subject are refused
    (l08.resid.duplicate_time); random effects with cs / csh / toep / us are not identified
    (l08.resid.unidentified_combo); other random + residual combinations are not verified
    (l08.resid.combo_unverified). Residual covariance is reported separately from the random-effect covariance, with
    its positive-definiteness (minimum eigenvalue) recorded.
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import numpy as np

from ..core.refusals import Flag, Refused
from . import long_basis as LB
from . import model_builder as MB

KIND = "mixed_longitudinal"
ENGINES = ("mmrm", "gls", "lme", "nlme")
ENGINE_PACKAGES = {"mmrm": ["mmrm"], "gls": ["nlme"], "lme": ["nlme"], "nlme": ["nlme"]}
FORMS = {"linear": "linear", "quadratic": "quadratic (centred)", "piecewise": "piecewise linear (continuous)",
         "ns": "natural cubic spline", "bs": "B-spline"}
STRUCTURES = {"cs": "compound symmetry", "csh": "heterogeneous compound symmetry", "ar1": "AR(1) on equally "
              "spaced occasions", "ar1h": "heterogeneous AR(1)", "toep": "Toeplitz", "us": "unstructured",
              "car1": "continuous-time AR(1) on the actual times", "hetero": "independent, heterogeneous variances "
              "by occasion"}
MMRM_COV = {"cs": "cs", "csh": "csh", "ar1": "ar1", "ar1h": "ar1h", "toep": "toep", "us": "us", "car1": "sp_exp"}
LAG_STRUCTURES = ("ar1", "ar1h", "toep")
PER_OCCASION = ("csh", "ar1h", "us", "hetero")
RE_OK = ("ar1", "car1")
RE_UNIDENTIFIED = ("cs", "csh", "toep", "us")
NONLINEAR = {"SSasymp": ("Asym", "R0", "lrc"), "SSlogis": ("Asym", "xmid", "scal")}
MIN_PAIR = 5
MIN_PER_OCCASION = 5
WB_PARAMS = ("wb", "mundlak")


class LongInputError(ValueError):
    pass


# ------------------------------------------------------------------------------------------------ predicates

def active(m: MB.StructuredModel) -> bool:
    return bool(m.growth or m.residual or m.wb or m.level2 or m.nonlinear)


def engine_for(m: MB.StructuredModel) -> str | None:
    """Engine of a longitudinal structure, or None (the structured LMM / GLMM engines of workstream E apply)."""
    if m.nonlinear:
        return "nlme"
    if not m.residual:
        return None
    if m.random:
        return "lme"
    return "gls" if m.residual.get("structure") == "hetero" else "mmrm"


# ------------------------------------------------------------------------------------------------ builders

def growth_tfs(form: str, origin: float, knots=(), boundary=None, degree: int = 3) -> list[str]:
    if form == "linear":
        return [LB.tf_linear(origin)]
    if form == "quadratic":
        return [LB.tf_linear(origin), LB.tf_quadratic(origin)]
    if form == "piecewise":
        return [LB.tf_linear(origin)] + [LB.tf_hinge(k) for k in knots]
    if form == "ns":
        return [LB.tf_ns(j, knots, boundary) for j in range(1, LB.ns_columns(knots) + 1)]
    if form == "bs":
        return [LB.tf_bs(j, degree, knots, boundary) for j in range(1, LB.bs_columns(knots, degree) + 1)]
    raise LongInputError(f"unknown growth form {form!r}")


def _signif6(x: float) -> float:
    return float(f"{x:.6g}")


def _analysed_times(ds, variables: list[str], time: str):
    f = ds.analysis_frame(list(dict.fromkeys(variables))).dropna()
    return f[time].astype(float)


def build(ds, outcome: str, *, time: str, units: str, subject: str, form: str = "linear",
          origin: float | None = None, knots=(), boundary=None, degree: int = 3, covariates=(), by=(),
          random: str = "intercept", correlated: bool = True, residual: str | None = None,
          method: str | None = "REML", inference: str | None = "satterthwaite", wb=(), level2=(),
          family: str = "gaussian", approximation: str | None = None) -> MB.StructuredModel:
    """The growth builder: explicit time coding (units, origin, knots) + covariates + time-by-variable interactions +
    random part on the subject + optional residual covariance structure + within-between declarations.
    `random`: none | intercept | linear (random intercept and the linear time term) | all (every time column)."""
    if form not in FORMS:
        raise LongInputError(f"growth form must be one of {', '.join(FORMS)}")
    _numeric_time(ds, time, "l07.time.undeclared")
    used = [outcome, time, subject] + list(covariates) + list(by)
    t = _analysed_times(ds, used, time) if time in ds.variables else None
    knots = [float(k) for k in knots]
    if origin is None:
        if t is None or not len(t):
            raise LongInputError("no analysed times")
        origin = _signif6(float(t.mean())) if form == "quadratic" else 0.0
    if form in ("ns", "bs") and boundary is None:
        if t is None or not len(t):
            raise LongInputError("no analysed times")
        boundary = [float(t.min()), float(t.max())]
    tfs = growth_tfs(form, float(origin), sorted(knots), boundary, degree)
    toks = [MB.Tok(time, tf) for tf in tfs]
    fixed: list = [MB.term(k) for k in toks]
    for v in covariates:
        if MB.term(MB.Tok(v)) not in fixed:
            fixed.append(MB.term(MB.Tok(v)))
    for v in by:
        if MB.term(MB.Tok(v)) not in fixed:
            fixed.append(MB.term(MB.Tok(v)))
        fixed += [MB.term(MB.Tok(v), k) for k in toks]
    for d in wb:
        names = (d["within"], d["between"]) if d.get("param", "wb") == "wb" else (d["x"], d["between"])
        for n in names:
            if MB.term(MB.Tok(n)) not in fixed:
                fixed.append(MB.term(MB.Tok(n)))
    rnd: tuple = ()
    if random != "none":
        slopes = () if random == "intercept" else (toks[0],) if random == "linear" else tuple(toks)
        if random not in ("intercept", "linear", "all"):
            raise LongInputError("random must be none, intercept, linear or all")
        rnd = (MB.RandomBlock((subject,), True, slopes, bool(correlated)),)
    growth = {"time": time, "units": str(units), "origin": float(origin), "form": form, "knots": sorted(knots),
              "boundary": list(boundary) if boundary is not None else None, "degree": int(degree),
              "subject": subject, "tokens": tfs}
    res = {"structure": residual, "subject": subject, "time": time} if residual else None
    return MB.StructuredModel(outcome=outcome, fixed=tuple(fixed), random=rnd, family=family, method=method,
                              inference=inference, approximation=approximation, growth=growth, residual=res,
                              wb=tuple(dict(d) for d in wb), level2=tuple(tuple(p) for p in level2))


def wb_model(outcome: str, wb, *, covariates=(), subject: str, random_slopes=(), method: str = "REML",
             inference: str = "satterthwaite", family: str = "gaussian", approximation: str | None = None,
             level2=(), correlated: bool = True) -> MB.StructuredModel:
    """A within-between (contextual effect) model: declared decompositions + covariates + random intercept (and
    optional random slopes, e.g. the within component) on the decomposition group."""
    fixed: list = []
    for d in wb:
        names = (d["within"], d["between"]) if d.get("param", "wb") == "wb" else (d["x"], d["between"])
        for n in names:
            if MB.term(MB.Tok(n)) not in fixed:
                fixed.append(MB.term(MB.Tok(n)))
    for v in covariates:
        if MB.term(MB.Tok(v)) not in fixed:
            fixed.append(MB.term(MB.Tok(v)))
    rnd = (MB.RandomBlock((subject,), True, tuple(MB.Tok(s) for s in random_slopes), bool(correlated)),)
    return MB.StructuredModel(outcome=outcome, fixed=tuple(fixed), random=rnd, family=family, method=method,
                              inference=inference, approximation=approximation,
                              wb=tuple(dict(d) for d in wb), level2=tuple(tuple(p) for p in level2))


def nonlinear_model(outcome: str, *, time: str, units: str, subject: str, model: str = "SSasymp",
                    method: str = "ML", random=("Asym",)) -> MB.StructuredModel:
    return MB.StructuredModel(outcome=outcome, fixed=(), random=(MB.RandomBlock((subject,)),), method=method,
                              inference="z", nonlinear={"model": model, "time": time, "units": str(units),
                                                        "subject": subject, "random": list(random)})


def make_wb_variables(ds, x: str, group: str, *, eligible=(), weight: str = "person", within: str | None = None,
                      between: str | None = None, centred_between: bool = False, confirmed: bool = False
                      ) -> dict[str, Any]:
    """Create the D04 within / between derived variables of `x` (explicit eligible rows and grand-mean weighting,
    recorded in their lineage) and return the declaration. Nothing is created without the user's confirmation."""
    from ..core.derive import DerivedSpec

    if not confirmed:
        raise LongInputError("Creating the within / between variables needs the user's confirmation.")
    within = within or f"{x}_within_{group}"
    between = between or f"{x}_{'between' if centred_between else 'mean'}_{group}"
    elig = [dict(e) for e in eligible]
    ds.add_derived(DerivedSpec(within, "center_within", [x], {"group": group, "eligible": elig}), confirmed=True)
    if centred_between:
        sb = DerivedSpec(between, "between_grand", [x], {"group": group, "eligible": elig, "weight": weight})
    else:
        sb = DerivedSpec(between, "group_mean", [x], {"group": group, "eligible": elig})
    ds.add_derived(sb, confirmed=True)
    return {"x": x, "within": within, "between": between, "group": group, "param": "wb"}


# --------------------------------------------------------------------------------------------------- checks

def _frame(ds, m: MB.StructuredModel):
    return MB._frame(ds, m)


def check(ds, m: MB.StructuredModel) -> list[Flag]:
    """Pre-fit rules of L06-L08 (typed refusals); returns the flags of a fit."""
    flags: list[Flag] = []
    f = _frame(ds, m)
    if m.nonlinear:
        _check_nonlinear(ds, m, f)
        return flags
    if m.growth:
        flags += _check_growth(ds, m, f)
    if m.residual:
        _check_residual(ds, m, f)
    if m.wb:
        flags += _check_wb(ds, m, f)
    if m.level2:
        _check_level2(ds, m, f)
    return flags


def _numeric_time(ds, v: str, rid: str) -> None:
    from ..core.variables import Storage

    if v not in ds.variables:
        raise Refused(rid, f"time variable {v!r} is not registered")
    tv = ds.var(v)
    if tv.is_categorical or tv.storage is not Storage.NUMERIC:
        raise Refused(rid, f"{tv.display_name} is not a numeric time variable (declare numeric time with units "
                           "and origin; an occasion label is not a time)")


def _dup_times(f, subj: str, time: str) -> int:
    return int(f.duplicated([subj, time]).sum())


def _check_growth(ds, m: MB.StructuredModel, f) -> list[Flag]:
    g = m.growth
    for k in ("time", "units", "origin", "form", "subject", "tokens"):
        if g.get(k) in (None, "") and k != "origin":
            raise Refused("l07.time.undeclared", f"growth field {k!r} is not declared")
    _numeric_time(ds, g["time"], "l07.time.undeclared")
    if not str(g["units"]).strip():
        raise Refused("l07.time.undeclared", "the time units are not declared")
    subj, time = g["subject"], g["time"]
    groups = {b.group for b in m.random}
    if (subj,) not in groups and not (m.residual and m.residual.get("subject") == subj):
        raise Refused("l07.time.undeclared", f"the growth subject {subj!r} is not the grouping factor of a random "
                                             "block or the residual subject")
    if m.family != "gaussian" and m.residual:
        raise Refused("l08.resid.non_gaussian", MB.FAMILY_TEXT.get(m.family, m.family))
    n_dup = _dup_times(f, subj, time)
    if n_dup:
        raise Refused("l07.duplicate_time", f"{n_dup} analysed row(s) repeat a (subject, time) pair of "
                                            f"{ds.var(subj).display_name} x {ds.var(time).display_name}")
    t = f[time].astype(float)
    lo, hi = float(t.min()), float(t.max())
    expect = growth_tfs(g["form"], float(g["origin"]), g.get("knots") or [], g.get("boundary"),
                        int(g.get("degree") or 3))
    if list(g["tokens"]) != expect:
        raise Refused("l07.time.undeclared", "the growth tokens do not match the declared form / origin / knots")
    for k in g.get("knots") or []:
        if not (lo < float(k) < hi):
            raise Refused("l07.knot_outside_range", f"knot {k:g} is not strictly inside the analysed time range "
                                                    f"[{lo:g}, {hi:g}] {g['units']}")
    if len(set(g.get("knots") or [])) != len(g.get("knots") or []):
        raise Refused("l07.knot_outside_range", "a knot is declared twice")
    if g["form"] in ("ns", "bs"):
        b = g.get("boundary") or []
        if len(b) != 2 or not (b[0] <= lo and hi <= b[1]) or b[0] >= b[1]:
            raise Refused("l07.knot_outside_range", f"the boundary knots {b} must enclose the analysed times "
                                                    f"[{lo:g}, {hi:g}]")
        if any(not (b[0] < k < b[1]) for k in g.get("knots") or []):
            raise Refused("l07.knot_outside_range", "interior knots must lie strictly inside the boundary knots")
    # tokens of the time variable in the model are exactly the declared basis (no second coding of time)
    used = {k.tf for t_ in m.fixed for k in t_ if k.var == time}
    if "" in used or any(not LB.is_growth(tf) for tf in used):
        raise Refused("l07.time.undeclared", f"{ds.var(time).display_name} also enters the model uncoded; use the "
                                             "declared growth basis only")
    missing = [tf for tf in g["tokens"] if MB.term(MB.Tok(time, tf)) not in set(m.fixed)]
    extra = [tf for tf in used if tf not in g["tokens"]]
    if missing or extra:
        raise Refused("l01.terms.hierarchy", f"the time basis must enter complete: missing {missing}, foreign "
                                             f"{extra}")
    # interactions with time: every basis column for each moderator pattern
    for t_ in m.fixed:
        tt = [k for k in t_ if k.var == time]
        if tt and len(t_) > 1:
            rest = tuple(k for k in t_ if k.var != time)
            for tf in g["tokens"]:
                if MB.term(*rest, MB.Tok(time, tf)) not in set(m.fixed):
                    raise Refused("l01.terms.hierarchy", f"{MB.term_text(t_)}: the interaction with time needs every "
                                                         "time basis column")
    n_t = len(set(t.tolist()))
    if n_t < len(g["tokens"]) + 1:
        raise Refused("l07.knot_outside_range", f"{n_t} distinct analysed times cannot identify "
                                                f"{len(g['tokens'])} time columns and an intercept")
    return []


def _check_residual(ds, m: MB.StructuredModel, f) -> None:
    r = m.residual
    s = r.get("structure")
    if s not in STRUCTURES:
        raise Refused("l08.resid.combo_unverified", f"residual structure {s!r} is not offered "
                                                    f"({', '.join(STRUCTURES)})")
    if m.family != "gaussian":
        raise Refused("l08.resid.non_gaussian", MB.FAMILY_TEXT.get(m.family, m.family))
    subj, time = r.get("subject"), r.get("time")
    if not subj or subj not in ds.variables:
        raise Refused("l08.resid.combo_unverified", "the residual covariance needs a declared subject variable")
    if not time:
        raise Refused("d03.time.row_order_inferred", "no time variable declared for the residual structure; the "
                                                     "occasion order is never taken from the row order")
    _numeric_time(ds, time, "d03.time.row_order_inferred")
    if m.random:
        if s in RE_UNIDENTIFIED:
            raise Refused("l08.resid.unidentified_combo", f"random effects + {STRUCTURES[s]} residuals")
        if s not in RE_OK:
            raise Refused("l08.resid.combo_unverified", f"random effects + {STRUCTURES[s]} residuals")
        if len(m.random) != 1 or m.random[0].group != (subj,) or not m.random[0].intercept:
            raise Refused("l08.resid.combo_unverified", "residual correlation with random effects is offered for one "
                                                        "random block (intercept, optional slopes) on the residual "
                                                        "subject")
    if m.inference != "z" and engine_for(m) in ("gls", "lme"):
        raise Refused("l08.df.unavailable", f"{MB.INFERENCE.get(m.inference, m.inference)} with nlme "
                                            f"({engine_for(m)})")
    n_dup = _dup_times(f, subj, time)
    if n_dup:
        raise Refused("l08.resid.duplicate_time", f"{n_dup} analysed row(s) repeat a (subject, time) pair")
    t = np.sort(f[time].astype(float).unique())
    if s in LAG_STRUCTURES:
        if len(t) < 2:
            raise Refused("l08.resid.ar1_irregular", "fewer than two occasions")
        step = np.diff(t)
        if np.max(np.abs(step - step[0])) > 1e-9 * max(1.0, abs(step[0])):
            raise Refused("l08.resid.ar1_irregular", f"{STRUCTURES[s]} needs equally spaced occasions; the analysed "
                                                     f"times are {', '.join(f'{v:g}' for v in t[:12])}"
                                                     f"{' ...' if len(t) > 12 else ''}")
    if s in PER_OCCASION or s == "toep":
        per = f.groupby(f[time].astype(float))[subj].nunique()
        if s != "us" and (per < MIN_PER_OCCASION).any():
            bad = per[per < MIN_PER_OCCASION]
            raise Refused("l08.resid.sparse_occasion", f"{len(bad)} occasion(s) observed in fewer than "
                                                       f"{MIN_PER_OCCASION} subjects (e.g. time {bad.index[0]:g}: "
                                                       f"{int(bad.iloc[0])})")
    if s == "us":
        piv = f.assign(_t=f[time].astype(float)).pivot_table(index=subj, columns="_t", values=m.outcome,
                                                              aggfunc="count").notna()
        cols = list(piv.columns)
        worst = None
        for i, a in enumerate(cols):
            for b in cols[i:]:
                n = int((piv[a] & piv[b]).sum())
                if worst is None or n < worst[0]:
                    worst = (n, a, b)
        if worst is not None and worst[0] < MIN_PAIR:
            raise Refused("l08.resid.us_sparse", f"occasions {worst[1]:g} and {worst[2]:g} are observed together in "
                                                 f"{worst[0]} subject(s) (needs >= {MIN_PAIR} for every pair)")
        if piv.shape[0] <= len(cols):
            raise Refused("l08.resid.us_sparse", f"{piv.shape[0]} subjects for {len(cols)} occasions")


def _check_nonlinear(ds, m: MB.StructuredModel, f) -> None:
    nl = m.nonlinear
    if nl.get("model") not in NONLINEAR:
        raise Refused("l08.nonlinear.generic", f"model {nl.get('model')!r}; offered: SSasymp, SSlogis")
    if list(nl.get("random") or []) != ["Asym"]:
        raise Refused("l08.nonlinear.generic", f"random effects on {nl.get('random')}: the verified route has a "
                                               "random effect on the asymptote only")
    if m.fixed:
        raise Refused("l08.nonlinear.generic", "covariates on the nonlinear parameters are not offered")
    if m.family != "gaussian":
        raise Refused("l08.nonlinear.generic", "Gaussian residuals only")
    if m.residual or m.growth or m.wb:
        raise Refused("l08.nonlinear.generic", "residual structures / growth bases with the nonlinear model")
    if m.inference != "z":
        raise Refused("l08.df.unavailable", "nlme nonlinear models report Wald z inference")
    if m.method != "ML":
        # OWN-160-09 (conditional VERIFY failed): nlme's REML for nonlinear models returns the ML fixed effects and
        # variance ratio with sigma^2 multiplied by N / (N - p) (PF116 N3: 0.68243 / 0.67674 = 1.008403 = 360 / 357);
        # no independent REML objective reproduces it
        raise Refused("l08.nonlinear.reml_unverified", "PF116 N3_asymp_reml: nlme REML fixed effects equal the ML "
                                                       "fixed effects; sigma^2 ratio 1.008403 = N / (N - p)")
    if len(m.random) != 1 or m.random[0].group != (nl.get("subject"),) or m.random[0].slopes:
        raise Refused("l08.nonlinear.generic", "one random block on the subject")
    _numeric_time(ds, nl["time"], "l07.time.undeclared")
    if not str(nl.get("units") or "").strip():
        raise Refused("l07.time.undeclared", "the time units are not declared")
    n_dup = _dup_times(f, nl["subject"], nl["time"])
    if n_dup:
        raise Refused("l07.duplicate_time", f"{n_dup} analysed row(s) repeat a (subject, time) pair")


def _wb_names(d: dict) -> tuple[str, str]:
    return (d["within"], d["between"]) if d.get("param", "wb") == "wb" else (d["x"], d["between"])


def _check_wb(ds, m: MB.StructuredModel, f) -> list[Flag]:
    from ..core.derive import SAMPLE_OPS
    from ..core.lineage import STALE

    flags: list[Flag] = []
    groups = {b.group for b in m.random}
    have = set(m.fixed)
    for d in m.wb:
        if d.get("param", "wb") not in WB_PARAMS or not all(d.get(k) for k in ("x", "between", "group")):
            raise Refused("l06.wb.inconsistent", f"declaration {d!r}")
        x, g, b = d["x"], d["group"], d["between"]
        w = d.get("within") if d.get("param", "wb") == "wb" else None
        if (g,) not in groups and not (m.residual and m.residual.get("subject") == g):
            raise Refused("l06.wb.inconsistent", f"the decomposition group {g!r} is not a random-block grouping factor")
        names = [b] + ([w] if d.get("param", "wb") == "wb" else [])
        if d.get("param", "wb") == "wb" and not w:
            raise Refused("l06.wb.inconsistent", "the within component is not declared")
        for n in names:
            if n not in ds.derived:
                raise Refused("l06.wb.inconsistent", f"{n!r} is not a D04 derived variable (decompose with "
                                                     "explicit eligible rows and weighting)")
        specs = {n: ds.derived[n] for n in names}
        if w and specs[w].op != "center_within":
            raise Refused("l06.wb.inconsistent", f"{w!r} is {specs[w].op}, not a within-centred variable")
        if specs[b].op not in ("group_mean", "between_grand"):
            raise Refused("l06.wb.inconsistent", f"{b!r} is {specs[b].op}, not a group mean / between component")
        for n, s in specs.items():
            if list(s.sources) != [x] or s.params.get("group") != g:
                raise Refused("l06.wb.inconsistent", f"{n!r} decomposes {s.sources} by {s.params.get('group')!r}, "
                                                     f"not {x!r} by {g!r}")
        if w and specs[w].params.get("eligible") != specs[b].params.get("eligible"):
            raise Refused("l06.wb.inconsistent", "the within and between components use different eligible rows")
        for n in _wb_names(d):
            if MB.term(MB.Tok(n)) not in have:
                raise Refused("l06.wb.inconsistent", f"{n!r} is not a main effect of the model")
        for n in names:
            st, why = ds.lineage_status(n)
            if st == STALE:
                raise Refused("d01.derive.stale_source", f"{n}: {'; '.join(why)}")
            if specs[n].op in SAMPLE_OPS:
                try:
                    ds.require_current([n])
                except Refused as e:
                    raise Refused("l06.wb.recentered_subset", f"{ds.var(n).display_name}: {e.detail} [{e.rid}]; the "
                                                              "means are never recomputed on a filtered subset") \
                        from None
        # the between component is constant within each group on the analysed rows (exact)
        nun = f.groupby(f[g].astype(str))[b].nunique()
        if (nun > 1).any():
            raise Refused("l06.l2_not_constant", f"{b} varies within {int((nun > 1).sum())} group(s)")
        if any(len(t_) > 1 and any(k.var in names + [x] for k in t_) for t_ in m.fixed):
            flags.append(Flag("l06.wb.conditional", f"{x}: the within / between components are in interactions; "
                                                    "their effects are conditional on the moderators at 0 / the "
                                                    "reference level"))
    return flags


def _check_level2(ds, m: MB.StructuredModel, f) -> None:
    inter = {k.var for t_ in m.fixed if len(t_) > 1 for k in t_}
    for p in m.level2:
        v, g = p[0], p[1]
        if v not in ds.variables or g not in ds.variables:
            raise Refused("l06.l2_not_constant", f"declared level-2 predictor {p!r} is not registered")
        nun = f.groupby(f[g].astype(str))[v].nunique(dropna=False)
        if (nun > 1).any():
            rid = "l09.l2_varies_within" if v in inter else "l06.l2_not_constant"
            raise Refused(rid, f"{ds.var(v).display_name} takes more than one value within {int((nun > 1).sum())} "
                               f"level(s) of {ds.var(g).display_name} on the analysed rows")


# ------------------------------------------------------------------------------------- design rows / contrasts

def design_rows(ds, m: MB.StructuredModel, des: MB.Design, rows: list[dict[str, Any]], deriv: str | None = None,
                side: str = "right") -> np.ndarray:
    """Fixed design rows (des column order) at declared values, built like MB.design_matrix; with `deriv` = a time
    variable, d x / d t (product rule; exact basis derivatives)."""
    f = _frame(ds, m)
    out = np.zeros((len(rows), len(des.columns)))
    idx = {c: i for i, c in enumerate(des.columns)}
    for r_i, row in enumerate(rows):
        vals: dict[str, float] = {}
        if "col:(Intercept)" in idx:
            vals["col:(Intercept)"] = 0.0 if deriv else 1.0
        for t in m.r_terms():
            pieces = []
            for k in t:
                v = ds.var(k.var)
                if v.is_categorical:
                    lev = MB._levels_present(ds, k.var, f[k.var])
                    pieces.append([(f"{k.var}[{c}]", float(row.get(k.var) == c), 0.0) for c in lev[1:]])
                else:
                    x = float(row[k.var])
                    val, der = _tok_value(k, x, deriv == k.var, side)
                    pieces.append([(k.tid(), val, der)])
            from itertools import product as _prod
            for combo in _prod(*reversed(pieces)):
                combo = tuple(reversed(combo))
                canon = [c[0] for _, c in sorted(zip(t, combo), key=lambda z: z[0])]
                cid = "col:" + "*".join(canon)
                if deriv:
                    s = 0.0
                    for i in range(len(combo)):
                        s += combo[i][2] * math.prod(c[1] for j, c in enumerate(combo) if j != i)
                    vals[cid] = s
                else:
                    vals[cid] = math.prod(c[1] for c in combo)
        for c, v in vals.items():
            out[r_i, idx[c]] = v
    return out


def _tok_value(k: MB.Tok, x: float, is_deriv: bool, side: str) -> tuple[float, float]:
    if LB.is_growth(k.tf):
        return float(LB.values(k.tf, [x])[0]), float(LB.values(k.tf, [x], 1, side)[0]) if is_deriv else 0.0
    if k.tf == "sq":
        return x * x, 2 * x if is_deriv else 0.0
    if k.tf == "log":
        return math.log(x), 1 / x if is_deriv else 0.0
    return x, 1.0 if is_deriv else 0.0


def _weights(des: MB.Design, L: np.ndarray) -> dict[str, float]:
    return {des.r_names[i]: float(v) for i, v in enumerate(L) if v != 0.0}


def _profile_text(ds, prof: dict[str, Any]) -> str:
    bits = []
    for v, x in prof.items():
        if ds.var(v).is_categorical:
            bits.append(f"{ds.var(v).display_name} = {ds.level_label(v, x)}")
        else:
            bits.append(f"{ds.var(v).display_name} = {x:g}")
    return ", ".join(bits) if bits else "no other predictors"


def _check_times(ds, m: MB.StructuredModel, times, what: str) -> None:
    time = (m.growth or m.nonlinear or {}).get("time")
    t = _frame(ds, m)[time].astype(float)
    lo, hi = float(t.min()), float(t.max())
    for x in times:
        if not isinstance(x, (int, float)) or not math.isfinite(float(x)) or not (lo <= float(x) <= hi):
            raise Refused("l07.extrapolation", f"{what} time {x!r} is outside the analysed range [{lo:g}, {hi:g}]")


def _check_profiles(ds, m: MB.StructuredModel, profiles: list[dict[str, Any]]) -> None:
    f = _frame(ds, m)
    time = m.growth["time"]
    need = [v for v in dict.fromkeys(k.var for t in m.fixed for k in t) if v != time]
    for i, p in enumerate(profiles, 1):
        miss = [v for v in need if v not in p]
        if miss:
            raise LongInputError(f"profile {i} does not set {', '.join(miss)} (declare every other predictor's value)")
        for v in need:
            if ds.var(v).is_categorical:
                if p[v] not in set(f[v].tolist()):
                    raise Refused("l07.extrapolation", f"profile {i}: {v} = {p[v]!r} is not observed")
            else:
                lo, hi = float(f[v].min()), float(f[v].max())
                if not (lo <= float(p[v]) <= hi):
                    raise Refused("l07.extrapolation", f"profile {i}: {v} = {p[v]} outside [{lo:g}, {hi:g}]")


def default_profile(ds, m: MB.StructuredModel) -> dict[str, Any]:
    """The visible pre-filled profile: categorical predictors at their reference level (first analysed level),
    numeric predictors at their analysed mean."""
    f = _frame(ds, m)
    time = (m.growth or {}).get("time")
    out: dict[str, Any] = {}
    for v in dict.fromkeys(k.var for t in m.fixed for k in t):
        if v == time:
            continue
        if ds.var(v).is_categorical:
            out[v] = MB._levels_present(ds, v, f[v])[0]
        else:
            out[v] = float(f[v].mean())
    return out


def contrast_sets(ds, m: MB.StructuredModel, des: MB.Design, lo: dict[str, Any]) -> dict[str, list[dict]]:
    """The automatic contrasts of a longitudinal model: {family: [{id, label, weights {R column: w}, meta}]}."""
    out: dict[str, list[dict]] = {}
    col = {c: i for i, c in enumerate(des.columns)}
    p = len(des.columns)
    nonest = set(des.nonestimable)
    if m.wb:
        rows = []
        for j, d in enumerate(m.wb, 1):
            a, b = _wb_names(d)
            ca, cb = f"col:{a}", f"col:{b}"
            if ca not in col or cb not in col:
                raise Refused("l06.wb.inconsistent", f"{a} / {b} are not numeric main-effect columns")
            if ca in nonest or cb in nonest:
                raise Refused("l09.alias", f"{a} / {b}: aliased (not estimable) column")
            ea, eb = np.zeros(p), np.zeros(p)
            ea[col[ca]], eb[col[cb]] = 1.0, 1.0
            if d.get("param", "wb") == "wb":
                defs = (("within", ea), ("between", eb), ("contextual", eb - ea))
            else:
                defs = (("within", ea), ("between", ea + eb), ("contextual", eb))
            xn = ds.var(d["x"]).display_name
            for eff, L in defs:
                rows.append({"id": f"wb{j}.{eff}", "label": f"{xn}: {eff} effect", "weights": _weights(des, L),
                             "meta": {"decl": j, "x": d["x"], "effect": eff, "param": d.get("param", "wb")}})
        out["wb"] = rows
    if m.growth:
        g = m.growth
        time = g["time"]
        profiles = lo.get("profiles") or [default_profile(ds, m)]
        _check_profiles(ds, m, profiles)
        times = list(lo.get("times") or [])
        _check_times(ds, m, times, "prediction")
        times = [float(x) for x in dict.fromkeys(float(x) for x in times)]
        dts = list(lo.get("derivative_at") if lo.get("derivative_at") is not None else
                   ([g["origin"]] if g["form"] not in ("linear", "piecewise") and _in_range(ds, m, g["origin"]) else [])
                   + [x for x in times if g["form"] not in ("linear", "piecewise")])
        dts = [float(x) for x in dict.fromkeys(float(x) for x in dts)]
        _check_times(ds, m, dts, "derivative")
        slopes, curve, diffs = [], [], []
        f = _frame(ds, m)
        t_lo, t_hi = float(f[time].min()), float(f[time].max())
        for pi, prof in enumerate(profiles, 1):
            ptxt = _profile_text(ds, prof)
            if g["form"] in ("linear", "piecewise"):
                cuts = [t_lo] + list(g["knots"]) + [t_hi]
                for s in range(len(cuts) - 1):
                    mid = (cuts[s] + cuts[s + 1]) / 2
                    L = design_rows(ds, m, des, [{**prof, time: mid}], deriv=time)[0]
                    lab = ("slope" if g["form"] == "linear" else
                           f"slope on [{cuts[s]:g}, {cuts[s + 1]:g}]")
                    slopes.append({"id": f"slope.p{pi}.s{s + 1}", "label": f"{lab}, per 1 {g['units']} ({ptxt})",
                                   "weights": _weights(des, L), "meta": {"profile": pi, "segment": s + 1,
                                                                         "from": cuts[s], "to": cuts[s + 1]}})
                for ki, k in enumerate(g["knots"], 1):
                    L = (design_rows(ds, m, des, [{**prof, time: k}], deriv=time, side="right")[0]
                         - design_rows(ds, m, des, [{**prof, time: k}], deriv=time, side="left")[0])
                    slopes.append({"id": f"knot.p{pi}.k{ki}", "label": f"change in slope at {k:g} {g['units']} "
                                                                       f"({ptxt})",
                                   "weights": _weights(des, L), "meta": {"profile": pi, "knot": k}})
            for x in dts:
                at_knot = g["form"] == "piecewise" and any(abs(x - k) == 0 for k in g["knots"])
                for side in (("left", "right") if at_knot else ("right",)):
                    L = design_rows(ds, m, des, [{**prof, time: x}], deriv=time, side=side)[0]
                    sl = f" ({side}-hand)" if at_knot else ""
                    slopes.append({"id": f"deriv.p{pi}.t{x!r}{'.' + side if at_knot else ''}",
                                   "label": f"d mean / d {ds.var(time).display_name} at {x:g} {g['units']}{sl} "
                                            f"({ptxt})", "weights": _weights(des, L),
                                   "meta": {"profile": pi, "time": x, "side": side if at_knot else ""}})
            for x in times:
                L = design_rows(ds, m, des, [{**prof, time: x}])[0]
                curve.append({"id": f"curve.p{pi}.t{x!r}", "label": f"mean at {x:g} {g['units']} ({ptxt})",
                              "weights": _weights(des, L), "meta": {"profile": pi, "time": x}})
                if pi > 1:
                    L0 = design_rows(ds, m, des, [{**profiles[0], time: x}])[0]
                    diffs.append({"id": f"diff.p{pi}.t{x!r}", "label": f"({ptxt}) - ({_profile_text(ds, profiles[0])})"
                                                                       f" at {x:g} {g['units']}",
                                  "weights": _weights(des, L - L0), "meta": {"profile": pi, "time": x}})
        out["slopes"], out["curve"], out["diffs"] = slopes, curve, diffs
    for fam, rows in out.items():
        for r in rows:
            bad = [c for c, i in col.items() if c in nonest and des.r_names[i] in r["weights"]]
            r["nonestimable"] = bad
    return out


def _in_range(ds, m, x) -> bool:
    t = _frame(ds, m)[(m.growth or m.nonlinear)["time"]].astype(float)
    return float(t.min()) <= float(x) <= float(t.max())


CONTRAST_TABLES = {"wb": "Within-between and contextual effects", "slopes": "Growth: slopes and derivatives",
                   "curve": "Growth: fixed curve at declared times", "diffs": "Growth: profile differences at "
                                                                              "declared times"}
CONTRAST_NOTES = {
    "wb": "Within = effect of a person's deviation from their own mean (x - xbar_i); between = effect of the person "
          "mean; contextual = between - within. Explicit contrasts L b, SE sqrt(L V L') from the full fixed-effect "
          "covariance, df by the model's df method. Associations within and between persons, not causal effects.",
    "slopes": "Exact derivative of the fixed (population) curve, d mu/dt = L b with L = dx(t)/dt, at the declared "
              "times and profiles; piecewise segment slopes and the change in slope at each knot. SE sqrt(L V L').",
    "curve": "Fixed-effects (population-average for an identity link) curve at the declared times and profiles; the "
             "interval is a confidence interval for the mean (fixed-effect uncertainty), not a prediction interval.",
    "diffs": "Differences between declared profiles at the same time (explicit contrasts).",
}


# ---------------------------------------------------------------------------------------------- R scripts

def prelude_lines(m: MB.StructuredModel) -> list[str]:
    tfs = sorted({k.tf for t in m.fixed for k in t if LB.is_growth(k.tf)} |
                 {s.tf for b in m.random for s in b.slopes if LB.is_growth(s.tf)})
    return [f"{LB.r_def(tf)}   # growth basis {tf}" for tf in tfs]


def _dfm(m: MB.StructuredModel, eng: str) -> str:
    if m.inference == "z" or m.is_glmm or eng in ("gls", "lme", "nlme"):
        return "z"
    if eng == "mmrm":
        return "mmrm"
    return m.inference


def contrast_lines(ds, m: MB.StructuredModel, des: MB.Design, o: Any, eng: str) -> list[str]:
    from ..rbridge.codegen import r_num, r_str, r_vec

    sets = contrast_sets(ds, m, des, getattr(o, "long", {}) or {})
    L = [f"sx_dfm <- {r_str(_dfm(m, eng))}", "sx_long <- list()"]
    for fam, rows in sets.items():
        if not rows:
            continue
        ws = ", ".join(f"stats::setNames({r_vec([float(v) for v in r['weights'].values()])}, "
                       f"{r_vec(list(r['weights']))})" if r["weights"] else "stats::setNames(numeric(0), character(0))"
                       for r in rows)
        L += [f"sx_lcs <- list(id = {r_vec([r['id'] for r in rows])}, label = {r_vec([r['label'] for r in rows])}, "
              f"w = list({ws}))",
              f"sx_lt <- sx_lc_table(sx_lcs, {r_num(getattr(o, 'conf', 0.95))}, sx_beta, sx_V, sx_fit, sx_dfm)",
              f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table({r_str(CONTRAST_TABLES[fam])}, sx_lt, notes = "
              f"{r_str(CONTRAST_NOTES[fam] + ' df method: ' + _df_text(m, eng) + '.')})",
              f"sx_long[[{r_str(fam)}]] <- as.list(sx_lt)"]
    L.append("sx_vals$long <- sx_long")
    return L


def _df_text(m: MB.StructuredModel, eng: str) -> str:
    d = _dfm(m, eng)
    return {"z": "asymptotic Wald z", "mmrm": f"mmrm {'Kenward-Roger' if m.inference == 'kenward_roger' else 'Satterthwaite'} "
            "(mmrm::df_1d)", "satterthwaite": "Satterthwaite (lmerTest::contest1D)",
            "kenward_roger": "Kenward-Roger (lmerTest::contest1D)"}[d]


def trace_lines(ds, m: MB.StructuredModel, eng: str, n_subjects: int) -> list[str]:
    """Plot data from the same fit: observed traces with conditional (subject-specific) and fixed-only fitted values
    for the first n subjects (sorted ids)."""
    from ..rbridge.codegen import alias

    a = lambda v: alias(ds.var(v).alias)  # noqa: E731
    g = (m.growth or m.residual or m.nonlinear or {})
    subj, time = g.get("subject"), g.get("time")
    if not subj or not time:
        return []
    y = a(m.outcome)
    if eng == "lmer":
        cond = "as.numeric(stats::fitted(sx_fit))"
        fixed = "as.numeric(sx_mm[, names(sx_beta), drop = FALSE] %*% sx_beta)"
    elif eng == "lme":
        cond, fixed = "as.numeric(stats::fitted(sx_fit, level = 1))", "as.numeric(stats::fitted(sx_fit, level = 0))"
    elif eng == "nlme":
        cond, fixed = "as.numeric(stats::fitted(sx_fit, level = 1))", "as.numeric(stats::fitted(sx_fit, level = 0))"
    else:   # marginal models: no random effects
        cond = fixed = "as.numeric(stats::fitted(sx_fit))"
    return [
        "tryCatch({",
        f"  sx_sid <- as.character(sx_d${a(subj)}); sx_keep <- sx_sid %in% utils::head(sort(unique(sx_sid)), {int(n_subjects)}L)",
        f"  sx_tr <- data.frame(subject = sx_sid, time = as.numeric(sx_d${a(time)}), observed = as.numeric(sx_d${y}),",
        f"    conditional = {cond}, fixed_only = {fixed}, stringsAsFactors = FALSE)[sx_keep, ]",
        "  sx_tr <- sx_tr[order(sx_tr$subject, sx_tr$time), ]",
        "  sx_vals$traces <- as.list(sx_tr)",
        "}, error = function(e) sx_checks <<- c(sx_checks, paste0(\"Trace data not available: \", conditionMessage(e))))",
    ]


def build_script(ds, m: MB.StructuredModel, des: MB.Design, o: Any) -> str:
    """The complete R script for the nlme / mmrm engines (same result layout as the lme4 route)."""
    from ..rbridge.codegen import r_num, r_str, r_vec
    from . import mixed_struct as MS
    from .long_struct_r import LONG_R
    from .mixed_struct_r import STRUCT_R

    a = MS._a(ds)
    eng = m.selected_engine()
    L = prelude_lines(m)
    used = [a(v) for v in m.variables()]
    L += ["sx_refusal <- NULL", f"sx_used <- {r_vec(used)}", "sx_d <- sx_complete(dat, sx_used)",
          "sx_n_excl <- nrow(dat) - nrow(sx_d)", "sx_rows <- as.integer(rownames(sx_d))", "sx_checks <- character()"]
    if eng == "nlme":
        L += _nonlinear_lines(ds, m, o)
    else:
        L += _resid_lines(ds, m, des, o, eng)
    if getattr(o, "long", {}).get("traces", 12):
        L += trace_lines(ds, m, eng, int((getattr(o, "long", {}) or {}).get("traces", 12)))
    L += ["list(tables = sx_tabs, checks = sx_checks, n_used = nrow(sx_d), n_excluded = sx_n_excl, values = sx_vals)"]
    return STRUCT_R + LONG_R + "sx_main <- function() {\n  " + "\n  ".join("\n".join(L).split("\n")) + \
        "\n}\nsx_result <- sx_main()\n"


def _fit_table_lines(m: MB.StructuredModel, eng: str, label: str) -> list[str]:
    from ..rbridge.codegen import r_str

    return [
        "sx_ic_n <- nrow(sx_d)",
        f"sx_fit_tab <- data.frame(observations = nrow(sx_d), engine = {r_str(eng)}, family = \"gaussian\", "
        f"link = \"identity\", estimation = {r_str(label)}, logLik = as.numeric(sx_ll), parameters = sx_k,",
        "  AIC = stats::AIC(sx_fit), BIC = stats::BIC(sx_fit), BIC_n = sx_bic_n,",
        "  sigma2_residual = sx_sigma2, nb2_theta = NA_real_, gamma_shape = NA_real_, converged = isTRUE(sx_conv$converged),",
        "  max_abs_gradient = sx_conv$max_abs_gradient, hessian = sx_conv$hessian, singular = sx_sing,",
        "  optimizer = sx_conv$optimizer, stringsAsFactors = FALSE)",
        f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Model fit\", sx_fit_tab, notes = {r_str(_ic_note(eng))})",
    ]


def _ic_note(eng: str) -> str:
    if eng == "mmrm":
        return ("logLik of the fitted mmrm model. AIC / BIC from the fitted object (mmrm convention: k = covariance "
                "parameters for REML, covariance + fixed parameters for ML; BIC uses log(number of subjects)). Compare "
                "only models with the same likelihood (engine, ML vs REML, fixed effects for REML) on the same rows.")
    return ("logLik of the fitted nlme model. AIC / BIC from the fitted object (nlme convention: k = every likelihood "
            "parameter; REML BIC uses log(n - p)). Compare only models with the same likelihood on the same rows.")


def _inference_block(m: MB.StructuredModel, eng: str, o: Any) -> list[str]:
    from ..rbridge.codegen import r_num, r_str

    conf = r_num(getattr(o, "conf", 0.95))
    L = ["sx_est <- sx_beta[sx_expect]; sx_se <- rep(NA_real_, length(sx_expect)); sx_df <- rep(Inf, length(sx_expect))",
         "names(sx_se) <- names(sx_df) <- sx_expect",
         "sx_ok <- sx_expect[sx_expect %in% names(sx_beta)[!is.na(sx_beta)]]"]
    if eng == "mmrm" and m.inference in ("satterthwaite", "kenward_roger"):
        L += ["sx_ct <- summary(sx_fit)$coefficients",
              "sx_se[rownames(sx_ct)] <- sx_ct[, \"Std. Error\"]; sx_df[rownames(sx_ct)] <- sx_ct[, \"df\"]"]
    else:
        L.append("sx_se[sx_ok] <- sqrt(diag(sx_V)[sx_ok])")
    inf_txt = ("Wald z (asymptotic normal)" if _dfm(m, eng) == "z" else
               f"t with {'Kenward-Roger df and adjusted covariance' if m.inference == 'kenward_roger' else 'Satterthwaite df'} (mmrm)")
    L += [
        "sx_stat <- sx_est / sx_se",
        f"sx_crit <- ifelse(is.finite(sx_df), stats::qt(1 - (1 - {conf}) / 2, sx_df), stats::qnorm(1 - (1 - {conf}) / 2))",
        "sx_fx <- data.frame(column_id = sx_col_ids, term_id = sx_term_ids, term = sx_expect, estimate = as.numeric(sx_est),",
        "  se = as.numeric(sx_se), df = ifelse(is.finite(sx_df), sx_df, NA_real_), statistic = as.numeric(sx_stat),",
        "  p = sx_p_t(sx_stat, sx_df), log10_p = sx_log10p_t(sx_stat, sx_df),",
        "  ci_low = as.numeric(sx_est - sx_crit * sx_se), ci_high = as.numeric(sx_est + sx_crit * sx_se),",
        "  estimable = sx_expect %in% names(sx_beta)[!is.na(sx_beta)], stringsAsFactors = FALSE)",
        f"sx_tabs <- list(sx_table(\"Fixed effects\", sx_fx, notes = {r_str('Inference: ' + inf_txt + '. CI ' + str(round(getattr(o, 'conf', 0.95) * 100, 3)) + '% (identity link).')}))",
    ]
    return L


def _resid_lines(ds, m: MB.StructuredModel, des: MB.Design, o: Any, eng: str) -> list[str]:
    from ..rbridge.codegen import r_num, r_str, r_vec
    from . import mixed_struct as MS

    a = MS._a(ds)
    r = m.residual
    s = r["structure"]
    subj, tv = r["subject"], r["time"]
    reml = "TRUE" if m.method == "REML" else "FALSE"
    fixed_f, _ = MB.r_formula(m, a, {b.group: f"sx_g{j}" for j, b in enumerate(m.random, 1)})
    rhs_only = "~ " + fixed_f.split("~", 1)[1]
    expect = list(des.r_names)
    f = _frame(ds, m)
    tl = np.sort(f[tv].astype(float).unique())
    step = float(tl[1] - tl[0]) if len(tl) > 1 else 1.0
    L = [f"sx_d$sx_subj <- factor({MS._group_expr(ds, (subj,), 'sx_d')})",
         f"sx_d$sx_tval <- as.numeric(sx_d${a(tv)})",
         "sx_tlev <- sort(unique(sx_d$sx_tval))",
         "sx_d$sx_visit <- factor(paste0(\"occ\", match(sx_d$sx_tval, sx_tlev)), levels = paste0(\"occ\", seq_along(sx_tlev)))",
         f"sx_step <- {r_num(step)}",
         "sx_d$sx_occ <- as.integer(round((sx_d$sx_tval - sx_tlev[1]) / sx_step))",
         f"sx_fixed <- {fixed_f}", f"sx_rhs <- {rhs_only}",
         "sx_mm <- stats::model.matrix(sx_rhs, sx_d)",
         f"sx_expect <- {r_vec(expect)}",
         "if (!identical(colnames(sx_mm), sx_expect)) stop(paste0(\"Design round trip failed: R columns \", "
         "paste(colnames(sx_mm), collapse = \", \"), \" differ from the structured design \", paste(sx_expect, collapse = \", \")))",
         f"sx_col_ids <- {r_vec(des.columns)}", f"sx_term_ids <- {r_vec(des.term_ids)}"]
    for j, b in enumerate(m.random, 1):
        L.append(f"sx_d$sx_g{j} <- sx_d$sx_subj")
    if eng == "mmrm":
        cov = MMRM_COV[s]
        coord = "sx_tval" if s == "car1" else "sx_visit"
        meth = "Kenward-Roger" if m.inference == "kenward_roger" else "Satterthwaite"
        L += [f"sx_form <- stats::as.formula(paste(paste(deparse(sx_fixed, width.cutoff = 500L), collapse = \"\"), "
              f"\"+ {cov}({coord} | sx_subj)\"))",
              # mmrm's default optimizer sequence (L-BFGS-B first) with a tighter L-BFGS-B stopping rule (factr 1e5,
              # pgtol 0; default factr 1e7 stopped 3.2e-6 log-lik units short of the optimum on PF116 C7 us);
              # the optimizer actually used is recorded (Model fit: optimizer)
              f"sx_fit_fun <- function(d) mmrm::mmrm(sx_form, data = d, reml = {reml}, control = mmrm::mmrm_control("
              f"method = {r_str(meth)}, optimizer_control = list(factr = 1e5, pgtol = 0)))",
              "sx_fit <- sx_fit_fun(sx_d)",
              "sx_beta <- mmrm::component(sx_fit, \"beta_est\")",
              "sx_V <- as.matrix(if (" + ("TRUE" if m.inference == "kenward_roger" else "FALSE") +
              " && !is.null(sx_fit$beta_vcov_adj)) sx_fit$beta_vcov_adj else mmrm::component(sx_fit, \"beta_vcov\"))",
              "sx_G <- list(); sx_sigma2 <- NA_real_",
              "sx_S0 <- as.matrix(mmrm::VarCorr(sx_fit))",
              "sx_conv <- sx_conv_mmrm(sx_fit)",
              "sx_bic_n <- mmrm::component(sx_fit, \"n_subjects\")"]
        if s == "car1":
            L += ["sx_phi <- sx_S0[1, 2] / sx_S0[1, 1]",
                  "sx_S <- sx_S0[1, 1] * sx_phi^abs(outer(sx_tlev, sx_tlev, \"-\"))",
                  "sx_rpar <- data.frame(parameter = c(\"sigma2\", \"phi (correlation at 1 time unit)\"), "
                  "estimate = c(sx_S0[1, 1], sx_phi), stringsAsFactors = FALSE)"]
        else:
            L += ["sx_S <- sx_S0", "sx_rpar <- sx_rpar_discrete(sx_S, " + r_str(s) + ")"]
    elif eng == "gls":
        L += [f"sx_fit_fun <- function(d) nlme::gls(sx_fixed, data = d, weights = nlme::varIdent(form = ~ 1 | sx_visit), "
              f"method = {r_str(m.method)})",
              "sx_fit <- sx_fit_fun(sx_d)",
              "sx_beta <- stats::coef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit)); sx_G <- list()",
              "sx_sigma2 <- sx_fit$sigma^2",
              "sx_vr <- stats::coef(sx_fit$modelStruct$varStruct, unconstrained = FALSE, allCoef = TRUE)",
              "sx_S <- diag(sx_sigma2 * sx_vr[levels(sx_d$sx_visit)]^2, length(sx_tlev))",
              "sx_rpar <- data.frame(parameter = c(\"sigma2 (reference occasion)\", paste0(\"SD ratio \", "
              "levels(sx_d$sx_visit))), estimate = c(sx_sigma2, as.numeric(sx_vr[levels(sx_d$sx_visit)])), "
              "stringsAsFactors = FALSE)",
              "sx_conv <- sx_conv_nlme(sx_fit)", "sx_bic_n <- nrow(sx_d)"]
    else:  # lme
        b = m.random[0]
        # nlme does not evaluate function calls of the random formula in the formula's environment: growth-basis
        # slopes enter as prepared columns (sx_rs<k>) and the random-effect names are restored afterwards
        rcols, rnames = [], ["(Intercept)"]
        for k_, sl in enumerate(b.slopes, 1):
            if LB.is_growth(sl.tf):
                L.append(f"sx_d$sx_rs{k_} <- {MB._r_tok(sl, lambda v: 'sx_d$' + a(v))}")
                rcols.append(f"sx_rs{k_}")
            else:
                rcols.append(MB._r_tok(sl, a))
            rnames.append(MB._r_tok(sl, a))
        inner = " + ".join(["1"] + rcols)
        if b.slopes and not b.correlated:
            rf = f"list(sx_g1 = nlme::pdDiag(~ {inner}))"
        else:
            rf = f"~ {inner} | sx_g1"
        cor = ("nlme::corAR1(form = ~ sx_occ | sx_g1)" if s == "ar1" else "nlme::corCAR1(form = ~ sx_tval | sx_g1)")
        L += [f"sx_fit_fun <- function(d) nlme::lme(sx_fixed, data = d, random = {rf}, correlation = {cor}, "
              f"method = {r_str(m.method)})",
              "sx_fit <- sx_fit_fun(sx_d)",
              "sx_beta <- nlme::fixef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit))",
              "sx_Gm <- unclass(nlme::getVarCov(sx_fit)); sx_Gm <- matrix(as.numeric(sx_Gm), nrow(sx_Gm), "
              f"dimnames = list({r_vec(rnames)}, {r_vec(rnames)})); sx_G <- list(sx_Gm)",
              "sx_sigma2 <- sx_fit$sigma^2",
              "sx_phi <- as.numeric(stats::coef(sx_fit$modelStruct$corStruct, unconstrained = FALSE))",
              ("sx_S <- sx_sigma2 * sx_phi^abs(outer(seq_along(sx_tlev), seq_along(sx_tlev), \"-\"))" if s == "ar1" else
               "sx_S <- sx_sigma2 * sx_phi^abs(outer(sx_tlev, sx_tlev, \"-\"))"),
              "sx_rpar <- data.frame(parameter = c(\"sigma2\", " +
              ("\"phi (correlation between adjacent occasions)\"" if s == "ar1" else
               "\"phi (correlation at 1 time unit)\"") + "), estimate = c(sx_sigma2, sx_phi), stringsAsFactors = FALSE)",
              "sx_conv <- sx_conv_nlme(sx_fit)", "sx_bic_n <- nrow(sx_d) - " + ("length(sx_beta)" if m.method == "REML" else "0")]
    L += ["sx_ll <- stats::logLik(sx_fit); sx_k <- attr(sx_ll, \"df\")",
          "sx_sing <- if (length(sx_G)) sx_singular(sx_G) else FALSE",
          "dimnames(sx_S) <- list(paste0(\"occ\", seq_along(sx_tlev)), paste0(\"occ\", seq_along(sx_tlev)))",
          "sx_min_eig <- sx_pd_min_eig(sx_S)",
          "if (!is.finite(sx_min_eig) || sx_min_eig <= 1e-10 * max(abs(diag(sx_S)))) sx_checks <- c(sx_checks, paste0(\"The \","
          "  \"fitted residual covariance is not positive definite (minimum eigenvalue \", signif(sx_min_eig, 6), \") \","
          "  \"[l08.resid.not_pd]; inference is withheld.\"))",
          "if (!isTRUE(sx_conv$converged)) sx_checks <- c(sx_checks, paste0(\"Convergence: \", paste(c(\"not converged\", sx_conv$messages), collapse = \"; \")))",
          "if (sx_sing) sx_checks <- c(sx_checks, \"Boundary (singular) fit: a variance is near zero or a random-effect "
          "correlation near +/-1 [l02.singular]. The fitted model is reported unchanged.\")"]
    L += _inference_block(m, eng, o)
    L += ["if (any(grepl(\"l08.resid.not_pd\", sx_checks))) sx_fx[, c(\"se\", \"df\", \"statistic\", \"p\", \"log10_p\", \"ci_low\", \"ci_high\")] <- NA_real_"]
    label = f"exact likelihood ({m.method}); residual covariance {STRUCTURES[s]}"
    L += _fit_table_lines(m, eng, label)
    L += [
        "sx_blocks <- data.frame(id = " + r_vec([b.bid() for b in m.random]) + ", label = "
        + r_vec([b.group_text(lambda v: ds.var(v).display_name) for b in m.random]) + ", correlated = c("
        + ", ".join("TRUE" if b.correlated else "FALSE" for b in m.random) + "), stringsAsFactors = FALSE)",
        "if (length(sx_G)) sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Random effects (variance components)\", "
        "sx_vc_rows(sx_G, sx_blocks, NA_real_), notes = \"Random-effect covariance G of the subject block (separate "
        "from the residual covariance below).\")",
        "sx_occ_tab <- data.frame(occasion = paste0(\"occ\", seq_along(sx_tlev)), time = sx_tlev, "
        "subjects = as.integer(table(factor(sx_d$sx_visit, levels = paste0(\"occ\", seq_along(sx_tlev))))), "
        "stringsAsFactors = FALSE)",
        f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Residual covariance structure\", sx_rpar, notes = "
        f"{r_str('Structure: ' + STRUCTURES[s] + f' within {ds.var(subj).display_name}, occasions ordered by the declared time variable {ds.var(tv).display_name} (never by row order). Residual (within-subject) covariance only; random-effect covariance is reported separately.')})",
        "sx_Stab <- cbind(sx_occ_tab, as.data.frame(sx_S))",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Residual covariance matrix (by occasion)\", sx_Stab, notes = "
        "paste0(\"Fitted residual covariance between occasions (rows / columns occ1, occ2, ... in time order); \","
        "\"minimum eigenvalue \", signif(sx_min_eig, 6), \" (positive definite when > 0).\"))",
        "sx_re <- NULL",
        "sx_vals <- list(engine = " + r_str(eng) + ", beta = as.list(sx_beta), beta_names = I(names(sx_beta)),",
        "  V = unname(lapply(seq_len(nrow(sx_V)), function(i) I(as.numeric(sx_V[i, ])))), V_names = I(colnames(sx_V)),",
        "  G = lapply(sx_G, function(g) list(effects = I(colnames(g)), matrix = unname(lapply(seq_len(nrow(g)),",
        "    function(i) I(as.numeric(g[i, ])))))), sigma2 = sx_sigma2, theta = NA_real_, shape = NA_real_,",
        "  logLik = as.numeric(sx_ll), k = sx_k, rows = I(sx_rows), conv = sx_conv, ranef = NULL,",
        "  resid = list(structure = " + r_str(s) + ", engine = " + r_str(eng) + ", times = I(sx_tlev), "
        "matrix = unname(lapply(seq_len(nrow(sx_S)), function(i) I(as.numeric(sx_S[i, ])))), "
        "parameters = as.list(stats::setNames(sx_rpar$estimate, sx_rpar$parameter)), min_eig = sx_min_eig, "
        "subjects = nlevels(sx_d$sx_subj)))",
    ]
    L += contrast_lines(ds, m, des, o, eng)
    return L


def _nonlinear_lines(ds, m: MB.StructuredModel, o: Any) -> list[str]:
    from ..rbridge.codegen import r_num, r_str, r_vec
    from . import mixed_struct as MS

    a = MS._a(ds)
    nl = m.nonlinear
    pars = NONLINEAR[nl["model"]]
    y, tv = a(m.outcome), a(nl["time"])
    conf = r_num(getattr(o, "conf", 0.95))
    L = [f"sx_d$sx_subj <- factor({MS._group_expr(ds, (nl['subject'],), 'sx_d')})",
         f"sx_nlf <- {y} ~ {nl['model']}({tv}, {', '.join(pars)})",
         "sx_start <- stats::getInitial(sx_nlf, data = sx_d)",
         # convergence control (recorded deviation from nlme's defaults, found by the PF116 Lindstrom-Bates oracle:
         # the default tolerances stopped 5e-4 log-lik units short of the LB fixed point); PNLS step-halving failures
         # fall back to the looser PNLS tolerance 1e-4, recorded in Checks; the model is never changed
         f"sx_nlctl <- function(ptol) nlme::nlmeControl(tolerance = 1e-8, pnlsTol = ptol, msTol = 1e-10, maxIter = 500L, "
         "pnlsMaxIter = 100L, msMaxIter = 500L)",
         f"sx_fit_fun <- function(d, ptol = 1e-8) nlme::nlme(sx_nlf, data = d, fixed = {' + '.join(pars)} ~ 1, "
         f"random = Asym ~ 1 | sx_subj, start = sx_start, method = {r_str(m.method)}, control = sx_nlctl(ptol))",
         "sx_fit <- tryCatch(sx_fit_fun(sx_d), error = function(e) { if (!grepl(\"step halving\", conditionMessage(e))) stop(e)",
         "  sx_checks <<- c(sx_checks, paste0(\"PNLS tolerance 1e-8 failed (\", conditionMessage(e), \"); refitted with PNLS \",",
         "    \"tolerance 1e-4 (same model, start values and method).\")); sx_fit_fun(sx_d, 1e-4) })",
         "sx_beta <- nlme::fixef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit))",
         "sx_Gm <- matrix(as.numeric(nlme::pdMatrix(sx_fit$modelStruct$reStruct[[1]])) * sx_fit$sigma^2, 1, 1, "
         "dimnames = list(\"Asym\", \"Asym\")); sx_G <- list(sx_Gm)",
         "sx_sigma2 <- sx_fit$sigma^2",
         "sx_ll <- stats::logLik(sx_fit); sx_k <- attr(sx_ll, \"df\")",
         "sx_conv <- sx_conv_nlme(sx_fit); sx_sing <- sx_singular(sx_G)",
         "if (sx_sing) sx_checks <- c(sx_checks, \"Boundary (singular) fit: the asymptote variance is near zero "
         "[l02.singular]. The fitted model is reported unchanged.\")",
         "sx_se <- sqrt(diag(sx_V)); sx_stat <- sx_beta / sx_se",
         f"sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2)",
         f"sx_fx <- data.frame(column_id = paste0(\"nl:\", names(sx_beta)), term_id = paste0(\"nl:\", names(sx_beta)), "
         "term = names(sx_beta), estimate = as.numeric(sx_beta), se = as.numeric(sx_se), df = NA_real_, "
         "statistic = as.numeric(sx_stat), p = sx_p_t(sx_stat, rep(Inf, length(sx_stat))), "
         "log10_p = sx_log10p_t(sx_stat, rep(Inf, length(sx_stat))), "
         "ci_low = as.numeric(sx_beta - sx_crit * sx_se), ci_high = as.numeric(sx_beta + sx_crit * sx_se), "
         "estimable = TRUE, stringsAsFactors = FALSE)",
         f"sx_tabs <- list(sx_table(\"Fixed effects\", sx_fx, notes = {r_str('Nonlinear growth ' + nl['model'] + ' (nlme, ' + m.method + '): fixed parameters with Wald z inference; random effect on the asymptote only. Start values: stats::getInitial on the analysed rows.')}))",
         "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Start values (recorded)\", data.frame(parameter = names(sx_start), "
         "start = as.numeric(sx_start), stringsAsFactors = FALSE))",
         "sx_blocks <- data.frame(id = " + r_vec([m.random[0].bid()]) + ", label = "
         + r_vec([ds.var(nl["subject"]).display_name]) + ", correlated = TRUE, stringsAsFactors = FALSE)",
         "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Random effects (variance components)\", sx_vc_rows(sx_G, sx_blocks, "
         "sx_sigma2), notes = \"Random effect on the asymptote (Asym) per subject; '(residual)' is the residual variance.\")",
         "sx_bic_n <- nrow(sx_d)"]
    L += _fit_table_lines(m, "nlme", f"nlme {nl['model']} ({m.method}; Lindstrom-Bates)")
    L += ["sx_vals <- list(engine = \"nlme\", beta = as.list(sx_beta), beta_names = I(names(sx_beta)),",
          "  V = unname(lapply(seq_len(nrow(sx_V)), function(i) I(as.numeric(sx_V[i, ])))), V_names = I(colnames(sx_V)),",
          "  G = list(list(effects = I(\"Asym\"), matrix = list(I(as.numeric(sx_Gm[1, 1]))))), sigma2 = sx_sigma2,",
          "  theta = NA_real_, shape = NA_real_, logLik = as.numeric(sx_ll), k = sx_k, rows = I(sx_rows), conv = sx_conv,",
          "  ranef = NULL, start = as.list(sx_start))"]
    return L


# ------------------------------------------------------------------------------------- post-processing

def nonlinear_curve(model: str, beta: dict[str, float], t: float) -> tuple[float, np.ndarray, float, np.ndarray]:
    """(f, df/dbeta, f', df'/dbeta) of the fixed nonlinear curve at t (analytic)."""
    if model == "SSasymp":
        A, R0, lrc = beta["Asym"], beta["R0"], beta["lrc"]
        k = math.exp(lrc)
        e = math.exp(-k * t)
        f = A + (R0 - A) * e
        gf = np.array([1 - e, e, (R0 - A) * e * (-k * t)])
        d = -(R0 - A) * k * e
        gd = np.array([k * e, -k * e, -(R0 - A) * (k * e + k * e * (-k * t))])
        return f, gf, d, gd
    A, xm, sc = beta["Asym"], beta["xmid"], beta["scal"]
    z = math.exp((xm - t) / sc)
    f = A / (1 + z)
    gf = np.array([1 / (1 + z), -A * z / (sc * (1 + z) ** 2), A * z * (xm - t) / (sc ** 2 * (1 + z) ** 2)])
    # f' = A z / (sc (1 + z)^2)
    d = A * z / (sc * (1 + z) ** 2)
    dz_dxm, dz_dsc = z / sc, -z * (xm - t) / sc ** 2
    dd_dz = A / sc * ((1 + z) ** 2 - 2 * z * (1 + z)) / (1 + z) ** 4
    gd = np.array([z / (sc * (1 + z) ** 2), dd_dz * dz_dxm, dd_dz * dz_dsc - A * z / (sc ** 2 * (1 + z) ** 2)])
    return f, gf, d, gd


def _nonlinear_tables(ds, m, result, lo: dict[str, Any], conf: float) -> None:
    from scipy import stats as st

    from ..core.schema import Table

    nl = m.nonlinear
    fit = result.values.get("fit") or {}
    names = list(fit.get("beta_names") or [])
    if not names:
        return
    beta = {k: float(fit["beta"][k]) for k in names}
    V = np.array(fit["V"], float)
    order = list(NONLINEAR[nl["model"]])
    idx = [names.index(p) for p in order]
    V = V[np.ix_(idx, idx)]
    z = st.norm.ppf(1 - (1 - conf) / 2)
    rows_c, rows_d = [], []
    for x in lo.get("times") or []:
        f_, gf, d_, gd = nonlinear_curve(nl["model"], beta, float(x))
        for rows, est, g in ((rows_c, f_, gf), (rows_d, d_, gd)):
            se = float(math.sqrt(g @ V @ g))
            stat = est / se if se > 0 else float("nan")
            p = float(2 * st.norm.sf(abs(stat)))
            rows.append([f"t={float(x)!r}", float(x), float(est), se, None, float(stat), p,
                         float((math.log(2) + st.norm.logsf(abs(stat))) / math.log(10)), float(est - z * se),
                         float(est + z * se)])
    cols = ["contrast_id", "time", "estimate", "se", "df", "statistic", "p", "log10_p", "ci_low", "ci_high"]
    if rows_c:
        result.tables.append(Table("Growth: fixed curve at declared times", cols, rows_c,
                                   notes=f"Fixed (random effect = 0) {nl['model']} curve at the declared times "
                                         f"({nl['units']}); delta-method SE from the full covariance of the fixed "
                                         "parameters (analytic gradient), Wald z."))
        result.tables.append(Table("Growth: slopes and derivatives", cols, rows_d,
                                   notes="Exact derivative of the fixed nonlinear curve d f / d t at the declared times "
                                         "(analytic), delta-method SE, Wald z."))
    result.values.setdefault("long", {})["nonlinear"] = {"curve": rows_c, "derivative": rows_d, "columns": cols}


def post(result, ds, m: MB.StructuredModel, des: MB.Design, o: Any) -> None:
    """Typed longitudinal facts after the fit: specification, analysed schedule, WB sample record, plot data."""
    lo = getattr(o, "long", {}) or {}
    info: dict[str, Any] = result.values.setdefault("long", {}) or {}
    result.values["long"] = info
    info["spec"] = {"outcome": m.outcome, "growth": m.growth, "residual": m.residual, "wb": list(m.wb), "level2": [list(p) for p in m.level2],
                    "nonlinear": m.nonlinear, "engine": m.selected_engine(), "options": dict(lo)}
    f = _frame(ds, m)
    g = m.growth or m.residual or m.nonlinear
    if g:
        tv, sv = g["time"], g["subject"]
        t = f[tv].astype(float)
        per = f.groupby(f[sv].astype(str)).size()
        info["schedule"] = {"time": tv, "units": (m.growth or m.nonlinear or {}).get("units", ""),
                            "times": sorted(set(t.tolist())), "min": float(t.min()), "max": float(t.max()),
                            "subjects": int(per.size), "min_per_subject": int(per.min()),
                            "max_per_subject": int(per.max())}
    if m.wb:
        recs = []
        for d in m.wb:
            node = ds.lineage.node(d["between"])
            spec = ds.derived[d["between"]]
            elig = spec.params.get("eligible") or []
            x = ds.analysis_column(d["x"])
            from ..core.derive import eligible_mask

            em = eligible_mask(spec, ds.analysis_column, ds.raw.index)
            n_elig = int((em & x.notna() & ds.row_mask()).sum()) if em is not None else int(x.notna().sum())
            recs.append({"x": d["x"], "group": d["group"], "param": d.get("param", "wb"), "within": d.get("within"),
                         "between": d["between"], "between_op": spec.op, "weight": spec.params.get("weight"),
                         "eligible": elig, "n_eligible_observations": n_elig, "n_analysed": int(len(f)),
                         "sample_digest": node.sample_digest if node else ""})
        info["wb_record"] = recs
        info["wb_plot"] = _wb_plot_data(ds, m, f, result)
    if m.nonlinear:
        _nonlinear_tables(ds, m, result, lo, getattr(o, "conf", 0.95))
    if m.growth and result.values.get("fit"):
        info["curve_grid"] = _curve_grid(ds, m, des, result, lo)
    eq = equation(m, result, ds)
    if eq:
        result.values["equation"] = eq


def _curve_grid(ds, m: MB.StructuredModel, des: MB.Design, result, lo: dict[str, Any]) -> dict[str, Any]:
    fit = result.values["fit"]
    names = list(fit.get("beta_names") or [])
    beta = np.array([float(fit["beta"][n]) if fit["beta"].get(n) is not None else 0.0 for n in names])
    f = _frame(ds, m)
    time = m.growth["time"]
    grid = np.linspace(float(f[time].min()), float(f[time].max()), 41)
    profiles = lo.get("profiles") or [default_profile(ds, m)]
    out = []
    for pi, prof in enumerate(profiles, 1):
        X = design_rows(ds, m, des, [{**prof, time: float(x)} for x in grid])
        cols = [des.r_names.index(n) for n in names]
        mu = X[:, cols] @ beta
        out.append({"profile": pi, "label": _profile_text(ds, prof), "time": grid.tolist(), "fixed": mu.tolist()})
    return {"time": time, "units": m.growth["units"], "curves": out}


def _wb_plot_data(ds, m: MB.StructuredModel, f, result) -> list[dict[str, Any]]:
    """Within / between scatter data: person means (between) and within-person deviations, with the fitted within and
    between slopes from the same fit."""
    out = []
    fx = next((t for t in result.tables if t.name == "Within-between and contextual effects"), None)
    est = {}
    if fx is not None:
        i, e = fx.columns.index("contrast_id"), fx.columns.index("estimate")
        est = {r[i]: r[e] for r in fx.rows}
    for j, d in enumerate(m.wb, 1):
        g = d["group"]
        y = f[m.outcome].astype(float)
        xb = f[d["between"]].astype(float)
        gm_y = y.groupby(f[g].astype(str)).transform("mean")
        xw = f[d["within"]].astype(float) if d.get("param", "wb") == "wb" else \
            f[d["x"]].astype(float) - xb
        per = f.assign(_y=y, _xb=xb).groupby(f[g].astype(str)).agg(y_mean=("_y", "mean"), x_between=("_xb", "first"))
        out.append({"decl": j, "x": d["x"], "group": g,
                    "between": {"group": per.index.tolist(), "x": per["x_between"].tolist(),
                                "y_mean": per["y_mean"].tolist()},
                    "within": {"x": xw.tolist(), "y_dev": (y - gm_y).tolist()},
                    "slopes": {k: est.get(f"wb{j}.{k}") for k in ("within", "between", "contextual")}})
    return out


def equation(m: MB.StructuredModel, result, ds) -> str | None:
    disp = lambda v: ds.var(v).display_name  # noqa: E731
    if m.nonlinear:
        nl = m.nonlinear
        y, t, s = disp(m.outcome), disp(nl["time"]), disp(nl["subject"])
        core = ("(Asym + u[{s}]) + (R0 - Asym - u[{s}]) · exp(-exp(lrc) · {t})" if nl["model"] == "SSasymp"
                else "(Asym + u[{s}]) / (1 + exp((xmid - {t}) / scal))").format(s=s, t=t)
        return (f"E[{y} | u] = {core}\nu[{s}] ~ N(0, σ²_Asym); {y} | u ~ Normal(mean, σ²_e), independent "
                f"({nl['model']}, nlme {m.method})")
    if not m.residual:
        return None
    base = result.values.get("equation") or MB.equation(m, None, disp)
    lines = [ln for ln in base.split("\n") if not ln.startswith(disp(m.outcome) + " | u ~ Normal")]
    r = m.residual
    lines.append(f"{disp(m.outcome)} | u ~ Normal(mean, R_i) within {disp(r['subject'])}: R_i = "
                 f"{STRUCTURES[r['structure']]} over the occasions of {disp(r['time'])} (residual covariance, "
                 "separate from the random-effect covariance)")
    return "\n".join(lines)


# -------------------------------------------------------------------------------------- registration

def capabilities() -> dict:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    return {KIND: Capability(
        "L06", KIND, FeatureStatus.IMPLEMENTED_UNVERIFIED, "Mixed & longitudinal",
        design="repeated measures within subjects (declared subject and numeric time with units and origin)",
        roles={"outcome": "continuous (growth / covariance); binary / count for within-between GLMMs"},
        estimator="lme4 REML/ML (growth, within-between); mmrm REML/ML (residual covariance); nlme gls / lme / nlme",
        engine="R lme4 / lmerTest / mmrm / nlme / splines",
        inference="t with Satterthwaite or Kenward-Roger df (lmerTest, mmrm) or Wald z (nlme engines, GLMMs)",
        interval="Wald with the declared df",
        estimand="within, between and contextual effects; growth curve, slopes and derivatives at declared times; "
                 "residual covariance parameters",
        sample_policy="listwise complete cases on every model variable", alternatives=("two.sided",),
        packages=("lme4", "lmerTest", "mmrm", "nlme", "splines"),
        operations=_ops(ordinary=True, code=True), contract_id="CON-L06-L08",
        reference_candidates=("PF049", "PF051", "PF115", "PF116"),
        limitations=("residual covariance: Gaussian only", "nonlinear: SSasymp / SSlogis with a random asymptote only",
                     "nlme engines: Wald z inference"))}


def typed_body(result, cap: Any, opts: dict) -> dict:
    from .mixed_struct import typed_body as base

    body = base(result, cap, opts)
    lo = result.values.get("long") or {}
    blocks = {}
    for t in result.tables:
        if t.name in CONTRAST_TABLES.values():
            blocks[t.name] = [dict(zip(t.columns, r)) for r in t.rows]
    body["contrast"] = {"tables": blocks}
    body["descriptives"] = dict(body.get("descriptives") or {}, longitudinal_spec=lo.get("spec"),
                                schedule=lo.get("schedule"), wb_record=lo.get("wb_record"),
                                residual=(result.values.get("fit") or {}).get("resid"))
    return body


def typed_kinds() -> dict:
    from ..core.typed_result import TypedKind

    from .mixed_struct import PAGE_OPTIONS

    return {KIND: TypedKind(typed_body, {"estimand": ("quantity",)}, presentation_options=PAGE_OPTIONS)}


def run(session: Any, ds, m: MB.StructuredModel, opts: Any = None):
    """Fit a longitudinal structured model (the structured route with the L06-L08 extensions)."""
    from . import mixed_struct as MS

    res, raw = MS.run(session, ds, m, opts)
    return LB.readable_tables(res, _growth_tfs(m)), raw


def _growth_tfs(m: MB.StructuredModel) -> set[str]:
    return ({k.tf for t in m.fixed for k in t if LB.is_growth(k.tf)}
            | {s.tf for b in m.random for s in b.slopes if LB.is_growth(s.tf)})


def _spec_finalize(result: Any, ds, vars_: dict, opts: dict) -> Any:
    """Analysis Builder: readable growth-basis term labels (stored ids unchanged)."""
    try:
        m, _lo = _ctx_model(ds, vars_, opts)
    except Exception:  # noqa: BLE001 - a refused / failed request has no basis tables to relabel
        return result
    return LB.readable_tables(result, _growth_tfs(m))


def with_long(m: MB.StructuredModel, **kw: Any) -> MB.StructuredModel:
    return replace(m, **kw)


# ------------------------------------------------------------------------------- Analysis Builder spec

def _nums_text(s: Any) -> list[float]:
    out = []
    for part in str(s or "").replace(",", ";").split(";"):
        part = part.strip()
        if part:
            try:
                out.append(float(part))
            except ValueError:
                raise LongInputError(f"{part!r} is not a number") from None
    return out


def _ctx_model(ds, vars_: dict, opts: dict) -> tuple[MB.StructuredModel, dict[str, Any]]:
    y, t, s = vars_["outcome"][0], vars_["time"][0], vars_["subject"][0]
    origin = _nums_text(opts.get("origin"))
    resid = opts.get("residual") or None
    m = build(ds, y, time=t, units=str(opts.get("units") or ""), subject=s, form=opts["form"],
              origin=origin[0] if origin else None, knots=_nums_text(opts.get("knots")),
              covariates=list(vars_.get("covariates", [])), by=list(vars_.get("by", [])),
              random=opts["random"], residual=None if resid == "none" else resid, method=opts["method"],
              inference=opts["inference"])
    return m, {"times": _nums_text(opts.get("times")), "traces": 0}


def _spec_check(ds, vars_: dict, opts: dict) -> None:
    from .mixed_struct import StructOptions, validate

    m, lo = _ctx_model(ds, vars_, opts)
    _, des, _ = validate(ds, m, StructOptions(conf=opts["conf"], long=lo))
    contrast_sets(ds, m, des, lo)


def _spec_build(ctx: Any) -> str:
    from .mixed_struct import StructOptions, build_script, validate

    m, lo = _ctx_model(ctx.ds, ctx.vars, ctx.opts)
    o = StructOptions(conf=ctx.opts["conf"], long=lo, plots=False)
    _, des, _ = validate(ctx.ds, m, o)
    return build_script(ctx.ds, m, des, o)


def specs() -> list:
    from .framework import CONF, AnalysisSpec, Option, Slot

    return [AnalysisSpec(
        KIND, "Mixed & longitudinal", "Longitudinal growth / residual covariance model",
        "Growth model with an explicit time coding (linear, centred quadratic, continuous piecewise with declared "
        "knots, natural or B-spline), random subject effects and/or a Gaussian residual covariance structure (CS, "
        "AR(1), CAR(1), heterogeneous, Toeplitz, unstructured). Curve values and slopes at declared times. The full "
        "builder (within-between, nonlinear growth, profiles) is in Longitudinal Growth & Covariance.",
        [Slot("outcome", "Outcome", "continuous", 1, 1), Slot("time", "Time (numeric)", "continuous", 1, 1),
         Slot("subject", "Subject", "any", 1, 1), Slot("covariates", "Covariates", "any", 0, 10),
         Slot("by", "Time-varying effect of (interaction)", "any", 0, 2)],
        [Option("units", "Time units", "text", "", help="e.g. weeks (required)"),
         Option("form", "Growth form", "choice", "linear", list(FORMS.items())),
         Option("origin", "Time origin (blank: 0; quadratic: mean analysed time)", "text", ""),
         Option("knots", "Knots (piecewise / spline; separate with ;)", "text", ""),
         Option("random", "Random part on the subject", "choice", "intercept",
                [("intercept", "random intercept"), ("linear", "random intercept + linear time slope"),
                 ("all", "random intercept + every time column"), ("none", "none (residual structure only)")]),
         Option("residual", "Residual covariance", "choice", "none",
                [("none", "independent")] + list(STRUCTURES.items())),
         Option("method", "Estimation", "choice", "REML", [("REML", "REML"), ("ML", "ML")]),
         Option("inference", "Inference", "choice", "satterthwaite",
                [(k, v) for k, v in MB.INFERENCE.items()]),
         Option("times", "Curve values at times (separate with ;)", "text", ""), CONF],
        ["lme4", "lmerTest", "mmrm", "nlme"], _spec_build, check=_spec_check,
        missing_data="Complete cases on every model variable (listwise).", many_levels_ok=("subject",),
        finalize=_spec_finalize)]


# v1.6.0 (J): the model accounts for repeated rows per participant / cluster itself: no "rows are not independent" check
# (analysis.framework.independence_check), as for the agreement / mlmed routes.
from .framework import HANDLES_REPEATED as _HR  # noqa: E402

_HR.update({KIND})
