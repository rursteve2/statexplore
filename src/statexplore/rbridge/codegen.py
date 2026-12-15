"""R code generation. The only place where R source text is built.

Rules (§23): user-derived text (names, labels, levels) only ever appears inside
string literals produced by `r_str`, which escapes everything and emits pure
ASCII. Identifiers in code are always internal aliases (v001, ...).
"""
from __future__ import annotations

from pathlib import Path

import math
import re
from typing import Any, Iterable

from ..core.dataset import Dataset
from ..core.derive import FilterSpec
from ..core.variables import Storage

_ALIAS_RE = re.compile(r"^v\d{3,}$")



# W0-D12: a one-column data file with an empty field also carries the row number column sx_row (session.csv_frame),
# so that no line is empty; the load script reads it as integer and drops it at once. Every other file is unchanged.
ROW_COLUMN = "sx_row"
ROW_COLUMN_DROP = "sx_raw$sx_row <- NULL  # row-number column of a one-column data file (no empty lines)"


def r_str(s: Any) -> str:
    """Safe R double-quoted string literal (ASCII-only output)."""
    out = ['"']
    for ch in str(s):
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif 32 <= o < 127:
            out.append(ch)
        elif o <= 0xFFFF:
            out.append(f"\\u{o:04x}")
        else:
            out.append(f"\\U{{{o:08x}}}")
    out.append('"')
    return "".join(out)


def r_num(x: Any) -> str:
    if x is None:
        return "NA_real_"
    f = float(x)
    if math.isnan(f):
        return "NA_real_"
    if math.isinf(f):
        return "Inf" if f > 0 else "-Inf"
    return repr(f)


def r_value(x: Any) -> str:
    return r_num(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else r_str(x)


def r_vec(items: Iterable[Any], names: Iterable[str] | None = None) -> str:
    items = list(items)
    vals = [r_value(x) for x in items]
    if names is not None:
        vals = [f"{alias(n)} = {v}" for n, v in zip(names, vals)]
    return "c(" + ", ".join(vals) + ")"


def r_vec_lines(items: Iterable[Any], names: Iterable[str], indent: str = "    ") -> list[str]:
    """A named vector written one element per line (no trailing comma), so a column can be removed by
    deleting its line (portable exports keep only the analysis columns)."""
    vals = [f"{indent}{n if n in ('sx_split', ROW_COLUMN) else alias(n)} = {r_value(x)}" for n, x in zip(names, items)]
    return [v + ("," if i < len(vals) - 1 else "") for i, v in enumerate(vals)]


def alias(a: str) -> str:
    """Validate an internal alias before it is used as an R identifier."""
    if not _ALIAS_RE.match(a):
        raise ValueError(f"Not a valid internal alias: {a!r}")
    return a


def unique_labels(labels: list[str]) -> list[str]:
    """factor() merges duplicated labels; keep every level distinct."""
    seen: dict[str, int] = {}
    out = []
    for lab in labels:
        if lab in seen:
            seen[lab] += 1
            lab = f"{lab} [{seen[lab]}]"
        seen.setdefault(lab, 0)
        out.append(lab)
    return out


def level_labels(ds: Dataset, name: str, levels: list[Any]) -> list[str]:
    return unique_labels([ds.level_label(name, code) for code in levels])


def factor_label(ds: Dataset, name: str, code: Any) -> str:
    """The exact R factor level of category `code` (STAT-40): duplicated value labels are made distinct in the load
    script ("Label [2]"), so comparisons in R must use this, never the raw label; codes stay the stable identity."""
    levels = ds.levels(name)
    if code in levels:
        return level_labels(ds, name, levels)[levels.index(code)]
    return ds.level_label(name, code)


_COLCLASS = {Storage.NUMERIC: "numeric", Storage.STRING: "character", Storage.DATETIME: "character"}

# Small helper functions used by StatExplore scripts. They are part of the
# load script, so every "View Code" listing is self-contained.
IDENTITY_R_HELPERS = r"""# ---- StatExplore: model identity fingerprints (schema 2, SHA-256) ----
# Canonical rows = analysed source rows sorted by row number; every fingerprint is computed in that order, so the
# fitting order does not change it. Values are hashed as exact IEEE doubles; text with length prefixes.
sx_sha_raw <- function(writer) { tf <- tempfile(); con <- file(tf, "wb"); on.exit(unlink(tf))
  tryCatch(writer(con), finally = close(con)); unname(tools::sha256sum(tf)) }
sx_put_txt <- function(con, x) { x <- enc2utf8(as.character(x)); writeBin(as.integer(length(x)), con, size = 4)
  # vectorised: every string as <byte length>:<bytes>, one write (length prefixes keep it unambiguous)
  writeBin(charToRaw(paste0(nchar(x, type = "bytes"), ":", x, collapse = "")), con) }
sx_put_num <- function(con, x) { x <- as.double(x); writeBin(as.integer(length(x)), con, size = 4)
  writeBin(is.na(x), con, size = 1); writeBin(ifelse(is.na(x), 0, x), con, size = 8, endian = "little") }
sx_canon_names <- function(nm) vapply(strsplit(gsub("sx_timef", "sx_time", nm, fixed = TRUE), ":", fixed = TRUE),
  function(p) paste(sort(p), collapse = ":"), "")
sx_ident_cache <- new.env()   # row / response / grouping fingerprints of the last sample (recomputed when it changes)
sx_identity <- function(d, fixed, response, groups = character()) {
  rn <- rownames(d); y0 <- d[[response]]; g0 <- lapply(groups, function(g) d[[g]])
  rid <- suppressWarnings(as.numeric(rn))
  o <- if (anyNA(rid)) order(rn) else order(rid)
  X <- stats::model.matrix(stats::delete.response(stats::terms(fixed)), d[seq_len(min(nrow(d), 2L)), , drop = FALSE])
  # (only the column names are needed: they encode the terms, coding and reference levels; values are hashed per
  # variable below)
  cn <- sx_canon_names(colnames(X)); ix <- order(cn)
  k <- sx_ident_cache
  if (!(identical(k$rn, rn) && identical(k$y, y0) && identical(k$g, g0))) {
    dc <- d[o, c(response, groups), drop = FALSE]
    y <- dc[[response]]
    k$rows <- sx_sha_raw(function(con) sx_put_txt(con, rn[o]))
    k$rows_ordered <- sx_sha_raw(function(con) sx_put_txt(con, rn))
    k$response <- sx_sha_raw(function(con) { if (is.factor(y)) { sx_put_txt(con, levels(y)); sx_put_num(con, as.integer(y)) }
                                             else sx_put_num(con, y) })
    k$groups <- sx_sha_raw(function(con) for (g in groups) { f <- dc[[g]]   # partitions only: names and labels never enter
      sx_put_num(con, match(as.character(f), unique(as.character(f)))) })
    k$rn <- rn; k$y <- y0; k$g <- g0
  }
  # design: the canonical design-column names (terms, coding, reference levels) + the SHA-256 of every variable the
  # design uses (values in canonical row order; factors as level labels + codes). X is an exact function of these,
  # so this equals a hash of the realized matrix while hashing only a few bytes per model (variables are cached).
  vars <- intersect(all.vars(stats::delete.response(stats::terms(fixed))), names(d))
  vh <- vapply(vars, function(v) {
    col <- d[[v]]; e <- k$vars[[v]]
    if (!is.null(e) && identical(e$rn, rn) && identical(e$col, col)) return(e$sha)
    co <- col[o]
    sha <- sx_sha_raw(function(con) { if (is.factor(co)) { sx_put_txt(con, levels(co)); sx_put_num(con, as.integer(co)) }
                                       else sx_put_num(con, co) })
    if (is.null(k$vars)) k$vars <- list()
    k$vars[[v]] <- list(rn = rn, col = col, sha = sha)
    sha
  }, "")
  vn <- sx_canon_names(names(vh)); vo <- order(vn)
  list(schema = 2L, algorithm = "sha256", n = nrow(d), rows = k$rows, rows_ordered = k$rows_ordered,
    response = k$response,
    design = sx_sha_raw(function(con) { sx_put_txt(con, cn[ix]); sx_put_txt(con, vn[vo]); sx_put_txt(con, unname(vh)[vo]) }),
    groups = k$groups, design_columns = I(cn[ix]))
}
"""

R_HELPERS = r"""# ---- StatExplore helper functions ----
sx_item_mean <- function(d, min_valid) {
  n <- rowSums(!is.na(d)); out <- rowMeans(d, na.rm = TRUE); out[n < min_valid] <- NA_real_; out
}
sx_item_sum <- function(d) rowSums(d)  # NA when any item is missing
sx_log <- function(x) { out <- rep(NA_real_, length(x)); ok <- !is.na(x) & x > 0; out[ok] <- log(x[ok]); out }
sx_sqrt <- function(x) { out <- rep(NA_real_, length(x)); ok <- !is.na(x) & x >= 0; out[ok] <- sqrt(x[ok]); out }
sx_z <- function(x) (x - mean(x, na.rm = TRUE)) / stats::sd(x, na.rm = TRUE)
sx_center <- function(x) x - mean(x, na.rm = TRUE)
sx_binarize <- function(x, cutoff, strict) as.numeric(if (strict) x > cutoff else x >= cutoff)
sx_recode <- function(x, from, to, keep_other) {
  m <- match(x, from)
  out <- if (keep_other) as.numeric(x) else rep(NA_real_, length(x))
  out[!is.na(m)] <- to[m[!is.na(m)]]
  out
}
# Complete cases on the analysis variables, unused factor levels dropped.
sx_complete <- function(data, vars) {
  droplevels(data[stats::complete.cases(data[, vars, drop = FALSE]), vars, drop = FALSE])
}
# Shapiro-Wilk is defined for 3 <= n <= 5000; otherwise not reported.
sx_shapiro <- function(x) {
  x <- x[!is.na(x)]
  if (length(x) < 3 || length(x) > 5000 || stats::var(x) == 0) return(c(W = NA_real_, p = NA_real_))
  t <- stats::shapiro.test(x); c(W = unname(t$statistic), p = t$p.value)
}
# Proportional-odds check for an ordinal::clm fit: the tests of ordinal::nominal_test() (each term in turn made
# category-specific, likelihood-ratio test against the fitted model) plus a global test (all terms at once).
# nominal_test() refits through update(), which cannot see local data and turns every failure into a silent NA;
# here each refit is explicit and a term that cannot be tested carries the specific reason.
sx_po_check <- function(fit, form, data, link = "logit") {
  y <- data[[all.vars(form)[1]]]
  ll0 <- as.numeric(stats::logLik(fit))
  one <- function(label, nom, cells_check = TRUE) {
    w <- character()
    m <- withCallingHandlers(
      tryCatch(ordinal::clm(form, nominal = nom, data = data, link = link), error = function(e) e),
      warning = function(x) { w <<- c(w, conditionMessage(x)); invokeRestart("muffleWarning") })
    out <- data.frame(term = label, df = NA_real_, LRT = NA_real_, p = NA_real_, status = "not tested",
                      reason = "", stringsAsFactors = FALSE)
    vars <- intersect(all.vars(nom), names(data))
    fac <- vars[vapply(data[vars], is.factor, logical(1))]
    notes <- character()
    if (cells_check && length(fac)) {
      cells <- table(interaction(data[fac], drop = TRUE), y)
      if (any(cells == 0)) notes <- c(notes, sprintf(
        "sparse: %d of %d outcome-by-category cells are empty", sum(cells == 0), length(cells)))
    }
    if (inherits(m, "error")) {
      out$reason <- paste(c(paste("the category-specific model could not be fitted:", conditionMessage(m)), notes),
                          collapse = "; ")
      return(out)
    }
    code <- as.integer(m$convergence$code)
    msgs <- unique(gsub("\\s+", " ", trimws(c(m$convergence$messages, m$convergence$alg.message))))
    # the location coefficients a nominal term replaces are aliased by design; only threshold-side aliasing counts
    al <- sum(m$aliased$alpha)
    if (al) notes <- c(notes, sprintf("%d category-specific coefficient(s) not identifiable (aliased) and dropped", al))
    w <- unique(gsub("\\s+", " ", trimws(sub("^\\(\\d+\\)\\s*", "", w))))
    w <- w[!vapply(w, function(x) any(startsWith(x, msgs) | startsWith(msgs, x)), logical(1))]
    if (length(w)) notes <- c(notes, paste("warning:", w))
    df <- m$edf - fit$edf
    lr <- 2 * (as.numeric(stats::logLik(m)) - ll0)
    if (is.na(code) || code < 0L) {
      out$reason <- paste(c(paste("the category-specific model did not converge:", paste(msgs, collapse = "; ")), notes),
                          collapse = "; ")
    } else if (df <= 0) {
      out$reason <- paste(c("no estimable category-specific parameters beyond the fitted model (rank deficient)",
                            notes), collapse = "; ")
    } else if (!is.finite(lr) || lr < -1e-6) {
      out$reason <- paste(c(sprintf("the category-specific fit has a lower likelihood (LR = %.4g): optimizer failure", lr),
                            notes), collapse = "; ")
    } else {
      out$df <- df; out$LRT <- max(lr, 0); out$p <- stats::pchisq(max(lr, 0), df, lower.tail = FALSE)
      if (code == 0L) {
        out$status <- "tested"
      } else {
        # code 1: the likelihood reached its maximum but some parameters are not uniquely determined, so the
        # parameter count (df) is uncertain; ordinal::nominal_test reports these values without comment
        out$status <- "approximate"
        notes <- c(paste0("df uncertain: ", paste(msgs, collapse = "; ")), notes)
      }
      out$reason <- paste(notes, collapse = "; ")
    }
    out
  }
  terms <- attr(stats::terms(form), "term.labels")
  if (!length(terms)) return(data.frame(term = "(none)", df = NA_real_, LRT = NA_real_, p = NA_real_,
    status = "not tested", reason = "intercept-only model: there is no effect to make category-specific"))
  rows <- lapply(terms, function(tm) one(tm, stats::as.formula(paste("~", tm))))
  if (length(terms) > 1) rows[[length(rows) + 1]] <- one("All terms (global test)",
    stats::as.formula(paste("~", paste(terms, collapse = " + "))), cells_check = FALSE)
  out <- do.call(rbind, rows)
  # STAT-26: an interaction term made category-specific frees every cell of its design; when that uses as many
  # parameters as the global test it IS the global alternative, not a separate test of the interaction
  if (length(terms) > 1) {
    g <- out$df[nrow(out)]
    span <- seq_len(nrow(out) - 1)[grepl(":", out$term[-nrow(out)]) & is.finite(out$df[-nrow(out)]) &
                                   out$df[-nrow(out)] == g]
    for (i in span) out$reason[i] <- paste(c(if (nzchar(out$reason[i])) out$reason[i],
      "same df as the global test: this interaction test spans the global alternative (cell-based parameterization), not an independent test of the interaction"), collapse = "; ")
  }
  out
}
# Information criteria. Native AIC()/BIC() for every engine except mmrm: its own criteria count only covariance
# parameters under REML and use n = subjects, so it is put on nlme's convention (k = fixed + covariance parameters,
# n = observations, n - p under REML) and structures fitted by different packages share one penalty.
sx_ic <- function(m) {
  ll <- stats::logLik(m)
  if (inherits(m, "mmrm")) {
    p <- length(m$beta_est); k <- p + length(m$theta_est); n <- length(stats::residuals(m))
    nb <- if (isTRUE(m$reml)) n - p else n
    return(list(aic = -2 * as.numeric(ll) + 2 * k, bic = -2 * as.numeric(ll) + log(nb) * k, k = k, n_bic = nb,
                basis = "nlme convention (mmrm's own BIC differs)"))
  }
  nb <- attr(ll, "nobs")
  if (is.null(nb)) nb <- tryCatch(stats::nobs(m), error = function(e) NA_real_)
  list(aic = stats::AIC(m), bic = stats::BIC(m), k = attr(ll, "df"), n_bic = as.numeric(nb), basis = "native")
}
# Package a data frame as a result table.
sx_table <- function(name, df, notes = "", row_names = NULL) {
  df <- as.data.frame(df, stringsAsFactors = FALSE, check.names = FALSE)
  list(name = name, columns = I(names(df)),
       data = lapply(df, function(col) if (is.factor(col)) I(as.character(col)) else I(col)),
       row_names = I(as.character(row_names)), notes = notes)
}
"""

R_HELPERS += IDENTITY_R_HELPERS   # v1.3.2: model identity fingerprints in every script


def _derived_r(ds: Dataset, spec) -> str:
    a = alias(ds.var(spec.name).alias)
    src = [alias(ds.var(s).alias) for s in spec.sources]
    p = spec.params
    if spec.op == "mean_items":
        rhs = f"sx_item_mean(dat[, {r_vec(src)}], min_valid = {int(p['min_valid'])})"
    elif spec.op == "sum_items":
        rhs = f"sx_item_sum(dat[, {r_vec(src)}])"
    elif spec.op == "recode":
        frm = r_vec([m[0] for m in p["mapping"]])
        to = "c(" + ", ".join(r_num(m[1]) for m in p["mapping"]) + ")"
        rhs = f"sx_recode(dat${src[0]}, from = {frm}, to = {to}, keep_other = {'TRUE' if p['keep_other'] else 'FALSE'})"
    elif spec.op == "binarize":
        rhs = f"sx_binarize(dat${src[0]}, cutoff = {r_num(p['cutoff'])}, strict = {'TRUE' if p['strict'] else 'FALSE'})"
    elif spec.op == "square":
        rhs = f"dat${src[0]}^2"
    elif spec.op == "reverse":
        rhs = f"sx_reverse(dat${src[0]}, lo = {r_num(p['min'])}, hi = {r_num(p['max'])})"
    elif spec.op in V160_SAMPLE_OPS:
        g = f"dat${alias(ds.var(p['group']).alias)}" if p.get("group") else "NULL"
        conds = [f"({_filter_cond(ds, FilterSpec.from_dict(f))})" for f in p.get("eligible") or []]
        e = f"sx_elig({' & '.join(conds)})" if conds else "rep(TRUE, nrow(dat))"
        rhs = (f"sx_d04({r_str(spec.op)}, dat${src[0]}, g = {g}, e = {e}, "
               f"weight = {r_str(p.get('weight') or 'observation')})")
    elif spec.op == "scale_score":
        rhs = _scale_score_r(ds, spec)
    elif spec.op == "factor_score":
        sol, j = p["solution"], p["solution"]["factors"].index(p["factor"])
        num = lambda xs: "c(" + ", ".join(r_num(x) for x in xs) + ")"
        rhs = (f"sx_factor_score(dat[, {r_vec(src)}, drop = FALSE], center = {num(sol['center'])}, "
               f"scale = {num(sol['scale'])}, w = {num(r[j] for r in sol['weights'])})")
    else:
        fn = {"log": "sx_log", "sqrt": "sx_sqrt", "zscore": "sx_z", "center": "sx_center"}[spec.op]
        rhs = f"{fn}(dat${src[0]})"
    return f"dat${a} <- {rhs}  # {r_str(spec.describe())}"


V160_SAMPLE_OPS = ("group_mean", "center_grand", "center_within", "between_grand")
V160_OPS = ("reverse", "scale_score") + V160_SAMPLE_OPS
# v1.6.0 D02 / D04 helpers: written into the prepare part ONLY when a v1.6.0 derived variable is present, so every
# other generated script (and R_HELPERS) is byte-identical to v1.5.1. Twins of core.derive / core.scoring.
V160_DERIVE_HELPERS = r"""# ---- v1.6.0 derived-variable helpers (reverse scoring, scale scores, centring) ----
sx_reverse <- function(x, lo, hi) {
  x <- as.numeric(x)
  ifelse(!is.na(x) & x >= lo & x <= hi, lo + hi - x, NA_real_)
}
sx_elig <- function(e) { e[is.na(e)] <- FALSE; e }
sx_d04 <- function(op, x, g, e, weight) {
  x <- as.numeric(x); n <- length(x); ok <- e & !is.na(x)
  if (op == "center_grand" && weight == "observation") { out <- x - mean(x[ok]); out[!e] <- NA_real_; return(out) }
  ge <- e & !is.na(g)
  u <- unique(g[ok & !is.na(g)])
  gi <- match(g, u)
  gm_by <- vapply(seq_along(u), function(i) mean(x[ok & !is.na(gi) & gi == i]), 0)
  gm <- rep(NA_real_, n); sel <- ge & !is.na(gi); gm[sel] <- gm_by[gi[sel]]
  out <- rep(NA_real_, n)
  if (op == "group_mean") { out[ge] <- gm[ge]; return(out) }
  if (op == "center_within") { out[ge] <- x[ge] - gm[ge]; return(out) }
  grand <- if (weight == "observation") mean(x[ok]) else mean(gm_by)
  if (op == "center_grand") { out <- x - grand; out[!e] <- NA_real_; return(out) }
  out[ge] <- gm[ge] - grand
  out
}
sx_scale_score <- function(cols, mins, maxs, rev, w, struct, omap, rule, count, prop, aggregate, excl) {
  n <- length(cols[[1]]); k <- length(cols)
  A <- matrix(FALSE, n, k); S <- matrix(FALSE, n, k); V <- matrix(0, n, k)
  for (j in seq_len(k)) {
    x <- cols[[j]]
    if (!is.null(omap[[j]])) {
      x <- as.character(x); hit <- !is.na(x) & x %in% omap[[j]]$ids
      A[, j] <- hit; V[hit, j] <- omap[[j]]$sc[match(x[hit], omap[[j]]$ids)]
    } else {
      x <- as.numeric(x); pres <- !is.na(x)
      st <- pres & x %in% struct[[j]]
      an <- pres & !st & x >= mins[j] & x <= maxs[j]
      S[, j] <- st; A[, j] <- an
      V[an, j] <- if (rev[j]) mins[j] + maxs[j] - x[an] else x[an]
    }
  }
  a <- rowSums(A); ki <- if (excl) k - rowSums(S) else rep(k, n)
  ok <- if (rule == "complete") a == ki else if (!is.na(count)) a >= count else a >= ceiling(prop * ki - 1e-12)
  W <- matrix(w, n, k, byrow = TRUE)
  P <- if (excl) !S else matrix(TRUE, n, k)
  swx <- rowSums(ifelse(A, V * W, 0)); swa <- rowSums(ifelse(A, W, 0)); swp <- rowSums(ifelse(P, W, 0))
  s <- switch(aggregate, sum = swx, mean = swx / swa, prorated_sum = swp / swa * swx)
  s[!ok | a == 0 | ki == 0] <- NA_real_
  s
}
"""


# v1.6.0 D01 x F08: twin of core.factor_scores.compute_scores (emitted only when a factor_score variable exists)
V160_FACTOR_SCORE_HELPER = r"""sx_factor_score <- function(X, center, scale, w) {
  out <- rep(0, nrow(X))
  for (i in seq_len(ncol(X))) out <- out + (as.numeric(X[[i]]) - center[i]) / scale[i] * w[i]
  out[rowSums(is.na(X)) > 0] <- NA_real_
  out
}
"""


def _scale_score_r(ds: Dataset, spec) -> str:
    from ..core.scoring import ScaleDefinition

    d = ScaleDefinition.from_dict(spec.params["definition"])
    its = [d.item(n) for n in d.items_of(spec.params.get("subscale"))]
    cols = "list(" + ", ".join(f"dat${alias(ds.var(i.name).alias)}" for i in its) + ")"
    num = lambda xs: "c(" + ", ".join(r_num(x) for x in xs) + ")"
    struct = "list(" + ", ".join(num(i.structural_codes) if i.structural_codes else "numeric(0)" for i in its) + ")"
    omap = "list(" + ", ".join(
        "NULL" if i.ordinal_map is None else
        f"list(ids = c({', '.join(r_str(k) for k in i.ordinal_map)}), sc = {num(i.ordinal_map.values())})"
        for i in its) + ")"
    ma = d.min_answered or {}
    return (f"sx_scale_score({cols}, mins = {num(i.min for i in its)}, maxs = {num(i.max for i in its)}, "
            f"rev = c({', '.join('TRUE' if i.reverse else 'FALSE' for i in its)}), "
            f"w = {num(1.0 if i.weight is None else i.weight for i in its)}, struct = {struct}, omap = {omap}, "
            f"rule = {r_str(d.rule)}, count = {r_num(ma.get('count'))}, prop = {r_num(ma.get('proportion'))}, "
            f"aggregate = {r_str(d.aggregate)}, excl = {'TRUE' if d.structural_rule == 'exclude_from_denominator' else 'FALSE'})")


def _filter_cond(ds: Dataset, f) -> str:
    a = f"dat${alias(ds.var(f.variable).alias)}"
    if f.op == "is_missing":
        cond = f"is.na({a})"
    elif f.op == "not_missing":
        cond = f"!is.na({a})"
    elif f.op == "in":
        cond = f"{a} %in% {r_vec(f.value)}"
    elif f.op == "not_in":
        cond = f"!is.na({a}) & !({a} %in% {r_vec(f.value)})"
    else:
        if f.op not in ("==", "!=", "<", "<=", ">", ">="):
            raise ValueError(f"Unknown filter operator {f.op!r}")
        cond = f"{a} {f.op} {r_value(f.value)}"
    return cond


def _filter_r(ds: Dataset, f) -> str:
    # which() drops rows where the condition is NA, matching the Python filter.
    return f"dat <- dat[which({_filter_cond(ds, f)}), , drop = FALSE]"


def data_load_parts(ds: Dataset, csv_path: str) -> tuple[str, str]:
    """(read, prepare): the read part loads the exported CSV of codes once; the prepare part
    rebuilds `dat` from it (derived variables, filters, variable coding, holdout). The
    worker re-runs only the prepare part when just the metadata or the analysis-specific
    treatment changed; the recorded script is always read + prepare."""
    variables = list(ds.variables.values())
    base = [v for v in variables if not ds.is_derived(v.name)]
    rowcol = len(base) + bool(ds.holdout) == 1 and _row_column_needed(ds)
    read = [
        R_HELPERS,
        "# ---- StatExplore: data preparation ----",
        f"# Source file: {r_str(Path(ds.source.path).name)}",
        "# Values declared as user-missing in the source were exported as NA.",
        f"sx_data_file <- {r_str(csv_path)}",
        "sx_raw <- utils::read.csv(",
        "  sx_data_file, na.strings = \"\", fileEncoding = \"UTF-8\", check.names = FALSE,",
        "  colClasses = c(", *r_vec_lines([_COLCLASS[v.storage] for v in base]
                                          + (["character"] if ds.holdout else []) + (["integer"] if rowcol else []),
                                          [v.alias for v in base] + (["sx_split"] if ds.holdout else [])
                                          + ([ROW_COLUMN] if rowcol else [])),
        "  )", ")",
        *([ROW_COLUMN_DROP] if rowcol else []),
        "sx_result <- list(n_raw = nrow(sx_raw))",
    ]
    lines = [
        "# Internal names (v001, ...) -> variable names",
        "sx_names <- c(", *r_vec_lines([v.display_name for v in variables], [v.alias for v in variables]), ")",
        "dat <- sx_raw",
    ]
    treatments = getattr(ds, "treatments", [])
    if treatments:
        lines.append("# Analysis-specific variable treatment (this analysis only; the dataset's "
                     "measurement levels are unchanged):")
        for t, text in treatments:
            note = "kept as its numeric codes" if t.treatment == "continuous" else f"coded as {t.treatment} categories"
            lines.append(f"#   {alias(ds.var(t.variable).alias)} {note}: {r_str(text)}")
    if ds.derived:
        lines.append("# Derived variables (computed on numeric codes, before filters)")
        if any(spec.op in V160_OPS for spec in ds.derived.values()):
            lines.append(V160_DERIVE_HELPERS.rstrip("\n"))
        if any(spec.op == "factor_score" for spec in ds.derived.values()):
            lines.append(V160_FACTOR_SCORE_HELPER.rstrip("\n"))
        lines.extend(_derived_r(ds, spec) for spec in ds.derived.values())
    if ds.filters:
        lines.append("# Row filters")
        lines.extend(_filter_r(ds, f) for f in ds.filters)
    cat_lines = []
    for v in variables:
        if not v.is_categorical or v.storage is Storage.DATETIME:
            continue
        levels = ds.levels(v.name)
        if not levels:
            continue
        labels = level_labels(ds, v.name, levels)
        a = alias(v.alias)
        cat_lines.append(
            f"dat${a} <- factor(dat${a}, levels = {r_vec(levels)}, labels = {r_vec(labels)})"
        )
        if v.reference_level is not None and v.reference_level in levels:
            ref = labels[levels.index(v.reference_level)]
            cat_lines.append(f"dat${a} <- stats::relevel(dat${a}, ref = {r_str(ref)})")
    if cat_lines:
        lines.append("# Categorical variables: numeric codes -> labelled factor levels")
        lines.extend(cat_lines)
    if ds.holdout:
        h = ds.holdout
        lines += [
            f"# Holdout: {int(round(h.fraction * 100))}% of " + ("participants" if h.group else "rows")
            + f" reserved (seed {h.seed}); exploration uses the training rows only",
            "sx_holdout_dat <- dat[dat$sx_split == \"holdout\", , drop = FALSE]",
            "dat <- dat[dat$sx_split == \"train\", , drop = FALSE]",
        ]
    lines.append("sx_result <- list(n_rows = nrow(dat), n_cols = ncol(dat))")
    return "\n".join(read) + "\n", "\n".join(lines) + "\n"


def _row_column_needed(ds: Dataset) -> bool:
    from ..analysis.session import row_column_needed

    return row_column_needed(ds)


def data_load_script(ds: Dataset, csv_path: str) -> str:
    """Script that reads the exported CSV, computes derived variables, applies filters, and
    applies variable coding. Executed by the worker and included verbatim in "View Code"."""
    read, prepare = data_load_parts(ds, csv_path)
    return read + prepare
