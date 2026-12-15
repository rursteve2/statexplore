"""v1.6.0 workstream D: PCA and exploratory factor analysis routes F01-F08 (binding: docs/v1.6.0/binding/CONTRACTS.md
section 4; every convention is pinned in docs/v1.6.0/WS_EFA_NOTES.md section 1).

Four analyses (registered through extensions/ws_efa.py):
  fa_matrix     F03 correlation matrices (Pearson listwise / pairwise, polychoric, tetrachoric, mixed, consented
                smoothing) and F04 KMO / Bartlett
  fa_pca        F01 principal components (correlation or covariance), loadings in both definitions, scores, biplot
  fa_retention  F05 scree and parallel analysis (PCA and common-factor criteria), F06 Velicer MAP
  fa_efa        F02 ML / PAF / MINRES extraction, F07 rotations (pattern, structure, Phi), F08 geomin, factor scores,
                bootstrap stability
F09 (comparison, explicit selection, loading diagnostics) works on stored results: analysis/factor_compare.py.

Nothing is chosen automatically: the number of factors, extraction, rotation and items are the user's explicit
choices; retention criteria are descriptive. Refusals are typed (core.refusals ids declared in ws_efa.py).
"""
from __future__ import annotations

from typing import Any

from ..core.variables import Measure, Storage
from ..rbridge.codegen import r_num, r_str, r_vec
from .factor_r import FA_R
from .framework import AnalysisInputError, AnalysisSpec, Ctx, Option, Slot
from .route_refusals import RouteRefusal

FAMILY = "Factor analysis"
KEYS = ("fa_matrix", "fa_pca", "fa_retention", "fa_efa")
ROUTE_OF_KEY = {"fa_matrix": ("F03", "F04"), "fa_pca": ("F01",), "fa_retention": ("F05", "F06"),
                "fa_efa": ("F02", "F07", "F08")}
MAX_CATEGORIES = 8          # psych::polychoric max.cat
LATENT = ("polychoric", "tetrachoric", "mixed")
MATRIX_TYPES = [("pearson", "Pearson (listwise complete cases)"),
                ("pearson_pairwise", "Pearson (pairwise deletion; per-pair n and PD check)"),
                ("polychoric", "Polychoric (ordinal items; two-step, no correction)"),
                ("tetrachoric", "Tetrachoric (binary items; two-step, no correction)"),
                ("mixed", "Mixed: Pearson / polyserial / polychoric (continuous + ordinal items)")]
DECLARED_TYPES = [("pearson_complete", "Pearson from complete data"), ("pearson_pairwise", "Pearson, pairwise deletion"),
                  ("polychoric", "Polychoric / tetrachoric"), ("unknown", "Unknown / other")]
TYPE_LABEL = dict(MATRIX_TYPES) | {"covariance": "covariance (listwise)", "pearson_complete": "Pearson (declared, "
                                   "complete data)", "unknown": "declared matrix of unknown type"}
ROTATIONS = [("none", "None (unrotated)"), ("varimax", "Varimax (orthogonal)"), ("quartimax", "Quartimax (orthogonal)"),
             ("equamax", "Equamax (orthogonal; Crawford-Ferguson kappa = m/(2p))"),
             ("oblimin", "Oblimin (oblique; gamma = 0, quartimin)"), ("promax", "Promax (oblique; power 4)"),
             ("geomin_oblique", "Geomin (oblique; delta = 0.01)"),
             ("geomin_orthogonal", "Geomin (orthogonal; delta = 0.01)")]
OBLIQUE = {"oblimin", "promax", "geomin_oblique"}
METHODS = [("ml", "Maximum likelihood (ML)"), ("pa", "Principal axis factoring (PAF, iterated)"),
           ("minres", "Minimum residual (MINRES / ULS)")]

ITEMS = Slot("items", "Items", "any", 2, 100)
CLUSTER = Slot("cluster", "Cluster (optional: bootstrap resamples clusters)", "any", 0, 1)
INPUT = Option("input", "Input", "choice", "raw", [("raw", "Raw data (one row per respondent)"),
                                                   ("matrix", "Correlation matrix (the selected columns, p rows)")])
MATRIX = Option("matrix", "Correlation matrix", "choice", "pearson", MATRIX_TYPES)
DECLARED = Option("matrix_type", "Declared type of the input matrix", "choice", "unknown", DECLARED_TYPES)
N_OBS = Option("n_obs", "Sample size of the input matrix (0 = unknown)", "int", 0, min=0, max=10**8)
ORD_OK = Option("ordinal_as_interval", "Treat ordinal / binary item codes as interval scores (confirm)", "bool", False)
SMOOTH = Option("smooth", "Smoothing of a non-positive-definite matrix", "choice", "none",
                [("none", "None (refuse a non-PD matrix)"),
                 ("eigen_consented", "Eigenvalue smoothing (psych::cor.smooth) - needs consent")])
SMOOTH_OK = Option("smooth_consent", "I consent to smoothing (the original matrix is kept and compared)", "bool", False)
COMMON = [INPUT, MATRIX, DECLARED, N_OBS, ORD_OK, SMOOTH, SMOOTH_OK]

# ------------------------------------------------------------------------------------------------------ checks


def _refuse(rid: str, detail: str = "") -> None:
    raise RouteRefusal(rid, detail)


def _matrix_frame(ds, items: list[str]):
    return ds.analysis_frame(items)


def _ordinal_codes(ds, name: str, col):
    """Rank positions 1..K of the declared category order (latent-response matrices)."""
    from .eda import category_codes

    codes, _labels = category_codes(ds, name)
    pos = {c: i + 1 for i, c in enumerate(codes)}
    return col.map(lambda x: pos.get(x) if x == x else x), len(codes)


def _common_check(ds, vars_: dict, opts: dict, *, need_raw: bool = False) -> None:
    items = vars_.get("items", [])
    if opts.get("smooth") == "eigen_consented" and not opts.get("smooth_consent"):
        _refuse("f03.matrix.hidden_smoothing", "smoothing was selected without the explicit consent")
    if opts.get("input") == "matrix":
        if need_raw:
            return
        _check_matrix_input(ds, items, opts)
        return
    frame = _matrix_frame(ds, items)
    mtype = opts.get("matrix", "pearson")
    for n in items:
        v = ds.var(n)
        if v.is_categorical and v.measure is Measure.NOMINAL and len(ds.levels(n)) > 2:
            raise AnalysisInputError(f"{v.display_name} is nominal: factor analysis needs ordered item scores. "
                                     "Declare it ordinal if its categories are ordered, or leave it out.")
        if v.is_categorical and v.storage is not Storage.NUMERIC and mtype not in LATENT:
            raise AnalysisInputError(f"{v.display_name} has text categories: recode it to numbers first, or use a "
                                     "polychoric / tetrachoric matrix.")
    complete = frame.dropna()
    const = [ds.var(n).display_name for n in items if complete[n].nunique() < 2]
    if mtype != "pearson_pairwise" and const:
        _refuse("f01.pca.constant_column", ", ".join(const))
    if mtype in ("pearson", "pearson_pairwise"):
        cat = [ds.var(n).display_name for n in items if ds.var(n).is_categorical]
        if cat and not opts.get("ordinal_as_interval"):
            _refuse("f03.matrix.ordinal_unconfirmed", ", ".join(cat))
    if mtype == "pearson_pairwise":
        ok = frame.notna().astype(int)
        pn = ok.T.dot(ok)
        low = [(a, b) for i, a in enumerate(items) for b in items[i + 1:] if pn.loc[a, b] < 3]
        if low:
            a, b = low[0]
            raise AnalysisInputError(f"Pairwise deletion: {ds.var(a).display_name} and {ds.var(b).display_name} are "
                                     f"observed together in {int(pn.loc[a, b])} row(s); a correlation needs at least "
                                     "3. Use listwise complete cases or choose other items.")
        for n in items:
            if frame[n].dropna().nunique() < 2:
                _refuse("f01.pca.constant_column", ds.var(n).display_name)
    if mtype in LATENT:
        _latent_check(ds, items, complete, mtype)
    if len(complete) < 3 and mtype != "pearson_pairwise":
        raise AnalysisInputError(f"Only {len(complete)} complete rows on these items.")


def _latent_check(ds, items: list[str], complete, mtype: str) -> None:
    ordinal = [n for n in items if ds.var(n).is_categorical]
    cont = [n for n in items if not ds.var(n).is_categorical]
    if mtype == "mixed":
        if not ordinal or not cont:
            raise AnalysisInputError("A mixed matrix needs at least one continuous and one ordinal item; use Pearson "
                                     "or polychoric for items of one kind.")
    elif cont:
        raise AnalysisInputError(f"{ds.var(cont[0]).display_name} is continuous: a {mtype} matrix needs categorical "
                                 "(ordinal / binary) items. Use the mixed matrix or Pearson.")
    cols, bad = {}, []
    for n in ordinal:
        codes, k = _ordinal_codes(ds, n, complete[n])
        if k > MAX_CATEGORIES:
            raise AnalysisInputError(f"{ds.var(n).display_name} has {k} categories; polychoric correlations are "
                                     f"limited to {MAX_CATEGORIES} (treat it as continuous, or recode explicitly).")
        if mtype == "tetrachoric" and k != 2:
            raise AnalysisInputError(f"{ds.var(n).display_name} has {k} categories: tetrachoric needs binary items "
                                     "(use polychoric).")
        obs = codes.nunique()
        if obs < k:
            bad.append(f"{ds.var(n).display_name}: {obs} of {k} declared categories observed")
        cols[n] = codes
    for i, a in enumerate(ordinal):
        for b in ordinal[i + 1:]:
            import pandas as pd

            tb = pd.crosstab(cols[a], cols[b])
            empty = int((tb.to_numpy() == 0).sum())
            if empty:
                bad.append(f"{ds.var(a).display_name} x {ds.var(b).display_name}: {empty} empty cell(s)")
    if bad:
        _refuse("f03.polychoric.sparse_cells", "; ".join(bad[:6]) + (" ..." if len(bad) > 6 else ""))


MATRIX_TOL = 1e-8


def _check_matrix_input(ds, items: list[str], opts: dict) -> None:
    import numpy as np

    frame = ds.analysis_frame(items)
    p = len(items)
    M = frame.to_numpy(dtype=float)
    if M.shape[0] != p:
        raise AnalysisInputError(f"Correlation-matrix input: the {p} selected columns must have exactly {p} rows (the "
                                 f"matrix), found {M.shape[0]} (after filters).")
    if not np.all(np.isfinite(M)):
        raise AnalysisInputError("Correlation-matrix input: the matrix has missing or non-finite entries.")
    if np.max(np.abs(M - M.T)) > MATRIX_TOL:
        raise AnalysisInputError("Correlation-matrix input: the matrix is not symmetric (|r_ij - r_ji| > 1e-8).")
    if np.max(np.abs(np.diag(M) - 1)) > MATRIX_TOL:
        raise AnalysisInputError("Correlation-matrix input: the diagonal must be 1 (a correlation matrix).")
    if np.max(np.abs(M)) > 1 + MATRIX_TOL:
        raise AnalysisInputError("Correlation-matrix input: an entry exceeds 1 in absolute value.")
    n = int(opts.get("n_obs") or 0)
    if n and n <= p:
        raise AnalysisInputError(f"Sample size n = {n} must exceed the number of items ({p}).")


# --------------------------------------------------------------------------------------------- R script pieces

def _recode_lines(ctx: Ctx, latent: bool) -> list[str]:
    """Categorical items -> numeric codes (interval treatment) or declared-order ranks 1..K (latent matrices)."""
    from .eda import category_codes

    out = []
    for name in ctx.vars.get("items", []):
        if ctx.ds.var(name).is_categorical:
            a = ctx.a(name)
            codes, labels = category_codes(ctx.ds, name)
            vals = list(range(1, len(codes) + 1)) if latent else [float(c) for c in codes]
            out.append(f"sx_d${a} <- {r_vec([float(v) for v in vals])}[match(as.character(sx_d${a}), "
                       f"{r_vec(labels)})]")
    return out


def _prologue(ctx: Ctx, extra_slots: tuple[str, ...] = ()) -> list[str]:
    items = ctx.aliases("items")
    o = ctx.opts
    lines = [FA_R, f"sx_items <- {r_vec(items)}", "sx_lab <- unname(sx_names[sx_items])", "sx_checks <- character(0)",
             "sx_notes <- character(0)",
             "sx_part_refusals <- list()",
             "sx_note_refusal <- function(id, detail) { sx_part_refusals[[length(sx_part_refusals) + 1]] <<- "
             "list(id = id, detail = detail) }"]
    if o.get("input") == "matrix":
        n = int(o.get("n_obs") or 0)
        lines += ["sx_input <- \"matrix\"",
                  "sx_R0 <- as.matrix(dat[, sx_items, drop = FALSE]); storage.mode(sx_R0) <- \"double\"",
                  "sx_d <- dat[0, sx_items, drop = FALSE]",
                  f"sx_n <- {n if n else 'NA_real_'}", f"sx_declared <- {r_str(o.get('matrix_type', 'unknown'))}",
                  "sx_X <- NULL; sx_rows <- integer(0)"]
        return lines
    used = items + [a for s in extra_slots for a in ctx.aliases(s)]
    mtype = o.get("matrix", "pearson")
    if mtype == "pearson_pairwise":
        lines.append("sx_d <- dat[rowSums(!is.na(dat[, sx_items, drop = FALSE])) > 0, " + r_vec(used) + ", drop = FALSE]")
    else:
        lines.append(f"sx_d <- sx_complete(dat, {r_vec(used)})")
    lines += _recode_lines(ctx, latent=mtype in LATENT)
    lines += ["sx_input <- \"raw\"",
              "sx_X <- as.matrix(sx_d[, sx_items, drop = FALSE]); storage.mode(sx_X) <- \"double\"",
              "colnames(sx_X) <- sx_items; sx_n <- nrow(sx_X); sx_rows <- as.integer(rownames(sx_d))",
              "sx_n_excluded <- nrow(dat) - nrow(sx_d)"]
    return lines


# OWN-160-19 (2026-12-15): consented smoothing stays a SENSITIVITY DISPLAY only; KMO / Bartlett / EFA on the smoothed
# matrix stay refused, and the refusal says why (emitted only into scripts that request consented smoothing, so every
# other script is byte-identical).
SMOOTH_SENSITIVITY_ONLY = ("the consented smoothing is a sensitivity display only (owner decision OWN-160-19): KMO, "
                           "Bartlett and factor extraction are never computed on the smoothed matrix; the smoothed "
                           "matrix and the sensitivity table are shown for comparison with the original. Resolve the "
                           "non-positive-definite matrix instead (listwise complete cases, collinear items, sparse "
                           "categories)")


def _smoothing_requested(o: dict) -> bool:
    return o.get("smooth") == "eigen_consented" and bool(o.get("smooth_consent"))


def _matrix_step(ctx: Ctx, basis: str = "") -> list[str]:
    """R: build `sx_M` = list(R, n, type, label, bartlett_ok, fit_ok, smoothed, R_orig, thresholds, pair_n, eig)."""
    o = ctx.opts
    smooth = o.get("smooth") == "eigen_consented" and o.get("smooth_consent")
    if o.get("input") == "matrix":
        decl = o.get("matrix_type", "unknown")
        L = ["sx_M <- list(R = (sx_R0 + t(sx_R0)) / 2, n = sx_n, type = sx_declared, thresholds = NULL, pair_n = NULL,",
             "  checks = character(0)); diag(sx_M$R) <- 1; dimnames(sx_M$R) <- list(sx_lab, sx_lab)",
             f"sx_M$label <- {r_str(TYPE_LABEL.get(decl, decl) + ' (matrix input)')}",
             f"sx_M$bartlett_ok <- {'TRUE' if decl == 'pearson_complete' else 'FALSE'}",
             "sx_M$fit_ok <- sx_M$bartlett_ok"]
    else:
        mtype = basis or o.get("matrix", "pearson")
        if mtype == "mixed":
            ordinal = [ctx.a(n) for n in ctx.vars["items"] if ctx.ds.var(n).is_categorical]
            cont = [ctx.a(n) for n in ctx.vars["items"] if not ctx.ds.var(n).is_categorical]
            L = [f"sx_M <- sx_fa_mixed(sx_X, cont = {r_vec(cont)}, ord = {r_vec(ordinal)}, lab = sx_lab)"]
        else:
            L = [f"sx_M <- sx_fa_matrix(sx_X, {r_str(mtype)}, sx_lab)",
                 "if (!is.null(sx_M$constant)) sx_fa_refuse(\"f01.pca.constant_column\", paste(sx_M$constant, "
                 "collapse = \", \"))"]
        L += [f"sx_M$label <- {r_str(TYPE_LABEL.get(mtype, mtype))}",
              f"sx_M$bartlett_ok <- {'TRUE' if mtype in ('pearson', 'covariance') else 'FALSE'}",
              f"sx_M$fit_ok <- {'TRUE' if mtype in ('pearson', 'covariance') else 'FALSE'}"]
    L += ["sx_checks <- c(sx_checks, sx_M$checks[nzchar(sx_M$checks) & sx_M$checks != \"psych: \"])",
          "if (any(!is.finite(sx_M$R))) sx_fa_refuse(\"f02.efa.non_pd\", \"the correlation matrix has undefined "
          "(NA / infinite) entries\")",
          "sx_M$eig <- sx_fa_eig(sx_M$R); sx_M$smoothed <- FALSE; sx_M$R_orig <- sx_M$R"]
    if smooth:
        L += ["if (!sx_M$eig$pd) {",
              "  sq <- sx_fa_quiet(psych::cor.smooth(sx_M$R)); sx_M$R <- sq$value; dimnames(sx_M$R) <- list(sx_lab, sx_lab)",
              "  sx_M$smoothed <- TRUE; sx_M$eig_orig <- sx_M$eig; sx_M$eig <- sx_fa_eig(sx_M$R)",
              "  if (!sx_M$eig$pd) sx_checks <- c(sx_checks, paste0(\"psych::cor.smooth sets negative eigenvalues to 100 x \",",
              "    \"machine epsilon: the smoothed matrix is still numerically singular (smallest eigenvalue \",",
              "    format(min(sx_M$eig$values), digits = 3), \" <= 1e-10 x largest), so KMO, Bartlett and factor extraction \",",
              "    \"remain refused on it.\"))",
              "  sx_M$bartlett_ok <- FALSE; sx_M$fit_ok <- FALSE; sx_M$label <- paste0(sx_M$label, \", SMOOTHED (consented)\")",
              "  sx_checks <- c(sx_checks, paste0(\"The matrix was not positive definite and was smoothed with your consent \",",
              "    \"(psych::cor.smooth); every result below is labelled 'smoothed'; the original matrix and the sensitivity \",",
              "    \"table are kept.\"))",
              "}"]
    return L


def _matrix_tables() -> list[str]:
    """R: tables describing sx_M (matrix, diagnostics, eigenvalues, thresholds, pairwise n, smoothing sensitivity)."""
    return [
        "sx_mat_tables <- function() {",
        "  e <- sx_M$eig; p <- ncol(sx_M$R)",
        "  diag_tab <- data.frame(quantity = c(\"matrix type\", \"n\", \"items\", \"smallest eigenvalue\",",
        "    \"largest eigenvalue\", \"positive definite\", \"numerical rank\", \"log determinant\", \"smoothed\"),",
        "    value = c(sx_M$label, if (is.na(sx_M$n)) \"unknown\" else format(sx_M$n), p, format(min(e$values), digits = 17),",
        "      format(max(e$values), digits = 17), if (e$pd) \"yes\" else \"NO\", e$rank,",
        "      if (e$pd) format(as.numeric(determinant(sx_M$R)$modulus), digits = 17) else \"undefined (not PD)\",",
        "      if (sx_M$smoothed) \"yes (consented)\" else \"no\"), stringsAsFactors = FALSE)",
        "  tabs <- list(",
        "    sx_table(\"Analysed correlation matrix\", stats::setNames(as.data.frame(sx_M$R), sx_lab), row_names = sx_lab,",
        "      notes = paste0(sx_M$label, \"; n = \", if (is.na(sx_M$n)) \"unknown\" else sx_M$n,",
        "        if (!is.null(sx_M$pair_n)) \" (smallest pairwise n; see the pairwise-n table)\" else \"\", \".\")),",
        "    sx_table(\"Matrix diagnostics\", diag_tab, notes = paste0(\"Positive definite = smallest eigenvalue > 1e-10 x \",",
        "      \"largest. Eigenvalues at or below that are counted as zero (rank); nothing is smoothed or ridged unless \",",
        "      \"you consented.\")),",
        "    sx_table(\"Eigenvalues of the analysed matrix\", data.frame(rank = seq_len(p), eigenvalue = e$values,",
        "      zero = e$values <= e$tol), notes = \"Unreduced eigenvalues (diagonal 1).\"))",
        "  if (!is.null(sx_M$thresholds)) {",
        "    th <- sx_M$thresholds; if (is.null(dim(th))) th <- matrix(th, ncol = 1, dimnames = list(names(th), NULL))",
        "    th <- as.matrix(th); k <- ncol(th)",
        "    td <- data.frame(item = unname(sx_names[rownames(th)]), stringsAsFactors = FALSE)",
        "    for (j in seq_len(k)) td[[paste0(\"threshold_\", j)]] <- as.numeric(th[, j])",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Thresholds (latent-response scale)\", td, notes = paste0(\"Two-step: \",",
        "      \"thresholds = qnorm of each item's cumulative marginal proportions (listwise sample), correct = 0.\"))",
        "  }",
        "  if (!is.null(sx_M$pair_n)) {",
        "    pn <- as.data.frame(sx_M$pair_n); names(pn) <- sx_lab",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Pairwise n\", pn, row_names = sx_lab, notes = paste0(\"Rows observed for \",",
        "      \"each pair (pairwise deletion): each correlation uses a different sample.\"))",
        "  }",
        "  if (sx_M$smoothed) {",
        "    eo <- sx_M$eig_orig$values",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Smoothing sensitivity\", data.frame(rank = seq_len(p),",
        "      eigenvalue_original = eo, eigenvalue_smoothed = e$values), notes = paste0(\"Max |r_smoothed - r_original| = \",",
        "      format(max(abs(sx_M$R - sx_M$R_orig)), digits = 6), \". Original matrix: see 'Original (unsmoothed) matrix'.\"))",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Original (unsmoothed) matrix\", stats::setNames(as.data.frame(sx_M$R_orig),",
        "      sx_lab), row_names = sx_lab)",
        "  }",
        "  tabs",
        "}",
    ]


def _matrix_values() -> str:
    return ("list(type = sx_M$type, label = sx_M$label, n = sx_M$n, R = lapply(seq_len(ncol(sx_M$R)), function(i) "
            "I(unname(sx_M$R[i, ]))), eigenvalues = I(sx_M$eig$values), pd = sx_M$eig$pd, rank = sx_M$eig$rank, "
            "smoothed = sx_M$smoothed, items = I(sx_lab), input = sx_input)")


def _epilogue() -> list[str]:
    return ["sx_result <- tryCatch(sx_main(), sx_fa_refusal = function(e) list(tables = list(),",
            "  refusal = list(id = e$id, detail = e$detail), n_used = if (is.null(sx_X)) sx_n else nrow(sx_X),",
            "  n_excluded = if (exists(\"sx_n_excluded\")) sx_n_excluded else 0))"]


def _refusal_rows_r() -> str:
    return ("sx_refusal_values <- function() lapply(sx_part_refusals, function(r) list(id = r$id, detail = r$detail))")


# --------------------------------------------------------------------------------------------- fa_matrix (F03/F04)

def _matrix_check(ds, vars_: dict, opts: dict) -> None:
    _common_check(ds, vars_, opts)


def _build_matrix(ctx: Ctx) -> str:
    sm = _smoothing_requested(ctx.opts)
    kmo_extra = (f", if (isTRUE(sx_M$smoothed)) {r_str('; ' + SMOOTH_SENSITIVITY_ONLY)} else \"\"" if sm else "")
    kmo_check = ('    \"refused on it [f04.kmo.singular]. \", if (isTRUE(sx_M$smoothed)) '
                 + r_str(SMOOTH_SENSITIVITY_ONLY[0].upper() + SMOOTH_SENSITIVITY_ONLY[1:] + ".")
                 + ' else \"Nothing was smoothed.\"))' if sm else
                 '    \"refused on it [f04.kmo.singular]. Nothing was smoothed.\"))')
    L = _prologue(ctx) + _matrix_step(ctx) + _matrix_tables() + [_refusal_rows_r()] + [
        "sx_main <- function() {",
        "  tabs <- sx_mat_tables(); R <- sx_M$R; p <- ncol(R)",
        "  kmo <- NULL; bt <- NULL",
        "  if (!sx_M$eig$pd) {",
        "    sx_note_refusal(\"f04.kmo.singular\", paste0(\"smallest eigenvalue \", format(min(sx_M$eig$values), digits = 6),",
        "      \" (rank \", sx_M$eig$rank, \" of \", p, \")\"" + kmo_extra + "))",
        "  } else {",
        "    kmo <- sx_fa_kmo(R)",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Sampling adequacy (KMO)\", data.frame(item = c(sx_lab, \"Overall KMO\"),",
        "      msa = c(kmo$msa, kmo$kmo), stringsAsFactors = FALSE), notes = paste0(\"Kaiser-Meyer-Olkin: sum r^2 / (sum r^2 + \",",
        "      \"sum partial r^2) over off-diagonal pairs; partial correlations from the anti-image R^-1. Descriptive: \",",
        "      \"there is no universal cutoff.\"))",
        "    pc <- as.data.frame(kmo$partial); names(pc) <- sx_lab",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Anti-image partial correlations\", pc, row_names = sx_lab)",
        "  }",
        "  bart <- data.frame(statistic = \"Bartlett's test of sphericity\", chi2 = NA_real_, df = NA_real_, p = NA_real_,",
        "    log10_p = NA_real_, n = if (is.na(sx_M$n)) NA_real_ else sx_M$n, status = \"refused\", refusal_id = \"\",",
        "    stringsAsFactors = FALSE)",
        "  if (!sx_M$eig$pd) { bart$refusal_id <- \"f04.kmo.singular\"",
        "  } else if (!sx_M$bartlett_ok) { bart$refusal_id <- \"f04.bartlett.invalid_matrix\"",
        "    sx_note_refusal(\"f04.bartlett.invalid_matrix\", paste0(\"the analysed matrix is \", sx_M$label))",
        "  } else if (is.na(sx_M$n)) { bart$refusal_id <- \"f04.bartlett.n_unknown\"",
        "    sx_note_refusal(\"f04.bartlett.n_unknown\", \"no sample size was declared for the input matrix\")",
        "  } else { bt <- sx_fa_bartlett(R, sx_M$n)",
        "    bart$chi2 <- bt$chi2; bart$df <- bt$df; bart$p <- bt$p; bart$log10_p <- bt$log10_p; bart$status <- \"ok\" }",
        "  tabs[[length(tabs) + 1]] <- sx_table(\"Bartlett's test of sphericity\", bart, notes = paste0(\"chi2 = -(n - 1 - \",",
        "    \"(2p + 5)/6) ln|R|, df = p(p - 1)/2; valid only for a Pearson matrix from complete multivariate-normal data with \",",
        "    \"known n. A significant result says only that R is not the identity.\"))",
        "  vals <- list(factor = list(route = \"F03/F04\", matrix = " + _matrix_values() + ",",
        "    kmo = if (is.null(kmo)) NULL else list(overall = kmo$kmo, msa = I(unname(kmo$msa))),",
        "    bartlett = if (is.null(bt)) NULL else bt, refusals = sx_refusal_values(),",
        "    thresholds = if (is.null(sx_M$thresholds)) NULL else lapply(seq_len(NROW(sx_M$thresholds)), function(i)",
        "      I(unname(as.numeric(as.matrix(sx_M$thresholds)[i, ])))),",
        "    pair_n = if (is.null(sx_M$pair_n)) NULL else lapply(seq_len(nrow(sx_M$pair_n)), function(i) I(unname(sx_M$pair_n[i, ])))))",
        "  if (!sx_M$eig$pd) sx_checks <- c(sx_checks, paste0(\"The analysed matrix is not positive definite (smallest \",",
        "    \"eigenvalue \", format(min(sx_M$eig$values), digits = 6), \"); KMO, Bartlett and any factor extraction are \",",
        kmo_check,
        "  list(tables = tabs, values = vals, checks = sx_checks, notes = sx_notes, n_used = if (is.null(sx_X)) sx_n else nrow(sx_X),",
        "       n_excluded = if (exists(\"sx_n_excluded\")) sx_n_excluded else 0)",
        "}",
    ] + _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------- fa_pca (F01)

def _pca_check(ds, vars_: dict, opts: dict) -> None:
    if opts.get("input") == "matrix" and opts.get("scores", "none") != "none":
        _refuse("f01.pca.matrix_only_scores", "scores were requested for a correlation-matrix input")
    if opts.get("input") == "matrix" and opts.get("basis") == "covariance":
        raise AnalysisInputError("A covariance-matrix PCA needs raw data (the matrix input is a correlation matrix).")
    if opts.get("basis") == "covariance" and opts.get("matrix", "pearson") != "pearson" and opts.get("input") != "matrix":
        raise AnalysisInputError("Covariance PCA uses the listwise covariance matrix: choose the Pearson (listwise) "
                                 "matrix.")
    _common_check(ds, vars_, opts)
    k = int(opts.get("n_comp") or 0)
    if k > len(vars_.get("items", [])):
        raise AnalysisInputError(f"Components kept ({k}) cannot exceed the number of items.")


def _build_pca(ctx: Ctx) -> str:
    o = ctx.opts
    basis = o.get("basis", "correlation")
    cov = basis == "covariance"
    scores = o.get("scores", "none")
    k = int(o.get("n_comp") or 0)
    rot = o.get("rotate", "none")
    L = _prologue(ctx) + _matrix_step(ctx, "covariance" if cov else "") + [_refusal_rows_r()] + [
        f"sx_cov <- {'TRUE' if cov else 'FALSE'}",
        "sx_main <- function() {",
        "  R <- sx_M$R; p <- ncol(R)",
        "  A <- if (sx_cov) sx_M$S else R; dimnames(A) <- list(sx_lab, sx_lab)",
        "  e <- eigen(A, symmetric = TRUE); lam <- e$values; tol <- 1e-10 * max(abs(lam))",
        "  V <- e$vectors; s <- sx_fa_signs(V); V <- V %*% diag(s, p)",
        f"  k <- {k if k else 'p'}",
        "  zero <- lam <= tol; rk <- sum(!zero)",
        "  if (any(zero)) sx_checks <<- c(sx_checks, paste0(\"Rank deficient: \", sum(zero), \" eigenvalue(s) <= 1e-10 x the \",",
        "    \"largest are reported as zero (no ridge) [f01.pca.rank_deficient]; those components have no standardized \",",
        "    \"scores.\"))",
        "  sdv <- if (sx_cov) sqrt(diag(A)) else rep(1, p)",
        "  lamp <- pmax(lam, 0)",
        "  Lc <- V %*% diag(sqrt(lamp), p) / sdv",
        "  cn <- paste0(\"PC\", seq_len(p))",
        "  ev <- data.frame(component = cn, eigenvalue = lam, eigenvalue_zero = zero, percent = 100 * lam / sum(diag(A)),",
        "    cumulative_percent = 100 * cumsum(lam) / sum(diag(A)), stringsAsFactors = FALSE)",
        "  vt <- as.data.frame(V[, 1:k, drop = FALSE]); names(vt) <- cn[1:k]",
        "  lt <- as.data.frame(Lc[, 1:k, drop = FALSE]); names(lt) <- cn[1:k]",
        "  basis_lab <- if (sx_cov) \"covariance matrix (n - 1)\" else paste0(\"correlation matrix (\", sx_M$label, \")\")",
        "  tabs <- list(",
        "    sx_table(\"Eigenvalues and explained variance\", ev, notes = paste0(\"PCA of the \", basis_lab, \"; % of the \",",
        "      \"trace (total variance). Components are not common factors: they reproduce total, not shared, variance.\")),",
        "    sx_table(\"Component loadings: eigenvector coefficients\", vt, row_names = sx_lab, notes = paste0(\"Unit-length \",",
        "      \"eigenvectors V; sign rule: the largest-|coefficient| of each component is positive (signs are arbitrary).\")),",
        "    sx_table(\"Component loadings: variable-component correlations\", lt, row_names = sx_lab, notes = paste0(",
        "      if (sx_cov) \"V sqrt(eigenvalue) / SD of the item\" else \"V sqrt(eigenvalue)\",",
        "      \" = correlation of each item with each component.\")))",
        "  vals <- list(route = \"F01\", basis = if (sx_cov) \"covariance\" else \"correlation\", matrix = " + _matrix_values() + ",",
        "    eigenvalues = I(lam), vectors = lapply(seq_len(p), function(i) I(V[i, ])),",
        "    loadings_corr = lapply(seq_len(p), function(i) I(Lc[i, ])), n_comp = k, rank = rk, sd = I(sdv))",
    ]
    if rot == "varimax":
        L += [
            "  if (k >= 2) {",
            f"    rr <- sx_fa_rotate(Lc[, 1:k, drop = FALSE], \"varimax\", seed = {int(o.get('rot_seed', 1606))})",
            "    if (isTRUE(rr$failed)) sx_fa_refuse(\"f07.rot.nonconvergence\", \"varimax of the components did not converge\")",
            "    rt <- as.data.frame(rr$P); names(rt) <- paste0(\"RC\", seq_len(k))",
            "    tabs[[length(tabs) + 1]] <- sx_table(\"Rotated components (varimax)\", rt, row_names = sx_lab, notes = paste0(",
            "      \"Varimax (GPArotation, Kaiser normalization, identity + 50 seeded starts, criterion \", format(rr$criterion,",
            "      digits = 10), \"). Rotated COMPONENTS, not common factors; rotation does not change their total variance.\"))",
            "    vals$rotated = lapply(seq_len(p), function(i) I(rr$P[i, ])); vals$rotation_criterion <- rr$criterion",
            "  } else sx_checks <<- c(sx_checks, \"Rotation needs at least 2 components; none was applied.\")",
        ]
    if scores != "none":
        L += [
            "  mu <- colMeans(sx_X); sdz <- apply(sx_X, 2, stats::sd)",
            "  Z <- if (sx_cov) sweep(sx_X, 2, mu) else scale(sx_X, center = mu, scale = sdz)",
            "  Sc <- Z %*% V[, 1:k, drop = FALSE]",
            "  if (" + ("TRUE" if scores == "standardized" else "FALSE") + ") {",
            "    d <- sqrt(lam[1:k]); d[zero[1:k]] <- NA_real_; Sc <- sweep(Sc, 2, d, `/`) }",
            "  sc <- data.frame(row = sx_rows, Sc); names(sc) <- c(\"row\", cn[1:k])",
            "  tabs[[length(tabs) + 1]] <- sx_table(\"Component scores\", sc, notes = paste0(\"Z V with Z = \",",
            "    if (sx_cov) \"centred\" else \"standardized (n - 1 SD)\", \" items; training means / SDs frozen (values). \",",
            f"    {r_str('Standardized: divided by sqrt(eigenvalue). ' if scores == 'standardized' else '')},",
            "    \"Rows with a missing item have no score: \", sx_n_excluded, \" excluded.\"))",
            "  vals$scores <- list(rows = I(sx_rows), kind = " + r_str(scores) + ", center = I(unname(mu)), scale = I(unname(sdz)),",
            "    values = lapply(seq_len(k), function(j) I(unname(Sc[, j]))))",
            # biplot (first two components)
            "  if (p >= 2 && rk >= 2) {",
            "    Zs <- if (sx_cov) sweep(sx_X, 2, mu) else scale(sx_X, center = mu, scale = sdz)",
            "    sv <- svd(Zs); U <- sv$u[, 1:2] %*% diag(sign(colSums(sv$v[, 1:2] * V[, 1:2])), 2); D <- sv$d[1:2]",
            "    nn <- nrow(Zs)",
            f"    a <- {int(o.get('biplot_alpha', 1))}",
            "    G <- if (a == 1) U %*% diag(D, 2) else sqrt(nn - 1) * U",
            "    H <- if (a == 1) V[, 1:2] else V[, 1:2] %*% diag(D, 2) / sqrt(nn - 1)",
            "    vals$biplot <- list(alpha = a, rows = lapply(1:2, function(j) I(G[, j])), columns = lapply(1:2, function(j) I(H[, j])),",
            "      label = if (a == 1) \"alpha = 1 (row principal / form biplot): rows = scores U D, columns = V\" else",
            "        \"alpha = 0 (column principal / covariance biplot): rows = sqrt(n - 1) U, columns = V D / sqrt(n - 1)\")",
            "    grDevices::png(" + r_str(ctx.plot_paths[1]) + ", width = 7, height = 6, units = \"in\", res = 110)",
            "    sc_h <- max(abs(G)) / max(abs(H)) * 0.8",
            "    graphics::plot(G[, 1], G[, 2], pch = 20, col = \"grey50\", xlab = \"Component 1\", ylab = \"Component 2\",",
            "      main = paste0(\"Biplot, \", vals$biplot$label), cex.main = 0.75, asp = 1)",
            "    graphics::arrows(0, 0, H[, 1] * sc_h, H[, 2] * sc_h, length = 0.08, col = \"firebrick\")",
            "    graphics::text(H[, 1] * sc_h, H[, 2] * sc_h, sx_lab, pos = 3, cex = 0.7, col = \"firebrick\")",
            "    graphics::mtext(paste0(\"Arrows drawn x\", format(signif(sc_h, 3)), \" (display scale only)\"), side = 1, line = 4, cex = 0.7)",
            "    grDevices::dev.off()",
            "  }",
        ]
    L += [
        "  grDevices::png(" + r_str(ctx.plot_paths[0]) + ", width = 7, height = 4.5, units = \"in\", res = 110)",
        "  graphics::plot(seq_len(p), lam, type = \"b\", pch = 19, xlab = \"Component\", ylab = \"Eigenvalue\",",
        "    main = \"Scree plot (PCA eigenvalues; descriptive)\")",
        "  grDevices::dev.off()",
        "  vals$refusals <- sx_refusal_values()",
        "  list(tables = tabs, values = list(factor = vals), checks = sx_checks, notes = sx_notes, n_used = if (is.null(sx_X)) sx_n else nrow(sx_X),",
        "       n_excluded = if (exists(\"sx_n_excluded\")) sx_n_excluded else 0)",
        "}",
    ]
    L += _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------ fa_retention (F05/F06)

def _retention_check(ds, vars_: dict, opts: dict) -> None:
    if opts.get("auto_select"):
        _refuse("f05.retention.auto_select", "automatic selection of the number of factors was requested")
    mtype = opts.get("matrix", "pearson")
    if opts.get("pa") and opts.get("input") == "matrix":
        raise AnalysisInputError("Parallel analysis needs raw data (the null replicates resample rows); with a "
                                 "matrix input use the scree and MAP criteria.")
    if opts.get("pa") and mtype in ("polychoric", "tetrachoric") and opts.get("pa_null") == "normal":
        _refuse("f05.pa.ordinal_normal_null", "a multivariate-normal null was requested for a polychoric matrix")
    if opts.get("pa") and mtype in ("pearson_pairwise", "mixed"):
        raise AnalysisInputError("Parallel analysis is offered for listwise Pearson, polychoric and tetrachoric "
                                 "matrices; choose one of those.")
    _common_check(ds, vars_, opts)


def _build_retention(ctx: Ctx) -> str:
    o = ctx.opts
    mtype = o.get("matrix", "pearson") if o.get("input") != "matrix" else "declared"
    latent = mtype in ("polychoric", "tetrachoric")
    B = int(o.get("pa_B", 1000))
    capped = latent and B > 500
    if capped:
        B = 500
    L = _prologue(ctx) + _matrix_step(ctx) + _matrix_tables() + [_refusal_rows_r()] + [
        "sx_main <- function() {",
        "  R <- sx_M$R; p <- ncol(R)",
        "  if (!sx_M$eig$pd) sx_fa_refuse(\"f06.map.singular\", paste0(\"the analysed matrix is not positive definite \",",
        "    \"(smallest eigenvalue \", format(min(sx_M$eig$values), digits = 6), \", rank \", sx_M$eig$rank, \" of \", p, \")\"))",
        "  ev_pca <- eigen(R, symmetric = TRUE, only.values = TRUE)$values",
        "  Rr <- R; diag(Rr) <- sx_fa_smc(R); ev_fa <- eigen(Rr, symmetric = TRUE, only.values = TRUE)$values",
        "  tabs <- list(sx_table(\"Scree: eigenvalues\", data.frame(rank = seq_len(p), pca_eigenvalue = ev_pca,",
        "    fa_eigenvalue_smc_reduced = ev_fa), notes = paste0(\"PCA criterion: eigenvalues of R. Common-factor criterion: \",",
        "    \"eigenvalues of R with the diagonal replaced by squared multiple correlations (SMC). Descriptive: no \",",
        "    \"automatic choice of the number of factors.\")))",
        "  vals <- list(route = \"F05/F06\", matrix = " + _matrix_values() + ", eig_pca = I(ev_pca), eig_fa = I(ev_fa))",
    ]
    if o.get("map", True):
        L += [
            "  mp <- sx_fa_map(R)",
            "  ms <- which.min(mp$map_squared); m4 <- which.min(mp$map_fourth)",
            "  tabs[[length(tabs) + 1]] <- sx_table(\"Velicer MAP\", mp, notes = paste0(\"Average squared (Velicer 1976) and \",",
            "    \"fourth-power (O'Connor 2000) partial correlation after removing the first m principal components; m = 0 \",",
            "    \"is R itself. Minimum: m = \", mp$m[ms], \" (squared), m = \", mp$m[m4], \" (fourth power). Descriptive.\"))",
            "  vals$map <- list(m = I(mp$m), squared = I(mp$map_squared), fourth = I(mp$map_fourth), argmin_squared = mp$m[ms],",
            "    argmin_fourth = mp$m[m4])",
        ]
    if o.get("pa", True):
        null = o.get("pa_null", "permutation")
        stat = o.get("pa_stat", "quantile")
        q = float(o.get("pa_quantile", 0.95))
        seed = int(o.get("pa_seed", 1))
        L += [
            f"  B <- {B}L; n <- nrow(sx_X)",
            f"  set.seed({seed}, kind = \"Mersenne-Twister\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
            "  NP <- matrix(NA_real_, B, p); NF <- matrix(NA_real_, B, p); bad <- 0L",
            "  for (b in seq_len(B)) {",
        ]
        if null == "permutation":
            L.append("    Y <- sx_X; for (j in seq_len(p)) Y[, j] <- sx_X[sample.int(n), j]")
        else:
            L.append("    Y <- matrix(stats::rnorm(n * p), n, p)")
        if latent:
            fn = "polychoric" if mtype == "polychoric" else "tetrachoric"
            L += [f"    Rb <- tryCatch(suppressWarnings(suppressMessages(psych::{fn}(Y, correct = 0, smooth = FALSE)$rho)),",
                  "      error = function(e) NULL)"]
        else:
            L.append("    Rb <- stats::cor(Y)")
        L += [
            "    if (is.null(Rb) || any(!is.finite(Rb))) { bad <- bad + 1L; next }",
            "    eb <- tryCatch({ NP[b, ] <- eigen(Rb, symmetric = TRUE, only.values = TRUE)$values",
            "      Rr <- Rb; diag(Rr) <- 1 - 1 / diag(solve(Rb)); NF[b, ] <- eigen(Rr, symmetric = TRUE, only.values = TRUE)$values; 0L },",
            "      error = function(e) 1L)",
            "    if (eb) { NP[b, ] <- NA; NF[b, ] <- NA; bad <- bad + 1L }",
            "  }",
            "  okb <- stats::complete.cases(NP) & stats::complete.cases(NF)",
            f"  thr <- function(M) apply(M[okb, , drop = FALSE], 2, function(x) {'mean(x)' if stat == 'mean' else f'unname(stats::quantile(x, {r_num(q)}, type = 7))'})",
            "  tp <- thr(NP); tf <- thr(NF)",
            "  lead <- function(obs, nul) { k <- 0L; for (i in seq_along(obs)) { if (obs[i] > nul[i]) k <- k + 1L else break }; k }",
            "  sp <- lead(ev_pca, tp); sf <- lead(ev_fa, tf)",
            f"  crit <- {r_str('mean of the null eigenvalues' if stat == 'mean' else f'{q * 100:g}th percentile (type 7) of the null eigenvalues')}",
            "  pa <- data.frame(rank = seq_len(p), observed_pca = ev_pca, null_pca = tp, exceeds_pca = ev_pca > tp,",
            "    observed_fa = ev_fa, null_fa = tf, exceeds_fa = ev_fa > tf)",
            "  tabs[[length(tabs) + 1]] <- sx_table(\"Parallel analysis\", pa, notes = paste0(\"Rank-specific comparison with the \",",
            f"    crit, \" of B = \", sum(okb), \" valid null replicates ({null} null, seed {seed}, Mersenne-Twister / Inversion / \",",
            "    \"Rejection; invalid replicates: \", bad, \"). Leading ranks exceeding the null: PCA criterion \", sp,",
            "    \", common-factor criterion \", sf, \". The two criteria answer different questions (components vs common \",",
            "    \"factors) and are not interchangeable. Suggestion only: choose the number of factors yourself \",",
            "    \"[f05.retention.auto_select].\"))",
            f"  vals$pa <- list(null = {r_str(null)}, B = B, B_valid = sum(okb), invalid = bad, seed = {seed}, rng = \"Mersenne-Twister/Inversion/Rejection\",",
            f"    statistic = {r_str(stat)}, quantile = {r_num(q)}, null_pca = I(tp), null_fa = I(tf), suggested_pca = sp, suggested_fa = sf,",
            "    draws_pca = lapply(seq_len(B), function(b) I(NP[b, ])), draws_fa = lapply(seq_len(B), function(b) I(NF[b, ])))",
        ]
        if capped:
            L.append("  sx_checks <<- c(sx_checks, \"Polychoric parallel analysis is capped at B = 500 replicates for run "
                     "time (requested more).\")")
        if latent:
            L.append("  sx_checks <<- c(sx_checks, \"Polychoric parallel analysis: permutation null with the polychoric "
                     "matrix recomputed in every replicate (conditional route; run time grows with B).\")")
        L += [
            "  if (bad > 0.05 * B) sx_checks <<- c(sx_checks, paste0(bad, \" of \", B, \" null replicates were invalid (> 5 %); \",",
            "    \"interpret the null percentiles with care.\"))",
        ]
    L += [
        "  grDevices::png(" + r_str(ctx.plot_paths[0]) + ", width = 7.5, height = 4.8, units = \"in\", res = 110)",
        "  yl <- range(c(ev_pca, ev_fa, if (!is.null(vals$pa)) c(vals$pa$null_pca, vals$pa$null_fa)), na.rm = TRUE)",
        "  graphics::plot(seq_len(p), ev_pca, type = \"b\", pch = 19, ylim = yl, xlab = \"Rank\", ylab = \"Eigenvalue\",",
        "    main = \"Scree and parallel analysis (descriptive)\")",
        "  graphics::lines(seq_len(p), ev_fa, type = \"b\", pch = 17, col = \"darkgreen\")",
        "  if (!is.null(vals$pa)) { graphics::lines(seq_len(p), vals$pa$null_pca, lty = 2)",
        "    graphics::lines(seq_len(p), vals$pa$null_fa, lty = 2, col = \"darkgreen\") }",
        "  graphics::legend(\"topright\", c(\"PCA (R)\", \"common factor (SMC-reduced R)\", \"null (dashed)\"), pch = c(19, 17, NA),",
        "    lty = c(1, 1, 2), col = c(\"black\", \"darkgreen\", \"grey40\"), cex = 0.8)",
        "  grDevices::dev.off()",
        "  vals$refusals <- sx_refusal_values()",
        "  list(tables = c(sx_mat_tables()[2:3], tabs), values = list(factor = vals), checks = sx_checks, notes = sx_notes,",
        "       n_used = if (is.null(sx_X)) sx_n else nrow(sx_X), n_excluded = if (exists(\"sx_n_excluded\")) sx_n_excluded else 0)",
        "}",
    ]
    L += _epilogue()
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------------- fa_efa (F02/F07/F08)

def _efa_check(ds, vars_: dict, opts: dict) -> None:
    items = vars_.get("items", [])
    p, m = len(items), int(opts.get("n_factors", 1))
    if opts.get("average_unaligned"):
        _refuse("f08.bootstrap.unaligned", "averaging bootstrap loadings without sign / permutation alignment")
    if opts.get("input") == "matrix" and opts.get("scores", "none") != "none":
        _refuse("f08.scores.matrix_only", "factor scores were requested for a correlation-matrix input")
    if opts.get("input") == "matrix" and opts.get("bootstrap"):
        raise AnalysisInputError("Bootstrap stability resamples respondents: it needs raw data.")
    if opts.get("score_incomplete") and opts.get("scores", "none") != "none":
        _refuse("f08.scores.missing_items", "scores for respondents with missing items were requested")
    if m >= p:
        raise AnalysisInputError(f"{m} factors for {p} items: the number of factors must be smaller than the number "
                                 "of items.")
    if opts.get("method", "ml") == "ml" and ((p - m) ** 2 - (p + m)) < 0:
        _refuse("f02.efa.too_many_factors", f"p = {p}, m = {m}: ML degrees of freedom ((p - m)^2 - (p + m))/2 = "
                                            f"{((p - m) ** 2 - (p + m)) / 2:g} < 0")
    if opts.get("fit_tests") == "require":
        ok = opts.get("method", "ml") == "ml" and (
            (opts.get("input") != "matrix" and opts.get("matrix", "pearson") == "pearson")
            or (opts.get("input") == "matrix" and opts.get("matrix_type") == "pearson_complete"
                and int(opts.get("n_obs") or 0) > 0))
        if not ok:
            mt = opts.get("matrix_type") if opts.get("input") == "matrix" else opts.get("matrix", "pearson")
            _refuse("f02.efa.fit_tests_invalid_matrix", f"method {opts.get('method', 'ml')}, matrix {mt}")
    if opts.get("bootstrap") and m > 8:
        raise AnalysisInputError("Bootstrap alignment is exhaustive over factor permutations: at most 8 factors.")
    _common_check(ds, vars_, opts)


def _build_efa(ctx: Ctx) -> str:
    o = ctx.opts
    m = int(o.get("n_factors", 1))
    fm = o.get("method", "ml")
    rot = o.get("rotation", "oblimin")
    scores = o.get("scores", "none")
    seed = int(o.get("rot_seed", 1606))
    nst = 100 if rot.startswith("geomin") else 50
    boot = bool(o.get("bootstrap"))
    L = _prologue(ctx, extra_slots=("cluster",) if ctx.vars.get("cluster") else ()) + _matrix_step(ctx) + [
        _refusal_rows_r(),
        f"sx_m <- {m}L; sx_fm <- {r_str(fm)}; sx_rot <- {r_str(rot)}",
        "sx_main <- function() {",
        "  R <- sx_M$R; p <- ncol(R); n <- sx_M$n",
        "  if (!sx_M$eig$pd) sx_fa_refuse(\"f02.efa.non_pd\", paste0(\"smallest eigenvalue \", format(min(sx_M$eig$values),",
        "    digits = 6), \", rank \", sx_M$eig$rank, \" of \", p, " + (
            f"if (isTRUE(sx_M$smoothed)) {r_str('; ' + SMOOTH_SENSITIVITY_ONLY)} else "
            if _smoothing_requested(o) else "") + "\"; nothing is smoothed without your consent\"))",
        f"  ex <- sx_fa_extract(R, sx_m, sx_fm, n, max_iter = {int(o.get('_paf_max_iter', 1000))})",
        "  if (length(c(ex$warnings)) && !any(grepl(\"ultra-Heywood\", ex$warnings))) sx_checks <<- c(sx_checks, paste0(\"psych::fa: \", ex$warnings))",
        "  if (!ex$converged) sx_fa_refuse(" + ("\"f08.scores.unidentified\"" if scores != "none" else "\"f02.efa.nonconvergence\"")
        + ", ex$why)",
        "  if (length(ex$heywood)) sx_fa_refuse(" + ("\"f08.scores.unidentified\"" if scores != "none" else "\"f02.efa.heywood\"")
        + ", paste0(\"improper solution (Heywood case): \", paste0(sx_lab[ex$heywood], \" communality \",",
        "    format(ex$h2[ex$heywood], digits = 6), \" (uniqueness \", format(ex$psi[ex$heywood], digits = 6), \")\", collapse = \"; \")))",
        f"  rr <- sx_fa_rotate(ex$L, sx_rot, seed = {seed}, n_starts = {nst}, maxit = {int(o.get('_rot_maxit', 2000))})",
        "  if (isTRUE(rr$failed)) sx_fa_refuse(\"f07.rot.nonconvergence\", paste0(sx_rot, \": none of \", nrow(rr$attempts),",
        "    \" starts converged\"))",
        "  P <- rr$P; Phi <- rr$Phi; S <- P %*% Phi; h2 <- rowSums(S * P); u2 <- 1 - h2",
        "  Rm <- P %*% Phi %*% t(P); Res <- R - Rm; diag(Res) <- u2 ",
        "  off <- Res[upper.tri(Res)]; rmsr <- sqrt(mean(off^2))",
        "  fn <- paste0(if (sx_fm == \"ml\") \"ML\" else if (sx_fm == \"pa\") \"PA\" else \"MR\", seq_len(sx_m))",
        "  pt <- as.data.frame(P); names(pt) <- fn; pt$communality <- h2; pt$uniqueness <- u2",
        "  ut <- as.data.frame(ex$L); names(ut) <- fn",
        f"  rot_lab <- {r_str(dict(ROTATIONS).get(rot, rot))}",
        "  meth_lab <- switch(sx_fm, ml = \"maximum likelihood\", pa = \"iterated principal axis (SMC start, tol 1e-6, max 1000)\",",
        "    minres = \"minimum residual (MINRES)\")",
        "  tabs <- list(",
        "    sx_table(if (rr$oblique) \"Pattern loadings\" else \"Loadings (pattern = structure, orthogonal)\", pt, row_names = sx_lab,",
        "      notes = paste0(\"Extraction: \", meth_lab, \"; rotation: \", rot_lab, \"; \", sx_M$label, \"; n = \",",
        "        if (is.na(n)) \"unknown\" else n, \". \", if (rr$oblique) \"PATTERN coefficients (regression weights of the \"",
        "        else \"\", if (rr$oblique) \"item on each factor, other factors held constant). \" else \"\",",
        "        \"Each factor's sign is arbitrary (largest |loading| made positive) and its order follows the sum of squared \",",
        "        \"loadings; rotations are not unique. No universal salience cutoff.\")))",
        "  if (rr$oblique) {",
        "    st <- as.data.frame(S); names(st) <- fn",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Structure coefficients (pattern x Phi)\", st, row_names = sx_lab, notes =",
        "      \"STRUCTURE = correlation of each item with each factor (P Phi); differs from the pattern when factors correlate.\")",
        "    ph <- as.data.frame(Phi); names(ph) <- fn",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"Factor correlations (Phi)\", ph, row_names = fn)",
        "  }",
        "  tabs[[length(tabs) + 1]] <- sx_table(\"Unrotated loadings\", ut, row_names = sx_lab, notes = paste0(\"Before rotation \",",
        "    \"(\", meth_lab, \"). Unrotated loadings are one of infinitely many equivalent orientations.\"))",
        "  ext <- data.frame(quantity = c(\"method\", \"factors\", \"objective\", \"converged\", \"iterations (PAF)\",",
        "    \"max |projected gradient|\", \"RMSR (off-diagonal residuals)\", \"rotation criterion\", \"rotation starts converged\",",
        "    \"distinct local minima (rounded 1e-8)\"),",
        "    value = c(meth_lab, sx_m, format(ex$objective, digits = 17), \"yes\", if (is.na(ex$iterations)) \"-\" else ex$iterations,",
        "      if (is.na(ex$gradient)) \"-\" else format(ex$gradient, digits = 6), format(rmsr, digits = 17),",
        "      if (is.na(rr$criterion)) \"-\" else format(rr$criterion, digits = 17),",
        "      if (is.null(rr$attempts)) \"-\" else paste0(rr$n_converged, \" of \", nrow(rr$attempts)),",
        "      if (is.null(rr$attempts)) \"-\" else rr$n_distinct_minima), stringsAsFactors = FALSE)",
        "  tabs[[length(tabs) + 1]] <- sx_table(\"Extraction and rotation\", ext, notes = paste0(\"Objective: \", switch(sx_fm,",
        "    ml = \"F = log|Sigma| - log|R| + tr(Sigma^-1 R) - p\", pa = \"sum of squared below-diagonal residuals at the \"",
        "    , minres = \"sum of squared below-diagonal residuals\"), if (sx_fm == \"pa\") \"fixed point\" else \"\", \". \",",
        "    if (!is.null(rr$note) && nzchar(rr$note)) rr$note else \"\"))",
        "  if (!is.null(rr$attempts)) tabs[[length(tabs) + 1]] <- sx_table(\"Rotation attempts\", rr$attempts, notes = paste0(",
        f"    \"GPArotation, Kaiser normalization, eps 1e-5, maxit 2000; start 0 = identity, 1..{nst} random orthogonal \",",
        f"    \"(seed {seed}, Mersenne-Twister). Selected by the minimum criterion only; every attempt is kept.\"))",
        "  rs <- as.data.frame(Res); names(rs) <- sx_lab",
        "  tabs[[length(tabs) + 1]] <- sx_table(\"Residual correlations\", rs, row_names = sx_lab, notes = paste0(\"R - P Phi P' \",",
        "    \"off the diagonal (uniquenesses on the diagonal); RMSR = \", format(rmsr, digits = 6), \".\"))",
        "  vals <- list(route = \"F02/F07\", method = sx_fm, m = sx_m, rotation = sx_rot, oblique = rr$oblique,",
        "    matrix = " + _matrix_values() + ", objective = ex$objective, iterations = ex$iterations, gradient = ex$gradient,",
        "    unrotated = lapply(seq_len(p), function(i) I(ex$L[i, ])), pattern = lapply(seq_len(p), function(i) I(P[i, ])),",
        "    phi = lapply(seq_len(sx_m), function(i) I(Phi[i, ])), communality = I(h2), uniqueness = I(u2), rmsr = rmsr,",
        "    psi = I(ex$psi), psi_note = if (sx_fm == \"pa\") \"1 - communality\" else \"estimated uniquenesses (optimizer parameters)\",",
        "    criterion = rr$criterion, rot_seed = " + str(seed) + ", rot_starts = " + str(nst) + ",",
        "    attempts = if (is.null(rr$attempts)) NULL else list(criterion = I(rr$attempts$criterion),",
        "      converged = I(rr$attempts$converged), selected = I(rr$attempts$selected)))",
        # fit tests
        "  fit_ok <- sx_fm == \"ml\" && sx_M$fit_ok && !is.na(n)",
        "  if (fit_ok) {",
        "    ft <- sx_fa_fit_ml(R, ex$L, ex$psi, n)",
        "    fd <- data.frame(statistic = c(\"chi-square (Bartlett-corrected)\", \"df\", \"p\", \"log10 p\", \"RMSEA\",",
        "      \"RMSEA 90% lower\", \"RMSEA 90% upper\", \"TLI\", \"BIC\", \"ML objective F\"),",
        "      value = c(ft$chi2, ft$df, ft$p, ft$log10_p, ft$rmsea, ft$rmsea_low, ft$rmsea_high, ft$tli, ft$bic, ft$objective))",
        "    tabs[[length(tabs) + 1]] <- sx_table(\"ML fit statistics\", fd, notes = paste0(\"chi2 = (n - 1 - (2p + 5)/6 - 2m/3) F, \",",
        "      \"df = ((p - m)^2 - (p + m))/2; RMSEA = sqrt(max((chi2 - df)/(df (n - 1)), 0)) with a 90% CI from the \",",
        "      \"noncentral chi-square; TLI against the independence model; BIC = chi2 - df ln n. Normal-theory statistics: \",",
        "      \"valid only for ML on a Pearson matrix of complete continuous data; no universal cutoffs.\"))",
        "    vals$fit <- ft",
        "  } else sx_notes <<- c(sx_notes, paste0(\"ML fit statistics are not reported: \", if (sx_fm != \"ml\")",
        "    \"they belong to ML extraction\" else if (is.na(n)) \"the sample size is unknown\" else paste0(\"the analysed matrix is \",",
        "    sx_M$label, \", not a complete-data Pearson matrix\"), \" [f02.efa.fit_tests_invalid_matrix].\"))",
    ]
    if scores != "none":
        L += [
            "  W <- sx_fa_weights(R, P, Phi, " + r_str(scores) + ")",
            "  mu <- colMeans(sx_X); sdz <- apply(sx_X, 2, stats::sd); Z <- scale(sx_X, center = mu, scale = sdz)",
            "  Fs <- Z %*% W",
            "  sct <- data.frame(row = sx_rows, Fs); names(sct) <- c(\"row\", fn)",
            "  wt <- as.data.frame(W); names(wt) <- fn",
            "  tabs[[length(tabs) + 1]] <- sx_table(\"Factor score weights\", wt, row_names = sx_lab, notes = paste0(\"Method: \",",
            f"    {r_str({'regression': 'regression (Thurstone) W = R^-1 P Phi', 'bartlett': 'Bartlett W = Psi^-1 P (P Psi^-1 P)^-1', 'tenberge': 'ten Berge (correlation-preserving)'}.get(scores, scores))},",
            "    \". Applied to items standardized with the training means / SDs (values).\"))",
            "  tabs[[length(tabs) + 1]] <- sx_table(\"Factor scores\", sct, notes = paste0(\"Factor scores are ESTIMATES (factor \",",
            "    \"indeterminacy): different methods give different scores; their scale is the standardized-factor metric; \",",
            "    \"signs and order follow the displayed loadings. Rows with a missing item have no score (\", sx_n_excluded,",
            "    \" excluded) [f08.scores.missing_items].\"))",
            "  vals$scores <- list(method = " + r_str(scores) + ", rows = I(sx_rows), center = I(unname(mu)), scale = I(unname(sdz)),",
            "    weights = lapply(seq_len(p), function(i) I(W[i, ])), values = lapply(seq_len(sx_m), function(j) I(unname(Fs[, j]))))",
        ]
    if boot:
        B = int(o.get("boot_B", 500))
        bseed = int(o.get("boot_seed", 1))
        cl = ctx.vars.get("cluster")
        L += [
            f"  B <- {B}L; nn <- nrow(sx_X)",
            "  RNGkind(\"L'Ecuyer-CMRG\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
            f"  set.seed({bseed})",
        ]
        if cl:
            L += [f"  cl <- as.character(sx_d${ctx.one('cluster')}); ucl <- unique(cl); ncl <- length(ucl)",
                  "  IDX <- lapply(seq_len(B), function(b) { pick <- ucl[sample.int(ncl, ncl, replace = TRUE)]",
                  "    unlist(lapply(pick, function(g) which(cl == g)), use.names = FALSE) })"]
        else:
            L += ["  IDX <- lapply(seq_len(B), function(b) sample.int(nn, nn, replace = TRUE))"]
        L += [
            "  ST <- lapply(seq_len(B), function(b) c(list(diag(sx_m)), lapply(1:10, function(i) qr.Q(qr(matrix(stats::rnorm(sx_m * sx_m), sx_m))))))",
            "  RNGkind(\"Mersenne-Twister\", normal.kind = \"Inversion\", sample.kind = \"Rejection\")",
            "  perms <- sx_fa_perms(sx_m); why <- character(B); CG <- matrix(NA_real_, B, sx_m)",
            "  AL <- array(NA_real_, c(B, p, sx_m))",
            "  for (b in seq_len(B)) {",
            "    Xb <- sx_X[IDX[[b]], , drop = FALSE]",
            "    rb <- tryCatch({",
            "      Mb <- if (sx_M$type == \"mixed\") stop(\"mixed\") else sx_fa_matrix(Xb, sx_M$type, sx_lab)",
            "      if (!is.null(Mb$constant)) stop(\"a constant item in the replicate\")",
            "      if (!sx_fa_eig(Mb$R)$pd) stop(\"non-PD replicate matrix\")",
            "      eb <- suppressWarnings(sx_fa_extract(Mb$R, sx_m, sx_fm, nrow(Xb)))",
            "      if (!eb$converged) stop(\"extraction did not converge\")",
            "      if (length(eb$heywood)) stop(\"Heywood case\")",
            "      rb <- if (sx_rot %in% c(\"none\", \"promax\")) sx_fa_rotate(eb$L, sx_rot) else sx_fa_rotate(eb$L, sx_rot, starts = ST[[b]])",
            "      if (isTRUE(rb$failed)) stop(\"rotation did not converge\")",
            "      rb }, error = function(e) e)",
            "    if (inherits(rb, \"error\")) { why[b] <- conditionMessage(rb); next }",
            "    al <- sx_fa_align(P, rb$P, perms); CG[b, ] <- al$congruence",
            "    AL[b, , ] <- sx_fa_procrustes(P, al$B)",
            "  }",
            "  invalid <- nzchar(why); unmatched <- !invalid & apply(CG, 1, function(x) any(x < 0.85))",
            "  okb <- !invalid & !unmatched",
            "  bt <- data.frame(factor = fn, congruence_median = apply(CG[!invalid, , drop = FALSE], 2, stats::median),",
            "    congruence_p05 = apply(CG[!invalid, , drop = FALSE], 2, stats::quantile, 0.05, type = 7),",
            "    congruence_p95 = apply(CG[!invalid, , drop = FALSE], 2, stats::quantile, 0.95, type = 7),",
            "    replicates_valid = sum(!invalid), replicates_invalid = sum(invalid), replicates_unmatched = sum(unmatched),",
            "    stringsAsFactors = FALSE)",
            "  withheld <- (sum(invalid) + sum(unmatched)) > 0.05 * B",
            "  tabs[[length(tabs) + 1]] <- sx_table(\"Bootstrap stability (Tucker congruence)\", bt, notes = paste0(",
            f"    \"{'Cluster' if cl else 'Respondent'} bootstrap, B = \", B, \", seed {bseed} (L'Ecuyer-CMRG); each replicate: same matrix, \",",
            "    \"extraction and rotation (identity + 10 seeded starts). Aligned to the full-sample pattern by the permutation \",",
            "    \"maximising |congruence| and signs, then orthogonal Procrustes; unmatched = a matched congruence < 0.85. \",",
            "    \"Invalid replicates are counted, never redrawn.\"))",
            "  if (withheld) {",
            "    sx_note_refusal(\"f08.bootstrap.unstable\", paste0(sum(invalid), \" invalid and \", sum(unmatched), \" unmatched of \", B))",
            "    sx_checks <<- c(sx_checks, paste0(\"Bootstrap loading intervals withheld: more than 5 % of the replicates were \",",
            "      \"invalid or unmatched [f08.bootstrap.unstable].\"))",
            "  } else {",
            "    lo <- apply(AL[okb, , , drop = FALSE], c(2, 3), stats::quantile, 0.025, type = 7)",
            "    hi <- apply(AL[okb, , , drop = FALSE], c(2, 3), stats::quantile, 0.975, type = 7)",
            "    li <- do.call(rbind, lapply(seq_len(sx_m), function(j) data.frame(item = sx_lab, factor = fn[j], loading = P[, j],",
            "      boot_low = lo[, j], boot_high = hi[, j], stringsAsFactors = FALSE)))",
            "    tabs[[length(tabs) + 1]] <- sx_table(\"Bootstrap loading intervals (aligned)\", li, notes = paste0(\"95% percentile \",",
            "      \"intervals (type 7) of the ALIGNED (permutation, sign, Procrustes) loadings over \", sum(okb), \" valid matched \",",
            "      \"replicates. Never computed from unaligned loadings [f08.bootstrap.unaligned].\"))",
            "  }",
            "  vals$bootstrap <- list(B = B, seed = " + str(bseed) + ", rng = \"L'Ecuyer-CMRG/Inversion/Rejection\", unit = "
            + r_str("cluster" if cl else "respondent") + ",",
            "    invalid = sum(invalid), unmatched = sum(unmatched), withheld = withheld,",
            "    congruence = lapply(seq_len(B), function(b) I(CG[b, ])), invalid_reasons = I(why))",
        ]
    # heat map plot
    L += [
        "  grDevices::png(" + r_str(ctx.plot_paths[0]) + ", width = if (rr$oblique) 9 else 5.5, height = 0.32 * p + 2,",
        "    units = \"in\", res = 110)",
        "  hm <- function(M, title) { k <- ncol(M); pal <- grDevices::colorRampPalette(c(\"#2166ac\", \"white\", \"#b2182b\"))(41)",
        "    graphics::image(seq_len(k), seq_len(p), t(M[rev(seq_len(p)), , drop = FALSE]), zlim = c(-1, 1), col = pal, axes = FALSE,",
        "      xlab = \"\", ylab = \"\", main = title, cex.main = 0.85)",
        "    graphics::axis(1, seq_len(k), fn, cex.axis = 0.75); graphics::axis(2, seq_len(p), rev(sx_lab), las = 1, cex.axis = 0.65)",
        "    graphics::text(rep(seq_len(k), each = p), rep(rev(seq_len(p)), k), format(round(as.vector(M), 2), nsmall = 2), cex = 0.6) }",
        "  if (rr$oblique) { op <- graphics::par(mfrow = c(1, 2), mar = c(3, 7, 3, 1))",
        "    hm(P, \"PATTERN loadings\"); hm(S, \"STRUCTURE coefficients (P Phi)\"); graphics::par(op)",
        "  } else { op <- graphics::par(mar = c(3, 7, 3, 1)); hm(P, \"Loadings (orthogonal: pattern = structure)\"); graphics::par(op) }",
        "  grDevices::dev.off()",
        "  vals$refusals <- sx_refusal_values()",
        "  list(tables = tabs, values = list(factor = vals), checks = sx_checks, notes = sx_notes, n_used = if (is.null(sx_X)) sx_n else nrow(sx_X),",
        "       n_excluded = if (exists(\"sx_n_excluded\")) sx_n_excluded else 0)",
        "}",
    ]
    L += _epilogue()
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------------- specs

_MISSING = ("Listwise complete cases on all items (pairwise only for the Pearson pairwise matrix, with per-pair n); "
            "excluded rows are counted. Correlation-matrix input: n as declared.")


def _phi_disclosure(result, _ds, _vars, _opts):
    """OWN-160-18: the known finite-sample attenuation of rotated factor correlations (P4) in the Phi table's notes
    (oblique rotations only: orthogonal solutions have no Phi table)."""
    from ..core.known_properties import append_table_note

    return append_table_note(result, "Factor correlations (Phi)", "P4-PF112-C2-PHI")


def specs() -> list[AnalysisSpec]:
    return [
        AnalysisSpec("fa_matrix", FAMILY, "Correlation matrix, KMO and Bartlett (factor analysis)",
                     "Pearson, polychoric, tetrachoric or mixed correlation matrix with thresholds, matrix diagnostics "
                     "(eigenvalues, positive definiteness), Kaiser-Meyer-Olkin sampling adequacy and Bartlett's "
                     "sphericity test where valid.",
                     [ITEMS], list(COMMON), ["psych"], _build_matrix, check=_matrix_check, constant_ok=("items",),
                     missing_data=_MISSING, pairwise_when=("matrix", "pearson_pairwise")),
        AnalysisSpec("fa_pca", FAMILY, "Principal component analysis (PCA)",
                     "Eigendecomposition of the correlation or covariance matrix: eigenvalues, explained variance, "
                     "loadings (eigenvectors and variable-component correlations), scores and a biplot with explicit "
                     "scaling.",
                     [ITEMS], list(COMMON) + [
                         Option("basis", "PCA of the", "choice", "correlation",
                                [("correlation", "Correlation matrix (standardized items)"),
                                 ("covariance", "Covariance matrix (items in their units)")]),
                         Option("n_comp", "Components kept (0 = all)", "int", 0, min=0, max=100),
                         Option("rotate", "Rotate the kept components", "choice", "none",
                                [("none", "No rotation"), ("varimax", "Varimax (rotated components)")]),
                         Option("rot_seed", "Rotation start seed", "int", 1606, min=1, max=2**31 - 1),
                         Option("scores", "Component scores", "choice", "none",
                                [("none", "None"), ("raw", "Z V (unstandardized)"),
                                 ("standardized", "Standardized (unit variance)")]),
                         Option("biplot_alpha", "Biplot scaling (with scores)", "choice", 1,
                                [(1, "alpha = 1: row principal (form)"), (0, "alpha = 0: column principal (covariance)")]),
                     ], ["psych", "GPArotation"], _build_pca, check=_pca_check, constant_ok=("items",), n_plots=2,
                     missing_data=_MISSING, pairwise_when=("matrix", "pearson_pairwise")),
        AnalysisSpec("fa_retention", FAMILY, "Number of factors: scree, parallel analysis and MAP",
                     "Descriptive retention evidence: eigenvalues (PCA and common-factor criteria), parallel analysis "
                     "with a seeded permutation or normal null, and Velicer's MAP (squared and fourth power). The "
                     "number of factors is always your choice.",
                     [ITEMS], list(COMMON) + [
                         Option("pa", "Parallel analysis", "bool", True),
                         Option("pa_null", "Null distribution", "choice", "permutation",
                                [("permutation", "Column permutation (keeps each item's distribution)"),
                                 ("normal", "Multivariate normal")]),
                         Option("pa_B", "Null replicates B", "int", 1000, min=20, max=10000),
                         Option("pa_stat", "Null summary", "choice", "quantile",
                                [("quantile", "Percentile"), ("mean", "Mean")]),
                         Option("pa_quantile", "Percentile", "float", 0.95, min=0.5, max=0.999),
                         Option("pa_seed", "Seed", "int", 1, min=1, max=2**31 - 1),
                         Option("map", "Velicer MAP", "bool", True),
                         Option("auto_select", "Choose the number of factors automatically (refused)", "bool", False),
                     ], ["psych"], _build_retention, check=_retention_check, constant_ok=("items",), n_plots=1,
                     missing_data=_MISSING, pairwise_when=("matrix", "pearson_pairwise")),
        AnalysisSpec("fa_efa", FAMILY, "Exploratory factor analysis (EFA)",
                     "Common-factor model with ML, principal-axis or MINRES extraction, explicit rotation (pattern, "
                     "structure, factor correlations), reproduced and residual correlations, ML fit statistics where "
                     "valid, factor scores and bootstrap stability.",
                     [ITEMS, CLUSTER], list(COMMON) + [
                         Option("n_factors", "Number of factors (your choice)", "int", 1, min=1, max=50),
                         Option("method", "Extraction", "choice", "ml", METHODS),
                         Option("rotation", "Rotation", "choice", "oblimin", ROTATIONS),
                         Option("rot_seed", "Rotation start seed", "int", 1606, min=1, max=2**31 - 1),
                         Option("fit_tests", "ML fit statistics", "choice", "auto",
                                [("auto", "When valid (ML, complete-data Pearson)"),
                                 ("require", "Required (refused when not valid)")]),
                         Option("scores", "Factor scores", "choice", "none",
                                [("none", "None"), ("regression", "Regression (Thurstone)"), ("bartlett", "Bartlett"),
                                 ("tenberge", "ten Berge")]),
                         Option("score_incomplete", "Also score respondents with missing items (refused)", "bool",
                                False),
                         Option("bootstrap", "Bootstrap stability", "bool", False),
                         Option("boot_B", "Bootstrap replicates B", "int", 500, min=20, max=2000),
                         Option("boot_seed", "Bootstrap seed", "int", 1, min=1, max=2**31 - 1),
                         Option("average_unaligned", "Average unaligned bootstrap loadings (refused)", "bool", False),
                     ], ["psych", "GPArotation"], _build_efa, check=_efa_check, constant_ok=("items",), n_plots=1,
                     missing_data=_MISSING, pairwise_when=("matrix", "pearson_pairwise"), finalize=_phi_disclosure),
    ]


# ------------------------------------------------------------------------------------------------- registry

def capabilities() -> dict:
    """Registry records of the factor-analysis keys (hook CAPABILITIES): implemented, not verified before the gate."""
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    unv = FeatureStatus.IMPLEMENTED_UNVERIFIED
    common = dict(design="one sample of respondents x items (wide), or a declared correlation matrix with n",
                  sample_policy="listwise complete cases on all items; pairwise only for the Pearson pairwise matrix "
                                "(per-pair n, PD check)", null_value=None, alternatives=("two.sided",),
                  operations=_ops(ordinary=True, code=True))
    return {
        "fa_matrix": Capability(
            "F03", "fa_matrix", unv, FAMILY, roles={"items": "item scores (>= 2)"},
            estimator="Pearson (listwise / pairwise), two-step polychoric / tetrachoric (psych, correct = 0, no "
                      "smoothing), mixed (psych::mixedCor); KMO / MSA from the anti-image; Bartlett chi-square",
            engine="R stats / psych", inference="Bartlett chi-square (p(p - 1)/2 df), Pearson complete data only",
            interval="none", estimand="analysed correlation matrix, sampling adequacy and sphericity",
            packages=("psych",), contract_id="CON-F03", reference_candidates=("PF111",),
            limitations=("sparse polychoric cells refused (f03.polychoric.sparse_cells)", "smoothing only with "
                         "consent", "Bartlett refused for pairwise / latent matrices or unknown n"), **common),
        "fa_pca": Capability(
            "F01", "fa_pca", unv, FAMILY, roles={"items": "item scores (>= 2)"},
            estimator="eigendecomposition of R or S; eigenvector and variable-component-correlation loadings; Z V "
                      "scores; Gabriel biplot alpha 0 / 1; optional varimax-rotated components",
            engine="R base eigen / GPArotation", inference="none", interval="none",
            estimand="principal components of the declared matrix (total variance)", packages=("GPArotation",),
            contract_id="CON-F01", reference_candidates=("PF048", "PF111"),
            limitations=("constant items refused", "scores need raw data", "rank deficiency reported, never ridged"),
            **common),
        "fa_retention": Capability(
            "F05", "fa_retention", unv, FAMILY, roles={"items": "item scores (>= 3)"},
            estimator="eigenvalues of R and of the SMC-reduced R; parallel analysis with seeded permutation / normal "
                      "null (rank-specific percentile or mean); Velicer MAP (squared) and O'Connor fourth power",
            engine="R base / psych (polychoric null)", inference="none (descriptive retention evidence)",
            interval="none", estimand="retention evidence for the number of components / common factors",
            packages=("psych",), contract_id="CON-F05", reference_candidates=("PF048", "PF112"),
            limitations=("no automatic selection (f05.retention.auto_select)", "normal null refused for polychoric",
                         "polychoric PA capped at B = 500"), **common),
        "fa_efa": Capability(
            "F02", "fa_efa", unv, FAMILY, roles={"items": "item scores (>= 3)", "cluster": "optional (bootstrap)"},
            estimator="psych::fa ML / PAF / MINRES (unrotated) + GPArotation (50 seeded starts, minimum criterion) or "
                      "stats::promax; pattern, structure, Phi; regression / Bartlett / ten Berge scores; aligned "
                      "bootstrap stability",
            engine="R psych / GPArotation", inference="ML normal-theory chi-square, RMSEA (90% CI), TLI, BIC (ML, "
            "complete-data Pearson only)", interval="RMSEA noncentral chi-square CI; bootstrap percentile intervals "
            "of aligned loadings", estimand="common-factor model R = Lambda Phi Lambda' + Psi for the user's chosen "
            "number of factors and rotation", packages=("psych", "GPArotation"), contract_id="CON-F02",
            reference_candidates=("PF047", "PF111", "PF112"),
            limitations=("Heywood / non-convergence refused", "fit tests only where valid", "rotations are not "
                         "unique; factor signs arbitrary", "F08 routes conditional (VERIFY)"), **common),
    }


def typed_body(result, cap, opts: dict) -> dict:
    """Schema 0.12 body of a factor-analysis result: numbers from the stored values (never display strings)."""
    from ..core.typed_result import TypedResultError

    sup = (result.values.get("supplement") or {}).get("factor")
    if not isinstance(sup, dict):
        raise TypedResultError(f"{result.kind}: no stored factor values")
    mat = sup.get("matrix") or {}
    body: dict[str, Any] = {
        "sample": {"n": result.n_used, "n_excluded": result.values.get("n_excluded", 0), "matrix_type": mat.get("type"),
                   "matrix_label": mat.get("label"), "input": mat.get("input"),
                   "rule": "listwise complete cases on all items (pairwise only when declared)"},
        "estimand": {"quantity": cap.estimand, "routes": list(ROUTE_OF_KEY[result.kind])},
        "descriptives": {"eigenvalues": mat.get("eigenvalues"), "positive_definite": mat.get("pd"),
                         "rank": mat.get("rank"), "smoothed": mat.get("smoothed")},
        "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]
                       + [{"refusal": r} for r in sup.get("refusals") or []],
    }
    d = body["descriptives"]
    if result.kind == "fa_matrix":
        d["kmo"] = sup.get("kmo")
        d["bartlett"] = sup.get("bartlett")
    elif result.kind == "fa_pca":
        d.update({"basis": sup.get("basis"), "component_eigenvalues": sup.get("eigenvalues"),
                  "n_comp": sup.get("n_comp")})
    elif result.kind == "fa_retention":
        pa = sup.get("pa") or {}
        d.update({"eig_pca": sup.get("eig_pca"), "eig_fa": sup.get("eig_fa"), "map": sup.get("map"),
                  "parallel": {k: pa.get(k) for k in ("null", "B", "B_valid", "invalid", "seed", "rng", "statistic",
                                                      "quantile", "null_pca", "null_fa", "suggested_pca",
                                                      "suggested_fa")} if pa else None})
    else:
        d.update({k: sup.get(k) for k in ("method", "m", "rotation", "oblique", "objective", "criterion",
                                          "communality", "uniqueness", "rmsr", "rot_seed", "rot_starts")})
        d["fit"] = sup.get("fit")
        b = sup.get("bootstrap")
        d["bootstrap"] = None if not b else {k: b.get(k) for k in ("B", "seed", "rng", "unit", "invalid", "unmatched",
                                                                   "withheld")}
    return body


def typed_kinds() -> dict:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in KEYS}
