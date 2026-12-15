## Summarise raw replicate CSVs into summary.json + SUMMARY.md tables, per PREDECLARED.md rules.
source("E:/sx_v160_work/mi/calib/common.R")
suppressPackageStartupMessages(library(jsonlite))
rd <- function(prefix) {
  fs <- list.files(RAW_DIR, pattern = paste0("^", prefix, ".*\\.csv$"), full.names = TRUE)
  d <- do.call(rbind, lapply(fs, function(f) read.csv(f, stringsAsFactors = FALSE)[, 1:20]))
  if (is.null(d)) return(NULL)
  d[!duplicated(d[, c("cell", "method", "r", "estimand")]), ]
}
rdx <- function(prefix) {   # with extras
  fs <- list.files(RAW_DIR, pattern = paste0("^", prefix, ".*\\.csv$"), full.names = TRUE)
  d <- do.call(rbind, lapply(fs, function(f) read.csv(f, stringsAsFactors = FALSE)))
  if (is.null(d)) return(NULL)
  d[!duplicated(d[, c("cell", "method", "r", "estimand")]), ]
}
## one check pair (bias, coverage) on the usable rows
check <- function(d, delta, use = c("ok")) {
  n_all <- length(unique(d$r)); u <- d[d$status %in% use & !is.na(d$est), ]
  R <- nrow(u); truth <- d$truth[1]
  est <- mean(u$est); bias <- est - truth; sdv <- sd(u$est); mb <- sdv / sqrt(R)
  zb <- abs(bias) / mb
  cv <- mean(u$cover, na.rm = TRUE); mc <- sqrt(0.95 * 0.05 / R); zc <- abs(cv - 0.95) / mc
  st <- function(z, extra_fail = FALSE) if (extra_fail || z > 4) "FAIL" else if (z > 3) "REVIEW" else "PASS"
  list(truth = truth, R_replicates = n_all, R_used = R,
       n_failed = sum(d$status == "failed"), n_withheld = sum(d$status == "withheld"),
       n_nonconv = sum(d$status == "nonconv"),
       mean_est = est, bias = bias, sd_est = sdv, bias_mcse = mb, bias_z = zb, bias_delta = delta,
       bias_band = sprintf("|bias| <= 3 MCSE (%.4g) and <= %.3g", 3 * mb, delta),
       bias_check = st(zb, abs(bias) > delta),
       coverage = cv, coverage_mcse = mc, coverage_z = zc,
       coverage_band = sprintf("[%.4f, %.4f]", 0.95 - 3 * mc, 0.95 + 3 * mc), coverage_check = st(zc),
       mean_se = mean(sqrt(u$t)), mean_df = median(u$df))
}
route_verdict <- function(checks, extra_fail = FALSE) {
  s <- unlist(lapply(checks, function(x) c(x$bias_check, x$coverage_check)))
  if (extra_fail || any(s == "FAIL") || sum(s != "PASS") >= 2) "FAIL"
  else if (sum(s == "REVIEW") == 1) "REVIEW_REQUIRED" else "PASS"
}
S <- list(); MD <- character(0)
tab <- function(title, ch) {
  MD <<- c(MD, paste0("\n#### ", title, "\n"),
    "| check | truth | R used | failed | withheld | nonconv | mean est | bias | bias MCSE | bias z | bias | coverage | cov MCSE | cov band | cov |",
    "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
  for (nm in names(ch)) { x <- ch[[nm]]
    MD <<- c(MD, sprintf("| %s | %.4f | %d | %d | %d | %d | %.4f | %+.4f | %.4f | %.2f | %s | %.4f | %.4f | %s | %s |",
      nm, x$truth, x$R_used, x$n_failed, x$n_withheld, x$n_nonconv, x$mean_est, x$bias, x$bias_mcse, x$bias_z,
      x$bias_check, x$coverage, x$coverage_mcse, x$coverage_band, x$coverage_check)) }
}
runtime <- function(d) { u <- d[!duplicated(d[, c("cell", "method", "r")]), ]; round(sum(u$secs, na.rm = TRUE) / 60, 1) }

## ---- C1 ----
d <- rdx("c1_")
if (!is.null(d)) {
  ch <- list(); for (cl in c("TAIL", "MCAR")) for (m in c("pmm", "norm")) {
    x <- d[d$cell == cl & d$method == m, ]; if (nrow(x)) ch[[paste(cl, m)]] <- check(x, 0.05) }
  fl <- sapply(c("TAIL", "MCAR"), function(cl) { x <- d[d$cell == cl & d$method == "pmm", ]; mean(x$flag) })
  nfl <- sapply(c("TAIL", "MCAR"), function(cl) sum(d$cell == cl & d$method == "pmm"))
  crit_a <- isTRUE(fl[["TAIL"]] >= 0.90) && isTRUE(fl[["MCAR"]] <= 0.05)
  pass_ch <- ch[intersect(names(ch), c("TAIL norm", "MCAR pmm", "MCAR norm"))]
  v <- route_verdict(pass_ch, extra_fail = !crit_a)
  S$C1 <- list(checks = ch, flag_rate = as.list(fl), flag_R = as.list(nfl), criterion_a_pass = crit_a,
               characterisation_only = "TAIL pmm", verdict = v, runtime_min = runtime(d),
               flag_beyond_mean = tapply(d$beyond, d$cell, mean), flag_outer_mean = tapply(d$outer, d$cell, mean))
  MD <- c(MD, "\n### C1 - I01 PMM guidance (PF121)", sprintf("\nFlag rate TAIL = %.3f (R=%d), MCAR = %.3f (R=%d); criterion (a) %s. Route verdict (checks TAIL norm, MCAR pmm, MCAR norm + (a)): **%s**. TAIL pmm = characterisation only.",
    fl[["TAIL"]], nfl[["TAIL"]], fl[["MCAR"]], nfl[["MCAR"]], if (crit_a) "PASS" else "FAIL", v))
  tab("C1 slope (delta 0.05)", ch)
}
## ---- C2 ----
d <- rdx("c2_")
if (!is.null(d)) {
  S$C2 <- list(); MD <- c(MD, "\n### C2 - I03/I04 two-level MI + pooled LMM/GLMM (PF122)")
  allch <- list()
  for (cl in sort(unique(d$cell))) {
    x <- d[d$cell == cl & d$method == "2l", ]
    ch <- lapply(split(x, x$estimand)[c("x", "w")], check, delta = 0.05)
    chs <- lapply(split(x, x$estimand)[c("x", "w")], check, delta = 0.05, use = c("ok", "nonconv"))
    allch[[cl]] <- ch
    S$C2[[cl]] <- list(checks = ch, sensitivity_including_nonconv = chs, cell_verdict = route_verdict(ch),
                       runtime_min = runtime(d[d$cell == cl, ]))
    MD <- c(MD, sprintf("\nCell %s: cell verdict **%s**; runtime %.1f min.", cl, route_verdict(ch), runtime(d[d$cell == cl, ])))
    tab(paste0("C2 cell ", cl, " (2l imputation; primary = excluding replicates with analysis-model convergence warnings)"), ch)
    if (any(x$status == "nonconv")) tab(paste0("C2 cell ", cl, " sensitivity: including non-converged replicates"), chs)
    if (cl == "B") { y <- d[d$cell == "B" & d$method == "pmm_flat", ]
      if (nrow(y)) { cc <- lapply(split(y, y$estimand)[c("x", "w")], check, delta = 0.05, use = c("ok", "nonconv"))
        S$C2$B_flat_pmm_comparator <- cc; tab("C2 cell B comparator: single-level pmm, cluster ignored (CHARACTERISATION ONLY)", cc) } }
  }
  i03 <- unlist(allch[intersect(names(allch), c("A", "B", "C"))], recursive = FALSE)
  S$C2$route_I03_verdict <- route_verdict(i03)
  if (!is.null(allch$D)) S$C2$route_I04_verdict <- route_verdict(allch$D)
  MD <- c(MD, sprintf("\nRoute I03 (LMM, cells %s): **%s**. Route I04 (GLMM, cell D): **%s**.",
    paste(intersect(names(allch), c("A", "B", "C")), collapse = ","), S$C2$route_I03_verdict,
    if (is.null(S$C2$route_I04_verdict)) "not run" else S$C2$route_I04_verdict))
}
## ---- C3 ----
d <- rdx("c3_")
if (!is.null(d)) {
  S$C3 <- list(); MD <- c(MD, "\n### C3 - I05 pooled reliability / ICC / variance components (PF123)")
  al <- list(); ic <- list(); wh_fail <- FALSE
  for (cl in sort(unique(d$cell))) {
    x <- d[d$cell == cl, ]
    if (cl %in% c("A1", "A2")) { ch <- list(alpha = check(x, 0.02)); al[[cl]] <- ch }
    else {
      nrep <- length(unique(x$r)); wr <- length(unique(x$r[x$status == "withheld"])) / nrep
      if (wr > 0.05) wh_fail <- TRUE
      ch <- list(icc = check(x[x$estimand == "icc", ], 0.02), log_sb2 = check(x[x$estimand == "log_sb2", ], 0.05),
                 log_sw2 = check(x[x$estimand == "log_sw2", ], 0.05))
      ic[[cl]] <- ch; S$C3[[paste0(cl, "_withheld_rate")]] <- wr
      MD <- c(MD, sprintf("\nCell %s withheld rate (sigma_b^2 <= 0 in any imputation) = %.4f (limit 0.05): %s", cl, wr, if (wr <= 0.05) "PASS" else "FAIL"))
    }
    S$C3[[cl]] <- list(checks = ch, cell_verdict = route_verdict(ch), runtime_min = runtime(x))
    tab(sprintf("C3 cell %s (runtime %.1f min, cell verdict %s)", cl, runtime(x), route_verdict(ch)), ch)
  }
  if (length(al)) S$C3$route_alpha_verdict <- route_verdict(unlist(al, recursive = FALSE))
  if (length(ic)) S$C3$route_icc_verdict <- route_verdict(unlist(ic, recursive = FALSE), extra_fail = wh_fail)
  MD <- c(MD, sprintf("\nRoute alpha (A1,A2): **%s**. Route ICC/variance components (I1,I2): **%s**.",
    if (is.null(S$C3$route_alpha_verdict)) "not run" else S$C3$route_alpha_verdict,
    if (is.null(S$C3$route_icc_verdict)) "not run" else S$C3$route_icc_verdict))
}
## ---- C4 ----
d <- rdx("c4_")
if (!is.null(d)) {
  nrep <- length(unique(d$r)); wr <- length(unique(d$r[d$status == "withheld"])) / nrep
  ch <- lapply(split(d, d$estimand)[unique(d$estimand)], check, delta = 0.03)
  u <- d[!duplicated(d$r), ]
  v <- route_verdict(ch, extra_fail = wr > 0.05)
  S$C4 <- list(checks = ch, R_replicates = nrep, withheld_rate = wr, n_withheld = sum(u$status == "withheld"),
               n_failed = sum(u$status == "failed"),
               n_structure_mismatch_replicates = sum(u$n_mismatch > 0, na.rm = TRUE),
               total_boot_invalid = sum(u$n_boot_invalid, na.rm = TRUE), verdict = v, runtime_min = runtime(d))
  MD <- c(MD, "\n### C4 - I06 factor inference after MI (PF123)",
    sprintf("\nR = %d replicates; withheld %d (rate %.4f; > 0.05 = FAIL per orchestrator clarification); structure-mismatch replicates %d; failed %d; invalid bootstrap fits total %d. Route verdict: **%s**. Runtime %.1f min.",
      nrep, S$C4$n_withheld, wr, S$C4$n_structure_mismatch_replicates, S$C4$n_failed, S$C4$total_boot_invalid, v, runtime(d)))
  tab("C4 loadings (delta 0.03)", ch)
}
## ---- C5 ----
d <- rdx("c5_")
if (!is.null(d)) {
  ch <- list(slope = check(d[d$estimand == "slope", ], 0.02), mean = check(d[d$estimand == "mean", ], 0.05))
  v <- route_verdict(ch)
  S$C5 <- list(checks = ch, verdict = v, ships = (v == "PASS" && all(unlist(lapply(ch, function(x) c(x$bias_check, x$coverage_check))) == "PASS")),
               runtime_min = runtime(d), mean_dfc = mean(d$dfc, na.rm = TRUE), mean_n_sample = mean(d$n_sample, na.rm = TRUE))
  MD <- c(MD, "\n### C5 - I08 survey-design MI feasibility (PF122/PF123)",
    sprintf("\nRoute verdict **%s**; OWN-160-08 (ship only if every check passes): %s. Runtime %.1f min.", v,
      if (S$C5$ships) "every check PASS" else "NOT every check passes -> route stays refused", runtime(d)))
  tab("C5 (slope delta 0.02, mean delta 0.05)", ch)
}
writeLines(toJSON(S, auto_unbox = TRUE, pretty = TRUE, digits = 8, na = "null"), file.path(CALIB_DIR, "summary.json"))
writeLines(MD, file.path(CALIB_DIR, "SUMMARY_tables.md"))
cat(MD, sep = "\n")
