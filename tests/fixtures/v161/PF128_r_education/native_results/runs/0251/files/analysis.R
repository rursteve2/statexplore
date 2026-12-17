# Your analysis in R: mixed model by adaptive Gauss-Hermite quadrature (GLMMadaptive)
# StatExplore result 6f54bd727fe7 (2026-12-17T02:16:27); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): GLMMadaptive 0.9-9
# Install once if needed (type it yourself in RStudio): install.packages(c("GLMMadaptive"))
for (pkg in c("GLMMadaptive")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(GLMMadaptive)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file gamma_ri.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "numeric", "x" = "numeric", "g" = "character"))
stopifnot(all(c("y", "x", "g") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$g <- factor(your_data$g, levels = c("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "x", "g"), drop = FALSE]))
stopifnot(nrow(your_data) == 320)   # the sample size of the StatExplore result
your_data$g_grp <- factor(as.character(your_data$g))   # grouping factor g

# ---- Fit ----
# Gamma (log link) exactly as StatExplore fits it: GLMMadaptive's Gamma.fam() renamed so that it is started
# from the Gamma-log glm with mustart = mean(y) (the package's own start uses the inverse link)
gfam <- GLMMadaptive::Gamma.fam(); gfam$family <- "Gamma-log (StatExplore start)"
gstart <- Gamma(link = "log"); gstart$initialize <- expression({ n <- rep.int(1, nobs); mustart <- rep(mean(y), nobs) })
fit <- GLMMadaptive::mixed_model(fixed = y ~ x,
  random = ~ 1 | g_grp, data = your_data,
  family = gfam, nAGQ = 15L, initial_values = list(betas = gstart), n_phis = 1L,
  control = list(iter_qN_outer = 200L, iter_qN = 50L, tol1 = 1e-12, tol2 = 1e-12, tol3 = 1e-14,
    numeric_deriv = "cd", update_GH_every = 1L))

# ---- Results ----
est <- GLMMadaptive::fixef(fit); se <- sqrt(diag(as.matrix(vcov(fit, parm = "fixed-effects"))))
z <- est / se; crit <- qnorm(1 - (1 - 0.95) / 2)
tab <- cbind(estimate = est, se = se, z = z, p = 2 * pnorm(-abs(z)), lower = est - crit * se, upper = est + crit * se)
tab   # Wald z on the link scale, conditional on the random effects
exp(tab[, c("estimate", "lower", "upper")])   # rate ratios (conditional)
fit$D   # random-effect covariance matrix
logLik(fit)
