# v1.7.0 integration: native-R reference values of the worked example ex.SEM01 (synthetic nursing attitudes).
# Plain lavaan on the pinned CSV (no StatExplore code): the CFA of teaching_library/examples_sem.py
# with the PLAN.md predeclared ML options and the DEV-170-01 optimizer pin, items analysed with their codes as
# continuous scores (the example's explicit treat_continuous). Run from the repository root:
#   Rscript --vanilla tools/integ170/sem_example_reference.R
# (R_LIBS must contain the pinned lavaan 0.7-4). Writes tests/fixtures/v170/integ/examples_expected_v170.json.
d <- utils::read.csv("tests/fixtures/v170/res/ds.sem_nursing_attitudes.csv", check.names = FALSE)
items <- c(paste0("opt", 1:4), paste0("cmf", 1:4), paste0("col", 1:4))
for (v in items) d[[v]] <- as.numeric(d[[v]])
cfa <- "Optimism =~ opt1 + opt2 + opt3 + opt4\nComfort =~ cmf1 + cmf2 + cmf3 + cmf4\nCollaboration =~ col1 + col2 + col3 + col4\n"
fit1 <- function(model) lavaan::sem(model, data = d[, items], estimator = "ML", missing = "listwise",
  likelihood = "normal", information = "observed", h1.information = "structured", observed.information = "hessian",
  meanstructure = TRUE, optim.method = "BFGS", control = list(reltol = 1e-14), std.lv = FALSE)
m <- c("npar", "chisq", "df", "cfi", "tli", "rmsea", "srmr", "logl")
out <- list()
f <- fit1(cfa)          # the SEM of the example is equivalent (one saturated structural equation): same fit
stopifnot(lavaan::lavInspect(f, "converged"))
out[["ex.SEM01"]] <- as.list(stats::setNames(as.numeric(lavaan::fitMeasures(f)[m]), m))
out[["_versions"]] <- list(R = R.version.string, lavaan = as.character(utils::packageVersion("lavaan")))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), pretty = TRUE),
           "tests/fixtures/v170/integ/examples_expected_v170.json")
