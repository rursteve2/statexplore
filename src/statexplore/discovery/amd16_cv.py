"""v1.6.0 workstream V (V02, V03): grouped and time-aware predictive validation of structured mixed / longitudinal
candidates, with training-only preprocessing and training-only multiple imputation inside every training part.

Pinned contract (docs/v1.6.0/WS_AMD_NOTES.md; CONTRACTS.md section 9; 06 section V):
Partitions (made in Python before anything is fitted; never depend on outcomes or fitted performance)
  - Units are text keys of the declared grouping values (integer-valued numbers without ".0"), sorted ascending as
    text. K-fold assignment = discovery.validate._assign (the inherited rule): perm = PCG64([seed, repeat])
    .permutation(n_units); the unit at permutation position r gets fold r % K + 1.
  - target "cluster" (new clusters / new subjects): every row of a held-out unit is a test row; training = all other
    units. Predictions are MARGINAL over the random effects of the new unit (identity link: x'b exactly; other links:
    Gauss-Hermite, 30 nodes per dimension, <= 2 dimensions).
  - target "forecast" (existing subjects, later times): origins c1 < ... < cK; part k tests the rows with
    c_k <= time < c_(k+1) (last part: time >= c_K) and trains on the rows with time < c_k only (forward chaining);
    test rows of a subject without a training row are excluded (counted). Predictions are CONDITIONAL on the training
    fit's random-effect modes of that subject (plug-in), lme4 / clmm engines only.
  - target "crossed" (explicit new-level scenario of two crossed factors A, B): "new_a" holds out every row of the
    A-levels of the fold (B levels may also appear in training: their modes are used; B levels absent from training
    are integrated over, counted); "new_both" assigns A-levels (stream repeat) and B-levels (stream 1000 + repeat) to
    folds separately, tests the rows whose A and B are both in fold k, trains on the rows with neither, and excludes
    the rest (counted).
  - Leakage checks (exact): no held-out unit / level in its training part; forecast: every training time < every test
    time of the part. Singleton folds (fewer than 2 test units or 2 training units in a part) are refused before any
    fit (v02.cv.singleton_folds); a row-level split of clustered data is refused (v02.cv.leakage).
Fits: each part refits the candidate(s) with the structured route's own R code (mixed_struct.build_script, renamed
  per candidate) on the training rows only; "pipeline" refits EVERY fitted roster candidate and selects by the search
  rule inside the training part (exact ties: lower index); "fixed" refits one candidate (conditional / post-selection
  assessment). Predictions and metrics are computed in Python from the returned training parameters and the Python
  design of the test rows (model_builder.design_matrix); metrics = discovery.validate._metrics / _cat_metrics.
Training-only preprocessing (V03), in this order per part (and per imputation): imputation, then derivations.
  - MI: mice (pmm / norm only, continuous targets) with ignore = test rows, so the imputation model is fitted on
    training rows only; the test rows' OUTCOME is masked (never used to impute their predictors); one chain per
    imputation on L'Ecuyer-CMRG stream (part - 1) * m + imputation of set.seed(seed) (the v1.5.1 engine's stream rule);
    predictions averaged over the m completed test sets (response scale). Categorical targets are refused
    (v03.mi.ignore_categorical_leak: mice's polr / polyreg fit on ignored rows, V15-PF12); MI with the selection
    pipeline is refused (mi.route.r18.refused).
  - zscore / center of a model variable (from its source when it is a derived zscore / center variable) with the
    training mean / SD (n - 1); factor_score: one-factor ML (stats::factanal on the training correlation matrix,
    no rotation, sign: sum of loadings > 0), regression (Thomson) weights W = Sigma^-1 Lambda applied to items
    standardized with the training means / SDs. A model variable derived from all rows by zscore / center /
    factor_score that is not declared for re-derivation is refused (v03.preprocess.full_data_learned).
  - Every training artefact (parameters, training imputations, fitted training estimates) is returned as exact hex
    text; perturbing held-out outcomes / covariates must leave all of them identical (PF126, EXACT).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from ..core.refusals import Refused
from . import amd16 as A

VALIDATION_SCHEMA = "sx-amd-structured-validation/1"
KIND_VALIDATION = "amd_structured_validation"
TARGETS = {
    "cluster": "New clusters / subjects: every row of a held-out unit is held out; marginal predictions",
    "forecast": "Existing subjects, later times: forward-chaining origins, training rows before the origin only; "
                "conditional predictions",
    "crossed": "Crossed factors: an explicit new-level scenario with overlap controls",
}
SCENARIOS = {"new_a": "new levels of factor A (B levels may be known)",
             "new_both": "new levels of both factors (rows sharing one held-out level are excluded)"}
PIPELINES = {"fixed": "Fixed candidate (post-selection assessment of a model chosen on all data)",
             "pipeline": "Whole selection pipeline (every candidate refitted and the rule applied inside each "
                         "training part)"}
MI_METHODS = ("pmm", "norm")
PRE_OPS = ("zscore", "center", "factor_score")
Q_MARG = 30
LEARNED_OPS = ("zscore", "center", "factor_score")
# V02 conditional routes (OWN-160-09): enabled only when their predeclared calibration passed
# (tests/fixtures/v160/PF125_amd_group_time/CALIBRATION.md; evidence in docs/v1.6.0/WS_AMD_NOTES.md)
# PF125 calibration (R = 200 each, run 2026-12-15 on 09f7cc8; E:\sx_v160_work\amd\calibration\<route>\summary.json):
#   glmm  FAILED: mean(y - p_hat) = 0.00224, MCSE 0.00031 (7.2 MCSE > 4: FAIL; |mean| < delta 0.01); the
#         predictions equal native glmer + adaptive quadrature (PF125 exactness), the bias is the Laplace estimator's
#         small-cluster bias (8 rows per cluster). Ships as the typed refusal (OWN-160-09).
#   clmm  PASSED: 3 thresholds at 2.49 / 0.50 / 2.03 MCSE, all |mean| <= 0.0011; power control 36.2 / 9.5 / 43.2 MCSE.
#   mmrm  PASSED: mean -0.00039, 0.18 MCSE (delta 0.05).
CALIBRATION: dict[str, dict[str, Any]] = {
    "glmm": {"targets": ("cluster",), "status": "failed", "refusal": "v02.validation.glmm.uncalibrated",
             "evidence": "mean bias 0.00224 = 7.2 MCSE (R = 200; band 3 MCSE and 0.01)"},
    "clmm": {"targets": ("cluster",), "status": "passed", "refusal": "v02.validation.clmm.uncalibrated",
             "evidence": "max 2.49 MCSE, |mean| <= 0.0011 (R = 200); power control >= 9.5 MCSE"},
    "mmrm": {"targets": ("cluster",), "status": "passed", "refusal": "v02.validation.mmrm.uncalibrated",
             "evidence": "0.18 MCSE, mean -0.00039 (R = 200)"},
}


class ValidationInputError(ValueError):
    pass


@dataclass(frozen=True)
class ValidationSpec:
    target: str = "cluster"
    k: int = 5
    repeats: int = 1
    seed: int = 20261215
    origins: tuple = ()
    crossed_a: str | None = None
    crossed_b: str | None = None
    scenario: str = "new_a"
    pipeline: str = "fixed"
    candidate: int | None = None
    preprocess: tuple = ()          # ({"op": zscore|center, "var": v} | {"op": factor_score, "var": v, "items": [...]})
    mi: dict | None = None          # {"targets": [...], "method": pmm|norm, "m": 5, "maxit": 10, "seed": 1}
    survey: bool = False            # a survey design / design weights: refused (amd.validation.survey)
    row_split: bool = False         # a row-level split of clustered data: refused (v02.cv.leakage)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["origins"] = list(self.origins)
        d["preprocess"] = [dict(p) for p in self.preprocess]
        d["schema"] = VALIDATION_SCHEMA
        return d


# ------------------------------------------------------------------------------------------------ helpers

def unit_key(x: Any) -> str:
    """Text key of a grouping value: integer-valued numbers without a decimal part, other numbers by repr, text as is."""
    if isinstance(x, (float, np.floating)):
        return str(int(x)) if float(x).is_integer() else repr(float(x))
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return str(x)


def _family_kind(m: Any) -> str:
    if m.family == "ordinal":
        return "clmm"
    if m.selected_engine() in ("mmrm", "gls", "lme"):
        return "mmrm"
    return "lmm" if m.family == "gaussian" else "glmm"


def _subject(m: Any) -> str | None:
    if m.random:
        return m.random[0].group[0]
    return (m.residual or {}).get("subject")


def _time(m: Any) -> str | None:
    return (m.growth or {}).get("time") or (m.residual or {}).get("time")


def models_of(obj: Any, v: ValidationSpec) -> list[tuple[int, Any]]:
    """[(candidate index, StructuredModel)]: the fixed candidate, or every fitted roster candidate (pipeline)."""
    from ..analysis import model_builder as MB

    if hasattr(obj, "fixed") and hasattr(obj, "random"):          # a StructuredModel
        if v.pipeline == "pipeline":
            raise ValidationInputError("the whole selection pipeline needs a search result")
        return [(1, obj)]
    rec = obj.values["search"]
    specs = obj.values.get("candidates") or {}
    fitted = [r for r in rec["roster"] if r["status"] in ("fitted", "warning") and str(r["idx"]) in specs]
    if v.pipeline == "fixed":
        idx = v.candidate if v.candidate is not None else rec["ranking"].get("selected")
        row = next((r for r in fitted if r["idx"] == idx), None)
        if row is None:
            raise ValidationInputError(f"candidate {idx} was not fitted in the search")
        return [(idx, MB.StructuredModel.from_dict(specs[str(idx)]))]
    if not fitted:
        raise ValidationInputError("the search has no fitted candidate")
    return [(r["idx"], MB.StructuredModel.from_dict(specs[str(r["idx"])])) for r in fitted]


def _vars(models: list[tuple[int, Any]]) -> list[str]:
    out: list[str] = []
    for _, m in models:
        for x in m.variables():
            if x not in out:
                out.append(x)
    return out


def check_config(ds: Any, models: list[tuple[int, Any]], v: ValidationSpec, rule: str = "AIC") -> None:
    """Typed refusals and input errors of a validation request, before anything is split or fitted."""
    if v.survey:
        raise Refused("amd.validation.survey", "a survey design / design weights were declared")
    if v.row_split or v.target == "rows":
        raise Refused("v02.cv.leakage", "rows of the same subject / cluster would be split between training and test "
                                        "parts while the result is reported as prediction for new clusters")
    if v.target not in TARGETS:
        raise ValidationInputError(f"target must be one of {', '.join(TARGETS)}")
    if v.pipeline not in PIPELINES:
        raise ValidationInputError("pipeline must be fixed or pipeline")
    if v.mi and v.pipeline == "pipeline":
        raise Refused("mi.route.r18.refused", "model selection inside multiply imputed training parts")
    kinds = {_family_kind(m) for _, m in models}
    for kd in sorted(kinds & set(CALIBRATION)):
        if CALIBRATION[kd]["status"] == "passed" and v.target not in CALIBRATION[kd]["targets"]:
            raise Refused(CALIBRATION[kd]["refusal"], f"calibrated for the target(s) "
                                                      f"{', '.join(CALIBRATION[kd]['targets'])} only")
        if CALIBRATION[kd]["status"] != "passed":
            raise Refused(CALIBRATION[kd]["refusal"], f"calibration {CALIBRATION[kd]['status']}: "
                                                      f"{CALIBRATION[kd].get('evidence', '')}")
    if v.target == "forecast":
        engines = {m.selected_engine() for _, m in models}
        if engines - {"lmer", "glmer", "glmer.nb", "clmm"}:
            raise Refused("v02.forecast.unsupported_engine", "engines " + ", ".join(sorted(engines)))
        if not v.origins:
            raise ValidationInputError("a forecast validation needs at least one origin")
    if v.target == "crossed":
        if not v.crossed_a or not v.crossed_b or v.scenario not in SCENARIOS:
            raise ValidationInputError("declare the crossed factors A and B and the scenario (new_a | new_both)")
        for _, m in models:
            groups = {b.group for b in m.random}
            if (v.crossed_a,) not in groups or (v.crossed_b,) not in groups:
                raise ValidationInputError("A and B must both be random-effect grouping factors of the model")
    if v.k < 2 or v.repeats < 1:
        raise ValidationInputError("K must be at least 2 and repeats at least 1")
    used = set(_vars(models))
    declared = {p["var"] for p in v.preprocess}
    for p in v.preprocess:
        if p.get("op") not in PRE_OPS:
            raise ValidationInputError(f"preprocessing op must be one of {', '.join(PRE_OPS)}")
        if p["var"] not in used:
            raise ValidationInputError(f"{p['var']} is not a model variable")
        if ds.var(p["var"]).is_categorical:
            raise ValidationInputError(f"{p['var']} is categorical")
        if p["op"] == "factor_score" and len(p.get("items") or []) < 3:
            raise ValidationInputError("a one-factor score needs at least 3 items")
    for name in sorted(used):
        spec = ds.derived.get(name)
        if spec is not None and spec.op in LEARNED_OPS and name not in declared:
            raise Refused("v03.preprocess.full_data_learned",
                          f"{name} = {spec.op} learned on all rows; declare it for training-only re-derivation")
    if v.mi:
        mi = v.mi
        if mi.get("method", "pmm") not in MI_METHODS:
            raise ValidationInputError("the training-only imputation methods are pmm and norm")
        for t in mi.get("targets") or []:
            if t not in used:
                raise ValidationInputError(f"imputation target {t} is not a model variable")
            if ds.var(t).is_categorical:
                raise Refused("v03.mi.ignore_categorical_leak", f"{t} is categorical")
            if t == models[0][1].outcome:
                raise ValidationInputError("the outcome is never an imputation target (held-out outcomes are masked)")


def unit_frame(ds: Any, models: list[tuple[int, Any]], v: ValidationSpec) -> pd.DataFrame:
    """The analysed rows (complete on every model variable; MI targets may be missing) with their unit keys."""
    used = _vars(models)
    f = ds.analysis_frame(used)
    mi_t = set((v.mi or {}).get("targets") or [])
    need = [x for x in used if x not in mi_t]
    f = f[f[need].notna().all(axis=1)]
    m = models[0][1]
    out = pd.DataFrame({"row_id": [int(i) + 1 for i in f.index]})
    if v.target == "crossed":
        out["a"] = [unit_key(x) for x in f[v.crossed_a]]
        out["b"] = [unit_key(x) for x in f[v.crossed_b]]
    else:
        out["unit"] = [unit_key(x) for x in f[_subject(m)]]
    t = _time(m)
    if v.target == "forecast":
        if t is None:
            tv = next((tok.var for tt in m.fixed for tok in tt if tok.var not in (m.outcome,)
                       and not ds.var(tok.var).is_categorical), None)
            raise ValidationInputError("a forecast validation needs the model's declared time variable"
                                       + (f" (growth / residual model); {tv} is not declared as time" if tv else ""))
        out["time"] = f[t].to_numpy(float)
    return out


def _assign(units: list[str], k: int, seed: int, stream: int) -> dict[str, int]:
    from .validate import _assign as assign, _rng

    return assign(units, None, k, _rng(seed, stream))


def partitions(u: pd.DataFrame, v: ValidationSpec) -> list[dict[str, Any]]:
    """[{split, repeat, part, train: [row ids], test: [row ids], excluded: {reason: [row ids]}, ...}] (sorted ids)."""
    parts: list[dict[str, Any]] = []
    rid = u["row_id"].to_numpy(int)
    if v.target == "forecast":
        c = sorted(float(x) for x in v.origins)
        t = u["time"].to_numpy(float)
        for k, ck in enumerate(c, 1):
            hi = c[k] if k < len(c) else math.inf
            tr = t < ck
            te = (t >= ck) & (t < hi)
            seen = set(u.loc[tr, "unit"])
            ok = te & u["unit"].isin(seen).to_numpy()
            parts.append({"split": "forecast", "repeat": 1, "part": k, "origin": ck, "train": sorted(rid[tr].tolist()),
                          "test": sorted(rid[ok].tolist()),
                          "excluded": {"no_training_history": sorted(rid[te & ~ok].tolist())}})
        return parts
    for r in range(1, v.repeats + 1):
        if v.target == "cluster":
            fa = _assign(sorted(set(u["unit"])), v.k, v.seed, r)
            fold = u["unit"].map(fa).to_numpy(int)
            for k in range(1, v.k + 1):
                parts.append({"split": f"cv{r}", "repeat": r, "part": k, "train": sorted(rid[fold != k].tolist()),
                              "test": sorted(rid[fold == k].tolist()), "excluded": {}})
        elif v.scenario == "new_a":
            fa = _assign(sorted(set(u["a"])), v.k, v.seed, r)
            fold = u["a"].map(fa).to_numpy(int)
            for k in range(1, v.k + 1):
                tr, te = fold != k, fold == k
                known_b = set(u.loc[tr, "b"])
                parts.append({"split": f"cv{r}", "repeat": r, "part": k, "train": sorted(rid[tr].tolist()),
                              "test": sorted(rid[te].tolist()), "excluded": {},
                              "overlap": {"test_rows_b_known": int((te & u["b"].isin(known_b).to_numpy()).sum()),
                                          "test_rows_b_new": int((te & ~u["b"].isin(known_b).to_numpy()).sum())}})
        else:
            fa = _assign(sorted(set(u["a"])), v.k, v.seed, r)
            fb = _assign(sorted(set(u["b"])), v.k, v.seed, 1000 + r)
            ka, kb = u["a"].map(fa).to_numpy(int), u["b"].map(fb).to_numpy(int)
            for k in range(1, v.k + 1):
                te, tr = (ka == k) & (kb == k), (ka != k) & (kb != k)
                parts.append({"split": f"cv{r}", "repeat": r, "part": k, "train": sorted(rid[tr].tolist()),
                              "test": sorted(rid[te].tolist()),
                              "excluded": {"shares_a_held_out_level": sorted(rid[~te & ~tr].tolist())}})
    return parts


def verify_parts(u: pd.DataFrame, parts: list[dict[str, Any]], v: ValidationSpec) -> list[dict[str, Any]]:
    """Leakage and size checks of every part (exact). A leak is a program defect (v02.cv.leakage); a part with fewer
    than 2 test or training units is refused before any fit (v02.cv.singleton_folds). Returns per-part coverage."""
    ix = u.set_index("row_id")
    cov = []
    for p in parts:
        tr, te = ix.loc[p["train"]], ix.loc[p["test"]]
        if v.target == "forecast":
            if len(tr) and len(te) and float(tr["time"].max()) >= float(te["time"].min()):
                raise Refused("v02.cv.leakage", f"part {p['part']}: a training time is not before every test time")
            if not set(te["unit"]) <= set(tr["unit"]):
                raise Refused("v02.cv.leakage", f"part {p['part']}: a test subject has no training history")
            n_te, n_tr = te["unit"].nunique(), tr["unit"].nunique()
        elif v.target == "cluster":
            if set(tr["unit"]) & set(te["unit"]):
                raise Refused("v02.cv.leakage", f"part {p['part']}: a held-out unit has training rows")
            n_te, n_tr = te["unit"].nunique(), tr["unit"].nunique()
        else:
            if set(tr["a"]) & set(te["a"]) or (v.scenario == "new_both" and set(tr["b"]) & set(te["b"])):
                raise Refused("v02.cv.leakage", f"part {p['part']}: a held-out level has training rows")
            n_te, n_tr = te["a"].nunique(), tr["a"].nunique()
        if n_te < 2 or n_tr < 2:
            raise Refused("v02.cv.singleton_folds", f"{p['split']} part {p['part']}: {n_te} test and {n_tr} training "
                                                    "units")
        cov.append({"split": p["split"], "part": p["part"], "n_train": len(tr), "n_test": len(te),
                    "units_train": int(n_tr), "units_test": int(n_te),
                    "excluded": {k: len(x) for k, x in p.get("excluded", {}).items()},
                    "overlap": p.get("overlap")})
    return cov


def partition_digest(parts: list[dict[str, Any]]) -> str:
    return A.digest([{k: p[k] for k in ("split", "part", "train", "test")} for p in parts])


# ------------------------------------------------------------------------------------------------ R script

def _strip(script: str, idx: int) -> tuple[str, str]:
    head = "sx_main <- function() {"
    i = script.index(head)
    tail = "sx_result <- sx_main()\n"
    if not script.endswith(tail):
        raise RuntimeError("unexpected structured script layout")
    return script[:i], script[i:-len(tail)].replace(head, f"sx_main_c{idx} <- function() {{", 1)


def _r_ids(ids: list[int]) -> str:
    return "c(" + ", ".join(f"{int(i)}L" for i in ids) + ")" if ids else "integer(0)"


def build_r(ds: Any, models: list[tuple[int, Any]], parts: list[dict[str, Any]], v: ValidationSpec) -> str:
    from ..analysis import mixed_struct as MS
    from ..analysis import model_builder as MB
    from ..rbridge.codegen import r_str, r_vec

    a = lambda n: MS._a(ds)(n)  # noqa: E731
    helpers, bodies = "", []
    for idx, m in models:
        des = MB.design_matrix(ds, m)
        o = MS.StructOptions(diagnostics=False, plots=False, long={"traces": 0})
        h, b = _strip(MS.build_script(ds, m, des, o), idx)
        if len(h) > len(helpers):
            helpers = h
        bodies.append(b)
    outcome = models[0][1].outcome
    pre_lines = []
    for p in v.preprocess:
        col = a(p["var"])
        if p["op"] in ("zscore", "center"):
            spec = ds.derived.get(p["var"])
            src = a(spec.sources[0]) if spec is not None and spec.op == p["op"] else col
            pre_lines.append(f"  x <- d[[{r_str(src)}]]; mu <- mean(x[tr], na.rm = TRUE); "
                             + ("s <- stats::sd(x[tr], na.rm = TRUE)" if p["op"] == "zscore" else "s <- 1"))
            pre_lines.append(f"  d[[{r_str(col)}]] <- (x - mu) / s")
            pre_lines.append(f"  art[[{r_str(p['var'])}]] <- list(op = {r_str(p['op'])}, mean = sprintf(\"%a\", mu), "
                             "sd = sprintf(\"%a\", s), n = sum(tr & !is.na(x)))")
        else:
            items = r_vec([a(i) for i in p["items"]])
            pre_lines += [
                f"  X <- as.matrix(d[, {items}, drop = FALSE]); ok <- tr & stats::complete.cases(X)",
                "  mu <- colMeans(X[ok, , drop = FALSE]); s <- apply(X[ok, , drop = FALSE], 2, stats::sd)",
                "  R <- stats::cor(X[ok, , drop = FALSE])",
                "  fa <- stats::factanal(covmat = R, factors = 1, n.obs = sum(ok), rotation = \"none\")",
                "  L <- as.numeric(fa$loadings[, 1]); if (sum(L) < 0) L <- -L; psi <- as.numeric(fa$uniquenesses)",
                "  W <- solve(tcrossprod(L) + diag(psi), L)",
                "  Z <- sweep(sweep(X, 2, mu), 2, s, \"/\")",
                f"  d[[{r_str(a(p['var']))}]] <- as.numeric(Z %*% W)",
                f"  art[[{r_str(p['var'])}]] <- list(op = \"factor_score\", mean = I(sprintf(\"%a\", mu)), "
                "sd = I(sprintf(\"%a\", s)), loadings = I(sprintf(\"%a\", L)), uniqueness = I(sprintf(\"%a\", psi)), "
                "weights = I(sprintf(\"%a\", W)), n = sum(ok))",
            ]
    mi = v.mi or {}
    M = int(mi.get("m", 1)) if mi else 1
    used = [a(x) for x in _vars(models)]
    subj = _subject(models[0][1])
    L = [helpers, *bodies,
         "sx_all <- dat",
         f"sx_used_all <- {r_vec(used)}",
         f"sx_y <- {r_str(a(outcome))}",
         f"sx_parts <- list({', '.join('list(train = ' + _r_ids(p['train']) + ', test = ' + _r_ids(p['test']) + ')' for p in parts)})",
         "sx_hex <- function(x) if (is.numeric(x)) I(sprintf(\"%a\", x)) else I(as.character(x))",
         "sx_pp <- function(d, tr) {", "  art <- list()", *pre_lines, "  list(d = d, art = art)", "}"]
    if mi:
        targets = [a(t) for t in mi["targets"]]
        L += [
            f"sx_mi_targets <- {r_vec(targets)}",
            f"sx_mi_vars <- setdiff(sx_used_all, {r_str(a(subj)) if subj else 'character(0)'})",
            "sx_mi <- function(d, tr, q) {",
            "  x <- d[, sx_mi_vars, drop = FALSE]; x[[sx_y]][!tr] <- NA",
            "  meth <- stats::setNames(rep(\"\", ncol(x)), names(x))",
            f"  meth[sx_mi_targets] <- {r_str(mi.get('method', 'pmm'))}; meth[sx_y] <- if (any(!tr)) "
            f"{r_str(mi.get('method', 'pmm'))} else \"\"",
            "  where <- is.na(x); pred <- mice::make.predictorMatrix(x)",
            "  RNGkind(\"L'Ecuyer-CMRG\", \"Inversion\", \"Rejection\")",
            f"  set.seed({int(mi.get('seed', 1))}L); s <- .Random.seed",
            "  for (i in seq_len(q)) s <- parallel::nextRNGStream(s)",
            "  assign(\".Random.seed\", s, envir = globalenv())",
            "  imp <- mice::mice(x, m = 1, method = meth, predictorMatrix = pred, where = where, ignore = !tr,",
            f"    maxit = {int(mi.get('maxit', 10))}L, seed = NA, printFlag = FALSE)",
            "  cx <- mice::complete(imp, 1)",
            "  for (t in sx_mi_targets) d[[t]] <- cx[[t]]",
            "  art <- lapply(stats::setNames(nm = sx_mi_targets), function(t) { r <- which(where[, t])",
            "    list(rows = I(as.integer(rownames(d)[r])), train = I(tr[r]), values = sx_hex(cx[[t]][r])) })",
            "  list(d = d, art = art, logged = if (is.null(imp$loggedEvents)) 0L else nrow(imp$loggedEvents))",
            "}",
        ]
    L += [
        "sx_out <- list()",
        "for (sx_k in seq_along(sx_parts)) {",
        "  sx_p <- sx_parts[[sx_k]]; sx_ids <- c(sx_p$train, sx_p$test)",
        "  sx_dk <- sx_all[as.character(sx_ids), , drop = FALSE]; sx_tr <- sx_ids %in% sx_p$train",
        "  sx_imps <- list()",
        f"  for (sx_i in seq_len({M}L)) {{",
        "    sx_d0 <- sx_dk; sx_miart <- NULL",
    ]
    if mi:
        L += ["    sx_m <- tryCatch(sx_mi(sx_d0, sx_tr, (sx_k - 1L) * " + f"{M}L + sx_i), error = function(e) e,",
              "      finally = RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\"))",
              "    if (inherits(sx_m, \"error\")) { sx_imps[[sx_i]] <- list(error = conditionMessage(sx_m)); next }",
              "    sx_d0 <- sx_m$d; sx_miart <- sx_m$art"]
    L += [
        "    sx_pp0 <- tryCatch(sx_pp(sx_d0, sx_tr), error = function(e) e)",
        "    if (inherits(sx_pp0, \"error\")) { sx_imps[[sx_i]] <- list(error = conditionMessage(sx_pp0)); next }",
        "    sx_test <- sx_pp0$d[!sx_tr, intersect(sx_used_all, names(sx_pp0$d)), drop = FALSE]",
        "    dat <- sx_pp0$d[sx_tr, , drop = FALSE]",
        "    sx_fits <- list()",
    ]
    for idx, _m in models:
        L += [
            f"    sx_r <- tryCatch(sx_main_c{idx}(), error = function(e) list(error = conditionMessage(e)))",
            "    if (!is.null(sx_r$values)) { sx_v <- sx_r$values",
            "      sx_ft <- Filter(function(t) identical(t$name, \"Model fit\"), sx_r$tables)",
            "      sx_ic <- if (length(sx_ft)) list(AIC = sx_num1(sx_ft[[1]]$data$AIC), BIC = sx_num1(sx_ft[[1]]$data$BIC),",
            "        BIC_n = sx_num1(sx_ft[[1]]$data$BIC_n)) else list()",
            "      sx_v$hex <- list(beta = sx_hex(unlist(sx_v$beta)), sigma2 = sx_hex(sx_v$sigma2), logLik = sx_hex(sx_v$logLik),",
            "        theta = sx_hex(sx_v$theta), G = lapply(sx_v$G, function(g) sx_hex(unlist(g$matrix))),",
            "        alpha = if (is.null(sx_v$alpha)) NULL else sx_hex(unlist(sx_v$alpha)),",
            "        ranef = if (is.null(sx_v$ranef)) NULL else sx_hex(sx_v$ranef$mode))",
            f"      sx_fits[[\"c{idx}\"]] <- list(values = sx_v, ic = sx_ic, checks = I(as.character(sx_r$checks))) }}",
            f"    else sx_fits[[\"c{idx}\"]] <- list(error = if (!is.null(sx_r$error)) sx_r$error else \"refused\",",
            "      refusal = sx_r$refusal)",
        ]
    L += [
        "    sx_imps[[sx_i]] <- list(fits = sx_fits, pre = sx_pp0$art, mi = sx_miart,",
        "      test = lapply(sx_test, function(x) if (is.factor(x)) I(as.character(x)) else sx_hex(x)),",
        "      test_rows = I(as.integer(rownames(sx_test))))",
        "  }",
        "  sx_out[[sx_k]] <- list(imps = sx_imps)",
        "}",
        "dat <- sx_all",
    ]
    glab = []
    for idx, m in models:
        for j, b in enumerate(m.random, 1):
            glab.append(f"c{idx}_g{j} = I({MS._group_expr(ds, b.group, 'sx_all')})")
    L += [f"sx_result <- list(parts = sx_out, glabs = list({', '.join(glab)}), rows = I(as.integer(rownames(sx_all))))"]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------ predictions

def _hexf(x: Any) -> float:
    if x is None:
        return float("nan")
    if isinstance(x, list):
        x = x[0]
    s = str(x)
    if s in ("NA", "NaN"):
        return float("nan")
    if s in ("Inf", "-Inf"):
        return float(s.replace("Inf", "inf"))
    return float.fromhex(s)


def _hexv(xs: Any) -> list[float]:
    if xs is None:
        return []
    if not isinstance(xs, list):
        xs = [xs]
    return [_hexf(x) for x in xs]


class _FrameView:
    """A dataset view whose analysis frame is a given frame (the test rows' preprocessed / imputed values); metadata
    from the dataset. Used to build the model's own Python design (model_builder.design_matrix) for those values."""

    def __init__(self, ds: Any, frame: pd.DataFrame):
        self._ds, self._f = ds, frame

    def analysis_frame(self, names: list[str] | None = None, filtered: bool = True, **_kw: Any) -> pd.DataFrame:
        return self._f[list(names)] if names is not None else self._f

    def __getattr__(self, k: str) -> Any:
        return getattr(self._ds, k)


GINV = {"identity": lambda e: e, "log": np.exp, "logit": lambda e: 1 / (1 + np.exp(-e)),
        "probit": lambda e: __import__("scipy.stats", fromlist=["norm"]).norm.cdf(e),
        "cloglog": lambda e: 1 - np.exp(-np.exp(e))}


def _gh(Q: int) -> tuple[np.ndarray, np.ndarray]:
    x, w = np.polynomial.hermite.hermgauss(Q)
    return x, w


def marginal(eta: float, z: np.ndarray, G: np.ndarray, f: Any, Q: int = Q_MARG) -> Any:
    """E[f(eta + z'u)], u ~ N(0, G), Gauss-Hermite product rule (d <= 2). `f` may return a vector (class probs)."""
    d = len(z)
    if d == 0:
        return f(np.array([eta]))[0]
    x, w = _gh(Q)
    ev, evec = np.linalg.eigh(G)
    Lm = evec @ np.diag(np.sqrt(np.clip(ev, 0, None)))
    if d == 1:
        u = math.sqrt(2) * Lm[0, 0] * x
        vals = f(eta + z[0] * u)
        return np.tensordot(w, vals, axes=(0, 0)) / math.sqrt(math.pi)
    if d == 2:
        X = np.array([[a, b] for a in x for b in x])
        W = np.array([a * b for a in w for b in w])
        U = math.sqrt(2) * X @ Lm.T
        vals = f(eta + U @ z)
        return np.tensordot(W, vals, axes=(0, 0)) / math.pi
    raise ValueError("more than 2 new random-effect dimensions")


def _ordinal_probs(alpha: np.ndarray, link: str):
    F = GINV[link]

    def f(eta: np.ndarray) -> np.ndarray:
        eta = np.atleast_1d(eta)
        C = F(alpha[None, :] - eta[:, None])
        C = np.column_stack([np.zeros(len(eta)), C, np.ones(len(eta))])
        return np.diff(C, axis=1)
    return f


class PartFailure(Exception):
    pass


def predict_part(ds: Any, m: Any, fit: dict[str, Any], test_vals: dict[str, Any], test_rows: list[int],
                 glabs: dict[str, list[str]], row_pos: dict[int, int], base: pd.DataFrame, cidx: int,
                 classes: list[Any] | None) -> tuple[np.ndarray, list[str], np.ndarray]:
    """Held-out predictions of one fitted part: response-scale mean (n,) or class probabilities (n x K). `kinds`
    says per row whether the prediction is marginal (new unit), conditional (all units known) or mixed."""
    from ..analysis import model_builder as MB

    v = fit["values"]
    # frame: the analysed full frame with the test rows' (preprocessed / imputed) values substituted
    f = base.copy()
    pos = [row_pos[r] for r in test_rows]
    for col, vals in test_vals.items():
        name = next((n for n in f.columns if ds.var(n).alias == col), None)
        if name is None:
            continue
        if ds.var(name).is_categorical:
            continue                                     # categories are never changed by preprocessing / MI here
        f.iloc[pos, f.columns.get_loc(name)] = np.asarray(_hexv(vals), float)
    des = MB.design_matrix(_FrameView(ds, f), m)
    X = des.X[pos, :]
    names = list(des.r_names)
    bnames = list(v.get("beta_names") or [])
    beta = dict(zip(bnames, _hexv(v["hex"]["beta"])))
    for j, nm in enumerate(names):
        if np.any(X[:, j] != 0) and (nm not in beta or not math.isfinite(beta[nm])):
            if m.family == "ordinal" and nm == "(Intercept)":
                continue
            raise PartFailure(f"column {nm} is not estimable in the training part")
    use = [j for j, nm in enumerate(names) if nm in beta and math.isfinite(beta[nm])]
    eta = X[:, use] @ np.array([beta[names[j]] for j in use]) if use else np.zeros(len(test_rows))
    if m.offset:
        eta = eta + np.log(f.iloc[pos][m.offset].to_numpy(float))
    G = []
    gl = v.get("G") or []
    gh = v["hex"].get("G") or []
    for j, g in enumerate(gl):
        effs = list(g["effects"]) if isinstance(g["effects"], list) else [g["effects"]]
        vals = _hexv(gh[j]) if j < len(gh) else []
        G.append((effs, np.array(vals, float).reshape(len(effs), len(effs))))
    ranef = v.get("ranef") or {}
    modes: dict[tuple[int, str, str], float] = {}
    if ranef:
        blk, lev, eff = ranef["block"], ranef["level"], ranef["effect"]
        hx = _hexv(v["hex"]["ranef"])
        blk = blk if isinstance(blk, list) else [blk]
        lev = lev if isinstance(lev, list) else [lev]
        eff = eff if isinstance(eff, list) else [eff]
        modes = {(int(b), str(l_), str(e)): x for b, l_, e, x in zip(blk, lev, eff, hx)}
    known_lev = {(b, l_) for (b, l_, _e) in modes}
    link = m.link_
    out, kinds = [], []
    ginv = GINV[link]
    fprob = _ordinal_probs(np.array(_hexv(v["hex"]["alpha"])), link) if m.family == "ordinal" else None
    for i, r in enumerate(test_rows):
        e = float(eta[i])
        znew, gnew, nkn, nnew = [], [], 0, 0
        for j, b in enumerate(m.random, 1):
            lab = glabs[f"c{cidx}_g{j}"][row_pos[r]]
            effs, Gj = G[j - 1]
            zj = []
            for ef in effs:
                if ef == "(Intercept)":
                    zj.append(1.0)
                elif ef in names:
                    zj.append(float(des.X[row_pos[r], names.index(ef)]))
                else:
                    raise PartFailure(f"random effect {ef} has no design column")
            if (j, lab) in known_lev:
                nkn += 1
                e += sum(z * modes.get((j, lab, ef), 0.0) for z, ef in zip(zj, effs))
            else:
                nnew += 1
                znew += zj
                gnew.append(Gj)
        kinds.append("marginal" if not m.random or (nkn == 0) else "conditional" if nnew == 0 else
                     "marginal over new, conditional on known")
        if fprob is not None:
            if znew:
                Gb = _bdiag(gnew)
                out.append(marginal(e, np.array(znew), Gb, fprob))
            else:
                out.append(fprob(np.array([e]))[0])
        elif link == "identity" or not znew:
            out.append(float(ginv(np.array([e]))[0]))
        else:
            out.append(float(marginal(e, np.array(znew), _bdiag(gnew), lambda x: ginv(x))))
    return np.array(out), kinds, np.asarray(eta, float)


def _bdiag(ms: list[np.ndarray]) -> np.ndarray:
    n = sum(x.shape[0] for x in ms)
    out = np.zeros((n, n))
    i = 0
    for x in ms:
        k = x.shape[0]
        out[i:i + k, i:i + k] = x
        i += k
    return out


# ------------------------------------------------------------------------------------------------ run

def _list(x: Any) -> list[Any]:
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def run_validation(session: Any, ds: Any, obj: Any, v: ValidationSpec) -> tuple[Any, dict[str, bytes]]:
    """Validate a fixed candidate or the whole search pipeline; returns (AnalysisResult kind amd_structured_validation,
    {}). Typed refusals are raised before any split or fit."""
    from ..core.schema import AnalysisResult, Status, Table
    from .engine import data_signature
    from .validate import _cat_metrics, _metrics

    models = models_of(obj, v)
    rule = obj.values["search"]["spec"]["rule"] if hasattr(obj, "values") and "search" in getattr(obj, "values", {}) \
        else "AIC"
    check_config(ds, models, v, rule)
    u = unit_frame(ds, models, v)
    parts = partitions(u, v)
    coverage = verify_parts(u, parts, v)
    body = build_r(ds, models, parts, v)
    pk = ["lme4", "lmerTest", "ordinal", "mmrm", "nlme", "MASS"] + (["mice"] if v.mi else [])
    m0 = models[0][1]
    title = f"Structured validation: {TARGETS[v.target].split(':')[0]} ({PIPELINES[v.pipeline].split(' (')[0]})"
    result, raw = session.run(ds, kind=KIND_VALIDATION, title=title, body=body, packages=pk,
                              inputs={"analysis": KIND_VALIDATION, "spec": v.to_dict(),
                                      "models": {str(i): m.to_dict() for i, m in models}})
    result.seed = v.seed
    used = _vars(models)
    full = ds.analysis_frame(used)
    base = full.loc[[r - 1 for r in u["row_id"]]]
    row_pos_all = {int(r): i for i, r in enumerate(u["row_id"])}
    rec: dict[str, Any] = {"schema": VALIDATION_SCHEMA, "spec": v.to_dict(), "target": TARGETS[v.target],
                           "pipeline": PIPELINES[v.pipeline], "data_signature": data_signature(ds),
                           "partition_digest": partition_digest(parts), "coverage": coverage,
                           "parts": [], "predictions": [], "metrics": [], "failures": [],
                           "candidates": [i for i, _ in models]}
    if raw is None:
        result.status = Status.FAILED
        result.values["validation"] = rec
        return result, {}
    glabs_raw = raw.get("glabs") or {}
    rows_all = [int(x) for x in _list(raw.get("rows"))]
    rpos = {r: i for i, r in enumerate(rows_all)}
    glabs = {k: [str(x) for x in _list(vv)] for k, vv in glabs_raw.items()}
    # glabs are indexed by the position in sx_all (all data rows); map through row ids
    glab_by_row = {k: {rows_all[i]: lab for i, lab in enumerate(vals)} for k, vals in glabs.items()}
    y_all = base[m0.outcome]
    classes = None
    kind = "gaussian"
    if m0.family == "ordinal":
        lev = ds.levels(m0.outcome)
        present = set(y_all.tolist())
        classes = [c for c in lev if c in present]
        kind = "ordinal"
    elif m0.family == "binomial":
        lev = ds.levels(m0.outcome)
        present = sorted(set(y_all.tolist()), key=lambda c: lev.index(c) if c in lev else 0)
        ev = m0.event if m0.event is not None else present[-1]
        y_num = (y_all == ev).astype(float)
        kind = "binary"
    elif m0.family in ("poisson", "nb2"):
        kind = "count"
    if m0.family not in ("ordinal", "binomial"):
        y_num = y_all.astype(float)
    for p, praw in zip(parts, _list(raw.get("parts"))):
        imps = _list(praw.get("imps"))
        prec = {"split": p["split"], "part": p["part"], "n_train": len(p["train"]), "n_test": len(p["test"]),
                "imputations": [], "selected": None, "status": "scored"}
        preds_m, kinds, etas = [], None, []
        for ii, imp in enumerate(imps, 1):
            if imp.get("error"):
                prec.update(status="failed", reason=f"imputation / preprocessing {ii}: {imp['error']}")
                break
            fits = imp.get("fits") or {}
            irec = {"imputation": ii, "pre": imp.get("pre"), "mi": imp.get("mi"), "fits": {}}
            for idx, _m in models:
                fr = fits.get(f"c{idx}") or {}
                if fr.get("values"):
                    vv = fr["values"]
                    irec["fits"][idx] = {"beta": vv["hex"]["beta"], "logLik": vv["hex"]["logLik"],
                                         "G": vv["hex"].get("G"), "sigma2": vv["hex"].get("sigma2"),
                                         "theta": vv["hex"].get("theta"), "alpha": vv["hex"].get("alpha"),
                                         "ranef": vv["hex"].get("ranef"), "AIC": (fr.get("ic") or {}).get("AIC"),
                                         "BIC": (fr.get("ic") or {}).get("BIC"),
                                         "rows": sorted(int(x) for x in _list(vv.get("rows"))),
                                         "checks": _list(fr.get("checks"))}
                else:
                    irec["fits"][idx] = {"error": fr.get("error"), "refusal": fr.get("refusal")}
            prec["imputations"].append(irec)
            # selection inside the training part (pipeline) or the fixed candidate
            ok = [(idx, irec["fits"][idx]) for idx, _m in models if "beta" in irec["fits"][idx]]
            if v.pipeline == "pipeline":
                crit = [(float(f_[rule]) if isinstance(f_.get(rule), (int, float)) else math.inf, idx)
                        for idx, f_ in ok]
                crit = [c for c in crit if math.isfinite(c[0])]
                if not crit:
                    prec.update(status="failed", reason="no candidate was fitted in the training part")
                    break
                sel = min(crit)[1]
            else:
                sel = models[0][0]
                if not ok:
                    fr = irec["fits"][sel]
                    prec.update(status="failed", reason=f"fit failed in the training part: {fr.get('error')}"
                                + (f" [{(fr.get('refusal') or {}).get('id')}]" if fr.get("refusal") else ""))
                    break
            if prec["selected"] is not None and prec["selected"] != sel:
                prec["selected_per_imputation"] = True
            prec["selected"] = sel
            m_sel = dict(models)[sel]
            test_rows = [int(x) for x in _list(imp.get("test_rows"))]
            if test_rows != p["test"]:
                prec.update(status="failed", reason="returned test rows differ from the partition")
                break
            try:
                pr, kinds, eta0 = predict_part(ds, m_sel, fits[f"c{sel}"], imp.get("test") or {}, test_rows,
                                         {k: [vals[r] for r in rows_all] for k, vals in glab_by_row.items()},
                                         _row_index(rows_all), base_for(ds, used, rows_all), sel, classes)
            except PartFailure as e:
                prec.update(status="failed", reason=str(e))
                break
            preds_m.append(pr)
            etas.append(eta0)
        if prec["status"] == "scored" and preds_m:
            P = np.mean(np.stack(preds_m), axis=0)
            E0 = np.mean(np.stack(etas), axis=0)
            tr_pos = [row_pos_all[r] for r in p["train"]]
            te_pos = [row_pos_all[r] for r in p["test"]]
            units = (u.set_index("row_id").loc[p["test"], "unit"].tolist() if "unit" in u
                     else u.set_index("row_id").loc[p["test"], "a"].tolist())
            if kind == "ordinal":
                yc = np.array([classes.index(x) + 1 for x in y_all.iloc[te_pos]])
                met = _cat_metrics(yc, P, True)
                for j, r in enumerate(p["test"]):
                    rec["predictions"].append({"split": p["split"], "part": p["part"], "row_id": r, "unit": units[j],
                                               "observed": int(yc[j]), "probabilities": [float(x) for x in P[j]],
                                               "eta_fixed": float(E0[j]), "prediction": kinds[j]})
            else:
                yv = y_num.iloc[te_pos].to_numpy(float)
                b = np.full(len(yv), float(y_num.iloc[tr_pos].mean()))
                met = _metrics(yv, P, b, kind == "binary", "count" if kind == "count" else None)
                prec["train_mean"] = float(y_num.iloc[tr_pos].mean())
                for j, r in enumerate(p["test"]):
                    rec["predictions"].append({"split": p["split"], "part": p["part"], "row_id": r, "unit": units[j],
                                               "observed": float(yv[j]), "predicted": float(P[j]),
                                               "eta_fixed": float(E0[j]), "prediction": kinds[j]})
            rec["metrics"].append({"split": p["split"], "part": p["part"], "weighting": "part (its test rows)",
                                   "n": len(p["test"]), **met})
        else:
            rec["failures"].append({"split": p["split"], "part": p["part"], "reason": prec.get("reason")})
        rec["parts"].append(prec)
    rec["metrics"] += pooled_metrics(rec, kind, classes)
    rec["counts"] = {"planned": len(parts), "scored": sum(p["status"] == "scored" for p in rec["parts"]),
                     "failed": sum(p["status"] == "failed" for p in rec["parts"])}
    rec["metric_kind"] = kind
    rec["limitations"] = _limitations(v)
    result.values["validation"] = rec
    result.n_used = len(u)
    result.tables = val_tables(rec)
    result.missing_data = ("Analysed rows: complete cases on every model variable" + (
        "; declared imputation targets are imputed inside each training part (training-only model)" if v.mi else ""))
    if rec["counts"]["failed"]:
        result.status = Status.WARNING
        result.messages.append(f"{rec['counts']['failed']} of {rec['counts']['planned']} parts failed (listed; "
                               "never imputed or replaced).")
    return result, {}


def _row_index(rows_all: list[int]) -> dict[int, int]:
    return {r: i for i, r in enumerate(rows_all)}


def base_for(ds: Any, used: list[str], rows_all: list[int]) -> pd.DataFrame:
    """The frame of every data row (position = row id order of R's sx_all) used for the test-row design."""
    f = ds.analysis_frame(used, filtered=False)
    f = f.reindex([r - 1 for r in rows_all])
    for c in f.columns:                     # rows outside the analysis keep a neutral value; never test rows
        if f[c].isna().any() and not ds.var(c).is_categorical:
            f[c] = f[c].fillna(float(np.nanmean(f[c].to_numpy(float))) if f[c].notna().any() else 0.0)
        elif f[c].isna().any():
            f[c] = f[c].fillna(f[c].dropna().iloc[0])
    return f


def pooled_metrics(rec: dict[str, Any], kind: str, classes: list[Any] | None) -> list[dict[str, Any]]:
    from .validate import _cat_metrics, _metrics

    out = []
    P = pd.DataFrame(rec["predictions"])
    if P.empty:
        return out
    tm = {(p["split"], p["part"]): p.get("train_mean") for p in rec["parts"]}
    for sp, g in P.groupby("split", sort=True):
        if kind == "ordinal":
            met = _cat_metrics(g["observed"].to_numpy(int), np.array(g["probabilities"].tolist()), True)
        else:
            b = np.array([tm[(s, k)] for s, k in zip(g["split"], g["part"])], float)
            met = _metrics(g["observed"].to_numpy(float), g["predicted"].to_numpy(float), b, kind == "binary",
                           "count" if kind == "count" else None)
        fm = [m for m in rec["metrics"] if m["split"] == sp]
        out.append({"split": sp, "part": 0, "weighting": "observation-weighted (pooled test rows)", "n": len(g), **met,
                    "parts_scored": len(fm)})
    return out


def _limitations(v: ValidationSpec) -> list[str]:
    out = ["Held-out metrics estimate predictive performance for the declared target only (" + TARGETS[v.target] +
           "); they are not inferential tests and say nothing causal."]
    if v.pipeline == "fixed":
        out.append("Fixed candidate chosen on ALL data: the held-out metrics are conditional on that choice "
                   "(post-selection assessment), optimistic for the search as a whole.")
    out.append("Parts are not independent (they share training rows): the spread of part metrics is descriptive, not "
               "a standard error.")
    if v.mi:
        out.append("Training-only imputation: predictions are averaged over the imputations on the response scale; "
                   "MAR is assumed and cannot be verified from the data.")
    return out


def val_tables(rec: dict[str, Any]) -> list[Any]:
    from ..core.schema import Table

    out = [Table("Partition coverage", ["split", "part", "n_train", "n_test", "units_train", "units_test", "excluded"],
                 [[c["split"], c["part"], c["n_train"], c["n_test"], c["units_train"], c["units_test"],
                   "; ".join(f"{k}: {n}" for k, n in c["excluded"].items())] for c in rec["coverage"]],
                 notes=f"Partition digest {rec['partition_digest']}; seed {rec['spec']['seed']} (PCG64 [seed, repeat])."
                       " Leakage checks passed (no held-out unit / level / later time in training).")]
    if rec["metrics"]:
        keys = [k for k in rec["metrics"][0] if k not in ("split", "part", "weighting", "n")]
        out.append(Table("Held-out metrics", ["split", "part", "weighting", "n", *keys],
                         [[m["split"], m["part"], m["weighting"], m["n"], *[m.get(k) for k in keys]]
                          for m in rec["metrics"]],
                         notes="Part 0 = observation-weighted pool of the split. R2_out_of_sample against the training "
                               "mean of each part."))
    out.append(Table("Parts", ["split", "part", "status", "selected", "reason"],
                     [[p["split"], p["part"], p["status"], p.get("selected"), p.get("reason", "")]
                      for p in rec["parts"]]))
    out.append(Table("Limitations", ["limitation"], [[x] for x in rec["limitations"]]))
    return out


def result_routes(kind: str, inputs: dict[str, Any]) -> list[str]:
    """Teaching routes of a stored search / validation result (teaching_library.render.routes_for_result), most specific
    first, from the result's own recorded spec."""
    if kind == A.KIND_SEARCH:
        roster = (inputs.get("spec") or {}).get("roster")
        return ([f"amd:structured_search.{roster}"] if roster in A.ROSTERS else []) + ["amd:structured_search"]
    spec = inputs.get("spec") or {}
    out = []
    if spec.get("preprocess") or spec.get("mi"):
        out.append("amd:validation.train_only")
    if spec.get("pipeline") == "pipeline":
        out.append("amd:validation.pipeline")
    if spec.get("target") in TARGETS:
        out.append(f"amd:validation.{spec['target']}")
    return out
