# Your analysis in R: multiple imputation and pooled analysis
# Generated from the confirmed imputation plan and the fixed analysis model (not current settings).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): mice 3.20.0, lme4 2.1-0
# Install once if needed (type it yourself in RStudio): install.packages(c("mice", "lme4"))
for (pkg in c("mice", "lme4")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(mice)
library(lme4)

# ---- Data ----
data_file <- "imputations_long.csv"   # StatExplore's long export (with consent, original rows included: '.imp' = 0 original with its missing cells, 1..m completed; '.id' = original row id)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, call. = FALSE)
long <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c(".imp" = "integer", ".id" = "character", "clinic" = "numeric", "x" = "numeric", "w" = "numeric", "y" = "numeric", "b" = "character"))
long$b <- factor(long$b, levels = c("0.0", "1.0"))
stopifnot(all(c("clinic", "x", "w", "y", "b") %in% names(long)), 0 %in% long$.imp)   # the original rows (.imp = 0) are needed
your_data <- long[long$.imp == 0, c("clinic", "x", "w", "y", "b")]
rownames(your_data) <- NULL
stopifnot(nrow(your_data) == 300)

# ---- Imputation ----
your_data$clinic <- as.integer(factor(your_data$clinic))   # integer cluster codes for the 2l methods
method <- mice::make.method(your_data)   # starting point; the confirmed plan below overrides it
method["clinic"] <- ""
method["x"] <- ""
method["w"] <- "2lonly.norm"
method["y"] <- "2l.norm"
method["b"] <- "2l.bin"
pred <- matrix(0, ncol(your_data), ncol(your_data), dimnames = list(names(your_data), names(your_data)))
pred["w", c("x", "y", "b")] <- 1
pred["y", c("x", "w", "b")] <- 1
pred["b", c("x", "w", "y")] <- 1
pred["w", "clinic"] <- -2   # cluster variable of the two-level model
pred["y", "clinic"] <- -2   # cluster variable of the two-level model
pred["y", c("x")] <- 2   # random slopes
pred["b", "clinic"] <- -2   # cluster variable of the two-level model
imp <- mice::mice(your_data, m = 2, maxit = 2, method = method, predictorMatrix = pred, visitSequence = c("w", "y", "b"), seed = 20261211, printFlag = FALSE)
imp$loggedEvents   # anything mice changed or dropped must be reviewed (NULL = nothing)

# ---- Diagnostics ----
plot(imp)          # chains: means / SDs of imputed values across iterations
mice::densityplot(imp)   # imputed vs observed distributions

# ---- Analysis ----
# Rubin's rules for the fixed effects of a mixed model (complete-data df = Inf: Rubin 1987 df, large-sample)
pool_fixef <- function(fits) {
  Q <- t(sapply(fits$analyses, lme4::fixef)); U <- t(sapply(fits$analyses, function(f) diag(as.matrix(vcov(f)))))
  out <- t(sapply(seq_len(ncol(Q)), function(j) { p <- mice::pool.scalar(Q[, j], U[, j], dfcom = Inf)
    c(estimate = p$qbar, se = sqrt(p$t), df = p$df, fmi = p$fmi) }))
  rownames(out) <- colnames(Q); out
}
fit <- with(imp, lme4::lmer(y ~ x + w + (1 + x | clinic), REML = TRUE))   # the same model in each completed data set
pooled <- pool_fixef(fit)
pooled   # estimate, SE, Rubin df, FMI per fixed effect

# ---- Pool StatExplore's own imputations ----
# The m completed data sets made by StatExplore (same rows, same plan, the app's own draws):
imp_app <- mice::as.mids(long, .imp = ".imp", .id = ".id")
fit_app <- with(imp_app, lme4::lmer(y ~ x + w + (1 + x | clinic), REML = TRUE))
pooled_app <- pool_fixef(fit_app)
pooled_app   # equals the app's pooled fixed effects, SEs and df
