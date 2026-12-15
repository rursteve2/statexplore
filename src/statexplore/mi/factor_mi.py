"""Exploratory factor analysis after multiple imputation (v1.6.0 I06).

Contract (PREDECLARED.md C4; docs/v1.6.0/WS_MI_NOTES.md section I06):
* Fixed specification across imputations: items, number of factors, ML extraction (stats::factanal), rotation
  varimax (the only rotation of the pooled routes). Each completed dataset is factor-analysed separately.
* Reference solution: factanal of the AVERAGE correlation matrix of the completed datasets (n.obs = n), same rotation.
  It is itself reported as an exploratory summary (I06.efa.pooled_matrix) - pooling correlation matrices is NOT
  pooling loadings and carries no standard errors.
* Alignment (I06.efa.aligned_summary): each imputation's loading matrix is matched to the reference by the column
  permutation and signs that maximise the summed Tucker congruence (all f! 2^f candidates, f <= 5); the permutation,
  signs and congruences are recorded. A minimum congruence below 0.90, a failed fit or a Heywood case (uniqueness <=
  0.005) in any imputation: `i06.efa.structure_mismatch` (no summary over a subset). Averaging unaligned loadings is
  refused (`i06.efa.unaligned_average`). The aligned mean loadings are a labelled DESCRIPTIVE summary.
* Pooled inference (I06.efa.pooled_inference): Rubin's rules per aligned loading with df = Inf and a within-imputation
  variance from a nonparametric bootstrap (B = 100 rows resampled within each completed dataset, seed rule
  set.seed(seed + 1000 i + b), every bootstrap solution aligned to the same reference; invalid bootstrap fits counted,
  more than 5 % in an imputation withholds inference). Released only when the predeclared calibration (C4) passed
  (OWN-160-09); otherwise `i06.efa.pooled_inference` refuses the SEs / intervals and only the descriptive summary is
  returned.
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

ROUTE_VERSION = "v1.6.0-efa-mi-1"
CALIBRATION = {"pooled_inference": "FAIL"}   # PF123 C4: withheld rate 0.43, loading bias     # PF123 C4 verdict: PASS | FAIL | NOT_RUN
CALIBRATION_EVIDENCE = "tests/fixtures/v160/PF123_mi_calibration (C4)"
MIN_CONGRUENCE = 0.90
HEYWOOD = 0.005
B_DEFAULT = 100

SCRIPT = r"""
sx_items <- SX_ITEMS
sx_f <- SX_F
sx_all <- utils::read.csv(SX_CSV, check.names = FALSE)
sx_m <- max(sx_all$sx_imp)
sx_X <- lapply(seq_len(sx_m), function(i) as.matrix(sx_all[sx_all$sx_imp == i, sx_items, drop = FALSE]))
sx_n <- nrow(sx_X[[1]])
sx_fa <- function(X = NULL, covmat = NULL) {
  f <- if (is.null(covmat)) stats::factanal(X, factors = sx_f, rotation = "varimax")
       else stats::factanal(covmat = covmat, n.obs = sx_n, factors = sx_f, rotation = "varimax")
  list(L = unclass(f$loadings)[, seq_len(sx_f), drop = FALSE], u = f$uniquenesses, conv = isTRUE(f$converged))
}
sx_perms <- function(v) if (length(v) <= 1) list(v) else do.call(c, lapply(seq_along(v), function(i)
  lapply(sx_perms(v[-i]), function(p) c(v[i], p))))
sx_signs <- as.matrix(expand.grid(rep(list(c(1, -1)), sx_f)))
sx_cong <- function(a, b) sum(a * b) / sqrt(sum(a * a) * sum(b * b))
sx_align <- function(L, ref) {
  best <- NULL
  for (p in sx_perms(seq_len(sx_f))) for (s in seq_len(nrow(sx_signs))) {
    A <- sweep(L[, p, drop = FALSE], 2, sx_signs[s, ], `*`)
    cg <- vapply(seq_len(sx_f), function(j) sx_cong(A[, j], ref[, j]), 0)
    if (is.null(best) || sum(cg) > best$score + 1e-12) best <- list(A = A, perm = p, signs = sx_signs[s, ], cong = cg, score = sum(cg))
  }
  best
}
sx_R <- Reduce(`+`, lapply(sx_X, stats::cor)) / sx_m
sx_ref <- sx_fa(covmat = sx_R)
sx_res <- lapply(seq_len(sx_m), function(i) {
  r <- tryCatch(sx_fa(sx_X[[i]]), error = function(e) list(error = conditionMessage(e)))
  if (!is.null(r$error)) return(list(status = "failed", error = r$error))
  a <- sx_align(r$L, sx_ref$L)
  out <- list(status = "ok", L = lapply(seq_len(nrow(a$A)), function(j) I(unname(a$A[j, ]))), perm = I(a$perm),
              signs = I(unname(a$signs)), congruence = I(a$cong), uniq = I(unname(r$u)), converged = r$conv)
  if (SX_B > 0) {
    boots <- list(); bad <- 0L
    for (b in seq_len(SX_B)) {
      set.seed(SX_SEED + 1000L * i + b)
      idx <- sample.int(sx_n, sx_n, replace = TRUE)
      rb <- tryCatch(sx_fa(sx_X[[i]][idx, , drop = FALSE]), error = function(e) NULL)
      if (is.null(rb) || any(rb$u <= SX_HEY)) { bad <- bad + 1L; next }
      ab <- sx_align(rb$L, sx_ref$L)
      if (min(ab$cong) < SX_MINC) { bad <- bad + 1L; next }
      boots[[length(boots) + 1L]] <- as.numeric(ab$A)
    }
    Bm <- do.call(rbind, boots)
    out$boot_var <- if (is.null(Bm) || nrow(Bm) < 2) NULL else I(apply(Bm, 2, stats::var))
    out$boot_valid <- if (is.null(Bm)) 0L else nrow(Bm); out$boot_invalid <- bad
  }
  out
})
sx_result <- list(ref = lapply(seq_len(nrow(sx_ref$L)), function(j) I(unname(sx_ref$L[j, ]))), ref_uniq = I(unname(sx_ref$u)),
                  fits = sx_res, n = sx_n)
"""


def _refuse(rid: str, detail: str, **extra: Any) -> dict[str, Any]:
    from ..core.refusals import lookup

    d = lookup(rid)
    rec = {"schema": RT.RESULT_SCHEMA_V11, "status": "refused", "reason": rid, "capability_id": rid,
           "message": d.reason + (f": {detail}" if detail else "") + f" [{rid}]. Supported alternative: {d.alternative}",
           "pooling_version": P.POOLING_VERSION, "routes_version": ROUTE_VERSION}
    rec.update(extra)
    return rec


def run(worker: Any, ds: Any, items: Sequence[str], factors: int, completed: Sequence[pd.DataFrame],
        identity: Any = None, *, inference: bool = False, rotation: str = "varimax", aligned: bool = True,
        seed: int = 123, B: int = B_DEFAULT, level: float = 0.95, workdir: str | Path | None = None,
        timeout: float = 1800.0) -> dict[str, Any]:
    from ..rbridge.codegen import R_HELPERS, alias, r_str

    identity = identity or RT.SetIdentity()
    items = list(items)
    spec = {"production_key": "mi_efa", "variables": {"items": items},
            "options": {"factors": int(factors), "rotation": rotation, "extraction": "ml", "inference": bool(inference),
                        "B": int(B) if inference else 0, "seed": int(seed)}, "level": level}
    base = dict(spec=spec, identity=identity.to_dict(), m=len(completed), production_key="mi_efa", level=level)
    if not aligned:
        return _refuse("i06.efa.unaligned_average", "alignment switched off", **base)
    if rotation != "varimax":
        return _refuse("i06.efa.structure_mismatch", f"rotation {rotation!r}: the MI routes are fixed to varimax",
                       **base)
    if not (1 <= int(factors) <= 5) or len(items) < 2 * int(factors) + 1:
        return _refuse("i06.efa.structure_mismatch", f"{factors} factor(s) for {len(items)} items", **base)
    if inference and CALIBRATION["pooled_inference"] != "PASS":
        base["inference_refusal"] = _refuse("i06.efa.pooled_inference",
                                            f"calibration status {CALIBRATION['pooled_inference']} "
                                            f"({CALIBRATION_EVIDENCE})")["message"]
        inference = False
    try:
        frames = RT.check_completed(ds, items, completed, design_vars=[])
    except RT.RouteRefusal as r:
        return _refuse("i06.efa.structure_mismatch", r.message, **base)
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="sx_efami_"))
    tmp.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, f in enumerate(frames, start=1):
        g = pd.DataFrame({alias(ds.var(c).alias): pd.to_numeric(f[c]).to_numpy(dtype=float) for c in items})
        g.insert(0, "sx_imp", i)
        rows.append(g)
    csv = tmp / "sx_efa_completed.csv"
    pd.concat(rows).to_csv(csv, index=False, float_format="%.17g", lineterminator="\n")
    script = R_HELPERS + SCRIPT.replace("SX_ITEMS", "c(" + ", ".join(r_str(alias(ds.var(c).alias)) for c in items) + ")") \
        .replace("SX_F", f"{int(factors)}L").replace("SX_CSV", r_str(csv.as_posix())) \
        .replace("SX_B", f"{int(B) if inference else 0}L").replace("SX_SEED", f"{int(seed)}L") \
        .replace("SX_HEY", repr(HEYWOOD)).replace("SX_MINC", repr(MIN_CONGRUENCE))
    from ..rbridge.worker import RScriptError

    try:
        resp = worker.run(script, packages=[], timeout=timeout, isolate=True)
    except RScriptError as e:
        return _refuse("i06.efa.structure_mismatch", f"R error: {e}", script=script, **base)
    rec = assemble(ds, items, int(factors), resp.result, base, inference, level)
    rec["script"] = script
    rec["data_hashes"] = [RT.frame_hash(f) for f in frames]
    return rec


def assemble(ds: Any, items: list[str], f: int, raw: dict[str, Any], base: dict[str, Any], inference: bool,
             level: float) -> dict[str, Any]:
    fits = RT._as_list(raw.get("fits"))
    labels = [ds.var(c).display_name for c in items]
    fac = [f"F{j + 1}" for j in range(f)]
    ref = np.array([[float(x) for x in RT._as_list(r)] for r in RT._as_list(raw.get("ref"))])
    per = []
    for i, fit in enumerate(fits, start=1):
        p = {"imputation": i, "status": fit.get("status"), "error": fit.get("error", "")}
        if fit.get("status") == "ok":
            p.update(permutation=[int(x) for x in RT._as_list(fit.get("perm"))],
                     signs=[float(x) for x in RT._as_list(fit.get("signs"))],
                     congruence=[float(x) for x in RT._as_list(fit.get("congruence"))],
                     uniquenesses=[float(x) for x in RT._as_list(fit.get("uniq"))],
                     converged=bool(fit.get("converged")))
            if inference:
                p.update(boot_valid=fit.get("boot_valid"), boot_invalid=fit.get("boot_invalid"))
        per.append(p)
    rec: dict[str, Any] = {**base, "schema": RT.RESULT_SCHEMA_V11, "route_id": "I06.efa.aligned_summary",
                           "capability_id": "I06.efa.aligned_summary", "per_imputation": per,
                           "routes_version": ROUTE_VERSION, "pooling_version": P.POOLING_VERSION,
                           "estimand": "varimax-rotated ML loadings (fixed items, number of factors, extraction and "
                                       "rotation), aligned to the reference solution", "notes": []}
    bad = [p for p in per if p["status"] != "ok" or not p.get("converged", True)
           or min(p.get("uniquenesses") or [1]) <= HEYWOOD or min(p.get("congruence") or [1]) < MIN_CONGRUENCE]
    if bad:
        from ..core.refusals import lookup

        d = lookup("i06.efa.structure_mismatch")
        det = "; ".join(f"imputation {p['imputation']}: " + (p["error"] or (
            f"min congruence {min(p['congruence']):.3f}" if min(p.get("congruence") or [1]) < MIN_CONGRUENCE else
            "Heywood case or non-convergence")) for p in bad)
        rec.update(status="refused", reason="i06.efa.structure_mismatch", capability_id="i06.efa.structure_mismatch",
                   message=f"{d.reason}: {det} [i06.efa.structure_mismatch]. Supported alternative: {d.alternative}")
        return rec
    Ls = [np.array([[float(x) for x in RT._as_list(r)] for r in RT._as_list(fit.get("L"))]) for fit in fits]
    mean = np.mean(Ls, axis=0)
    rec["reference"] = {"label": "EFA of the average correlation matrix (exploratory summary, I06.efa.pooled_matrix; "
                                 "not pooled loadings, no standard errors)",
                        "loadings": {f"{labels[a]}:{fac[b]}": float(ref[a, b]) for a in range(len(items))
                                     for b in range(f)},
                        "uniquenesses": [float(x) for x in RT._as_list(raw.get("ref_uniq"))]}
    rec["aligned_summary"] = {"label": "aligned mean loadings over the imputations (DESCRIPTIVE, labelled exploratory)",
                              "loadings": {f"{labels[a]}:{fac[b]}": float(mean[a, b]) for a in range(len(items))
                                           for b in range(f)},
                              "between_sd": {f"{labels[a]}:{fac[b]}": float(np.std([L[a, b] for L in Ls], ddof=1))
                                             for a in range(len(items)) for b in range(f)}}
    rec["notes"].append("Factor order and signs are not identified by the data: each imputation's solution was aligned "
                        "to the reference (permutation, signs and congruences per imputation are recorded).")
    if not inference:
        if base.get("inference_refusal"):
            rec["notes"].append(base["inference_refusal"])
        rec["status"] = "ok"
        return rec
    over = [p["imputation"] for p in per if (p.get("boot_invalid") or 0) > 0.05 * ((p.get("boot_valid") or 0)
                                                                                   + (p.get("boot_invalid") or 0))]
    if over or any(fit.get("boot_var") is None for fit in fits):
        rec["notes"].append(f"Pooled inference withheld: more than 5 % invalid bootstrap fits in imputation(s) {over} "
                            "[i06.efa.pooled_inference].")
        rec["status"] = "ok"
        return rec
    Us = [np.array([float(x) for x in RT._as_list(fit.get("boot_var"))]).reshape(f, len(items)).T for fit in fits]
    terms = []
    for a in range(len(items)):
        for b in range(f):
            s = P.pool_scalar([L[a, b] for L in Ls], [U[a, b] for U in Us], math.inf, level=level)
            terms.append({"term": f"{labels[a]}:{fac[b]}", "term_r": f"{items[a]}:{fac[b]}", **s.to_dict()})
    rec.update(route_id="I06.efa.pooled_inference", capability_id="I06.efa.pooled_inference", terms=terms,
               df_com="Inf", df_convention="Rubin (1987) df, within-imputation variance from a nonparametric "
                                           "bootstrap of each completed dataset (aligned to the reference)",
               status="ok")
    return rec
