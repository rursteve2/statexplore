"""v1.6.0 workstream B: reliability and item analysis routes R01-R08 (binding: docs/v1.6.0/binding/CONTRACTS.md section 2).

Pinned conventions (decided before implementation; WS_REL_NOTES.md repeats them per requirement id):
  - sample: listwise complete cases on every item (and the cluster variable when one is declared), after the view's
    filters; excluded n reported. Pairwise deletion is refused (r01.alpha.pairwise).
  - item scores: numeric items as stored; categorical items enter with their numeric category codes mapped explicitly
    from the labels (never factor indexes); nominal / text-coded items are refused. Ordinal routes (R06) use the
    declared category order.
  - R01 raw alpha k/(k-1)[1 - sum s_j^2 / s_X^2] (sample covariance); standardized alpha k rbar / (1 + (k-1) rbar) from
    the mean off-diagonal Pearson r. Negative alpha is reported as computed (never clipped). A constant item leaves
    standardized alpha undefined (typed refusal of that coefficient; raw alpha kept with a warning). Constant total ->
    r01.alpha.zero_total_variance.
  - R04 item-rest r = Pearson(x_j, X - x_j) and alpha / omega if deleted on the SAME listwise sample; coefficients on a
    different (larger) sample appear only in a separate "changed sample" table flagged r04.if_deleted.changed_sample.
  - R02 one-factor ML: stats::factanal(covmat = item correlation matrix, factors = 1, rotation = "none") from 10
    deterministic starts (1 - SMC, then 9 log-normal perturbations sd 0.3, Mersenne-Twister seed 1606), selected by the
    objective only; every attempt retained. Loadings rescaled to the covariance metric by the item SD. omega_t =
    (sum lambda)^2 / 1'S1 (observed denominator, primary) and (sum lambda)^2 / ((sum lambda)^2 + sum psi) (model-implied,
    always shown); standardized versions on the correlation metric; weighted (w'lambda)^2 / w'Sw. Heywood = an estimated
    uniqueness within 1e-4 of factanal's lower bound 0.005 -> r02.omega.heywood (no clipping). k < 3 refused.
  - R03 omega hierarchical (OWN-160-07, exploratory only): Schmid-Leiman from psych::omega(fm = "ml", rotate = "oblimin",
    flip = FALSE, option = "equal") with >= 3 group factors, or exploratory bifactor GPArotation::bifactorT on the
    unrotated ML extraction (psych::fa(fm = "ml", rotate = "none"), groups + 1 factors) from 10 deterministic starts
    selected by the rotation criterion. Analysed matrix: the item correlation matrix (standardized items).
    omega_h = (sum g)^2 / 1'R1, ECV = sum g^2 / sum(all squared loadings), omega_hs per group. Confirmatory bifactor
    refused (r03.omega_h.cfa_bifactor); two groups refused; unrotated EFA refused; inadmissible solutions refused.
  - R05 split-half: declared split (odd/even, first/last, one seeded random split, or user-defined positions); r_SB =
    2r/(1+r) only for equal-length halves; Flanagan-Rulon 2[1 - (s1^2+s2^2)/s_X^2] for any split; composition listed.
  - R06 latent-response reliability on psych::polychoric / tetrachoric(correct = 0, smooth = FALSE); empty bivariate
    cells and unobserved categories refused; non-PD refused; ordinal alpha (Zumbo) and latent omega (one-factor MINRES)
    labelled latent; observed-score Green & Yang (2009) omega from the MINRES loadings and thresholds.
  - R07 KR-20 = raw alpha on explicit 0/1 items (n - 1 variances); KR-21 with population moments, labelled
    restrictive and warned when item difficulties differ by more than the configurable descriptive threshold.
  - R08 intervals: respondent (or declared-cluster) bootstrap, B = 2000, seed recorded, index matrix generated from one
    L'Ecuyer-CMRG stream and stored by SHA-256 (the replicate values are stored); BCa (jackknife acceleration) or
    percentile (type 7). Invalid replicates are counted, never redrawn, excluded; > 5 % invalid withholds the interval
    (r08.ci.unstable_bootstrap). Feldt (1965) F interval for raw alpha / KR-20 on request. Wald refused.
"""
from __future__ import annotations

import re
from typing import Any

from ..core.variables import Measure, Storage
from ..rbridge.codegen import r_num, r_str, r_vec
from .framework import CONF, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot
from .reliability_r import REL_R
from .route_refusals import RouteRefusal

# ------------------------------------------------------------------------------------------------ typed refusals

from statexplore.extensions.ws_reliability import rel_flags as REL_FLAGS  # noqa: E402,F401  (ids: ws module)
from statexplore.extensions.ws_reliability import REFUSALS as REL_REFUSALS  # noqa: E402,F401


# -------------------------------------------------------------------------------------------------- shared parts

def parse_positions(text: str, k: int, label: str) -> list[int]:
    """1-based item positions from "1, 3, 5-7"; duplicates and out-of-range positions are input errors."""
    out: list[int] = []
    for part in [p.strip() for p in (text or "").replace(";", ",").split(",") if p.strip()]:
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)|(\d+)", part)
        if not m:
            raise AnalysisInputError(f"{label}: {part!r} is not an item position (use e.g. 1, 3, 5-7).")
        lo, hi = (int(m.group(1)), int(m.group(2))) if m.group(3) is None else (int(m.group(3)), int(m.group(3)))
        if lo > hi:
            raise AnalysisInputError(f"{label}: {part!r} is a descending range.")
        out.extend(range(lo, hi + 1))
    if len(set(out)) != len(out):
        raise AnalysisInputError(f"{label}: an item position is listed twice.")
    bad = [p for p in out if not 1 <= p <= k]
    if bad:
        raise AnalysisInputError(f"{label}: positions {bad} are outside 1..{k}.")
    return out


def parse_weights(text: str, k: int) -> list[float] | None:
    if not (text or "").strip():
        return None
    try:
        w = [float(x) for x in text.replace(";", ",").split(",") if x.strip()]
    except ValueError:
        raise AnalysisInputError("Item weights: enter one number per item, separated by commas.") from None
    if len(w) != k:
        raise AnalysisInputError(f"Item weights: {len(w)} weights for {k} items.")
    if any(x != x or abs(x) == float("inf") for x in w) or all(x == 0 for x in w):
        raise AnalysisInputError("Item weights must be finite and not all zero.")
    return w


def _score_items(ds, names: list[str], route: str) -> None:
    """Items must carry numeric scores (A5-D02 convention of the inherited alpha)."""
    for name in names:
        v = ds.var(name)
        if not v.is_categorical:
            continue
        if v.measure is Measure.NOMINAL and len(ds.levels(name)) > 2:
            raise AnalysisInputError(f"{v.display_name} is nominal: {route} needs item scores. Declare it ordinal "
                                     "(if its codes are ordered scores) or leave it out.")
        if v.storage is not Storage.NUMERIC:
            raise AnalysisInputError(f"{v.display_name} has text categories: {route} needs numeric item scores "
                                     "(recode it to numbers first).")


def _recode_lines(ctx: Ctx, slot: str = "items", frames: tuple[str, ...] = ("sx_d", "dat")) -> list[str]:
    """Explicit label -> numeric score mapping of categorical items, in every listed frame."""
    from .eda import category_codes

    out = []
    for name in ctx.vars.get(slot, []):
        if ctx.ds.var(name).is_categorical:
            a = ctx.a(name)
            codes, labels = category_codes(ctx.ds, name)
            for f in frames:
                out.append(f"{f}${a} <- {r_vec([float(c) for c in codes])}[match(as.character({f}${a}), "
                           f"{r_vec(labels)})]")
    return out


def _declared_range(ctx: Ctx, name: str) -> tuple[float | None, float | None]:
    v = ctx.ds.var(name)
    if v.is_categorical and v.storage is Storage.NUMERIC:
        codes = [float(c) for c in ctx.ds.levels(name)]
        return min(codes), max(codes)
    return None, None


def _prologue(ctx: Ctx, items_slot: str = "items", extra_slots: tuple[str, ...] = ()) -> list[str]:
    items = ctx.aliases(items_slot)
    used = items + [a for s in extra_slots for a in ctx.aliases(s)]
    lines = [REL_R,
             f"sx_items <- {r_vec(items)}",
             f"sx_used <- {r_vec(used)}",
             "sx_d <- sx_complete(dat, sx_used)",
             *_recode_lines(ctx, items_slot),
             "if (nrow(sx_d) < 3) stop(\"Fewer than 3 complete cases for these items.\")",
             "sx_X <- as.matrix(sx_d[, sx_items, drop = FALSE]); storage.mode(sx_X) <- \"double\"",
             "colnames(sx_X) <- sx_items; sx_n <- nrow(sx_X); sx_k <- ncol(sx_X)",
             "sx_lab <- unname(sx_names[sx_items])",
             "sx_checks <- character(0)"]
    return lines


def _epilogue(main: str = "sx_main") -> list[str]:
    return [f"sx_result <- tryCatch({main}(), sx_rel_refusal = function(e) list(tables = list(),",
            "  refusal = sx_rel_refusal, n_used = nrow(sx_d), n_excluded = nrow(dat) - nrow(sx_d)))"]


CI_CHOICES = [("bca", "Bootstrap BCa (respondents resampled)"), ("percentile", "Bootstrap percentile"),
              ("none", "No interval"), ("wald", "Wald (not verified: refused)")]
BOOT = Option("boot", "Bootstrap replicates B", "int", 2000, min=200, max=20000)
SEED = Option("seed", "Bootstrap seed", "int", 1, min=1, max=2**31 - 1)
SAMPLE = Option("sample_rule", "Missing items", "choice", "listwise",
                [("listwise", "Listwise complete cases on all items"),
                 ("pairwise", "Pairwise deletion (not supported: refused)")])
ITEMS = Slot("items", "Items", "any", 1, 60)
CLUSTER = Slot("cluster", "Cluster (optional: bootstrap resamples clusters)", "any", 0, 1)


def _ci_check(opts: dict, *, feldt_ok: bool, cluster: bool) -> None:
    ci = opts.get("ci")
    if ci == "wald":
        raise RouteRefusal("r08.ci.unverified_method", "A Wald interval was requested.")
    if ci == "feldt" and not feldt_ok:
        raise RouteRefusal("r08.ci.unverified_method", "The Feldt interval is defined for raw alpha / KR-20 only.")
    if ci == "feldt" and cluster:
        raise RouteRefusal("r08.ci.unverified_method",
                           "The Feldt interval assumes independent respondents; a cluster variable is declared.")


def _common_check(route: str, min_items: int = 2):
    def check(ds, vars_: dict, opts: dict) -> None:
        items = vars_.get("items", [])
        if opts.get("sample_rule") == "pairwise":
            raise RouteRefusal("r01.alpha.pairwise")
        if len(items) < min_items:
            if min_items >= 3:
                raise RouteRefusal("r02.omega.underidentified", f"{len(items)} item(s) selected.")
            raise RouteRefusal("r01.alpha.too_few_items", f"{len(items)} item(s) selected.")
        _score_items(ds, items, route)
    return check


def _boot_values(var: str = "sx_bt") -> str:
    return (f"list(B = {var}$B, seed = {var}$seed, rng = {var}$rng, unit = {var}$unit, n_units = {var}$n_units, "
            f"index_sha256 = {var}$index_sha256, replicates = lapply(seq_len(nrow({var}$reps)), function(j) "
            f"I({var}$reps[j, ])), statistics = I(names({var}$estimate)), index = {var}$index)")


def _ci_rows_r() -> str:
    """R: one interval row per statistic of a sx_rel_boot result (or the requested analytic interval)."""
    return r"""sx_ci_cols <- function(bt, stat, conf, method) {
  if (is.null(bt)) return(list(ci_low = NA_real_, ci_high = NA_real_, ci_method = method, ci_status = "not requested",
                               ci_refusal_id = "", replicates_valid = NA_real_, replicates_invalid = NA_real_))
  iv <- bt$intervals[[stat]]
  list(ci_low = iv$ci_low, ci_high = iv$ci_high, ci_method = method,
       ci_status = if (iv$status == "ok") "ok" else paste0("withheld: ", iv$reason), ci_refusal_id = iv$refusal_id,
       replicates_valid = iv$valid, replicates_invalid = iv$invalid)
}
"""


def _ci_label(ctx: Ctx) -> str:
    ci = ctx.opts.get("ci", "none")
    unit = "cluster" if ctx.vars.get("cluster") else "respondent"
    return {"bca": f"bootstrap BCa ({unit} resampling, B = {int(ctx.opts.get('boot', 0))}, seed "
                   f"{int(ctx.opts.get('seed', 0))})",
            "percentile": f"bootstrap percentile ({unit} resampling, B = {int(ctx.opts.get('boot', 0))}, seed "
                          f"{int(ctx.opts.get('seed', 0))})",
            "feldt": "Feldt (1965) F interval (assumes essentially tau-equivalent items, normal errors)",
            "none": "none"}[ci]


def _boot_call(ctx: Ctx, stat: str) -> str:
    ci = ctx.opts.get("ci", "none")
    if ci not in ("bca", "percentile"):
        return "sx_bt <- NULL"
    cl = f"sx_d${ctx.one('cluster')}" if ctx.vars.get("cluster") else "NULL"
    keep = "TRUE" if ctx.opts.get("keep_index") else "FALSE"
    return (f"sx_bt <- sx_rel_boot(sx_X, {stat}, B = {int(ctx.opts['boot'])}L, seed = {int(ctx.opts['seed'])}L, "
            f"conf = {r_num(ctx.opts['conf'])}, type = {r_str(ci)}, cluster = {cl}, keep_index = {keep})")


# ------------------------------------------------------------------------------------------- R01 / R04 alpha

def _alpha(ctx: Ctx) -> str:
    items = ctx.vars["items"]
    lo_hi = [_declared_range(ctx, n) for n in items]
    feldt = ctx.opts.get("ci") == "feldt"
    L = _prologue(ctx, extra_slots=("cluster",)) + [
        f"sx_floor <- c({', '.join(r_num(x[0]) for x in lo_hi)}); sx_ceil <- c({', '.join(r_num(x[1]) for x in lo_hi)})",
        f"sx_conf <- {r_num(ctx.opts['conf'])}",
        _ci_rows_r(),
        "sx_rel_cor0 <- function(X) { R <- matrix(NA_real_, ncol(X), ncol(X)); ok <- !apply(X, 2, sx_rel_const)",
        "  if (sum(ok) >= 2) R[ok, ok] <- stats::cor(X[, ok, drop = FALSE]); diag(R)[ok] <- 1; R }",
        "sx_main <- function() {",
        "  tot <- rowSums(sx_X)",
        "  if (sx_rel_const(tot)) sx_rel_refuse(\"r01.alpha.zero_total_variance\", paste0(\"Every analysed respondent \","
        "    \"has total score \", format(tot[1]), \" (n = \", sx_n, \").\"))",
        "  a_raw <- sx_rel_alpha(sx_X); a_std <- sx_rel_alpha_std(sx_X)",
        "  const <- apply(sx_X, 2, sx_rel_const)",
        "  if (any(const)) sx_checks <<- c(sx_checks, paste0(\"Standardized alpha is not defined: constant item(s) \",",
        "    paste(sx_lab[const], collapse = \", \"), \" [r01.alpha.std.constant_item]. Raw alpha is reported.\"))",
        "  if (a_raw < 0) sx_checks <<- c(sx_checks, paste0(\"Raw alpha is negative (\", format(signif(a_raw, 4)), \"): \",",
        "    \"the average inter-item covariance is negative. It is reported as computed, not set to 0; check reverse-\",",
        "    \"worded items (declared scoring) and whether the items measure one attribute.\"))",
        _boot_call(ctx, "function(X) c(raw_alpha = sx_rel_alpha(X), std_alpha = sx_rel_alpha_std(X))"),
        f"  ci_m <- {r_str(_ci_label(ctx))}",
        "  ci_raw <- sx_ci_cols(sx_bt, \"raw_alpha\", sx_conf, ci_m); ci_std <- sx_ci_cols(sx_bt, \"std_alpha\", sx_conf, ci_m)",
    ]
    if feldt:
        L += [
            "  df1 <- sx_n - 1; df2 <- (sx_n - 1) * (sx_k - 1); a2 <- (1 - sx_conf) / 2",
            "  ci_raw$ci_low <- 1 - (1 - a_raw) * stats::qf(1 - a2, df1, df2)",
            "  ci_raw$ci_high <- 1 - (1 - a_raw) * stats::qf(a2, df1, df2); ci_raw$ci_status <- \"ok\"",
            "  ci_std$ci_status <- \"not available: the Feldt interval is for raw alpha\"",
            "  ci_std$ci_method <- \"none\"",
        ]
    L += [
        "  coef <- data.frame(coefficient = c(\"Raw alpha\", \"Standardized alpha\"), estimate = c(a_raw, a_std),",
        "    ci_low = c(ci_raw$ci_low, ci_std$ci_low), ci_high = c(ci_raw$ci_high, ci_std$ci_high), conf = sx_conf,",
        "    ci_method = c(ci_raw$ci_method, ci_std$ci_method), ci_status = c(ci_raw$ci_status, ci_std$ci_status),",
        "    ci_refusal_id = c(ci_raw$ci_refusal_id, ci_std$ci_refusal_id),",
        "    replicates_valid = c(ci_raw$replicates_valid, ci_std$replicates_valid),",
        "    replicates_invalid = c(ci_raw$replicates_invalid, ci_std$replicates_invalid),",
        "    n = sx_n, k = sx_k, refusal_id = c(\"\", if (any(const)) \"r01.alpha.std.constant_item\" else \"\"),",
        "    stringsAsFactors = FALSE)",
        "  S <- stats::cov(sx_X); R0 <- sx_rel_cor0(sx_X)",
        "  rbar <- if (any(const)) NA_real_ else mean(R0[upper.tri(R0)])",
        "  ir <- vapply(seq_len(sx_k), function(j) { rest <- tot - sx_X[, j]",
        "    if (sx_rel_const(sx_X[, j]) || sx_rel_const(rest)) NA_real_ else stats::cor(sx_X[, j], rest) }, numeric(1))",
        "  ad <- vapply(seq_len(sx_k), function(j) if (sx_k > 2) sx_rel_alpha(sx_X[, -j, drop = FALSE]) else NA_real_, numeric(1))",
        "  ad_id <- vapply(seq_len(sx_k), function(j) if (sx_k <= 2) \"r01.alpha.too_few_items\" else",
        "    if (is.na(ad[j])) \"r01.alpha.zero_total_variance\" else \"\", character(1))",
        "  fl <- ifelse(is.na(sx_floor), apply(sx_X, 2, min), sx_floor); ce <- ifelse(is.na(sx_ceil), apply(sx_X, 2, max), sx_ceil)",
        "  items <- data.frame(item = sx_lab, n = sx_n, mean = colMeans(sx_X), sd = apply(sx_X, 2, stats::sd),",
        "    min = apply(sx_X, 2, min), max = apply(sx_X, 2, max),",
        "    range_source = ifelse(is.na(sx_floor), \"observed\", \"declared categories\"),",
        "    floor_value = fl, floor_n = colSums(sweep(sx_X, 2, fl, `==`)), ceiling_value = ce,",
        "    ceiling_n = colSums(sweep(sx_X, 2, ce, `==`)), item_rest_r = ir,",
        "    item_rest_refusal_id = ifelse(is.na(ir), \"r04.item_rest.zero_variance\", \"\"),",
        "    alpha_if_deleted = ad, if_deleted_refusal_id = ad_id, stringsAsFactors = FALSE)",
        "  cm <- as.data.frame(R0); names(cm) <- sx_lab",
        "  tabs <- list(",
        "    sx_table(\"Reliability coefficients\", coef, notes = paste0(\"Raw alpha = k/(k-1)[1 - sum of item variances / \",",
        "      \"total-score variance]; standardized alpha = k rbar / (1 + (k-1) rbar), rbar = mean inter-item Pearson r. \",",
        "      \"Listwise complete cases on all items (n = \", sx_n, \"). Alpha is a lower bound to reliability only under \",",
        "      \"essential tau-equivalence; it is not evidence of unidimensionality or validity, and there is no universal \",",
        "      \"cutoff.\")),",
        "    sx_table(\"Item statistics\", items, notes = paste0(\"Same listwise sample for every column (n = \", sx_n, \"). \",",
        "      \"Item-rest r = Pearson(item, total minus the item). Alpha if deleted = raw alpha of the remaining items on the \",",
        "      \"same respondents. Floor / ceiling = respondents at the lowest / highest declared category (observed \",",
        "      \"minimum / maximum for continuous items), out of n.\")),",
        "    sx_table(\"Inter-item correlations\", cm, row_names = sx_lab, notes = paste0(\"Pearson r, same sample. \",",
        "      \"Mean off-diagonal r = \", if (is.na(rbar)) \"undefined (constant item)\" else format(signif(rbar, 6)), \".\")))",
        # R04 changed-N deletion table (separate, flagged)
        "  cn <- lapply(seq_len(sx_k), function(j) { if (sx_k <= 2) return(NULL)",
        "    rest <- sx_items[-j]; dd <- dat[stats::complete.cases(dat[, rest, drop = FALSE]), rest, drop = FALSE]",
        "    if (nrow(dd) == sx_n) return(NULL)",
        "    Xj <- as.matrix(dd); storage.mode(Xj) <- \"double\"",
        "    data.frame(item_deleted = sx_lab[j], n = nrow(Xj), n_same_sample = sx_n, alpha_changed_sample = sx_rel_alpha(Xj),",
        "      flag = \"r04.if_deleted.changed_sample\", stringsAsFactors = FALSE) })",
        "  cn <- do.call(rbind, cn)",
        "  if (!is.null(cn)) tabs[[length(tabs) + 1]] <- sx_table(\"If deleted: changed sample (different N)\", cn,",
        "    notes = paste0(\"NOT comparable with the same-sample table [r04.if_deleted.changed_sample]: each row uses the \",",
        "      \"respondents complete on the remaining items, a different sample from the n = \", sx_n, \" above.\"))",
        "  vals <- list(reliability = list(route = \"R01\", raw_alpha = a_raw, std_alpha = a_std, n = sx_n, k = sx_k,",
        f"    ci = {r_str(ctx.opts.get('ci', 'none'))}, conf = sx_conf,",
        "    bootstrap = if (is.null(sx_bt)) NULL else " + _boot_values() + "))",
        "  list(tables = tabs, values = vals, checks = sx_checks, n_used = sx_n, n_excluded = nrow(dat) - sx_n)",
        "}",
    ] + _epilogue()
    return "\n".join(L) + "\n"


def _alpha_check(ds, vars_: dict, opts: dict) -> None:
    _common_check("Cronbach's alpha")(ds, vars_, opts)
    _ci_check(opts, feldt_ok=True, cluster=bool(vars_.get("cluster")))


# ---------------------------------------------------------------------------------------------- R02 omega

def _omega_check(ds, vars_: dict, opts: dict) -> None:
    items = vars_.get("items", [])
    if (opts.get("correlated_errors") or "").strip():
        raise RouteRefusal("r02.omega.correlated_errors", f"Requested: {opts['correlated_errors'].strip()!r}.")
    _common_check("omega", 3)(ds, vars_, opts)
    _ci_check(opts, feldt_ok=False, cluster=bool(vars_.get("cluster")))
    cat = [ds.var(n).display_name for n in items if ds.var(n).is_categorical]
    if cat and not opts.get("ordinal_as_interval"):
        raise RouteRefusal("r02.omega.ordinal_unconfirmed", f"Categorical items: {', '.join(cat)}.")
    parse_weights(opts.get("weights", ""), len(items))


def _omega(ctx: Ctx) -> str:
    w = parse_weights(ctx.opts.get("weights", ""), len(ctx.vars["items"]))
    L = _prologue(ctx, extra_slots=("cluster",)) + [
        f"sx_conf <- {r_num(ctx.opts['conf'])}",
        f"sx_w <- {r_vec(w) if w else 'NULL'}",
        *([f"sx_rel_fa_control <- list(opt = list(maxit = {int(ctx.opts['fa_opt_maxit'])}L))  # internal test option"]
          if ctx.opts.get("fa_opt_maxit") else []),
        _ci_rows_r(),
        "sx_main <- function() {",
        "  const <- apply(sx_X, 2, sx_rel_const)",
        "  if (any(const)) sx_rel_refuse(\"r02.omega.underidentified\", paste0(\"Constant item(s): \",",
        "    paste(sx_lab[const], collapse = \", \"), \".\"))",
        "  if (sx_rel_const(rowSums(sx_X))) sx_rel_refuse(\"r01.alpha.zero_total_variance\")",
        "  R <- stats::cor(sx_X); S <- stats::cov(sx_X); s <- sqrt(diag(S))",
        "  if (!isTRUE(tryCatch({ solve(R); TRUE }, error = function(e) FALSE)))",
        "    sx_rel_refuse(\"r02.omega.underidentified\", \"The item correlation matrix is singular.\")",
        "  st <- sx_rel_starts(R); m <- sx_rel_fa1(R, sx_n, st)",
        "  att <- data.frame(start = seq_len(nrow(st)), objective = vapply(m$attempts, function(a) a$objective, numeric(1)),",
        "    converged = vapply(m$attempts, function(a) a$converged, logical(1)),",
        "    min_uniqueness = vapply(m$attempts, function(a) if (is.null(a$fit)) NA_real_ else min(a$fit$uniquenesses), numeric(1)),",
        "    selected = seq_len(nrow(st)) %in% m$best, error = vapply(m$attempts, function(a) a$error, character(1)),",
        "    stringsAsFactors = FALSE)",
        "  if (is.na(m$best)) sx_rel_refuse(\"r02.omega.nonconvergence\")",
        "  fit <- m$attempts[[m$best]]$fit; sol <- sx_rel_fa1_solution(fit)",
        "  if (sol$heywood) sx_rel_refuse(\"r02.omega.heywood\", paste0(\"Uniqueness at the bound for: \",",
        "    paste(sx_lab[sol$psi < 0.005 + 1e-4], collapse = \", \"), \".\"))",
        "  lam <- sol$lambda; psi <- sol$psi; lam_c <- lam * s; psi_c <- psi * s^2",
        "  o_raw <- sx_rel_omega_stats(lam_c, psi_c, S); o_std <- sx_rel_omega_stats(lam, psi, R)",
        "  o_w <- if (is.null(sx_w)) NULL else sx_rel_omega_stats(lam_c, psi_c, S, sx_w)",
        "  if (any(lam < 0)) sx_checks <<- c(sx_checks, paste0(\"Negative loading(s) on the common factor: \",",
        "    paste(sx_lab[lam < 0], collapse = \", \"), \". The unit-weighted sum counts them against the total; declare \",",
        "    \"reverse-worded items in the scale's scoring explicitly if that is intended (never inferred here).\"))",
        "  if (sx_rel_const(rowSums(sx_X))) sx_rel_refuse(\"r01.alpha.zero_total_variance\")",
        _boot_call(ctx, "function(X) sx_rel_omega_of(X, starts_extra = rbind(sol$psi))"),
        f"  ci_m <- {r_str(_ci_label(ctx))}",
        "  ci_o <- sx_ci_cols(sx_bt, \"omega_obs\", sx_conf, ci_m); ci_m2 <- sx_ci_cols(sx_bt, \"omega_model\", sx_conf, ci_m)",
        "  nn <- function(cc) c(cc$ci_low, cc$ci_high)",
        "  coef <- data.frame(coefficient = c(\"Omega total (observed total variance 1'S1)\",",
        "      \"Omega total (model-implied variance)\", \"Omega total, standardized items (observed 1'R1)\",",
        "      \"Omega total, standardized items (model-implied)\"),",
        "    estimate = c(o_raw[\"omega_obs\"], o_raw[\"omega_model\"], o_std[\"omega_obs\"], o_std[\"omega_model\"]),",
        "    ci_low = c(ci_o$ci_low, ci_m2$ci_low, NA, NA), ci_high = c(ci_o$ci_high, ci_m2$ci_high, NA, NA), conf = sx_conf,",
        "    ci_method = c(ci_o$ci_method, ci_m2$ci_method, \"none\", \"none\"),",
        "    ci_status = c(ci_o$ci_status, ci_m2$ci_status, \"not requested\", \"not requested\"),",
        "    ci_refusal_id = c(ci_o$ci_refusal_id, ci_m2$ci_refusal_id, \"\", \"\"),",
        "    replicates_valid = c(ci_o$replicates_valid, ci_m2$replicates_valid, NA, NA),",
        "    replicates_invalid = c(ci_o$replicates_invalid, ci_m2$replicates_invalid, NA, NA),",
        "    n = sx_n, k = sx_k, stringsAsFactors = FALSE)",
        "  if (!is.null(o_w)) coef <- rbind(coef, data.frame(coefficient = c(\"Weighted omega (observed w'Sw)\",",
        "    \"Weighted omega (model-implied)\"), estimate = unname(o_w), ci_low = NA, ci_high = NA, conf = sx_conf,",
        "    ci_method = \"none\", ci_status = \"not requested\", ci_refusal_id = \"\", replicates_valid = NA,",
        "    replicates_invalid = NA, n = sx_n, k = sx_k, stringsAsFactors = FALSE))",
    ]
    if ctx.opts.get("if_deleted", True):
        L += [
            "  od <- lapply(seq_len(sx_k), function(j) if (sx_k - 1 < 3) c(omega_obs = NA_real_, omega_model = NA_real_)",
            "    else sx_rel_omega_of(sx_X[, -j, drop = FALSE], n_perturb = 9L))",
            "  od_obs <- vapply(od, function(o) unname(o[\"omega_obs\"]), numeric(1))",
            "  od_id <- vapply(od, function(o) if (is.null(attr(o, \"why\"))) \"r02.omega.underidentified\" else",
            "    attr(o, \"why\"), character(1))",
        ]
    else:
        L += ["  od_obs <- rep(NA_real_, sx_k); od_id <- rep(\"not requested\", sx_k)"]
    L += [
        "  load <- data.frame(item = sx_lab, loading_std = lam, uniqueness_std = psi, communality = 1 - psi,",
        "    loading_raw = lam_c, uniqueness_raw = psi_c, sd = s, omega_if_deleted = od_obs, if_deleted_refusal_id = od_id,",
        "    stringsAsFactors = FALSE)",
        "  Rhat <- tcrossprod(lam) + diag(psi); res <- R - Rhat; mres <- max(abs(res[upper.tri(res)]))",
        "  dof <- unname(fit$dof); chi <- if (dof > 0) unname(fit$STATISTIC) else NA_real_",
        "  pv <- if (dof > 0) stats::pchisq(chi, dof, lower.tail = FALSE) else NA_real_",
        "  rmsea <- if (dof > 0) sqrt(max((chi - dof) / (dof * (sx_n - 1)), 0)) else NA_real_",
        "  fitd <- data.frame(objective = unname(fit$criteria[\"objective\"]), chi_square = chi, df = dof, p = pv,",
        "    rmsea = rmsea, max_abs_residual_r = mres, n = sx_n, stringsAsFactors = FALSE)",
        "  tabs <- list(",
        "    sx_table(\"Omega coefficients\", coef, notes = paste0(\"One-factor (congeneric) ML model, stats::factanal on \",",
        "      \"the item correlation matrix (loadings rescaled by the item SD). Primary: omega_t = (sum lambda)^2 / 1'S1 with \",",
        "      \"the observed total-score variance; the model-implied version divides by (sum lambda)^2 + sum psi. Both are \",",
        "      \"shown; they agree when the one-factor model fits exactly. Omega is conditional on the one-factor model; a \",",
        "      \"high value does not show unidimensionality or validity, and there is no universal cutoff.\")),",
        "    sx_table(\"Factor loadings\", load, notes = paste0(\"Selected start: \", m$best, \" of \", nrow(st), \" (lowest \",",
        "      \"objective among converged fits). Omega if deleted: refit without the item on the same respondents.\")),",
        "    sx_table(\"Dimensionality diagnostics\", fitd, notes = paste0(\"Bartlett-corrected likelihood-ratio chi-square of \",",
        "      \"factanal; RMSEA = sqrt(max((chi2 - df) / (df (n - 1)), 0)); residual r = observed - model-implied \",",
        "      \"correlation. Diagnostics, not a pass/fail rule (3 items: df = 0, no test).\")),",
        "    sx_table(\"Optimizer starts\", att, notes = \"Every attempt is retained; the solution is chosen by objective only.\"))",
        "  vals <- list(reliability = list(route = \"R02\", omega_obs = unname(o_raw[\"omega_obs\"]),",
        "    omega_model = unname(o_raw[\"omega_model\"]), omega_std_obs = unname(o_std[\"omega_obs\"]),",
        "    omega_std_model = unname(o_std[\"omega_model\"]), weighted = if (is.null(o_w)) NULL else as.list(o_w),",
        "    lambda_std = I(lam), psi_std = I(psi), objective = unname(fit$criteria[\"objective\"]), n = sx_n, k = sx_k,",
        "    selected_start = m$best, conf = sx_conf,",
        "    bootstrap = if (is.null(sx_bt)) NULL else " + _boot_values() + "))",
        "  list(tables = tabs, values = vals, checks = sx_checks, n_used = sx_n, n_excluded = nrow(dat) - sx_n)",
        "}",
    ] + _epilogue()
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------- R03 omega hierarchical

def _omega_h_check(ds, vars_: dict, opts: dict) -> None:
    method = opts.get("method")
    if method == "cfa_bifactor":
        raise RouteRefusal("r03.omega_h.cfa_bifactor")
    if method == "unrotated":
        raise RouteRefusal("r03.omega_h.unidentified", "An unrotated single-level EFA was requested.")
    if int(opts.get("groups", 3)) == 2:
        raise RouteRefusal("r03.omega_h.two_group_factors")
    _common_check("omega hierarchical", 3)(ds, vars_, opts)
    items = vars_.get("items", [])
    cat = [ds.var(n).display_name for n in items if ds.var(n).is_categorical]
    if cat and not opts.get("ordinal_as_interval"):
        raise RouteRefusal("r02.omega.ordinal_unconfirmed", f"Categorical items: {', '.join(cat)}.")
    g = int(opts.get("groups", 3))
    if len(items) < 3 * g:
        raise AnalysisInputError(f"{g} group factors need at least {3 * g} items (3 per group factor); "
                                 f"{len(items)} selected.")


_OMEGA_H_R = r"""sx_rel_quiet <- function(expr) {   # messages and warnings are captured (never hidden): returned with the value
  msgs <- character(0); warns <- character(0)
  val <- withCallingHandlers(expr, message = function(m) { msgs <<- c(msgs, conditionMessage(m)); invokeRestart("muffleMessage") },
    warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") })
  list(value = val, messages = msgs, warnings = warns)
}
sx_rel_hier_stats <- function(g, grp, R, u2) {   # g: general loadings; grp: k x m group loadings; u2: uniquenesses
  Vt <- sum(R); assign <- apply(abs(grp), 1, which.max)
  ohs <- vapply(seq_len(ncol(grp)), function(f) { j <- which(assign == f)
    if (length(j) == 0) NA_real_ else sum(grp[j, f])^2 / sum(R[j, j, drop = FALSE]) }, numeric(1))
  list(omega_h = sum(g)^2 / Vt, omega_t = 1 - sum(u2) / Vt, ecv = sum(g^2) / (sum(g^2) + sum(grp^2)),
       omega_hs = ohs, assign = assign)
}
"""


def _omega_h(ctx: Ctx) -> str:
    g = int(ctx.opts["groups"])
    method = ctx.opts["method"]
    L = _prologue(ctx) + [_OMEGA_H_R, f"sx_g <- {g}L", "sx_main <- function() {",
                          "  const <- apply(sx_X, 2, sx_rel_const)",
                          "  if (any(const)) sx_rel_refuse(\"r03.omega_h.inadmissible\", paste0(\"Constant item(s): \",",
                          "    paste(sx_lab[const], collapse = \", \"), \".\"))",
                          "  R <- stats::cor(sx_X)"]
    if method == "schmid_leiman":
        L += [
            "  q <- sx_rel_quiet(tryCatch(psych::omega(R, nfactors = sx_g, fm = \"ml\", n.obs = sx_n, rotate = \"oblimin\",",
            "    flip = FALSE, plot = FALSE, option = \"equal\"), error = function(e) e))",
            "  if (inherits(q$value, \"error\")) sx_rel_refuse(\"r03.omega_h.inadmissible\", conditionMessage(q$value))",
            "  om <- q$value; sc <- om$schmid",
            "  if (any(grepl(\"Promax used instead\", q$messages))) sx_rel_refuse(\"r03.omega_h.inadmissible\",",
            "    \"The oblimin rotation failed and psych replaced it by Promax; that replacement is not accepted.\")",
            "  rot <- tryCatch(GPArotation::oblimin(sc$orthog), error = function(e) NULL)",
            "  if (is.null(rot) || !isTRUE(rot$convergence)) sx_rel_refuse(\"r03.omega_h.inadmissible\",",
            "    \"The oblimin rotation of the first-order solution did not converge.\")",
            "  sl <- sc$sl; gl <- as.numeric(sl[, \"g\"]); grp <- unname(as.matrix(sl[, 1 + seq_len(sx_g), drop = FALSE]))",
            "  if (sum(gl) < 0) gl <- -gl",
            "  h2 <- as.numeric(sl[, \"h2\"]); u2 <- as.numeric(sl[, \"u2\"]); gload <- as.numeric(sc$gloading)",
            "  bad <- c(if (any(u2 < 0.005 + 1e-4)) paste0(\"Heywood case (uniqueness at the bound): \",",
            "      paste(sx_lab[u2 < 0.005 + 1e-4], collapse = \", \")),",
            "    if (any(abs(gload) >= 1)) \"a second-order loading is >= 1 in absolute value\",",
            "    if (any(gl < 0)) paste0(\"negative general-factor loading(s): \", paste(sx_lab[gl < 0], collapse = \", \")))",
            "  if (length(bad)) sx_rel_refuse(\"r03.omega_h.inadmissible\", paste0(paste(bad, collapse = \"; \"), \".\"))",
            "  hs <- sx_rel_hier_stats(gl, grp, R, u2)",
            "  phi <- matrix(as.numeric(unclass(sc$phi)), sx_g); obl <- matrix(as.numeric(unclass(sc$oblique)), sx_k)",
            "  load <- data.frame(item = sx_lab, general = gl, grp, h2 = h2, u2 = u2, group = hs$assign, stringsAsFactors = FALSE)",
            "  names(load)[2 + seq_len(sx_g)] <- paste0(\"group_\", seq_len(sx_g))",
            "  first <- data.frame(item = sx_lab, obl, stringsAsFactors = FALSE); names(first)[-1] <- paste0(\"F\", seq_len(sx_g))",
            "  second <- data.frame(factor = paste0(\"F\", seq_len(sx_g)), second_order_loading = gload, phi,",
            "    stringsAsFactors = FALSE); names(second)[-(1:2)] <- paste0(\"phi_F\", seq_len(sx_g))",
            "  label <- \"Schmid-Leiman (exploratory: oblique ML EFA, oblimin, one second-order factor)\"",
            "  extra <- list(sx_table(\"First-order pattern loadings (oblimin)\", first),",
            "    sx_table(\"Second-order loadings and factor correlations\", second, notes = paste0(\"psych::schmid fits \",",
            "      \"the second-order factor to the first-order factor correlations (fm = ml).\")))",
            "  detail <- list(oblique = lapply(seq_len(ncol(obl)), function(f) I(obl[, f])), phi = lapply(seq_len(ncol(phi)),",
            "    function(f) I(phi[, f])), second_order = I(gload), psych_omega_h = om$omega_h, psych_omega_t = om$omega.tot,",
            "    rotation_messages = I(q$messages), rotation_warnings = I(q$warnings))",
            "  if (length(q$warnings)) sx_checks <<- c(sx_checks, paste0(\"psych warning: \", q$warnings))",
        ]
    else:   # exploratory bifactor (orthogonal bifactorT)
        L += [
            "  q <- sx_rel_quiet(tryCatch(psych::fa(R, nfactors = sx_g + 1L, fm = \"ml\", rotate = \"none\", n.obs = sx_n),",
            "    error = function(e) e))",
            "  if (inherits(q$value, \"error\")) sx_rel_refuse(\"r03.omega_h.inadmissible\", conditionMessage(q$value))",
            "  f0 <- q$value; L0 <- unclass(f0$loadings); u2 <- as.numeric(f0$uniquenesses); m <- ncol(L0)",
            "  if (any(u2 < 0.005 + 1e-4)) sx_rel_refuse(\"r03.omega_h.inadmissible\", paste0(\"Heywood case in the ML \",",
            "    \"extraction: \", paste(sx_lab[u2 < 0.005 + 1e-4], collapse = \", \"), \".\"))",
            "  starts <- list(diag(m)); old <- RNGkind(); RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\")",
            "  for (s in 1:9) { set.seed(1606L + s); starts[[s + 1]] <- GPArotation::Random.Start(m) }",
            "  RNGkind(old[1], old[2], old[3])",
            "  rots <- lapply(starts, function(T0) tryCatch(GPArotation::bifactorT(L0, Tmat = T0), error = function(e) NULL))",
            "  crit <- vapply(rots, function(r) if (is.null(r)) NA_real_ else unname(utils::tail(r$Table[, \"f\"], 1)), numeric(1))",
            "  conv <- vapply(rots, function(r) !is.null(r) && isTRUE(r$convergence), logical(1))",
            "  if (!any(conv)) sx_rel_refuse(\"r03.omega_h.inadmissible\", \"The bifactor rotation did not converge from any start.\")",
            "  best <- which(conv)[which.min(crit[conv])]",
            "  Lr <- unclass(rots[[best]]$loadings); Th <- rots[[best]]$Th",
            "  sg <- ifelse(colSums(Lr) < 0, -1, 1); Lr <- sweep(Lr, 2, sg, `*`); Th <- sweep(Th, 2, sg, `*`)",
            "  gl <- Lr[, 1]; grp <- Lr[, -1, drop = FALSE]",
            "  if (any(gl < 0)) sx_rel_refuse(\"r03.omega_h.inadmissible\", paste0(\"Negative general-factor loading(s): \",",
            "    paste(sx_lab[gl < 0], collapse = \", \"), \".\"))",
            "  h2 <- rowSums(Lr^2); hs <- sx_rel_hier_stats(gl, grp, R, u2)",
            "  load <- data.frame(item = sx_lab, general = gl, unname(grp), h2 = h2, u2 = u2, group = hs$assign,",
            "    stringsAsFactors = FALSE); names(load)[2 + seq_len(sx_g)] <- paste0(\"group_\", seq_len(sx_g))",
            "  att <- data.frame(start = seq_along(starts), criterion = crit, converged = conv, selected = seq_along(starts) == best)",
            "  label <- \"Exploratory bifactor (ML extraction, orthogonal bifactor rotation GPArotation::bifactorT)\"",
            "  extra <- list(sx_table(\"Rotation starts\", att, notes = paste0(\"Start 1 = identity, starts 2-10 = \",",
            "    \"GPArotation::Random.Start after set.seed(1606 + s); chosen by the bifactor criterion only.\")))",
            "  detail <- list(unrotated = lapply(seq_len(m), function(f) I(L0[, f])), Th = lapply(seq_len(m), function(f) I(Th[, f])),",
            "    criterion = crit[best], rotation_messages = I(q$messages), rotation_warnings = I(q$warnings))",
            "  if (length(q$warnings)) sx_checks <<- c(sx_checks, paste0(\"psych warning: \", q$warnings))",
        ]
    L += [
        "  coef <- data.frame(coefficient = c(\"Omega hierarchical (general factor)\", \"Omega total (hierarchical model)\",",
        "    \"Explained common variance of the general factor (ECV)\", paste0(\"Omega hierarchical subscale, group \",",
        "    seq_len(sx_g))), estimate = c(hs$omega_h, hs$omega_t, hs$ecv, hs$omega_hs), n = sx_n, k = sx_k,",
        "    solution = label, stringsAsFactors = FALSE)",
        "  tabs <- c(list(sx_table(\"Omega hierarchical\", coef, notes = paste0(label, \". omega_h = (sum g)^2 / 1'R1 on the \",",
        "      \"item correlation matrix (standardized items); omega_t = 1 - sum(u2) / 1'R1; omega_hs(group) = (sum of the \",",
        "      \"group's loadings over its items)^2 / 1'R1 of those items (items assigned by their largest group loading). \",",
        "      \"omega_h is CONDITIONAL on this exploratory hierarchical / bifactor solution and is not the confirmatory \",",
        "      \"bifactor coefficient; it is not evidence of validity. No interval is reported (not verified).\")),",
        "    sx_table(\"General and group loadings\", load)), extra)",
        "  vals <- list(reliability = list(route = \"R03\", method = " + r_str(method) + ", omega_h = hs$omega_h,",
        "    omega_t = hs$omega_t, ecv = hs$ecv, omega_hs = I(hs$omega_hs), general = I(gl),",
        "    group = lapply(seq_len(sx_g), function(f) I(grp[, f])), u2 = I(u2), n = sx_n, k = sx_k, detail = detail))",
        "  list(tables = tabs, values = vals, checks = sx_checks, n_used = sx_n, n_excluded = nrow(dat) - sx_n)",
        "}",
    ] + _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------ R05 split-half

def split_halves(k: int, rule: str, positions: list[int] | None = None) -> tuple[list[int], list[int]] | None:
    """Deterministic declared splits (1-based positions); None for the seeded random split (drawn in R)."""
    if rule == "odd_even":
        a = list(range(1, k + 1, 2))
    elif rule == "first_last":
        a = list(range(1, (k + 1) // 2 + 1))
    elif rule == "user":
        a = sorted(positions or [])
    else:
        return None
    return a, [j for j in range(1, k + 1) if j not in a]


def _split_check(ds, vars_: dict, opts: dict) -> None:
    if opts.get("split") == "max_search":
        raise RouteRefusal("r05.split.search_max")
    _common_check("split-half reliability")(ds, vars_, opts)
    _ci_check(opts, feldt_ok=False, cluster=bool(vars_.get("cluster")))
    k = len(vars_.get("items", []))
    if opts.get("split") == "user":
        a = parse_positions(opts.get("half_a", ""), k, "First half")
        if not a or len(a) == k:
            raise AnalysisInputError("First half: list at least one item and leave at least one for the second half.")
        halves = split_halves(k, "user", a)
    elif opts.get("split") == "random":
        halves = ([0] * (k // 2), [0] * (k - k // 2))
    else:
        halves = split_halves(k, opts.get("split", "odd_even"))
    if opts.get("coefficient") == "spearman_brown" and len(halves[0]) != len(halves[1]):
        raise RouteRefusal("r05.sb.unequal_halves", f"Halves of {len(halves[0])} and {len(halves[1])} items.")


def _split(ctx: Ctx) -> str:
    k = len(ctx.vars["items"])
    rule = ctx.opts["split"]
    if rule == "random":
        half = ["  old <- RNGkind(); RNGkind(\"Mersenne-Twister\", \"Inversion\", \"Rejection\")",
                f"  set.seed({int(ctx.opts['split_seed'])}L); a <- sort(sample.int(sx_k, sx_k %/% 2L))",
                "  RNGkind(old[1], old[2], old[3])"]
    else:
        pos = parse_positions(ctx.opts.get("half_a", ""), k, "First half") if rule == "user" else None
        a, _ = split_halves(k, rule, pos)
        half = [f"  a <- {r_vec(a)}"]
    coef = ctx.opts["coefficient"]
    L = _prologue(ctx, extra_slots=("cluster",)) + [
        f"sx_conf <- {r_num(ctx.opts['conf'])}", _ci_rows_r(),
        "sx_main <- function() {", *half,
        "  a <- as.integer(a); b <- setdiff(seq_len(sx_k), a); equal <- length(a) == length(b)",
        "  sp <- sx_rel_split(sx_X, a, b)",
        f"  want <- {r_str(coef)}",
        "  if (want == \"spearman_brown\" && !equal) sx_rel_refuse(\"r05.sb.unequal_halves\")",
        "  if (want != \"flanagan_rulon\" && is.na(sp[\"spearman_brown\"]) && (equal || want == \"spearman_brown\"))",
        "    sx_rel_refuse(\"r05.sb.undefined\", paste0(\"Half correlation r = \", format(sp[\"r\"]), \".\"))",
        "  if (want == \"flanagan_rulon\" && is.na(sp[\"flanagan_rulon\"])) sx_rel_refuse(\"r05.sb.undefined\",",
        "    \"The total score is constant.\")",
        _boot_call(ctx, "function(X) sx_rel_split(X, a, b)[c(\"spearman_brown\", \"flanagan_rulon\")]"),
        f"  ci_m <- {r_str(_ci_label(ctx))}",
        "  c_sb <- sx_ci_cols(sx_bt, \"spearman_brown\", sx_conf, ci_m); c_fr <- sx_ci_cols(sx_bt, \"flanagan_rulon\", sx_conf, ci_m)",
        "  rows <- list()",
        "  if (want != \"flanagan_rulon\") rows[[1]] <- data.frame(coefficient = \"Spearman-Brown (equal halves)\",",
        "    estimate = if (equal) unname(sp[\"spearman_brown\"]) else NA_real_, half_r = unname(sp[\"r\"]),",
        "    ci_low = if (equal) c_sb$ci_low else NA_real_, ci_high = if (equal) c_sb$ci_high else NA_real_,",
        "    ci_method = c_sb$ci_method, ci_status = if (equal) c_sb$ci_status else \"not defined\",",
        "    ci_refusal_id = c_sb$ci_refusal_id, refusal_id = if (equal) \"\" else \"r05.sb.unequal_halves\",",
        "    stringsAsFactors = FALSE)",
        "  if (want != \"spearman_brown\") rows[[length(rows) + 1]] <- data.frame(coefficient =",
        "    \"Flanagan-Rulon / Guttman split-half\", estimate = unname(sp[\"flanagan_rulon\"]), half_r = unname(sp[\"r\"]),",
        "    ci_low = c_fr$ci_low, ci_high = c_fr$ci_high, ci_method = c_fr$ci_method, ci_status = c_fr$ci_status,",
        "    ci_refusal_id = c_fr$ci_refusal_id, refusal_id = \"\", stringsAsFactors = FALSE)",
        "  coef <- do.call(rbind, rows); coef$conf <- sx_conf; coef$n <- sx_n; coef$k_first <- length(a); coef$k_second <- length(b)",
        "  comp <- data.frame(position = seq_len(sx_k), item = sx_lab, half = ifelse(seq_len(sx_k) %in% a, \"first\", \"second\"),",
        "    stringsAsFactors = FALSE)",
        f"  rule <- {r_str({'odd_even': 'odd / even positions', 'first_last': 'first / last half of the declared order', 'user': 'user-defined positions', 'random': 'one seeded random split (seed ' + str(int(ctx.opts.get('split_seed', 0))) + ', Mersenne-Twister, sample.int)'}[rule])}",
        "  tabs <- list(sx_table(\"Split-half reliability\", coef, notes = paste0(\"Declared split: \", rule, \". r = Pearson \",",
        "      \"correlation of the two half scores. Spearman-Brown 2r/(1+r) assumes equal-length (parallel) halves; \",",
        "      \"Flanagan-Rulon 2[1 - (s1^2 + s2^2) / s_X^2] is defined for any split. One declared split: no search for the \",",
        "      \"highest split.\")),",
        "    sx_table(\"Split composition\", comp))",
        "  vals <- list(reliability = list(route = \"R05\", split = " + r_str(rule) + ", first = I(a), second = I(b),",
        "    r = unname(sp[\"r\"]), spearman_brown = unname(sp[\"spearman_brown\"]), flanagan_rulon = unname(sp[\"flanagan_rulon\"]),",
        "    n = sx_n, k = sx_k, bootstrap = if (is.null(sx_bt)) NULL else " + _boot_values() + "))",
        "  list(tables = tabs, values = vals, checks = sx_checks, n_used = sx_n, n_excluded = nrow(dat) - sx_n)",
        "}",
    ] + _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------------ R07 KR

def _kr_check(ds, vars_: dict, opts: dict) -> None:
    _common_check("KR-20")(ds, vars_, opts)
    _ci_check(opts, feldt_ok=True, cluster=False)
    frame = ds.analysis_frame(vars_["items"]).dropna()
    for n in vars_["items"]:
        v = ds.var(n)
        vals = set(float(x) for x in (ds.levels(n) if v.is_categorical else frame[n].unique().tolist()))
        if not vals <= {0.0, 1.0}:
            raise RouteRefusal("r07.kr.non_binary", f"{v.display_name} has values {sorted(vals)[:6]}.")


def _kr(ctx: Ctx) -> str:
    feldt = ctx.opts.get("ci") == "feldt"
    L = _prologue(ctx) + [
        f"sx_conf <- {r_num(ctx.opts['conf'])}; sx_thr <- {r_num(ctx.opts['difficulty_threshold'])}",
        "sx_main <- function() {",
        "  if (!all(sx_X %in% c(0, 1))) sx_rel_refuse(\"r07.kr.non_binary\")",
        "  tot <- rowSums(sx_X); if (sx_rel_const(tot)) sx_rel_refuse(\"r01.alpha.zero_total_variance\")",
        "  p <- colMeans(sx_X); k <- sx_k; n <- sx_n",
        "  kr20 <- k / (k - 1) * (1 - sum(apply(sx_X, 2, stats::var)) / stats::var(tot))",
        "  M <- mean(tot); s2pop <- mean((tot - M)^2)",
        "  kr21 <- k / (k - 1) * (1 - M * (k - M) / (k * s2pop))",
        "  spread <- max(p) - min(p); warn <- spread > sx_thr",
        "  if (warn) sx_checks <<- c(sx_checks, paste0(\"KR-21 assumes equal item difficulty; the item proportions range \",",
        "    \"from \", format(signif(min(p), 4)), \" to \", format(signif(max(p), 4)), \" (spread > \", sx_thr, \") \",",
        "    \"[r07.kr21.unequal_difficulty]. Report KR-20.\"))",
        "  lo <- hi <- NA_real_; meth <- \"none\"",
    ]
    if feldt:
        L += ["  a2 <- (1 - sx_conf) / 2; df1 <- n - 1; df2 <- (n - 1) * (k - 1)",
              "  lo <- 1 - (1 - kr20) * stats::qf(1 - a2, df1, df2); hi <- 1 - (1 - kr20) * stats::qf(a2, df1, df2)",
              "  meth <- \"Feldt (1965) F interval (assumes essentially tau-equivalent items, normal errors)\""]
    L += [
        "  coef <- data.frame(coefficient = c(\"KR-20\", \"KR-21 (restrictive: equal item difficulty)\"),",
        "    estimate = c(kr20, kr21), ci_low = c(lo, NA), ci_high = c(hi, NA), conf = sx_conf, ci_method = c(meth, \"none\"),",
        "    n = n, k = k, flag = c(\"\", if (warn) \"r07.kr21.unequal_difficulty\" else \"\"), stringsAsFactors = FALSE)",
        "  diff <- data.frame(item = sx_lab, n = n, n_correct = colSums(sx_X), p = p, variance_n1 = apply(sx_X, 2, stats::var),",
        "    stringsAsFactors = FALSE)",
        "  tabs <- list(sx_table(\"KR coefficients\", coef, notes = paste0(\"KR-20 = k/(k-1)[1 - sum s_j^2 / s_X^2] with \",",
        "      \"sample variances (n - 1) for items and total: identical to raw alpha for 0/1 items. KR-21 = \",",
        "      \"k/(k-1)[1 - M(k - M) / (k sigma_X^2)] with the mean M and population variance sigma_X^2 of the total; it \",",
        "      \"assumes equal item difficulty and is not a relabelled alpha.\")),",
        "    sx_table(\"Item difficulty\", diff, notes = \"p = proportion scored 1; denominators n (listwise sample).\"))",
        "  vals <- list(reliability = list(route = \"R07\", kr20 = kr20, kr21 = kr21, p = I(p), n = n, k = k,",
        "    unequal_difficulty = warn))",
        "  list(tables = tabs, values = vals, checks = sx_checks, n_used = n, n_excluded = nrow(dat) - n)",
        "}",
    ] + _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------ R06 ordinal / latent

MAX_ORDINAL_CATEGORIES = 8   # psych::polychoric max.cat


def _ordinal_check(ds, vars_: dict, opts: dict) -> None:
    if opts.get("estimand") == "observed_from_latent":
        raise RouteRefusal("r06.latent_as_observed")
    _common_check("ordinal reliability")(ds, vars_, opts)
    _ci_check(opts, feldt_ok=False, cluster=False)
    for n in vars_["items"]:
        v = ds.var(n)
        k = len(ds.levels(n)) if v.is_categorical else 0
        if not v.is_categorical or (v.measure is Measure.NOMINAL and k > 2):
            raise AnalysisInputError(f"{v.display_name}: latent-response reliability needs ordinal or binary items "
                                     "(declared ordered categories).")
        if k > MAX_ORDINAL_CATEGORIES:
            raise AnalysisInputError(f"{v.display_name} has {k} categories; polychoric correlations are limited to "
                                     f"{MAX_ORDINAL_CATEGORIES} ordered categories here.")
        if k < 2:
            raise RouteRefusal("r06.polychoric.sparse_cell", f"{v.display_name} has a single category.")


def _ordinal(ctx: Ctx) -> str:
    from .eda import category_codes

    rank_lines, score_lines = [], []
    for name in ctx.vars["items"]:
        a = ctx.a(name)
        codes, labels = category_codes(ctx.ds, name)
        numeric = ctx.ds.var(name).storage is Storage.NUMERIC
        scores = [float(c) for c in codes] if numeric else [float(i) for i in range(len(codes))]
        rank_lines.append(f"sx_d${a} <- match(as.character(sx_d${a}), {r_vec(labels)})")
        score_lines.append(f"  {a} = {r_vec(scores)}")
    tetra = all(len(ctx.ds.levels(n)) == 2 for n in ctx.vars["items"])
    L = [REL_R, f"sx_items <- {r_vec(ctx.aliases('items'))}", "sx_used <- sx_items",
         "sx_d <- sx_complete(dat, sx_used)", *rank_lines,
         "if (nrow(sx_d) < 3) stop(\"Fewer than 3 complete cases for these items.\")",
         "sx_X <- as.matrix(sx_d[, sx_items, drop = FALSE]); storage.mode(sx_X) <- \"integer\"",
         "colnames(sx_X) <- sx_items; sx_n <- nrow(sx_X); sx_k <- ncol(sx_X); sx_lab <- unname(sx_names[sx_items])",
         "sx_checks <- character(0)",
         "sx_scores <- list(", ",\n".join(score_lines), ")",
         f"sx_conf <- {r_num(ctx.opts['conf'])}", f"sx_tetra <- {'TRUE' if tetra else 'FALSE'}", _ci_rows_r(),
         "sx_ncat <- vapply(sx_items, function(a) length(sx_scores[[a]]), integer(1))",
         "sx_rel_sparse <- function(X) {   # unobserved declared category or an empty bivariate cell",
         "  for (j in seq_len(ncol(X))) { t1 <- tabulate(X[, j], sx_ncat[j]); if (any(t1 == 0))",
         "    return(paste0(sx_lab[j], \": category \", which(t1 == 0)[1], \" of \", sx_ncat[j], \" is unobserved.\")) }",
         "  for (i in seq_len(ncol(X) - 1)) for (j in (i + 1):ncol(X)) {",
         "    t2 <- table(factor(X[, i], seq_len(sx_ncat[i])), factor(X[, j], seq_len(sx_ncat[j])))",
         "    if (any(t2 == 0)) return(paste0(sx_lab[i], \" x \", sx_lab[j], \": \", sum(t2 == 0), \" empty cell(s).\")) }",
         "  \"\" }",
         "sx_rel_poly <- function(X) {",
         "  if (sx_tetra) { p <- psych::tetrachoric(X - 1L, correct = 0, smooth = FALSE); list(rho = p$rho, tau = lapply(unname(p$tau), function(t) unname(t))) }",
         "  else { p <- psych::polychoric(X, correct = 0, smooth = FALSE, global = TRUE, progress = FALSE)",
         "    list(rho = p$rho, tau = lapply(seq_len(ncol(X)), function(j) { t <- p$tau[j, ]; unname(t[is.finite(t)][seq_len(sx_ncat[j] - 1)]) })) } }",
         "sx_rel_ord_stats <- function(X, full = FALSE) {",
         "  if (nzchar(sx_rel_sparse(X))) return(c(ordinal_alpha = NA_real_, omega_latent = NA_real_, green_yang = NA_real_))",
         "  pc <- tryCatch(sx_rel_quiet0(sx_rel_poly(X)), error = function(e) NULL)",
         "  if (is.null(pc)) return(c(ordinal_alpha = NA_real_, omega_latent = NA_real_, green_yang = NA_real_))",
         "  rho <- pc$rho; ev <- eigen(rho, symmetric = TRUE, only.values = TRUE)$values",
         "  if (min(ev) <= 0) return(c(ordinal_alpha = NA_real_, omega_latent = NA_real_, green_yang = NA_real_))",
         "  k <- ncol(X); oa <- k / (k - 1) * (1 - k / sum(rho))",
         "  f <- tryCatch(sx_rel_quiet0(psych::fa(rho, nfactors = 1, fm = \"minres\", n.obs = nrow(X), rotate = \"none\")),",
         "    error = function(e) NULL)",
         "  if (is.null(f)) return(c(ordinal_alpha = oa, omega_latent = NA_real_, green_yang = NA_real_))",
         "  lam <- as.numeric(f$loadings[, 1]); if (sum(lam) < 0) lam <- -lam; psi <- 1 - lam^2",
         "  if (any(psi <= 0)) return(c(ordinal_alpha = oa, omega_latent = NA_real_, green_yang = NA_real_))",
         "  ol <- sum(lam)^2 / (sum(lam)^2 + sum(psi))",
         "  incr <- lapply(sx_items, function(a) diff(sx_scores[[a]]))",
         "  gy <- sx_rel_green_yang(pc$tau, incr, lam, rho)",
         "  out <- c(ordinal_alpha = oa, omega_latent = ol, green_yang = unname(gy[\"green_yang\"]))",
         "  if (full) attr(out, \"fit\") <- list(rho = rho, tau = pc$tau, lambda = lam, psi = psi, gy = gy, fa = f, ev = ev)",
         "  out }",
         "sx_rel_quiet0 <- function(expr) withCallingHandlers(expr, message = function(m) invokeRestart(\"muffleMessage\"))",
         "sx_main <- function() {",
         "  sp <- sx_rel_sparse(sx_X); if (nzchar(sp)) sx_rel_refuse(\"r06.polychoric.sparse_cell\", sp)",
         "  pc <- sx_rel_poly(sx_X); ev <- eigen(pc$rho, symmetric = TRUE, only.values = TRUE)$values",
         "  if (min(ev) <= 0) sx_rel_refuse(\"r06.polychoric.non_pd\", paste0(\"Smallest eigenvalue \", format(signif(min(ev), 4)), \".\"))",
         "  st <- sx_rel_ord_stats(sx_X, full = TRUE); fit <- attr(st, \"fit\")",
         "  if (is.na(st[\"omega_latent\"])) sx_rel_refuse(\"r02.omega.heywood\", \"The one-factor MINRES solution of the \",",
         "    \"polychoric matrix has a uniqueness <= 0.\")",
         _boot_call(ctx, "function(X) sx_rel_ord_stats(X)"),
         f"  ci_m <- {r_str(_ci_label(ctx) + '; each replicate re-estimates the polychoric matrix; a replicate with an empty cell, a non-PD matrix or an inadmissible fit is invalid')}",
         "  cc <- lapply(c(\"ordinal_alpha\", \"omega_latent\", \"green_yang\"), function(s) sx_ci_cols(sx_bt, s, sx_conf, ci_m))",
         "  coef <- data.frame(coefficient = c(\"Ordinal alpha (latent-response scale)\",",
         "      \"Latent omega (latent-response scale)\", \"Categorical omega, Green-Yang (observed sum score)\"),",
         "    scale = c(\"latent response\", \"latent response\", \"observed sum score\"),",
         "    estimate = unname(st[c(\"ordinal_alpha\", \"omega_latent\", \"green_yang\")]),",
         "    ci_low = vapply(cc, function(x) x$ci_low, numeric(1)), ci_high = vapply(cc, function(x) x$ci_high, numeric(1)),",
         "    conf = sx_conf, ci_method = vapply(cc, function(x) x$ci_method, character(1)),",
         "    ci_status = vapply(cc, function(x) x$ci_status, character(1)),",
         "    ci_refusal_id = vapply(cc, function(x) x$ci_refusal_id, character(1)),",
         "    replicates_valid = vapply(cc, function(x) x$replicates_valid, numeric(1)),",
         "    replicates_invalid = vapply(cc, function(x) x$replicates_invalid, numeric(1)),",
         "    n = sx_n, k = sx_k, stringsAsFactors = FALSE)",
         "  thr <- do.call(rbind, lapply(seq_len(sx_k), function(j) data.frame(item = sx_lab[j],",
         "    threshold = seq_along(fit$tau[[j]]), tau = fit$tau[[j]], stringsAsFactors = FALSE)))",
         "  load <- data.frame(item = sx_lab, loading = fit$lambda, uniqueness = fit$psi, stringsAsFactors = FALSE)",
         "  pm <- as.data.frame(unname(fit$rho)); names(pm) <- sx_lab",
         "  tabs <- list(sx_table(\"Ordinal reliability\", coef, notes = paste0(if (sx_tetra) \"Tetrachoric\" else",
         "      \"Polychoric\", \" correlations (two-step: thresholds = qnorm of cumulative proportions, then ML \",",
         "      \"correlation per pair; psych, correct = 0, no smoothing). Ordinal alpha (Zumbo et al. 2007) and latent \",",
         "      \"omega (one-factor MINRES) describe the LATENT continuous responses, NOT the observed sum score. The \",",
         "      \"Green-Yang (2009) coefficient is the reliability of the observed sum of the item scores implied by the \",",
         "      \"same MINRES loadings and thresholds (not the WLSMV estimator of lavaan).\")),",
         "    sx_table(\"Thresholds\", thr), sx_table(\"Latent one-factor loadings (MINRES)\", load),",
         "    sx_table(if (sx_tetra) \"Tetrachoric correlations\" else \"Polychoric correlations\", pm, row_names = sx_lab))",
         "  vals <- list(reliability = list(route = \"R06\", ordinal_alpha = unname(st[\"ordinal_alpha\"]),",
         "    omega_latent = unname(st[\"omega_latent\"]), green_yang = unname(st[\"green_yang\"]),",
         "    lambda = I(fit$lambda), tau = lapply(fit$tau, I), rho = lapply(seq_len(sx_k), function(j) I(fit$rho[, j])),",
         "    scores = lapply(sx_items, function(a) I(sx_scores[[a]])), tetrachoric = sx_tetra, n = sx_n, k = sx_k,",
         "    gy_true_var = unname(fit$gy[\"true_var\"]), gy_total_var = unname(fit$gy[\"total_var\"]),",
         "    bootstrap = if (is.null(sx_bt)) NULL else " + _boot_values() + "))",
         "  list(tables = tabs, values = vals, checks = sx_checks, n_used = sx_n, n_excluded = nrow(dat) - sx_n)",
         "}",
         ] + _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------- R08 same-sample scale comparison

def _compare_check(ds, vars_: dict, opts: dict) -> None:
    if opts.get("sample_rule") == "each_own":
        raise RouteRefusal("r08.compare.different_samples",
                           "Each version would use its own complete cases (different respondents).")
    k = len(vars_.get("items", []))
    _common_check("the scale comparison")(ds, vars_, {**opts, "sample_rule": "listwise"})
    _ci_check(opts, feldt_ok=False, cluster=bool(vars_.get("cluster")))
    need = 3 if opts.get("coefficient") == "omega_total" else 2
    for key, label in (("version_a", "Version A"), ("version_b", "Version B")):
        pos = parse_positions(opts.get(key, ""), k, label) if (opts.get(key) or "").strip() else list(range(1, k + 1))
        if len(pos) < need:
            rid = "r02.omega.underidentified" if need == 3 else "r01.alpha.too_few_items"
            raise RouteRefusal(rid, f"{label} has {len(pos)} item(s).")
    a = parse_positions(opts.get("version_a", ""), k, "Version A") or list(range(1, k + 1))
    b = parse_positions(opts.get("version_b", ""), k, "Version B") or list(range(1, k + 1))
    if sorted(a) == sorted(b):
        raise AnalysisInputError("Version A and version B list the same items.")
    if opts.get("coefficient") == "omega_total":
        cat = [ds.var(n).display_name for n in vars_["items"] if ds.var(n).is_categorical]
        if cat and not opts.get("ordinal_as_interval"):
            raise RouteRefusal("r02.omega.ordinal_unconfirmed", f"Categorical items: {', '.join(cat)}.")


def _compare(ctx: Ctx) -> str:
    k = len(ctx.vars["items"])
    a = parse_positions(ctx.opts.get("version_a", ""), k, "Version A") or list(range(1, k + 1))
    b = parse_positions(ctx.opts.get("version_b", ""), k, "Version B") or list(range(1, k + 1))
    coef = ctx.opts["coefficient"]
    fn = ("function(X) unname(sx_rel_omega_of(X, n_perturb = 0L)['omega_obs'])" if coef == "omega_total"
          else "sx_rel_alpha")
    L = _prologue(ctx, extra_slots=("cluster",)) + [
        f"sx_conf <- {r_num(ctx.opts['conf'])}", _ci_rows_r(),
        f"sx_va <- {r_vec(a)}; sx_vb <- {r_vec(b)}; sx_coef <- {fn}",
        "sx_main <- function() {",
        "  st <- function(X) { ca <- sx_coef(X[, sx_va, drop = FALSE]); cb <- sx_coef(X[, sx_vb, drop = FALSE])",
        "    c(version_a = ca, version_b = cb, difference = ca - cb) }",
        "  est <- st(sx_X)",
        "  if (any(is.na(est))) sx_rel_refuse(" + (
            "\"r02.omega.heywood\", \"A version's one-factor fit is inadmissible or did not converge.\")"
            if coef == "omega_total" else "\"r01.alpha.zero_total_variance\")"),
        _boot_call(ctx, "st"),
        f"  ci_m <- {r_str(_ci_label(ctx) + '; paired: both versions are recomputed on the SAME resampled respondents')}",
        "  cc <- lapply(names(est), function(s) sx_ci_cols(sx_bt, s, sx_conf, ci_m))",
        "  tab <- data.frame(quantity = c(\"Version A\", \"Version B\", \"Difference A - B\"), estimate = unname(est),",
        "    ci_low = vapply(cc, function(x) x$ci_low, numeric(1)), ci_high = vapply(cc, function(x) x$ci_high, numeric(1)),",
        "    conf = sx_conf, ci_method = vapply(cc, function(x) x$ci_method, character(1)),",
        "    ci_status = vapply(cc, function(x) x$ci_status, character(1)),",
        "    ci_refusal_id = vapply(cc, function(x) x$ci_refusal_id, character(1)),",
        "    replicates_invalid = vapply(cc, function(x) x$replicates_invalid, numeric(1)),",
        "    k_items = c(length(sx_va), length(sx_vb), NA), n = sx_n, stringsAsFactors = FALSE)",
        "  comp <- data.frame(item = sx_lab, version_a = seq_len(sx_k) %in% sx_va, version_b = seq_len(sx_k) %in% sx_vb)",
        "  tabs <- list(sx_table(\"Scale comparison (same respondents)\", tab, notes = paste0(\"Both versions on the \",",
        f"      \"identical listwise sample (n = \", sx_n, \", complete on every item of either version). Coefficient: \", {r_str('omega total (observed 1' + chr(39) + 'S1, one-factor ML)' if coef == 'omega_total' else 'raw alpha')}, \".\")),",
        "    sx_table(\"Version composition\", comp))",
        "  vals <- list(reliability = list(route = \"R08.compare\", coefficient = " + r_str(coef) + ",",
        "    version_a = I(sx_va), version_b = I(sx_vb), estimate = as.list(est), n = sx_n,",
        "    bootstrap = if (is.null(sx_bt)) NULL else " + _boot_values() + "))",
        "  list(tables = tabs, values = vals, checks = sx_checks, n_used = sx_n, n_excluded = nrow(dat) - sx_n)",
        "}",
    ] + _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------------- specs

FAMILY = "Reliability"
KEYS = ("rel_alpha", "rel_omega", "rel_omega_h", "rel_split_half", "rel_kr", "rel_ordinal", "rel_compare")
ROUTE_OF_KEY = {"rel_alpha": ("R01", "R04", "R08"), "rel_omega": ("R02", "R04", "R08"), "rel_omega_h": ("R03",),
                "rel_split_half": ("R05", "R08"), "rel_kr": ("R07", "R08"), "rel_ordinal": ("R06", "R08"),
                "rel_compare": ("R08",)}
_MISSING = "Listwise complete cases on all items (and the cluster variable, if declared); excluded rows are counted."


def _alpha_disclosure(result, _ds, _vars, _opts):
    """OWN-160-18: the known finite-sample bias of sample alpha (P4) in the coefficient table's notes."""
    from ..core.known_properties import append_table_note

    return append_table_note(result, "Reliability coefficients", "P4-R08-ALPHA-BIAS")


def specs() -> list[AnalysisSpec]:
    ci_alpha = Option("ci", "Confidence interval", "choice", "bca",
                      CI_CHOICES[:2] + [("feldt", "Feldt F interval (raw alpha)")] + CI_CHOICES[2:])
    ci_boot = Option("ci", "Confidence interval", "choice", "bca", CI_CHOICES)
    ci_none = Option("ci", "Confidence interval", "choice", "none", CI_CHOICES)
    ordinal_ok = Option("ordinal_as_interval", "Treat ordinal / binary item codes as interval scores (confirm)", "bool",
                        False)
    return [
        AnalysisSpec("rel_alpha", FAMILY, "Cronbach's alpha with item analysis",
                     "Raw and standardized alpha, corrected item-total correlations, alpha if deleted on the same "
                     "sample, inter-item correlations and a bootstrap or Feldt interval.",
                     [ITEMS, CLUSTER], [ci_alpha, BOOT, SEED, CONF, SAMPLE], ["stats"], _alpha, check=_alpha_check,
                     constant_ok=("items",), missing_data=_MISSING, finalize=_alpha_disclosure),
        AnalysisSpec("rel_omega", FAMILY, "McDonald's omega total (congeneric model)",
                     "One-factor ML model; omega total with the observed and the model-implied denominator, "
                     "standardized and weighted variants, omega if deleted and a bootstrap interval.",
                     [Slot("items", "Items", "any", 1, 60), CLUSTER],
                     [ci_boot, BOOT, SEED, CONF, SAMPLE, ordinal_ok,
                      Option("weights", "Item weights (optional, comma-separated)", "text", ""),
                      Option("if_deleted", "Omega if an item is deleted (refits)", "bool", True),
                      Option("correlated_errors", "Correlated errors (CFA only: refused)", "text", "")],
                     ["stats"], _omega, check=_omega_check, constant_ok=("items",), missing_data=_MISSING),
        AnalysisSpec("rel_omega_h", FAMILY, "Omega hierarchical (exploratory)",
                     "General-factor saturation from an exploratory Schmid-Leiman or bifactor solution with at least "
                     "three group factors. Labelled exploratory; confirmatory bifactor is not available.",
                     [ITEMS],
                     [Option("method", "Solution", "choice", "schmid_leiman",
                             [("schmid_leiman", "Schmid-Leiman (oblique ML EFA + second-order factor)"),
                              ("bifactor", "Exploratory bifactor rotation (orthogonal)"),
                              ("cfa_bifactor", "Confirmatory bifactor (not available: refused)"),
                              ("unrotated", "Unrotated EFA (not identified: refused)")]),
                      Option("groups", "Group factors", "int", 3, min=2, max=10), ordinal_ok, SAMPLE],
                     ["psych", "GPArotation"], _omega_h, check=_omega_h_check, constant_ok=("items",),
                     missing_data=_MISSING),
        AnalysisSpec("rel_split_half", FAMILY, "Split-half reliability (declared split)",
                     "Spearman-Brown (equal halves) and Flanagan-Rulon coefficients for one declared split; the split "
                     "composition is listed.",
                     [ITEMS, CLUSTER],
                     [Option("split", "Split", "choice", "odd_even",
                             [("odd_even", "Odd / even positions"), ("first_last", "First / last half"),
                              ("random", "One seeded random split"), ("user", "My own first half (positions)"),
                              ("max_search", "Best of all splits (refused)")]),
                      Option("half_a", "First-half item positions (own split)", "text", ""),
                      Option("split_seed", "Random split seed", "int", 1, min=1, max=2**31 - 1),
                      Option("coefficient", "Coefficient", "choice", "both",
                             [("both", "Spearman-Brown (equal halves) and Flanagan-Rulon"),
                              ("spearman_brown", "Spearman-Brown only"), ("flanagan_rulon", "Flanagan-Rulon only")]),
                      ci_boot, BOOT, SEED, CONF, SAMPLE],
                     ["stats"], _split, check=_split_check, constant_ok=("items",), missing_data=_MISSING),
        AnalysisSpec("rel_kr", FAMILY, "KR-20 / KR-21 (0/1 items)",
                     "Kuder-Richardson coefficients for items scored 0/1; KR-21 is labelled restrictive.",
                     [ITEMS],
                     [Option("ci", "Confidence interval (KR-20)", "choice", "none",
                             [("none", "No interval"), ("feldt", "Feldt F interval"), ("wald", "Wald (refused)")]),
                      CONF, Option("difficulty_threshold", "Warn when item proportions differ by more than", "float",
                                   0.05, min=0.0, max=1.0), SAMPLE],
                     ["stats"], _kr, check=_kr_check, constant_ok=("items",), missing_data=_MISSING),
        AnalysisSpec("rel_ordinal", FAMILY, "Ordinal reliability (polychoric / tetrachoric)",
                     "Latent-response ordinal alpha and omega, and the Green-Yang observed-score omega, from a "
                     "polychoric (or tetrachoric) matrix; latent and observed coefficients are labelled.",
                     [Slot("items", "Items (ordinal or binary)", "categorical", 1, 40)],
                     [Option("estimand", "Use of the latent coefficients", "choice", "latent",
                             [("latent", "Latent-response coefficients plus Green-Yang observed-score omega"),
                              ("observed_from_latent", "Use a latent coefficient as observed-score reliability "
                                                       "(refused)")]),
                      ci_none, Option("boot", "Bootstrap replicates B", "int", 2000, min=200, max=20000), SEED, CONF,
                      SAMPLE],
                     ["psych", "mvtnorm"], _ordinal, check=_ordinal_check, constant_ok=("items",),
                     missing_data=_MISSING),
        AnalysisSpec("rel_compare", FAMILY, "Compare two scale versions (same respondents)",
                     "Paired bootstrap difference of a reliability coefficient between two item sets on identical "
                     "respondents.",
                     [ITEMS, CLUSTER],
                     [Option("version_a", "Version A item positions (blank = all)", "text", ""),
                      Option("version_b", "Version B item positions", "text", ""),
                      Option("coefficient", "Coefficient", "choice", "alpha",
                             [("alpha", "Raw alpha"), ("omega_total", "Omega total (observed denominator)")]),
                      Option("sample_rule", "Respondents", "choice", "same_sample",
                             [("same_sample", "Identical respondents (complete on all items of both versions)"),
                              ("each_own", "Each version on its own complete cases (refused as paired)")]),
                      ordinal_ok, ci_boot, BOOT, SEED, CONF],
                     ["stats"], _compare, check=_compare_check, constant_ok=("items",), missing_data=_MISSING),
    ]


def capabilities() -> dict:
    """Registry records of the reliability keys (hook CAPABILITIES): implemented, not verified before the gate."""
    from ..core.registry import Capability, _ops
    from ..core.effects import FeatureStatus

    _UNVERIFIED = FeatureStatus.IMPLEMENTED_UNVERIFIED
    _REL = dict(design="one sample of respondents x items (wide)", sample_policy="listwise complete cases on all items "
                "(and the declared cluster); pairwise deletion refused (r01.alpha.pairwise)", null_value=None,
                alternatives=("two.sided",), operations=_ops(ordinary=True, code=True))
    _REL_BOOT = ("respondent (or declared-cluster) bootstrap, B = 2000 default, L'Ecuyer-CMRG stream from the recorded "
                 "seed, index matrix SHA-256 stored; BCa (jackknife acceleration) or percentile; > 5 % invalid replicates "
                 "withhold the interval (r08.ci.unstable_bootstrap); Wald refused (r08.ci.unverified_method)")
    return {
        "rel_alpha": Capability(
            "R01", "rel_alpha", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 2)", "cluster": "optional"},
            estimator="raw alpha k/(k-1)[1 - sum s_j^2 / s_X^2]; standardized alpha k rbar / (1 + (k-1) rbar); item-rest r "
                      "and alpha if deleted on the same sample (R04)", engine="R stats (direct formulas)",
            inference="none (coefficient)", interval=_REL_BOOT + "; Feldt (1965) F interval on request",
            estimand="internal-consistency reliability of the unit-weighted sum score under essential tau-equivalence",
            packages=(), contract_id="CON-R01", reference_candidates=("PF045", "PF107"),
            limitations=("negative alpha reported as computed", "constant item: standardized alpha refused "
                         "(r01.alpha.std.constant_item)", "zero total variance refused"), **_REL),
        "rel_omega": Capability(
            "R02", "rel_omega", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 3)", "cluster": "optional"},
            estimator="one-factor ML (stats::factanal on the correlation matrix, 10 deterministic starts, objective-"
                      "selected); omega_t = (sum lambda)^2 / 1'S1 primary, model-implied secondary; standardized, weighted",
            engine="R stats::factanal", inference="none (coefficient); fit chi-square / RMSEA as diagnostics",
            interval=_REL_BOOT, estimand="reliability of the unit-weighted sum score under the congeneric one-factor model",
            packages=(), contract_id="CON-R02", reference_candidates=("PF045", "PF108"),
            limitations=("Heywood refused (r02.omega.heywood)", "k < 3 refused", "correlated errors refused (CFA v1.8)",
                         "ordinal items need explicit interval treatment (r02.omega.ordinal_unconfirmed)"), **_REL),
        "rel_omega_h": Capability(
            "R03", "rel_omega_h", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 3 per group factor)"},
            estimator="exploratory Schmid-Leiman (psych::omega fm = ml, oblimin) or exploratory bifactor (bifactorT on ML "
                      "extraction); omega_h = (sum g)^2 / 1'R1, omega_t, ECV, omega_hs", engine="R psych / GPArotation",
            inference="none", interval="none (not verified)", estimand="general-factor saturation, conditional on the "
            "exploratory hierarchical / bifactor solution (OWN-160-07)", packages=("psych", "GPArotation"),
            contract_id="CON-R03", reference_candidates=("PF108",),
            limitations=("confirmatory bifactor refused (r03.omega_h.cfa_bifactor)", "2 group factors refused",
                         "inadmissible solutions refused", "VERIFY route: ships only if its predeclared calibration "
                         "passes (OWN-160-09)"), **_REL),
        "rel_split_half": Capability(
            "R05", "rel_split_half", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 2)", "cluster": "optional"},
            estimator="one declared split; Spearman-Brown 2r/(1+r) (equal halves), Flanagan-Rulon for any split",
            engine="R stats (direct formulas)", inference="none", interval=_REL_BOOT, estimand="split-half reliability of "
            "the declared split", packages=(), contract_id="CON-R05", reference_candidates=("PF045", "PF107"),
            limitations=("max-split search refused", "Spearman-Brown on unequal halves refused"), **_REL),
        "rel_kr": Capability(
            "R07", "rel_kr", _UNVERIFIED, "Reliability", roles={"items": "0/1 items (>= 2)"},
            estimator="KR-20 (n - 1 variances, = raw alpha); KR-21 with population moments (restrictive)",
            engine="R stats (direct formulas)", inference="none", interval="Feldt F interval for KR-20 on request",
            estimand="internal consistency of a 0/1-scored test", packages=(), contract_id="CON-R07",
            reference_candidates=("PF107",), limitations=("non-0/1 items refused", "KR-21 warned under unequal "
                                                           "difficulty"), **_REL),
        "rel_ordinal": Capability(
            "R06", "rel_ordinal", _UNVERIFIED, "Reliability", roles={"items": "ordinal / binary items (<= 8 categories)"},
            estimator="two-step polychoric / tetrachoric (psych, correct = 0, no smoothing); ordinal alpha and latent "
                      "omega (MINRES) on the latent-response scale; Green-Yang observed-score omega",
            engine="R psych + mvtnorm", inference="none", interval=_REL_BOOT + " (re-estimated polychoric matrix)",
            estimand="latent-response reliability (labelled) and observed sum-score reliability (Green-Yang)",
            packages=("psych", "mvtnorm"), contract_id="CON-R06", reference_candidates=("PF108",),
            limitations=("empty bivariate cells / unobserved categories refused", "non-PD refused",
                         "latent coefficient as observed-score reliability refused", "VERIFY route (OWN-160-09)"), **_REL),
        "rel_compare": Capability(
            "R08", "rel_compare", _UNVERIFIED, "Reliability", roles={"items": "item scores", "cluster": "optional"},
            estimator="difference of a coefficient (raw alpha or omega total) between two item sets on identical "
                      "respondents", engine="R stats", inference="none", interval=_REL_BOOT + " (paired: same resamples)",
            estimand="paired difference in reliability between two scale versions", packages=(), contract_id="CON-R08",
            reference_candidates=("PF107",), limitations=("different-sample comparison refused as paired",), **_REL),
    }


# ------------------------------------------------------------------------------------------- typed records (0.12)

MAIN_TABLE = {"rel_alpha": "Reliability coefficients", "rel_omega": "Omega coefficients",
              "rel_omega_h": "Omega hierarchical", "rel_split_half": "Split-half reliability",
              "rel_kr": "KR coefficients", "rel_ordinal": "Ordinal reliability",
              "rel_compare": "Scale comparison (same respondents)"}
_COEF_COLS = ("estimate", "ci_low", "ci_high", "conf", "ci_method", "ci_status", "ci_refusal_id", "replicates_valid",
              "replicates_invalid", "refusal_id", "flag", "scale", "half_r", "solution")


def typed_body(result, cap, opts: dict) -> dict:
    """Schema 0.12 body of a reliability result, read from the numeric cells of its main table (never display text)
    plus the stored bootstrap provenance (seed, RNG rule, index SHA-256, replicate counts)."""
    from ..core.typed_result import TypedResultError

    name = MAIN_TABLE[result.kind]
    tabs = [t for t in result.tables if t.name == name]
    if len(tabs) != 1:
        raise TypedResultError(f"{result.kind}: expected exactly one {name!r} table")
    t = tabs[0]
    label_col = "quantity" if "quantity" in t.columns else "coefficient"
    if label_col not in t.columns or "estimate" not in t.columns:
        raise TypedResultError(f"{result.kind}: unexpected layout of {name!r}")
    coefs = []
    for row in t.rows:
        r = dict(zip(t.columns, row))
        est = r.get("estimate")
        if est is not None and not isinstance(est, (int, float)):
            raise TypedResultError(f"{result.kind}: non-numeric estimate {est!r}")
        coefs.append({"coefficient": r[label_col], **{c: r[c] for c in _COEF_COLS if c in r}})
    sup = (result.values.get("supplement") or {}).get("reliability") or {}
    boot = sup.get("bootstrap")
    boot_rec = None if not boot else {k: boot.get(k) for k in ("B", "seed", "rng", "unit", "n_units", "index_sha256")}
    k = sup.get("k")
    return {"sample": {"n": result.n_used, "k_items": k, "rule": "listwise complete cases on all items",
                       "n_excluded": result.values.get("n_excluded", 0)},
            "estimand": {"quantity": cap.estimand, "routes": list(ROUTE_OF_KEY[result.kind]),
                         "confidence_level": opts.get("conf")},
            "descriptives": {"coefficients": coefs, "bootstrap": boot_rec},
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in KEYS}
