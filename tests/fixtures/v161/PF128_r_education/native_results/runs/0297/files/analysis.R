# Your analysis in R: multiple imputation and pooled analysis
# Generated from the confirmed imputation plan and the fixed analysis model (not current settings).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): mice 3.20.0
# Install once if needed (type it yourself in RStudio): install.packages(c("mice"))
for (pkg in c("mice")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(mice)

# ---- Data ----
data_file <- "imputations_long.csv"   # StatExplore's long export (with consent, original rows included: '.imp' = 0 original with its missing cells, 1..m completed; '.id' = original row id)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, call. = FALSE)
long <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c(".imp" = "integer", ".id" = "character", "x" = "numeric", "g" = "character", "y" = "numeric", "y2" = "numeric", "ev" = "character", "cnt" = "numeric", "expo" = "numeric"))
long$g <- factor(long$g, levels = c("a", "b"))
long$ev <- factor(long$ev, levels = c("no", "yes"))
stopifnot(all(c("x", "g", "y", "y2", "ev", "cnt", "expo") %in% names(long)), 0 %in% long$.imp)   # the original rows (.imp = 0) are needed
your_data <- long[long$.imp == 0, c("x", "g", "y", "y2", "ev", "cnt", "expo")]
rownames(your_data) <- NULL
stopifnot(nrow(your_data) == 80)

# ---- Imputation ----
method <- mice::make.method(your_data)   # starting point; the confirmed plan below overrides it
method["x"] <- "pmm"
method["g"] <- ""
method["y"] <- "pmm"
method["y2"] <- "pmm"
method["ev"] <- "logreg"
method["cnt"] <- "pmm"
method["expo"] <- ""
pred <- matrix(0, ncol(your_data), ncol(your_data), dimnames = list(names(your_data), names(your_data)))
pred["x", c("g", "y", "y2", "ev", "cnt", "expo")] <- 1
pred["y", c("x", "g", "y2", "ev", "cnt", "expo")] <- 1
pred["y2", c("x", "g", "y", "ev", "cnt", "expo")] <- 1
pred["ev", c("x", "g", "y", "y2", "cnt", "expo")] <- 1
pred["cnt", c("x", "g", "y", "y2", "ev", "expo")] <- 1
imp <- mice::mice(your_data, m = 3, maxit = 2, method = method, predictorMatrix = pred, visitSequence = c("x", "y", "y2", "ev", "cnt"), donors = 5L, seed = 16007, printFlag = FALSE)
imp$loggedEvents   # anything mice changed or dropped must be reviewed (NULL = nothing)

# ---- Diagnostics ----
plot(imp)          # chains: means / SDs of imputed values across iterations
mice::densityplot(imp)   # imputed vs observed distributions

# ---- Analysis ----
fit <- with(imp, lm(y ~ x + g))   # the same model in each completed data set
pooled <- mice::pool(fit)
summary(pooled, conf.int = TRUE, conf.level = 0.95)   # Rubin's rules (Barnard-Rubin df)
pooled$pooled[, c("term", "m", "riv", "lambda", "fmi")]   # between-imputation share, FMI

# ---- Pool StatExplore's own imputations ----
# The m completed data sets made by StatExplore (same rows, same plan, the app's own draws):
imp_app <- mice::as.mids(long, .imp = ".imp", .id = ".id")
fit_app <- with(imp_app, lm(y ~ x + g))
pooled_app <- mice::pool(fit_app)
summary(pooled_app, conf.int = TRUE, conf.level = 0.95)   # equals the app's pooled estimates, SEs and df

# ---- Custom contrasts and joint tests (StatExplore's imputations) ----
coef_of <- function(f) if (inherits(f, "merMod")) lme4::fixef(f) else stats::coef(f)   # fixed effects
# Pooled linear contrast L'beta from the SAME per-imputation estimates and covariances (Rubin's rules)
pool_contrast <- function(fits, L, null = 0, alternative = "two.sided", dfcom, conf = 0.95) {
  q <- sapply(fits$analyses, function(f) sum(L * coef_of(f)[names(L)]))
  u <- sapply(fits$analyses, function(f) drop(t(L) %*% as.matrix(vcov(f))[names(L), names(L)] %*% L))
  p <- mice::pool.scalar(q, u, dfcom = dfcom)          # qbar, t = ubar + (1 + 1/m) b, Barnard-Rubin df, fmi
  se <- sqrt(p$t); stat <- (p$qbar - null) / se
  pval <- switch(alternative, two.sided = 2 * pt(-abs(stat), p$df), greater = pt(stat, p$df, lower.tail = FALSE),
                 less = pt(stat, p$df))
  crit <- qt(if (alternative == "two.sided") 1 - (1 - conf) / 2 else conf, p$df)
  c(estimate = p$qbar, se = se, df = p$df, fmi = p$fmi, t = stat, p = pval,
    lower = if (alternative == "less") -Inf else p$qbar - crit * se,
    upper = if (alternative == "greater") Inf else p$qbar + crit * se)
}
# Pooled Wald test of R beta = r0 (D1: Li, Raghunathan & Rubin 1991; Reiter 2007 df when dfcom is finite)
pool_D1 <- function(fits, R, r0 = rep(0, nrow(R)), dfcom) {
  m <- length(fits$analyses); k <- nrow(R)
  Q <- t(sapply(fits$analyses, function(f) R %*% coef_of(f)[colnames(R)])); if (k == 1) Q <- t(Q)
  U <- Reduce(`+`, lapply(fits$analyses, function(f) R %*% as.matrix(vcov(f))[colnames(R), colnames(R)] %*% t(R))) / m
  B <- cov(Q); r <- (1 + 1 / m) * sum(diag(B %*% solve(U))) / k; d <- colMeans(Q) - r0
  F <- drop(t(d) %*% solve(U) %*% d) / (k * (1 + r)); tt <- k * (m - 1)
  df2 <- if (is.finite(dfcom)) { a <- r * tt / (tt - 2); v <- (dfcom + 1) / (dfcom + 3) * dfcom
    c1 <- v - 2 * (1 + a); c2 <- v - 4 * (1 + a)
    stopifnot(c2 > 0)   # outside the Reiter (2007) derivation domain: no reference distribution
    4 + 1 / (1 / c2 + (a^2 * c1 / ((1 + a)^2 * c2) + 8 * a^2 * c1 / ((1 + a) * c2^2) + 4 * a^2 / ((1 + a) * c2) +
             4 * a^2 / (c2 * c1) + 16 * a^2 * c1 / c2^3 + 8 * a^2 / c2^2) / (tt - 4))
  } else if (tt > 4) 4 + (tt - 4) * (1 + (1 - 2 / tt) / r)^2 else tt * (1 + 1 / k) * (1 + 1 / r)^2 / 2
  c(F = F, df1 = k, df2 = df2, p = pf(F, k, df2, lower.tail = FALSE))
}
# Pooled chi-square test (D2: Li, Meng, Raghunathan & Rubin 1991) of per-imputation Wald statistics
pool_D2 <- function(fits, R, r0 = rep(0, nrow(R))) {
  m <- length(fits$analyses); k <- nrow(R)
  d <- sapply(fits$analyses, function(f) { e <- R %*% coef_of(f)[colnames(R)] - r0
    drop(t(e) %*% solve(R %*% as.matrix(vcov(f))[colnames(R), colnames(R)] %*% t(R)) %*% e) })
  r <- (1 + 1 / m) * var(sqrt(d)); D <- max(0, (mean(d) / k - (m + 1) / (m - 1) * r) / (1 + r))
  df2 <- k^(-3 / m) * (m - 1) * (1 + 1 / r)^2
  c(F = D, df1 = k, df2 = df2, p = pf(D, k, df2, lower.tail = FALSE))
}
make_rows <- function(rows) { nm <- unique(unlist(lapply(rows, names)))
  t(sapply(rows, function(r) { v <- setNames(numeric(length(nm)), nm); v[names(r)] <- r; v })) }
dfcom <- df.residual(fit_app$analyses[[1]])   # complete-data df of the route
contrasts <- list(
  # group b - a
  "C1" = pool_contrast(fit_app, c("gb" = 1), null = 0.2, alternative = "greater", dfcom = dfcom, conf = 0.95),
  # x slope
  "C2" = pool_contrast(fit_app, c("x" = 1), null = 0.2, alternative = "greater", dfcom = dfcom, conf = 0.95)
)
contrast_table <- t(sapply(contrasts, function(x) x))   # one row per contrast
contrast_table <- cbind(contrast_table, p_adjusted = p.adjust(contrast_table[, 'p'], method = "bonferroni"))   # multiplicity over the contrast family
contrast_table
with(as.list(contrasts[["C2"]]), c(p_lower = pt((estimate - -0.1) / se, df, lower.tail = FALSE), p_upper = pt((estimate - 1.5) / se, df), alpha = 0.05))   # TOST: equivalent when both p < alpha
R <- make_rows(list(c("x" = 1), c("gb" = 1)))   # J1
pool_D1(fit_app, R, c(0, 0), dfcom = dfcom)
