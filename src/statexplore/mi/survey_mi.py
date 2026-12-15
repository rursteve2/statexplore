"""Survey-design multiple imputation - labelled FEASIBILITY route (v1.6.0 I08; owner decision OWN-160-08).

Ships only when the predeclared calibration C5 (tests/fixtures/v160/PF123_mi_calibration/PREDECLARED.md) passed;
otherwise every request is refused with the inherited id `mi.route.r14.refused` (CALIBRATION below).

Contract (the calibrated configuration, nothing else):
* Design: Taylor-linearisation svydesign(ids = ~PSU, strata = ~stratum, weights = ~w, nest = TRUE); the design
  variables are observed in every row, identical in every completed dataset and never imputed. Replicate weights,
  finite-population corrections, single-stage designs without PSU or strata, calibration / raking and domain
  (subpopulation) estimation are outside the route (`i08.survey.unsupported_design`).
* Imputation model of the set: every imputed analysis variable has the stratum and the PSU (both categorical) and
  log(weight) (a variable of the plan whose observed values equal log of the weight) among its predictors; otherwise
  `i08.survey.unsupported_design` (the alternative: add a derived log-weight variable and the design variables as
  predictors). Only single-level FCS sets (no 2l methods) are accepted.
* Analysis per completed dataset: svyglm(y ~ predictors) coefficients with the design-based (linearisation)
  covariance, and svymean(~y); pooling: Rubin's rules with Barnard-Rubin df, complete-data df = degf(design)
  (= PSUs - strata). Every result carries the flag `i08.survey.feasibility` (labelled; not a claim of full
  design-consistent survey imputation).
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

ROUTE_VERSION = "v1.6.0-survey-mi-feasibility-1"
CALIBRATION = {"survey_feasibility": "FAIL"}   # PF123 C5: mean coverage 0.914 (REVIEW); OWN-160-08 needs all    # PF123 C5 verdict: PASS | FAIL | NOT_RUN
CALIBRATION_EVIDENCE = "tests/fixtures/v160/PF123_mi_calibration (C5)"


def _refuse(rid: str, detail: str, **extra: Any) -> dict[str, Any]:
    if rid.startswith("mi.route."):
        from .capabilities import reason as _mi_reason  # noqa: F401 - route ids live in route_capabilities

        msg = ("Survey-design multiple imputation is not released: its predeclared feasibility calibration did not "
               f"pass or has not been run ({detail}). Supported alternative: the design-based complete-case analysis "
               f"(Survey workspace) [{rid}]")
    else:
        from ..core.refusals import lookup

        d = lookup(rid)
        msg = d.reason + (f": {detail}" if detail else "") + f" [{rid}]. Supported alternative: {d.alternative}"
    rec = {"schema": RT.RESULT_SCHEMA_V11, "status": "refused", "reason": rid, "capability_id": rid, "message": msg,
           "pooling_version": P.POOLING_VERSION, "routes_version": ROUTE_VERSION}
    rec.update(extra)
    return rec


def check_design(ds: Any, design: dict[str, Any], analysis_vars: Sequence[str], set_plan: dict[str, Any] | None,
                 completed: Sequence[pd.DataFrame] | None = None) -> tuple[str, str] | None:
    """(refusal id, detail) or None."""
    extra = {k for k, v in design.items() if v and k not in ("weight", "psu", "strata")}
    if extra:
        return "i08.survey.unsupported_design", f"design elements {sorted(extra)}"
    w, psu, st = design.get("weight"), design.get("psu"), design.get("strata")
    if not (w and psu and st):
        return "i08.survey.unsupported_design", "weights, PSU and strata are all required"
    for v in (psu, st):
        if not ds.var(v).is_categorical:
            return "i08.survey.unsupported_design", f"{v} must be categorical (an identifier, not a number)"
    for v in (w, psu, st):
        if ds.analysis_column(v).isna().any():
            return "i08.survey.unsupported_design", f"{v} has missing values"
    if (pd.to_numeric(ds.analysis_column(w)) <= 0).any():
        return "i08.survey.unsupported_design", "weights must be positive"
    if set_plan is None:
        return None
    targets = {t["name"]: t for t in set_plan.get("targets", [])}
    if any(t.get("cluster") for t in targets.values()):
        return "i08.survey.unsupported_design", "the set uses two-level methods"
    for v in (w, psu, st):
        if v in targets:
            return "i08.survey.unsupported_design", f"the design variable {v} was imputed"
    logw = _log_weight_var(ds, w, set_plan)
    for v in analysis_vars:
        t = targets.get(v)
        if t is None:
            continue
        preds = set(t.get("predictors") or [])
        miss = [x for x in (psu, st) if x not in preds] + ([] if logw in preds else ["log(weight)"])
        if miss:
            return "i08.survey.unsupported_design", f"the imputation model of {v} omits {', '.join(miss)}"
    return None


def _log_weight_var(ds: Any, w: str, set_plan: dict[str, Any]) -> str | None:
    lw = np.log(pd.to_numeric(ds.analysis_column(w)).to_numpy(dtype=float))
    for n in set_plan.get("variables", []):
        if n == w:
            continue
        try:
            col = pd.to_numeric(ds.analysis_column(n), errors="coerce").to_numpy(dtype=float)
        except Exception:  # noqa: BLE001
            continue
        ok = ~np.isnan(col)
        if ok.all() and np.allclose(col, lw, rtol=0, atol=1e-9 * max(1.0, float(np.abs(lw).max()))):
            return n
    return None


SCRIPT = r"""
sx_fits <- list()
for (sx_i in seq_len(SX_M)) {
  dat <- sx_all[sx_all$sx_imp == sx_i, -(1:2), drop = FALSE]
SX_CODING
  sx_w <- character()
  sx_r <- withCallingHandlers(tryCatch({
    des <- survey::svydesign(ids = ~SX_PSU, strata = ~SX_STR, weights = ~SX_W, nest = TRUE, data = dat)
    fit <- survey::svyglm(SX_FORMULA, design = des)
    b <- stats::coef(fit); V <- stats::vcov(fit)[names(b), names(b), drop = FALSE]
    mn <- survey::svymean(~SX_Y, des)
    list(status = "ok", terms = I(names(b)), est = I(unname(b)), V = lapply(seq_len(nrow(V)), function(i) I(unname(V[i, ]))),
         mean = unname(stats::coef(mn)), mean_var = unname(stats::vcov(mn)[1, 1]), degf = survey::degf(des), n = nrow(dat))
  }, error = function(e) list(status = "failed", error = conditionMessage(e))),
  warning = function(w) { sx_w <<- c(sx_w, conditionMessage(w)); invokeRestart("muffleWarning") })
  sx_r$warnings <- I(unique(sx_w))
  sx_fits[[sx_i]] <- sx_r
}
sx_result <- list(fits = sx_fits, survey = as.character(utils::packageVersion("survey")))
"""


def run(worker: Any, ds: Any, design: dict[str, Any], outcome: str, predictors: Sequence[str],
        completed: Sequence[pd.DataFrame], identity: Any = None, *, set_plan: dict[str, Any] | None = None,
        level: float = 0.95, workdir: str | Path | None = None, timeout: float = 900.0) -> dict[str, Any]:
    from ..rbridge.codegen import R_HELPERS, alias, r_str

    identity = identity or RT.SetIdentity()
    preds = list(predictors)
    spec = {"production_key": "mi_survey_glm", "variables": {"dependent": [outcome], "predictors": preds},
            "options": {"design": dict(design)}, "level": level}
    base = dict(spec=spec, identity=identity.to_dict(), m=len(completed), production_key="mi_survey_glm", level=level)
    if CALIBRATION["survey_feasibility"] != "PASS":
        return _refuse("mi.route.r14.refused", f"calibration status {CALIBRATION['survey_feasibility']}, "
                                               f"{CALIBRATION_EVIDENCE}", **base)
    bad = check_design(ds, design, [outcome] + preds, set_plan)
    if bad:
        return _refuse(*bad, **base)
    dvars = [design["psu"], design["strata"], design["weight"]]
    names = list(dict.fromkeys([outcome] + preds + dvars))
    try:
        frames = RT.check_completed(ds, names, completed, design_vars=dvars)
    except RT.RouteRefusal as r:
        return _refuse("i08.survey.unsupported_design", r.message, **base)
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="sx_svymi_"))
    tmp.mkdir(parents=True, exist_ok=True)
    csv = tmp / "sx_svy_completed.csv"
    RT._write_long(frames, ds, names, csv)
    a = lambda v: alias(ds.var(v).alias)  # noqa: E731
    cols = ["sx_imp", "sx_rowid"] + [a(n) for n in names]
    classes = ["integer", "character"] + ["numeric" if ds.var(n).storage.value == "numeric" else "character"
                                          for n in names]
    coding = RT._coding_lines(ds, [n for n in names if n not in dvars])
    script = (R_HELPERS + f"\nsx_all <- utils::read.csv({r_str(csv.as_posix())}, na.strings = \"\", check.names = FALSE, "
              "colClasses = c(" + ", ".join(f"{c} = {r_str(k)}" for c, k in zip(cols, classes)) + "))"
              + SCRIPT.replace("SX_M", str(len(frames))).replace("SX_CODING", "\n".join(coding))
              .replace("SX_PSU", a(design["psu"])).replace("SX_STR", a(design["strata"])).replace("SX_W", a(design["weight"]))
              .replace("SX_FORMULA", f"{a(outcome)} ~ {' + '.join(a(p) for p in preds) or '1'}").replace("SX_Y", a(outcome)))
    from ..rbridge.worker import RScriptError

    try:
        resp = worker.run(script, packages=["survey"], timeout=timeout, isolate=True)
    except RScriptError as e:
        return _refuse("i08.survey.unsupported_design", f"R error: {e}", script=script, **base)
    fits = RT._as_list(resp.result.get("fits"))
    per = [{"imputation": i, "status": f.get("status"), "error": f.get("error", ""),
            "warnings": [str(w) for w in RT._as_list(f.get("warnings"))]} for i, f in enumerate(fits, start=1)]
    rec: dict[str, Any] = {**base, "schema": RT.RESULT_SCHEMA_V11, "route_id": "I08.survey.design_predictors",
                           "capability_id": "I08.survey.design_predictors", "per_imputation": per,
                           "routes_version": ROUTE_VERSION, "pooling_version": P.POOLING_VERSION,
                           "flags": [{"id": "i08.survey.feasibility"}], "script": script,
                           "estimand": "census (finite-population) regression coefficients and mean of the outcome",
                           "notes": ["FEASIBILITY route (i08.survey.feasibility): design variables as imputation "
                                     "predictors, design-based within-imputation variances; not a claim of full "
                                     "design-consistent survey imputation."]}
    if any(f.get("status") != "ok" for f in fits) or len(fits) != len(frames):
        rec.update(status="failed", reason="fit_failed", message="The survey analysis failed in a completed dataset; "
                   "no pooled result (no pooling over a subset).")
        return rec
    t0 = [str(t) for t in RT._as_list(fits[0].get("terms"))]
    if any([str(t) for t in RT._as_list(f.get("terms"))] != t0 for f in fits):
        return _refuse("i08.survey.unsupported_design", "different coefficient sets across imputations", **base)
    dfs = {float(f.get("degf")) for f in fits}
    dfc = dfs.pop()
    vp = P.pool_vector([[float(x) for x in RT._as_list(f.get("est"))] for f in fits],
                       [[[float(y) for y in RT._as_list(r)] for r in RT._as_list(f.get("V"))] for f in fits], dfc, t0,
                       level=level)
    rec["terms"] = [{"term": RT._display(ds, t), "term_r": t, **vp.scalars[j].to_dict()} for j, t in enumerate(t0)]
    ms = P.pool_scalar([float(f["mean"]) for f in fits], [float(f["mean_var"]) for f in fits], dfc, level=level)
    rec["terms"].append({"term": f"mean({ds.var(outcome).display_name})", "term_r": "svymean", **ms.to_dict()})
    rec.update(df_com=dfc, df_convention=f"Barnard-Rubin df with complete-data df = degf(design) = {dfc:g}",
               status="ok" if vp.ok and ms.ok else "nonestimable",
               engine={"survey": resp.result.get("survey"), "versions": resp.versions})
    return rec
