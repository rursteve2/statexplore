"""Pooled mixed-model fixed effects after multiple imputation (v1.6.0 I04; MI-R12 / MI-R13 superseded conditionally).

Contract (CONTRACTS.md section 8, pinned in docs/v1.6.0/WS_MI_NOTES.md section I04):
* The fixed analysis is one structured mixed model (analysis.model_builder.StructuredModel): Gaussian LMM fitted by
  lme4::lmer (REML or ML, as stated), or a binomial (binary outcome, logit) / Poisson (log, optional exposure offset)
  GLMM fitted by lme4::glmer with the Laplace approximation (nAGQ = 1); one grouping factor (random intercept and
  optional random slopes, correlated or not). Fitted SEPARATELY in every completed dataset with the identical
  formula, coding, reference levels, event level, sample (all rows of the frozen view) and method.
* Q_i = fixef, U_i = vcov (the model-based covariance of the fixed effects). Rubin vector pooling with complete-data
  df = infinite (Rubin 1987 df, labelled "large-sample"): there is no single defensible complete-data df for mixed
  fixed effects (Satterthwaite / KR df differ per coefficient), so Barnard-Rubin is not used. Model-term tests and
  joint tests: D1 (Li, Raghunathan & Rubin 1991, infinite complete-data df); custom contrasts / joint tests / margin
  decisions: statexplore.mi.contrasts (I07).
* Every completed-data fit must succeed and converge (no lme4 convergence message); a failure, non-convergence or a
  nonfinite estimate in ANY imputation withholds the pooled result (`i04.pool.failed_fit`, per-imputation status
  table); a singular (boundary) fit is reported per imputation as a warning (the fixed effects stay defined).
  Different coefficient names, factor levels or analysed rows across imputations: `i04.pool.estimand_mismatch`.
* The imputation set must be design-aware for this model: every analysis variable that was imputed must have been
  imputed by a two-level method (I03) with the model's grouping factor as its cluster; otherwise
  `i04.pool.imputation_design` (no pooling on flat single-level FCS imputations of clustered data).
* Not pooled: variance components, ICC, random effects, likelihood / information criteria, predictions (their
  transformed-scale routes are I05 or not verified); MMRM / GEE / CLMM / AGHQ engines and models with more than one
  grouping factor are refused (`i04.pool.unsupported_model`).
"""
from __future__ import annotations

import math
import tempfile
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from . import pooling as P
from . import routes as RT

ROUTE_VERSION = "v1.6.0-mixed-pool-1"
DF_CONVENTION = ("nu_com = infinite: Rubin (1987) df (m - 1) / lambda^2, large-sample (no Barnard-Rubin small-sample "
                 "df: mixed-model fixed effects have no single complete-data df)")
FAMILIES = {"gaussian": "identity", "binomial": "logit", "poisson": "log"}


def _refuse(rid: str, detail: str, **extra: Any) -> dict[str, Any]:
    from ..core.refusals import lookup

    d = lookup(rid)
    rec = {"schema": RT.RESULT_SCHEMA_V11, "status": "refused", "reason": rid, "capability_id": rid,
           "message": f"{d.reason}" + (f": {detail}" if detail else "") + f" [{rid}]. Supported alternative: "
                      f"{d.alternative}", "pooling_version": P.POOLING_VERSION, "routes_version": ROUTE_VERSION}
    rec.update(extra)
    return rec


class MixedPoolSpec:
    """The fixed mixed-model analysis of a pooled record (duck-types routes.MIAnalysisSpec for results.pooled_result:
    production_key, variables, options, to_dict)."""

    def __init__(self, model: Any, level: float = 0.95, contrast_specs: Sequence[dict] = (),
                 joint_specs: Sequence[dict] = (), contrast_adjust: str = ""):
        from ..analysis.model_builder import StructuredModel

        self.model = model if isinstance(model, StructuredModel) else StructuredModel.from_dict(model)
        self.level = float(level)
        self.contrast_specs, self.joint_specs, self.contrast_adjust = list(contrast_specs), list(joint_specs), \
            contrast_adjust
        m = self.model
        self.production_key = model_key(m)
        self.variables = {"outcome": [m.outcome],
                          "predictors": list(dict.fromkeys(k.var for t in m.fixed for k in t)),
                          "group": [m.grouping_factors()[0][0]] if m.grouping_factors() else []}
        if m.offset:
            self.variables["exposure"] = [m.offset]
        self.options: dict[str, Any] = {}

    def has_custom(self) -> bool:
        return bool(self.contrast_specs or self.joint_specs or self.contrast_adjust)

    def to_dict(self) -> dict[str, Any]:
        d = {"production_key": self.production_key, "model": self.model.to_dict(),
             "variables": {k: list(v) for k, v in self.variables.items()}, "options": {}, "level": self.level}
        if self.has_custom():
            d["custom"] = {"contrasts": list(self.contrast_specs), "joint_tests": list(self.joint_specs),
                           "adjust": self.contrast_adjust or "holm"}
        return d


def model_key(m: Any) -> str:
    return "mixed_lmm" if m.family == "gaussian" else "mixed_glmm"


# OWN-160-17 (2026-12-15): MMRM / GEE pooling after MI is not implemented in v1.6.0 (no verified pooling contract);
# typed refusal with the reason and the LMM / GLMM alternative (roadmap backlog).
REFUSED_MODELS = {
    "mmrm": ("i04.pool.unsupported_model", "MMRM (residual-covariance) fixed effects are not pooled after multiple "
                                           "imputation in this version (owner decision OWN-160-17)"),
    "gee": ("i04.pool.unsupported_model", "GEE (marginal model) coefficients are not pooled after multiple imputation "
                                          "in this version (owner decision OWN-160-17)"),
}


def validate(ds: Any, m: Any, set_plan: dict[str, Any] | None) -> tuple[str, str] | None:
    """(refusal id, detail) or None. Pure Python, before any fit."""
    if m.residual or m.selected_engine() in ("mmrm", "gls", "lme", "nlme"):     # OWN-160-17
        return REFUSED_MODELS["mmrm"]
    if m.family not in FAMILIES or (m.link and m.link != FAMILIES[m.family]):
        return "i04.pool.unsupported_model", f"family {m.family} / link {m.link}"
    if m.family == "gaussian" and m.method not in ("REML", "ML"):
        return "i04.pool.unsupported_model", "state REML or ML"
    if m.family != "gaussian" and (m.approximation or "laplace") != "laplace":
        return "i04.pool.unsupported_model", f"approximation {m.approximation} (only Laplace is verified)"
    if m.trials:
        return "i04.pool.unsupported_model", "events / trials binomial outcome"
    if m.engine not in (None, "lmer", "glmer"):
        return "i04.pool.unsupported_model", f"engine {m.engine}"
    groups = m.grouping_factors()
    if len(groups) != 1 or len(groups[0]) != 1:
        return "i04.pool.unsupported_model", "exactly one (non-nested) grouping factor is supported"
    if m.offset and m.family != "poisson":
        return "i04.pool.unsupported_model", "an offset belongs to the Poisson model"
    for v in m.variables():
        try:
            ds.var(v)
        except KeyError:
            return "i04.pool.estimand_mismatch", f"unknown variable {v}"
    if set_plan is not None:
        g = groups[0][0]
        methods = {t["name"]: t for t in set_plan.get("targets", [])}
        for v in m.variables():
            t = methods.get(v)
            if t is None:
                continue
            if not t.get("cluster"):                 # flat single-level FCS of clustered data (I03.refuse.flatten)
                return "i03.flatten_grouped", f"{v} was imputed by {t['method']} (single-level); the model groups by {g}"
            if t.get("cluster") != g:
                return "i04.pool.imputation_design", (f"{v} was imputed by {t['method']} with cluster "
                                                      f"{t.get('cluster')}; the model groups by {g}")
        if g in methods:
            return "i04.pool.imputation_design", f"the grouping factor {g} was imputed"
    return None


SCRIPT = r"""
sx_pm_fits <- list()
for (sx_i in seq_len(SX_M)) {
  dat <- sx_all[sx_all$sx_imp == sx_i, -(1:2), drop = FALSE]
  rownames(dat) <- sx_all$sx_rowid[sx_all$sx_imp == sx_i]
SX_CODING
  sx_w <- character()
  sx_r <- withCallingHandlers(tryCatch({
    fit <- SX_FIT
    b <- lme4::fixef(fit); V <- as.matrix(stats::vcov(fit))[names(b), names(b), drop = FALSE]
    mm <- stats::model.matrix(fit); asg <- attr(mm, "assign"); lab <- attr(stats::terms(fit, fixed.only = TRUE), "term.labels")
    msg <- fit@optinfo$conv$lme4$messages
    msg <- msg[!grepl("^boundary \\(singular\\) fit", msg)]   # singular = boundary estimate, reported separately
    list(status = "ok", terms = I(names(b)), est = I(unname(b)), V = lapply(seq_len(nrow(V)), function(i) I(unname(V[i, ]))),
         rows = I(rownames(stats::model.frame(fit))), n = nrow(stats::model.frame(fit)),
         n_groups = unname(lme4::ngrps(fit)), singular = lme4::isSingular(fit),
         conv = I(if (is.null(msg)) character() else as.character(msg)),
         levels = stats::setNames(lapply(names(dat)[vapply(dat, is.factor, logical(1))], function(v) I(levels(dat[[v]]))),
                                  names(dat)[vapply(dat, is.factor, logical(1))]),
         groups = stats::setNames(lapply(seq_along(lab), function(j) I(colnames(mm)[asg == j])), lab))
  }, error = function(e) list(status = "failed", error = conditionMessage(e))),
  warning = function(w) { sx_w <<- c(sx_w, conditionMessage(w)); invokeRestart("muffleWarning") })
  sx_r$warnings <- I(unique(sx_w))
  sx_pm_fits[[sx_i]] <- sx_r
}
sx_pm_native <- tryCatch({
  if (!all(vapply(sx_pm_fits, function(f) identical(f$status, "ok"), logical(1)))) NULL else {
    Q <- do.call(rbind, lapply(sx_pm_fits, function(f) as.numeric(f$est)))
    U <- do.call(rbind, lapply(sx_pm_fits, function(f) vapply(seq_along(f$V), function(j) f$V[[j]][j], 0)))
    lapply(seq_len(ncol(Q)), function(j) { p <- mice::pool.scalar(Q[, j], U[, j], dfcom = Inf)
      list(qbar = p$qbar, t = p$t, df = if (is.infinite(p$df)) "Inf" else p$df, fmi = p$fmi) })
  }}, error = function(e) list(error = conditionMessage(e)))
sx_result <- list(fits = sx_pm_fits, native = sx_pm_native, lme4 = as.character(utils::packageVersion("lme4")),
                  mice = as.character(utils::packageVersion("mice")))
"""


def build_script(ds: Any, m: Any, names: Sequence[str], csv_path: str, n_imp: int) -> str:
    from ..analysis.model_builder import r_formula
    from ..rbridge.codegen import R_HELPERS, alias, r_str

    cols = ["sx_imp", "sx_rowid"] + [alias(ds.var(n).alias) for n in names]
    classes = ["integer", "character"] + ["numeric" if ds.var(n).storage.value == "numeric" else "character"
                                          for n in names]
    g = m.grouping_factors()[0][0]
    a = lambda v: alias(ds.var(v).alias)  # noqa: E731
    fixed, rnd = r_formula(m, a, {(g,): "sx_g1"})
    coding = [ln for ln in RT._coding_lines(ds, [n for n in names if n != m.outcome])]
    coding.append(f"  dat$sx_g1 <- factor(dat${a(g)})")
    if m.family == "binomial":
        v = ds.var(m.outcome)
        levels = ds.levels(m.outcome)
        event = m.event if m.event is not None else (levels[1] if len(levels) > 1 else None)
        from ..rbridge.codegen import r_num

        ev = r_str(event) if isinstance(event, str) else r_num(event)
        coding.append(f"  dat${a(m.outcome)} <- as.integer(dat${a(m.outcome)} == {ev})   # event = 1")
        del v
    if m.family == "gaussian":
        fit = f"lme4::lmer({fixed} + {rnd}, data = dat, REML = {'TRUE' if m.method == 'REML' else 'FALSE'})"
    else:
        fam = "stats::binomial(link = \"logit\")" if m.family == "binomial" else "stats::poisson(link = \"log\")"
        fit = f"lme4::glmer({fixed} + {rnd}, data = dat, family = {fam}, nAGQ = 1L)"
    head = [R_HELPERS, "# ---- StatExplore v1.6.0: pooled mixed-model fixed effects (I04), one fit per completed dataset ----",
            f"sx_all <- utils::read.csv({r_str(csv_path)}, na.strings = \"\", fileEncoding = \"UTF-8\", check.names = FALSE,",
            "  colClasses = c(" + ", ".join(f"{c} = {r_str(k)}" for c, k in zip(cols, classes)) + "))"]
    body = SCRIPT.replace("SX_M", str(int(n_imp))).replace("SX_CODING", "\n".join(coding)).replace("SX_FIT", fit)
    return "\n".join(head) + body


def run(worker: Any, ds: Any, model: Any, completed: Sequence[pd.DataFrame], identity: Any = None, *,
        set_plan: dict[str, Any] | None = None, level: float = 0.95, contrast_specs: Sequence[dict] = (),
        joint_specs: Sequence[dict] = (), contrast_adjust: str = "", workdir: str | Path | None = None,
        timeout: float = 900.0) -> dict[str, Any]:
    """The pooled record (schema 1.1) of a structured mixed model on the m completed datasets."""
    from ..analysis.model_builder import StructuredModel

    identity = identity or RT.SetIdentity()
    m = model if isinstance(model, StructuredModel) else StructuredModel.from_dict(model)
    key = model_key(m)
    spec = MixedPoolSpec(m, level, contrast_specs, joint_specs, contrast_adjust).to_dict()
    base = dict(spec=spec, identity=identity.to_dict(), m=len(completed), production_key=key, level=level)
    if not identity.is_complete:
        return _refuse("i04.pool.failed_fit", "the imputation set is not complete", **base)
    bad = validate(ds, m, set_plan)
    if bad:
        return _refuse(*bad, **base)
    if spec.get("custom"):
        from ..core.refusals import Refused
        from . import contrasts as C

        try:
            C.normalize(contrast_specs, joint_specs, contrast_adjust, level)
        except Refused as r:
            return _refuse(r.rid, r.detail, **base)
    names = m.variables()
    try:
        frames = RT.check_completed(ds, names, completed, design_vars=[m.grouping_factors()[0][0]]
                                    + ([m.offset] if m.offset else []))
    except RT.RouteRefusal as r:
        return _refuse("i04.pool.estimand_mismatch", r.message, **base)
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="sx_mixmi_"))
    tmp.mkdir(parents=True, exist_ok=True)
    csv = tmp / "sx_mixed_completed.csv"
    RT._write_long(frames, ds, names, csv)
    script = build_script(ds, m, names, csv.as_posix(), len(frames))
    from ..rbridge.worker import RScriptError

    try:
        resp = worker.run(script, packages=["lme4", "mice"], timeout=timeout, isolate=True)
    except RScriptError as e:
        return _refuse("i04.pool.failed_fit", f"R error: {e}", script=script, **base)
    rec = assemble(ds, m, resp.result, identity, len(frames), level, spec)
    rec.update(script=script, data_hashes=[RT.frame_hash(f) for f in frames],
               sample_flow=RT.sample_flow(ds, names, frames),
               engine={"r_warnings": list(resp.warnings), "versions": resp.versions,
                       "lme4": resp.result.get("lme4"), "mice": resp.result.get("mice")})
    return rec


def assemble(ds: Any, m: Any, raw: dict[str, Any], identity: Any, n_imp: int, level: float,
             spec: dict[str, Any]) -> dict[str, Any]:
    key = model_key(m)
    route = "MI-R12" if key == "mixed_lmm" else "MI-R13"
    fits = RT._as_list(raw.get("fits"))
    base: dict[str, Any] = {
        "schema": RT.RESULT_SCHEMA_V11, "route_id": route, "capability_id": f"mi.route.{route[3:].lower()}",
        "production_key": key, "spec": spec, "identity": identity.to_dict(), "m": n_imp, "level": level,
        "estimand": ("fixed-effect coefficients of the " + ("linear mixed model (" + m.method + ")" if key == "mixed_lmm"
                     else f"{m.family} GLMM (Laplace), conditional on the random effects (link scale)")
                     + "; treatment coding with the dataset's reference levels"),
        "df_convention": DF_CONVENTION, "df_com": "Inf", "pooling_version": P.POOLING_VERSION,
        "pooling_reference": P.REFERENCE, "routes_version": ROUTE_VERSION, "notes": [],
        "metric_refusals": [{"capability_id": "mi.metric.information_criteria",
                             "reason": "AIC / BIC / log-likelihood are not pooled."},
                            {"capability_id": "i05.pool.bounded_naive",
                             "reason": "Variance components / ICC are not pooled by this route (see the transformed-"
                                       "scale routes)."}]}
    per = []
    for i, f in enumerate(fits, start=1):
        p = {"imputation": i, "status": f.get("status"), "error": RT._display(ds, str(f.get("error", "") or "")),
             "warnings": [RT._display(ds, str(w)) for w in RT._as_list(f.get("warnings"))],
             "convergence": [str(x) for x in RT._as_list(f.get("conv"))], "singular": bool(f.get("singular", False)),
             "checks": []}
        if f.get("status") == "ok":
            terms = [str(t) for t in RT._as_list(f.get("terms"))]
            est = [RT._fnum(x) for x in RT._as_list(f.get("est"))]
            V = [[RT._fnum(y) for y in RT._as_list(r)] for r in RT._as_list(f.get("V"))]
            p.update(n=f.get("n"), n_groups=f.get("n_groups"),
                     estimates=dict(zip([RT._display(ds, t) for t in terms], est)),
                     se={RT._display(ds, t): (math.sqrt(V[j][j]) if V[j][j] is not None and V[j][j] >= 0 else None)
                         for j, t in enumerate(terms)})
        per.append(p)
    base["per_imputation"] = per
    failed = [p["imputation"] for p in per if p["status"] != "ok" or p["convergence"]]
    if len(fits) != n_imp or failed:
        from ..core.refusals import lookup

        d = lookup("i04.pool.failed_fit")
        base.update(status="refused", reason="i04.pool.failed_fit", capability_id="i04.pool.failed_fit",
                    failed_imputations=failed,
                    message=f"{d.reason}: completed dataset(s) " + ", ".join(
                        f"{p['imputation']} ({p['error'] or '; '.join(p['convergence'])})" for p in per
                        if p["imputation"] in failed) + f" [i04.pool.failed_fit]. Supported alternative: {d.alternative}")
        return base
    f0 = fits[0]
    for i, f in enumerate(fits[1:], start=2):
        for what, a, b in (("coefficients", RT._as_list(f.get("terms")), RT._as_list(f0.get("terms"))),
                           ("analysed rows", RT._as_list(f.get("rows")), RT._as_list(f0.get("rows"))),
                           ("factor levels", f.get("levels") or {}, f0.get("levels") or {})):
            if a != b:
                from ..core.refusals import lookup

                d = lookup("i04.pool.estimand_mismatch")
                base.update(status="refused", reason="i04.pool.estimand_mismatch",
                            capability_id="i04.pool.estimand_mismatch",
                            message=f"{d.reason}: completed dataset {i} differs in its {what} "
                                    f"[i04.pool.estimand_mismatch]. Supported alternative: {d.alternative}")
                return base
    bad = [p["imputation"] for p, f in zip(per, fits) if RT._nonestimable_parts(f | {"df_com": "Inf"}, "coef")]
    if bad:
        base.update(status="refused", reason="i04.pool.failed_fit", capability_id="i04.pool.failed_fit",
                    message=f"Nonfinite fixed effect or covariance in completed dataset(s) {bad} [i04.pool.failed_fit].")
        return base
    terms_r = [str(t) for t in RT._as_list(f0.get("terms"))]
    Q = [[float(RT._fnum(x)) for x in RT._as_list(f.get("est"))] for f in fits]
    U = [[[float(RT._fnum(y)) for y in RT._as_list(r)] for r in RT._as_list(f.get("V"))] for f in fits]
    vp = P.pool_vector(Q, U, math.inf, terms_r, level=level)
    if vp.status not in ("ok", "nonestimable"):
        base.update(status=vp.status, reason=vp.reason, message=P.REASONS.get(vp.reason, vp.reason))
        return base
    ratio = {"binomial": "odds_ratio", "poisson": "rate_ratio" if m.offset else "count_ratio"}.get(m.family)
    scale = {"binomial": "log-odds", "poisson": "log"}.get(m.family, "identity")
    base["terms"] = []
    for j, t in enumerate(terms_r):
        s = vp.scalars[j]
        e = {"term": RT._display(ds, t), "term_r": t, **s.to_dict()}
        if ratio and s.ok:
            e["ratio"] = RT._transform(scale, ratio, s)
        base["terms"].append(e)
    base["scale"], base["ratio_name"] = scale, ratio
    base["covariance"] = {"terms": [RT._display(ds, t) for t in terms_r], "ubar": vp.to_dict()["ubar"],
                          "B": vp.to_dict()["B"], "T": vp.to_dict()["T"]}
    base["term_tests"] = RT.term_tests(ds, "mixed", f0.get("groups"), vp)
    native = raw.get("native")
    if isinstance(native, list) and native:
        diffs = []
        for j, nv in enumerate(native):
            s = vp.scalars[j]
            if not s.ok:
                continue
            for k, mine in (("qbar", s.qbar), ("t", s.t), ("fmi", s.fmi), ("df", s.df)):
                theirs = RT._df(nv.get(k)) if k == "df" else float(nv.get(k))
                if (math.isinf(mine) or math.isinf(theirs)) and mine != theirs or \
                        not math.isinf(mine) and abs(mine - theirs) > 1e-9 * max(abs(mine), abs(theirs), 1e-300) + (
                        1e-12 if k == "qbar" else 0):
                    diffs.append((t, k))
        if diffs:
            base.update(status="failed", reason="pooling_crosscheck",
                        message=f"The pooled values disagree with mice::pool.scalar: {diffs[:3]} (defect).")
            return base
        base["native_crosscheck"] = "mice::pool.scalar(dfcom = Inf) agrees (qbar, t, df, fmi; relative 1e-9)"
    cu = spec.get("custom")
    if cu:
        from . import contrasts as C

        cs, js, adj = C.normalize(cu["contrasts"], cu["joint_tests"], cu["adjust"], level)
        disp = [RT._display(ds, t) for t in terms_r]
        levels = {str(k): [str(x) for x in RT._as_list(v)] for k, v in (f0.get("levels") or {}).items()}
        amap = {v.alias: v.name for v in ds.variables.values()}
        ident = C.term_identities(key, terms_r, disp, f0.get("groups"), levels, amap)
        for e in ident:
            e["model_term"] = RT._display(ds, e["model_term"])
        tr = (lambda s: RT._transform(scale, ratio, s)) if ratio else None
        base["custom"] = {**C.compute(key, vp, terms_r, disp, cs, js, adj, level, transform=tr, identities=ident),
                          "status": "ok", "scale": scale}
    sing = [p["imputation"] for p in per if p["singular"]]
    warn = [p["imputation"] for p in per if p["warnings"]]
    status = "ok" if vp.ok else "nonestimable"
    if status == "ok" and (sing or warn):
        status = "warning"
        if sing:
            base["notes"].append("Singular (boundary) random-effect fit in completed dataset(s) " + ", ".join(map(str, sing))
                                 + "; the fixed effects are defined and pooled, the variance components are not.")
        if warn:
            base["notes"].append("R warnings in completed dataset(s) " + ", ".join(map(str, warn))
                                 + " (see per-imputation records).")
    base["notes"].append("Fixed effects pooled by Rubin's rules with the large-sample (Rubin 1987) df; random effects, "
                         "variance components, ICC, likelihood and information criteria are not pooled.")
    if any(b.slopes for b in m.random):     # OWN-160-18: known estimator property (P4) of random-slope designs
        from ..core.known_properties import note

        base["notes"].append(note("P4-I03-RANDOM-SLOPE"))
    base.update(status=status, reason=vp.reason, message="" if vp.ok else "; ".join(vp.notes))
    return base
