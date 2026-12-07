# StatExplore alpha.6 reference campaign A6-MEQ-1: power of mean equivalence (TOST) and mean noninferiority designs.
# Generated ONLY in a separate reference library (never StatExplore's r/library; not a production dependency):
#   Rscript --vanilla generate_reference.R <reference library> <output directory>
# References: PowerTOST power.TOST(method = "exact", logscale = FALSE) and power.noninf(logscale = FALSE);
#             TOSTER power_t_TOST (TOST only).
# Conventions mapped to StatExplore's raw-scale designs (checked against the package sources, see README.md):
#   one sample, SD sigma of the observations : TOSTER type "one.sample"; PowerTOST design "paired" with CV = sigma / sqrt(2)
#   paired, sigma = SD of the paired DIFFERENCES: TOSTER type "paired"; PowerTOST design "paired" with CV = sigma / sqrt(2)
#     (PowerTOST's paired design has bkni = 2: se = CV sqrt(2 / n), i.e. CV is the per-measurement SD)
#   two groups, pooled, common SD sigma, n1 / n2: TOSTER type "two.sample" with n = c(n1, n2);
#     PowerTOST design "parallel" (bkni = 1, df = n1 + n2 - 2) with n = c(n1, n2) and CV = sigma
#   noninferiority "higher is better" (H0 theta <= -m): power.noninf(margin = -m); "lower is better": margin = +m
args <- commandArgs(trailingOnly = TRUE)
lib <- args[1]; out <- args[2]
.libPaths(c(lib, .Library))
suppressPackageStartupMessages({ library(PowerTOST); library(TOSTER) })
dir.create(out, showWarnings = FALSE, recursive = TRUE)
f17 <- function(x) ifelse(is.na(x), "NA", sprintf("%.17g", x))

n2_of <- function(layout, n, ratio) if (layout == "two") ceiling(ratio * n) else 0L
ref_tost <- function(layout, n, ratio, theta, sigma, lower, upper, alpha) {
  if (layout == "two") {
    nn <- c(n, n2_of(layout, n, ratio))
    pt_ <- suppressMessages(power.TOST(alpha = alpha, logscale = FALSE, theta1 = lower, theta2 = upper, theta0 = theta,
                                       CV = sigma, n = nn, design = "parallel", method = "exact"))
    to_ <- power_t_TOST(n = nn, delta = theta, sd = sigma, low_eqbound = lower, high_eqbound = upper, alpha = alpha,
                        type = "two.sample")$power
  } else {
    pt_ <- suppressMessages(power.TOST(alpha = alpha, logscale = FALSE, theta1 = lower, theta2 = upper, theta0 = theta,
                                       CV = sigma / sqrt(2), n = n, design = "paired", method = "exact"))
    to_ <- power_t_TOST(n = n, delta = theta, sd = sigma, low_eqbound = lower, high_eqbound = upper, alpha = alpha,
                        type = if (layout == "one") "one.sample" else "paired")$power
  }
  c(powertost = pt_, toster = to_)
}
ref_noninf <- function(layout, n, ratio, theta, sigma, margin, direction, alpha) {
  sm <- if (direction == "higher") -margin else margin
  if (layout == "two") {
    suppressMessages(power.noninf(alpha = alpha, logscale = FALSE, margin = sm, theta0 = theta, CV = sigma,
                                  n = c(n, n2_of(layout, n, ratio)), design = "parallel"))
  } else {
    suppressMessages(power.noninf(alpha = alpha, logscale = FALSE, margin = sm, theta0 = theta, CV = sigma / sqrt(2),
                                  n = n, design = "paired"))
  }
}

# ---- grid 1: TOST power at given n ----
rows <- list(); id <- 0
margins <- list(c(-0.5, 0.5), c(-1, 1), c(-0.3, 0.6))
for (layout in c("one", "paired", "two")) for (ratio in if (layout == "two") c(1, 1.5, 0.5) else 1)
for (alpha in c(0.05, 0.025)) for (mg in margins) for (theta in c(0, 0.1, 0.25)) for (sigma in c(1, 2.5))
for (n in c(2, 3, 5, 10, 20, 40, 80, 200, 1000)) {
  r <- ref_tost(layout, n, ratio, theta, sigma, mg[1], mg[2], alpha); id <- id + 1
  rows[[id]] <- data.frame(id = sprintf("T%04d", id), design = paste0("equiv_", layout), n = n, ratio = ratio,
                           n2 = n2_of(layout, n, ratio), theta = theta, sd = sigma, lower = mg[1], upper = mg[2], alpha = alpha,
                           power_powertost = f17(r[["powertost"]]), power_toster = f17(r[["toster"]]))
}
# edge cases: theta close to a margin, tiny / huge equivalence range, df near the PowerTOST exact-method limit (< 5000)
edge <- list(list("paired", 1, 0.49, 1, -0.5, 0.5, 0.05, c(10, 100, 2000)),
             list("one", 1, -0.29, 0.4, -0.3, 0.6, 0.05, c(4, 30, 500)),
             list("two", 2, 0.0, 0.2, -0.05, 0.05, 0.05, c(5, 50, 400, 1600)),
             list("two", 1, 0.0, 1, -3, 3, 0.05, c(2, 3, 4, 6)),
             list("paired", 1, 0.0, 10, -1, 1, 0.01, c(50, 1000, 4500)),
             list("one", 1, 0.3, 1, 0.2, 0.9, 0.1, c(8, 64, 256)))
for (e in edge) for (n in e[[8]]) {
  r <- ref_tost(e[[1]], n, e[[2]], e[[3]], e[[4]], e[[5]], e[[6]], e[[7]]); id <- id + 1
  rows[[id]] <- data.frame(id = sprintf("T%04d", id), design = paste0("equiv_", e[[1]]), n = n, ratio = e[[2]],
                           n2 = n2_of(e[[1]], n, e[[2]]), theta = e[[3]], sd = e[[4]], lower = e[[5]], upper = e[[6]],
                           alpha = e[[7]], power_powertost = f17(r[["powertost"]]), power_toster = f17(r[["toster"]]))
}
tost <- do.call(rbind, rows)
write.csv(tost, file.path(out, "reference_tost.csv"), row.names = FALSE, quote = FALSE)

# ---- grid 2: noninferiority power at given n ----
rows <- list(); id <- 0
for (layout in c("one", "paired", "two")) for (ratio in if (layout == "two") c(1, 1.5, 0.5) else 1)
for (alpha in c(0.05, 0.025)) for (direction in c("higher", "lower")) for (margin in c(0.3, 1))
for (theta in c(-0.1, 0, 0.2)) for (sigma in c(1, 2.5)) for (n in c(2, 3, 5, 10, 20, 40, 80, 200, 1000)) {
  if ((direction == "higher" && theta <= -margin) || (direction == "lower" && theta >= margin)) next
  p <- ref_noninf(layout, n, ratio, theta, sigma, margin, direction, alpha); id <- id + 1
  rows[[id]] <- data.frame(id = sprintf("N%04d", id), design = paste0("noninf_", layout), n = n, ratio = ratio,
                           n2 = n2_of(layout, n, ratio), theta = theta, sd = sigma, margin = margin, direction = direction,
                           alpha = alpha, power_powertost = f17(p))
}
noninf <- do.call(rbind, rows)
write.csv(noninf, file.path(out, "reference_noninf.csv"), row.names = FALSE, quote = FALSE)

# ---- grid 3: minimal n (first n from 2 reaching the target; the preceding n must fail it), by reference power ----
scan_min <- function(pf, target) { n <- 2; while (pf(n) < target) { n <- n + 1; if (n > 20000) return(c(NA, NA, NA)) }
  c(n, pf(n), if (n > 2) pf(n - 1) else NA) }
specs <- list(
  list("equiv_one", 1, 0, 1, -0.5, 0.5, NA, NA, 0.05, 0.8), list("equiv_one", 1, 0.1, 1, -0.5, 0.5, NA, NA, 0.05, 0.9),
  list("equiv_paired", 1, 0.05, 0.8, -0.3, 0.3, NA, NA, 0.05, 0.8), list("equiv_paired", 1, 0.2, 2, -1, 1.5, NA, NA, 0.025, 0.8),
  list("equiv_two", 1, 0, 1, -0.5, 0.5, NA, NA, 0.05, 0.8), list("equiv_two", 1.5, 0.1, 1, -0.5, 0.5, NA, NA, 0.05, 0.8),
  list("equiv_two", 0.5, 0, 2.5, -1, 1, NA, NA, 0.025, 0.9), list("equiv_two", 1, 0.25, 1, -0.3, 0.6, NA, NA, 0.05, 0.8),
  list("equiv_paired", 1, 0, 1, -3, 3, NA, NA, 0.05, 0.8), list("equiv_one", 1, 0.45, 1, -0.5, 0.5, NA, NA, 0.05, 0.8),
  list("noninf_one", 1, 0, 1, NA, NA, 0.5, "higher", 0.025, 0.8), list("noninf_one", 1, 0, 1, NA, NA, 0.5, "lower", 0.025, 0.8),
  list("noninf_paired", 1, 0.1, 1.5, NA, NA, 0.4, "higher", 0.05, 0.9), list("noninf_paired", 1, -0.1, 1.5, NA, NA, 0.4, "lower", 0.05, 0.8),
  list("noninf_two", 1, 0, 1, NA, NA, 0.5, "higher", 0.025, 0.8), list("noninf_two", 1.5, 0, 1, NA, NA, 0.5, "higher", 0.025, 0.8),
  list("noninf_two", 0.5, 0.2, 2.5, NA, NA, 1, "lower", 0.05, 0.8), list("noninf_two", 1, -0.2, 1, NA, NA, 0.3, "higher", 0.05, 0.8),
  list("noninf_one", 1, 0, 1, NA, NA, 3, "higher", 0.05, 0.8))
rows <- list()
for (i in seq_along(specs)) {
  s <- specs[[i]]; layout <- sub("^[a-z]+_", "", s[[1]])
  pf <- if (startsWith(s[[1]], "equiv")) function(n) ref_tost(layout, n, s[[2]], s[[3]], s[[4]], s[[5]], s[[6]], s[[9]])[["powertost"]]
        else function(n) ref_noninf(layout, n, s[[2]], s[[3]], s[[4]], s[[7]], s[[8]], s[[9]])
  m <- scan_min(pf, s[[10]])
  st <- NA
  if (s[[1]] %in% c("equiv_one", "equiv_paired")) st <- suppressMessages(sampleN.TOST(alpha = s[[9]], targetpower = s[[10]],
      logscale = FALSE, theta0 = s[[3]], theta1 = s[[5]], theta2 = s[[6]], CV = s[[4]] / sqrt(2), design = "paired",
      print = FALSE, details = FALSE))[["Sample size"]]
  if (s[[1]] == "equiv_two" && s[[2]] == 1) st <- suppressMessages(sampleN.TOST(alpha = s[[9]], targetpower = s[[10]],
      logscale = FALSE, theta0 = s[[3]], theta1 = s[[5]], theta2 = s[[6]], CV = s[[4]], design = "parallel",
      print = FALSE, details = FALSE))[["Sample size"]]
  rows[[i]] <- data.frame(id = sprintf("M%03d", i), design = s[[1]], ratio = s[[2]], theta = s[[3]], sd = s[[4]],
                          lower = s[[5]], upper = s[[6]], margin = s[[7]], direction = ifelse(is.na(s[[8]]), "NA", s[[8]]),
                          alpha = s[[9]], target = s[[10]], min_n = m[1], power_at_min = f17(m[2]),
                          power_previous = f17(m[3]), sampleN_TOST_total = st)
}
write.csv(do.call(rbind, rows), file.path(out, "reference_min_n.csv"), row.names = FALSE, quote = FALSE, na = "NA")

# ---- provenance ----
pk <- c("PowerTOST", "TOSTER", "mvtnorm", "cubature")
info <- c(R = R.version.string, platform = R.version$platform,
          sapply(pk, function(p) as.character(packageVersion(p, lib.loc = lib))),
          library_paths = paste(.libPaths(), collapse = ";"))
writeLines(paste(names(info), info, sep = "\t"), file.path(out, "r_session.tsv"))
cat("rows:", nrow(tost), "TOST,", nrow(noninf), "noninferiority,", length(specs), "minimal n\n")
