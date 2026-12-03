# ---- StatExplore helper functions ----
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
# ---- StatExplore: model identity fingerprints (schema 2, SHA-256) ----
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

# ---- StatExplore: data preparation ----
# Source file: "bench_100000.csv"
# Values declared as user-missing in the source were exported as NA.
sx_data_file <- "E:/sx_tmp/qual/tmpk6wixa9z/data.csv"
sx_raw <- utils::read.csv(
  sx_data_file, na.strings = "", fileEncoding = "UTF-8", check.names = FALSE,
  colClasses = c(
    v001 = "numeric",
    v002 = "numeric",
    v003 = "numeric",
    v004 = "numeric",
    v005 = "numeric",
    v006 = "numeric",
    v007 = "numeric",
    v008 = "character",
    v009 = "character"
  )
)
sx_result <- list(n_raw = nrow(sx_raw))
# Internal names (v001, ...) -> variable names
sx_names <- c(
    v001 = "y",
    v002 = "x1",
    v003 = "x2",
    v004 = "x3",
    v005 = "pos",
    v006 = "count",
    v007 = "b",
    v008 = "g2",
    v009 = "g4"
)
dat <- sx_raw
# Categorical variables: numeric codes -> labelled factor levels
dat$v007 <- factor(dat$v007, levels = c(0.0, 1.0), labels = c("0", "1"))
dat$v008 <- factor(dat$v008, levels = c("A", "B"), labels = c("A", "B"))
dat$v009 <- factor(dat$v009, levels = c("G1", "G2", "G3", "G4"), labels = c("G1", "G2", "G3", "G4"))
sx_result <- list(n_rows = nrow(dat), n_cols = ncol(dat))

sx_T <- list()
# ---- StatExplore: analysis ----
sx_t0 <- proc.time()[["elapsed"]]
sx_used <- c("v001", "v009")
sx_T[[length(sx_T)+1]] <- c(1, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_d <- sx_complete(dat, sx_used)
sx_T[[length(sx_T)+1]] <- c(2, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
if (nrow(sx_d) < 3) stop("Fewer than 3 complete cases for these variables.")
sx_T[[length(sx_T)+1]] <- c(3, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
if (nlevels(sx_d$v009) < 2) stop(sx_names[["v009"]], " needs at least 2 groups with data.")
sx_T[[length(sx_T)+1]] <- c(4, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_cells <- table(sx_d[, c("v009"), drop = FALSE])
sx_T[[length(sx_T)+1]] <- c(5, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
if (any(sx_cells == 0)) stop("Some combinations of factor levels have no observations, so the ",
  "factorial model is not estimable. Collapse levels or remove a factor.")
sx_T[[length(sx_T)+1]] <- c(6, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_d$sx_id <- factor(seq_len(nrow(sx_d)))
sx_T[[length(sx_T)+1]] <- c(7, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_lm0 <- stats::lm(v001 ~ v009, data = sx_d, contrasts = stats::setNames(rep(list("contr.sum"), 1), c("v009")))
sx_T[[length(sx_T)+1]] <- c(8, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_perfect <- function(m) { f <- stats::fitted(m); r <- stats::df.residual(m)
  r < 1 || sum(stats::residuals(m)^2) / r < (mean(f)^2 + (if (length(f) > 1) stats::var(f) else 0)) * 1e-30 }
sx_T[[length(sx_T)+1]] <- c(9, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
if (sx_perfect(sx_lm0)) stop("Not estimable: the residual variance is zero (every observation equals its cell / fitted value) or no residual df is left, so no F test or p-value can be computed.")
sx_T[[length(sx_T)+1]] <- c(10, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_fit <- afex::aov_car(v001 ~ v009 + Error(sx_id), data = sx_d, type = 3,
  anova_table = list(es = c("pes", "ges")))
sx_T[[length(sx_T)+1]] <- c(11, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_ow1 <- summary(stats::aov(stats::as.formula(paste(sx_used[1], "~", sx_used[2])), data = sx_d))[[1]]
sx_T[[length(sx_T)+1]] <- c(12, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_sse <- sx_ow1[["Sum Sq"]][1]; sx_ssr <- sx_ow1[["Sum Sq"]][2]; sx_mse <- sx_ow1[["Mean Sq"]][2]
sx_T[[length(sx_T)+1]] <- c(13, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_at <- as.data.frame(sx_fit$anova_table)
sx_T[[length(sx_T)+1]] <- c(14, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_tabs <- list(sx_table("ANOVA table", data.frame(effect = rownames(sx_at), df1 = sx_at[["num Df"]],
  df2 = sx_at[["den Df"]], MSE = sx_at$MSE, F = sx_at$F, p = sx_at[["Pr(>F)"]], partial_eta2 = sx_at$pes,
  generalized_eta2 = sx_at$ges, eta2 = sx_sse / (sx_sse + sx_ssr), omega2 = (sx_sse - sx_ow1$Df[1] * sx_mse) / (sx_sse + sx_ssr + sx_mse), SS_effect = sx_sse, SS_total = sx_sse + sx_ssr), notes = paste0("Type III sums of squares with sum-to-zero contrasts (afex).", " eta2 = SS_effect / SS_total; omega2 = (SS_effect - df1 x MSE) / (SS_total + MSE), not truncated at 0. ", "Magnitudes describe this sample; they are not clinical or practical importance thresholds.")))
sx_T[[length(sx_T)+1]] <- c(15, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_ci_adj <- function(s) { m <- attr(s, "mesg"); m <- m[grepl("^Conf-level adjustment", m)]
  if (length(m)) sub("^Conf-level adjustment: ", "simultaneous, ", m[1]) else "unadjusted (per comparison)" }
sx_T[[length(sx_T)+1]] <- c(16, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_emn <- character()
sx_T[[length(sx_T)+1]] <- c(17, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_emq <- function(expr) { sx_emn <<- character(); withCallingHandlers(expr, message = function(m) {
  sx_emn <<- unique(c(sx_emn, trimws(conditionMessage(m)))); invokeRestart("muffleMessage") }) }
sx_T[[length(sx_T)+1]] <- c(18, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_emnote <- function(base) paste(c(base[nzchar(base)], if (length(sx_emn)) paste0("emmeans reported: ", sx_emn)),
  collapse = " ")
sx_T[[length(sx_T)+1]] <- c(19, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_units <- function(t, s, m = 0) { for (cc in intersect(c("emmean", "estimate", "lower.CL", "upper.CL"), names(t))) t[[cc]] <- t[[cc]] * s + m; if ("SE" %in% names(t)) t$SE <- t$SE * s; t }
sx_T[[length(sx_T)+1]] <- c(20, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_em <- sx_emq(emmeans::emmeans(sx_fit, ~ v009))
sx_T[[length(sx_T)+1]] <- c(21, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_tabs[[length(sx_tabs) + 1]] <- sx_table(paste0("Estimated marginal means: ", sx_names[["v009"]]),
  sx_units(as.data.frame(summary(sx_em, level = 0.95)), 1, 0), notes = sx_emnote(""))
sx_T[[length(sx_T)+1]] <- c(22, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_pw <- summary(pairs(sx_em, adjust = "tukey"), infer = c(TRUE, TRUE), level = 0.95)
sx_T[[length(sx_T)+1]] <- c(23, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_tabs[[length(sx_tabs) + 1]] <- sx_table(paste0("Pairwise comparisons: ", sx_names[["v009"]]),
  sx_units(as.data.frame(sx_pw), 1), notes = paste0("p-values adjusted: ", "tukey", " (family: all pairs of this ",
  "factor). Confidence intervals: ", sx_ci_adj(sx_pw), "."))
sx_T[[length(sx_T)+1]] <- c(24, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_ncf_bound <- function(F, d1, d2, target) { if (stats::pf(F, d1, d2) < target) return(0)
  stats::uniroot(function(l) stats::pf(F, d1, d2, ncp = l) - target, c(0, max(10, 4 * F * d1)), extendInt = "downX",
    tol = 1e-10)$root }
sx_T[[length(sx_T)+1]] <- c(25, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_F1 <- sx_ow1[["F value"]][1]; sx_N1 <- nrow(sx_d)
sx_T[[length(sx_T)+1]] <- c(26, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_eta_ci <- tryCatch(vapply(c(1 - (1 - 0.95) / 2, (1 - 0.95) / 2), function(p) {
  l <- sx_ncf_bound(sx_F1, sx_ow1$Df[1], sx_ow1$Df[2], p); l / (l + sx_N1) }, 0), error = function(e) c(NA_real_, NA_real_))
sx_T[[length(sx_T)+1]] <- c(27, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_values <- list(eta2_ci_low = sx_eta_ci[1], eta2_ci_high = sx_eta_ci[2], eta2_ci_method = if (anyNA(sx_eta_ci))
  "not computable: the noncentral F inversion failed" else "noncentral F inversion (two-sided), lambda / (lambda + N)")
sx_T[[length(sx_T)+1]] <- c(28, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_lev <- car::leveneTest(v001 ~ interaction(v009), data = sx_d, center = stats::median)
sx_T[[length(sx_T)+1]] <- c(29, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_tabs[[length(sx_tabs) + 1]] <- sx_table("Levene's test (median-centred, across cells)",
  data.frame(F = sx_lev[1, "F value"], df1 = sx_lev[1, "Df"], df2 = sx_lev[2, "Df"], p = sx_lev[1, "Pr(>F)"]))
sx_T[[length(sx_T)+1]] <- c(30, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_st_p <- function(p) if (is.na(p)) "not_assessable" else if (p < 0.05) "review_recommended" else "no_detected_concern"
sx_T[[length(sx_T)+1]] <- c(31, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_arow <- function(check, algorithm, status, rule, statistic_name = NA_character_, statistic = NA_real_, df = NA_real_,
  p = NA_real_, value = NA_real_, n = NA_real_) data.frame(check = check, algorithm = algorithm,
  statistic_name = statistic_name, statistic = statistic, df = df, p = p, value = value, n = n, status = status,
  rule = rule, stringsAsFactors = FALSE)
sx_T[[length(sx_T)+1]] <- c(32, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_rule_p <- "p < .05 at this diagnostic's own test: review recommended (a larger p is no detected concern, not proof)"
sx_T[[length(sx_T)+1]] <- c(33, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_assess <- NULL
sx_T[[length(sx_T)+1]] <- c(34, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_rsw <- sx_shapiro(stats::residuals(sx_lm0))
sx_T[[length(sx_T)+1]] <- c(35, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_assess <- rbind(sx_assess, sx_arow("Residual normality", "stats::shapiro.test on the model residuals (3 <= n <= 5000)",
  sx_st_p(sx_rsw[["p"]]), sx_rule_p, "W", sx_rsw[["W"]], p = sx_rsw[["p"]],
  n = length(stats::residuals(sx_lm0))))
sx_T[[length(sx_T)+1]] <- c(36, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_values$assessment <- sx_assess   # one-way: the ANOVA inventory is frozen (ATA-003): no new table
sx_T[[length(sx_T)+1]] <- c(37, proc.time()[["elapsed"]] - sx_t0)
sx_t0 <- proc.time()[["elapsed"]]
sx_result <- list(tables = sx_tabs, values = sx_values, n_used = nrow(sx_d), n_excluded = nrow(dat) - nrow(sx_d))

sx_T[[length(sx_T)+1]] <- c(38, proc.time()[["elapsed"]] - sx_t0)
# ---- StatExplore: standard plot data from the fitted object above (B-07; no refit) ----
sx_t0 <- proc.time()[["elapsed"]]
sx_result$plot_data <- tryCatch(local({
  sx_pd_fs <- c("v009")
  # model-based cell means of the fitted ANOVA (emmeans on the afex fit: pooled error variance, df_error)
  sx_emn <- character()
  sx_emq <- function(expr) { sx_emn <<- character(); withCallingHandlers(expr, message = function(m) {
    sx_emn <<- unique(c(sx_emn, trimws(conditionMessage(m)))); invokeRestart("muffleMessage") }) }
  sx_emnote <- function(base) paste(c(base[nzchar(base)], if (length(sx_emn)) paste0("emmeans reported: ", sx_emn)),
    collapse = " ")
  sx_pd_em <- as.data.frame(sx_emq(emmeans::emmeans(sx_fit, specs = sx_pd_fs, level = 0.95)))
  if (length(sx_emn)) sx_result$notes <<- c(sx_result$notes, paste0("emmeans reported (plot data): ", sx_emn))
  sx_pd_key <- function(d) do.call(paste, c(lapply(sx_pd_fs, function(f) as.character(d[[f]])), sep = "\r"))
  sx_pd_k <- sx_pd_key(sx_pd_em); sx_pd_kr <- sx_pd_key(sx_d)
  sx_pd_raw_n <- vapply(sx_pd_k, function(k) sum(sx_pd_kr == k), 0)
  sx_pd_raw_m <- vapply(sx_pd_k, function(k) mean(sx_d$v001[sx_pd_kr == k]), 0)
  list(status = "ok", schema = "sx-plot-data/1", kind = "cells", n = nrow(sx_d), conf = 0.95, factors = I(sx_pd_fs),
    factor_names = I(unname(vapply(sx_pd_fs, function(f) sx_names[[f]], ""))),
    levels = lapply(sx_pd_fs, function(f) I(as.character(sx_pd_em[[f]]))),
    mean = I(unname(sx_pd_em$emmean)), lo = I(unname(sx_pd_em$lower.CL)), hi = I(unname(sx_pd_em$upper.CL)),
    df = I(unname(sx_pd_em$df)), raw_n = I(unname(sx_pd_raw_n)), raw_mean = I(unname(sx_pd_raw_m)),
    interval = "model-based (pooled error variance)")
}), error = function(e) list(status = "failed", reason = conditionMessage(e)))

sx_T[[length(sx_T)+1]] <- c(40, proc.time()[["elapsed"]] - sx_t0)
sx_tt <- do.call(rbind, sx_T); o <- order(-sx_tt[,2]); for (j in o[1:12]) cat(sprintf("%6.3f s  block %d\n", sx_tt[j,2], sx_tt[j,1]))