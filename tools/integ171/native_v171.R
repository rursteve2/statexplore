# v1.7.1: native R behind the corrections, plain lavaan on CSV files (no StatExplore code, no StatExplore script).
#   Rscript --vanilla tools/integ171/native_v171.R <continuous.csv> <folder with num_fiml.csv and num_ordinal.csv, or -> <out.json>
# (R_LIBS must contain the pinned lavaan 0.7-4). tools/integ171/check_native_v171.py judges the output.
# Part 1, the AUD170 cases: what the engine itself does with each input, i.e. whether a refusal, a warning or an acceptance of the
# application is justified. Part 2: the engine's values for the inputs of the independent references of v1.7.1.
a <- commandArgs(trailingOnly = TRUE)
stopifnot(length(a) == 3)
suppressPackageStartupMessages(library(lavaan))
model <- "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
items <- c("a1", "a2", "a3", "b1", "b2", "b3")
fit <- function(d, ...) {
  warn <- character()
  f <- tryCatch(withCallingHandlers(lavaan::cfa(model, data = d, group = "group", meanstructure = TRUE, ...),
                                    warning = function(w) { warn <<- c(warn, conditionMessage(w)); invokeRestart("muffleWarning") }),
                error = function(e) conditionMessage(e))
  if (is.character(f)) return(list(usable = FALSE, error = substr(f, 1, 300), warnings = I(substr(warn, 1, 300))))
  ok <- lavaan::lavInspect(f, "converged")
  info <- tryCatch(lavaan::lavInspect(f, "information"), error = function(e) NULL)
  ev <- if (is.null(info) || !all(is.finite(info))) NA_real_ else {
    s <- sqrt(abs(diag(info))); s[s == 0] <- 1                       # scale free: the units of an item do not matter
    e <- eigen(info / outer(s, s), symmetric = TRUE, only.values = TRUE)$values; min(e) / max(e) }
  m <- tryCatch(unclass(lavaan::fitMeasures(f)), error = function(e) NULL)
  keep <- intersect(c("npar", "chisq", "df", "logl", "cfi", "tli", "rmsea", "srmr", "chisq.scaled", "chisq.scaling.factor", "cfi.scaled",
                      "tli.scaled", "rmsea.scaled"), names(m))
  list(usable = isTRUE(ok) && !is.na(ev) && ev > 1e-10, converged = ok, information_ratio = ev, n = sum(lavaan::lavInspect(f, "nobs")),
       measures = as.list(stats::setNames(as.numeric(m[keep]), keep)), warnings = I(substr(warn, 1, 300)))
}
raw <- utils::read.csv(a[1])
fiml <- function(d) fit(d, estimator = "ML", missing = "fiml", information = "observed", optim.method = "BFGS", control = list(reltol = 1e-14))
change <- function(f) { d <- raw; f(d) }
south <- raw$group == "B"
out <- list(aud170 = list(
  unchanged = fiml(raw),
  absent_in_B = fiml(change(function(d) { d$a1[south] <- NA; d })),
  absent_in_A = fiml(change(function(d) { d$a1[!south] <- NA; d })),
  every_row_incomplete = fiml(change(function(d) { for (i in 0:5) d[(seq_len(nrow(d)) - 1) %% 6 == i, items[i + 1]] <- NA; d })),
  times_10 = fiml(change(function(d) { d$a1 <- d$a1 * 10; d })),
  times_1e200 = fiml(change(function(d) { d$a1 <- d$a1 * 1e200; d })),
  times_1e_200 = fiml(change(function(d) { d$a1 <- d$a1 * 1e-200; d })),
  genuine_dependency = fiml(change(function(d) { d$a3 <- d$a1 + d$a2; d }))))
if (a[2] != "-") {
  f <- utils::read.csv(file.path(a[2], "num_fiml.csv")); o <- utils::read.csv(file.path(a[2], "num_ordinal.csv"))
  out$num <- list(
    num_fiml_mlr = fit(f, estimator = "MLR", missing = "fiml", optim.method = "BFGS", control = list(reltol = 1e-14)),
    num_ordinal_delta = fit(o, estimator = "WLSMV", ordered = items, parameterization = "delta"),
    num_ordinal_theta = fit(o, estimator = "WLSMV", ordered = items, parameterization = "theta"))
}
out$versions <- list(R = R.version.string, lavaan = as.character(utils::packageVersion("lavaan")), library = "R_LIBS")
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), pretty = TRUE, na = "null", null = "null"), a[3])
