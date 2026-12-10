"""Validation and post-selection uncertainty (§12.5, §13): cross-validation (standard,
grouped, temporal), holdout evaluation with replication test, discovery stability by
resampling, full-procedure CV (selection inside training folds), prediction intervals."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, Status
from ..core.variables import Role
from ..rbridge.codegen import alias, r_num, r_str, r_vec
from .models import ModelCheckError, ModelSpec, check_model, model_view
from .session import RSession

R_VALIDATION_HELPERS = r"""# ---- StatExplore: validation helpers ----
sx_auc <- function(y, p) { r <- rank(p); n1 <- sum(y == 1); n0 <- sum(y == 0)
  if (n1 == 0 || n0 == 0) return(NA_real_); (sum(r[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0) }
sx_metrics <- function(y, pred, family) {
  if (family == "gaussian") return(c(RMSE = sqrt(mean((y - pred)^2)), MAE = mean(abs(y - pred)),
    R2 = 1 - sum((y - pred)^2) / sum((y - mean(y))^2)))
  p <- pmin(pmax(pred, 1e-12), 1 - 1e-12)
  c(log_loss = -mean(y * log(p) + (1 - y) * log(1 - p)), Brier = mean((y - p)^2), AUC = sx_auc(y, p))
}
# Drop test rows whose factor levels were not seen in training (cannot be predicted).
sx_seen <- function(train, test, vars) {
  ok <- rep(TRUE, nrow(test))
  for (v in vars) if (is.factor(test[[v]])) ok <- ok & as.character(test[[v]]) %in% unique(as.character(train[[v]]))
  ok
}
# EXT-A4-21 (alpha.6): the ACTUAL roster of every part (training rows, test rows, the fitted rows, the predicted rows,
# and for selection routes whether the selection ran on exactly the training rows), returned for verification
sx_roster <- list()
sx_rows_of <- function(x) I(as.integer(if (is.null(x)) integer() else if (is.data.frame(x)) rownames(x) else x))
sx_roster_add <- function(part, fold, train, test = NULL) {
  sx_roster[[length(sx_roster) + 1L]] <<- list(part = as.character(part), fold = fold, train = sx_rows_of(train),
    test = sx_rows_of(test), fitted = FALSE, fit = sx_rows_of(NULL), predicted_known = FALSE,
    predicted = sx_rows_of(NULL), selected = FALSE, selection_ok = FALSE)
  length(sx_roster)
}
sx_roster_set <- function(i, fit = NULL, pred = NULL, selection_ok = NULL) {
  if (!is.null(fit)) { sx_roster[[i]]$fitted <<- TRUE; sx_roster[[i]]$fit <<- sx_rows_of(fit) }
  if (!is.null(pred)) { sx_roster[[i]]$predicted_known <<- TRUE; sx_roster[[i]]$predicted <<- sx_rows_of(pred) }
  if (!is.null(selection_ok)) { sx_roster[[i]]$selected <<- TRUE; sx_roster[[i]]$selection_ok <<- isTRUE(selection_ok) }
  invisible(NULL)
}
sx_model_rows <- function(m) tryCatch(rownames(stats::model.frame(m)), error = function(e) NULL)
"""

SCHEMES = {"kfold": "k-fold (random rows)", "grouped": "Grouped k-fold (whole participants)",
           "temporal": "Temporal (train on earlier occasions, test on the next)"}


class ValidationInputError(ValueError):
    def __init__(self, msg: str = "", capabilities: list[str] | None = None):
        super().__init__(msg)
        self.capabilities = list(capabilities or [])


def _refuse_deferred(run: Any) -> None:
    """42A-02: a search whose validation is deferred from v1.4 (GLMM / CLMM / mmrm / survey) is refused here too, with
    the same stable capability ids and text as the AMD validation panel, before anything is split or fitted."""
    from ..discovery import validate as V

    caps = V.deferred(run)
    if caps:
        raise ValidationInputError(" ".join(f"[{c}] {V.VALIDATION_CAPABILITIES[c]}" for c in caps), capabilities=caps)


def _id_var(ds: Dataset) -> str | None:
    return next((v.name for v in ds.variables.values() if v.role is Role.ID), None)


def _time_var(ds: Dataset) -> str | None:
    return next((v.name for v in ds.variables.values() if v.role is Role.TIME), None)


def _model_lines(ds: Dataset, m: ModelSpec, data_expr: str, extra: list[str], reuse_levels: bool = False) -> list[str]:
    if data_expr == "dat":
        try:
            check_model(ds, m)
        except ModelCheckError as e:
            raise ValidationInputError(str(e)) from None
    """Complete-case data `sx_d` (model vars + extra columns) and the response column `sx_y`."""
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    used = list(dict.fromkeys([a(m.outcome)] + [a(v) for v in m.variables] + [a(v) for v in m.sample_vars]))
    y = a(m.outcome)
    L = [f"sx_used <- {r_vec(used)}",
         f"sx_keep <- {r_vec(list(dict.fromkeys(used + [e for e in extra if e not in used])))}",
         f"sx_d <- sx_complete({data_expr}, sx_keep)  # model variables + ID/time needed for splitting"]
    if m.family == "gaussian":
        L.append(f"sx_d$sx_y <- sx_d${y}")
    else:
        if not reuse_levels:  # the event level is fixed by the training data
            L.append(f"sx_lv <- if (is.factor(sx_d${y})) levels(sx_d${y}) else sort(unique(sx_d${y}))")
        L.append(f"sx_d$sx_y <- as.integer(as.character(sx_d${y}) == as.character(sx_lv[2]))")
    fam = "stats::gaussian()" if m.family == "gaussian" else "stats::binomial()"
    L += [f"sx_form <- sx_y ~ {m.rhs(ds)}",
          f"sx_fitfun <- function(d) stats::glm(sx_form, data = d, family = {fam})",
          f"sx_family <- {r_str(m.family)}",
          f"sx_mvars <- {r_vec([a(v) for v in m.variables])}"]
    return L


def _finish(session: RSession, ds: Dataset, kind: str, title: str, body: str, inputs: dict[str, Any],
            packages: list[str]) -> tuple[AnalysisResult, dict[str, bytes], Any]:
    from .framework import _alias_map, _as_list, _parse_table

    from .measurement import record
    from .sample_identity import parse as sample_identity, r_lines as sample_identity_r

    result, raw = session.run(ds, kind=kind, title=title, body=R_VALIDATION_HELPERS + body
                              + sample_identity_r(kind, inputs.get("scheme")), packages=packages, inputs=inputs)
    record(result, ds)
    artifacts: dict[str, bytes] = {}
    if raw is None:
        return result, artifacts, None
    names = _alias_map(ds)
    for t in _as_list(raw.get("tables")):
        result.tables.append(_parse_table(t, names))
    result.n_used = raw.get("n_used")
    if sample_identity(raw) is not None:        # EXT-A4-07 / REQ-11: analysed rows, n, partition
        result.values["sample_identity"] = sample_identity(raw)
    result.values["notes"] = [str(n) for n in _as_list(raw.get("notes"))]
    for c in _as_list(raw.get("checks")):
        result.messages.append(f"Check: {c}")
        if result.status is Status.OK:
            result.status = Status.WARNING
    return result, artifacts, raw


# ---- EXT-A4-21: actual roster verification ----------------------------------------------

def _complete_rows(ds: Dataset, names: list[str], part: str = "train") -> set[int]:
    """Row IDs (source position + 1 = R rowname) of the rows complete on `names` in the given part (independent of R)."""
    f = ds.analysis_frame(list(dict.fromkeys(names)), part=part).dropna()
    pos = pd.Series(np.arange(len(ds.raw.index)) + 1, index=ds.raw.index)
    return {int(x) for x in pos.loc[f.index]}


def _vec(x: Any) -> list[Any]:
    if x is None:
        return []
    return list(x) if isinstance(x, (list, tuple)) else [x]


def _verify(res: AnalysisResult, raw: dict[str, Any], scheme: str, *, k: int | None = None,
            expected: set[int] | None = None, table: str | None = None, n_test_col: str | None = None,
            n_train_col: str | None = None, plan: dict[str, tuple[set[int], set[int]]] | None = None,
            units: dict[int, str] | None = None, fraction: float | None = None, seed: int | None = None,
            skips: bool = False, target: str | None = None) -> None:
    """Verify the roster R actually used and record the partition identity (REQ-11). Any finding refuses the result:
    status FAILED, the reason in `messages`, `values['partition']['verified']` False (never drawn or exported as a
    verified validation)."""
    from ..core.identity import digest
    from ..discovery import partition as PV

    ro = [dict(r) for r in _vec(raw.get("roster")) if isinstance(r, dict)]
    F: list[PV.Finding] = []
    # alpha.7 (EXT-A4-21): exact integer row IDs, validated before use (int(1.9) == 1 is never row 1)
    universe = [PV.strict_int(x) for x in _vec(raw.get("universe"))]
    if any(x is None for x in universe):
        F.append(PV.Finding("id.malformed", "", f"{sum(x is None for x in universe)} analysed row ID(s) are not exact "
                                                "integers"))
    universe = [x for x in universe if x is not None]
    for r in ro:            # malformed part identities refuse the result before any later comparison coerces them
        try:
            PV._ids(_vec(r.get("train")) + _vec(r.get("test")) + (_vec(r.get("fit")) if r.get("fitted") else [])
                    + (_vec(r.get("predicted")) if r.get("predicted_known") else []))
        except TypeError as e:
            F.append(PV.Finding("id.malformed", str(r.get("part")), str(e)))
    if F:
        ro = []
    if expected is not None and set(universe) != set(expected):
        if set(universe) - set(expected):
            F.append(PV.Finding("id.unexpected", "", f"{len(set(universe) - set(expected))} analysed row(s) are not "
                                                     "complete rows of the analysis"))
        if set(expected) - set(universe):
            F.append(PV.Finding("id.missing", "", f"{len(set(expected) - set(universe))} complete row(s) are missing"))
    if len(set(universe)) != len(universe):
        F.append(PV.Finding("id.duplicate", "", "the analysed rows have duplicate row IDs"))
    unit_of = units
    if unit_of is None and raw.get("units") is not None:
        unit_of = dict(zip(universe, (str(u) for u in _vec(raw.get("units")))))
    times = None
    if raw.get("tpos") is not None:
        times = dict(zip(universe, (float(t) if t is not None else math.nan for t in _vec(raw.get("tpos")))))
    elif scheme == "temporal" and raw.get("times") is not None:
        times = dict(zip(universe, (float(t) if t is not None else math.nan for t in _vec(raw.get("times")))))
    clusters = dict(zip(universe, map(str, _vec(raw.get("clusters"))))) if _vec(raw.get("clusters")) else None
    parts = []
    for r in ro:
        parts.append({"part": r.get("part"), "fold": r.get("fold"), "train": _vec(r.get("train")),
                      "test": _vec(r.get("test")), "fit": _vec(r.get("fit")) if r.get("fitted") else None,
                      "predicted": _vec(r.get("predicted")) if r.get("predicted_known") else None,
                      "selection_ok": r.get("selection_ok") if r.get("selected") else None})
    if scheme == "subsample":
        F += _verify_subsamples(universe, parts, unit_of or {}, k or 0, fraction or 0.0)
    else:
        grouped = scheme == "grouped" or (scheme == "holdout" and unit_of is not None)
        F += PV.verify_parts(universe, parts, "grouped" if grouped and scheme != "holdout" else scheme,
                             k=k, unit_of=unit_of if grouped else None, times=times,
                             cluster_of=clusters if target == "cluster" else None)
        if scheme == "holdout" and unit_of is not None:
            for p in parts:
                ut = {unit_of.get(int(x)) for x in p["train"]}
                us = {unit_of.get(int(x)) for x in p["test"]}
                if ut & us:
                    F.append(PV.Finding("unit.overlap", str(p["part"]), f"{len(ut & us)} participant(s) in both parts"))
        if plan:
            for p in parts:
                tr, te = plan.get(str(p["part"]), (None, None))
                if tr is not None and {int(x) for x in p["train"]} != tr:
                    F.append(PV.Finding("roster.train_mismatch", str(p["part"]), "training rows are not the planned rows"))
                if te is not None and {int(x) for x in p["test"]} != te:
                    F.append(PV.Finding("roster.test_mismatch", str(p["part"]), "test rows are not the planned rows"))
        if scheme == "temporal" and times:
            F += _verify_temporal(universe, parts, times)
    t = next((t for t in res.tables if t.name == table), None) if table else None
    if t is not None:
        rows = [dict(zip(t.columns, r)) for r in t.rows]
        by = {str(p["part"]): p for p in parts}
        reported = []
        for r in rows:
            fv = r.get("fold")
            key = (str(r.get("split")) if "split" in r else "fold " + (
                str(int(fv)) if isinstance(fv, (int, float)) and not isinstance(fv, bool) and math.isfinite(fv)
                and float(fv).is_integer() else str(fv)))
            p = by.get(key)
            if p is None:
                F.append(PV.Finding("accounting.part", key, "reported part without a roster"))
                continue
            reported.append(str(p["part"]))
            if n_test_col and n_test_col in r and p["predicted"] is not None and int(r[n_test_col]) != len(p["predicted"]):
                F.append(PV.Finding("accounting.predictions", key, f"n_test {r[n_test_col]} but {len(p['predicted'])} "
                                                                   "predicted row(s)"))
            if n_train_col and n_train_col in r and int(r[n_train_col]) != len(p["train"]):
                F.append(PV.Finding("accounting.totals", key, f"n_train {r[n_train_col]} but {len(p['train'])} training rows"))
        n_skip = sum(1 for m in res.messages if m.startswith("Check: fold ")) if skips else 0
        if len(set(reported)) != len(reported) or len(reported) + n_skip != len(parts):
            F.append(PV.Finding("accounting.part", "", f"{len(parts)} part(s) ran; {len(reported)} reported and "
                                                       f"{n_skip} skipped with a reason"))
    pdig = [{"part": str(p["part"]), "fold": p["fold"], "train_rows": len(p["train"]), "test_rows": len(p["test"]),
             "predicted_rows": None if p["predicted"] is None else len(p["predicted"]),
             "train_sha256": digest(sorted(int(x) for x in p["train"])),
             "test_sha256": digest(sorted(int(x) for x in p["test"]))} for p in parts]
    res.values["partition"] = {
        "schema": PV.SCHEMA, "scheme": scheme, "k": k, "seed": seed, "rows": len(universe),
        "rows_sha256": digest(sorted(universe)),
        "identity": digest({"scheme": scheme, "k": k, "seed": seed, "universe": sorted(universe),
                            "parts": [[d["part"], d["train_sha256"], d["test_sha256"]] for d in pdig]}),
        "parts": pdig, "verified": not F, "findings": [vars(f) for f in F], "checks": sorted(PV.CHECKS)}
    res.values["result_scope"] = RESULT_SCOPE.get(res.kind, {})
    # the single source of the partition identity (core.binding.sample_metadata reads it): recorded ONLY from a verified
    # actual roster; a refused roster records none, so no consumer can bind to it
    res.values["partition_identity"] = res.values["partition"]["identity"] if not F else None
    if F:
        res.status = Status.FAILED
        res.messages.append(str(PV.PartitionError(F)) + " The validation result is refused.")


def _verify_subsamples(universe: list[int], parts: list[dict[str, Any]], unit_of: dict[int, str], n: int,
                       fraction: float) -> list[Any]:
    """Stability subsamples: whole units sampled without replacement, floor(fraction x units) of them."""
    from collections import Counter

    from ..discovery import partition as PV

    F = []
    U = set(universe)
    rows_of: dict[str, set[int]] = {}
    for r, u in unit_of.items():
        rows_of.setdefault(u, set()).add(int(r))
    want = math.floor(fraction * len(rows_of))
    if len(parts) != n:
        F.append(PV.Finding("roster.part", "", f"{len(parts)} subsample(s) for {n} declared"))
    for p in parts:
        name = str(p["part"])
        xs = [int(x) for x in p["train"]]
        if set(xs) - U:
            F.append(PV.Finding("roster.unexpected_id", name, "rows outside the analysed rows"))
        if any(c > 1 for c in Counter(xs).values()):
            F.append(PV.Finding("roster.duplicate_id", name, "a row sampled twice (sampling is without replacement)"))
        got = {unit_of.get(x) for x in xs if x in U}
        if any(rows_of.get(u, set()) != {x for x in xs if unit_of.get(x) == u} for u in got):
            F.append(PV.Finding("draw.unit_integrity", name, "a sampled unit is incomplete"))
        if len(got) != want:
            F.append(PV.Finding("draw.size", name, f"{len(got)} units sampled, declared {want}"))
        if not xs:
            F.append(PV.Finding("fold.empty_train", name, "empty subsample"))
        if p.get("selection_ok") is not None and p["selection_ok"] is not True:
            F.append(PV.Finding("roster.selection", name, "the selection did not run on exactly the subsample"))
    return F


def _verify_temporal(universe: list[int], parts: list[dict[str, Any]], times: dict[int, float]) -> list[Any]:
    """Temporal composition: occasion-position folds (train = occasions <= f, test = occasion f + 1) or rolling
    origins (train = time < t, test = time == t)."""
    from ..discovery import partition as PV

    F = []
    for p in parts:
        te = {int(x) for x in p["test"]}
        tr = {int(x) for x in p["train"]}
        if not te:
            continue
        ts = {times[x] for x in te if x in times}
        if len(ts) != 1:
            F.append(PV.Finding("time.chronology", str(p["part"]), "the test part is not one occasion"))
            continue
        t0 = next(iter(ts))
        want_te = {r for r in universe if times.get(r) == t0}
        want_tr = {r for r in universe if times.get(r, math.inf) < t0}
        if te != want_te:
            F.append(PV.Finding("roster.test_mismatch", str(p["part"]), "the test part is not every row of its occasion"))
        if tr != want_tr:
            F.append(PV.Finding("roster.train_mismatch", str(p["part"]), "training is not every earlier row"))
    return F


# REQ-11: per-row vs metric tables of the Validation workspace results (the Studio draws metric tables only)
RESULT_SCOPE = {
    "cross_validation": {"metric": ["Cross-validation summary", "Per-fold results"],
                         "per_row": [], "per_part": ["Per-fold results", "Participant overlap between training and test"],
                         "note": "every value is a metric of a part's held-out rows (one row per fold) or a summary "
                                 "of those metrics; no per-row prediction is stored"},
    "holdout_evaluation": {"metric": ["Holdout performance"], "per_row": [], "per_part": ["Interaction replication"],
                           "note": "training and holdout metrics over all rows of each part"},
    "procedure_cv": {"metric": ["Full-procedure cross-validation", "Full-procedure validation"], "per_row": [],
                     "per_part": ["Full-procedure cross-validation", "Full-procedure validation",
                                  "Models selected across folds"],
                     "note": "one row per fold: the selected model and its held-out metrics"},
    "discovery_stability": {"metric": ["Discovery stability"], "per_row": [],
                            "per_part": ["Selection trace (log10 p of every candidate in every resample)"],
                            "note": "selection frequencies over subsamples (not estimates with intervals)"},
}


# ---- cross-validation ------------------------------------------------------------------

def cross_validate(session: RSession, ds: Dataset, m: ModelSpec, scheme: str = "kfold", k: int = 5,
                   seed: int = 1) -> tuple[AnalysisResult, dict[str, bytes]]:
    ds = model_view(ds, m)
    if scheme not in SCHEMES:
        raise ValidationInputError("Unknown cross-validation scheme.")
    idv, tv = _id_var(ds), _time_var(ds)
    if scheme == "grouped" and not idv:
        raise ValidationInputError("Grouped cross-validation needs a variable with the participant-ID role.")
    if scheme == "temporal" and not tv:
        raise ValidationInputError("Temporal validation needs a variable with the time role.")
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    extra = ([a(idv)] if idv else []) + ([a(tv)] if tv and scheme == "temporal" else [])
    L = _model_lines(ds, m, "dat", extra)
    L.append(f"set.seed({int(seed)})")
    if scheme == "kfold":
        L += [f"sx_fold <- sample(rep(seq_len({k}), length.out = nrow(sx_d)))", f"sx_k <- {k}"]
    elif scheme == "grouped":
        L += [f"sx_g <- as.character(sx_d${a(idv)})", "sx_ug <- unique(sx_g)",
              f"sx_gf <- sample(rep(seq_len({k}), length.out = length(sx_ug)))",
              "sx_fold <- sx_gf[match(sx_g, sx_ug)]", f"sx_k <- {k}"]
    else:
        L += [f"sx_t <- sx_d${a(tv)}", "sx_tl <- if (is.factor(sx_t)) levels(droplevels(sx_t)) else sort(unique(sx_t))",
              "if (length(sx_tl) < 3) stop(\"Temporal validation needs at least 3 occasions.\")",
              "sx_k <- length(sx_tl) - 1"]
    L += [
        "sx_rows <- list(); sx_overlap <- integer(); sx_dropped <- 0",
        "for (sx_f in seq_len(sx_k)) {",
    ]
    if scheme == "temporal":
        L += ["  sx_pos <- match(as.character(sx_t), as.character(sx_tl))",
              "  sx_train <- sx_d[sx_pos <= sx_f, , drop = FALSE]; sx_test <- sx_d[sx_pos == sx_f + 1, , drop = FALSE]",
              "  sx_label <- paste0(\"train <= \", sx_tl[sx_f], \", test = \", sx_tl[sx_f + 1])"]
    else:
        L += ["  sx_train <- sx_d[sx_fold != sx_f, , drop = FALSE]; sx_test <- sx_d[sx_fold == sx_f, , drop = FALSE]",
              "  sx_label <- paste(\"fold\", sx_f)"]
    L += [
        "  sx_ri <- sx_roster_add(sx_label, sx_f, sx_train, sx_test)",
        "  sx_ok <- sx_seen(sx_train, sx_test, sx_mvars); sx_dropped <- sx_dropped + sum(!sx_ok); sx_test <- sx_test[sx_ok, , drop = FALSE]",
        "  sx_m <- sx_fitfun(sx_train)",
        "  sx_pred <- stats::predict(sx_m, newdata = sx_test, type = \"response\")",
        "  sx_roster_set(sx_ri, fit = sx_model_rows(sx_m), pred = rownames(sx_test))",
        "  sx_rows[[sx_f]] <- data.frame(split = sx_label, n_train = nrow(sx_train), n_test = nrow(sx_test),",
        "    t(sx_metrics(sx_test$sx_y, sx_pred, sx_family)))",
    ]
    if idv:
        L.append(f"  sx_overlap[sx_f] <- length(intersect(unique(as.character(sx_train${a(idv)})), unique(as.character(sx_test${a(idv)}))))")
    L += [
        "}",
        "sx_cv <- do.call(rbind, sx_rows)",
        "sx_mcols <- setdiff(names(sx_cv), c(\"split\", \"n_train\", \"n_test\"))",
        "sx_full <- sx_fitfun(sx_d)",
        "sx_in <- sx_metrics(sx_d$sx_y, stats::fitted(sx_full), sx_family)",
        "sx_sum <- data.frame(metric = sx_mcols, cv_mean = colMeans(sx_cv[sx_mcols]), cv_sd = apply(sx_cv[sx_mcols], 2, stats::sd),",
        "  in_sample = unname(sx_in[sx_mcols]))",
        f"sx_tabs <- list(sx_table(\"Cross-validation summary\", sx_sum, notes = paste0({r_str(SCHEMES[scheme])}, \". In-sample \",",
        "  \"values use the same rows the model was fitted to; the gap to cross-validated values is the optimism.\")),",
        "  sx_table(\"Per-fold results\", sx_cv))",
    ]
    if idv:
        L += ["sx_tabs[[3]] <- sx_table(\"Participant overlap between training and test\", data.frame(split = sx_cv$split,",
              "  participants_in_both = sx_overlap), notes = paste0(\"Non-zero values mean the same participants appear in \",",
              "  \"training and test folds: errors are optimistic for new participants (data leakage). Use grouped CV.\"))",
              "sx_checks <- if (any(sx_overlap > 0)) \"Participants appear in both training and test folds (leakage for "
              "generalization to new participants).\" else character()"]
    else:
        L.append("sx_checks <- character()")
    L += ["if (sx_dropped > 0) sx_checks <- c(sx_checks, paste(sx_dropped, \"test rows had factor levels unseen in training and were not predicted.\"))",
          "sx_result <- list(tables = sx_tabs, checks = sx_checks, n_used = nrow(sx_d), roster = sx_roster,",
          "  universe = sx_rows_of(sx_d)" + (f", units = I(as.character(sx_d${a(idv)}))" if idv else "")
          + (", tpos = I(match(as.character(sx_t), as.character(sx_tl)))" if scheme == "temporal" else "") + ")"]
    res, art, raw = _finish(session, ds, "cross_validation", f"Cross-validation: {m.display(ds)}", "\n".join(L) + "\n",
                            {"model": m.to_dict(), "scheme": scheme, "k": k, "seed": seed}, ["stats"])
    res.seed = seed
    if raw is not None:
        used = list(dict.fromkeys([m.outcome] + list(m.variables) + list(m.sample_vars)
                                  + ([idv] if idv else []) + ([tv] if scheme == "temporal" else [])))
        _verify(res, raw, {"kfold": "kfold", "grouped": "grouped", "temporal": "temporal"}[scheme],
                k=None if scheme == "temporal" else k, expected=_complete_rows(ds, used), table="Per-fold results",
                n_test_col="n_test", n_train_col="n_train", seed=seed)
    return res, art


# ---- holdout ----------------------------------------------------------------------------

def holdout_evaluate(session: RSession, ds: Dataset, m: ModelSpec) -> tuple[AnalysisResult, dict[str, bytes]]:
    ds = model_view(ds, m)
    if ds.holdout is None:
        raise ValidationInputError("No holdout has been reserved.")
    focal = ":".join(alias(ds.var(v).alias) for v in m.focal) if m.focal else None
    L = _model_lines(ds, m, "dat", [])
    L += [
        "sx_train <- sx_d; sx_m <- sx_fitfun(sx_train)",
    ] + _model_lines(ds, m, "sx_holdout_dat", [], reuse_levels=True) + [
        "sx_test <- sx_d",
        "sx_ri <- sx_roster_add(\"holdout\", 1L, sx_train, sx_test)",
        "sx_ok <- sx_seen(sx_train, sx_test, sx_mvars); sx_test <- sx_test[sx_ok, , drop = FALSE]",
        "sx_pred <- stats::predict(sx_m, newdata = sx_test, type = \"response\")",
        "sx_roster_set(sx_ri, fit = sx_model_rows(sx_m), pred = rownames(sx_test))",
        "sx_out <- sx_metrics(sx_test$sx_y, sx_pred, sx_family)",
        "sx_in <- sx_metrics(sx_train$sx_y, stats::fitted(sx_m), sx_family)",
        "sx_tabs <- list(sx_table(\"Holdout performance\", data.frame(metric = names(sx_out), training = unname(sx_in),",
        "  holdout = unname(sx_out)), notes = \"Model fitted on the training rows only, then applied to the reserved rows.\"))",
    ]
    if focal:
        test = "\"F\"" if m.family == "gaussian" else "\"Chisq\""
        L += [
            "# Replication: does the interaction hold up when the same model is fitted to the holdout alone?",
            "sx_rep <- function(d) { full <- sx_fitfun(d); red <- stats::update(full, . ~ . - " + focal + ")",
            f"  a <- stats::anova(red, full, test = {test}); c(df = a$Df[2], p = a[[ncol(a)]][2]) }}",
            "sx_r_train <- sx_rep(sx_train); sx_r_hold <- sx_rep(sx_test)",
            "sx_tabs[[2]] <- sx_table(\"Interaction replication\", data.frame(sample = c(\"training\", \"holdout\"),",
            "  n = c(nrow(sx_train), nrow(sx_test)), df = c(sx_r_train[[\"df\"]], sx_r_hold[[\"df\"]]),",
            "  p = c(sx_r_train[[\"p\"]], sx_r_hold[[\"p\"]])), notes = paste0(\"The holdout p-value is a fresh test: the \",",
            "  \"holdout played no part in choosing this model. It is smaller-sample, so a non-significant result is not \",",
            "  \"proof the effect is absent.\"))",
        ]
    L.append("sx_result <- list(tables = sx_tabs, n_used = nrow(sx_test), checks = if (sum(!sx_ok)) paste(sum(!sx_ok), "
             "\"holdout rows had unseen factor levels and were not predicted.\") else character(), roster = sx_roster)")
    ds.holdout.evaluations += 1
    res, art, raw = _finish(session, ds, "holdout_evaluation", f"Holdout evaluation: {m.display(ds)}",
                            "\n".join(L) + "\n", {"model": m.to_dict(), "evaluation_number": ds.holdout.evaluations},
                            ["stats"])
    if raw is not None:
        used = list(dict.fromkeys([m.outcome] + list(m.variables) + list(m.sample_vars)))
        tr, te = _complete_rows(ds, used), _complete_rows(ds, used, part="holdout")
        raw = dict(raw, universe=sorted(tr | te))
        unit = None
        if ds.holdout.group:
            f = ds.analysis_frame([ds.holdout.group], filtered=False)[ds.holdout.group]
            pos = pd.Series(np.arange(len(ds.raw.index)) + 1, index=ds.raw.index)
            unit = {int(pos[i]): repr(v) for i, v in f.items()}
        _verify(res, raw, "holdout", expected=tr | te, plan={"holdout": (tr, te)}, units=unit)
    if ds.holdout.evaluations > 1:
        res.messages.append(f"Check: the holdout has now been used {ds.holdout.evaluations} times. Each extra "
                            "look makes it less of an independent test (it starts to act as a tuning set).")
        if res.status is Status.OK:
            res.status = Status.WARNING
    return res, art


# ---- discovery stability & full-procedure CV -------------------------------------------------

@dataclass
class ResampleSpec:
    resamples: int = 20
    fraction: float = 0.8
    seed: int = 1
    folds: int = 5
    max_candidates: int = 2000
    target: str = "auto"      # longitudinal procedure CV: auto | cluster | participant | temporal (CD-11)


TARGETS = {
    "cluster": "New organizations: whole clusters held out; population-level predictions (fixed effects only)",
    "participant": "New participants in known organizations: whole participants held out; predictions use the "
                   "estimated cluster effects of the training data (participant effects unknown)",
    "temporal": "Future visits of known participants: each fold trains on earlier occasions only and predicts the next "
                "occasion with the participants' training-data random effects",
}


SCORE_R = (
    "# AUD134-01: selection and significance use the natural-log tail of each candidate's primary test (sx_primary_logp,\n"
    "# shared with AMD validation); ordinary p is kept for display only (two underflowed p-values are both 0 but their\n"
    "# log tails differ)\n"
    "sx_run_one <- function(a) tryCatch(do.call(sx_discover_one, a), error = function(e) NULL)\n"
    "sx_scores <- function() { rs <- lapply(sx_cands, sx_run_one)\n"
    "  list(p = vapply(rs, function(r) if (is.null(r) || is.null(r$p) || !length(r$p)) NA_real_ else as.numeric(r$p)[1], 0),\n"
    "       lp = vapply(rs, sx_primary_logp, 0)) }\n"
    "sx_pvals <- function() sx_scores()$p     # display only (kept for scripts written for earlier versions)\n")


def _discovery_setup(ds: Dataset, run: Any) -> tuple[str, list[Any], str | None]:
    from ..discovery.rcode import candidate_args, setup_script
    from ..discovery.space import enumerate_candidates

    s = run.settings
    if run.family in ("lmm", "glmm", "clmm", "gee"):
        raise ValidationInputError("Resampling stability is available for single-level (non-mixed) searches.")
    if run.family in ("ordinal", "multinomial"):
        raise ValidationInputError("Resampling stability and procedure cross-validation are available for Gaussian "
                                   "and binary searches; not yet for ordinal or multinomial outcomes.")
    if run.total > 2000:
        raise ValidationInputError("Resampling repeats the whole search many times: limit it to searches with at "
                                   "most 2,000 candidates.")
    cands = list(enumerate_candidates(s))
    idv = _id_var(ds)
    setup = setup_script(ds, s, run.family).replace("sx_result <- list(", "sx_setup_info <- list(")
    lines = [setup]
    if idv:
        lines.append(f"sx_dd$sx_group <- as.character(dat[rownames(sx_dd), {r_str(alias(ds.var(idv).alias))}])")
    else:
        lines.append("sx_dd$sx_group <- rownames(sx_dd)")
    lines.append("sx_cands <- list(" + ",\n  ".join(f"list({candidate_args(ds, c)})" for c in cands) + ")")
    lines.append(SCORE_R)
    return "\n".join(lines) + "\n", cands, idv


def stability(session: RSession, ds: Dataset, run: Any, rs: ResampleSpec) -> tuple[AnalysisResult, dict[str, bytes]]:
    from ..discovery.space import focal_label, view

    _refuse_deferred(run)
    ds = view(ds, run.settings)

    body, cands, idv = _discovery_setup(ds, run)
    labels = [focal_label(ds, c) + (f" | adj. {', '.join(ds.var(v).display_name for v in c.covariates)}" if c.covariates else "")
              for c in cands]
    body += "\n".join([
        f"sx_labels <- {r_vec(labels)}",
        f"set.seed({int(rs.seed)})",
        "sx_full <- sx_dd; sx_units <- unique(sx_full$sx_group)",
        f"sx_LP <- matrix(NA_real_, {int(rs.resamples)}, length(sx_cands))",
        f"for (sx_b in seq_len({int(rs.resamples)})) {{",
        f"  sx_take <- sample(sx_units, floor({r_num(rs.fraction)} * length(sx_units)))",
        "  sx_dd <- sx_full[sx_full$sx_group %in% sx_take, , drop = FALSE]",
        "  sx_ri <- sx_roster_add(paste0(\"resample\", sx_b), sx_b, sx_dd)",
        "  sx_LP[sx_b, ] <- sx_scores()$lp",
        "  sx_roster_set(sx_ri, selection_ok = identical(rownames(sx_dd), as.character(sx_roster[[sx_ri]]$train)))",
        "}",
        "sx_dd <- sx_full",
        "sx_sf <- sx_scores()",
        "sx_top <- apply(sx_LP, 1, sx_select_min)        # smallest log p; exact ties: lower candidate position",
        f"sx_idx <- {r_vec([float(c.index) for c in cands])}",
        "sx_freq <- data.frame(candidate = sx_idx, model = sx_labels, p_full_data = sx_sf$p,",
        "  log10_p_full_data = sx_sf$lp / log(10),",
        f"  selected_significant = colMeans(sx_LP < log({r_num(run.settings.alpha)}), na.rm = TRUE),",
        "  ranked_first = vapply(seq_along(sx_cands), function(j) mean(sx_top == j, na.rm = TRUE), 0),",
        "  resamples_scored = colSums(!is.na(sx_LP)))",
        "sx_freq <- sx_freq[order(-sx_freq$selected_significant, sx_freq$log10_p_full_data, sx_freq$candidate,",
        "                         na.last = TRUE), ]",
        "sx_trace <- data.frame(resample = rep(seq_len(nrow(sx_LP)), times = ncol(sx_LP)),",
        "  candidate = rep(sx_idx, each = nrow(sx_LP)), log10_p = as.vector(sx_LP) / log(10),",
        "  selected = as.vector(sapply(seq_len(ncol(sx_LP)), function(j) sx_top == j)))",
        "sx_result <- list(tables = list(sx_table(\"Discovery stability\", sx_freq, notes = paste0(\"Share of \",",
        f"  {int(rs.resamples)}, \" subsamples (\", {int(round(rs.fraction * 100))}, \"% of \", "
        + ("\"participants\"" if idv else "\"rows\"") + ", \") in which each model's interaction had p < \", "
        + r_num(run.settings.alpha) + ", \", and how often it ranked first. A frequency is not a p-value: \",",
        "  \"it shows how much the discovery depends on which observations happened to be sampled. Ranking and the \",",
        "  \"threshold use each test's natural-log tail (log10 p column), so p-values below the double range stay \",",
        "  \"ordered.\")),",
        "  sx_table(\"Selection trace (log10 p of every candidate in every resample)\", sx_trace,",
        "    notes = \"NA = the candidate could not be tested in that resample (failed, invalid or withheld): it never wins.\")),",
        "  n_used = nrow(sx_full), roster = sx_roster, universe = sx_rows_of(sx_full), units = I(as.character(sx_full$sx_group)))",
    ]) + "\n"
    res, art, raw = _finish(session, ds, "discovery_stability", "Discovery stability (resampling)", body,
                            {"run": run.id, "resample": vars(rs)}, ["detectseparation"])
    res.seed = rs.seed
    if raw is not None:
        _verify(res, raw, "subsample", k=int(rs.resamples), fraction=float(rs.fraction), seed=rs.seed)
    if raw is not None and res.tables:
        t = res.tables[0]
        ci, si, fi = t.columns.index("candidate"), t.columns.index("selected_significant"), t.columns.index("ranked_first")
        for row in t.rows:
            run.validation[int(row[ci])] = (f"stability: p < {run.settings.alpha:g} in {row[si]:.0%} of "
                                            f"{rs.resamples} resamples, ranked first in {row[fi]:.0%}")
    return res, art


def procedure_cv(session: RSession, ds: Dataset, run: Any, rs: ResampleSpec) -> tuple[AnalysisResult, dict[str, bytes]]:
    """Repeat the whole search inside each training fold; evaluate the selected model on the test fold."""
    from ..discovery.space import focal_label, model_terms, view

    if run.family == "lmm":
        return procedure_cv_longitudinal(session, ds, run, rs)
    _refuse_deferred(run)
    ds = view(ds, run.settings)

    body, cands, idv = _discovery_setup(ds, run)
    labels = [focal_label(ds, c) for c in cands]

    def rhs(c) -> str:
        full, _ = model_terms(c)
        return " + ".join(":".join(alias(ds.var(v).alias) for v in t) for t in full)
    fam = "stats::gaussian()" if run.family == "gaussian" else "stats::binomial()"
    body += "\n".join([
        f"sx_labels <- {r_vec(labels)}",
        f"sx_rhs <- {r_vec([rhs(c) for c in cands])}",
        f"sx_idx <- {r_vec([float(c.index) for c in cands])}",
        f"sx_family <- {r_str(run.family)}",
        f"set.seed({int(rs.seed)})",
        "sx_full <- sx_dd; sx_units <- unique(sx_full$sx_group)",
        f"sx_gf <- sample(rep(seq_len({int(rs.folds)}), length.out = length(sx_units)))",
        "sx_fold <- sx_gf[match(sx_full$sx_group, sx_units)]",
        "sx_rows <- list()",
        f"for (sx_f in seq_len({int(rs.folds)})) {{",
        "  sx_dd <- sx_full[sx_fold != sx_f, , drop = FALSE]      # selection uses the training fold only",
        "  sx_ri <- sx_roster_add(paste(\"fold\", sx_f), sx_f, sx_dd, sx_full[sx_fold == sx_f, , drop = FALSE])",
        "  sx_sc <- sx_scores(); sx_p <- sx_sc$p; sx_j <- sx_select_min(sx_sc$lp)",
        "  sx_roster_set(sx_ri, selection_ok = identical(rownames(sx_dd), as.character(sx_roster[[sx_ri]]$train)))",
        "  if (is.na(sx_j)) stop(paste(\"fold\", sx_f, \": no candidate could be tested on the training part\"))",
        "  sx_train <- sx_dd; sx_test <- sx_full[sx_fold == sx_f, , drop = FALSE]",
        f"  sx_m <- stats::glm(stats::as.formula(paste(\"sx_y ~\", sx_rhs[sx_j])), data = sx_train, family = {fam})",
        "  sx_vars <- all.vars(stats::as.formula(paste(\"~\", sx_rhs[sx_j])))",
        "  sx_test <- sx_complete(sx_test, c(\"sx_y\", sx_vars)); sx_test <- sx_test[sx_seen(sx_train, sx_test, sx_vars), , drop = FALSE]",
        "  sx_pred <- stats::predict(sx_m, newdata = sx_test, type = \"response\")",
        "  sx_roster_set(sx_ri, fit = sx_model_rows(sx_m), pred = rownames(sx_test))",
        "  sx_dd <- sx_test; sx_rt <- sx_run_one(sx_cands[[sx_j]])",
        "  sx_p_test <- if (is.null(sx_rt) || is.null(sx_rt$p)) NA_real_ else as.numeric(sx_rt$p)[1]",
        "  sx_rows[[sx_f]] <- data.frame(fold = sx_f, selected = sx_labels[sx_j], selected_index = sx_idx[sx_j],",
        "    p_training = sx_p[sx_j], log10_p_training = sx_sc$lp[sx_j] / log(10),",
        "    p_test_fold = sx_p_test, log10_p_test_fold = sx_primary_logp(sx_rt) / log(10), n_test = nrow(sx_test),",
        "    t(sx_metrics(sx_test$sx_y, sx_pred, sx_family)))",
        "}",
        "sx_dd <- sx_full",
        "sx_cvp <- do.call(rbind, sx_rows)",
        "sx_sel <- as.data.frame(table(selected = sx_cvp$selected), stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Full-procedure cross-validation\", sx_cvp, notes = paste0(\"In each fold the entire search ran on \",",
        "    \"the training part; the top-ranked model was then evaluated on the held-out fold. p_test_fold is a fresh \",",
        "    \"test of the selected interaction in data that played no part in selecting it.\")),",
        "  sx_table(\"Models selected across folds\", sx_sel[order(-sx_sel$Freq), , drop = FALSE],",
        "    notes = \"If different folds select different interactions, the discovery is unstable.\")),",
        "  n_used = nrow(sx_full), roster = sx_roster, universe = sx_rows_of(sx_full), units = I(as.character(sx_full$sx_group)))",
    ]) + "\n"
    res, art, raw = _finish(session, ds, "procedure_cv", "Full-procedure cross-validation", body,
                            {"run": run.id, "resample": vars(rs)}, ["detectseparation"])
    res.seed = rs.seed
    if raw is not None:
        _verify(res, raw, "grouped", k=int(rs.folds), table="Full-procedure cross-validation", n_test_col="n_test",
                seed=rs.seed)
    return res, art


# ---- prediction uncertainty -------------------------------------------------------------------

def prediction_uncertainty(session: RSession, ds: Dataset, m: ModelSpec, x: str | None = None,
                           conf: float = 0.95) -> tuple[AnalysisResult, dict[str, bytes]]:
    ds = model_view(ds, m)
    x = x or (m.focal[0] if m.focal else m.variables[0])
    if x not in m.variables:
        raise ValidationInputError("The x variable must be in the model.")
    from .builders import _PI_STATUS_R

    if m.family not in ("gaussian", "binomial"):       # AUD10-07: never borrow another family's intervals
        raise ValidationInputError(
            f"Prediction uncertainty is offered for linear (Gaussian) models (mean CI and new-observation prediction "
            f"interval) and binary logistic models (probability CI only). This is a {m.family} model: no interval is "
            "implemented for it, and treating it as binary or Gaussian would give invalid intervals.")
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    xa = a(x)
    others = [a(v) for v in m.variables if v != x]
    p1, p2 = session.new_plot_path(), session.new_plot_path()
    L = _model_lines(ds, m, "dat", []) + [
        "sx_m <- sx_fitfun(sx_d)",
        f"sx_xv <- if (is.factor(sx_d${xa})) factor(levels(sx_d${xa}), levels = levels(sx_d${xa})) else "
        f"seq(min(sx_d${xa}), max(sx_d${xa}), length.out = 60)",
        f"sx_held <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE],",
        "  function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        f"sx_nd <- do.call(data.frame, c(list({xa} = sx_xv), sx_held))",
    ]
    if m.family == "gaussian":
        L += [
            "sx_lm <- stats::lm(sx_form, data = sx_d)",
            f"sx_ci <- stats::predict(sx_lm, newdata = sx_nd, interval = \"confidence\", level = {r_num(conf)})",
            f"sx_pi <- stats::predict(sx_lm, newdata = sx_nd, interval = \"prediction\", level = {r_num(conf)})",
            "sx_nd$predicted <- sx_ci[, 1]; sx_nd$ci_low <- sx_ci[, 2]; sx_nd$ci_high <- sx_ci[, 3]",
            "sx_nd$pi_low <- sx_pi[, 2]; sx_nd$pi_high <- sx_pi[, 3]",
            # AUD10-07: the screens of the same fit beside the interval (no automatic switching)
            "sx_fit <- sx_lm; sx_ex <- rep(FALSE, nrow(sx_nd)); sx_po <- sx_nd",
            *_PI_STATUS_R,
            "sx_nd$pi_status <- sx_po$pi_status; sx_nd$pi_review <- sx_po$pi_review",
            f"sx_p <- ggplot2::ggplot(sx_nd, ggplot2::aes(x = {xa}, y = predicted, group = 1)) +",
            "  ggplot2::geom_ribbon(ggplot2::aes(ymin = pi_low, ymax = pi_high), fill = \"#fdae61\", alpha = 0.25) +",
            "  ggplot2::geom_ribbon(ggplot2::aes(ymin = ci_low, ymax = ci_high), fill = \"#2166ac\", alpha = 0.35) +",
            "  ggplot2::geom_line(linewidth = 1.1) +",
            f"  ggplot2::labs(title = \"Confidence vs prediction intervals\", subtitle = \"Blue: {round(conf * 100)}% CI "
            f"for the mean outcome. Orange: {round(conf * 100)}% prediction interval for one new person.\",",
            f"    x = sx_names[[\"{xa}\"]], y = sx_names[[sx_used[1]]]) + ggplot2::theme_minimal()",
        ]
        note = ("The confidence interval describes uncertainty about the AVERAGE outcome at each x; the prediction "
                "interval describes where ONE new person's outcome is likely to fall, so it is much wider.")
    else:
        L += [
            "sx_pr <- stats::predict(sx_m, newdata = sx_nd, type = \"link\", se.fit = TRUE)",
            f"sx_z <- stats::qnorm(1 - (1 - {r_num(conf)}) / 2)",
            "sx_nd$predicted <- stats::plogis(sx_pr$fit); sx_nd$ci_low <- stats::plogis(sx_pr$fit - sx_z * sx_pr$se.fit)",
            "sx_nd$ci_high <- stats::plogis(sx_pr$fit + sx_z * sx_pr$se.fit)",
            f"sx_p <- ggplot2::ggplot(sx_nd, ggplot2::aes(x = {xa}, y = predicted, group = 1)) +",
            "  ggplot2::geom_ribbon(ggplot2::aes(ymin = ci_low, ymax = ci_high), fill = \"#2166ac\", alpha = 0.3) +",
            f"  ggplot2::geom_line(linewidth = 1.1) + ggplot2::labs(title = \"Predicted probability with CI\", x = sx_names[[\"{xa}\"]],",
            "    y = \"Probability\") + ggplot2::theme_minimal()",
        ]
        note = ("For a binary outcome an individual prediction interval is not meaningful (the outcome is 0 or 1); "
                "the calibration plot shows whether predicted probabilities match observed proportions.")
    L += [f"ggplot2::ggsave({r_str(p1.as_posix())}, sx_p, width = 7, height = 4.8, dpi = 120)"]
    if m.family == "gaussian":
        L += ["sx_po <- data.frame(predicted = stats::fitted(sx_m), observed = sx_d$sx_y)",
              "sx_p2 <- ggplot2::ggplot(sx_po, ggplot2::aes(predicted, observed)) + ggplot2::geom_point(alpha = 0.3) +",
              "  ggplot2::geom_abline(linetype = 2) + ggplot2::labs(title = \"Predicted vs observed (in-sample)\") + ggplot2::theme_minimal()"]
    else:
        L += ["sx_po <- data.frame(p = stats::fitted(sx_m), y = sx_d$sx_y)",
              "sx_po$bin <- cut(sx_po$p, unique(stats::quantile(sx_po$p, seq(0, 1, 0.1))), include.lowest = TRUE)",
              "sx_cal <- stats::aggregate(cbind(p, y) ~ bin, data = sx_po, FUN = mean)",
              "sx_p2 <- ggplot2::ggplot(sx_cal, ggplot2::aes(p, y)) + ggplot2::geom_point(size = 2.5) + ggplot2::geom_line() +",
              "  ggplot2::geom_abline(linetype = 2) + ggplot2::coord_equal(xlim = c(0, 1), ylim = c(0, 1)) +",
              "  ggplot2::labs(title = \"Calibration (deciles of predicted probability)\", x = \"Mean predicted\", y = \"Observed proportion\") +",
              "  ggplot2::theme_minimal()"]
    L += [f"ggplot2::ggsave({r_str(p2.as_posix())}, sx_p2, width = 6, height = 4.8, dpi = 120)",
          f"sx_result <- list(tables = list(sx_table(\"Predictions\", sx_nd, notes = "
          + (f"paste({r_str(note)}, sx_pi_note)" if m.family == "gaussian" else r_str(note)) + ")), n_used = nrow(sx_d))"]
    res, art, _ = _finish(session, ds, "prediction_uncertainty", f"Prediction uncertainty: {m.display(ds)}",
                          "\n".join(L) + "\n", {"model": m.to_dict(), "x": x}, ["ggplot2"])
    for p in (p1, p2):
        if p.is_file():
            key = f"plots/{p.name}"
            art[key] = p.read_bytes()
            res.plots.append(key)
    return res, art


# ---- clustered / longitudinal full-procedure validation (v1.3.2, CD-11) ----------------------------------------

def _validation_target(run: Any, n_clusters: int | None, target: str) -> str:
    s = run.settings
    if target != "auto":
        return target
    return "cluster" if getattr(s, "cluster", None) and (n_clusters or 0) >= 10 else "participant"


def procedure_cv_longitudinal(session: RSession, ds: Dataset, run: Any,
                              rs: ResampleSpec) -> tuple[AnalysisResult, dict[str, bytes]]:
    """Gaussian longitudinal searches (workflow A): the entire search runs inside each training fold and the selected
    model is evaluated on data that played no part in selecting it. The split matches the declared prediction target;
    individual repeated rows are never split at random, and too few groups means 'unavailable', not a row split."""
    from ..discovery.history import context
    from ..discovery.rcode import candidate_args, setup_script
    from ..discovery.space import enumerate_candidates, focal_label, view

    s = run.settings
    if s.workflow == "structure":
        raise ValidationInputError("Workflow B compares covariance structures for one fixed part; there is no "
                                   "fixed-effect selection to cross-validate.")
    _refuse_deferred(run)       # 42A-02: mmrm (workflow A) is deferred - stable id, nothing fitted
    if run.total > rs.max_candidates:
        raise ValidationInputError(f"The whole search is repeated in every fold: limit it to searches with at most "
                                   f"{rs.max_candidates:,} candidates.")
    ctx = context(ds, run)
    if not ctx.current:
        raise ValidationInputError("The project changed since this search (" + "; ".join(ctx.differences) + "). "
                                   "Validation repeats the search on its own data view: run a new search first.")
    v = view(ds, s)
    leaky = [d.name for d in v.derived.values() if d.op in ("zscore", "center")]
    used = set([s.outcome] + s.candidates + s.required)
    if used & set(leaky):
        raise ValidationInputError("Standardized / centred derived variables (" + ", ".join(
            v.var(n).display_name for n in sorted(used & set(leaky))) + ") use whole-sample means: their scaling would "
            "leak information from the test folds. Use the raw variables for procedure validation.")
    n_cl = int(v.analysis_frame([s.cluster])[s.cluster].nunique()) if getattr(s, "cluster", None) else None
    target = _validation_target(run, n_cl, rs.target)
    if target not in TARGETS:
        raise ValidationInputError(f"Unknown validation target {target!r}.")
    if target == "cluster" and not getattr(s, "cluster", None):
        raise ValidationInputError("Holding out organizations needs a higher-level cluster in the search.")
    if target == "temporal" and not s.time:
        raise ValidationInputError("Future-visit validation needs a time variable.")
    cands = list(enumerate_candidates(s))
    setup = setup_script(v, s, run.family).replace("sx_result <- list(", "sx_setup_info <- list(")
    labels = [focal_label(v, c) for c in cands]
    k = int(rs.folds)
    min_units = {"cluster": max(2 * k, 10), "participant": max(2 * k, 20), "temporal": 0}[target]
    unit = {"cluster": "sx_cluster", "participant": "sx_gid", "temporal": "sx_gid"}[target]
    body = "\n".join([
        setup,
        "sx_cands <- list(" + ",\n  ".join(f"list({candidate_args(v, c, s)})" for c in cands) + ")",
        f"sx_labels <- {r_vec(labels)}",
        SCORE_R,
        f"sx_idx <- {r_vec([float(c.index) for c in cands])}",
        "sx_fit_rows <- NULL  # v1.4.0 audit P4-1: created in this request, so `<<-` below never reaches globalenv",
        "sx_fit_selected <- function(a, d) {",
        "  f <- stats::reformulate(if (length(a$full)) a$full else \"1\", response = \"sx_y\")",
        "  d <- sx_complete(d, c(\"sx_y\", a$vars, \"sx_gid\", if (sx_disc_has_cluster) \"sx_cluster\",",
        "                       if (sx_disc_has_time) c(\"sx_time\", \"sx_timef\", \"sx_occ\")))",
        "  if (sx_disc_has_time) d$sx_occ <- as.integer(d$sx_timef)",
        "  sx_fit_rows <<- rownames(d)",
        "  sx_fit_model(f, d)",
        "}",
        "sx_predict_target <- function(m, newd, target) {",
        "  if (inherits(m, \"merMod\")) {",
        "    rf <- switch(target, cluster = NA, participant = if (sx_disc_clustered) ~ (1 | sx_cluster) else NA, temporal = NULL)",
        "    return(as.numeric(stats::predict(m, newdata = newd, re.form = rf, allow.new.levels = TRUE)))",
        "  }",
        "  lev <- switch(target, cluster = 0, participant = if (sx_disc_clustered) 1 else 0,",
        "                temporal = if (sx_disc_clustered) 2 else 1)",
        "  as.numeric(stats::predict(m, newdata = newd, level = lev))",
        "}",
        f"sx_target <- {r_str(target)}",
        f"set.seed({int(rs.seed)})",
        "sx_full <- sx_dd",
        "sx_rows <- list(); sx_skip <- character()",
        "if (sx_target == \"temporal\") {",
        "  sx_times <- sort(unique(sx_full$sx_time))",
        f"  sx_cut <- utils::tail(sx_times, min({k}, max(length(sx_times) - 3, 0)))   # rolling origin: >= 3 earlier occasions",
        "  sx_folds <- lapply(sx_cut, function(t) list(train = sx_full$sx_time < t, test = sx_full$sx_time == t, label = t))",
        "} else {",
        f"  sx_units <- sort(unique(as.character(sx_full${unit})))",
        f"  sx_folds <- if (length(sx_units) < {min_units}) list() else {{",
        f"    sx_gf <- sample(rep(seq_len({k}), length.out = length(sx_units)))",
        f"    sx_uf <- sx_gf[match(as.character(sx_full${unit}), sx_units)]",
        f"    lapply(seq_len({k}), function(f) list(train = sx_uf != f, test = sx_uf == f, label = f)) }}",
        "}",
        "if (!length(sx_folds)) stop(paste0(\"Validation unavailable: too few \", switch(sx_target, cluster = \"clusters\",",
        f"  participant = \"participants\", temporal = \"occasions\"), \" for this target (need at least \", {min_units if min_units else 4},",
        "  \"). Rows of the same participant are never split at random instead.\"))",
        "for (sx_f in seq_along(sx_folds)) {",
        "  sx_dd <- sx_full[sx_folds[[sx_f]]$train, , drop = FALSE]      # the whole search sees the training part only",
        "  sx_ri <- sx_roster_add(paste(\"fold\", sx_folds[[sx_f]]$label), sx_f, sx_dd, sx_full[sx_folds[[sx_f]]$test, , drop = FALSE])",
        "  sx_sc <- sx_scores(); sx_p <- sx_sc$p",
        "  sx_roster_set(sx_ri, selection_ok = identical(rownames(sx_dd), as.character(sx_roster[[sx_ri]]$train)))",
        "  sx_j <- sx_select_min(sx_sc$lp)     # AUD134-01: smallest log tail; exact ties -> lower candidate position",
        "  if (is.na(sx_j)) { sx_skip <- c(sx_skip, paste0(\"fold \", sx_f, \": no candidate could be tested\")); next }",
        "  sx_m <- tryCatch(sx_fit_selected(sx_cands[[sx_j]], sx_dd), error = function(e) e)",
        "  if (inherits(sx_m, \"error\")) { sx_skip <- c(sx_skip, paste0(\"fold \", sx_f, \": \", conditionMessage(sx_m))); next }",
        "  sx_roster_set(sx_ri, fit = sx_fit_rows)",
        "  sx_test <- sx_full[sx_folds[[sx_f]]$test, , drop = FALSE]",
        "  sx_vars <- sx_cands[[sx_j]]$vars",
        "  sx_test <- sx_complete(sx_test, c(\"sx_y\", sx_vars, \"sx_gid\", if (sx_disc_has_cluster) \"sx_cluster\",",
        "    if (sx_disc_has_time) c(\"sx_time\", \"sx_timef\", \"sx_occ\")))",
        "  sx_test <- sx_test[sx_seen(sx_dd, sx_test, setdiff(sx_vars, c(\"sx_timef\"))), , drop = FALSE]",
        "  if (sx_target == \"temporal\") sx_test <- sx_test[as.character(sx_test$sx_gid) %in% as.character(sx_dd$sx_gid), , drop = FALSE]",
        "  sx_pred <- tryCatch(sx_predict_target(sx_m, sx_test, sx_target), error = function(e) rep(NA_real_, nrow(sx_test)))",
        "  sx_ok <- is.finite(sx_pred)",
        "  sx_roster_set(sx_ri, pred = rownames(sx_test)[sx_ok])",
        "  if (!any(sx_ok)) { sx_skip <- c(sx_skip, paste0(\"fold \", sx_f, \": no test row could be predicted\")); next }",
        "  sx_rows[[length(sx_rows) + 1]] <- data.frame(fold = sx_folds[[sx_f]]$label, selected = sx_labels[sx_j],",
        "    selected_index = sx_idx[sx_j], p_training = sx_p[sx_j], log10_p_training = sx_sc$lp[sx_j] / log(10),",
        "    n_train = nrow(sx_dd), n_test = sum(sx_ok), test_units =",
        f"    length(unique(as.character(sx_test${unit}[sx_ok]))), t(sx_metrics(sx_test$sx_y[sx_ok], sx_pred[sx_ok], \"gaussian\")))",
        "}",
        "sx_dd <- sx_full",
        "if (!length(sx_rows)) stop(paste(\"Validation unavailable:\", paste(sx_skip, collapse = \"; \")))",
        "sx_cvp <- do.call(rbind, sx_rows)",
        "sx_sel <- as.data.frame(table(selected = sx_cvp$selected), stringsAsFactors = FALSE)",
        "sx_result <- list(tables = list(",
        f"  sx_table(\"Full-procedure validation\", sx_cvp, notes = paste0({r_str(TARGETS[target])}, \". In each fold \",",
        "    \"the entire search ran on the training part only (selection, estimation, occasion index); the selected \",",
        "    \"model was then evaluated on the held-out part. Exploratory: post-selection limits still apply.\")),",
        "  sx_table(\"Models selected across folds\", sx_sel[order(-sx_sel$Freq), , drop = FALSE],",
        "    notes = \"If different folds select different models, the discovery is unstable.\")),",
        "  checks = sx_skip, n_used = nrow(sx_full), roster = sx_roster, universe = sx_rows_of(sx_full),",
        f"  units = I(as.character(sx_full${unit})), times = I(as.numeric(sx_full$sx_time)),",
        "  clusters = I(if (sx_disc_has_cluster) as.character(sx_full$sx_cluster) else character()))",
    ]) + "\n"
    res, art, raw = _finish(session, v, "procedure_cv", "Full-procedure validation (longitudinal)", body,
                            {"run": run.id, "resample": vars(rs), "target": target}, ["lme4", "nlme"])
    res.seed = rs.seed
    if raw is not None:
        _verify(res, raw, "temporal" if target == "temporal" else "grouped",
                k=None if target == "temporal" else k, table="Full-procedure validation", seed=rs.seed,
                skips=True, target=target)
    res.values["validation_target"] = TARGETS[target]
    return res, art
