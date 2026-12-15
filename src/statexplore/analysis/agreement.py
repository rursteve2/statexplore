"""Rater agreement, ICC and measurement error (v1.6.0 workstream C; requirement family A01-A09).

Binding conventions: docs/v1.6.0/binding/CONTRACTS.md section 3 and ROUTE_ROSTER.csv rows A01-A09; the pinned
estimands, defaults, sample rules and refusal ids are restated in docs/v1.6.0/WS_AGREE_NOTES.md.

Every route is an AnalysisSpec (framework.py) whose R body uses only base R / stats (lme4 for the variance-component
and repeated-measure Bland-Altman routes). Production never calls irr / irrCAC / psych for these statistics: they are
oracle-only (PACKAGE_REGISTER.csv).

Refusals are typed: a stable id (REFUSALS), a visible reason and a supported alternative. Option-level refusals are
raised in Python before R runs (AgreementRefusal, an AnalysisInputError); data-level refusals are raised by the R body
(`sx_ag_refuse`) or recorded by it as a partial refusal (descriptive tables kept, the coefficient refused). `run()` /
`finalize()` turn both into result.status INVALID + result.values["refusal"]. No universal cut-offs are ever printed.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from ..core.schema import AnalysisResult, Status
from ..core.variables import Measure, Role, Storage
from ..rbridge.codegen import level_labels, r_num, r_str, r_vec
from .agreement_r import AGREE_R
from ..extensions.ws_agreement import agreement_defs as AGREEMENT_DEFS
from .framework import CONF, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot

# --------------------------------------------------------------------------------------------- refusal catalogue

@dataclass(frozen=True)
class RefusalDef:
    id: str
    reason: str
    alternative: str
    kind: str = "refusal"      # "refusal" (route refused) | "flag" (warning attached to a result)


REFUSALS: dict[str, RefusalDef] = {rid: RefusalDef(rid, reason, alt, kind)
                                   for rid, (kind, reason, alt) in AGREEMENT_DEFS.items()}

REFUSAL_RE = re.compile(r"\[(a0\d\.[a-z0-9_.]+)\]")


class AgreementRefusal(AnalysisInputError):
    """A typed refusal raised before R runs (option-level or metadata-level)."""

    def __init__(self, refusal_id: str, detail: str = ""):
        self.refusal_id = refusal_id
        self.detail = detail
        r = REFUSALS[refusal_id]
        super().__init__(refusal_text(refusal_id, detail))
        self.reason = r.reason
        self.alternative = r.alternative


def refusal_text(refusal_id: str, detail: str = "") -> str:
    r = REFUSALS[refusal_id]
    return f"[{r.id}] {r.reason}{(' ' + detail) if detail else ''} Alternative: {r.alternative}"


def refusal_record(refusal_id: str, detail: str = "") -> dict[str, str]:
    r = REFUSALS[refusal_id]
    return {"id": r.id, "reason": r.reason, "detail": detail, "alternative": r.alternative, "kind": r.kind}


def _r_refuse(refusal_id: str, detail_r: str = '""') -> str:
    """R expression that stops with the typed refusal (reason + alternative from the catalogue)."""
    r = REFUSALS[refusal_id]
    return (f"sx_ag_refuse({r_str(r.id)}, paste0({r_str(r.reason)}, \" \", {detail_r}, \" Alternative: \", "
            f"{r_str(r.alternative)}))")


# --------------------------------------------------------------------------------------------- categories

def union_categories(ds, names: list[str], ordered: bool) -> tuple[list[Any], list[str], dict[str, list[str | None]]]:
    """Union of the declared category codes of the rater variables, in declared order (first rater's order, then
    codes only other raters declare). Returns (codes, display labels, per variable: the R factor label of each union
    code or None). With `ordered`, every rater's own order must agree with the union order."""
    codes: list[Any] = []
    per: dict[str, list[Any]] = {}
    storages = {ds.var(n).storage for n in names}
    if len(storages) > 1:
        raise AnalysisInputError("The rater variables mix numeric and text category codes; the same category must have "
                                 "the same code in every rater variable (recode first).")
    for n in names:
        lv = ds.levels(n)
        per[n] = lv
        for c in lv:
            if c not in codes:
                codes.append(c)
    if ordered:
        for n in names:
            pos = [codes.index(c) for c in per[n]]
            if pos != sorted(pos):
                raise AnalysisInputError(f"{ds.var(n).display_name} declares a different category order from the other "
                                         "rater variables; declare one common order first.")
    labels_by_var: dict[str, list[str | None]] = {}
    display: list[str] = [""] * len(codes)
    for n in names:
        labs = level_labels(ds, n, per[n])
        m = dict(zip(per[n], labs))
        labels_by_var[n] = [m.get(c) for c in codes]
        for i, c in enumerate(codes):
            if not display[i] and c in m:
                display[i] = ds.level_label(n, c)
    return codes, display, labels_by_var


def _r_chr(items: list[str | None]) -> str:
    return "c(" + ", ".join("NA_character_" if x is None else r_str(x) for x in items) + ")"


def _code_num(c: Any) -> float:
    try:
        return float(c)
    except (TypeError, ValueError):
        raise AnalysisInputError(f"Category code {c!r} is not a number; interval / ratio distances need numeric "
                                 "values.") from None


def _is_ordinal(ds, names: list[str]) -> bool:
    return all(ds.var(n).measure is Measure.ORDINAL or not ds.var(n).is_categorical for n in names)


def _cat_matrix_lines(ctx: Ctx, slot: str, ordered: bool, min_k: int = 1) -> tuple[list[str], list[Any], list[str]]:
    """R lines that build `sx_x` (units x raters matrix of category indices, NA = missing) from all rows of `dat`.
    A single declared category is allowed where the route refuses the degenerate case itself (kappa p_e = 1,
    Krippendorff D_e = 0); weighted / Gwet routes need `min_k` = 2."""
    names = ctx.vars[slot]
    codes, display, labs = union_categories(ctx.ds, names, ordered)
    if len(codes) < min_k:
        raise AnalysisInputError(f"At least {min_k} categories must be declared across the rater variables for this "
                                 "coefficient.")
    L = [f"sx_used <- {r_vec(ctx.aliases(slot))}",
         "sx_raw <- dat[, sx_used, drop = FALSE]",
         f"sx_x <- cbind({', '.join(f'sx_ag_cat(sx_raw[[{j + 1}]], {_r_chr(labs[n])})' for j, n in enumerate(names))})",
         f"sx_K <- {len(codes)}L",
         f"sx_cat_labels <- {r_vec(display)}"]
    return L, codes, display


def _num_matrix_lines(ctx: Ctx, slot: str) -> list[str]:
    """R lines that build numeric `sx_x` (units x raters) from all rows of `dat`: continuous values as they are, numeric
    category codes mapped explicitly from their labels (never factor indexes)."""
    cols = []
    for n in ctx.vars[slot]:
        a = ctx.a(n)
        v = ctx.ds.var(n)
        if v.is_categorical:
            if v.storage is not Storage.NUMERIC:
                raise AnalysisInputError(f"{v.display_name} has text categories; this analysis needs numeric values.")
            lv = ctx.ds.levels(n)
            cols.append(f"{r_vec([float(c) for c in lv])}[sx_ag_cat(dat${a}, {r_vec(level_labels(ctx.ds, n, lv))})]")
        else:
            cols.append(f"as.numeric(dat${a})")
    return [f"sx_used <- {r_vec(ctx.aliases(slot))}",
            f"sx_x <- cbind({', '.join(cols)})"]


def _rater_names_r(ctx: Ctx, slot: str) -> str:
    return r_vec([ctx.ds.var(n).display_name for n in ctx.vars[slot]])


def _boot_opts() -> list[Option]:
    return [Option("bootstrap", "Bootstrap interval (subject resampling)", "bool", True),
            Option("boot_b", "Bootstrap resamples (B)", "int", 2000, min=200, max=20000),
            Option("seed", "Random seed", "int", 1, min=1, max=10**9)]


def _tail(n_used: str, n_excl: str) -> str:
    return f"n_used = {n_used}, n_excluded = {n_excl}"


# ============================================================================================== A01 Cohen kappa

WEIGHTS = [("none", "Unweighted (nominal)"), ("linear", "Linear agreement weights 1 - |i-j|/(K-1)"),
           ("quadratic", "Quadratic agreement weights 1 - (i-j)^2/(K-1)^2"), ("custom", "Custom agreement weights")]


def parse_weights(text: str, K: int) -> list[list[float]]:
    """Custom agreement weights: K rows separated by ';' or new lines, entries by ',' or spaces. Validated (A01
    custom_weights_invalid): K x K, symmetric, diagonal 1, entries in [0, 1]."""
    rows = [r for r in re.split(r"[;\n]+", text or "") if r.strip()]
    try:
        m = [[float(x) for x in re.split(r"[,\s]+", r.strip()) if x] for r in rows]
    except ValueError:
        raise AgreementRefusal("a01.kappa.custom_weights_invalid", "An entry is not a number.") from None
    if len(m) != K or any(len(r) != K for r in m):
        raise AgreementRefusal("a01.kappa.custom_weights_invalid", f"Expected a {K} x {K} matrix.")
    for i in range(K):
        if m[i][i] != 1.0:
            raise AgreementRefusal("a01.kappa.custom_weights_invalid", f"Diagonal entry {i + 1} is not 1.")
        for j in range(K):
            if not (math.isfinite(m[i][j]) and 0.0 <= m[i][j] <= 1.0):
                raise AgreementRefusal("a01.kappa.custom_weights_invalid", f"Entry ({i + 1}, {j + 1}) is outside [0, 1].")
            if m[i][j] != m[j][i]:
                raise AgreementRefusal("a01.kappa.custom_weights_invalid", f"Entries ({i + 1}, {j + 1}) and ({j + 1}, "
                                       f"{i + 1}) differ (not symmetric).")
    return m


def _kappa_check(ds, vars_, opts) -> None:
    names = vars_.get("raters", [])
    w = opts.get("weights", "none")
    if w != "none" and not _is_ordinal(ds, names):
        raise AgreementRefusal("a01.kappa.weights_nominal")
    if w == "custom":
        codes, _d, _l = union_categories(ds, names, True)
        parse_weights(opts.get("custom_weights", ""), len(codes))


def _kappa(ctx: Ctx) -> str:
    w = ctx.opts["weights"]
    L, codes, display = _cat_matrix_lines(ctx, "raters", ordered=w != "none", min_k=1 if w == "none" else 2)
    K = len(codes)
    if w == "custom":
        m = parse_weights(ctx.opts["custom_weights"], K)
        wline = f"sx_w <- matrix({r_vec([x for r in m for x in r])}, {K}, {K}, byrow = TRUE)"
    else:
        wline = f"sx_w <- sx_ag_weights(sx_K, {r_str(w)})"
    route = {"none": "A01.cohen.unweighted", "linear": "A01.cohen.weighted.linear",
             "quadratic": "A01.cohen.weighted.quadratic", "custom": "A01.cohen.weighted.custom"}[w]
    conf = ctx.num("conf")
    boot = bool(ctx.opts["bootstrap"])
    L += [
        "sx_ok <- !is.na(sx_x[, 1]) & !is.na(sx_x[, 2]); sx_nmiss <- sum(!sx_ok)",
        "if (sum(sx_ok) < 2) stop(\"Fewer than 2 subjects have both ratings.\")",
        "sx_a <- sx_x[sx_ok, 1]; sx_b <- sx_x[sx_ok, 2]; sx_n <- length(sx_a)",
        "sx_tab <- sx_ag_tab2(sx_a, sx_b, sx_K)",
        wline,
        "sx_k <- sx_ag_kappa(sx_tab, sx_w)",
        "sx_po_raw <- sum(diag(sx_tab)) / sx_n",
        f"sx_rn <- {_rater_names_r(ctx, 'raters')}",
        "sx_cm <- as.data.frame.matrix(sx_tab); names(sx_cm) <- sx_cat_labels; sx_cm$Total <- rowSums(sx_tab)",
        "sx_cm <- rbind(sx_cm, c(colSums(sx_tab), sx_n)); sx_cmr <- c(sx_cat_labels, \"Total\")",
        "sx_desc <- list(",
        "  sx_table(\"Percent agreement\", data.frame(n_pairs = sx_n, n_agree = sum(diag(sx_tab)), p_o = sx_po_raw,",
        "    percent = 100 * sx_po_raw, n_excluded_incomplete = sx_nmiss),",
        "    notes = paste0(\"Exact agreement over complete pairs (denominator n_pairs = \", sx_n, \"); \", sx_nmiss,",
        "      \" subject(s) with a missing rating excluded and counted, never imputed.\")),",
        "  sx_table(\"Confusion matrix\", sx_cm, row_names = sx_cmr, notes = paste0(\"Rows: \", sx_rn[1], \"; columns: \",",
        "    sx_rn[2], \". Categories are the union of the declared categories in declared order (unobserved categories \",",
        "    \"kept as empty rows / columns).\")))",
        "sx_checks <- character(0)",
        f"if (sx_nmiss > 0) sx_checks <- c(sx_checks, paste0(\"[a01.kappa.missing_pairs] \", sx_nmiss, \" subject(s) "
        f"with one missing rating excluded from the kappa (counted, not imputed).\"))",
        "if (sx_k$degenerate) {",
        f"  sx_result <- list(tables = sx_desc, values = list(agreement = list(route = {r_str(route)}, n = sx_n,",
        "    p_o = sx_po_raw, p_e = sx_k$pe, partial_refusal = \"a01.kappa.degenerate_chance\")), checks = sx_checks,",
        f"    {_tail('sx_n', 'nrow(dat) - sx_n')})",
        "} else {",
        "  sx_z <- sx_ag_zq(" + conf + ")",
        "  sx_ci <- sx_k$kappa + c(-1, 1) * sx_z * sx_k$se",
        "  sx_zt <- if (sx_k$se0 > 0) sx_k$kappa / sx_k$se0 else NA_real_",
        "  sx_p <- if (is.finite(sx_zt)) 2 * stats::pnorm(-abs(sx_zt)) else NA_real_",
    ]
    if boot:
        L += [
            "  sx_bt <- sx_ag_boot(sx_n, " + str(int(ctx.opts["boot_b"])) + "L, " + str(int(ctx.opts["seed"])) +
            "L, function(i) sx_ag_kappa(sx_ag_tab2(sx_a[i], sx_b[i], sx_K), sx_w)$kappa, " + conf + ")",
            "  if (sx_bt$withheld) sx_checks <- c(sx_checks, \"[a01.kappa.unstable_bootstrap] bootstrap interval "
            "withheld (more than 5 % degenerate replicates).\")",
            "  sx_bci <- sx_bt$ci[, 1]; sx_bnote <- sx_ag_boot_note(sx_bt, " + conf + ")",
        ]
    else:
        L += ["  sx_bt <- NULL; sx_bci <- c(NA_real_, NA_real_); sx_bnote <- \"Bootstrap interval not requested.\""]
    wname = {"none": "unweighted", "linear": "linear agreement weights", "quadratic": "quadratic agreement weights",
             "custom": "custom agreement weights (validated)"}[w]
    L += [
        "  sx_kt <- data.frame(statistic = " + r_str("Cohen's kappa (" + wname + ")") + ", n = sx_n, p_o = sx_k$po,",
        "    p_e = sx_k$pe, kappa = sx_k$kappa, se = sx_k$se, ci_low = sx_ci[1], ci_high = sx_ci[2],",
        "    se_null = sx_k$se0, z = sx_zt, p = sx_p, boot_ci_low = sx_bci[1], boot_ci_high = sx_bci[2])",
        "  sx_tabs <- c(sx_desc, list(sx_table(\"Cohen's kappa\", sx_kt, notes = paste0(\"kappa = (p_o - p_e) / (1 - p_e) \",",
        "    \"with agreement weights (p_o, p_e weighted when weights are used). SE: Fleiss, Cohen & Everitt (1969) \",",
        "    \"large-sample non-null variance (Wald \", 100 * " + conf + ", \" % CI); z test against kappa = 0 with the \",",
        "    \"null variance. \", sx_bnote, \" No universal benchmark label is applied: interpret kappa \",",
        "    \"with the prevalence and marginal distributions shown.\"))))",
    ]
    if w != "none":
        L += ["  sx_wt <- as.data.frame(sx_w); names(sx_wt) <- sx_cat_labels",
              "  sx_tabs <- c(sx_tabs, list(sx_table(\"Agreement weights\", sx_wt, row_names = sx_cat_labels, notes = "
              "\"Agreement weights by category position in the declared order (1 = full agreement).\")))"]
    L += [
        "  sx_result <- list(tables = sx_tabs, values = list(agreement = list(route = " + r_str(route) + ", n = sx_n,",
        "    estimate = sx_k$kappa, se = sx_k$se, ci = sx_ci, se_null = sx_k$se0, z = sx_zt, p = sx_p, p_o = sx_k$po,",
        "    p_e = sx_k$pe, boot = if (is.null(sx_bt)) NULL else list(B = sx_bt$B, seed = sx_bt$seed, rng = sx_bt$rng,",
        "    invalid = sx_bt$invalid, withheld = sx_bt$withheld, ci = sx_bci), table = sx_tab, weights = sx_w,",
        "    categories = sx_cat_labels, raters = sx_rn), boot_draws = if (is.null(sx_bt)) NULL else sx_bt$draws[, 1]),",
        f"    checks = sx_checks, {_tail('sx_n', 'nrow(dat) - sx_n')})",
        "}",
    ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A02 Fleiss / Light (+ pairwise matrix)

def _multi_check(ds, vars_, opts) -> None:
    if opts.get("weighted"):
        raise AgreementRefusal("a02.fleiss.weighted")


_PAIRWISE_R = [
    "sx_pairs <- utils::combn(ncol(sx_x), 2)",
    "sx_pw <- do.call(rbind, lapply(seq_len(ncol(sx_pairs)), function(j) { a <- sx_x[, sx_pairs[1, j]]; b <- sx_x[, sx_pairs[2, j]]",
    "  ok <- !is.na(a) & !is.na(b); n <- sum(ok)",
    "  if (n < 1) return(data.frame(rater_1 = sx_rn[sx_pairs[1, j]], rater_2 = sx_rn[sx_pairs[2, j]], n = 0, percent_agreement = NA_real_, kappa = NA_real_))",
    "  t <- sx_ag_tab2(a[ok], b[ok], sx_K); k <- sx_ag_kappa(t, diag(sx_K))",
    "  data.frame(rater_1 = sx_rn[sx_pairs[1, j]], rater_2 = sx_rn[sx_pairs[2, j]], n = n, percent_agreement = 100 * sum(diag(t)) / n,",
    "    kappa = k$kappa) }))",
]


def _multi(ctx: Ctx) -> str:
    L, codes, display = _cat_matrix_lines(ctx, "raters", ordered=False)
    conf = ctx.num("conf")
    method = ctx.opts["method"]
    boot = bool(ctx.opts["bootstrap"])
    B, seed = int(ctx.opts["boot_b"]), int(ctx.opts["seed"])
    L += [
        f"sx_rn <- {_rater_names_r(ctx, 'raters')}",
        "sx_cnt_all <- rowSums(!is.na(sx_x)); sx_none <- sum(sx_cnt_all == 0)",
        "sx_x <- sx_x[sx_cnt_all > 0, , drop = FALSE]; sx_cnt_all <- sx_cnt_all[sx_cnt_all > 0]",
        "if (nrow(sx_x) < 2) stop(\"Fewer than 2 rated subjects.\")",
        *_PAIRWISE_R,
        "sx_pw_tab <- sx_table(\"Pairwise agreement matrix\", sx_pw, notes = \"Per rater pair: subjects rated by both "
        "(n), exact percent agreement and unweighted Cohen's kappa on those subjects (pairwise available data).\")",
        "sx_checks <- character(0)",
    ]
    if method == "fleiss":
        L += [
            "if (length(unique(sx_cnt_all)) > 1) " + _r_refuse("a02.fleiss.varying_raters",
                                                              "paste0(\"Ratings per subject range from \", min(sx_cnt_all), \" to \", max(sx_cnt_all), \".\")"),
            "sx_m <- sx_cnt_all[1]; if (sx_m < 2) stop(\"Fleiss' kappa needs at least 2 ratings per subject.\")",
            "sx_cnt <- sx_ag_counts(sx_x, sx_K); sx_n <- nrow(sx_cnt)",
            "sx_f <- sx_ag_fleiss(sx_cnt)",
            "if (sx_f$degenerate) " + _r_refuse("a02.fleiss.degenerate_chance"),
            "sx_z0 <- sx_f$kappa / sx_f$se0; sx_p <- 2 * stats::pnorm(-abs(sx_z0))",
        ]
        if boot:
            L += [f"sx_bt <- sx_ag_boot(sx_n, {B}L, {seed}L, function(i) sx_ag_fleiss(sx_cnt[i, , drop = FALSE])$kappa, {conf})",
                  "if (sx_bt$withheld) sx_checks <- c(sx_checks, \"[a02.unstable_bootstrap] bootstrap interval withheld.\")",
                  f"sx_bci <- sx_bt$ci[, 1]; sx_bnote <- sx_ag_boot_note(sx_bt, {conf})"]
        else:
            L += ["sx_bt <- NULL; sx_bci <- c(NA_real_, NA_real_); sx_bnote <- \"Bootstrap interval not requested "
                  "(no closed-form non-null variance is used for Fleiss' kappa).\""]
        L += [
            "sx_kt <- data.frame(statistic = \"Fleiss' kappa\", subjects = sx_n, ratings_per_subject = sx_m, P_bar = sx_f$Pbar,",
            "  P_e = sx_f$Pe, kappa = sx_f$kappa, se_null = sx_f$se0, z = sx_z0, p = sx_p, boot_ci_low = sx_bci[1], boot_ci_high = sx_bci[2])",
            "sx_ct <- data.frame(category = sx_cat_labels, proportion = sx_f$pj, kappa = sx_f$kj, se_null = sx_f$sej,",
            "  z = sx_f$kj / sx_f$sej, p = 2 * stats::pnorm(-abs(sx_f$kj / sx_f$sej)))",
            "sx_result <- list(tables = list(",
            "  sx_table(\"Fleiss' kappa\", sx_kt, notes = paste0(\"Fleiss (1971) kappa for \", sx_m, \" ratings per subject \",",
            "    \"(raters need not be the same people). z test: Fleiss, Nee & Landis (1979) null SE. \", sx_bnote,",
            "    \" Fleiss' kappa is not Light's kappa (mean of pairwise Cohen kappas); they are not interchangeable.\",",
            "    if (sx_none > 0) paste0(\" \", sx_none, \" subject(s) without any rating excluded.\") else \"\")),",
            "  sx_table(\"Category-specific kappa (Fleiss)\", sx_ct, notes = paste0(\"kappa_j = 1 - sum_i n_ij (m - n_ij) / (n m (m - 1) p_j q_j); \",",
            "    \"null SE sqrt(2 / (n m (m - 1))); undefined (missing) for a category with proportion 0 or 1.\")),",
            "  sx_pw_tab),",
            "  values = list(agreement = list(route = \"A02.fleiss.fixed_count\", n = sx_n, m = sx_m, estimate = sx_f$kappa,",
            "    se_null = sx_f$se0, z = sx_z0, p = sx_p, P_bar = sx_f$Pbar, P_e = sx_f$Pe, category_kappa = sx_f$kj,",
            "    boot = if (is.null(sx_bt)) NULL else list(B = sx_bt$B, seed = sx_bt$seed, rng = sx_bt$rng, invalid = sx_bt$invalid,",
            "    withheld = sx_bt$withheld, ci = sx_bci), pairwise = sx_pw, categories = sx_cat_labels, raters = sx_rn),",
            "  boot_draws = if (is.null(sx_bt)) NULL else sx_bt$draws[, 1]), checks = sx_checks,",
            f"  {_tail('sx_n', 'nrow(dat) - sx_n')})",
        ]
    else:   # Light
        L += [
            "if (any(sx_cnt_all < ncol(sx_x))) " + _r_refuse("a02.light.not_crossed",
                                                             "paste0(sum(sx_cnt_all < ncol(sx_x)), \" subject(s) lack a rating from at least one rater.\")"),
            "sx_n <- nrow(sx_x)",
            "sx_light <- function(i) { ks <- vapply(seq_len(ncol(sx_pairs)), function(j) sx_ag_kappa(sx_ag_tab2(sx_x[i, sx_pairs[1, j]],",
            "  sx_x[i, sx_pairs[2, j]], sx_K), diag(sx_K))$kappa, numeric(1)); mean(ks) }",
            "sx_L <- sx_light(seq_len(sx_n))",
            "if (!is.finite(sx_L)) " + _r_refuse("a02.fleiss.degenerate_chance", "\"At least one rater pair has chance agreement 1.\""),
        ]
        if boot:
            L += [f"sx_bt <- sx_ag_boot(sx_n, {B}L, {seed}L, sx_light, {conf})",
                  "if (sx_bt$withheld) sx_checks <- c(sx_checks, \"[a02.unstable_bootstrap] bootstrap interval withheld.\")",
                  f"sx_bci <- sx_bt$ci[, 1]; sx_bnote <- sx_ag_boot_note(sx_bt, {conf})"]
        else:
            L += ["sx_bt <- NULL; sx_bci <- c(NA_real_, NA_real_); sx_bnote <- \"Bootstrap interval not requested.\""]
        L += [
            "sx_kt <- data.frame(statistic = \"Light's kappa\", subjects = sx_n, raters = ncol(sx_x), pairs = ncol(sx_pairs),",
            "  kappa = sx_L, boot_ci_low = sx_bci[1], boot_ci_high = sx_bci[2])",
            "sx_result <- list(tables = list(",
            "  sx_table(\"Light's kappa\", sx_kt, notes = paste0(\"Light (1971): unweighted mean of the \", ncol(sx_pairs),",
            "    \" pairwise Cohen kappas over fully crossed raters (every pair n = \", sx_n, \", equal weights). \", sx_bnote,",
            "    \" Light's kappa is not Fleiss' kappa; they are not interchangeable.\")),",
            "  sx_pw_tab),",
            "  values = list(agreement = list(route = \"A02.light.mean_pairwise\", n = sx_n, estimate = sx_L, pairwise = sx_pw,",
            "    boot = if (is.null(sx_bt)) NULL else list(B = sx_bt$B, seed = sx_bt$seed, rng = sx_bt$rng, invalid = sx_bt$invalid,",
            "    withheld = sx_bt$withheld, ci = sx_bci), categories = sx_cat_labels, raters = sx_rn),",
            "  boot_draws = if (is.null(sx_bt)) NULL else sx_bt$draws[, 1]), checks = sx_checks,",
            f"  {_tail('sx_n', 'nrow(dat) - sx_n')})",
        ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A03 Krippendorff / Gwet

def _kripp_check(ds, vars_, opts) -> None:
    names = vars_.get("raters", [])
    coef, metric = opts.get("coefficient"), opts.get("metric")
    if coef == "kripp" and metric in ("circular", "bipolar"):
        raise AgreementRefusal("a03.kripp.distance_unverified")
    if coef == "ac2" and not _is_ordinal(ds, names):
        raise AgreementRefusal("a03.gwet.weights_nominal")
    if coef == "kripp" and metric == "ordinal" and not _is_ordinal(ds, names):
        raise AnalysisInputError("The ordinal distance needs ordered categories; declare the rater variables ordinal.")


def _kripp(ctx: Ctx) -> str:
    coef, metric = ctx.opts["coefficient"], ctx.opts["metric"]
    conf = ctx.num("conf")
    names = ctx.vars["raters"]
    numeric_metric = coef == "kripp" and metric in ("interval", "ratio")
    if numeric_metric:
        L = _num_matrix_lines(ctx, "raters")
        L += ["sx_vals <- sort(unique(as.vector(sx_x[!is.na(sx_x)])))",
              "sx_x <- matrix(match(sx_x, sx_vals), nrow(sx_x)); sx_K <- length(sx_vals)",
              "sx_cat_labels <- format(sx_vals, digits = 15)"]
        if metric == "ratio":
            L += ["if (any(sx_vals < 0)) " + _r_refuse("a03.kripp.ratio_negative")]
    else:
        L, codes, display = _cat_matrix_lines(ctx, "raters", ordered=(coef == "ac2" or metric == "ordinal"),
                                              min_k=1 if coef == "kripp" else 2)
        L += ["sx_vals <- seq_len(sx_K)"]
    L += [f"sx_rn <- {_rater_names_r(ctx, 'raters')}",
          "sx_cnt <- sx_ag_counts(sx_x, sx_K); sx_mu <- rowSums(sx_cnt); sx_none <- sum(sx_mu == 0)",
          "sx_checks <- character(0)"]
    B, seed = int(ctx.opts["boot_b"]), int(ctx.opts["seed"])
    boot = bool(ctx.opts["bootstrap"])
    if coef == "kripp":
        L += [
            "sx_cntp <- sx_cnt[sx_mu >= 2, , drop = FALSE]; sx_n <- nrow(sx_cntp)",
            "if (sx_n < 2) stop(\"Fewer than 2 units with at least 2 ratings (pairable values).\")",
            f"sx_ka <- sx_ag_kripp(sx_cntp, {r_str(metric)}, sx_vals)",
            "if (!(sx_ka$De > 0)) " + _r_refuse("a03.undefined_expected"),
        ]
        if boot:
            L += [f"sx_bt <- sx_ag_boot(sx_n, {B}L, {seed}L, function(i) sx_ag_kripp(sx_cntp[i, , drop = FALSE], "
                  f"{r_str(metric)}, sx_vals)$alpha, {conf})",
                  "if (sx_bt$withheld) sx_checks <- c(sx_checks, \"[a03.unstable_bootstrap] bootstrap interval withheld.\")",
                  f"sx_bci <- sx_bt$ci[, 1]; sx_bnote <- sx_ag_boot_note(sx_bt, {conf})"]
        else:
            L += ["sx_bt <- NULL; sx_bci <- c(NA_real_, NA_real_); sx_bnote <- \"Bootstrap interval not requested.\""]
        route = f"A03.kripp.{metric}"
        L += [
            "sx_kt <- data.frame(statistic = " + r_str(f"Krippendorff's alpha ({metric})") + ", units_pairable = sx_n,",
            "  pairable_values = sx_ka$N, D_o = sx_ka$Do, D_e = sx_ka$De, alpha = sx_ka$alpha, boot_ci_low = sx_bci[1],",
            "  boot_ci_high = sx_bci[2])",
            "sx_co <- as.data.frame(sx_ka$o); names(sx_co) <- sx_cat_labels",
            "sx_result <- list(tables = list(",
            "  sx_table(\"Krippendorff's alpha\", sx_kt, notes = paste0(\"alpha = 1 - D_o / D_e from the coincidence matrix \",",
            "    \"of pairable values (units with >= 2 ratings; each unit's pairs weighted 1 / (m_u - 1)), \", " + r_str(metric) + ",",
            "    \" distance (Krippendorff 2011). \", sum(sx_mu == 1), \" unit(s) with a single rating and \", sx_none,",
            "    \" without any rating drop out. \", sx_bnote, \" Units are resampled, never cells.\")),",
            "  sx_table(\"Coincidence matrix\", sx_co, row_names = sx_cat_labels, notes = paste0(\"o_ck = sum over units of \",",
            "    \"(n_uc n_uk - [c = k] n_uc) / (m_u - 1).\"))),",
            "  values = list(agreement = list(route = " + r_str(route) + ", n = sx_n, estimate = sx_ka$alpha, D_o = sx_ka$Do,",
            "    D_e = sx_ka$De, pairable = sx_ka$N, boot = if (is.null(sx_bt)) NULL else list(B = sx_bt$B, seed = sx_bt$seed,",
            "    rng = sx_bt$rng, invalid = sx_bt$invalid, withheld = sx_bt$withheld, ci = sx_bci), categories = sx_cat_labels,",
            "    raters = sx_rn, coincidence = sx_ka$o),",
            "  boot_draws = if (is.null(sx_bt)) NULL else sx_bt$draws[, 1]), checks = sx_checks,",
            f"  {_tail('sx_n', 'nrow(dat) - sx_n')})",
        ]
    else:
        wt = "none" if coef == "ac1" else ctx.opts["ac2_weights"]
        route = "A03.gwet.ac1" if coef == "ac1" else f"A03.gwet.ac2.{wt}"
        L += [
            "sx_cntg <- sx_cnt[sx_mu >= 1, , drop = FALSE]; sx_n <- nrow(sx_cntg)",
            "if (sum(rowSums(sx_cntg) >= 2) < 1) stop(\"No unit has at least 2 ratings.\")",
            f"sx_w <- sx_ag_weights(sx_K, {r_str(wt)})",
            f"sx_g <- sx_ag_gwet(sx_cntg, sx_w, {conf})",
            "sx_gt <- data.frame(statistic = " + r_str("Gwet's AC1" if coef == "ac1" else f"Gwet's AC2 ({wt} weights)") +
            ", units = sx_n, units_2plus = sx_g$n2, p_a = sx_g$pa, p_e = sx_g$pe,",
            "  coefficient = sx_g$ac, se = sx_g$se, ci_low = sx_g$lo, ci_high = sx_g$hi, t = sx_g$t, df = sx_g$df, p = sx_g$p)",
            "sx_result <- list(tables = list(",
            "  sx_table(\"Gwet's agreement coefficient\", sx_gt, notes = paste0(\"Gwet (2014) multi-rater coefficient with \",",
            "    \"missing ratings (units with >= 1 rating; agreement from units with >= 2). Chance agreement \",",
            "    \"p_e = sum(w) / (q (q - 1)) sum_k pi_k (1 - pi_k), q = \", sx_K, \" declared categories. SE: Gwet (2008) \",",
            "    \"variance conditional on the raters; \", 100 * " + conf + ", \" % interval t(n - 1), upper bound capped at 1 \",",
            "    \"(uncapped: \", format(sx_g$hi_raw, digits = 6), \"); two-sided t test against 0. \", sx_none,",
            "    \" unit(s) without any rating excluded.\"))),",
            "  values = list(agreement = list(route = " + r_str(route) + ", n = sx_n, estimate = sx_g$ac, se = sx_g$se,",
            "    ci = c(sx_g$lo, sx_g$hi), p_a = sx_g$pa, p_e = sx_g$pe, t = sx_g$t, df = sx_g$df, p = sx_g$p, weights = sx_w,",
            "    categories = sx_cat_labels, raters = sx_rn)), checks = sx_checks,",
            f"  {_tail('sx_n', 'nrow(dat) - sx_n')})",
        ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A04 Kendall W

def _kendall(ctx: Ctx) -> str:
    L = _num_matrix_lines(ctx, "raters")
    L += [
        f"sx_rn <- {_rater_names_r(ctx, 'raters')}",
        "sx_cnt_all <- rowSums(!is.na(sx_x)); sx_none <- sum(sx_cnt_all == 0)",
        "sx_x <- sx_x[sx_cnt_all > 0, , drop = FALSE]",
        "if (any(is.na(sx_x))) " + _r_refuse("a04.kendall.incomplete",
                                            "paste0(sum(rowSums(is.na(sx_x)) > 0), \" subject(s) have an incomplete ranking.\")"),
        "if (nrow(sx_x) < 2) stop(\"Kendall's W needs at least 2 subjects.\")",
        "sx_kw <- sx_ag_kendall(sx_x)",
        "if (!(sx_kw$den > 0)) " + _r_refuse("a04.kendall.all_tied"),
        "sx_chi <- sx_kw$m * (sx_kw$n - 1) * sx_kw$W; sx_p <- stats::pchisq(sx_chi, sx_kw$n - 1, lower.tail = FALSE)",
        "sx_kt <- data.frame(statistic = \"Kendall's W\", subjects = sx_kw$n, raters = sx_kw$m, W = sx_kw$W,",
        "  W_uncorrected = sx_kw$W_uncorrected, tie_correction_T = sx_kw$T, chi_square = sx_chi, df = sx_kw$n - 1, p = sx_p)",
        "sx_rk <- apply(sx_x, 2, rank); sx_rs <- data.frame(subject_row = seq_len(nrow(sx_rk)), rank_sum = rowSums(sx_rk))",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Kendall's W\", sx_kt, notes = paste0(\"W = 12 S / (m^2 (n^3 - n) - m T), T = sum over raters of \",",
        "    \"sum(t^3 - t) over tie groups (average ranks within each rater; scores are ranked within rater). Test: \",",
        "    \"chi-square = m (n - 1) W, df n - 1. W_uncorrected omits T (equal to W without ties). \",",
        "    if (sx_none > 0) paste0(sx_none, \" subject(s) without any ranking excluded.\") else \"\")),",
        "  sx_table(\"Rank sums\", sx_rs, notes = \"Sum of the within-rater ranks per subject (analysed rows in order).\")),",
        "  values = list(agreement = list(route = if (sx_kw$T > 0) \"A04.kendall_w.tie_corrected\" else \"A04.kendall_w.no_ties\",",
        "    n = sx_kw$n, m = sx_kw$m, estimate = sx_kw$W, W_uncorrected = sx_kw$W_uncorrected, T = sx_kw$T,",
        "    chi_square = sx_chi, df = sx_kw$n - 1, p = sx_p, raters = sx_rn)),",
        f"  {_tail('sx_kw$n', 'nrow(dat) - sx_kw$n')})",
    ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A05 ICC (ANOVA)

ICC_FORMS = [("oneway", "agreement"), ("twoway", "agreement"), ("twoway", "consistency")]


def icc_label(model: str, typ: str, unit: str, universe: str) -> str:
    """Explicit McGraw & Wong (1996) / Shrout & Fleiss (1979) label of one ICC form."""
    k = "1" if unit == "single" else "k"
    if model == "oneway":
        return (f"ICC({k}) one-way random, absolute agreement, {unit} measure [McGraw & Wong ICC({k}); Shrout & Fleiss "
                f"ICC(1,{k})]: raters differ per subject (random)")
    letter = "A" if typ == "agreement" else "C"
    sf = {"random": f"ICC(2,{k})" if typ == "agreement" else "no Shrout & Fleiss equivalent",
          "fixed": f"ICC(3,{k})" if typ == "consistency" else "no Shrout & Fleiss equivalent"}[universe]
    uni = ("random raters (generalise to the rater population)" if universe == "random"
           else "fixed raters (these raters only)")
    return (f"ICC({letter},{k}) two-way {'random' if universe == 'random' else 'mixed'}, "
            f"{'absolute agreement' if typ == 'agreement' else 'consistency'}, {unit} measure [McGraw & Wong "
            f"ICC({letter},{k}); Shrout & Fleiss {sf}]: {uni}")


def _icc_check(ds, vars_, opts) -> None:
    model, typ = opts.get("model"), opts.get("type")
    if model == "oneway" and typ == "consistency":
        raise AgreementRefusal("a05.icc.oneway_consistency")
    if model == "twoway" and opts.get("universe") == "undeclared":
        raise AgreementRefusal("a05.icc.ambiguous_universe")
    if model == "oneway" and opts.get("universe") == "fixed":
        raise AnalysisInputError("A one-way ICC treats the raters of each subject as random; 'fixed raters' needs a "
                                 "two-way model.")


def _icc(ctx: Ctx) -> str:
    model, typ, unit, uni = ctx.opts["model"], ctx.opts["type"], ctx.opts["unit"], ctx.opts["universe"]
    if model == "oneway":
        typ, uni = "agreement", "random"
    conf = ctx.num("conf")
    occ = ctx.opts["design"] == "occasions"
    route = (f"A05.icc.oneway_random.agreement.{unit}" if model == "oneway"
             else f"A05.icc.twoway_{'random' if uni == 'random' else 'mixed'}.{typ}.{unit}")
    if occ:
        route = f"A06.test_retest.{typ}"
    lab = icc_label(model, typ, unit, uni)
    L = _num_matrix_lines(ctx, "raters")
    forms = []
    for m_, t_ in ICC_FORMS:
        for u_ in ("single", "average"):
            unis = ("random",) if m_ == "oneway" else ("random", "fixed")
            for un_ in unis:
                forms.append((m_, t_, u_, un_))
    L += [
        f"sx_rn <- {_rater_names_r(ctx, 'raters')}",
        "sx_cnt_all <- rowSums(!is.na(sx_x)); sx_none <- sum(sx_cnt_all == 0)",
        "sx_x <- sx_x[sx_cnt_all > 0, , drop = FALSE]",
        "if (any(is.na(sx_x))) " + _r_refuse("a05.icc.unbalanced",
                                            "paste0(sum(rowSums(is.na(sx_x)) > 0), \" subject(s) lack at least one rating.\")"),
        "if (nrow(sx_x) < 2) stop(\"The ICC needs at least 2 subjects.\")",
        "sx_ms <- sx_ag_ms(sx_x)",
        "if (sx_ms$MSR == 0 && sx_ms$MSC == 0 && sx_ms$MSE == 0) " + _r_refuse("a05.icc.zero_variance"),
        f"sx_i <- sx_ag_icc_form(sx_ms, {r_str(model)}, {r_str(typ)}, {r_str(unit)}, {conf})",
        "sx_checks <- character(0)",
        "if (is.finite(sx_i$estimate) && sx_i$estimate < 0) sx_checks <- c(sx_checks, paste0(\"[a05.icc.negative] the \",",
        "  \"ICC estimate is negative (\", format(sx_i$estimate, digits = 4), \"); reported as computed, not truncated.\"))",
        "if (!is.finite(sx_i$lo)) sx_checks <- c(sx_checks, paste0(\"The confidence interval is not computable for this table \"",
        "  , \"(a zero error mean square or an estimate of 1); it is shown as missing.\"))",
        "sx_all <- do.call(rbind, lapply(list(" + ", ".join(
            f"c({r_str(a)}, {r_str(b)}, {r_str(c)}, {r_str(d)}, {r_str(icc_label(a, b, c, d))})" for a, b, c, d in forms) +
        "), function(f) { r <- sx_ag_icc_form(sx_ms, f[1], f[2], f[3], " + conf + ")",
        "  data.frame(form = f[5], estimate = r$estimate, ci_low = r$lo, ci_high = r$hi, F = r$F, df1 = r$df1, df2 = r$df2,",
        "    p = r$p, ci_method = r$ci_method) }))",
        "sx_mst <- data.frame(source = c(\"Subjects (rows)\", \"Raters (columns)\", \"Residual (two-way)\", \"Within subjects (one-way)\"),",
        "  SS = c(sx_ms$SSR, sx_ms$SSC, sx_ms$SSE, sx_ms$SSW), df = c(sx_ms$n - 1, sx_ms$k - 1, (sx_ms$n - 1) * (sx_ms$k - 1),",
        "  sx_ms$n * (sx_ms$k - 1)), MS = c(sx_ms$MSR, sx_ms$MSC, sx_ms$MSE, sx_ms$MSW))",
        "sx_it <- data.frame(icc = " + r_str(lab) + ", subjects = sx_ms$n, raters = sx_ms$k, estimate = sx_i$estimate,",
        "  ci_low = sx_i$lo, ci_high = sx_i$hi, ci_method = sx_i$ci_method, F = sx_i$F, df1 = sx_i$df1, df2 = sx_i$df2, p = sx_i$p)",
        "sx_tabs <- list(",
        "  sx_table(\"Intraclass correlation\", sx_it, notes = paste0(\"Balanced complete subjects x \", " +
        r_str("occasions" if occ else "raters") + ", \" table (n = \", sx_ms$n, \", k = \", sx_ms$k, \"). \", sx_i$ci_method,",
        "    \", \", 100 * " + conf + ", \" %; F test of ICC = 0. Negative estimates are kept as computed. No universal \",",
        "    \"cut-off (e.g. 0.75) is applied: reliability depends on the sample, the construct and the intended use.\",",
        "    if (sx_none > 0) paste0(\" \", sx_none, \" row(s) without any rating excluded.\") else \"\")),",
        "  sx_table(\"ANOVA mean squares\", sx_mst, notes = paste0(\"Two-way subjects x raters ANOVA without interaction (residual = \",",
        "    \"interaction + error); one-way within-subject MS pools rater and residual variation.\")),",
        "  sx_table(\"All ICC forms (same data)\", sx_all, notes = paste0(\"Every McGraw & Wong form on the same table, so agreement \",",
        "    \"and consistency (rater offsets) can be compared. Random and mixed two-way forms share point formulas; their \",",
        "    \"labels state the rater universe.\")))",
    ]
    if occ:
        L += [
            "sx_occ <- data.frame(occasion = sx_rn, mean = colMeans(sx_x), sd = apply(sx_x, 2, stats::sd))",
            "sx_occ$shift_from_first <- sx_occ$mean - sx_occ$mean[1]",
            "sx_sh <- lapply(seq_len(ncol(sx_x))[-1], function(j) { d <- sx_x[, j] - sx_x[, 1]; tt <- stats::t.test(d, conf.level = " + conf + ")",
            "  c(lo = tt$conf.int[1], hi = tt$conf.int[2], p = tt$p.value) })",
            "sx_occ$shift_ci_low <- c(NA_real_, vapply(sx_sh, function(s) s[[\"lo\"]], numeric(1)))",
            "sx_occ$shift_ci_high <- c(NA_real_, vapply(sx_sh, function(s) s[[\"hi\"]], numeric(1)))",
            "sx_occ$shift_p <- c(NA_real_, vapply(sx_sh, function(s) s[[\"p\"]], numeric(1)))",
            "sx_tabs <- c(sx_tabs, list(sx_table(\"Occasion means (practice / order shift)\", sx_occ, notes = paste0(\"Same \",",
            "  \"subjects on fixed occasions in the stated time order. Mean shift = occasion mean minus first occasion; paired \",",
            "  \"t interval and test on the same subjects. A systematic shift lowers absolute agreement but not consistency.\"))))",
        ]
    L += [
        "sx_result <- list(tables = sx_tabs, values = list(agreement = list(route = " + r_str(route) + ", label = " + r_str(lab) + ",",
        "  model = " + r_str(model) + ", type = " + r_str(typ) + ", unit = " + r_str(unit) + ", universe = " + r_str(uni) + ",",
        "  n = sx_ms$n, k = sx_ms$k, estimate = sx_i$estimate, ci = c(sx_i$lo, sx_i$hi), ci_method = sx_i$ci_method,",
        "  F = sx_i$F, df1 = sx_i$df1, df2 = sx_i$df2, p = sx_i$p, ms = sx_ms[c(\"MSR\", \"MSC\", \"MSE\", \"MSW\")],",
        "  all_forms = sx_all, raters = sx_rn, matrix = sx_x)), checks = sx_checks,",
        f"  {_tail('sx_ms$n', 'nrow(dat) - sx_ms$n')})",
    ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A06 ICC from variance components

def _icc_vc_check(ds, vars_, opts) -> None:
    design, typ = opts.get("design"), opts.get("type")
    if design == "oneway" and typ == "consistency":
        raise AgreementRefusal("a05.icc.oneway_consistency")
    if design == "fixed_raters" and typ == "agreement":
        raise AnalysisInputError("With fixed raters the variance-component ICC is the consistency form (rater means are "
                                 "fixed effects); choose 'consistency' or random crossed raters.")


def _icc_vc(ctx: Ctx) -> str:
    design, typ, unit = ctx.opts["design"], ctx.opts["type"], ctx.opts["unit"]
    conf = ctx.num("conf")
    B, seed = int(ctx.opts["boot_b"]), int(ctx.opts["seed"])
    y, s, r = ctx.one("score"), ctx.one("id"), ctx.one("rater")
    occ = ctx.opts["occasions"]
    if design == "oneway":
        route, form = "A06.icc.vc.oneway.unbalanced", "y ~ 1 + (1 | s)"
        est = "v[\"s\"] / (v[\"s\"] + v[\"e\"] / kk)"
        name = "ICC_vc(1)" if unit == "single" else "ICC_vc(k)"
    elif design == "crossed":
        route = f"A06.icc.vc.twoway_crossed.{typ}"
        form = "y ~ 1 + (1 | s) + (1 | r)"
        est = ("v[\"s\"] / (v[\"s\"] + (v[\"r\"] + v[\"e\"]) / kk)" if typ == "agreement"
               else "v[\"s\"] / (v[\"s\"] + v[\"e\"] / kk)")
        name = f"ICC_vc({'A' if typ == 'agreement' else 'C'},{'1' if unit == 'single' else 'k'})"
    else:
        route, form = "A06.icc.vc.fixed_raters", "y ~ r + (1 | s)"
        est = "v[\"s\"] / (v[\"s\"] + v[\"e\"] / kk)"
        name = f"ICC_vc(C,{'1' if unit == 'single' else 'k'}) fixed raters"
    if occ:
        route = f"A06.test_retest.{typ}"
    lab = (f"{name}: REML variance components, unbalanced design ({'one-way, subjects random' if design == 'oneway' else 'crossed subjects x raters, both random' if design == 'crossed' else 'raters fixed effects, subjects random'}"
           f"; {'absolute agreement' if typ == 'agreement' else 'consistency'}, {unit} measure)")
    L = [
        f"sx_used <- {r_vec([y, s, r])}",
        f"sx_vd <- data.frame(y = as.numeric(dat${y}), s = dat${s}, r = dat${r})",
        "sx_n0 <- nrow(sx_vd); sx_vd <- sx_vd[stats::complete.cases(sx_vd), , drop = FALSE]",
        "sx_vd$s <- factor(as.character(sx_vd$s)); sx_vd$r <- factor(as.character(sx_vd$r))",
        "sx_ns <- nlevels(sx_vd$s); sx_nr <- nlevels(sx_vd$r); sx_ki <- as.numeric(table(sx_vd$s))",
        "if (sx_ns < 3) stop(\"The variance-component ICC needs at least 3 subjects.\")",
        "if (any(duplicated(sx_vd[, c(\"s\", \"r\")]))) stop(\"A subject has more than one rating from the same rater; one rating per subject x rater is required.\")",
    ]
    if design != "oneway":
        L += [
            "sx_comp <- function(d) { g <- c(paste0(\"s:\", d$s), paste0(\"r:\", d$r)); e1 <- paste0(\"s:\", d$s); e2 <- paste0(\"r:\", d$r)",
            "  nodes <- unique(g); lab <- stats::setNames(seq_along(nodes), nodes)",
            "  repeat { ch <- FALSE; for (i in seq_along(e1)) { a <- lab[e1[i]]; b <- lab[e2[i]]; if (a != b) { m <- min(a, b);",
            "    lab[lab == max(a, b)] <- m; ch <- TRUE } }; if (!ch) break }",
            "  length(unique(lab)) }",
            "sx_ncomp <- sx_comp(sx_vd)",
            "if (sx_ncomp > 1) " + _r_refuse("a06.icc.vc.disconnected",
                                            "paste0(\"The design splits into \", sx_ncomp, \" disconnected blocks.\")"),
        ]
    if unit == "average":
        L += ["if (length(unique(sx_ki)) > 1) " + _r_refuse("a06.icc.vc.average_unbalanced",
                                                           "paste0(\"Ratings per subject range from \", min(sx_ki), \" to \", max(sx_ki), \".\")"),
              "sx_kk <- sx_ki[1]"]
    else:
        L += ["sx_kk <- 1"]
    L += [
        f"sx_fit <- lme4::lmer({form}, data = sx_vd, REML = TRUE)",
        "sx_vcf <- function(m) { vc <- as.data.frame(lme4::VarCorr(m)); v <- c(s = vc$vcov[vc$grp == \"s\"],",
        "  r = if (any(vc$grp == \"r\")) vc$vcov[vc$grp == \"r\"] else 0, e = vc$vcov[vc$grp == \"Residual\"]); v }",
        f"sx_icc_of <- function(m) {{ v <- sx_vcf(m); kk <- sx_kk; unname({est}) }}",
        "sx_v <- sx_vcf(sx_fit); sx_est <- sx_icc_of(sx_fit)",
        "sx_sing <- lme4::isSingular(sx_fit)",
        "sx_conv <- sx_ag_conv(sx_fit)",
        "sx_checks <- character(0)",
        "if (sx_sing) sx_checks <- c(sx_checks, paste0(\"[a06.icc.vc.singular] singular REML fit: a variance component is on its \"",
        "  , \"boundary (0); the estimate is reported on the boundary.\"))",
        "if (length(sx_conv)) sx_checks <- c(sx_checks, paste0(\"lme4 convergence message: \", paste(sx_conv, collapse = \"; \")))",
        "set.seed(" + str(seed) + ", kind = \"L'Ecuyer-CMRG\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
        "sx_bfun <- function(m) { if (length(sx_ag_conv(m))) return(NA_real_); sx_icc_of(m) }",
        f"sx_bm <- suppressWarnings(lme4::bootMer(sx_fit, sx_bfun, nsim = {B}L, type = \"parametric\", use.u = FALSE))",
        "sx_bd <- as.numeric(sx_bm$t); sx_bok <- is.finite(sx_bd); sx_binv <- sum(!sx_bok)",
        f"sx_bwh <- sx_binv > 0.05 * {B}",
        f"sx_bci <- if (sx_bwh) c(NA_real_, NA_real_) else unname(stats::quantile(sx_bd[sx_bok], c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), type = 7))",
        "if (sx_bwh) sx_checks <- c(sx_checks, \"[a06.icc.vc.unstable_bootstrap] bootstrap interval withheld.\")",
        "sx_vt <- data.frame(component = c(\"Subjects\", if (" + ("TRUE" if design == "crossed" else "FALSE") + ") \"Raters\", \"Residual\"),",
        "  variance = c(sx_v[\"s\"], if (" + ("TRUE" if design == "crossed" else "FALSE") + ") sx_v[\"r\"], sx_v[\"e\"]))",
        "sx_vt$sd <- sqrt(sx_vt$variance)",
        "sx_it <- data.frame(icc = " + r_str(lab) + ", subjects = sx_ns, raters = sx_nr, ratings = nrow(sx_vd),",
        "  estimate = sx_est, boot_ci_low = sx_bci[1], boot_ci_high = sx_bci[2], singular = sx_sing, REML = as.numeric(lme4::REMLcrit(sx_fit)))",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Intraclass correlation (variance components)\", sx_it, notes = paste0(\"lme4::lmer REML, \", " + r_str(form) + ",",
        "    \". Estimand named separately from the ANOVA ICC (it equals the ANOVA form only for balanced complete data, \",",
        "    \"where REML variance components equal the ANOVA estimates when they are positive). CI: parametric bootstrap \",",
        f"    \"(lme4::bootMer, use.u = FALSE), B = {B}, seed {seed}, RNG \", paste(RNGkind(), collapse = \" / \"), \", percentile; \",",
        "    sx_binv, \" failed / non-converged refit(s) counted and excluded\", if (sx_bwh) \"; interval WITHHELD\" else \"\", \". \",",
        "    \"Ratings per subject: \", min(sx_ki), \" to \", max(sx_ki), \". \", sx_n0 - nrow(sx_vd), \" row(s) with a missing value excluded. \",",
        "    \"No universal cut-off is applied.\")),",
        "  sx_table(\"Variance components (REML)\", sx_vt, notes = \"REML estimates; a boundary 0 is reported as such.\")),",
        "  values = list(agreement = list(route = " + r_str(route) + ", label = " + r_str(lab) + ", estimate = sx_est,",
        "    variances = as.list(sx_v), ci = sx_bci, B = " + str(B) + ", seed = " + str(seed) + ", invalid = sx_binv,",
        "    withheld = sx_bwh, singular = sx_sing, n = sx_ns, raters = sx_nr, k_per_subject = sx_ki,",
        "    reml = as.numeric(lme4::REMLcrit(sx_fit))), boot_draws = sx_bd), checks = sx_checks,",
        f"  {_tail('sx_ns', 'NA_real_')})",
    ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A07 Bland-Altman

def _id_repeats(ds, vars_: dict[str, list[str]], used: list[str]) -> tuple[str, int, int] | None:
    """(ID variable, analysed rows, distinct IDs) when a declared subject slot or the dataset's ID variable repeats."""
    ids = list(vars_.get("id", [])) or [v.name for v in ds.variables.values() if v.role is Role.ID][:1]
    if not ids:
        return None
    frame = ds.analysis_frame(list(dict.fromkeys(used + ids[:1]))).dropna(subset=used)
    n_rows, n_ids = len(frame), frame[ids[0]].nunique()
    return (ids[0], n_rows, n_ids) if n_ids < n_rows else None


def _ba_preflight(ds, vars_, opts) -> None:
    used = vars_.get("method_a", []) + vars_.get("method_b", [])
    rep = _id_repeats(ds, vars_, used)
    if rep:
        raise AgreementRefusal("a07.ba.repeated_rows", f"{rep[1]} analysed rows come from {rep[2]} subjects "
                                                       f"({ds.var(rep[0]).display_name}).")


def _ba(ctx: Ctx) -> str:
    a, b = ctx.one("method_a"), ctx.one("method_b")
    conf, level = ctx.num("conf"), ctx.num("loa_level")
    scale, loa_ci = ctx.opts["scale"], ctx.opts["loa_ci"]
    na, nb = ctx.ds.var(ctx.vars["method_a"][0]).display_name, ctx.ds.var(ctx.vars["method_b"][0]).display_name
    L = [
        f"sx_used <- {r_vec([a, b])}",
        "sx_d <- sx_complete(dat, sx_used)",
        f"sx_A <- as.numeric(sx_d${a}); sx_B <- as.numeric(sx_d${b}); sx_n <- length(sx_A)",
        "if (sx_n < 3) stop(\"Bland-Altman analysis needs at least 3 complete pairs.\")",
    ]
    if scale == "log_ratio":
        L += ["if (any(sx_A <= 0 | sx_B <= 0)) " + _r_refuse("a07.ba.log_nonpositive",
                                                            "paste0(sum(sx_A <= 0 | sx_B <= 0), \" pair(s) contain a value <= 0.\")"),
              "sx_dd <- log(sx_B) - log(sx_A); sx_m <- (sx_A + sx_B) / 2"]
        route = "A07.ba.log_ratio"
    else:
        L += ["sx_dd <- sx_B - sx_A; sx_m <- (sx_A + sx_B) / 2"]
        route = "A07.ba.bias_loa"
    L += [
        "if (stats::sd(sx_dd) == 0) stop(\"All differences are identical (SD 0): the limits of agreement coincide with the bias; nothing to estimate.\")",
        f"sx_ba <- sx_ag_ba(sx_dd, {level}, {conf}, {r_str(loa_ci)})",
        f"sx_pb <- sx_ag_slope(sx_dd, sx_m, {conf}); sx_hs <- sx_ag_slope(abs(sx_dd), sx_m, {conf}); sx_sw <- sx_shapiro(sx_dd)",
        "sx_lab <- " + r_str(f"{nb} - {na}") + "",
        "sx_bt <- data.frame(quantity = c(\"Bias (mean difference)\", \"Lower limit of agreement\", \"Upper limit of agreement\"),",
        "  estimate = c(sx_ba$bias, sx_ba$lower, sx_ba$upper), ci_low = c(sx_ba$bias_ci[1], sx_ba$lower_ci[1], sx_ba$upper_ci[1]),",
        "  ci_high = c(sx_ba$bias_ci[2], sx_ba$lower_ci[2], sx_ba$upper_ci[2]))",
        "sx_sd <- data.frame(n = sx_n, mean_difference = sx_ba$bias, sd_difference = sx_ba$sd, z = sx_ba$z,",
        f"  loa_level = {level}, ci_level = {conf})",
        "sx_dg <- data.frame(diagnostic = c(\"Proportional bias: difference on pair mean\", \"Heteroscedasticity: |difference| on pair mean\"),",
        "  intercept = c(sx_pb[[\"intercept\"]], sx_hs[[\"intercept\"]]), slope = c(sx_pb[[\"slope\"]], sx_hs[[\"slope\"]]),",
        "  se = c(sx_pb[[\"se\"]], sx_hs[[\"se\"]]), ci_low = c(sx_pb[[\"lo\"]], sx_hs[[\"lo\"]]), ci_high = c(sx_pb[[\"hi\"]], sx_hs[[\"hi\"]]),",
        "  p = c(sx_pb[[\"p\"]], sx_hs[[\"p\"]]))",
        "sx_nt <- data.frame(test = \"Shapiro-Wilk on the differences\", W = sx_sw[[\"W\"]], p = sx_sw[[\"p\"]])",
        "sx_scale_note <- " + (r_str("Differences on the natural-log scale: d = log(B) - log(A). ") if scale == "log_ratio" else r_str("")) + "",
        "sx_tabs <- list(",
        "  sx_table(\"Bland-Altman summary\", sx_sd, notes = paste0(\"Difference direction: d = \", sx_lab, \" (B - A, as declared); \",",
        "    \"x-axis = pair mean (A + B) / 2. \", sx_scale_note, \"Limits = bias +/- z SD(d), z = \", format(sx_ba$z, digits = 6), \".\")),",
        "  sx_table(\"Bias and limits of agreement\", sx_bt, notes = paste0(\"CI of the bias: t, df n - 1. CI of each limit: \",",
        "    sx_ba$loa_method, \". The limits and their confidence intervals are different quantities.\")),",
        "  sx_table(\"Bland-Altman diagnostics\", sx_dg, notes = paste0(\"Regression diagnostics only (OLS, t intervals); no automatic \",",
        "    \"correction is applied. Regression-based limits are produced only when chosen explicitly.\")),",
        "  sx_table(\"Normality of differences\", sx_nt, notes = \"Descriptive check (stats::shapiro.test, 3 <= n <= 5000); see the Q-Q plot.\"))",
    ]
    if scale == "log_ratio":
        L += [
            "sx_rt <- data.frame(quantity = c(\"Geometric mean ratio B/A\", \"Lower ratio limit\", \"Upper ratio limit\"),",
            "  ratio = exp(sx_bt$estimate), ci_low = exp(sx_bt$ci_low), ci_high = exp(sx_bt$ci_high))",
            "sx_tabs <- c(sx_tabs, list(sx_table(\"Ratio limits (back-transformed)\", sx_rt, notes = paste0(\"exp() of the log-scale \"",
            "  , \"bias, limits and their CIs: ratios B / A (1 = no difference).\"))))",
        ]
    if ctx.opts["regression_loa"]:
        L += [
            "sx_f1 <- stats::lm(sx_dd ~ sx_m); sx_res <- abs(stats::residuals(sx_f1)); sx_f2 <- stats::lm(sx_res ~ sx_m)",
            "sx_c <- sqrt(pi / 2) * sx_ba$z",
            "sx_mq <- stats::quantile(sx_m, c(0, 0.25, 0.5, 0.75, 1), names = FALSE, type = 7)",
            "sx_bm <- stats::coef(sx_f1)[1] + stats::coef(sx_f1)[2] * sx_mq; sx_sm <- stats::coef(sx_f2)[1] + stats::coef(sx_f2)[2] * sx_mq",
            "sx_rl <- data.frame(pair_mean = sx_mq, bias = sx_bm, lower = sx_bm - sx_c * sx_sm, upper = sx_bm + sx_c * sx_sm)",
            "sx_tabs <- c(sx_tabs, list(sx_table(\"Regression-based limits of agreement\", sx_rl, notes = paste0(\"Bland & Altman \",",
            "  \"(1999) section 3.2, chosen explicitly: bias(m) = b0 + b1 m; |residual| regressed on m; limits = bias(m) +/- z \",",
            "  \"sqrt(pi / 2) (c0 + c1 m). b = (\", format(stats::coef(sx_f1)[1], digits = 6), \", \", format(stats::coef(sx_f1)[2], digits = 6),",
            "  \"); c = (\", format(stats::coef(sx_f2)[1], digits = 6), \", \", format(stats::coef(sx_f2)[2], digits = 6), \"). Shown at \",",
            "  \"the minimum, quartiles and maximum of the pair means.\"))))",
            "sx_reg <- list(b = unname(stats::coef(sx_f1)), c = unname(stats::coef(sx_f2)))",
        ]
    else:
        L += ["sx_reg <- NULL"]
    L += [
        "sx_result <- list(tables = sx_tabs, values = list(agreement = list(route = " + r_str(route) + ", n = sx_n,",
        "  direction = sx_lab, scale = " + r_str(scale) + ", bias = sx_ba$bias, sd = sx_ba$sd, z = sx_ba$z, lower = sx_ba$lower,",
        "  upper = sx_ba$upper, bias_ci = sx_ba$bias_ci, lower_ci = sx_ba$lower_ci, upper_ci = sx_ba$upper_ci,",
        "  loa_method = " + r_str(loa_ci) + ", proportional = as.list(sx_pb), heteroscedasticity = as.list(sx_hs),",
        "  shapiro = as.list(sx_sw), regression_loa = sx_reg, mean = sx_m, difference = sx_dd)),",
        f"  {_tail('sx_n', 'nrow(dat) - sx_n')})",
    ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A08 repeated Bland-Altman

def _bar_check(ds, vars_, opts) -> None:
    if opts.get("future_target") == "undeclared":
        raise AgreementRefusal("a08.ba.target_undeclared")
    if opts.get("method") in ("true_varies", "lmm") and not opts.get("paired"):
        raise AgreementRefusal("a08.ba.unpaired_replicates")


def _ba_repeated(ctx: Ctx) -> str:
    s, a, b = ctx.one("id"), ctx.one("method_a"), ctx.one("method_b")
    method = ctx.opts["method"]
    conf, level = ctx.num("conf"), ctx.num("loa_level")
    B, seed = int(ctx.opts["boot_b"]), int(ctx.opts["seed"])
    na, nb = ctx.ds.var(ctx.vars["method_a"][0]).display_name, ctx.ds.var(ctx.vars["method_b"][0]).display_name
    L = [
        f"sx_used <- {r_vec([s, a, b])}",
        f"sx_rd <- data.frame(s = as.character(dat${s}), A = as.numeric(dat${a}), B = as.numeric(dat${b}))",
        "sx_n0 <- nrow(sx_rd); sx_rd <- sx_rd[!is.na(sx_rd$s), , drop = FALSE]",
        f"sx_z <- sx_ag_zq({level})",
    ]
    if method == "true_constant":
        route = "A08.ba.repeated.true_constant"
        L += [
            "sx_rd <- sx_rd[!(is.na(sx_rd$A) & is.na(sx_rd$B)), , drop = FALSE]",
            "sx_subj <- sort(unique(sx_rd$s[!is.na(sx_rd$A)])); sx_subj <- intersect(sx_subj, unique(sx_rd$s[!is.na(sx_rd$B)]))",
            "sx_rd <- sx_rd[sx_rd$s %in% sx_subj, , drop = FALSE]",
            "sx_stat <- function(ids) {   # ids: subject labels (a bootstrap may repeat them)",
            "  pieces <- lapply(seq_along(ids), function(j) { r <- sx_rd[sx_rd$s == ids[j], , drop = FALSE]; r$u <- j; r })",
            "  d <- do.call(rbind, pieces)",
            "  xa <- d[!is.na(d$A), ]; xb <- d[!is.na(d$B), ]",
            "  ma <- tapply(xa$A, xa$u, mean); mb <- tapply(xb$B, xb$u, mean); na <- tapply(xa$A, xa$u, length); nb <- tapply(xb$B, xb$u, length)",
            "  n <- length(ids); dbar <- as.numeric(mb[as.character(seq_len(n))] - ma[as.character(seq_len(n))])",
            "  swa <- sum((xa$A - ma[as.character(xa$u)])^2) / (nrow(xa) - n); swb <- sum((xb$B - mb[as.character(xb$u)])^2) / (nrow(xb) - n)",
            "  if (!is.finite(swa)) swa <- 0; if (!is.finite(swb)) swb <- 0",
            "  ha <- mean(1 / na); hb <- mean(1 / nb)",
            "  v <- stats::var(dbar) + (1 - ha) * swa + (1 - hb) * swb",
            "  bias <- mean(dbar); sdv <- sqrt(v)",
            "  c(bias = bias, lower = bias - sx_z * sdv, upper = bias + sx_z * sdv, sd = sdv, var_dbar = stats::var(dbar), sw_a = swa, sw_b = swb, ha = ha, hb = hb, n = n) }",
            "sx_n <- length(sx_subj); if (sx_n < 3) stop(\"At least 3 subjects with both methods are needed.\")",
            "sx_est <- sx_stat(sx_subj)",
            "sx_decomp <- data.frame(component = c(\"Variance of subject mean differences\", \"Within-subject variance, method A\",",
            "  \"Within-subject variance, method B\", \"Mean 1/m (A)\", \"Mean 1/m (B)\"), value = unname(sx_est[c(\"var_dbar\", \"sw_a\", \"sw_b\", \"ha\", \"hb\")]))",
            "sx_mnote <- \"Bland & Altman (2007), true value constant: d_i = mean_B,i - mean_A,i; Var(single difference) = Var(d_i) + (1 - mean(1/m_A)) s2_wA + (1 - mean(1/m_B)) s2_wB (one-way within-subject variances; unequal replicate numbers via mean(1/m)). Replicates need not be paired.\"",
        ]
    elif method == "true_varies":
        route = "A08.ba.repeated.true_varies"
        L += [
            "sx_rd <- sx_rd[!is.na(sx_rd$A) & !is.na(sx_rd$B), , drop = FALSE]; sx_rd$d <- sx_rd$B - sx_rd$A",
            "sx_subj <- sort(unique(sx_rd$s)); sx_n <- length(sx_subj); if (sx_n < 3) stop(\"At least 3 subjects with paired replicates are needed.\")",
            "sx_stat <- function(ids) {",
            "  pieces <- lapply(seq_along(ids), function(j) { r <- sx_rd[sx_rd$s == ids[j], , drop = FALSE]; r$u <- j; r })",
            "  d <- do.call(rbind, pieces); n <- length(ids); N <- nrow(d); mi <- as.numeric(table(factor(d$u, levels = seq_len(n))))",
            "  gm <- mean(d$d); sm <- tapply(d$d, d$u, mean)",
            "  msb <- sum(mi * (sm - gm)^2) / (n - 1); msw <- sum((d$d - sm[as.character(d$u)])^2) / (N - n)",
            "  lam <- (N^2 - sum(mi^2)) / ((n - 1) * N); sb <- (msb - msw) / lam",
            "  v <- max(sb, 0) + msw; sdv <- sqrt(v)",
            "  c(bias = gm, lower = gm - sx_z * sdv, upper = gm + sx_z * sdv, sd = sdv, msb = msb, msw = msw, lambda = lam, s2_between = sb, n = n, N = N) }",
            "sx_est <- sx_stat(sx_subj)",
            "sx_decomp <- data.frame(component = c(\"MS between subjects (differences)\", \"MS within subjects (differences)\",",
            "  \"Divisor lambda = (N^2 - sum m_i^2) / ((n - 1) N)\", \"Between-subject variance of differences\", \"Within-subject variance of differences\"),",
            "  value = unname(c(sx_est[c(\"msb\", \"msw\", \"lambda\", \"s2_between\")], sx_est[\"msw\"])))",
            "sx_mnote <- \"Bland & Altman (2007), true value varies, paired replicates: one-way ANOVA of the differences on subject; Var(single difference) = s2_between + s2_within with s2_between = (MSB - MSW) / lambda (unequal m_i). Bias = mean of all paired differences.\"",
        ]
    else:
        route = "A08.ba.repeated.lmm"
        L += [
            "sx_rd <- sx_rd[!is.na(sx_rd$A) & !is.na(sx_rd$B), , drop = FALSE]; sx_rd$d <- sx_rd$B - sx_rd$A",
            "sx_subj <- sort(unique(sx_rd$s)); sx_n <- length(sx_subj); if (sx_n < 3) stop(\"At least 3 subjects with paired replicates are needed.\")",
            "sx_stat <- function(ids) {",
            "  pieces <- lapply(seq_along(ids), function(j) { r <- sx_rd[sx_rd$s == ids[j], , drop = FALSE]; r$u <- j; r })",
            "  d <- do.call(rbind, pieces); d$u <- factor(d$u)",
            "  f <- lme4::lmer(d ~ 1 + (1 | u), data = d, REML = TRUE)",
            "  if (length(sx_ag_conv(f))) return(rep(NA_real_, 7))",
            "  vc <- as.data.frame(lme4::VarCorr(f)); su <- vc$vcov[vc$grp == \"u\"]; se <- vc$vcov[vc$grp == \"Residual\"]",
            "  b0 <- unname(lme4::fixef(f)[1]); sdv <- sqrt(su + se)",
            "  c(bias = b0, lower = b0 - sx_z * sdv, upper = b0 + sx_z * sdv, sd = sdv, s2_subject = su, s2_residual = se, singular = lme4::isSingular(f)) }",
            "sx_est <- sx_stat(sx_subj)",
            "sx_decomp <- data.frame(component = c(\"Between-subject variance of differences (REML)\", \"Within-subject variance of differences (REML)\"),",
            "  value = unname(sx_est[c(\"s2_subject\", \"s2_residual\")]))",
            "sx_mnote <- \"Linear mixed model on the paired differences (Parker et al. 2016): d ~ 1 + (1 | subject), lme4 REML; bias = intercept; SD of a single future difference = sqrt(s2_subject + s2_residual).\"",
        ]
    L += [
        "sx_checks <- character(0)",
    ]
    if method == "true_varies":
        L += ["if (sx_est[[\"s2_between\"]] < 0) sx_checks <- c(sx_checks, paste0(\"[a08.ba.negative_component] between-subject \",",
              "  \"variance of the differences estimated \", format(sx_est[[\"s2_between\"]], digits = 4), \"; set to 0 (boundary).\"))"]
    if method == "lmm":
        L += ["if (isTRUE(sx_est[[\"singular\"]] == 1)) sx_checks <- c(sx_checks, paste0(\"Singular LMM fit: the between-subject \"",
              "  , \"variance of the differences is on its boundary (0).\"))"]
    interval = ctx.opts.get("interval", "mover")
    if interval == "cluster_bootstrap":
        imethod = "cluster_bootstrap"
        L += [
            "set.seed(" + str(seed) + ", kind = \"L'Ecuyer-CMRG\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
            f"sx_bd <- matrix(NA_real_, {B}, 3)",
            f"for (sx_b in seq_len({B})) {{ sx_ids <- sx_subj[sample.int(sx_n, sx_n, replace = TRUE)]",
            "  sx_v <- tryCatch(suppressWarnings(sx_stat(sx_ids)), error = function(e) rep(NA_real_, 3))",
            "  sx_bd[sx_b, ] <- sx_v[1:3] }",
            "sx_bok <- apply(sx_bd, 1, function(r) all(is.finite(r))); sx_binv <- sum(!sx_bok)",
            f"sx_bwh <- sx_binv > 0.05 * {B}",
            f"sx_bci <- if (sx_bwh) matrix(NA_real_, 2, 3) else apply(sx_bd[sx_bok, , drop = FALSE], 2, stats::quantile, probs = c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2), type = 7, names = FALSE)",
            "if (sx_bwh) sx_checks <- c(sx_checks, \"[a08.unstable_bootstrap] cluster bootstrap interval withheld.\")",
            "sx_checks <- c(sx_checks, \"[a08.ci.bootstrap_uncalibrated] the cluster bootstrap percentile interval is not calibrated \",",
            "  \"(MC-A08-FULL: 0.890 coverage for a nominal 0.95 at 24 subjects).\")",
            "sx_cinote <- paste0(\"CI: cluster (subject) bootstrap, percentile, B = " + str(B) + ", seed " + str(seed) + ", RNG \",",
            "  paste(RNGkind(), collapse = \" / \"), \"; \", sx_binv, \" invalid replicate(s) counted\", if (sx_bwh) \"; interval WITHHELD\" else \"\",",
            "  \"; NOT CALIBRATED (under-covered in MC-A08-FULL).\")",
        ]
    elif method == "true_varies":
        imethod = "mover"
        L += [
            "sx_binv <- 0L; sx_bwh <- FALSE",
            "sx_mi <- as.numeric(table(sx_rd$s)); sx_bci <- sx_ag_mover_tv(sx_est, sum(sx_mi^2), " + str(conf) + ", sx_z)",
            "if (is.null(sx_bci)) { sx_bci <- matrix(NA_real_, 2, 3); sx_bwh <- TRUE",
            "  sx_checks <- c(sx_checks, \"[a08.mover.undefined] MOVER interval withheld: no subject with two or more paired \",",
            "    \"replicates (N - n < 1) or lambda < 1.\") }",
            "sx_cinote <- paste0(\"CI: MOVER (Zou 2013, Stat Methods Med Res 22:630-642) on the Bland & Altman (2007) estimates: \",",
            "  \"bias t(n - 1) with SE^2 = max(s2_between, 0) sum m_i^2 / N^2 + MSW / N; variance by MOVER of MSB / lambda \",",
            "  \"(chi-square n - 1; approximate when m_i differ) and (1 - 1/lambda) MSW (chi-square N - n), or the exact chi-square \",",
            "  \"interval of MSW at the boundary; limits by MOVER of the bias and z SD. Calibrated (MC-A08-MOVER).\", if (sx_bwh) \" Interval WITHHELD.\" else \"\")",
        ]
    else:
        imethod = "withheld"
        L += [
            "sx_binv <- 0L; sx_bwh <- TRUE; sx_bci <- matrix(NA_real_, 2, 3)",
            "sx_checks <- c(sx_checks, \"[a08.mover.unverified_method] the MOVER interval is calibrated only for 'true value \",",
            "  \"varies'; interval withheld for this method.\")",
            "sx_cinote <- \"CI: withheld (the MOVER interval is calibrated only for the 'true value varies' method).\"",
        ]
    L += [
        "sx_bt <- data.frame(quantity = c(\"Bias (mean difference)\", \"Lower limit of agreement\", \"Upper limit of agreement\"),",
        "  estimate = unname(sx_est[c(\"bias\", \"lower\", \"upper\")]), ci_low = sx_bci[1, ], ci_high = sx_bci[2, ])",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Repeated-measures limits of agreement\", sx_bt, notes = paste0(sx_mnote, \" Difference direction \",",
        "    " + r_str(f"{nb} - {na}") + ", \" (B - A). Future comparison: a single measurement by each method. Limits = bias +/- \",",
        "    format(sx_z, digits = 6), \" SD. \", sx_cinote, \" Rows of the same subject are never treated as independent.\")),",
        "  sx_table(\"Variance decomposition of the differences\", sx_decomp, notes = paste0(sx_n, \" subjects; SD of a single \",",
        "    \"difference = \", format(sx_est[[\"sd\"]], digits = 6), \".\"))),",
        "  values = list(agreement = list(route = " + r_str(route) + ", n = sx_n, bias = sx_est[[\"bias\"]], sd = sx_est[[\"sd\"]],",
        "    lower = sx_est[[\"lower\"]], upper = sx_est[[\"upper\"]], ci = sx_bci, estimates = as.list(sx_est), B = " + str(B) + ",",
        "    seed = " + str(seed) + ", invalid = sx_binv, withheld = sx_bwh, interval_method = " + r_str(imethod) + ", subjects = sx_subj)), checks = sx_checks,",
        f"  {_tail('sx_n', 'NA_real_')})",
    ]
    return AGREE_R + "\n".join(L) + "\n"


# ============================================================================================== A09 CCC, SEM, MDC

def _ccc_preflight(ds, vars_, opts) -> None:
    used = vars_.get("x", []) + vars_.get("y", [])
    rep = _id_repeats(ds, vars_, used)
    if rep:
        raise AgreementRefusal("a09.ccc.repeated", f"{rep[1]} analysed rows come from {rep[2]} subjects "
                                                   f"({ds.var(rep[0]).display_name}).")


def _ccc(ctx: Ctx) -> str:
    x, y = ctx.one("x"), ctx.one("y")
    conf = ctx.num("conf")
    L = [
        f"sx_used <- {r_vec([x, y])}",
        "sx_d <- sx_complete(dat, sx_used)",
        f"sx_X <- as.numeric(sx_d${x}); sx_Y <- as.numeric(sx_d${y}); sx_n <- length(sx_X)",
        "if (sx_n < 3) stop(\"The concordance correlation needs at least 3 complete pairs.\")",
        "if (stats::var(sx_X) == 0 && stats::var(sx_Y) == 0) " + _r_refuse("a09.ccc.degenerate"),
        f"sx_c <- sx_ag_ccc(sx_X, sx_Y, {conf})",
        "sx_checks <- character(0)",
        "if (!is.finite(sx_c$lo)) sx_checks <- c(sx_checks, paste0(\"The CCC interval is not computable here (\",",
        "  if (abs(sx_c$ccc) == 1) \"perfect concordance: Fisher z is infinite\" else \"a constant measurement: Pearson r undefined\", \").\"))",
        "sx_pr <- if (is.finite(sx_c$r)) stats::cor.test(sx_X, sx_Y, conf.level = " + conf + ") else NULL",
        "sx_ct <- data.frame(statistic = \"Lin's concordance correlation (CCC)\", n = sx_n, estimate = sx_c$ccc, ci_low = sx_c$lo,",
        "  ci_high = sx_c$hi, bias_correction_Cb = sx_c$cb, location_shift_u = sx_c$u)",
        "sx_pt <- data.frame(statistic = \"Pearson r (association, not agreement)\", n = sx_n, estimate = sx_c$r,",
        "  ci_low = if (is.null(sx_pr)) NA_real_ else sx_pr$conf.int[1], ci_high = if (is.null(sx_pr)) NA_real_ else sx_pr$conf.int[2],",
        "  p = if (is.null(sx_pr)) NA_real_ else sx_pr$p.value)",
        "sx_mt <- data.frame(measurement = c(" + r_str(ctx.ds.var(ctx.vars["x"][0]).display_name) + ", " +
        r_str(ctx.ds.var(ctx.vars["y"][0]).display_name) + "), mean = c(sx_c$mx, sx_c$my), variance_n = c(sx_c$sx2, sx_c$sy2))",
        "sx_result <- list(tables = list(",
        "  sx_table(\"Concordance correlation\", sx_ct, notes = paste0(\"Lin (1989): CCC = 2 s_xy / (s_x^2 + s_y^2 + (mean_x - \",",
        "    \"mean_y)^2) with n denominators; \", 100 * " + conf + ", \" % CI by Fisher z with Lin's asymptotic variance (n - 2). \",",
        "    \"CCC = Pearson r x C_b (C_b: accuracy / location-scale shift). No universal cut-off is applied.\")),",
        "  sx_table(\"Pearson correlation (association)\", sx_pt, notes = paste0(\"Shown separately: a high correlation does not mean \",",
        "    \"agreement or interchangeability (a constant or proportional shift leaves r unchanged).\")),",
        "  sx_table(\"Measurement summaries\", sx_mt, notes = \"Variances with n denominators (Lin's convention).\")),",
        "  values = list(agreement = list(route = \"A09.ccc.lin\", n = sx_n, estimate = sx_c$ccc, ci = c(sx_c$lo, sx_c$hi),",
        "    pearson = sx_c$r, cb = sx_c$cb, u = sx_c$u, var_z = sx_c$var_z)), checks = sx_checks,",
        f"  {_tail('sx_n', 'nrow(dat) - sx_n')})",
    ]
    return AGREE_R + "\n".join(L) + "\n"


_MCID_RE = re.compile(r"mcid|mcii|clinical|important|meaningful|minimal\s+important|minimally\s+important", re.I)


def _sem_check(ds, vars_, opts) -> None:
    if _MCID_RE.search(opts.get("mdc_label") or ""):
        raise AgreementRefusal("a09.mdc.as_mcid", f"Label given: {opts.get('mdc_label')!r}.")
    if opts.get("source") == "reliability":
        rel = opts.get("reliability")
        if rel is None or not (0.0 <= float(rel) <= 1.0):
            raise AgreementRefusal("a09.sem.invalid_reliability", f"Declared value: {rel!r}.")
        if not (opts.get("reliability_source") or "").strip():
            raise AnalysisInputError("State the source of the declared reliability coefficient (e.g. 'ICC(A,1) test-retest, "
                                     "this sample' or a cited study).")
        if len(vars_.get("scores", [])) != 1:
            raise AnalysisInputError("SEM from a declared reliability uses one score variable (its SD).")
    elif len(vars_.get("scores", [])) < 2:
        raise AnalysisInputError("SEM from the test-retest residual needs at least 2 occasion variables.")


def _sem(ctx: Ctx) -> str:
    src = ctx.opts["source"]
    z_conf = ctx.num("mdc_conf")
    label = ctx.opts["mdc_label"] or "MDC"
    units = ctx.opts.get("units") or ""
    if src == "reliability":
        v = ctx.one("scores")
        rel = r_num(ctx.opts["reliability"])
        L = [f"sx_used <- {r_vec([v])}",
             "sx_d <- sx_complete(dat, sx_used)",
             f"sx_y <- as.numeric(sx_d${v}); sx_n <- length(sx_y)",
             "if (sx_n < 2) stop(\"At least 2 values are needed for the SD.\")",
             f"sx_sd <- stats::sd(sx_y); sx_rel <- {rel}; sx_sem <- sx_sd * sqrt(1 - sx_rel)",
             "sx_basis <- paste0(\"SEM = SD sqrt(1 - reliability); SD = \", format(sx_sd, digits = 6), \" (n - 1 denominator, n = \", sx_n,",
             "  \"); reliability = \", format(sx_rel, digits = 6), \" declared, source: \", " + r_str(ctx.opts["reliability_source"]) + ", \".\")",
             "sx_route <- \"A09.sem.from_reliability\""]
    else:
        L = _num_matrix_lines(ctx, "scores")
        L += ["sx_x <- sx_x[stats::complete.cases(sx_x), , drop = FALSE]; sx_n <- nrow(sx_x)",
              "if (sx_n < 2) stop(\"At least 2 subjects with every occasion are needed.\")",
              "sx_ms <- sx_ag_ms(sx_x); sx_sem <- sqrt(sx_ms$MSE); sx_sd <- NA_real_; sx_rel <- NA_real_",
              "sx_basis <- paste0(\"SEM = sqrt(MSE) of the two-way subjects x occasions ANOVA (residual df \", (sx_ms$n - 1) * (sx_ms$k - 1),",
              "  \", \", sx_ms$k, \" occasions, \", sx_n, \" complete subjects; systematic occasion shifts are excluded from the error).\")",
              "sx_route <- \"A09.sem.from_residual\""]
    L += [
        f"sx_zq <- sx_ag_zq({z_conf}); sx_mdc <- sx_zq * sqrt(2) * sx_sem",
        "sx_st <- data.frame(quantity = c(\"SEM (standard error of measurement)\", " + r_str(f"{label} at the declared level") + "),",
        "  estimate = c(sx_sem, sx_mdc), units = " + r_str(units or "units of the score") + ")",
        "sx_result <- list(tables = list(sx_table(\"Measurement error\", sx_st, notes = paste0(sx_basis, \" MDC = z sqrt(2) SEM, z = \",",
        "  format(sx_zq, digits = 6), \" (\", 100 * " + z_conf + ", \" %), assuming independent measurement errors on two occasions. \",",
        "  \"SEM is the measurement error of one score, not the standard error of a mean. The MDC is a detectable change \",",
        "  \"beyond measurement error, not a clinically important difference (MCID).\"))),",
        "  values = list(agreement = list(route = sx_route, sem = sx_sem, mdc = sx_mdc, z = sx_zq, sd = sx_sd, reliability = sx_rel,",
        "    n = sx_n, label = " + r_str(label) + ")),",
        f"  {_tail('sx_n', 'nrow(dat) - sx_n')})",
    ]
    return AGREE_R + "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------------- specs

FAMILY = "Agreement (rater agreement, ICC, measurement error)"


def specs() -> list[AnalysisSpec]:
    raters_cat = Slot("raters", "Raters (one column per rater)", "categorical", 2, 2)
    return [
        AnalysisSpec(
            "agree_kappa", FAMILY, "Two raters: percent agreement and Cohen's kappa",
            "Exact percent agreement, confusion matrix and Cohen's kappa (unweighted, or weighted with linear, quadratic "
            "or validated custom agreement weights over the declared category order).",
            [raters_cat],
            [Option("weights", "Weights", "choice", "none", WEIGHTS),
             Option("custom_weights", "Custom agreement weights (rows separated by ';')", "text", ""),
             *_boot_opts(), CONF],
            ["stats"], _kappa, check=_kappa_check, constant_ok=("raters",),
            missing_data="Complete rating pairs; subjects missing either rating are excluded and counted (never imputed)."),
        AnalysisSpec(
            "agree_multi", FAMILY, "Several raters: Fleiss' or Light's kappa",
            "Fleiss' kappa (same number of ratings per subject) or Light's kappa (mean pairwise Cohen kappa, fully crossed "
            "raters), with the pairwise agreement matrix. The two are not interchangeable.",
            [Slot("raters", "Raters (one column per rater / rating slot)", "categorical", 2, 30)],
            [Option("method", "Coefficient", "choice", "fleiss",
                    [("fleiss", "Fleiss' kappa (fixed number of ratings per subject)"),
                     ("light", "Light's kappa (mean pairwise Cohen kappa, fully crossed)")]),
             Option("weighted", "Weighted (ordinal) version", "bool", False),
             *_boot_opts(), CONF],
            ["stats"], _multi, check=_multi_check, constant_ok=("raters",),
            missing_data="Subjects without any rating are excluded and counted; Fleiss needs the same number of ratings "
                         "per subject and Light a rating from every rater (otherwise refused, never imputed)."),
        AnalysisSpec(
            "agree_kripp", FAMILY, "Krippendorff's alpha / Gwet's AC1-AC2",
            "Krippendorff's alpha (nominal, ordinal, interval or ratio distance) or Gwet's AC1 / AC2, both allowing "
            "missing ratings and a varying number of raters.",
            [Slot("raters", "Raters (one column per rater)", "any", 2, 50)],
            [Option("coefficient", "Coefficient", "choice", "kripp",
                    [("kripp", "Krippendorff's alpha"), ("ac1", "Gwet's AC1 (nominal)"), ("ac2", "Gwet's AC2 (weighted)")]),
             Option("metric", "Krippendorff distance", "choice", "nominal",
                    [("nominal", "Nominal"), ("ordinal", "Ordinal"), ("interval", "Interval"), ("ratio", "Ratio"),
                     ("circular", "Circular (not verified)"), ("bipolar", "Bipolar (not verified)")]),
             Option("ac2_weights", "AC2 weights", "choice", "quadratic",
                    [("linear", "Linear"), ("quadratic", "Quadratic"), ("ordinal", "Ordinal (Gwet)")]),
             *_boot_opts(), CONF],
            ["stats"], _kripp, check=_kripp_check, constant_ok=("raters",),
            missing_data="All available ratings: Krippendorff uses units with >= 2 ratings (pairable values); Gwet uses "
                         "units with >= 1 rating. Units without ratings are excluded and counted."),
        AnalysisSpec(
            "agree_kendall", FAMILY, "Kendall's W (concordance of rankings)",
            "Kendall's coefficient of concordance for m raters ranking n subjects, with tie correction.",
            [Slot("raters", "Raters (ranks or scores, one column per rater)", "rankable", 2, 50)],
            [], ["stats"], _kendall, constant_ok=("raters",),
            missing_data="Complete rankings only: a subject missing any rater's rank is refused (a04.kendall.incomplete)."),
        AnalysisSpec(
            "agree_icc", FAMILY, "Intraclass correlation (balanced subjects x raters)",
            "ICC from the subjects x raters mean squares with an explicit model (one-way / two-way), type (absolute agreement / "
            "consistency), unit (single / average) and rater universe (random / fixed), McGraw & Wong intervals. Also "
            "test-retest over fixed occasions.",
            [Slot("raters", "Raters or occasions (one column each)", "continuous", 2, 30)],
            [Option("model", "Model", "choice", "twoway", [("oneway", "One-way (different raters per subject)"),
                                                            ("twoway", "Two-way (same raters for every subject)")]),
             Option("type", "Type", "choice", "agreement", [("agreement", "Absolute agreement"), ("consistency", "Consistency")]),
             Option("unit", "Unit", "choice", "single", [("single", "Single rating"), ("average", "Average of k ratings")]),
             Option("universe", "Rater universe", "choice", "undeclared",
                    [("undeclared", "Not declared"), ("random", "Random raters (generalise to other raters)"),
                     ("fixed", "Fixed raters (these raters only)")]),
             Option("design", "Columns are", "choice", "raters", [("raters", "Raters"),
                                                                ("occasions", "Fixed time occasions (test-retest), in time order")]),
             CONF],
            ["stats"], _icc, check=_icc_check, constant_ok=("raters",),
            missing_data="Balanced complete table: rows without any rating are excluded; a partly missing row is refused "
                         "(a05.icc.unbalanced; use the variance-component ICC)."),
        AnalysisSpec(
            "agree_icc_vc", FAMILY, "ICC from variance components (unbalanced / crossed)",
            "ICC_vc from REML variance components (lme4) for unbalanced one-way, incomplete crossed or fixed-rater "
            "designs, with a parametric bootstrap interval. Long format: one row per rating.",
            [Slot("score", "Rating (score)", "continuous"), Slot("id", "Subject", "any"),
             Slot("rater", "Rater / occasion", "any")],
            [Option("design", "Design", "choice", "crossed",
                    [("oneway", "One-way (subjects random)"), ("crossed", "Crossed subjects x raters (both random)"),
                     ("fixed_raters", "Raters as fixed effects (consistency)")]),
             Option("type", "Type", "choice", "agreement", [("agreement", "Absolute agreement"), ("consistency", "Consistency")]),
             Option("unit", "Unit", "choice", "single", [("single", "Single rating"), ("average", "Average of k ratings")]),
             Option("occasions", "Raters are fixed time occasions (test-retest)", "bool", False),
             Option("boot_b", "Parametric bootstrap resamples (B)", "int", 1000, min=100, max=10000),
             Option("seed", "Random seed", "int", 1, min=1, max=10**9), CONF],
            ["lme4"], _icc_vc, check=_icc_vc_check, many_levels_ok=("rater",),
            missing_data="Rows with a missing rating, subject or rater are excluded and counted; unbalanced data are used "
                         "as they are (REML)."),
        AnalysisSpec(
            "agree_ba", FAMILY, "Bland-Altman limits of agreement",
            "Bias, SD of differences and limits of agreement for two methods (difference B - A), with distinct confidence "
            "intervals for the bias and for each limit, regression diagnostics and an optional log-ratio scale.",
            [Slot("method_a", "Method A (reference)", "continuous"), Slot("method_b", "Method B (new)", "continuous"),
             Slot("id", "Subject ID (optional, checks one row per subject)", "any", 0, 1)],
            [Option("scale", "Scale", "choice", "difference", [("difference", "Differences B - A"),
                                                                ("log_ratio", "Log ratio (positive values only)")]),
             Option("loa_level", "Limits of agreement level", "float", 0.95, min=0.5, max=0.999),
             Option("loa_ci", "CI for the limits", "choice", "exact", [("exact", "Exact (Carkeet 2015)"),
                                                                     ("approximate", "Approximate (Bland & Altman 1999)")]),
             Option("regression_loa", "Also regression-based limits (explicit choice)", "bool", False),
             CONF],
            ["stats"], _ba, preflight=_ba_preflight,
            missing_data="Complete pairs on both methods (listwise); one row per subject is required."),
        AnalysisSpec(
            "agree_ba_repeated", FAMILY, "Bland-Altman with repeated measurements",
            "Limits of agreement for replicated measurements by variance decomposition (Bland & Altman 2007) or an LMM on "
            "the paired differences; subject (cluster) bootstrap intervals.",
            [Slot("id", "Subject", "any"), Slot("method_a", "Method A", "continuous"),
             Slot("method_b", "Method B", "continuous")],
            [Option("method", "Method", "choice", "true_varies",
                    [("true_constant", "True value constant (replicates need not be paired)"),
                     ("true_varies", "True value varies (paired replicates)"),
                     ("lmm", "LMM on paired differences")]),
             Option("paired", "Replicates are paired in time (each row a simultaneous A/B pair)", "bool", True),
             Option("future_target", "Future comparison", "choice", "undeclared",
                    [("undeclared", "Not declared"), ("single", "A single measurement by each method")]),
             Option("loa_level", "Limits of agreement level", "float", 0.95, min=0.5, max=0.999),
             Option("interval", "Interval for the bias and limits", "choice", "mover",
                    [("mover", "MOVER (Zou 2013), calibrated for 'true value varies'"),
                     ("cluster_bootstrap", "Cluster bootstrap percentile (NOT calibrated: under-covered in MC-A08-FULL)")]),
             Option("boot_b", "Cluster bootstrap resamples (B)", "int", 2000, min=200, max=20000),
             Option("seed", "Random seed", "int", 1, min=1, max=10**9), CONF],
            ["stats", "lme4"], _ba_repeated, check=_bar_check,
            missing_data="Rows with a missing subject are excluded; per method the available replicates are used "
                         "(paired methods need both values in a row)."),
        AnalysisSpec(
            "agree_ccc", FAMILY, "Lin's concordance correlation (CCC)",
            "Lin's CCC with a Fisher-z interval, and Pearson's r shown separately as association.",
            [Slot("x", "Measurement X", "continuous"), Slot("y", "Measurement Y", "continuous"),
             Slot("id", "Subject ID (optional, checks one row per subject)", "any", 0, 1)],
            [CONF], ["stats"], _ccc, preflight=_ccc_preflight, constant_ok=("x", "y"),
            missing_data="Complete pairs (listwise); one row per subject is required."),
        AnalysisSpec(
            "agree_sem", FAMILY, "Standard error of measurement and MDC",
            "SEM from a declared reliability coefficient (SD sqrt(1 - rel)) or from the test-retest residual (sqrt(MSE)), "
            "and the minimal detectable change z sqrt(2) SEM at a declared level.",
            [Slot("scores", "Score (or occasion columns for the residual SEM)", "continuous", 1, 30)],
            [Option("source", "SEM from", "choice", "reliability",
                    [("reliability", "Declared reliability coefficient"), ("residual", "Test-retest residual (sqrt MSE)")]),
             Option("reliability", "Reliability coefficient", "float", 0.8, min=-10.0, max=10.0),
             Option("reliability_source", "Source of the reliability coefficient", "text", ""),
             Option("mdc_conf", "MDC confidence level", "float", 0.95, min=0.5, max=0.999),
             Option("mdc_label", "Label for the MDC", "text", "MDC95"),
             Option("units", "Units of the score", "text", "")],
            ["stats"], _sem, check=_sem_check,
            missing_data="Complete cases on the score variable(s)."),
    ]


SPECS = specs()
BY_KEY = {s.key: s for s in SPECS}

# The long-format routes model repeated rows per subject themselves (no "rows are not independent" check).
from .framework import HANDLES_REPEATED as _HR  # noqa: E402

_HR.update({"agree_icc_vc", "agree_ba_repeated"})


# --------------------------------------------------------------------------------------------- run / finalize

def finalize(result: AnalysisResult) -> AnalysisResult:
    """Typed refusal and agreement payload: a data-level refusal from R (stop "[id] ...") or a partial refusal recorded by
    the R body becomes status INVALID with values["refusal"]; the agreement payload is lifted to values["agreement"]."""
    sup = result.values.get("supplement") or {}
    ag = sup.get("agreement") if isinstance(sup, dict) else None
    if isinstance(ag, dict):
        result.values["agreement"] = ag
        if "boot_draws" in sup:   # bootstrap distribution (NA = invalid replicate kept as None), for verification
            bd = sup["boot_draws"]
            result.values["agreement_boot_draws"] = bd if isinstance(bd, list) else [bd]
        pr = ag.get("partial_refusal")
        if pr:
            pr = pr[0] if isinstance(pr, list) else pr
            result.values["refusal"] = refusal_record(pr)
            result.status = Status.INVALID
            result.messages.insert(0, "Refused: " + refusal_text(pr))
    if result.status is Status.FAILED:
        for m in result.messages:
            hit = REFUSAL_RE.search(m)
            if hit and hit.group(1) in REFUSALS:
                detail = m[hit.end():]
                detail = detail.split(" Alternative: ")[0].replace(REFUSALS[hit.group(1)].reason, "").strip()
                result.values["refusal"] = refusal_record(hit.group(1), detail)
                result.status = Status.INVALID
                result.messages = ["Refused: " + refusal_text(hit.group(1), detail)]
                break
    flags = []
    for m in result.messages:
        for hit in REFUSAL_RE.finditer(m):
            if hit.group(1) in REFUSALS and REFUSALS[hit.group(1)].kind == "flag" and hit.group(1) not in flags:
                flags.append(hit.group(1))
    if flags:
        result.values["agreement_flags"] = flags
    if result.status in (Status.OK, Status.WARNING):
        result.values["interpretation"] = interpretation(result)
    return result


def run(session, ds, key: str, vars_: dict[str, list[str]], opts: dict[str, Any] | None = None,
        **kw) -> tuple[AnalysisResult, dict[str, bytes]]:
    """Run one agreement route; an option-level refusal returns an INVALID result with values["refusal"] (no R run)."""
    from .framework import run_analysis

    spec = BY_KEY[key]
    try:
        res, art = run_analysis(session, ds, spec, vars_, opts or {}, **kw)
    except AgreementRefusal as e:
        res = AnalysisResult(kind=key, title=spec.label, engine={}, script="", inputs={"analysis": key,
                             "variables": vars_, "options": opts or {}}, status=Status.INVALID,
                             messages=["Refused: " + str(e)])
        res.values["refusal"] = refusal_record(e.refusal_id, e.detail)
        return res, {}
    return finalize(res), art


def interpretation(result: AnalysisResult) -> str:
    """A neutral one-paragraph reading without universal cut-offs."""
    ag = result.values.get("agreement") or {}
    route = str(ag.get("route", ""))
    est = ag.get("estimate")
    from ..core import numfmt

    def f(x):
        if not isinstance(x, (int, float)) or isinstance(x, bool):
            return "not available"
        with numfmt.v14_profile():   # stored text: never the user's display preference
            return numfmt.fmt_num(x)
    if route.startswith("A07") or route.startswith("A08"):
        return (f"Bias {f(ag.get('bias'))} with limits of agreement {f(ag.get('lower'))} to {f(ag.get('upper'))} "
                f"(difference {ag.get('direction', 'B - A')}). Whether these limits are acceptable depends on the "
                "clinical or practical context; no universal threshold applies.")
    if route.startswith("A09.sem"):
        return (f"SEM {f(ag.get('sem'))}; minimal detectable change {f(ag.get('mdc'))}. The MDC is not a clinically "
                "important difference.")
    return (f"Estimate {f(est)} ({route}). Agreement and reliability coefficients depend on the sample, the prevalence "
            "/ spread of the trait and the intended use; no universal cut-off is applied.")


# --------------------------------------------------------------------------------------------- registry / typed records

ROUTES_OF_KEY = {
    "agree_kappa": ("A01.percent_agreement", "A01.confusion_matrix", "A01.cohen.unweighted", "A01.cohen.weighted.linear",
                    "A01.cohen.weighted.quadratic", "A01.cohen.weighted.custom", "A01.ci.subject_bootstrap",
                    "A01.missing_pairs_excluded"),
    "agree_multi": ("A02.fleiss.fixed_count", "A02.fleiss.category", "A02.light.mean_pairwise", "A04.agreement_matrix.pairwise"),
    "agree_kripp": ("A03.kripp.nominal", "A03.kripp.ordinal", "A03.kripp.interval", "A03.kripp.ratio", "A03.gwet.ac1",
                    "A03.gwet.ac2.linear", "A03.gwet.ac2.quadratic", "A03.gwet.ac2.ordinal"),
    "agree_kendall": ("A04.kendall_w.no_ties", "A04.kendall_w.tie_corrected"),
    "agree_icc": tuple(f"A05.icc.{m}.{t}.{u}" for m, t in (("oneway_random", "agreement"), ("twoway_random", "agreement"),
                                                           ("twoway_random", "consistency"), ("twoway_mixed", "agreement"),
                                                           ("twoway_mixed", "consistency")) for u in ("single", "average"))
    + ("A05.negative_retained", "A06.test_retest.agreement", "A06.test_retest.consistency"),
    "agree_icc_vc": ("A06.icc.vc.oneway.unbalanced", "A06.icc.vc.twoway_crossed.agreement",
                     "A06.icc.vc.twoway_crossed.consistency", "A06.icc.vc.fixed_raters", "A06.singular_reported",
                     "A06.test_retest.agreement", "A06.test_retest.consistency"),
    "agree_ba": ("A07.ba.bias_loa", "A07.ba.ci_bias", "A07.ba.ci_loa.exact", "A07.ba.ci_loa.approx",
                 "A07.ba.proportional_bias", "A07.ba.heteroscedasticity", "A07.ba.normality", "A07.ba.regression_loa",
                 "A07.ba.log_ratio"),
    "agree_ba_repeated": ("A08.ba.repeated.true_constant", "A08.ba.repeated.true_varies", "A08.ba.repeated.lmm"),
    "agree_ccc": ("A09.ccc.lin", "A09.pearson.association"),
    "agree_sem": ("A09.sem.from_reliability", "A09.sem.from_residual", "A09.mdc"),
}
MAIN_TABLE = {"agree_kappa": "Cohen's kappa", "agree_multi": None, "agree_kripp": None, "agree_kendall": "Kendall's W",
              "agree_icc": "Intraclass correlation", "agree_icc_vc": "Intraclass correlation (variance components)",
              "agree_ba": "Bias and limits of agreement", "agree_ba_repeated": "Repeated-measures limits of agreement",
              "agree_ccc": "Concordance correlation", "agree_sem": "Measurement error"}


def capabilities() -> dict:
    """Registry records of the agreement keys (hook CAPABILITIES): implemented, not verified before the gate."""
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    U = FeatureStatus.IMPLEMENTED_UNVERIFIED
    common = dict(null_value=None, alternatives=("two.sided",), operations=_ops(ordinary=True, code=True),
                  engine="R stats (direct formulas)", packages=())
    boot = ("subject (unit) bootstrap, percentile (quantile type 7), B = 2000 default, L'Ecuyer-CMRG from the recorded "
            "seed; > 5 % invalid replicates withhold the interval")
    spec = {s.key: s for s in specs()}

    def cap(cid, key, **kw):
        base = dict(common)
        base.update(kw)
        return Capability(cid, key, U, FAMILY, roles={s.key: s.kind for s in spec[key].slots},
                          sample_policy=spec[key].missing_data, contract_id=f"CON-{cid}", **base)
    return {
        "agree_kappa": cap("A01", "agree_kappa", design="two raters x subjects (wide), declared category order",
                           estimator="percent agreement; Cohen kappa (p_o - p_e)/(1 - p_e) with identity, linear, "
                                     "quadratic or validated custom agreement weights",
                           inference="z test with the Fleiss-Cohen-Everitt (1969) null variance",
                           interval="Wald with the FCE non-null variance; optional " + boot,
                           estimand="chance-corrected agreement of two raters", reference_candidates=("PF046", "PF109"),
                           limitations=("p_e = 1 refused (a01.kappa.degenerate_chance)", "weights need ordered categories",
                                        "missing pairs excluded and counted")),
        "agree_multi": cap("A02", "agree_multi", design="subjects x rating slots (wide)",
                           estimator="Fleiss (1971) kappa with category kappas, or Light (1971) mean pairwise Cohen kappa; "
                                     "pairwise agreement matrix",
                           inference="z test with the Fleiss-Nee-Landis (1979) null SE (Fleiss)", interval=boot,
                           estimand="multi-rater chance-corrected agreement (Fleiss and Light are different estimands)",
                           reference_candidates=("PF109",),
                           limitations=("varying ratings per subject refused for Fleiss", "Light needs fully crossed raters",
                                        "weighted Fleiss / Light refused")),
        "agree_kripp": cap("A03", "agree_kripp", design="units x coders with missing ratings",
                           estimator="Krippendorff alpha (coincidence matrix; nominal / ordinal / interval / ratio) or "
                                     "Gwet AC1 / AC2 (linear, quadratic, ordinal weights)",
                           inference="Gwet: two-sided t(n - 1) test with the Gwet (2008) variance",
                           interval="Krippendorff: " + boot + "; Gwet: t(n - 1) with the Gwet (2008) variance conditional "
                                    "on raters, upper bound capped at 1",
                           estimand="chance-corrected agreement with missing ratings", reference_candidates=("PF109",),
                           limitations=("VERIFY routes", "circular / bipolar / custom distances refused",
                                        "AC2 on nominal data refused")),
        "agree_kendall": cap("A04", "agree_kendall", design="m raters rank n subjects (complete)",
                             estimator="Kendall W with tie correction", inference="chi-square m(n - 1)W, df n - 1",
                             interval="none", estimand="concordance of rankings", reference_candidates=("PF109",),
                             limitations=("incomplete rankings refused", "all-tied rankings refused")),
        "agree_icc": cap("A05", "agree_icc", design="balanced complete subjects x raters (wide)",
                         estimator="ICC from one-/two-way ANOVA mean squares (McGraw & Wong 1996 forms)",
                         inference="F test of ICC = 0",
                         interval="exact F (one-way, consistency); approximate Satterthwaite-type (absolute agreement)",
                         estimand="intraclass correlation of the declared model / type / unit / rater universe",
                         reference_candidates=("PF046", "PF110"),
                         limitations=("unbalanced refused (use ICC_vc)", "rater universe must be declared",
                                      "negative estimates kept")),
        "agree_icc_vc": cap("A06", "agree_icc_vc", design="long format, unbalanced / crossed subjects x raters",
                            estimator="ICC_vc from lme4 REML variance components", engine="R lme4::lmer (REML)",
                            packages=("lme4",), inference="none",
                            interval="parametric bootstrap (lme4::bootMer, use.u = FALSE), percentile, seeded",
                            estimand="variance-component ICC (named separately from the ANOVA ICC)",
                            reference_candidates=("PF110", "PF113"),
                            limitations=("VERIFY route: ships only if its predeclared calibration passes (OWN-160-09)",
                                         "average-measure with varying k refused", "disconnected designs refused")),
        "agree_ba": cap("A07", "agree_ba", design="two methods, one row per subject",
                        estimator="bias, SD of differences and limits of agreement (B - A); log-ratio option",
                        inference="regression diagnostics (t)",
                        interval="bias: t; limits: exact (Carkeet 2015) or approximate (Bland & Altman 1999)",
                        estimand="limits of agreement between two methods", reference_candidates=("PF046", "PF110"),
                        limitations=("repeated rows refused", "log ratio needs positive values",
                                     "proportional bias diagnosed, never corrected automatically")),
        "agree_ba_repeated": cap("A08", "agree_ba_repeated", design="subjects with replicated A/B measurements (long)",
                                 estimator="Bland & Altman (2007) variance decomposition or LMM on the differences",
                                 engine="R stats / lme4", packages=("lme4",), inference="none",
                                 interval="MOVER (Zou 2013) for 'true value varies' (calibrated, MC-A08-MOVER); "
                                          "cluster (subject) bootstrap percentile selectable, labelled not calibrated",
                                 estimand="limits of agreement for a single future measurement by each method",
                                 reference_candidates=("PF110", "PF113"),
                                 limitations=("VERIFY route", "future comparison must be declared",
                                              "paired methods need replicates paired in time")),
        "agree_ccc": cap("A09", "agree_ccc", design="two measurements, one row per subject",
                         estimator="Lin (1989) CCC (n denominators); Pearson r separately", inference="none (CCC); t (r)",
                         interval="Fisher z with Lin's asymptotic variance", estimand="concordance correlation",
                         reference_candidates=("PF110",), limitations=("repeated rows refused", "both constant refused")),
        "agree_sem": cap("A09S", "agree_sem", design="one score with a declared reliability, or k occasion columns",
                         estimator="SEM = SD sqrt(1 - rel) or sqrt(MSE); MDC = z sqrt(2) SEM", inference="none",
                         interval="none", estimand="standard error of measurement and minimal detectable change",
                         reference_candidates=("PF110",),
                         limitations=("reliability outside [0, 1] refused", "MDC never labelled MCID")),
    }


def typed_body(result, cap, opts: dict) -> dict:
    """Schema 0.12 body of an agreement result: the stored numeric payload of the route (values from the R run, never
    display text), its sample and flags."""
    from ..core.typed_result import TypedResultError

    sup = result.values.get("supplement") or {}
    ag = sup.get("agreement") if isinstance(sup, dict) else None
    if not isinstance(ag, dict) or not ag.get("route"):
        raise TypedResultError(f"{result.kind}: no stored agreement payload")
    keep = {k: v for k, v in ag.items() if k not in ("matrix", "mean", "difference", "subjects", "pairwise", "all_forms",
                                                     "coincidence", "table", "weights", "k_per_subject")}
    for k, v in keep.items():
        if isinstance(v, str) and k not in ("route", "label", "model", "type", "unit", "universe", "direction", "scale",
                                            "loa_method", "ci_method", "partial_refusal", "categories", "raters",
                                            "interval_method", "withheld"):   # A08 interval label / withheld flag id
            raise TypedResultError(f"{result.kind}: non-numeric value {k!r}")
    return {"sample": {"n": ag.get("n"), "n_excluded": result.values.get("n_excluded", 0),
                       "rule": (BY_KEY[result.kind].missing_data if result.kind in BY_KEY else "")},
            "estimand": {"quantity": cap.estimand, "route": ag.get("route"), "label": ag.get("label"),
                         "confidence_level": opts.get("conf")},
            "descriptives": {"agreement": keep},
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in BY_KEY}
