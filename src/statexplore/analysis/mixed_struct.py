"""v1.6.0 structured mixed models (workstream E): fit route for L01-L05 with predictions / VPC (L10), diagnostics,
influence and recommendations (L12); model comparison (L11) in `compare`.

Pinned conventions (CONTRACTS.md section 5; WS_MIXED_NOTES.md):
  - Sample: listwise complete cases on every model variable (outcome, trials, exposure, fixed tokens, grouping and
    slope variables) after the view's filters; excluded n reported; analysed row ids stored.
  - Engines (never substituted, recorded): Gaussian lmerTest::lmer (REML/ML, package-default optimizer);
    binomial / Poisson / Gamma Laplace lme4::glmer (nAGQ = 1); NB2 Laplace lme4::glmer.nb; AGHQ: scalar random
    intercept binomial / Poisson lme4::glmer(nAGQ = Q), otherwise GLMMadaptive::mixed_model(nAGQ = Q) with one grouping
    factor (NB2, Gamma, Poisson random slopes); ordinal ordinal::clmm (Laplace, or AGQ for a scalar random intercept).
  - Grouping: one prepared factor per block (sx_g<j>); a nested block's factor is the interaction of its path
    (labels joined by " / "). The fixed design is rebuilt by R's model.matrix and must equal the Python design's
    column names (round trip; mismatch stops the fit).
  - Inference: Gaussian t with Satterthwaite or Kenward-Roger df (lmerTest), or asymptotic z; GLMM Wald z. p values
    from the statistic with lower.tail = FALSE (log10 p stored). CI on the link scale; exp() columns (rate / odds
    ratios) for log / logit links. Nonestimable columns stay in the table (estimable = FALSE).
  - Predictions (L10): conditional = g^-1(x'b + offset + sum_known z'u_hat) (new groups u = 0); fixed-only =
    g^-1(x'b + offset); marginal = E_u[g^-1(...)] over the random effects of the blocks marked new, Gauss-Hermite with
    Q = 30 nodes per dimension (<= 2 dimensions), node convergence vs Q = 60 reported. Intervals: fixed-effect (plug-in)
    uncertainty only, labelled; a "full predictive" label is refused.
  - VPC (L10): Gaussian z'G_j z / (sum_j z'G_j z + sigma^2) at declared values; latent logit pi^2/3, probit 1, cloglog
    pi^2/6; Poisson observation scale ln(1 + 1/lambda), lambda = exp(eta_fixed + sum v_j / 2) (Nakagawa et al. 2017);
    NB2 / Gamma observation scale refused; random slopes without declared values refused (no scalar ICC).
  - Diagnostics (L12): Pearson (y - mu)/sqrt(V(mu)) with the family variance function (Gamma unit variance mu^2),
    deviance residuals by the family formula, dispersion = sum Pearson^2 / (n - number of likelihood parameters),
    observed vs expected zeros (descriptive); simulated randomized-quantile residuals (lme4 engines, nsim = 250, seeded):
    r = (#{sim < y} + U (#{sim == y} + 1)) / (nsim + 1); random-effect modes with conditional SD; optional
    leave-one-cluster-out refits of the first block's grouping factor, failures counted; suggestions never applied.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from ..core.dataset import Dataset
from ..core.refusals import Flag, Refused
from ..core.schema import AnalysisResult, Status
from ..rbridge.codegen import alias, factor_label, level_labels, r_num, r_str, r_vec
from . import model_builder as MB
from .mixed_struct_r import STRUCT_R

KIND = "mixed_structured"
KIND_COMPARE = "mixed_struct_compare"
ENGINE_PACKAGES = {"lmer": ["lme4", "lmerTest"], "glmer": ["lme4"], "glmer.nb": ["lme4", "MASS"],
                   "GLMMadaptive": ["GLMMadaptive"], "clmm": ["ordinal"]}
GINV_R = {"identity": "function(e) e", "log": "exp", "logit": "stats::plogis", "probit": "stats::pnorm",
          "cloglog": "function(e) 1 - exp(-exp(e))"}
LATENT_VAR = {"logit": "pi^2 / 3", "probit": "1", "cloglog": "pi^2 / 6"}
Q_MARG, Q_CHECK = 30, 60
GLMER_CONTROL = "lme4::glmerControl(tolPwrss = 1e-12)"
# GLMMadaptive: package-default optimizer (EM then optim BFGS) with tight stopping rules and the quadrature re-centred
# every iteration; the defaults (tol1 1e-3, tol2 1e-4, update_GH_every 10) stopped 0.016 log-lik short of the optimum
# on PF114 pois_rs (WS_MIXED_NOTES L04)
GLMMA_CONTROL = ("list(iter_qN_outer = 200L, iter_qN = 50L, tol1 = 1e-12, tol2 = 1e-12, tol3 = 1e-14, "
                 "numeric_deriv = \"cd\", update_GH_every = 1L)")


@dataclass
class StructOptions:
    """Presentation / post-fit options (they do not change the fitted model)."""
    conf: float = 0.95
    diagnostics: bool = True
    nsim: int = 250
    seed: int = 20261214
    influence: bool = False
    max_influence_clusters: int = 200
    predict: list[dict[str, Any]] = field(default_factory=list)   # rows {var: value}; grouping var None = new group
    vpc: bool = False
    vpc_at: list[dict[str, Any]] = field(default_factory=list)
    interval_label: str = "fixed"          # "fixed" (plug-in, labelled) | "full" -> refused
    plots: bool = True                      # caterpillar / residual / trajectory PNGs (optional, never fatal)
    trajectory_x: str | None = None         # numeric fixed predictor for the trajectory view (L12.plot.trajectory)
    plot_paths: list[str] = field(default_factory=list)   # filled by run()
    contrasts: list[dict[str, Any]] = field(default_factory=list)  # L09: {"label", "weights": {column id: w}}
    # v1.6.0 L06-L08 (workstream F, analysis.long_struct): {"times": [...], "profiles": [{var: value}],
    # "derivative_at": [...], "traces": n subjects in the trace data}
    long: dict[str, Any] = field(default_factory=dict)


class StructInputError(ValueError):
    pass


# --------------------------------------------------------------------------------------------- validation

def model_of(s: Any) -> MB.StructuredModel:
    if isinstance(s, MB.StructuredModel):
        return s
    m = s.model
    if m is None:
        raise StructInputError("not a structured model")
    return m


def validate(ds: Dataset, s: Any, opts: StructOptions | None = None) -> tuple[MB.StructuredModel, MB.Design, list[Flag]]:
    """All pre-fit rules (typed refusals). Returns the model, its Python design and the flags."""
    m = model_of(s)
    flags = MB.check(ds, m)
    from .framework import _require_current

    _require_current(ds, m.variables(), StructInputError)
    des = MB.design_matrix(ds, m)
    if len(des.row_index) < 10:
        raise StructInputError(f"Only {len(des.row_index)} rows are complete on the model variables.")
    if des.nonestimable and m.selected_engine() == "GLMMadaptive":
        raise Refused("l01.design.rank_deficient", ", ".join(des.nonestimable))
    o = opts or StructOptions()
    if m.selected_engine() in ("mmrm", "gls", "lme", "nlme") and (o.predict or o.vpc or o.influence or o.contrasts):
        raise Refused("l08.option.unsupported", "predictions / VPC / influence refits / custom contrasts of this "
                                                "workspace with the nlme / mmrm engines")
    if m.growth or m.wb:                                 # L06 / L07 declared contrasts: checked before any fit
        from . import long_struct as LS
        LS.contrast_sets(ds, m, des, o.long or {})
    if o.interval_label != "fixed":
        raise Refused("l10.pred.unsupported_pi", "prediction intervals here contain fixed-effect uncertainty only")
    if o.predict:
        _check_rows(ds, m, o.predict, "prediction")
    if o.vpc:
        _check_vpc(ds, m, o)
    for c in o.contrasts:
        bad = [k for k in c.get("weights", {}) if k not in des.columns]
        if bad:
            raise Refused("l09.alias", f"contrast {c.get('label', '')!r} names unknown columns {bad}")
        if any(k in des.nonestimable for k in c.get("weights", {})):
            raise Refused("l09.alias", f"contrast {c.get('label', '')!r} uses a nonestimable (aliased) column")
    return m, des, flags


def _fixed_vars(m: MB.StructuredModel) -> list[str]:
    return list(dict.fromkeys(k.var for t in m.fixed for k in t))


def _check_rows(ds: Dataset, m: MB.StructuredModel, rows: list[dict[str, Any]], what: str,
                need_fixed: bool = True) -> None:
    if m.family == "ordinal" and need_fixed:
        raise Refused("l01.family.unsupported", "predictions from structured ordinal models are not offered "
                                                "(category probabilities need their own route)")
    f = MB._frame(ds, m)
    fx = _fixed_vars(m)
    slope_vars = list(dict.fromkeys(s.var for b in m.random for s in b.slopes))
    for i, r in enumerate(rows, 1):
        need = fx if need_fixed else slope_vars
        miss = [v for v in need if v not in r]
        if miss:
            raise Refused("l10.pred.extrapolation", f"{what} row {i} does not set {', '.join(miss)}")
        if m.offset and need_fixed:
            e = r.get(m.offset)
            if not isinstance(e, (int, float)) or not math.isfinite(e) or e <= 0:
                raise Refused("l04.exposure.nonpositive", f"{what} row {i} needs a positive exposure "
                                                          f"{m.offset} (the offset is applied once)")
        cats = []
        for v in [x for x in need if x in r]:
            if ds.var(v).is_categorical:
                if r[v] not in set(f[v].tolist()):
                    raise Refused("l10.pred.extrapolation", f"{what} row {i}: {v} = {r[v]!r} is not observed")
                cats.append(v)
            else:
                x = float(r[v])
                lo, hi = float(f[v].min()), float(f[v].max())
                if not (lo <= x <= hi):
                    raise Refused("l10.pred.extrapolation", f"{what} row {i}: {v} = {x:g} outside the analysed range "
                                                            f"[{lo:g}, {hi:g}]")
        if len(cats) > 1:
            sub = f
            for v in cats:
                sub = sub[sub[v] == r[v]]
            if sub.empty:
                raise Refused("l10.pred.extrapolation", f"{what} row {i}: the category combination "
                                                        f"{', '.join(f'{v}={r[v]!r}' for v in cats)} is an empty cell")
        for b in m.random:
            for g in b.group:
                val = r.get(g)
                if val is not None and val not in set(f[g].tolist()):
                    raise Refused("l10.pred.extrapolation", f"{what} row {i}: group {g} = {val!r} is not in the "
                                                            "analysed data (use None for a new group)")
        new_dims = sum(b.n_effects() for b in m.random if any(r.get(g) is None for g in b.group))
        if new_dims > 2 and m.is_glmm and need_fixed:
            raise Refused("l05.covariance.unsupported", f"{what} row {i}: marginalizing over {new_dims} random-effect "
                                                        "dimensions (quadrature is offered for <= 2)")


def _check_vpc(ds: Dataset, m: MB.StructuredModel, o: StructOptions) -> None:
    has_slopes = any(b.slopes for b in m.random)
    if has_slopes and not o.vpc_at:
        raise Refused("l10.vpc.universal_scalar", "the model has random slopes")
    if m.family in ("nb2", "gamma"):
        raise Refused("l10.icc.obs_scale_unverified", MB.FAMILY_TEXT[m.family])
    if m.family == "poisson":
        if not o.vpc_at:
            raise Refused("l10.pred.extrapolation", "the Poisson observation-scale VPC is conditional on covariate "
                                                    "values: declare them (VPC at)")
        _check_rows(ds, m, o.vpc_at, "VPC", need_fixed=True)
    elif o.vpc_at:
        _check_rows(ds, m, [{**r} for r in o.vpc_at], "VPC", need_fixed=False)


# ----------------------------------------------------------------------------------------------- R script

def _a(ds: Dataset):
    return lambda n: alias(ds.var(n).alias)


def _r_value(ds: Dataset, v: str, val: Any) -> str:
    """An R expression giving the value as it appears in the analysed data (factor label for categories)."""
    if val is None:
        return "NA"
    if ds.var(v).is_categorical:
        return r_str(factor_label(ds, v, val))
    return r_num(val)


def _group_expr(ds: Dataset, path: tuple[str, ...], frame: str) -> str:
    a = _a(ds)
    parts = [f"as.character({frame}${a(g)})" for g in path]
    return parts[0] if len(parts) == 1 else f"paste({', '.join(parts)}, sep = \" / \")"


def _newdata(ds: Dataset, m: MB.StructuredModel, rows: list[dict[str, Any]], name: str) -> list[str]:
    a = _a(ds)
    cols = []
    for v in list(dict.fromkeys(_fixed_vars(m) + [s.var for b in m.random for s in b.slopes]
                                + ([m.offset] if m.offset else []))):
        vals = [r.get(v) for r in rows]
        if all(x is None for x in vals):
            vals = [0.0 if not ds.var(v).is_categorical else None for _ in rows]
        if ds.var(v).is_categorical:
            cols.append(f"{a(v)} = factor(c({', '.join(_r_value(ds, v, x) for x in vals)}), "
                        f"levels = levels(sx_d${a(v)}))")
        else:
            cols.append(f"{a(v)} = c({', '.join(_r_value(ds, v, x) for x in vals)})")
    lines = [f"{name} <- data.frame({', '.join(cols) if cols else 'sx_dummy = rep(0, ' + str(len(rows)) + ')'}, "
             "stringsAsFactors = FALSE)"]
    for j, b in enumerate(m.random, 1):
        labs = []
        for r in rows:
            if any(r.get(g) is None for g in b.group):
                labs.append("NA_character_")
            else:
                parts = [f"as.character({_r_value(ds, g, r[g])})" for g in b.group]
                labs.append(parts[0] if len(parts) == 1 else f"paste({', '.join(parts)}, sep = \" / \")")
        lines.append(f"{name}$sx_g{j} <- c({', '.join(labs)})")
    return lines


def build_script(ds: Dataset, m: MB.StructuredModel, des: MB.Design, o: StructOptions) -> str:
    a = _a(ds)
    eng = m.selected_engine()
    if eng in ("mmrm", "gls", "lme", "nlme"):          # L08 engines (workstream F)
        from . import long_struct as LS
        return LS.build_script(ds, m, des, o)
    fam, link = m.family, m.link_
    y_internal = fam == "ordinal" or (fam == "binomial" and not m.trials)
    aa = (lambda n: "sx_y" if (n == m.outcome and y_internal) else a(n))
    groups = {b.group: f"sx_g{j}" for j, b in enumerate(m.random, 1)}
    # per-block grouping columns (blocks sharing a grouping factor get identical copies)
    fixed_f, _ = MB.r_formula(m, aa, groups)
    rparts = []
    for j, b in enumerate(m.random, 1):
        inner = " + ".join((["1"] if b.intercept else ["0"]) + [MB._r_tok(s, a) for s in b.slopes])
        rparts.append(f"({inner} {'|' if b.correlated else '||'} sx_g{j})")
    rhs_only = "~ " + fixed_f.split("~", 1)[1].replace(f" + offset(log({a(m.offset)}))", "") if m.offset else \
        "~ " + fixed_f.split("~", 1)[1]
    used = [a(v) for v in m.variables()]
    from . import long_struct as LS
    long_active = LS.active(m)
    L = ["sx_refusal <- NULL", f"sx_used <- {r_vec(used)}", "sx_d <- sx_complete(dat, sx_used)",
         "sx_n_excl <- nrow(dat) - nrow(sx_d)", "sx_rows <- as.integer(rownames(sx_d))"]
    if long_active:                                      # L07 / L08 growth basis functions (workstream F)
        L = LS.prelude_lines(m) + L
    for j, b in enumerate(m.random, 1):
        L.append(f"sx_d$sx_g{j} <- factor({_group_expr(ds, b.group, 'sx_d')})")
    if fam == "binomial" and not m.trials:
        lev = ds.levels(m.outcome)
        present = sorted(set(MB._frame(ds, m)[m.outcome].tolist()), key=lambda c: lev.index(c) if c in lev else 0)
        ev = m.event if m.event is not None else present[-1]
        L.append(f"sx_d$sx_y <- as.integer(sx_d${a(m.outcome)} == {_r_value(ds, m.outcome, ev)})  # event = "
                 f"{r_str(ds.level_label(m.outcome, ev) if ds.var(m.outcome).is_categorical else ev)}")
    if fam == "ordinal":
        f = MB._frame(ds, m)
        lev = [c for c in ds.levels(m.outcome) if c in set(f[m.outcome].tolist())]
        labs = level_labels(ds, m.outcome, ds.levels(m.outcome))
        labs = [labs[ds.levels(m.outcome).index(c)] for c in lev]
        L.append(f"sx_d$sx_y <- factor(as.character(sx_d${a(m.outcome)}), levels = {r_vec(labs)}, ordered = TRUE)")
    expect = [c for c in des.r_names if not (fam == "ordinal" and c == "(Intercept)")]
    blocks_df = (f"sx_blocks <- data.frame(id = {r_vec([b.bid() for b in m.random])}, label = "
                 f"{r_vec([b.group_text(lambda v: ds.var(v).display_name) for b in m.random])}, correlated = "
                 f"c({', '.join('TRUE' if b.correlated else 'FALSE' for b in m.random)}), stringsAsFactors = FALSE)")
    L += [
        f"sx_fixed <- {fixed_f}",
        f"sx_rhs <- {rhs_only}",
        f"sx_random_txt <- {r_str(' + '.join(rparts))}",
        "sx_form <- stats::as.formula(paste(paste(deparse(sx_fixed, width.cutoff = 500L), collapse = \"\"), \"+\", "
        "sx_random_txt))",
        blocks_df, f"sx_nb <- {len(m.random)}L",
        "sx_mm <- stats::model.matrix(sx_rhs, sx_d)",
        f"sx_expect <- {r_vec(expect)}",
        "sx_mmc <- colnames(sx_mm)" + (" ; sx_mmc <- setdiff(sx_mmc, \"(Intercept)\")" if fam == "ordinal" else ""),
        "if (!identical(sx_mmc, sx_expect)) stop(paste0(\"Design round trip failed: R columns \", "
        "paste(sx_mmc, collapse = \", \"), \" differ from the structured design \", paste(sx_expect, collapse = \", \")))",
        f"sx_col_ids <- {r_vec([c for c, rn in zip(des.columns, des.r_names) if rn in expect])}",
        f"sx_term_ids <- {r_vec([t for t, rn in zip(des.term_ids, des.r_names) if rn in expect])}",
        f"sx_zf <- list({', '.join('~ ' + ' + '.join((['1'] if b.intercept else ['0']) + [MB._r_tok(s, a) for s in b.slopes]) for b in m.random)})",
    ]
    # ---- separation (binary / binomial fixed part) ----
    if fam == "binomial":
        L += [
            f"sx_sep <- stats::glm(sx_fixed, family = stats::binomial(link = {r_str(link)}), data = sx_d, "
            "method = detectseparation::detect_separation)",
            "if (isTRUE(sx_sep$outcome)) sx_refusal <- list(id = \"l05.binary.separation\", detail = paste0(",
            "  \"infinite estimates for: \", paste(names(sx_sep$coefficients)[!is.finite(sx_sep$coefficients)], "
            "collapse = \", \")))",
        ]
    # ---- the fit (one function: also used by the influence refits) ----
    if eng == "lmer":
        call = f"lmerTest::lmer(sx_form, data = d, REML = {'TRUE' if m.method == 'REML' else 'FALSE'})"
    elif eng == "glmer":
        famr = {"binomial": f"stats::binomial(link = {r_str(link)})", "poisson": "stats::poisson(link = \"log\")",
                "gamma": "stats::Gamma(link = \"log\")"}[fam]
        q = m.nagq if m.approximation == "aghq" else 1
        # PIRLS tolerance 1e-12 (default 1e-7 left the reported Laplace log-lik 1.1e-5 off the Laplace value at the
        # same estimates, PF114 bin_cloglog); the optimizer stays the package default
        call = (f"sx_tol_fit(function(ctl) lme4::glmer(sx_form, data = d, family = {famr}, nAGQ = {int(q)}L, "
                "control = ctl))")
    elif eng == "glmer.nb":
        call = "sx_tol_fit(function(ctl) lme4::glmer.nb(sx_form, data = d, control = ctl))"
    elif eng == "GLMMadaptive":
        b = m.random[0]
        inner = " + ".join((["1"] if b.intercept else ["0"]) + [MB._r_tok(s, a) for s in b.slopes])
        famr = {"nb2": "GLMMadaptive::negative.binomial()", "gamma": "GLMMadaptive::Gamma.fam()",
                "poisson": "stats::poisson()", "binomial": f"stats::binomial(link = {r_str(link)})"}[fam]
        init = ""
        if fam == "gamma":
            # GLMMadaptive 0.9-9 starts every family named "Gamma" from glm.fit(Gamma()) (inverse link), which fails on
            # PF114 gamma_ri; the same Gamma.fam() object under another family name is started from the declared
            # Gamma-log glm with mustart = mean(y) (deterministic, recorded; never chosen by agreement with a result)
            L.append("sx_gfam <- GLMMadaptive::Gamma.fam(); sx_gfam$family <- \"Gamma-log (StatExplore start)\"")
            L.append("sx_gstart <- stats::Gamma(link = \"log\"); sx_gstart$initialize <- expression({ n <- rep.int(1, nobs); "
                     "mustart <- rep(mean(y), nobs) })")
            famr = "sx_gfam"
            init = ", initial_values = list(betas = sx_gstart), n_phis = 1L"
        call = (f"GLMMadaptive::mixed_model(fixed = sx_fixed, random = ~ {inner} {'|' if b.correlated else '||'} sx_g1, "
                f"data = d, family = {famr}, nAGQ = {int(m.nagq)}L{init}, control = {GLMMA_CONTROL})")
    else:  # clmm
        q = m.nagq if m.approximation == "aghq" else 1
        call = f"ordinal::clmm(sx_form, data = d, link = {r_str(link)}, nAGQ = {int(q)}L)"
    if eng in ("glmer", "glmer.nb"):
        # explicit, recorded fallback: lme4's default PIRLS tolerance only when the tight one fails to converge
        L += ["sx_tol_note <- character()",
              f"sx_tol_fit <- function(f) tryCatch(f({GLMER_CONTROL}), error = function(e) {{",
              "  if (!grepl(\"PIRLS|pwrss\", conditionMessage(e))) stop(e)",
              "  sx_tol_note <<- paste0(\"PIRLS tolerance 1e-12 failed (\", conditionMessage(e), \"); refitted with lme4's \",",
              "    \"default tolerance 1e-7 (same model, optimizer and approximation).\")",
              "  f(lme4::glmerControl()) })"]
    L += [f"sx_fit_fun <- function(d) {call}"]
    L += _extract_lines(m, eng)
    L += _inference_lines(m, eng, o)
    L += _vc_fit_lines(m, eng)
    if o.contrasts:
        L += _contrast_lines(des, o, m)
    if long_active:                                      # L06 / L07 contrasts and trace data (workstream F)
        L += LS.contrast_lines(ds, m, des, o, eng)
        if (o.long or {}).get("traces", 12):
            L += LS.trace_lines(ds, m, eng, int((o.long or {}).get("traces", 12)))
    if o.predict:
        L += _newdata(ds, m, o.predict, "sx_nd") + _predict_lines(m, "sx_nd", "Predictions")
    if o.vpc:
        L += _vpc_lines(ds, m, o)
    if o.diagnostics:
        L += _diag_lines(ds, m, eng, o)
    if o.influence:
        L += _influence_lines(m, eng, o)
    if o.plots and o.plot_paths:
        L += _plot_lines(ds, m, o)
    L += _recommend_lines(m, eng)
    long_r = __import__("statexplore.analysis.long_struct_r", fromlist=["LONG_R"]).LONG_R if long_active else ""
    return STRUCT_R + long_r + "sx_main <- function() {\n  " + "\n  ".join("\n".join(L).split("\n")) + \
        "\n}\nsx_result <- sx_main()\n"


def _extract_lines(m: MB.StructuredModel, eng: str) -> list[str]:
    L = [
        "  if (!is.null(sx_refusal)) return(list(refusal = sx_refusal, n_used = nrow(sx_d), n_excluded = sx_n_excl))",
        "sx_fit <- tryCatch(sx_fit_fun(sx_d), error = function(e) e)",
        "if (inherits(sx_fit, \"error\")) { if (grepl(\"greater than 22000\", conditionMessage(sx_fit))) return(list(refusal = "
        "list(id = \"l04.nb2.poisson_boundary\", detail = \"GLMMadaptive stopped: theta exceeded 22000 (Poisson limit); no NB2 "
        "estimates are reported\"), n_used = nrow(sx_d), n_excluded = sx_n_excl)); stop(sx_fit) }",
        "sx_ll <- stats::logLik(sx_fit)",
        "sx_k <- attr(sx_ll, \"df\")",
        "sx_sigma2 <- NA_real_; sx_theta <- NA_real_; sx_shape <- NA_real_",
    ]
    if eng in ("lmer", "glmer", "glmer.nb"):
        L += ["sx_beta <- lme4::fixef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit))",
              "sx_G <- sx_G_lme4(sx_fit, sx_nb)"]
        if eng == "lmer":
            L.append("sx_sigma2 <- stats::sigma(sx_fit)^2")
        if eng == "glmer.nb":
            L.append("sx_theta <- lme4::getME(sx_fit, \"glmer.nb.theta\")")
        if m.family == "gamma":
            L.append("sx_shape <- 1 / stats::sigma(sx_fit)^2")
        L.append("sx_mu <- as.numeric(stats::fitted(sx_fit))")
    elif eng == "GLMMadaptive":
        L += ["sx_beta <- GLMMadaptive::fixef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit, parm = \"fixed-effects\"))",
              "sx_G <- list(as.matrix(sx_fit$D))",
              # conditional mean in the row order of sx_d (GLMMadaptive orders its own frame by group): x'b + offset + z'u
              "sx_U <- GLMMadaptive::ranef(sx_fit)",
              "sx_Zr <- stats::model.matrix(sx_zf[[1]], sx_d)[, colnames(sx_U), drop = FALSE]",
              "sx_eta_c <- as.numeric(sx_mm[, names(sx_beta), drop = FALSE] %*% sx_beta) + "
              "rowSums(sx_Zr * sx_U[as.character(sx_d$sx_g1), , drop = FALSE])"
              + (" + as.numeric(stats::model.offset(stats::model.frame(sx_fixed, sx_d)))" if m.offset else ""),
              f"sx_mu <- ({GINV_R[m.link_]})(sx_eta_c)"]
        if m.family == "nb2":
            L.append("sx_theta <- exp(sx_fit$phis)")
        if m.family == "gamma":
            L.append("sx_shape <- exp(sx_fit$phis)")
    else:
        L += ["sx_beta <- sx_fit$beta; sx_V <- as.matrix(stats::vcov(sx_fit))[names(sx_fit$beta), names(sx_fit$beta), "
              "drop = FALSE]",
              "sx_alpha <- sx_fit$alpha", "sx_G <- sx_G_clmm(sx_fit, sx_nb)", "sx_mu <- NULL"]
    L += ["sx_conv <- sx_conv(sx_fit, " + r_str(eng) + ")",
          "sx_sing <- sx_singular(sx_G)",
          "sx_checks <- if (exists(\"sx_tol_note\") && length(sx_tol_note)) sx_tol_note else character()",
          "if (!isTRUE(sx_conv$converged)) sx_checks <- c(sx_checks, paste0(\"Convergence: \", "
          "paste(c(\"not converged\", sx_conv$messages), collapse = \"; \")))",
          "if (sx_sing) sx_checks <- c(sx_checks, \"Boundary (singular) fit: a variance is near zero or a random-effect "
          "correlation near +/-1 [l02.singular]. The fitted model is reported unchanged.\")"]
    return L


def _inference_lines(m: MB.StructuredModel, eng: str, o: StructOptions) -> list[str]:
    conf = r_num(o.conf)
    L = ["sx_est <- sx_beta[sx_expect]; sx_se <- rep(NA_real_, length(sx_expect)); sx_df <- rep(Inf, length(sx_expect))",
         "names(sx_se) <- names(sx_df) <- sx_expect",
         "sx_ok <- sx_expect[sx_expect %in% names(sx_beta)]"]
    if eng == "lmer" and m.inference in ("satterthwaite", "kenward_roger"):
        ddf = "Satterthwaite" if m.inference == "satterthwaite" else "Kenward-Roger"
        L += [f"sx_ct <- summary(sx_fit, ddf = {r_str(ddf)})$coefficients",
              "sx_se[rownames(sx_ct)] <- sx_ct[, \"Std. Error\"]; sx_df[rownames(sx_ct)] <- sx_ct[, \"df\"]"]
        if m.inference == "kenward_roger":
            L.append("sx_V <- as.matrix(pbkrtest::vcovAdj(sx_fit))  # Kenward-Roger adjusted covariance")
    else:
        L.append("sx_se[sx_ok] <- sqrt(diag(sx_V)[sx_ok])")
    L += [
        "sx_stat <- sx_est / sx_se",
        f"sx_crit <- ifelse(is.finite(sx_df), stats::qt(1 - (1 - {conf}) / 2, sx_df), stats::qnorm(1 - (1 - {conf}) / 2))",
        "sx_fx <- data.frame(column_id = sx_col_ids, term_id = sx_term_ids, term = sx_expect, estimate = as.numeric(sx_est),",
        "  se = as.numeric(sx_se), df = ifelse(is.finite(sx_df), sx_df, NA_real_), statistic = as.numeric(sx_stat),",
        "  p = sx_p_t(sx_stat, sx_df), log10_p = sx_log10p_t(sx_stat, sx_df),",
        "  ci_low = as.numeric(sx_est - sx_crit * sx_se), ci_high = as.numeric(sx_est + sx_crit * sx_se),",
        "  estimable = sx_expect %in% names(sx_beta)[!is.na(sx_beta)], stringsAsFactors = FALSE)",
    ]
    if m.family == "nb2":
        L += ["sx_nb_boundary <- is.finite(sx_theta) && sx_theta > 1e4",
              "if (sx_nb_boundary) { sx_fx[, c(\"se\", \"df\", \"statistic\", \"p\", \"log10_p\", \"ci_low\", \"ci_high\")] <- NA_real_",
              "  sx_checks <- c(sx_checks, paste0(\"NB2 theta = \", signif(sx_theta, 6), \" is at the Poisson boundary \","
              " \"[l04.nb2.poisson_boundary]: inference withheld; the model was not switched to Poisson.\")) }"]
    if m.link_ in ("log", "logit") and m.family != "ordinal" or m.family == "ordinal" and m.link_ == "logit":
        lab = "rate_ratio" if m.link_ == "log" else "odds_ratio"
        L += [f"sx_fx${lab} <- exp(sx_fx$estimate); sx_fx${lab}_ci_low <- exp(sx_fx$ci_low); "
              f"sx_fx${lab}_ci_high <- exp(sx_fx$ci_high)"]
    inf_txt = ("Wald z (asymptotic normal)" if m.inference == "z" or m.is_glmm else
               "t with Satterthwaite df (lmerTest)" if m.inference == "satterthwaite" else
               "t with Kenward-Roger df and adjusted covariance (pbkrtest)")
    L += [f"sx_tabs <- list(sx_table(\"Fixed effects\", sx_fx, notes = paste0({r_str('Inference: ' + inf_txt + '. CI '+ str(round(o.conf*100, 3)) + '% on the link scale')},",
          "  if (any(!sx_fx$estimable)) \"; columns with estimable = FALSE are aliased (not estimable) and keep their term ids\" else \"\", \".\")))"]
    if m.family == "ordinal":
        L += ["sx_th <- data.frame(threshold = names(sx_alpha), estimate = as.numeric(sx_alpha),",
              "  se = sqrt(diag(as.matrix(stats::vcov(sx_fit)))[names(sx_alpha)]), stringsAsFactors = FALSE)",
              "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Thresholds\", sx_th, notes = \"Cumulative-link thresholds "
              "theta_j on the link scale: P(Y <= j | u) = F(theta_j - x'beta - z'u).\")"]
    return L


def _vc_fit_lines(m: MB.StructuredModel, eng: str) -> list[str]:
    approx = m.approximation_label()
    return [
        "sx_vc <- sx_vc_rows(sx_G, sx_blocks, sx_sigma2)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Random effects (variance components)\", sx_vc, notes = "
        "\"Per block: variances, covariances and SD / correlations of the random effects (block ids are stable); "
        "'(residual)' is the Gaussian residual variance.\")",
        "sx_gl <- do.call(rbind, lapply(seq_len(sx_nb), function(j) { tb <- table(sx_d[[paste0(\"sx_g\", j)]])",
        "  data.frame(block_id = sx_blocks$id[j], group = sx_blocks$label[j], levels = length(tb), min_size = min(tb),",
        "    max_size = max(tb), stringsAsFactors = FALSE) }))",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Grouping levels\", sx_gl)",
        "sx_ic_n <- attr(sx_ll, \"nobs\"); if (is.null(sx_ic_n)) sx_ic_n <- nrow(sx_d)",
        f"sx_fit_tab <- data.frame(observations = nrow(sx_d), engine = {r_str(eng)}, family = {r_str(m.family)}, "
        f"link = {r_str(m.link_)}, estimation = {r_str(approx)}, logLik = as.numeric(sx_ll), parameters = sx_k,",
        "  AIC = tryCatch(stats::AIC(sx_fit), error = function(e) -2 * as.numeric(sx_ll) + 2 * sx_k),",
        "  BIC = tryCatch(stats::BIC(sx_fit), error = function(e) -2 * as.numeric(sx_ll) + log(sx_ic_n) * sx_k), BIC_n = sx_ic_n,",
        "  sigma2_residual = sx_sigma2, nb2_theta = sx_theta, gamma_shape = sx_shape, converged = isTRUE(sx_conv$converged),",
        "  max_abs_gradient = sx_conv$max_abs_gradient, hessian = sx_conv$hessian, singular = sx_sing,",
        "  optimizer = sx_conv$optimizer, stringsAsFactors = FALSE)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Model fit\", sx_fit_tab, notes = paste0(\"logLik of the fitted \","
        f" {r_str(approx)}, \". AIC = -2 logLik + 2 k, BIC = -2 logLik + log(BIC_n) k with k = every likelihood \","
        "  \"parameter (logLik df) and BIC_n = the number of observations the fitted object reports. Compare \","
        "  \"information criteria only between models with the same likelihood (family, link, engine, approximation, \","
        "  \"ML vs REML) on the same rows.\"))",
        "sx_re <- tryCatch(sx_re_modes(sx_fit, " + r_str(eng) + ", sx_nb), error = function(e) NULL)",
        "sx_vals <- list(engine = " + r_str(eng) + ", beta = as.list(sx_beta), beta_names = I(names(sx_beta)),",
        "  V = unname(lapply(seq_len(nrow(sx_V)), function(i) I(as.numeric(sx_V[i, ])))), V_names = I(colnames(sx_V)),",
        "  G = lapply(sx_G, function(g) list(effects = I(colnames(g)), matrix = unname(lapply(seq_len(nrow(g)),",
        "    function(i) I(as.numeric(g[i, ])))))), sigma2 = sx_sigma2, theta = sx_theta, shape = sx_shape,",
        "  logLik = as.numeric(sx_ll), k = sx_k, rows = I(sx_rows), conv = sx_conv,",
        "  ranef = if (is.null(sx_re)) NULL else as.list(sx_re))",
        "if (exists(\"sx_alpha\")) sx_vals$alpha <- as.list(sx_alpha)",
    ]


def _contrast_lines(des: MB.Design, o: StructOptions, m: MB.StructuredModel) -> list[str]:
    """L09: explicit contrasts L b (simple slopes at declared moderator values) with SE sqrt(L V L') and the model's
    df method (Satterthwaite contrast df via lmerTest::contestMD for t inference; z otherwise)."""
    L = ["sx_cr <- list()"]
    for c in o.contrasts:
        w = c["weights"]
        rn = [des.r_names[des.columns.index(k)] for k in w]
        L += [f"sx_L <- stats::setNames(rep(0, length(sx_beta)), names(sx_beta)); sx_L[{r_vec(rn)}] <- "
              f"{r_vec([float(x) for x in w.values()])}",
              "sx_cest <- sum(sx_L * sx_beta); sx_cse <- sqrt(as.numeric(t(sx_L) %*% sx_V[names(sx_beta), names(sx_beta)] %*% sx_L))",
              "sx_cdf <- if (inherits(sx_fit, \"lmerModLmerTest\") && all(is.finite(sx_df[sx_ok]))) "
              f"tryCatch(lmerTest::contest1D(sx_fit, sx_L, ddf = {r_str('Kenward-Roger' if m.inference == 'kenward_roger' else 'Satterthwaite')})$df, "
              "error = function(e) NA_real_) else Inf",
              "sx_cstat <- sx_cest / sx_cse",
              f"sx_cr[[length(sx_cr) + 1]] <- data.frame(contrast = {r_str(c.get('label', ''))}, estimate = sx_cest, "
              "se = sx_cse, df = ifelse(is.finite(sx_cdf), sx_cdf, NA_real_), statistic = sx_cstat, "
              "p = sx_p_t(sx_cstat, sx_cdf), log10_p = sx_log10p_t(sx_cstat, sx_cdf), stringsAsFactors = FALSE)"]
    L += ["sx_ctab <- do.call(rbind, sx_cr)",
          "if (exists(\"sx_nb_boundary\") && isTRUE(sx_nb_boundary)) sx_ctab[, c(\"se\", \"df\", \"statistic\", \"p\", "
          "\"log10_p\")] <- NA_real_",
          "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Contrasts\", sx_ctab, notes = \"Explicit "
          "contrasts L b with SE sqrt(L V L') from the full fixed-effect covariance; df: the model's df method (z for "
          "GLMMs). A lower-order coefficient in a model with its interaction is conditional on the moderator = 0.\")"]
    return L


def _predict_lines(m: MB.StructuredModel, nd: str, title: str) -> list[str]:
    ginv = GINV_R[m.link_]
    L = [
        f"sx_ginv <- {ginv}",
        f"sx_Xn <- stats::model.matrix(stats::delete.response(stats::terms(sx_rhs)), {nd})",
        "sx_Xn <- sx_Xn[, sx_expect[sx_expect %in% colnames(sx_Xn)], drop = FALSE]",
        "sx_bb <- sx_beta[colnames(sx_Xn)]; sx_bb[is.na(sx_bb)] <- 0",
        "sx_eta0 <- as.numeric(sx_Xn %*% sx_bb)",
        "sx_off <- " + ("as.numeric(stats::model.offset(stats::model.frame(stats::delete.response(stats::terms(sx_fixed)), "
                        f"{nd})))" if m.offset else "rep(0, nrow(sx_Xn))"),
        "sx_eta0 <- sx_eta0 + sx_off",
        "sx_Vb <- sx_V[colnames(sx_Xn), colnames(sx_Xn), drop = FALSE]",
        "sx_se0 <- sqrt(rowSums((sx_Xn %*% sx_Vb) * sx_Xn))",
        f"sx_z <- stats::qnorm(1 - (1 - {r_num(0.95)}) / 2)",
        "sx_pr <- list()",
        f"for (i in seq_len(nrow({nd}))) {{",
        "  eta_c <- sx_eta0[i]; Zn <- numeric(); Gn <- list(); known <- character(); new <- character()",
        "  for (j in seq_len(sx_nb)) {",
        f"    zj <- stats::model.matrix(sx_zf[[j]], {nd}[i, , drop = FALSE])",
        f"    lev <- {nd}[[paste0(\"sx_g\", j)]][i]",
        "    if (is.na(lev)) { new <- c(new, sx_blocks$label[j]); Zn <- c(Zn, as.numeric(zj)); Gn[[length(Gn) + 1]] <- sx_G[[j]] }",
        "    else { known <- c(known, paste0(sx_blocks$label[j], \" = \", lev))",
        "      u <- sx_re[sx_re$block == j & sx_re$level == lev, ]",
        "      if (!nrow(u)) stop(paste0(\"group level \", lev, \" has no conditional mode\"))",
        "      uu <- stats::setNames(u$mode, u$effect); eta_c <- eta_c + sum(as.numeric(zj) * uu[colnames(zj)]) } }",
        "  Gb <- if (length(Gn)) as.matrix(Matrix::bdiag(Gn)) else matrix(0, 0, 0)",
        *(["  m30 <- eta_c; m60 <- eta_c  # identity link: E_u[x'b + z'u] = x'b exactly"] if m.link_ == "identity" else
          [f"  m30 <- if (length(Zn) <= 2) sx_marg(eta_c, Zn, Gb, sx_ginv, {Q_MARG}) else NA_real_",
           f"  m60 <- if (length(Zn) <= 2) sx_marg(eta_c, Zn, Gb, sx_ginv, {Q_CHECK}) else NA_real_"]),
        "  sx_pr[[i]] <- data.frame(row = i, known_groups = paste(known, collapse = \"; \"),",
        "    new_groups = paste(new, collapse = \"; \"), eta_fixed = sx_eta0[i], se_eta_fixed = sx_se0[i],",
        "    fixed_only = sx_ginv(sx_eta0[i]), fixed_ci_low = sx_ginv(sx_eta0[i] - sx_z * sx_se0[i]),",
        "    fixed_ci_high = sx_ginv(sx_eta0[i] + sx_z * sx_se0[i]), conditional = sx_ginv(eta_c), marginal = m30,",
        "    marginal_node_check = abs(m60 - m30), stringsAsFactors = FALSE)",
        "}",
        "sx_pred <- do.call(rbind, sx_pr)",
        f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table({r_str(title)}, sx_pred, notes = paste0(\"fixed_only = g^-1(x'b + \","
        "  \"offset); conditional = g^-1(x'b + offset + z'u_hat) for known groups (new groups: u = 0); marginal = \","
        f"  \"E_u[g^-1(...)] over the random effects of the new groups (Gauss-Hermite, {Q_MARG} nodes per dimension; \","
        f"  \"marginal_node_check = |Q{Q_CHECK} - Q{Q_MARG}|). Intervals: fixed-effect uncertainty only (plug-in, Wald z \","
        "  \"on the link scale, 95%); they are not prediction intervals for a future observation.\"))",
        "sx_vals$predictions <- as.list(sx_pred)",
    ]
    return L


def _vpc_lines(ds: Dataset, m: MB.StructuredModel, o: StructOptions) -> list[str]:
    rows = o.vpc_at or [{}]
    L = _newdata(ds, m, rows, "sx_vd")
    if m.family == "gaussian":
        resid, scale = "sx_sigma2", "Gaussian: residual variance sigma^2"
    elif m.family in ("binomial", "ordinal"):
        resid, scale = LATENT_VAR[m.link_], f"latent scale ({m.link_}: residual variance {LATENT_VAR[m.link_]})"
    else:
        resid, scale = None, ("Poisson observation scale, lognormal approximation ln(1 + 1/lambda), "
                              "lambda = exp(eta_fixed + sum v_j / 2) at the declared covariates (Nakagawa et al. 2017)")
    L += ["sx_vr <- list()", "for (i in seq_len(nrow(sx_vd))) {",
          "  v <- vapply(seq_len(sx_nb), function(j) { z <- as.numeric(stats::model.matrix(sx_zf[[j]], sx_vd[i, , drop = FALSE]))",
          "    as.numeric(t(z) %*% sx_G[[j]] %*% z) }, 0)"]
    if resid is None:
        L += ["  Xv <- stats::model.matrix(stats::delete.response(stats::terms(sx_rhs)), sx_vd[i, , drop = FALSE])",
              "  bb <- sx_beta[colnames(Xv)]; bb[is.na(bb)] <- 0",
              "  ev <- as.numeric(Xv %*% bb) + " + ("as.numeric(stats::model.offset(stats::model.frame("
                                                     "stats::delete.response(stats::terms(sx_fixed)), sx_vd[i, , drop = FALSE])))"
                                                     if m.offset else "0"),
              "  lam <- exp(ev + sum(v) / 2); re <- log(1 + 1 / lam)"]
    else:
        L.append(f"  re <- {resid}")
    L += ["  tot <- sum(v) + re",
          "  sx_vr[[i]] <- data.frame(row = i, block_id = c(sx_blocks$id, \"all random effects\"), group = c(sx_blocks$label, \"(sum)\"),",
          "    variance_at_x = c(v, sum(v)), residual_variance = re, vpc = c(v, sum(v)) / tot, stringsAsFactors = FALSE)",
          "}",
          "sx_vpc <- do.call(rbind, sx_vr)",
          f"sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Variance partition (VPC)\", sx_vpc, notes = paste0(\"VPC_j(x) = \","
          f"  \"z'G_j z / (sum_k z'G_k z + residual); scale: \", {r_str(scale)}, \". Plug-in estimates (no interval). \","
          "  \"With random slopes the VPC depends on x; crossed blocks are each normalized by the same total.\"))",
          "sx_vals$vpc <- as.list(sx_vpc)"]
    return L


def _diag_lines(ds: Dataset, m: MB.StructuredModel, eng: str, o: StructOptions) -> list[str]:
    a = _a(ds)
    fam = m.family
    if fam == "ordinal":
        return ["sx_vals$diagnostics <- list(note = \"Residual diagnostics for cumulative-link mixed models are not "
                "offered; random-effect modes are shown.\")"]
    y = "sx_d$sx_y" if (fam == "binomial" and not m.trials) else f"sx_d${a(m.outcome)}"
    ntr = f"sx_d${a(m.trials)}" if m.trials else "1"
    L = [f"sx_yv <- as.numeric({y}); sx_ntr <- {ntr}"]
    if fam == "binomial":
        L += ["sx_muc <- sx_ntr * sx_mu",   # fitted() of a binomial glmer is the probability
              "sx_pear <- (sx_yv - sx_muc) / sqrt(sx_ntr * sx_mu * (1 - sx_mu))",
              "sx_dev_i <- 2 * (ifelse(sx_yv > 0, sx_yv * log(sx_yv / sx_muc), 0) + ifelse(sx_ntr - sx_yv > 0, "
              "(sx_ntr - sx_yv) * log((sx_ntr - sx_yv) / (sx_ntr - sx_muc)), 0))"]
    elif fam == "poisson":
        L += ["sx_muc <- sx_mu; sx_pear <- (sx_yv - sx_mu) / sqrt(sx_mu)",
              "sx_dev_i <- 2 * (ifelse(sx_yv > 0, sx_yv * log(sx_yv / sx_mu), 0) - (sx_yv - sx_mu))"]
    elif fam == "nb2":
        L += ["sx_muc <- sx_mu; sx_pear <- (sx_yv - sx_mu) / sqrt(sx_mu + sx_mu^2 / sx_theta)",
              "sx_dev_i <- 2 * (ifelse(sx_yv > 0, sx_yv * log(sx_yv / sx_mu), 0) - (sx_yv + sx_theta) * "
              "log((sx_yv + sx_theta) / (sx_mu + sx_theta)))"]
    elif fam == "gamma":
        L += ["sx_muc <- sx_mu; sx_pear <- (sx_yv - sx_mu) / sx_mu",
              "sx_dev_i <- 2 * (-log(sx_yv / sx_mu) + (sx_yv - sx_mu) / sx_mu)"]
    else:
        L += ["sx_muc <- sx_mu; sx_pear <- (sx_yv - sx_mu) / sqrt(sx_sigma2)", "sx_dev_i <- (sx_yv - sx_mu)^2"]
    L += ["sx_devr <- sign(sx_yv - sx_muc) * sqrt(pmax(sx_dev_i, 0))",
          "sx_disp <- sum(sx_pear^2) / (nrow(sx_d) - sx_k)",
          "sx_dtab <- data.frame(quantity = c(\"Pearson chi-square\", \"residual df (n - likelihood parameters)\", "
          "\"dispersion ratio\", \"Pearson residual SD\", \"deviance residual SD\"),",
          "  value = c(sum(sx_pear^2), nrow(sx_d) - sx_k, sx_disp, stats::sd(sx_pear), stats::sd(sx_devr)), "
          "stringsAsFactors = FALSE)"]
    if fam in ("poisson", "nb2"):
        p0 = "exp(-sx_mu)" if fam == "poisson" else "(sx_theta / (sx_theta + sx_mu))^sx_theta"
        L += [f"sx_p0 <- {p0}",
              "sx_dtab <- rbind(sx_dtab, data.frame(quantity = c(\"observed zeros\", \"expected zeros (conditional)\"), "
              "value = c(sum(sx_yv == 0), sum(sx_p0)), stringsAsFactors = FALSE))"]
    L += ["sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Residual diagnostics\", sx_dtab, notes = paste0(\"Conditional \","
          "  \"residuals (random effects at their modes). Pearson (y - mu) / sqrt(V(mu)) with the family variance \","
          f"  {r_str({'gamma': 'function V = mu^2 (unit variance; the ratio estimates the Gamma dispersion 1/shape)', 'gaussian': 'sigma^2', 'nb2': 'mu + mu^2/theta', 'poisson': 'mu', 'binomial': 'n p (1 - p)'}[fam])},",
          "  \". Dispersion ratio = Pearson chi-square / (n - number of likelihood parameters): a descriptive check. \","
          "  \"Zero counts are compared descriptively; this is not evidence of zero inflation and no zero-inflated \","
          "  \"model was fitted.\"))",
          "sx_vals$diagnostics <- list(pearson = sx_pear, deviance = sx_devr, fitted = sx_muc, dispersion = sx_disp)"]
    if eng in ("lmer", "glmer", "glmer.nb") and not m.trials:
        L += [f"sx_sim <- as.matrix(as.data.frame(stats::simulate(sx_fit, nsim = {int(o.nsim)}L, seed = {int(o.seed)}L)))",
              "storage.mode(sx_sim) <- \"double\"",
              "if (is.factor(sx_d$sx_y)) NULL",
              f"set.seed({int(o.seed) + 1}L); sx_U <- stats::runif(nrow(sx_d))",
              "sx_less <- rowSums(sx_sim < sx_yv); sx_eq <- rowSums(sx_sim == sx_yv)",
              f"sx_rq <- (sx_less + sx_U * (sx_eq + 1)) / ({int(o.nsim)} + 1)",
              "sx_vals$simulated <- list(nsim = " + str(int(o.nsim)) + "L, seed = " + str(int(o.seed)) + "L, less = sx_less, "
              "equal = sx_eq, U = sx_U, residual = sx_rq, ks_uniform_D = as.numeric(suppressWarnings(stats::ks.test(sx_rq, \"punif\"))$statistic))"]
    else:
        L += ["sx_vals$simulated <- list(note = \"Simulated residuals are offered for lme4 fits of single-response models.\")"]
    return L


def _influence_lines(m: MB.StructuredModel, eng: str, o: StructOptions) -> list[str]:
    return [
        "sx_lv <- levels(sx_d$sx_g1)",
        f"sx_inf_cap <- {int(o.max_influence_clusters)}L",
        "sx_inf <- list(); sx_Vi <- tryCatch(solve(sx_V[sx_ok, sx_ok, drop = FALSE]), error = function(e) NULL)",
        "for (L in utils::head(sx_lv, sx_inf_cap)) {",
        "  d2 <- droplevels(sx_d[sx_d$sx_g1 != L, , drop = FALSE]); w <- character()",
        "  f2 <- withCallingHandlers(tryCatch(sx_fit_fun(d2), error = function(e) e), warning = function(x) {",
        "    w <<- c(w, conditionMessage(x)); invokeRestart(\"muffleWarning\") })",
        "  if (inherits(f2, \"error\")) { sx_inf[[L]] <- data.frame(cluster = L, status = \"failed\", detail = conditionMessage(f2),",
        "      cooks_distance = NA_real_, max_abs_dfbeta_se = NA_real_, stringsAsFactors = FALSE); next }",
        "  b2 <- if (" + r_str(eng) + " == \"clmm\") f2$beta else if (" + r_str(eng) + " == \"GLMMadaptive\") "
        "GLMMadaptive::fixef(f2) else lme4::fixef(f2)",
        "  db <- (sx_beta[sx_ok] - b2[sx_ok])",
        "  cd <- if (is.null(sx_Vi) || anyNA(db)) NA_real_ else as.numeric(t(db) %*% sx_Vi %*% db) / length(sx_ok)",
        "  sx_inf[[L]] <- data.frame(cluster = L, status = if (length(w)) \"warning\" else \"ok\", detail = paste(w, collapse = \"; \"),",
        "    cooks_distance = cd, max_abs_dfbeta_se = max(abs(db) / sx_se[sx_ok], na.rm = TRUE), stringsAsFactors = FALSE)",
        "}",
        "sx_inf <- do.call(rbind, sx_inf)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Cluster-deletion influence\", sx_inf, notes = paste0(\"Each \","
        "  \"cluster of the first random-effect block was left out and the SAME model refitted (same engine, \","
        "  \"approximation, options). Cook's distance = db' V^-1 db / p with V the full-data covariance. Refits: \","
        "  sum(sx_inf$status == \"ok\"), \" ok, \", sum(sx_inf$status == \"warning\"), \" with warnings, \","
        "  sum(sx_inf$status == \"failed\"), \" failed (failures are listed, never dropped)\","
        "  if (length(sx_lv) > sx_inf_cap) paste0(\"; only the first \", sx_inf_cap, \" of \", length(sx_lv), \" clusters\") else \"\", \".\"))",
        "sx_vals$influence <- as.list(sx_inf)",
    ]


def _recommend_lines(m: MB.StructuredModel, eng: str) -> list[str]:
    L = ["sx_rec <- list()",
         "if (sx_sing) sx_rec[[length(sx_rec) + 1]] <- data.frame(id = \"rec.singular\", evidence = \"boundary (singular) "
         "fit\", suggestion = \"consider removing the random-effect correlation or the component with variance near "
         "zero (see Random effects); fit it yourself and compare on the same rows\", stringsAsFactors = FALSE)"]
    if m.family == "nb2":
        L.append("if (isTRUE(sx_theta > 1e4)) sx_rec[[length(sx_rec) + 1]] <- data.frame(id = \"rec.nb2_poisson\", "
                 "evidence = paste0(\"theta = \", signif(sx_theta, 4)), suggestion = \"a Poisson GLMM may describe the "
                 "data; fit it explicitly (the NB2 fit is kept)\", stringsAsFactors = FALSE)")
    if m.family == "poisson":
        L.append("if (exists(\"sx_disp\") && is.finite(sx_disp) && stats::pchisq(sum(sx_pear^2), nrow(sx_d) - sx_k, "
                 "lower.tail = FALSE) < 0.05) sx_rec[[length(sx_rec) + 1]] <- data.frame(id = \"rec.overdispersion\", "
                 "evidence = paste0(\"Pearson dispersion ratio \", signif(sx_disp, 4), \" (approximate chi-square p < "
                 "0.05)\"), suggestion = \"consider an NB2 GLMM; fit it explicitly and compare on the same rows (the "
                 "Poisson fit is kept)\", stringsAsFactors = FALSE)")
    L += ["sx_rec <- if (length(sx_rec)) do.call(rbind, sx_rec) else data.frame(id = character(), evidence = character(), "
          "suggestion = character())",
          "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Suggestions (not applied)\", sx_rec, notes = \"Evidence-based "
          "suggestions only: the fitted model is never refitted or replaced automatically [l12.recommend.auto_refit].\")",
          "list(tables = sx_tabs, checks = sx_checks, n_used = nrow(sx_d), n_excluded = sx_n_excl, values = sx_vals, "
          "plot_issues = I(if (exists(\"sx_plot_issues\")) sx_plot_issues else character()))"]
    return L


# -------------------------------------------------------------------------------------------------- run

def run(session: Any, ds: Dataset, s: Any, opts: StructOptions | None = None) -> tuple[AnalysisResult, dict[str, bytes]]:
    from .framework import _alias_map, _as_list, _parse_table, _rename
    from .measurement import record

    from .mixed import view

    o = opts or StructOptions(conf=getattr(s, "conf", 0.95))
    ds2 = view(ds, s) if hasattr(s, "treatments") else ds
    m, des, flags = validate(ds2, s, o)
    if o.plots:
        o.plot_paths = [session.new_plot_path().as_posix() for _ in range(3)]
    if o.trajectory_x is not None and (o.trajectory_x not in _fixed_vars(m) or ds2.var(o.trajectory_x).is_categorical):
        raise StructInputError("The trajectory variable must be a numeric fixed predictor of the model.")
    body = build_script(ds2, m, des, o)
    eng = m.selected_engine()
    from . import long_struct as LS
    long_active = LS.active(m)
    pk = (ENGINE_PACKAGES.get(eng) or LS.ENGINE_PACKAGES[eng]) + (["lmerTest"] if long_active and eng == "lmer"
                                                                    else []) + \
        (["splines"] if m.growth and m.growth.get("form") in ("ns", "bs") else []) + (["pbkrtest"] if m.inference == "kenward_roger" else []) + \
        (["detectseparation"] if m.family == "binomial" else []) + (["ggplot2"] if o.plots else [])
    title = f"Structured mixed model: {MB.FAMILY_TEXT[m.family]} ({m.approximation_label()})"
    kind = LS.KIND if long_active else KIND
    if long_active:
        title = "Longitudinal model: " + ", ".join(
            x for x in ((f"{m.growth['form']} growth" if m.growth else ""),
                        (f"residual {m.residual['structure']}" if m.residual else ""),
                        ("within-between" if m.wb else ""),
                        (f"nonlinear {m.nonlinear['model']}" if m.nonlinear else "")) if x) + f" ({eng})"
    inputs = {"analysis": kind, "model": m.to_dict(), "options": o.__dict__,
              "formula": MB.formula_text(m), "filters": [f.describe() for f in ds2.filters]}
    result, raw = session.run(ds2, kind=kind, title=title, body=body, packages=pk, inputs=inputs)
    result.missing_data = ("Complete cases on every model variable (listwise); likelihood-based estimates are valid "
                           "under MAR given the model, an assumption the data cannot verify.")
    result.seed = o.seed
    record(result, ds2)
    names = _alias_map(ds2)
    result.values["model_spec"] = m.to_dict()
    result.values["formula"] = MB.formula_text(m)
    result.values["engine_choice"] = eng
    result.values["approximation"] = m.approximation_label()
    result.values["design"] = {"columns": des.columns, "labels": des.labels, "term_ids": des.term_ids,
                               "rank": des.rank, "nonestimable": des.nonestimable}
    result.values["flags"] = [f.as_dict() for f in flags]
    for fl in flags:
        result.messages.append(f"Check: {fl.as_dict()['reason']}: {fl.detail} [{fl.rid}]")
        if result.status is Status.OK:
            result.status = Status.WARNING
    if raw is None:
        result.messages = [_rename(x, names) for x in result.messages]
        return result, {}
    if isinstance(raw.get("refusal"), dict):
        rf = raw["refusal"]
        ref = Refused(str(rf.get("id")), _rename(str(rf.get("detail", "")), names))
        result.status = Status.FAILED
        result.values["refusal"] = ref.as_dict()
        result.messages.insert(0, ref.text())
        result.n_used = raw.get("n_used")
        return result, {}
    for t in _as_list(raw.get("tables")):
        tab = _parse_table(t, names, {f"sx_g{j}": b.group_text(lambda v: ds2.var(v).display_name)
                                      for j, b in enumerate(m.random, 1)})
        result.tables.append(tab)
    result.n_used = raw.get("n_used")
    result.values["n_excluded"] = raw.get("n_excluded")
    vals = raw.get("values") or {}
    result.values["fit"] = vals
    fit_est = {}
    fx = next((t for t in result.tables if t.name == "Fixed effects"), None)
    if fx is not None:
        ci, ei = fx.columns.index("column_id"), fx.columns.index("estimate")
        fit_est = {r[ci]: r[ei] for r in fx.rows}
    disp = lambda v: ds2.var(v).display_name  # noqa: E731
    result.values["equation"] = MB.equation(m, {"fixed": {**fit_est, **{
        MB.term_id(t): fit_est.get(f"col:{'*'.join(k.tid() for k in t)}") for t in m.fixed}}}, disp)
    for c in _as_list(raw.get("checks")):
        c = _rename(str(c), names)
        result.messages.append(f"Check: {c}")
        if result.status is Status.OK:
            result.status = Status.WARNING
        if "[l02.singular]" in c:
            result.values["flags"].append(Flag("l02.singular", "boundary fit").as_dict())
        if "[l04.nb2.poisson_boundary]" in c:
            result.values["flags"].append(Flag("l04.nb2.poisson_boundary", c).as_dict())
    if long_active:
        LS.post(result, ds2, m, des, o)
    result.messages = [_rename(x, names) for x in result.messages]
    from pathlib import Path

    artifacts: dict[str, bytes] = {}
    for pth in o.plot_paths:
        pp = Path(pth)
        if pp.is_file():
            artifacts[f"plots/{pp.name}"] = pp.read_bytes()
            result.plots.append(f"plots/{pp.name}")
    for note in _as_list(raw.get("plot_issues")):
        result.messages.append(f"Plot note: {note}")
    return result, artifacts


def recommendation_action(action: str) -> None:
    """D19: suggestions are never applied by the program. Any automatic refit / replacement request is refused."""
    if action in ("auto_refit", "replace", "apply"):
        raise Refused("l12.recommend.auto_refit", f"requested action {action!r}")
    if action == "claim_zero_inflation":
        raise Refused("l12.zero_inflation_claim", "requested from the zero-count diagnostic")
    raise ValueError(f"unknown action {action!r}")


# ------------------------------------------------------------------------------------------- L11 comparison

COMPARE_TESTS = {"lrt": "likelihood-ratio test (chi-square; ML refits for fixed effects)",
                 "chibar": "boundary LRT: 50:50 mixture of chi-square(0) and chi-square(1) (Self & Liang 1987)",
                 "pboot": "parametric bootstrap LRT (pbkrtest::PBmodcomp, seeded)",
                 "naive": "ordinary chi-square LRT at the boundary (refused)", "ic": "AIC / BIC only"}


def _same_likelihood(ma: MB.StructuredModel, mb: MB.StructuredModel) -> None:
    if (ma.outcome, ma.trials, ma.offset) != (mb.outcome, mb.trials, mb.offset):
        raise Refused("l11.compare.incompatible_likelihood", "different response, trials or exposure offset")
    if (ma.family, ma.link_) != (mb.family, mb.link_):
        raise Refused("l11.compare.incompatible_likelihood", f"{ma.family}/{ma.link_} vs {mb.family}/{mb.link_}")
    if (ma.approximation, ma.selected_engine(), ma.nagq if ma.approximation == "aghq" else 0) != \
            (mb.approximation, mb.selected_engine(), mb.nagq if mb.approximation == "aghq" else 0):
        raise Refused("l04.compare.unlike_approximation",
                      f"{ma.approximation_label()} ({ma.selected_engine()}) vs {mb.approximation_label()} "
                      f"({mb.selected_engine()})")
    if ma.method != mb.method:
        raise Refused("l11.compare.incompatible_likelihood", f"{ma.method} vs {mb.method} likelihood")


def compare_check(a: AnalysisResult, b: AnalysisResult) -> dict[str, Any]:
    """Eligibility of two fitted structured results for a likelihood comparison or IC ranking (L11): same response,
    rows, offset, family / link, engine and approximation, ML/REML; REML only with identical fixed effects."""
    ma = MB.StructuredModel.from_dict(a.values["model_spec"])
    mb = MB.StructuredModel.from_dict(b.values["model_spec"])
    _same_likelihood(ma, mb)
    ra, rb = (a.values.get("fit") or {}).get("rows"), (b.values.get("fit") or {}).get("rows")
    if ra is None or rb is None or list(ra) != list(rb):
        raise Refused("l11.compare.different_sample", "the analysed rows differ")
    same_fixed = set(ma.fixed) == set(mb.fixed)
    if ma.method == "REML" and not same_fixed:
        raise Refused("l11.compare.reml_different_fixed", "REML fits with different fixed terms")
    return {"same_fixed": same_fixed, "same_random": set(ma.random) == set(mb.random)}


def _random_relation(small: MB.StructuredModel, large: MB.StructuredModel) -> tuple[str, int, int]:
    """(kind, df, boundary variances): 'interior' (only covariances set to 0), 'boundary1' (one scalar variance
    component removed), 'boundary' (more variance parameters on the boundary), 'not_nested'."""
    s, l_ = list(small.random), list(large.random)
    if not set(s) <= set(l_) or len(s) == len(l_):
        # correlated -> independent version of the same block
        if len(s) == len(l_):
            diff = [(a, b) for a, b in zip(sorted(s, key=MB.RandomBlock.bid), sorted(l_, key=MB.RandomBlock.bid))
                    if a != b]
            df = 0
            for a, b in diff:
                if a.group == b.group and a.intercept == b.intercept and a.slopes == b.slopes and \
                        (not a.correlated) and b.correlated:
                    df += b.n_cov_params() - a.n_cov_params()
                else:
                    return "not_nested", 0, 0
            return ("interior", df, 0) if df else ("not_nested", 0, 0)
        return "not_nested", 0, 0
    extra = [b for b in l_ if b not in s]
    nvar = sum(b.n_effects() for b in extra)
    df = sum(b.n_cov_params() for b in extra)
    if nvar == 1 and df == 1:
        return "boundary1", 1, 1
    return "boundary", df, nvar


def compare(session: Any, ds: Dataset, small: Any, large: Any, test: str = "lrt", B: int = 1000,
            seed: int = 20261214) -> tuple[AnalysisResult, dict]:
    """L11: compare two nested structured models on the same rows. Fixed-effect differences: LRT on ML fits (REML
    specifications are refitted by ML, labelled). Random-effect differences (same fixed part): REML or ML as
    specified; a variance on the boundary uses the 50:50 chi-bar mixture (one scalar component) or the parametric
    bootstrap; the ordinary chi-square there is refused."""
    from dataclasses import replace

    ms, ml = model_of(small), model_of(large)
    if test not in COMPARE_TESTS:
        raise StructInputError(f"unknown test {test!r}")
    _same_likelihood(ms, ml)
    fs, fl = MB._frame(ds, ms), MB._frame(ds, ml)
    if list(fs.index) != list(fl.index):
        raise Refused("l11.compare.different_sample", f"{len(fs)} vs {len(fl)} analysed rows")
    same_fixed = set(ms.fixed) == set(ml.fixed)
    if not same_fixed:
        if not set(ms.fixed) <= set(ml.fixed) or set(ms.random) != set(ml.random):
            raise Refused("l11.compare.incompatible_likelihood", "the models are not nested (fixed part)")
        if test in ("chibar", "naive"):
            raise StructInputError("a fixed-effect comparison uses the ordinary LRT on ML fits")
        relation, df, nb = "fixed", 0, 0
        if ms.method == "REML":
            ms, ml = replace(ms, method="ML"), replace(ml, method="ML")
    else:
        relation, df, nb = _random_relation(ms, ml)
        if relation == "not_nested":
            raise Refused("l11.compare.incompatible_likelihood", "the random parts are not nested")
        if relation.startswith("boundary"):
            if test in ("naive", "lrt"):
                raise Refused("l11.compare.boundary_naive",
                              f"{nb} variance parameter(s) on the boundary under the smaller model")
            if test == "chibar" and relation != "boundary1":
                raise Refused("l11.compare.boundary_naive", "the 50:50 mixture holds for one scalar variance "
                                                            "component only; use the parametric bootstrap")
        elif test in ("chibar",):
            raise StructInputError("no parameter is on the boundary: use the ordinary LRT")
    o = StructOptions(diagnostics=False)
    ra, _ = run(session, ds, MB.with_options(ms), o)
    rb, _ = run(session, ds, MB.with_options(ml), o)
    out = AnalysisResult(kind=KIND_COMPARE, title="Structured mixed model comparison", engine=rb.engine,
                         script=ra.script + "\n# ---- larger model ----\n" + rb.script,
                         inputs={"small": ms.to_dict(), "large": ml.to_dict(), "test": test, "B": B, "seed": seed})
    from ..core.schema import Table

    for r in (ra, rb):
        if r.status is Status.FAILED:
            out.status = Status.FAILED
            out.messages = ["A model could not be fitted: " + "; ".join(r.messages)]
            return out, {}
    lla, llb = ra.values["fit"]["logLik"], rb.values["fit"]["logLik"]
    ka, kb = ra.values["fit"]["k"], rb.values["fit"]["k"]
    T = max(0.0, 2 * (llb - lla))
    from scipy import stats as st

    if relation == "fixed":
        df = kb - ka
    p, method, extra = None, COMPARE_TESTS[test], {}
    if test == "lrt":
        p = float(st.chi2.sf(T, df))
    elif test == "chibar":
        p = 0.5 * float(st.chi2.sf(T, 1)) if T > 0 else 1.0
    elif test == "pboot":
        pb = _pboot(session, ds, ms, ml, B, seed)
        p, extra = pb["p"], pb
    fa, fb = (pd_row(ra), pd_row(rb))
    rows = [["smaller", MB.formula_text(ms), lla, ka, fa["AIC"], fa["BIC"]],
            ["larger", MB.formula_text(ml), llb, kb, fb["AIC"], fb["BIC"]]]
    out.tables.append(Table(name="Models compared", columns=["model", "formula", "logLik", "parameters", "AIC", "BIC"],
                            rows=rows, notes=f"Same {len(fl)} rows; {ms.approximation_label()}; AIC/BIC from the "
                                             f"fitted objects (BIC_n = {fb['BIC_n']})."))
    out.tables.append(Table(name="Likelihood-ratio test", columns=["statistic", "df", "p", "method", "relation"],
                            rows=[[T, df, p, method, relation]] if test != "ic" else [],
                            notes=("Fixed-effect comparison on ML fits." if relation == "fixed" else
                                   "Random-effect comparison with identical fixed effects.")
                                  + (f" Parametric bootstrap: B = {B}, seed {seed}, valid samples "
                                     f"{extra.get('valid')}, failed {extra.get('failed')}." if test == "pboot" else "")))
    out.values.update({"T": T, "df": df, "p": p, "relation": relation, "logLik": [lla, llb], "k": [ka, kb],
                       "pboot": extra or None})
    out.n_used = len(fl)
    return out, {}


def pd_row(res: AnalysisResult) -> dict[str, Any]:
    t = next(t for t in res.tables if t.name == "Model fit")
    return dict(zip(t.columns, t.rows[0]))


def _pboot(session: Any, ds: Dataset, ms: MB.StructuredModel, ml: MB.StructuredModel, B: int, seed: int) -> dict:
    """pbkrtest::PBmodcomp on the two lme4 fits (same rows); simulated LRTs and failures returned."""
    eng = ml.selected_engine()
    if eng not in ("lmer", "glmer"):
        raise Refused("l11.compare.boundary_naive", f"the parametric bootstrap is offered for lme4 fits ({eng})")
    a = _a(ds)
    lines = [f"sx_used <- {r_vec([a(v) for v in ml.variables()])}", "sx_d <- sx_complete(dat, sx_used)"]
    forms = []
    for tag, m in (("l", ml), ("s", ms)):
        for j, b in enumerate(m.random, 1):
            lines.append(f"sx_d$sx_{tag}{j} <- factor({_group_expr(ds, b.group, 'sx_d')})")
        f, _ = MB.r_formula(m, a, {b.group: "" for b in m.random})
        rp = " + ".join(f"({' + '.join((['1'] if b.intercept else ['0']) + [MB._r_tok(s, a) for s in b.slopes])} "
                        f"{'|' if b.correlated else '||'} sx_{tag}{j})" for j, b in enumerate(m.random, 1))
        forms.append(f"{f} + {rp}")
    if eng == "lmer":
        fit = lambda f: f"lme4::lmer({f}, data = sx_d, REML = {'TRUE' if ml.method == 'REML' else 'FALSE'})"  # noqa
    else:
        famr = {"binomial": f"stats::binomial(link = {r_str(ml.link_)})", "poisson": "stats::poisson()"}[ml.family]
        fit = lambda f: f"lme4::glmer({f}, data = sx_d, family = {famr})"  # noqa
    lines += [f"sx_fl <- {fit(forms[0])}", f"sx_fs <- {fit(forms[1])}",
              f"sx_pb <- pbkrtest::PBmodcomp(sx_fl, sx_fs, nsim = {int(B)}L, seed = {int(seed)}L)",
              "sx_ref <- as.numeric(sx_pb$ref)",
              "sx_result <- list(p = sx_pb$test[\"PBtest\", \"p.value\"], LRT = sx_pb$test[\"LRT\", \"stat\"], "
              f"valid = sum(is.finite(sx_ref)), failed = {int(B)}L - sum(is.finite(sx_ref)), ref = sx_ref)"]
    res, raw = session.run(ds, kind=KIND_COMPARE, title="parametric bootstrap", body="\n".join(lines) + "\n",
                           packages=["lme4", "pbkrtest"], inputs={})
    if raw is None:
        raise StructInputError("; ".join(res.messages))
    return {k: raw.get(k) for k in ("p", "LRT", "valid", "failed", "ref")}


# ------------------------------------------------------------------------- registration (ws_mixed hooks)

FAMILY_KEY = "Mixed & longitudinal"
_TEXT_OPTS = ("formula", "crossed")


def _ctx_model(ctx_ds: Dataset, vars_: dict, opts: dict) -> MB.StructuredModel:
    y = vars_["outcome"][0]
    text = f"{'`' + y + '`'} ~ {opts['formula']}"
    crossed = []
    for part in str(opts.get("crossed") or "").split(";"):
        bits = [b.strip() for b in part.replace("×", "x").split(" x ") if b.strip()]
        if len(bits) == 2:
            crossed.append(tuple(bits))
    fam = opts["family"]
    return MB.parse_formula(text, set(ctx_ds.variables), family=fam, link=opts["link"] or None,
                            method=opts["method"], inference=opts["inference"],
                            approximation=opts["approximation"] if fam != "gaussian" else None,
                            nagq=int(opts["nagq"]), crossed=crossed)


def _spec_check(ds: Dataset, vars_: dict, opts: dict) -> None:
    validate(ds, _ctx_model(ds, vars_, opts), StructOptions(conf=opts["conf"]))


def _spec_build(ctx: Any) -> str:
    m = _ctx_model(ctx.ds, ctx.vars, ctx.opts)
    _, des, _ = validate(ctx.ds, m, StructOptions(conf=ctx.opts["conf"]))
    body = build_script(ctx.ds, m, des, StructOptions(conf=ctx.opts["conf"]))
    # the Analysis Builder shows an R-side refusal as a stopped run with its id (no tables)
    return body + ("if (!is.null(sx_result$refusal)) stop(paste0(\"Refused [\", sx_result$refusal$id, \"]: \", "
                   "sx_result$refusal$detail))\n")


def specs() -> list:
    from .framework import CONF, AnalysisSpec, Option, Slot

    fams = [(k, v) for k, v in MB.FAMILY_TEXT.items()]
    links = [("", "family default")] + [(k, k) for k in ("identity", "logit", "probit", "cloglog", "log")]
    return [AnalysisSpec(
        KIND, FAMILY_KEY, "Structured mixed model (formula editor)",
        "Mixed model from a structured formula of registered variables: nested / crossed random intercepts, correlated "
        "or independent random slopes, Gaussian / binomial / Poisson / NB2 / Gamma / ordinal families, Laplace or "
        "adaptive quadrature; explicit estimation and inference. The full builder is in Structured Mixed Models.",
        [Slot("outcome", "Outcome", "any", 1, 1)],
        [Option("formula", "Model terms (e.g. x * time + (1 + time | person))", "text", ""),
         Option("crossed", "Declared crossings (a x b; ...)", "text", ""),
         Option("family", "Family", "choice", "gaussian", fams),
         Option("link", "Link", "choice", "", links),
         Option("method", "Estimation", "choice", "REML", [("REML", "REML"), ("ML", "ML")]),
         Option("inference", "Inference", "choice", "satterthwaite", [(k, v) for k, v in MB.INFERENCE.items()]),
         Option("approximation", "GLMM approximation", "choice", "laplace", list(APPROX_CHOICES)),
         Option("nagq", "Quadrature nodes per dimension", "int", MB.DEFAULT_AGHQ, min=5, max=50), CONF],
        ["lme4", "lmerTest", "GLMMadaptive", "ordinal"], _spec_build, check=_spec_check,
        missing_data="Complete cases on every model variable (listwise).")]


APPROX_CHOICES = (("laplace", "Laplace approximation"), ("aghq", "Adaptive Gauss-Hermite quadrature"))


def capabilities() -> dict:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    return {KIND: Capability(
        "L01", KIND, FeatureStatus.IMPLEMENTED_UNVERIFIED, FAMILY_KEY,
        design="observations nested in or crossed with declared grouping factors",
        roles={"outcome": "continuous / binary / count / positive / ordinal"},
        estimator="lme4 REML/ML; glmer / glmer.nb Laplace; glmer scalar-RI AGHQ; GLMMadaptive AGHQ; ordinal clmm",
        engine="R lme4 / lmerTest / pbkrtest / GLMMadaptive / ordinal",
        inference="t with Satterthwaite or Kenward-Roger df, or Wald z (GLMM: Wald z)",
        interval="Wald on the link scale with the declared df",
        estimand="conditional (subject-specific) fixed effects on the link scale; variance components",
        sample_policy="listwise complete cases on every model variable", alternatives=("two.sided",),
        packages=("lme4", "lmerTest", "pbkrtest", "GLMMadaptive", "ordinal"),
        operations=_ops(ordinary=True, code=True), contract_id="CON-L01-L05",
        reference_candidates=("PF113", "PF114", "PF118"),
        limitations=("Gamma Laplace refused (l05.gamma.laplace_unverified)", "AGHQ: one grouping factor",
                     "predictions: plug-in fixed-effect uncertainty only"))}


def typed_body(result: AnalysisResult, cap: Any, opts: dict) -> dict:
    """Schema 0.12 body from the numeric cells of the fixed-effects / variance tables (never display text)."""
    from ..core.typed_result import TypedResultError

    fx = [t for t in result.tables if t.name == "Fixed effects"]
    if len(fx) != 1:
        raise TypedResultError(f"{result.kind}: expected one 'Fixed effects' table")
    t = fx[0]
    rows = [dict(zip(t.columns, r)) for r in t.rows]
    for r in rows:
        if r["estimate"] is not None and not isinstance(r["estimate"], (int, float)):
            raise TypedResultError(f"non-numeric estimate {r['estimate']!r}")
    vc = next((x for x in result.tables if x.name.startswith("Random effects")), None)
    return {"sample": {"n": result.n_used, "rule": "listwise complete cases on every model variable",
                       "n_excluded": result.values.get("n_excluded", 0)},
            "estimand": {"quantity": cap.estimand, "model": result.values.get("model_spec"),
                         "approximation": result.values.get("approximation"),
                         "engine": result.values.get("engine_choice")},
            "effects": [{k: r.get(k) for k in ("column_id", "term_id", "estimate", "se", "df", "statistic", "p",
                                               "ci_low", "ci_high", "estimable")} for r in rows],
            "descriptives": {"variance_components": [dict(zip(vc.columns, r)) for r in vc.rows] if vc else []},
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict:
    from ..core.typed_result import TypedKind

    return {KIND: TypedKind(typed_body, {"estimand": ("quantity",)}, presentation_options=PAGE_OPTIONS)}


# StructOptions fields stored as the options of a workspace (page) result: presentation / post-fit settings, not part
# of the declared statistical configuration (kit W16.mixed.typed / W16.long.typed)
PAGE_OPTIONS = tuple(f for f in StructOptions.__dataclass_fields__ if f != "conf")


def _plot_lines(ds: Dataset, m: MB.StructuredModel, o: StructOptions) -> list[str]:
    """Optional figures from the SAME fit (never fatal): caterpillar of the random-effect modes +/- 1.96 conditional
    SD per block id; Pearson / conditional residuals vs fitted; trajectories (individual observed traces for the
    first 8 groups of block 1, the fixed-only curve and, for nonlinear links, the marginal curve over the observed
    range of `trajectory_x`, other numeric predictors at their analysed mean, factors at the reference level).
    The plotted data are stored in values (plot_data) so they can be verified without the images."""
    a = _a(ds)
    p1, p2, p3 = o.plot_paths
    L = ["sx_plot_issues <- character()", "sx_pd <- list()",
         "tryCatch({",
         "  if (!is.null(sx_re)) { cp <- sx_re; cp$block_id <- sx_blocks$id[cp$block]",
         "    cp$lo <- cp$mode - 1.96 * cp$cond_sd; cp$hi <- cp$mode + 1.96 * cp$cond_sd",
         "    cp$level <- stats::reorder(paste(cp$block_id, cp$level), cp$mode)",
         "    g <- ggplot2::ggplot(cp, ggplot2::aes(x = mode, y = level)) + ggplot2::geom_point(size = 0.8) +",
         "      ggplot2::geom_linerange(ggplot2::aes(xmin = lo, xmax = hi)) +",
         "      ggplot2::facet_wrap(~ block_id + effect, scales = \"free\") + ggplot2::geom_vline(xintercept = 0, linetype = 2) +",
         "      ggplot2::labs(x = \"conditional mode (link scale) +/- 1.96 conditional SD\", y = NULL,",
         "        title = \"Random-effect modes by block\") + ggplot2::theme_bw() +",
         "      ggplot2::theme(axis.text.y = ggplot2::element_blank())",
         f"    ggplot2::ggsave({r_str(p1)}, g, width = 7, height = 5, dpi = 110)",
         "    sx_pd$caterpillar <- list(block_id = cp$block_id, level = as.character(cp$level), effect = cp$effect,",
         "      mode = cp$mode, lo = cp$lo, hi = cp$hi) }",
         "  if (exists(\"sx_pear\")) { rd <- data.frame(fitted = sx_muc, residual = sx_pear)",
         "    g <- ggplot2::ggplot(rd, ggplot2::aes(fitted, residual)) + ggplot2::geom_point(alpha = 0.5) +",
         "      ggplot2::geom_hline(yintercept = 0, linetype = 2) + ggplot2::theme_bw() +",
         "      ggplot2::labs(x = \"conditional fitted mean\", y = \"Pearson residual\", title = \"Residuals vs fitted\")",
         f"    ggplot2::ggsave({r_str(p2)}, g, width = 6, height = 4, dpi = 110) }}",
         "}, error = function(e) sx_plot_issues <<- c(sx_plot_issues, conditionMessage(e)))"]
    if o.trajectory_x and m.family != "ordinal":
        tx = a(o.trajectory_x)
        others = [v for v in _fixed_vars(m) if v != o.trajectory_x]
        cols = [f"{tx} = sx_grid"]
        for v in others:
            if ds.var(v).is_categorical:
                cols.append(f"{a(v)} = factor(levels(sx_d${a(v)})[1], levels = levels(sx_d${a(v)}))")
            else:
                cols.append(f"{a(v)} = mean(sx_d${a(v)})")
        if m.offset and m.offset not in [o.trajectory_x] + others:
            cols.append(f"{a(m.offset)} = 1")
        ycol = "sx_d$sx_y" if (m.family == "binomial" and not m.trials) else f"sx_d${a(m.outcome)}"
        L += ["tryCatch({",
              f"  sx_grid <- seq(min(sx_d${tx}), max(sx_d${tx}), length.out = 41)",
              f"  sx_tg <- data.frame({', '.join(cols)})",
              f"  sx_ginv <- {GINV_R[m.link_]}",
              "  Xg <- stats::model.matrix(stats::delete.response(stats::terms(sx_rhs)), sx_tg)",
              "  bb <- sx_beta[colnames(Xg)]; bb[is.na(bb)] <- 0",
              "  eg <- as.numeric(Xg %*% bb) + " + ("as.numeric(stats::model.offset(stats::model.frame("
                                                     "stats::delete.response(stats::terms(sx_fixed)), sx_tg)))"
                                                     if m.offset else "0"),
              "  Zg <- stats::model.matrix(sx_zf[[1]], sx_tg)",
              "  marg <- if (" + ("TRUE" if m.link_ == "identity" else "FALSE") + ") eg else "
              f"vapply(seq_along(eg), function(i) if (ncol(Zg) <= 2) sx_marg(eg[i], Zg[i, ], sx_G[[1]], sx_ginv, {Q_MARG}) "
              "else NA_real_, 0)",
              "  tr <- data.frame(x = sx_grid, fixed_only = sx_ginv(eg), marginal = marg)",
              "  gl <- utils::head(levels(sx_d$sx_g1), 8); obs <- sx_d[sx_d$sx_g1 %in% gl, ]",
              f"  obs <- data.frame(x = obs${tx}, y = {ycol.replace('sx_d$', 'obs$')}, group = obs$sx_g1)",
              "  g <- ggplot2::ggplot() + ggplot2::geom_line(data = obs[order(obs$group, obs$x), ],",
              "      ggplot2::aes(x, y, group = group, colour = group), alpha = 0.6) +",
              "    ggplot2::geom_line(data = tr, ggplot2::aes(x, fixed_only, linetype = \"fixed-only (u = 0)\"), linewidth = 1) +",
              "    ggplot2::geom_line(data = tr, ggplot2::aes(x, marginal, linetype = \"marginal (averaged over u)\"), linewidth = 1) +",
              "    ggplot2::scale_linetype_manual(NULL, values = c(\"fixed-only (u = 0)\" = 1, \"marginal (averaged over u)\" = 2)) +",
              f"    ggplot2::labs(x = {r_str(ds.var(o.trajectory_x).display_name)}, y = {r_str(ds.var(m.outcome).display_name)},",
              "      colour = sx_blocks$label[1], title = \"Observed traces (first 8 groups), fixed-only and marginal curves\") +",
              "    ggplot2::theme_bw()",
              f"  ggplot2::ggsave({r_str(p3)}, g, width = 7, height = 4.5, dpi = 110)",
              "  sx_pd$trajectory <- as.list(tr)",
              "}, error = function(e) sx_plot_issues <<- c(sx_plot_issues, conditionMessage(e)))"]
    L.append("sx_vals$plot_data <- sx_pd")
    return L


# v1.6.0 (J): the model accounts for repeated rows per participant / cluster itself: no "rows are not independent" check
# (analysis.framework.independence_check), as for the agreement / mlmed routes.
from .framework import HANDLES_REPEATED as _HR  # noqa: E402

_HR.update({KIND})
