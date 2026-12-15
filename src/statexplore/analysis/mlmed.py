"""Multilevel mediation and moderation (v1.6.0 workstream G; requirement family M01-M05).

Pinned conventions: docs/v1.6.0/WS_MED_NOTES.md section 1 (written before this code), CONTRACTS.md section 6 and the
ROUTE_ROSTER.csv workstream G rows. In short:

- `mlmed_mediation` (M01-M04): 1-1-1, 2-1-1 and 2-2-1 regression-based mediation with level-specific estimands. X and M
  are decomposed (D04 definitions, recomputed on the analysed rows) in both equations; the within indirect effect is
  a_w b_w and the between indirect effect a_b b_b - a product of conflated coefficients is never formed
  (m01.conflated_levels). Random a / b paths use the joint stacked model (Bauer, Preacher & Gil 2006; nlme REML,
  varIdent by outcome): E[a_j b_j] = a b + sigma_ab. Intervals: cluster bootstrap (default; relabelled clusters,
  stored seed / index digest / replicate estimates, failures counted), joint Monte Carlo from the stacked model, or
  independent Monte Carlo draws for fixed-path separate equations (labelled). Moderated mediation (first or second
  stage) with conditional indirect effects at declared moderator values, the index of moderated mediation and
  contrasts, all from the same replicate.
- `mlmed_moderation` (M05): a structured mixed model (E's model_builder / mixed_struct, reused) with X x W and explicit
  conditional effects (L09 contrasts with the full fixed-effect covariance); the level of X and W is detected and
  labelled (within-level, cross-level, cluster-level).
- Every result lists the causal assumptions and calls the product an indirect ASSOCIATION unless the user declared
  identification assumptions; causal wording in a user's report note without that declaration is refused
  (m05.causal_language).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ..core.refusals import Flag, Refused, lookup
from ..core.schema import AnalysisResult, Status, Table
from ..rbridge.codegen import r_num, r_str, r_vec
from .framework import CONF, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot
from .mlmed_r import MLMED_R
from .route_refusals import RouteRefusal

KIND_MED = "mlmed_mediation"
KIND_MOD = "mlmed_moderation"
FAMILY = "Multilevel mediation & moderation"
DEFAULT_SEED = 20261215
MIN_CLUSTERS, WARN_CLUSTERS = 10, 30
MAX_INVALID = 0.05
# OWN-160-09: the random-path route (M01.med111.random_slopes.stacked) failed its predeclared PF117 calibration
# (tests/fixtures/v160/PF117_mlmed/calibration_results.json, run J:K5_111_rs): it ships as a typed refusal with that
# evidence. The implementation stays for developer verification (tests switch this flag on explicitly).
RANDOM_PATHS_VERIFIED = False

DESIGNS = (("111", "1-1-1 (X, M, Y at level 1)"), ("211", "2-1-1 (X at level 2; M, Y at level 1)"),
           ("221", "2-2-1 (X, M at level 2; Y at level 1)"))
INTERVALS = (("bootstrap", "Cluster bootstrap (percentile)"),
             ("mc_joint", "Joint Monte Carlo (stacked model)"),
             ("mc_independent", "Independent Monte Carlo (separate fixed-path equations)"))
ORDERS = (("x_m_y", "X before M before Y (declared)"), ("concurrent", "Measured at the same time"),
          ("m_before_x", "M measured before X"), ("y_before_m", "Y measured before M"))
IDENT = (("none", "None declared (indirect association)"),
         ("assumptions_declared", "Identification assumptions declared (listed with the result)"))

CAUSAL_WORDS = re.compile(
    r"\b(caus\w*|mediat\w*|effect of|effects of|leads? to|led to|results? in|resulted in|because of|due to|"
    r"explain\w*|mechanism\w*|impact\w*|influenc\w*|produc\w*|driv(?:e|es|en|ing))\b", re.IGNORECASE)

ASSUMPTIONS = (
    ("temporal_order", "Temporal order X -> M -> Y holds (X measured before M, M before Y)."),
    ("no_conf_xm", "No unmeasured confounding of the X-M relation at the level of each path."),
    ("no_conf_xy", "No unmeasured confounding of the X-Y relation at the level of each path."),
    ("no_conf_my", "No unmeasured confounding of the M-Y relation at the level of each path (not guaranteed even when "
                   "X is randomised)."),
    ("no_exposure_induced", "No confounder of M-Y that is itself affected by X (exposure-induced confounding)."),
    ("consistency_positivity", "Consistency and positivity of X and M values."),
    ("functional_form", "Linear additive equations; no X x M interaction unless modelled; correct random part."),
    ("manifest_means", "Between components are observed (manifest) cluster means; with small clusters they are "
                       "unreliable measures of the latent cluster means and the between paths are biased (latent "
                       "multilevel SEM is not offered in this version)."),
    ("level_specific", "Within- and between-level estimands answer different questions and do not transfer between "
                       "levels (ecological / atomistic fallacy)."),
)


def _n(v: Any) -> str:
    """A number inside stored text: through numfmt with the v1.4 text profile (storage never depends on display)."""
    from ..core import numfmt

    with numfmt.v14_profile():
        return numfmt.fmt_num(v)


def _flag(rid: str, detail: str = "") -> dict[str, Any]:
    return Flag(rid, detail).as_dict()


# --------------------------------------------------------------------------------------------- text guards

def causal_terms(text: str) -> list[str]:
    return sorted({m.group(0).lower() for m in CAUSAL_WORDS.finditer(text or "")})


def causal_guard(text: str, identification: str) -> None:
    """M05.refuse.causal_language: causal wording in a user's note / claim needs declared identification assumptions."""
    hits = causal_terms(text)
    if hits and identification != "assumptions_declared":
        raise RouteRefusal("m05.causal_language", f"causal wording found: {', '.join(hits)}")


def parse_values(text: str) -> list[float]:
    """Declared moderator values ('-1, 0, 1'); empty = defaults. Refused (m05.moderator_values) when not finite."""
    if not (text or "").strip():
        return []
    out = []
    for part in re.split(r"[,;]", text):
        p = part.strip()
        if not p:
            continue
        try:
            v = float(p)
        except ValueError:
            raise RouteRefusal("m05.moderator_values", f"{p!r} is not a number") from None
        if not math.isfinite(v):
            raise RouteRefusal("m05.moderator_values", f"{p!r} is not finite")
        out.append(v)
    if len(set(out)) != len(out):
        raise RouteRefusal("m05.moderator_values", "a value is repeated")
    return out


# --------------------------------------------------------------------------------------------- levels

def analysed_frame(ds, names: list[str]):
    return ds.analysis_frame(list(dict.fromkeys(names))).dropna()


def level_of(frame, var: str, cluster: str) -> str:
    """'L2' when the variable is exactly constant within every cluster on the analysed rows, else 'L1'."""
    k = frame.groupby(frame[cluster].astype(str), sort=False)[var].nunique(dropna=False)
    return "L2" if bool((k <= 1).all()) else "L1"


def _num(ds, frame, v: str) -> np.ndarray:
    return np.asarray(frame[v], dtype=float)


def _is_nonlinear(ds, frame, v: str) -> bool:
    var = ds.var(v)
    return bool(var.is_categorical or frame[v].nunique() <= 2)


# --------------------------------------------------------------------------------------------- mediation plan

@dataclass
class MedPlan:
    design: str
    paths: list[dict[str, str]]                 # [{level, a, b}]
    mterms: list[str]
    yterms: list[str]
    m_cluster: bool
    weight: str
    stage: str
    target_i: int                               # 1-based index into paths (0: no moderation)
    wlevel: str | None
    wuse: str | None
    int_of: str | None
    wvals: list[float]
    random: bool
    interval: str
    estimation: str                             # separate | stacked
    B: int
    R: int
    seed: int
    conf: float
    order: str
    identification: str
    levels: dict[str, str]
    n_obs: int
    n_clusters: int
    flags: list[dict[str, Any]] = field(default_factory=list)
    wvals_rule: str = "declared"

    def route_ids(self) -> list[str]:
        r = []
        if self.design == "111":
            if self.random:
                r.append("M01.med111.random_slopes.stacked")
            else:
                r += ["M01.med111.fixed.within", "M01.med111.fixed.between"]
        elif self.design == "211":
            r.append("M02.med211.between")
        else:
            r.append("M03.med221")
        r.append({"bootstrap": "M04.ci.cluster_bootstrap", "mc_joint": "M04.ci.mc_joint",
                  "mc_independent": "M04.ci.mc_independent_paths"}[self.interval])
        if self.stage != "none":
            r += [f"M04.modmed.{self.stage}_stage", "M04.cond_indirect.at_values", "M04.index_modmed"]
        r.append("M05.report.assumptions")
        return r

    def s_list_r(self) -> str:
        paths = ", ".join(f"list(level = {r_str(p['level'])}, a = {r_str(p['a'])}, b = {r_str(p['b'])})"
                          for p in self.paths)
        return (f"list(design = {r_str(self.design)}, paths = list({paths}), mterms = {r_vec(self.mterms)}, "
                f"yterms = {r_vec(self.yterms)}, m_cluster = {'TRUE' if self.m_cluster else 'FALSE'}, "
                f"weight = {r_str(self.weight)}, stage = {r_str(self.stage)}, target_i = {self.target_i}L, "
                f"wlevel = {r_str(self.wlevel or '')}, wuse = {r_str(self.wuse or '')}, int_of = {r_str(self.int_of or '')}, "
                f"wvals = {('c(' + ', '.join(r_num(v) for v in self.wvals) + ')') if self.wvals else 'numeric(0)'}, random = {'TRUE' if self.random else 'FALSE'})")


def equations(design: str, stage: str = "none", target: str = "within", wlevel: str | None = None) -> dict[str, Any]:
    """The pinned equations (WS_MED_NOTES 1.2 / 1.3): paths, M- and Y-equation terms and the moderation product.
    Used by `plan` and by the PF117 calibration driver (identical specification)."""
    if design == "111":
        paths = [{"level": "within", "a": "xw", "b": "mw"}, {"level": "between", "a": "xb", "b": "mb"}]
        mterms, yterms = ["xw", "xb"], ["mw", "mb", "xw", "xb"]
    elif design == "211":
        paths = [{"level": "between", "a": "x", "b": "mb"}]
        mterms, yterms = ["x"], ["mw", "mb", "x"]
    else:
        paths = [{"level": "between", "a": "x", "b": "m"}]
        mterms, yterms = ["x"], ["m", "x"]
    out = dict(paths=paths, mterms=mterms, yterms=yterms, target_i=0, wuse=None, int_of=None)
    if stage != "none":
        tgt = target if design == "111" else "between"
        ti = next(i for i, p in enumerate(paths, 1) if p["level"] == tgt)
        mains = ["ww", "wb"] if wlevel == "L1" else ["w"]
        p = paths[ti - 1]
        if stage == "first":
            out.update(int_of=p["a"], mterms=mterms + mains + ["int"])
        else:
            out.update(int_of=p["b"], yterms=yterms + mains + ["int"])
        out.update(target_i=ti, wuse="ww" if wlevel == "L1" else "w")
    return out


def plan(ds, vars_: dict[str, list[str]], opts: dict[str, Any]) -> MedPlan:
    """Every pre-fit rule of the mediation route (typed refusals before any computation)."""
    y, x, m, g = (vars_[k][0] for k in ("outcome", "predictor", "mediator", "cluster"))
    w = (vars_.get("moderator") or [None])[0]
    o = opts
    if o.get("estimand", "product") != "product":
        raise RouteRefusal("m04.nonlinear", "a natural indirect effect was requested")
    if o.get("decomposition", "within_between") != "within_between":
        raise RouteRefusal("m01.conflated_levels", "undecomposed X and M were requested")
    if o["order"] in ("m_before_x", "y_before_m"):
        raise RouteRefusal("m04.time_order", dict(ORDERS)[o["order"]])
    causal_guard(o.get("note", ""), o["identification"])
    names = [y, x, m, g] + ([w] if w else [])
    fr = analysed_frame(ds, names)
    for v in (y, m):
        if _is_nonlinear(ds, fr, v):
            raise RouteRefusal("m04.nonlinear", f"{ds.var(v).display_name} is not continuous")
    J = int(fr[g].astype(str).nunique())
    if J < MIN_CLUSTERS:
        raise RouteRefusal("m03.too_few_clusters", f"{J} clusters on the analysed rows")
    flags = []
    if J < WARN_CLUSTERS:
        flags.append(_flag("m03.few_clusters", f"{J} clusters"))
    if o["order"] == "concurrent":
        flags.append(_flag("m04.concurrent"))
    design = o["design"]
    lev = {"x": level_of(fr, x, g), "m": level_of(fr, m, g), "y": level_of(fr, y, g)}
    if lev["y"] != "L1":
        raise RouteRefusal("m01.no_within_variance", f"the outcome {ds.var(y).display_name} is constant within clusters")
    need = {"111": {"x": "L1", "m": "L1"}, "211": {"x": "L2", "m": "L1"}, "221": {"x": "L2", "m": "L2"}}[design]
    for k, want in need.items():
        v = {"x": x, "m": m}[k]
        if want == "L2" and lev[k] != "L2":
            raise RouteRefusal("l09.l2_varies_within", f"{ds.var(v).display_name} varies within clusters but is declared "
                                                      f"level 2 in the {design[0]}-{design[1]}-{design[2]} design")
        if want == "L1" and lev[k] != "L1":
            raise RouteRefusal("m01.no_within_variance", f"{ds.var(v).display_name} is constant within every cluster")
    random = o["paths"] == "random"
    interval = o["interval"]
    stage = o["stage"]
    if random:
        if not RANDOM_PATHS_VERIFIED:
            raise RouteRefusal("m01.random_slopes.unverified", "PF117 calibration J:K5_111_rs (30 clusters: interval "
                               "coverage 0.82 within / 0.80 between, 15.6 % of fits without a usable covariance)")
        if design != "111":
            raise RouteRefusal("m01.random_slopes.design", f"design {design}")
        if interval == "mc_independent":
            raise RouteRefusal("m01.random_slopes.separate_models", "independent draws need separate equations")
        if interval == "bootstrap":
            raise RouteRefusal("m01.random_slopes.bootstrap")
        if stage != "none":
            raise RouteRefusal("m04.modmed_random")
    if interval == "mc_joint" and design == "221":
        raise RouteRefusal("m03.mc_joint_unavailable")
    target_i, wlevel, wvals, rule = 0, None, [], "declared"
    if stage != "none":
        if w is None:
            raise AnalysisInputError("Moderated mediation: choose the moderator W.")
        target = o.get("target", "within") if design == "111" else "between"
        wlevel = level_of(fr, w, g)
        lev["w"] = wlevel
        if wlevel == "L1" and not (design == "111" and target == "within"):
            raise RouteRefusal("m04.moderator_level", f"{ds.var(w).display_name} varies within clusters and the "
                                                      f"moderated path is a between-level path")
        wvals = parse_values(o.get("w_values", ""))
        if not wvals:
            rule = "mean -1 SD, mean, mean +1 SD"
            wv = _num(ds, fr, w)
            if wlevel == "L2":
                cl = fr.assign(_w=wv).groupby(fr[g].astype(str), sort=False)["_w"].first().to_numpy()
                mu, sd = float(cl.mean()), float(cl.std(ddof=1))
                rule += " (over clusters, each cluster once)"
            else:
                within = wv - fr.assign(_w=wv).groupby(fr[g].astype(str), sort=False)["_w"].transform("mean").to_numpy()
                mu, sd = 0.0, float(np.std(within, ddof=1))
                rule = "-1 SD, 0, +1 SD of the within-cluster deviation W_w"
            wvals = [mu - sd, mu, mu + sd]
    elif w is not None:
        raise AnalysisInputError("A moderator was chosen without a moderation stage: choose 'first stage' or "
                                 "'second stage', or remove the moderator.")
    eq = equations(design, stage, o.get("target", "within"), wlevel)
    paths, mterms, yterms, target_i, wuse, int_of = (eq[k] for k in ("paths", "mterms", "yterms", "target_i", "wuse",
                                                                      "int_of"))
    _rank_check(fr, {"y": y, "x": x, "m": m, "g": g, "w": w}, design, mterms, yterms, int_of, wuse, wlevel)
    estimation = "stacked" if (random or interval == "mc_joint") else "separate"
    return MedPlan(design=design, paths=paths, mterms=mterms, yterms=yterms, m_cluster=design == "221",
                   weight=o.get("weight", "cluster"), stage=stage, target_i=target_i, wlevel=wlevel, wuse=wuse,
                   int_of=int_of, wvals=wvals, random=random, interval=interval, estimation=estimation,
                   B=int(o["B"]), R=int(o["R"]), seed=int(o["seed"]), conf=float(o["conf"]), order=o["order"],
                   identification=o["identification"], levels=lev, n_obs=len(fr), n_clusters=J, flags=flags,
                   wvals_rule=rule)


def _rank_check(fr, names: dict[str, Any], design: str, mterms: list[str], yterms: list[str], int_of, wuse,
                wlevel) -> None:
    """M03 adverse (collinearity): the fixed designs of both equations must have full column rank on the analysed rows
    (decomposed exactly as the R script does; 2-2-1 a path on the cluster rows). A rank-deficient design would make R
    drop a path silently, so it is refused before any fit (m03.collinear_paths)."""
    import pandas as pd

    g = fr[names["g"]].astype(str).to_numpy()
    cols: dict[str, np.ndarray] = {}
    for k in ("x", "m", "w"):
        if names.get(k) is None:
            continue
        v = np.asarray(fr[names[k]], float)
        gm = pd.Series(v).groupby(g).transform("mean").to_numpy()
        cols[k] = v
        cols[k + "w"] = v - gm
        cols[k + "b"] = gm - pd.Series(v).groupby(g).mean().mean()
    if int_of:
        cols["int"] = cols[int_of] * cols[wuse]

    def rank_ok(X: np.ndarray) -> bool:
        sv = np.linalg.svd(X / np.maximum(np.linalg.norm(X, axis=0), 1e-300), compute_uv=False)
        return bool(sv.min() > 1e-7 * sv.max())

    Xy = np.column_stack([np.ones(len(g))] + [cols[t] for t in yterms])
    if design == "221":
        first = pd.Series(np.arange(len(g))).groupby(g).first().to_numpy()
        Xm = np.column_stack([np.ones(len(first))] + [cols[t][first] for t in mterms])
    else:
        Xm = np.column_stack([np.ones(len(g))] + [cols[t] for t in mterms])
    for eq, X, terms in (("M", Xm, mterms), ("Y", Xy, yterms)):
        if not rank_ok(X):
            raise RouteRefusal("m03.collinear_paths", f"the {eq} equation's terms {', '.join(terms)} are collinear "
                                                      "on the analysed rows")


# --------------------------------------------------------------------------------------------- mediation R body

def _med_check(ds, vars_, opts) -> None:
    plan(ds, vars_, opts)


def build_mediation(ctx: Ctx) -> str:
    P = plan(ctx.ds, ctx.vars, ctx.opts)
    al = {k: ctx.one(k) for k in ("outcome", "predictor", "mediator", "cluster")}
    w = ctx.aliases("moderator")
    used = [al["outcome"], al["predictor"], al["mediator"], al["cluster"]] + w
    cols = [f"y = as.numeric(sx_d0${al['outcome']})", f"x = as.numeric(sx_d0${al['predictor']})",
            f"m = as.numeric(sx_d0${al['mediator']})", f"g = as.character(sx_d0${al['cluster']})"]
    if w:
        cols.append(f"w = as.numeric(sx_d0${w[0]})")
    L = [
        f"sx_S <- {P.s_list_r()}",
        f"sx_conf <- {r_num(P.conf)}",
        f"sx_d0 <- sx_complete(dat, {r_vec(used)})",
        f"sx_raw <- data.frame({', '.join(cols)}, stringsAsFactors = FALSE)",
        "sx_n_excl <- nrow(dat) - nrow(sx_raw)",
        "sx_d <- sx_mm_prep(sx_raw, sx_S)",
        "sx_sizes <- as.integer(table(sx_d$g)); sx_J <- length(sx_sizes)",
        "sx_checks <- character(); sx_vc <- NULL; sx_rand <- NULL; sx_sab <- 0",
    ]
    if P.estimation == "separate":
        L += [
            "sx_f <- sx_mm_fit_sep(sx_d, sx_S, lmerTest::lmer)",
            "sx_cm <- sx_mm_coef(sx_f$m); sx_cy <- sx_mm_coef(sx_f$y)",
            "sx_paths <- rbind(sx_mm_path_rows(sx_f$m, \"M\", sx_S, sx_conf), sx_mm_path_rows(sx_f$y, \"Y\", sx_S, sx_conf))",
            "sx_vcr <- function(f, eq) if (inherits(f, \"lm\")) data.frame(equation = eq, component = \"residual (cluster "
            "level)\", sd = summary(f)$sigma, stringsAsFactors = FALSE) else { v <- as.data.frame(lme4::VarCorr(f)); "
            "data.frame(equation = eq, component = ifelse(v$grp == \"Residual\", \"residual\", \"cluster intercept\"), "
            "sd = v$sdcor, stringsAsFactors = FALSE) }",
            "sx_vc <- rbind(sx_vcr(sx_f$m, \"M\"), sx_vcr(sx_f$y, \"Y\"))",
            "for (sx_k in c(\"m\", \"y\")) if (inherits(sx_f[[sx_k]], \"merMod\") && lme4::isSingular(sx_f[[sx_k]])) "
            "sx_checks <- c(sx_checks, paste0(\"boundary (singular) fit of the \", toupper(sx_k), \" equation: the cluster "
            "intercept variance is estimated at 0 (reported unchanged).\"))",
        ]
    else:
        L += [
            "sx_f <- sx_mm_fit_stack(sx_d, sx_S)",
            "sx_b <- nlme::fixef(sx_f); sx_sp <- sx_mm_split_stack(sx_b); sx_cm <- sx_sp$m; sx_cy <- sx_sp$y",
            "sx_pr <- sx_mm_path_rows(sx_f, \"joint\", sx_S, sx_conf)",
            "sx_pr$equation <- ifelse(startsWith(sx_pr$term, \"M_\"), \"M\", \"Y\")",
            "sx_pr$term <- sub(\"^[MY]_\", \"\", sx_pr$term); sx_pr$term[sx_pr$term == \"1\"] <- \"(Intercept)\"",
            "sx_paths <- sx_pr",
            "sx_G <- sx_mm_G(sx_f)",
            "sx_vf <- stats::coef(sx_f$modelStruct$varStruct, unconstrained = FALSE, allCoef = TRUE)",
            "sx_vc <- data.frame(equation = c(\"M\", \"Y\", \"M\", \"Y\"), component = c(\"cluster intercept\", \"cluster "
            "intercept\", \"residual\", \"residual\"), sd = c(sqrt(sx_G[\"M_1\", \"M_1\"]), sqrt(sx_G[\"Y_1\", \"Y_1\"]), "
            "sx_f$sigma * sx_vf[\"M\"], sx_f$sigma * sx_vf[\"Y\"]), stringsAsFactors = FALSE)",
            "sx_vc$note <- c(\"independent of the Y intercept and of the paths\", \"independent of the M intercept and of "
            "the paths\", \"\", \"\")",
        ]
        if P.random:
            L += [
                "sx_sab <- sx_G[\"M_xw\", \"Y_mw\"]",
                "sx_rand <- data.frame(quantity = c(\"a_w (mean within a path)\", \"b_w (mean within b path)\", \"SD of a_j\", "
                "\"SD of b_j\", \"correlation of a_j and b_j\", \"sigma_ab = Cov(a_j, b_j)\", \"a_w * b_w\", \"E[a_j b_j] = a_w b_w + "
                "sigma_ab\"), estimate = c(sx_cm[[\"xw\"]], sx_cy[[\"mw\"]], sqrt(sx_G[\"M_xw\", \"M_xw\"]), "
                "sqrt(sx_G[\"Y_mw\", \"Y_mw\"]), sx_sab / sqrt(sx_G[\"M_xw\", \"M_xw\"] * sx_G[\"Y_mw\", \"Y_mw\"]), sx_sab, "
                "sx_cm[[\"xw\"]] * sx_cy[[\"mw\"]], sx_cm[[\"xw\"]] * sx_cy[[\"mw\"]] + sx_sab), stringsAsFactors = FALSE)",
            ]
    L += ["sx_q <- sx_mm_quant(sx_cm, sx_cy, sx_S, sx_sab)",
          "sx_ci <- matrix(NA_real_, length(sx_q), 2, dimnames = list(names(sx_q), NULL))",
          "sx_iv <- list(method = " + r_str(P.interval) + ")"]
    if P.interval == "bootstrap":
        L += [
            f"sx_bt <- sx_mm_boot(sx_raw, sx_S, {P.B}L, {P.seed}L, names(sx_q))",
            "sx_bad <- sx_bt$status %in% c(\"error\", \"convergence\")",
            "sx_iv <- c(sx_iv, list(B = nrow(sx_bt$Q), valid = sum(!sx_bad), invalid_error = sum(sx_bt$status == \"error\"),",
            "  invalid_convergence = sum(sx_bt$status == \"convergence\"), singular = sum(sx_bt$status == \"singular\"),",
            f"  seed = {P.seed}L, rng = \"L'Ecuyer-CMRG\", J = sx_bt$J, index_sha256 = sx_bt$sha, invalid_ids = I(which(sx_bad)),",
            "  replicates = lapply(as.data.frame(sx_bt$Q), I)))",
            f"if (mean(sx_bad) > {MAX_INVALID}) sx_iv$withheld <- \"m04.unstable_bootstrap\" else "
            "sx_ci <- sx_mm_pct(sx_bt$Q[!sx_bad, , drop = FALSE], sx_conf)",
        ]
    elif P.interval == "mc_independent":
        L += [
            f"sx_Q <- sx_mm_mc_indep(sx_f, sx_S, {P.R}L, {P.seed}L, names(sx_q))",
            "sx_ci <- sx_mm_pct(sx_Q, sx_conf)",
            f"sx_iv <- c(sx_iv, list(R = nrow(sx_Q), seed = {P.seed}L, rng = \"L'Ecuyer-CMRG\", order = \"M-equation draws, "
            "then Y-equation draws (fixed effects in model order)\", justification = \"estimates of different equations of a "
            "correctly specified recursive model are asymptotically independent\", mean_m = I(unname(sx_cm)), "
            "mean_y = I(unname(sx_cy)), names_m = I(names(sx_cm)), names_y = I(names(sx_cy)), "
            "vcov_m = I(as.vector(as.matrix(stats::vcov(sx_f$m)))), vcov_y = I(as.vector(as.matrix(stats::vcov(sx_f$y))))))",
        ]
    else:  # mc_joint
        L += [f"sx_Q <- sx_mm_mc_joint(sx_f, sx_S, {P.R}L, {P.seed}L, names(sx_q))",
              "if (is.null(sx_Q)) sx_iv$withheld <- \"m04.mc_cov_unavailable\" else sx_ci <- sx_mm_pct(sx_Q, sx_conf)"]
        if P.random:
            L += ["if (!is.character(sx_f$apVar)) { sx_iv$sab_check <- c(app = sx_sab, natural = "
                  "sx_mm_sab_of(attr(sx_f$apVar, \"Pars\"))); sx_iv$var_pars <- I(unname(attr(sx_f$apVar, \"Pars\"))); "
                  "sx_iv$var_cov <- I(as.vector(sx_f$apVar)); sx_iv$var_names <- I(names(attr(sx_f$apVar, \"Pars\"))) }"]
        L += [
            f"sx_iv <- c(sx_iv, list(R = {P.R}L, seed = {P.seed}L, rng = \"L'Ecuyer-CMRG\", order = \"fixed effects (stacked "
            "order), then variance parameters (nlme natural parametrisation)\", justification = \"joint draws of all "
            "fixed effects from the stacked model's covariance; variance parameters drawn independently (asymptotic "
            "block-diagonality of fixed and covariance parameters in (RE)ML)\", mean_b = I(unname(sx_b)), "
            "names_b = I(names(sx_b)), vcov_b = I(as.vector(as.matrix(stats::vcov(sx_f))))))",
        ]
    L += [
        "sx_qt <- data.frame(quantity = names(sx_q), estimate = unname(sx_q), ci_low = sx_ci[, 1], ci_high = sx_ci[, 2], "
        "stringsAsFactors = FALSE, row.names = NULL)",
        "sx_tabs <- list(sx_table(\"Path coefficients\", sx_paths, notes = \"Level-specific paths of the two equations "
        "(xw / mw: within-cluster components, xb / mb: between components = cluster mean - mean of cluster means; x / m "
        "without suffix: level-2 variables).\"),",
        "  sx_table(\"Indirect estimates (raw)\", sx_qt, notes = \"Unrounded quantities; the labelled table follows.\"),",
        "  sx_table(\"Variance components\", sx_vc))",
        "if (!is.null(sx_rand)) sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Random path covariance\", sx_rand, notes = "
        "\"E[a_j b_j] = E[a_j] E[b_j] + Cov(a_j, b_j): the average within indirect effect includes the covariance of the "
        "random paths (joint stacked model).\")",
        "sx_result <- list(tables = sx_tabs, n_used = nrow(sx_d), n_excluded = sx_n_excl, checks = I(sx_checks),",
        "  values = list(mlmed = list(design = sx_S$design, n_obs = nrow(sx_d), n_clusters = sx_J,",
        "    cluster_sizes = list(min = min(sx_sizes), median = stats::median(sx_sizes), max = max(sx_sizes)),",
        "    quantities = as.list(sx_q), ci_low = as.list(sx_ci[, 1]), ci_high = as.list(sx_ci[, 2]), interval = sx_iv,",
        "    cm = as.list(sx_cm), cy = as.list(sx_cy), sab = sx_sab, wvals = I(sx_S$wvals))))",
    ]
    body = "sx_mm_main <- function() {\n  " + "\n  ".join(L) + "\n  sx_result\n}\nsx_result <- sx_mm_main()\n"
    return MLMED_R + body


# --------------------------------------------------------------------------------------------- mediation finalize

def quantity_label(q: str, P: dict[str, Any]) -> tuple[str, str, Any]:
    """(level, estimand text, w) of a stored quantity name."""
    design, stage = P["design"], P["stage"]
    tgt = P.get("target_level")
    wv = P.get("wvals") or []
    if q.startswith("ind."):
        lvl = q[4:]
        if design == "111":
            txt = ("a_w b_w + sigma_ab (E[a_j b_j], joint stacked model)" if (P["random"] and lvl == "within")
                   else "a_w b_w" if lvl == "within" else "a_b b_b")
        elif design == "211":
            txt = "a b_between (X level 2 -> between component of M -> Y)"
        else:
            txt = "a b (cluster-level X -> cluster-level M -> Y)"
        if stage != "none" and lvl == tgt:
            txt += " at W = 0"
        return lvl, txt, None
    if q.startswith("cond."):
        k = int(q.split(".")[1])
        return tgt, ("(a + a3 w) b" if stage == "first" else "a (b + b3 w)") + " (conditional indirect)", wv[k - 1]
    if q == "index":
        return tgt, ("a3 b" if stage == "first" else "a b3") + " (index of moderated mediation)", None
    if q.startswith("contrast."):
        k = int(q.split(".")[1])
        return tgt, f"conditional indirect at W = {_n(wv[k])} minus at W = {_n(wv[k - 1])}", None
    return "", q, None


def verify_aligned(iv: dict[str, Any]) -> None:
    """M04.refuse.unaligned_draws: every replicate column must come from the same B replicates (one row per replicate,
    identical length and invalid set). Tampered / unaligned stored draws are refused."""
    reps = iv.get("replicates")
    if not isinstance(reps, dict):
        return
    lens = {k: len(v) if isinstance(v, list) else 1 for k, v in reps.items()}
    B = iv.get("B")
    if len(set(lens.values())) > 1 or (B is not None and set(lens.values()) != {B}):
        raise RouteRefusal("m04.unaligned_draws", f"replicate columns have lengths {lens} (B = {B})")
    bad = set(iv.get("invalid_ids") or [])
    for k, v in reps.items():
        miss = {i + 1 for i, x in enumerate(v) if x is None}
        if not miss <= bad:
            raise RouteRefusal("m04.unaligned_draws", f"column {k!r} is missing replicates that are not invalid")


def assumptions_rows(identification: str, order: str) -> list[list[Any]]:
    st = "declared by the user (not verifiable from the data)" if identification == "assumptions_declared" else \
        "not declared - required for a causal reading"
    rows = []
    for k, text in ASSUMPTIONS:
        s = st
        if k == "temporal_order":
            s = {"x_m_y": "declared by the user", "concurrent": "NOT established (measured at the same time)"}.get(order, st)
        if k in ("manifest_means", "level_specific", "functional_form"):
            s = "property of this estimator"
        rows.append([k, text, s])
    return rows


def finalize_mediation(result: AnalysisResult, P: MedPlan | None = None) -> AnalysisResult:
    sup = result.values.get("supplement") or {}
    mm = sup.get("mlmed") if isinstance(sup, dict) else None
    opts = (result.inputs or {}).get("options") or {}
    if not isinstance(mm, dict):
        return result
    q = mm.get("quantities") or {}
    iv = mm.get("interval") or {}
    if isinstance(iv.get("replicates"), dict):
        iv["replicates"] = {k: (v if isinstance(v, list) else [v]) for k, v in iv["replicates"].items()}
    if isinstance(iv.get("invalid_ids"), int):
        iv["invalid_ids"] = [iv["invalid_ids"]]
    try:
        verify_aligned(iv)
    except Refused as e:
        result.status = Status.INVALID
        result.values["refusal"] = e.as_dict()
        result.messages.insert(0, e.text())
        return result
    info = {"design": mm.get("design"), "stage": opts.get("stage", "none"), "random": opts.get("paths") == "random",
            "target_level": (opts.get("target", "within") if mm.get("design") == "111" else "between")
            if opts.get("stage", "none") != "none" else None,
            "wvals": mm.get("wvals") if isinstance(mm.get("wvals"), list) else
            ([mm["wvals"]] if mm.get("wvals") is not None else [])}
    mm["wvals"] = info["wvals"]
    lo, hi = mm.get("ci_low") or {}, mm.get("ci_high") or {}
    method = {"bootstrap": "cluster bootstrap percentile", "mc_joint": "joint Monte Carlo percentile",
              "mc_independent": "independent Monte Carlo percentile (separate fixed-path equations)"}[iv.get("method")]
    withheld = iv.get("withheld")
    rows = []
    for name, est in q.items():
        lvl, txt, wv = quantity_label(name, info)
        a, b = lo.get(name), hi.get(name)
        if withheld:
            a = b = None
        rows.append([name, lvl, txt, wv, est, a, b, method if not withheld else f"withheld [{withheld}]"])
    word = "indirect effect under the declared assumptions" if opts.get("identification") == "assumptions_declared" \
        else "indirect association"
    tab = Table("Level-specific indirect estimates",
                ["quantity", "level", "estimand", "w", "estimate", "ci_low", "ci_high", "interval"], rows,
                notes=(f"Each row is a level-specific {word}; within and between products are never mixed. "
                       f"Interval: {method}, confidence level {opts.get('conf', 0.95)}."))
    result.tables.insert(0, tab)
    if iv.get("method") == "bootstrap":
        result.tables.append(Table("Bootstrap replicates", ["attempted", "valid", "invalid_error",
                                                             "invalid_convergence", "singular_kept", "seed", "index_sha256"],
                                   [[iv.get("B"), iv.get("valid"), iv.get("invalid_error"), iv.get("invalid_convergence"),
                                     iv.get("singular"), iv.get("seed"), iv.get("index_sha256")]],
                                   notes="Cluster bootstrap: clusters resampled with replacement and relabelled; invalid "
                                         "replicates are counted, never redrawn, and excluded; singular fits are kept "
                                         "and counted. Coverage claims never use valid replicates only."))
    else:
        result.tables.append(Table("Monte Carlo draws", ["draws", "seed", "rng", "draw order", "justification"],
                                   [[iv.get("R"), iv.get("seed"), iv.get("rng"), iv.get("order"),
                                     iv.get("justification")]]))
    result.tables.append(Table("Mediation design", ["item", "value"], design_rows(mm, opts)))
    result.tables.append(Table("Assumptions", ["id", "assumption", "status"],
                               assumptions_rows(opts.get("identification", "none"), opts.get("order", "x_m_y")),
                               notes="Observational association is not causal mediation. The indirect estimate is "
                                     "causal only under all assumptions above."))
    if P is not None:   # the fitted specification (used by 'Your analysis in R' and the workspace)
        mm["plan"] = {"paths": P.paths, "mterms": P.mterms, "yterms": P.yterms, "m_cluster": P.m_cluster,
                      "weight": P.weight, "stage": P.stage, "target_i": P.target_i, "wlevel": P.wlevel,
                      "wuse": P.wuse, "int_of": P.int_of, "random": P.random, "estimation": P.estimation,
                      "interval": P.interval, "B": P.B, "R": P.R, "seed": P.seed, "levels": P.levels}
    result.values["mlmed"] = mm
    result.values["routes"] = P.route_ids() if P else []
    flags = list(P.flags) if P else []
    if withheld:
        rec = Refused(withheld, f"{iv.get('invalid_error', 0)} errors and {iv.get('invalid_convergence', 0)} "
                                f"non-converged of {iv.get('B')} replicates" if withheld == "m04.unstable_bootstrap"
                      else "apVar is not positive definite").as_dict()
        result.values["interval_refusal"] = rec
        result.messages.append(f"Check: interval withheld: {rec['reason']} [{rec['id']}]. Supported alternative: "
                               f"{rec['alternative']}")
    for fl in flags:
        result.messages.append(f"Check: {fl['reason']}{': ' + fl['detail'] if fl.get('detail') else ''} [{fl['id']}]")
    result.values["flags"] = flags
    if (flags or withheld) and result.status is Status.OK:
        result.status = Status.WARNING
    if result.status in (Status.OK, Status.WARNING):
        result.values["interpretation"] = interpretation(result)
    return result


def design_rows(mm: dict[str, Any], opts: dict[str, Any]) -> list[list[Any]]:
    d = mm.get("design")
    lv = {"111": ("level 1", "level 1"), "211": ("level 2", "level 1"), "221": ("level 2", "level 2")}.get(d, ("", ""))
    cs = mm.get("cluster_sizes") or {}
    iv = mm.get("interval") or {}
    rows = [["design", f"{d[0]}-{d[1]}-{d[2]}" if d else ""], ["X level", lv[0]], ["M level", lv[1]],
            ["Y level", "level 1"],
            ["temporal order (declared)", dict(ORDERS).get(opts.get("order"), "")],
            ["identification", dict(IDENT).get(opts.get("identification"), "")],
            ["paths", "random a and b (joint stacked model)" if opts.get("paths") == "random" else "fixed"],
            ["estimation", "joint stacked model (nlme REML, varIdent by outcome)"
             if (opts.get("paths") == "random" or opts.get("interval") == "mc_joint")
             else "separate equations (lmerTest REML" + (", cluster-level regression for a)" if d == "221" else ")")],
            ["interval", dict(INTERVALS).get(iv.get("method"), "")],
            ["observations", mm.get("n_obs")], ["clusters", mm.get("n_clusters")],
            ["cluster size min / median / max", f"{cs.get('min')} / {cs.get('median')} / {cs.get('max')}"]]
    if d == "221":
        rows.append(["cluster-level weighting", "each cluster once (OLS)" if opts.get("weight", "cluster") == "cluster"
                     else "weighted by cluster size (WLS, observation weighting)"])
    if opts.get("stage", "none") != "none":
        rows.append(["moderation", f"{opts['stage']} stage; W values {', '.join(_n(v) for v in mm.get('wvals') or [])}"])
    return rows


def interpretation(result: AnalysisResult) -> str:
    from ..core import numfmt

    mm = result.values.get("mlmed") or {}
    opts = (result.inputs or {}).get("options") or {}
    word = "indirect effect under the declared assumptions" if opts.get("identification") == "assumptions_declared" \
        else "indirect association"
    q, lo, hi = mm.get("quantities") or {}, mm.get("ci_low") or {}, mm.get("ci_high") or {}
    withheld = (mm.get("interval") or {}).get("withheld")

    def f(x):
        if not isinstance(x, (int, float)) or isinstance(x, bool):
            return "not available"
        with numfmt.v14_profile():
            return numfmt.fmt_num(x)
    parts = []
    for name in ("ind.within", "ind.between"):
        if name in q:
            ci = "" if withheld else f" ({int(round(100 * float(opts.get('conf', 0.95))))}% interval {f(lo.get(name))} to " \
                                     f"{f(hi.get(name))})"
            parts.append(f"{'Within-cluster' if name.endswith('within') else 'Between-cluster'} {word}: "
                         f"{f(q[name])}{ci}.")
    if "index" in q:
        parts.append(f"Index of moderated mediation {f(q['index'])}.")
    parts.append("The within and between estimates are separate, level-specific quantities. "
                 + ("They are causal only under the declared assumptions listed with the result."
                    if opts.get("identification") == "assumptions_declared" else
                    "Without declared identification assumptions they describe associations, not causal mediation."))
    return " ".join(parts)


# --------------------------------------------------------------------------------------------- M05 moderation

def _mod_model(ds, vars_: dict[str, list[str]], opts: dict[str, Any]):
    from . import model_builder as MB

    y, x, w, g = (vars_[k][0] for k in ("outcome", "predictor", "moderator", "cluster"))
    fam = opts["family"]
    kw = dict(family=fam, method="REML" if fam == "gaussian" else "ML",
              inference=opts["inference"] if fam == "gaussian" else "z",
              approximation=None if fam == "gaussian" else "laplace")
    slopes = [x] if opts.get("random_slope") else []
    return MB.guided(y, predictors=[x, w], interactions=[(x, w)],
                     groups=[{"group": [g], "intercept": True, "slopes": slopes, "correlated": True}], **kw)


@dataclass
class ModPlan:
    model: Any
    design: Any
    col_x: str
    col_xw: str
    wvals: list[float]
    wvals_rule: str
    lx: str
    lw: str
    kind: str
    flags: list[dict[str, Any]]


def mod_plan(ds, vars_, opts) -> ModPlan:
    from . import mixed_struct as MS
    from . import model_builder as MB

    causal_guard(opts.get("note", ""), opts.get("identification", "none"))
    y, x, w, g = (vars_[k][0] for k in ("outcome", "predictor", "moderator", "cluster"))
    fr = analysed_frame(ds, [y, x, w, g])
    J = int(fr[g].astype(str).nunique())
    if J < MIN_CLUSTERS:
        raise RouteRefusal("m03.too_few_clusters", f"{J} clusters on the analysed rows")
    flags = [_flag("m03.few_clusters", f"{J} clusters")] if J < WARN_CLUSTERS else []
    lx, lw = level_of(fr, x, g), level_of(fr, w, g)
    if opts.get("w_level", "auto") == "L2" and lw != "L2":
        raise RouteRefusal("l09.l2_varies_within", f"{ds.var(w).display_name} varies within clusters")
    kind = {("L1", "L1"): "within-level", ("L1", "L2"): "cross-level", ("L2", "L1"): "cross-level (X level 2)",
            ("L2", "L2"): "cluster-level"}[(lx, lw)]
    for v, lv in ((x, lx), (w, lw)):
        if lv == "L1":
            bv = fr.groupby(fr[g].astype(str))[v].transform("mean")
            if float(np.var(np.asarray(bv, float))) > 1e-12 * max(1.0, float(np.var(np.asarray(fr[v], float)))):
                flags.append(_flag("m05.uncentred_level1", f"{ds.var(v).display_name}"))
    m = _mod_model(ds, vars_, opts)
    m2, des, fl = MS.validate(ds, m, MS.StructOptions(conf=opts["conf"]))
    flags += [f.as_dict() for f in fl]
    tx = MB.term_id(MB.term(MB.Tok(x)))
    txw = MB.term_id(MB.term(MB.Tok(x), MB.Tok(w)))
    cx = [c for c, t in zip(des.columns, des.term_ids) if t == tx]
    cxw = [c for c, t in zip(des.columns, des.term_ids) if t == txw]
    if len(cx) != 1 or len(cxw) != 1:
        raise AnalysisInputError("Multilevel moderation needs a numeric X and W (one column each).")
    wvals = parse_values(opts.get("w_values", ""))
    rule = "declared"
    if not wvals:
        wv = np.asarray(fr[w], float)
        if lw == "L2":
            cl = fr.assign(_w=wv).groupby(fr[g].astype(str))["_w"].first().to_numpy()
            mu, sd, rule = float(cl.mean()), float(cl.std(ddof=1)), "mean -1 SD, mean, mean +1 SD over clusters"
        else:
            mu, sd, rule = float(wv.mean()), float(wv.std(ddof=1)), "mean -1 SD, mean, mean +1 SD over observations"
        wvals = [mu - sd, mu, mu + sd]
    return ModPlan(m2, des, cx[0], cxw[0], wvals, rule, lx, lw, kind, flags)


def mod_contrasts(P: ModPlan) -> list[dict[str, Any]]:
    out = [{"label": f"slope of X at W = {_n(v)}", "weights": {P.col_x: 1.0, P.col_xw: float(v)}} for v in P.wvals]
    if len(P.wvals) > 1:
        out.append({"label": f"slope difference W = {_n(P.wvals[-1])} vs {_n(P.wvals[0])}",
                    "weights": {P.col_xw: float(P.wvals[-1] - P.wvals[0])}})
    return out


def _mod_check(ds, vars_, opts) -> None:
    mod_plan(ds, vars_, opts)


def build_moderation(ctx: Ctx) -> str:
    from . import mixed_struct as MS

    P = mod_plan(ctx.ds, ctx.vars, ctx.opts)
    o = MS.StructOptions(conf=ctx.opts["conf"], contrasts=mod_contrasts(P), plots=False, diagnostics=False)
    body = MS.build_script(ctx.ds, P.model, P.design, o)
    return body + ("if (!is.null(sx_result$refusal)) stop(paste0(\"Refused [\", sx_result$refusal$id, \"]: \", "
                   "sx_result$refusal$detail))\n")


def finalize_moderation(result: AnalysisResult, P: ModPlan) -> AnalysisResult:
    if result.status is Status.FAILED or not result.tables:
        return result
    opts = (result.inputs or {}).get("options") or {}
    ct = next((t for t in result.tables if t.name == "Contrasts"), None)
    if ct is not None:
        idx = {c: i for i, c in enumerate(ct.columns)}
        rows = []
        for k, r in enumerate(ct.rows):
            wv = P.wvals[k] if k < len(P.wvals) else None
            rows.append(["conditional effect of X" if wv is not None else "difference in conditional effects", wv,
                         r[idx["estimate"]], r[idx["se"]], r[idx["df"]], r[idx["statistic"]], r[idx["p"]]])
        fam = opts.get("family", "gaussian")
        scale = {"gaussian": "outcome scale", "binomial": "log-odds (link) scale", "poisson": "log-rate (link) scale"}[fam]
        result.tables.insert(0, Table("Conditional effects of X (simple slopes)",
                                      ["quantity", "w", "estimate", "se", "df", "statistic", "p"], rows,
                                      notes=(f"Conditional effect of X at declared W values ({P.wvals_rule}) on the "
                                             f"{scale}: L b with SE sqrt(L V L') from the full fixed-effect covariance "
                                             "(L09 contrast). The X coefficient alone is the effect at W = 0 only.")))
    result.tables.append(Table("Moderation design", ["item", "value"], [
        ["moderation type", P.kind], ["X level", "level 1" if P.lx == "L1" else "level 2"],
        ["W level", "level 1" if P.lw == "L1" else "level 2"],
        ["W values", ", ".join(_n(v) for v in P.wvals)], ["W value rule", P.wvals_rule],
        ["model", "structured mixed model (model_builder / mixed_struct)"]]))
    result.tables.append(Table("Assumptions", ["id", "assumption", "status"], [
        ["association", "Moderation estimates describe how the X-Y association varies with W; a causal reading "
                        "requires that X (and W, for a causal moderator) is unconfounded.",
         "declared by the user" if opts.get("identification") == "assumptions_declared" else "not declared"],
        ["level_specific", "An undecomposed level-1 predictor mixes within- and between-cluster associations; use D04 "
                           "within / between components to separate them.", "property of this estimator"],
        ["conditional_main_effects", "Lower-order coefficients are conditional on the other variable = 0.",
         "property of this estimator"]]))
    result.values["model_spec"] = P.model.to_dict()
    result.values["moderation"] = {"kind": P.kind, "x_level": P.lx, "w_level": P.lw, "wvals": P.wvals,
                                   "rule": P.wvals_rule, "col_x": P.col_x, "col_xw": P.col_xw}
    result.values["routes"] = ["M05.moderation." + ("glmm" if opts.get("family") != "gaussian" else
                                                    "cross_level" if "cross" in P.kind else "within_level"),
                               "M05.report.assumptions"]
    result.values["flags"] = P.flags
    for fl in P.flags:
        result.messages.append(f"Check: {fl['reason']}{': ' + fl['detail'] if fl.get('detail') else ''} [{fl['id']}]")
    if P.flags and result.status is Status.OK:
        result.status = Status.WARNING
    if result.status in (Status.OK, Status.WARNING):
        result.values["interpretation"] = (
            f"{P.kind.capitalize()} moderation: the conditional effects of X at the declared W values are shown with "
            "their standard errors. " + ("They are causal only under the declared assumptions."
                                         if opts.get("identification") == "assumptions_declared"
                                         else "They describe how an association varies with W, not causal effects."))
    return result


# --------------------------------------------------------------------------------------------- specs / run

def _common_opts() -> list[Option]:
    return [Option("order", "Measurement order of X, M, Y", "choice", "x_m_y", list(ORDERS)),
            Option("identification", "Identification assumptions", "choice", "none", list(IDENT)),
            Option("note", "Report note / claim (checked for causal wording)", "text", "")]


def specs() -> list[AnalysisSpec]:
    med = AnalysisSpec(
        KIND_MED, FAMILY, "Multilevel mediation (1-1-1, 2-1-1, 2-2-1)",
        "Level-specific indirect effects (within a_w b_w, between a_b b_b) with X and M decomposed in both equations; "
        "random a / b paths by the joint stacked model; cluster bootstrap or Monte Carlo intervals; first / second "
        "stage moderated mediation with conditional indirect effects. The workspace Multilevel Mediation & "
        "Moderation draws the path diagram.",
        [Slot("outcome", "Outcome Y", "any"), Slot("predictor", "Predictor X", "continuous"),
         Slot("mediator", "Mediator M", "any"), Slot("cluster", "Cluster (level-2 unit)", "any"),
         Slot("moderator", "Moderator W (moderated mediation)", "continuous", min=0)],
        [Option("design", "Design", "choice", "111", list(DESIGNS)),
         Option("paths", "a / b paths", "choice", "fixed", [("fixed", "Fixed"), ("random", "Random a and b (1-1-1)")]),
         Option("interval", "Indirect-effect interval", "choice", "bootstrap", list(INTERVALS)),
         Option("B", "Bootstrap replicates B", "int", 2000, min=200, max=10000),
         Option("R", "Monte Carlo draws R", "int", 20000, min=1000, max=200000),
         Option("seed", "Seed", "int", DEFAULT_SEED, min=1, max=2**31 - 1),
         Option("weight", "2-2-1 cluster-level weighting", "choice", "cluster",
                [("cluster", "Each cluster once"), ("observation", "By cluster size")]),
         Option("stage", "Moderated mediation", "choice", "none",
                [("none", "None"), ("first", "First stage (a path)"), ("second", "Second stage (b path)")]),
         Option("target", "Moderated indirect effect (1-1-1)", "choice", "within",
                [("within", "Within"), ("between", "Between")]),
         Option("w_values", "Moderator values (empty: mean -1 SD, mean, +1 SD)", "text", ""),
         Option("estimand", "Estimand", "choice", "product",
                [("product", "Product of level-specific paths"), ("natural", "Natural indirect effect")]),
         Option("decomposition", "Decomposition of X and M", "choice", "within_between",
                [("within_between", "Within and between components (required)"), ("none", "None (raw X and M)")]),
         *_common_opts(), CONF],
        ["lme4", "lmerTest", "nlme"], build_mediation, check=_med_check, many_levels_ok=("cluster",),
        finalize=lambda r, ds, v, o: _finalize_med(r, ds, v, o),
        missing_data="Complete cases on Y, X, M, the cluster and the moderator (listwise).")
    mod = AnalysisSpec(
        KIND_MOD, FAMILY, "Multilevel moderation (within-level / cross-level)",
        "Y ~ X * W with a random intercept (optionally a random X slope) per cluster; conditional effects of X at "
        "declared W values with SE from the full covariance (explicit contrasts); the levels of X and W are detected "
        "and labelled. Gaussian (Satterthwaite) or binomial / Poisson GLMM (link scale, Wald z).",
        [Slot("outcome", "Outcome Y", "any"), Slot("predictor", "Focal predictor X", "continuous"),
         Slot("moderator", "Moderator W", "continuous"), Slot("cluster", "Cluster (level-2 unit)", "any")],
        [Option("family", "Outcome family", "choice", "gaussian",
                [("gaussian", "Gaussian (LMM)"), ("binomial", "Binary (logit GLMM)"), ("poisson", "Count (Poisson GLMM)")]),
         Option("inference", "Inference (Gaussian)", "choice", "satterthwaite",
                [("satterthwaite", "t, Satterthwaite df"), ("kenward_roger", "t, Kenward-Roger df"), ("z", "Wald z")]),
         Option("random_slope", "Random slope of X", "bool", False),
         Option("w_level", "Moderator level", "choice", "auto", [("auto", "Detect from the data"),
                                                                  ("L2", "Level 2 (cluster constant)")]),
         Option("w_values", "Moderator values (empty: mean -1 SD, mean, +1 SD)", "text", ""),
         Option("identification", "Identification assumptions", "choice", "none", list(IDENT)),
         Option("note", "Report note / claim (checked for causal wording)", "text", ""), CONF],
        ["lme4", "lmerTest", "pbkrtest"], build_moderation, check=_mod_check, many_levels_ok=("cluster",),
        finalize=lambda r, ds, v, o: _finalize_mod(r, ds, v, o),
        missing_data="Complete cases on Y, X, W and the cluster (listwise).")
    return [med, mod]


SPECS = specs()
BY_KEY = {s.key: s for s in SPECS}

from .framework import HANDLES_REPEATED as _HR  # noqa: E402

_HR.update({KIND_MED, KIND_MOD})


def refused_result(key: str, vars_, opts, e: Refused) -> AnalysisResult:
    from ..core.schema import EngineInfo

    res = AnalysisResult(kind=key, title=BY_KEY[key].label, engine=EngineInfo("R", ""), script="",
                         inputs={"analysis": key, "variables": vars_, "options": opts or {}}, status=Status.INVALID,
                         messages=[e.text()])
    res.values["refusal"] = e.as_dict()
    return res


def run(session, ds, key: str, vars_: dict[str, list[str]], opts: dict[str, Any] | None = None,
        **kw) -> tuple[AnalysisResult, dict[str, bytes]]:
    """Run a mediation / moderation route; a typed refusal returns an INVALID result with values['refusal'] (no R run)."""
    from .framework import run_analysis, validate

    spec = BY_KEY[key]
    try:
        clean = validate(spec, ds, vars_, opts or {})
        plan(ds, vars_, clean) if key == KIND_MED else mod_plan(ds, vars_, clean)
        res, art = run_analysis(session, ds, spec, vars_, opts or {}, **kw)
    except Refused as e:
        return refused_result(key, vars_, opts, e), {}
    if res.status is Status.FAILED:
        hit = re.search(r"Refused \[([a-z0-9_.]+)\]: ?(.*)", " ".join(res.messages))
        if hit:
            try:
                return refused_result(key, vars_, opts, Refused(hit.group(1), hit.group(2)[:300])), {}
            except KeyError:
                pass
    return res, art      # finalized by the spec's finalize hook inside run_analysis (every surface)


def _finalize_med(result: AnalysisResult, ds, vars_, clean) -> AnalysisResult:
    P = plan(ds, vars_, clean)
    result.seed = P.seed
    return finalize_mediation(result, P)


def _finalize_mod(result: AnalysisResult, ds, vars_, clean) -> AnalysisResult:
    return finalize_moderation(result, mod_plan(ds, vars_, clean))


# --------------------------------------------------------------------------------------------- registry / typed

def capabilities() -> dict:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    U = FeatureStatus.IMPLEMENTED_UNVERIFIED
    return {
        KIND_MED: Capability(
            "M01", KIND_MED, U, FAMILY,
            design="observations nested in clusters; X, M, Y at declared levels (1-1-1, 2-1-1, 2-2-1)",
            roles={"outcome": "continuous", "predictor": "continuous", "mediator": "continuous",
                   "cluster": "identifier", "moderator": "continuous"},
            estimator="separate lmerTest REML equations with X / M decomposed (D04); joint stacked nlme REML model "
                      "(varIdent) for random paths / joint MC; cluster-level OLS / WLS for the 2-2-1 a path",
            engine="R lme4 / lmerTest / nlme", inference="paths: t (Satterthwaite) / Wald z (stacked)",
            interval="cluster bootstrap percentile (B = 2000, relabelled clusters, seeded) or Monte Carlo (R = 20000)",
            estimand="level-specific indirect associations a_w b_w, a_b b_b (+ sigma_ab with random paths); "
                     "conditional indirect effects and index of moderated mediation",
            sample_policy="listwise complete cases on Y, X, M, cluster, moderator", alternatives=("two.sided",),
            packages=("lme4", "lmerTest", "nlme"), operations=_ops(ordinary=True, code=True), contract_id="CON-M01-M04",
            reference_candidates=("PF117",),
            limitations=("VERIFY routes: ship only if the PF117 calibration passes (OWN-160-09)",
                         "linear additive models only (m04.nonlinear)", "manifest cluster means (no latent MSEM)",
                         "random paths: joint MC interval only")),
        KIND_MOD: Capability(
            "M05", KIND_MOD, U, FAMILY,
            design="observations nested in clusters; X and W at detected levels",
            roles={"outcome": "continuous / binary / count", "predictor": "continuous", "moderator": "continuous",
                   "cluster": "identifier"},
            estimator="structured mixed model (lmerTest REML / glmer Laplace) with X x W",
            engine="R lme4 / lmerTest", inference="t (Satterthwaite / Kenward-Roger) or Wald z",
            interval="Wald with the model's df (link scale for GLMMs)",
            estimand="conditional effects of X at declared W values (simple slopes) and their difference",
            sample_policy="listwise complete cases on Y, X, W, cluster", alternatives=("two.sided",),
            packages=("lme4", "lmerTest", "pbkrtest"), operations=_ops(ordinary=True, code=True),
            contract_id="CON-M05", reference_candidates=("PF117", "PF118"),
            limitations=("no causal language without declared identification (m05.causal_language)",)),
    }


def typed_body(result: AnalysisResult, cap: Any, opts: dict) -> dict:
    """Schema 0.12 body from the stored numeric payload (never display text)."""
    from ..core.typed_result import TypedResultError

    if result.kind == KIND_MED:
        mm = result.values.get("mlmed")
        if not isinstance(mm, dict):
            raise TypedResultError(f"{result.kind}: no stored mediation payload")
        eff = []
        for k, v in (mm.get("quantities") or {}).items():
            if v is not None and not isinstance(v, (int, float)):
                raise TypedResultError(f"non-numeric quantity {k!r}")
            withheld = (mm.get("interval") or {}).get("withheld")
            eff.append({"quantity": k, "estimate": v,
                        "ci_low": None if withheld else (mm.get("ci_low") or {}).get(k),
                        "ci_high": None if withheld else (mm.get("ci_high") or {}).get(k)})
        return {"sample": {"n": mm.get("n_obs"), "clusters": mm.get("n_clusters"),
                           "rule": BY_KEY[KIND_MED].missing_data, "n_excluded": result.values.get("n_excluded", 0)},
                "estimand": {"quantity": cap.estimand, "design": mm.get("design"),
                             "interval": (mm.get("interval") or {}).get("method"), "confidence_level": opts.get("conf"),
                             "identification": opts.get("identification")},
                "effects": eff,
                "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}
    t = next((t for t in result.tables if t.name == "Conditional effects of X (simple slopes)"), None)
    if t is None:
        raise TypedResultError(f"{result.kind}: no conditional-effects table")
    rows = [dict(zip(t.columns, r)) for r in t.rows]
    for r in rows:
        if r["estimate"] is not None and not isinstance(r["estimate"], (int, float)):
            raise TypedResultError(f"non-numeric estimate {r['estimate']!r}")
    mo = result.values.get("moderation") or {}
    return {"sample": {"n": result.n_used, "rule": BY_KEY[KIND_MOD].missing_data,
                       "n_excluded": result.values.get("n_excluded", 0)},
            "estimand": {"quantity": cap.estimand, "kind": mo.get("kind"), "family": opts.get("family")},
            "effects": rows,
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in (KIND_MED, KIND_MOD)}


__all__ = ["specs", "run", "plan", "mod_plan", "causal_guard", "verify_aligned", "lookup"]
