# Your analysis in R: McDonald's omega total (one-factor ML)
# StatExplore result d83014db1b8b (2026-12-17T02:17:31); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file one500.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y1" = "numeric", "y2" = "numeric", "y3" = "numeric", "y4" = "numeric", "y5" = "numeric", "y6" = "numeric"))
stopifnot(all(c("y1", "y2", "y3", "y4", "y5", "y6") %in% names(your_data)))   # every analysis column is present
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y1", "y2", "y3", "y4", "y5", "y6"), drop = FALSE]))
stopifnot(nrow(your_data) == 500)   # the sample size of the StatExplore result
X <- as.matrix(your_data[, c("y1", "y2", "y3", "y4", "y5", "y6")])   # items in the declared order; listwise complete cases

# ---- Fit ----
R <- cor(X); S <- cov(X); sdv <- sqrt(diag(S)); n <- nrow(X)
# 10 deterministic starts (1 - SMC, then 9 seeded perturbations), best objective among converged fits
s1 <- pmin(pmax(1 / diag(solve(R)), 0.01), 0.99); starts <- list(s1)
RNGkind("Mersenne-Twister", "Inversion", "Rejection"); set.seed(1606)
for (i in 1:9) starts[[i + 1]] <- pmin(pmax(s1 * exp(rnorm(length(s1), 0, 0.3)), 0.01), 0.99)
fits <- lapply(starts, function(st) tryCatch(factanal(covmat = R, factors = 1, n.obs = n, rotation = "none",
  start = matrix(st, ncol = 1)), error = function(e) NULL))
obj <- sapply(fits, function(f) if (is.null(f) || !f$converged) Inf else f$criteria[["objective"]])
fit <- fits[[which.min(obj)]]
lambda <- fit$loadings[, 1]; if (sum(lambda) < 0) lambda <- -lambda; psi <- fit$uniquenesses
stopifnot(all(psi > 0.005 + 1e-4))   # Heywood case: StatExplore refuses omega
lam_raw <- lambda * sdv; psi_raw <- psi * sdv^2
omega_obs <- sum(lam_raw)^2 / sum(S)                              # observed total-score variance
omega_model <- sum(lam_raw)^2 / (sum(lam_raw)^2 + sum(psi_raw))   # model-implied variance
c(omega_obs = omega_obs, omega_model = omega_model)

# ---- Interval ----
omega_of <- function(Xb) { Rb <- cor(Xb); Sb <- cov(Xb); sb <- sqrt(diag(Sb))
  st <- list(pmin(pmax(1 / diag(solve(Rb)), 0.01), 0.99), psi)
  fs <- lapply(st, function(u) tryCatch(factanal(covmat = Rb, factors = 1, n.obs = nrow(Xb),
    rotation = "none", start = matrix(u, ncol = 1)), error = function(e) NULL))
  ob <- sapply(fs, function(f) if (is.null(f) || !f$converged) Inf else f$criteria[["objective"]])
  if (all(!is.finite(ob))) return(NA_real_); f <- fs[[which.min(ob)]]
  if (any(f$uniquenesses < 0.005 + 1e-4)) return(NA_real_)
  l <- f$loadings[, 1] * sb; sum(l)^2 / sum(Sb) }
# Respondent bootstrap exactly as StatExplore declares it: one L'Ecuyer-CMRG stream from the recorded seed,
# replicate b draws sample.int(n, n, replace = TRUE); BCa uses the jackknife on the same respondents.
boot_ci <- function(X, stat, B, seed, conf, type = "bca") {
  n <- nrow(X); est <- stat(X)
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed)
  reps <- vapply(seq_len(B), function(b) stat(X[sample.int(n, n, replace = TRUE), , drop = FALSE]), numeric(1))
  RNGkind("Mersenne-Twister", "Inversion", "Rejection")
  ok <- is.finite(reps); a2 <- (1 - conf) / 2
  if (sum(!ok) > 0.05 * B) return(c(NA, NA))   # more than 5 % invalid replicates: interval withheld
  v <- reps[ok]
  if (type == "percentile") return(quantile(v, c(a2, 1 - a2), type = 7, names = FALSE))
  jack <- vapply(seq_len(n), function(i) stat(X[-i, , drop = FALSE]), numeric(1))
  z0 <- qnorm(mean(v < est)); d <- mean(jack) - jack; acc <- sum(d^3) / (6 * sum(d^2)^1.5)
  z <- qnorm(c(a2, 1 - a2)); quantile(v, pnorm(z0 + (z0 + z) / (1 - acc * (z0 + z))), type = 7, names = FALSE)
}
ci_omega <- boot_ci(X, omega_of, B = 200, seed = 3, conf = 0.95, type = "percentile")
ci_omega
