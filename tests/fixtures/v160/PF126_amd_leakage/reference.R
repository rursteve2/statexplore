# PF126 native R adverse controls (v1.6.0 workstream V / J, V03), independent of the application code.
# mice with ignore = held-out rows: are the TRAINING rows' imputations unchanged when the held-out rows' covariates /
# outcomes are perturbed? Expected (V15-PF12): pmm / norm isolated; polyreg (categorical) leaks.
# Run: Rscript reference.R <fixture folder> -> reference_r.json
args <- commandArgs(trailingOnly = TRUE)
here <- if (length(args)) args[1] else "."
suppressPackageStartupMessages({ library(mice); library(jsonlite) })
rd <- function(f) { d <- read.csv(file.path(here, f)); d$grp <- factor(d$grp, levels = 1:3); d }
held <- scan(file.path(here, "perturb_subjects.txt"), quiet = TRUE)
run <- function(d, target, method) {
  x <- d[, c("time", "q1", "q2", "q3", "q4", "x1", "x2", "grp", "y")]
  ign <- d$subj %in% held
  x$y[ign] <- NA                                   # held-out outcomes masked (as the application does)
  meth <- setNames(rep("", ncol(x)), names(x)); meth[target] <- method; meth["y"] <- "pmm"
  if (target != "x1") meth["x1"] <- "pmm"
  set.seed(126); imp <- mice(x, m = 1, maxit = 5, method = meth, ignore = ign, printFlag = FALSE)
  r <- as.integer(rownames(imp$imp[[target]])); v <- imp$imp[[target]][[1]]
  tr <- !(d$subj[r] %in% held)
  if (is.factor(v)) v <- as.integer(v)
  list(train_rows = r[tr], train_values = v[tr])
}
out <- list()
for (cfg in list(c("x1", "pmm"), c("x1", "norm"), c("grp", "polyreg"))) {
  b <- run(rd("base.csv"), cfg[1], cfg[2]); px <- run(rd("perturbed_x.csv"), cfg[1], cfg[2])
  py <- run(rd("perturbed_y.csv"), cfg[1], cfg[2])
  out[[paste(cfg, collapse = "_")]] <- list(
    identical_under_x_perturbation = identical(b$train_values, px$train_values),
    identical_under_y_perturbation = identical(b$train_values, py$train_values),
    n_train_imputed = length(b$train_rows))
}
out$versions <- list(R = R.version.string, mice = as.character(packageVersion("mice")))
writeLines(toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE), file.path(here, "reference_r.json"))
