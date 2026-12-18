# Your analysis in R: model-refitting power simulation
# Status ILLUSTRATIVE_TEMPLATE (a stochastic simulation loop): written for YOUR declared design and planned
# analysis. With the same seed it draws the same datasets in the same order as StatExplore (one L'Ecuyer-CMRG stream
# per replicate), but it is not StatExplore's engine (no journal, batches or worker processes; simplified failure
# reasons). Copy or export it; StatExplore never runs it.
# Prospective planning from stated assumptions: no data are used. Power = P(the planned test rejects | this data-
# generating process).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0, detectseparation 0.4.0
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4", "detectseparation"))
for (pkg in c("lme4", "detectseparation")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)
library(detectseparation)

# ---- Settings ----
seed <- 160917; alpha <- 0.05; conf <- 0.95
R <- 5   # fixed number of replicates

# ---- Design ----
# The design is identical in every replicate (rows in the pinned order).
arms <- c(10, 10)   # units per arm at the assignment level: control, treatment
J <- sum(arms); unit_trt <- rep(c(0, 1), arms)
m <- rep(c(8), length.out = J)   # observations per cluster
design <- data.frame(cluster = rep(seq_len(J), m), occ = sequence(m))
design$trt <- unit_trt[design$cluster]
design$time <- 0
unit <- design$cluster
N <- nrow(design)
G <- matrix(c(0.4), 1, 1, byrow = TRUE)   # level-2 random-effect covariance

simulate_one <- function() {   # draws in the pinned order
  U <- matrix(rnorm(J * 1), J, 1) %*% chol(G)   # 3. level-2 effects
  eta <- -0.5 + 0.7 * design$trt + U[unit, 1]
  y <- rbinom(N, 1, plogis(eta))                 # 7. outcome
  ud <- runif(N); ui <- runif(N)                 # 8. attrition (always drawn)
  miss <- logical(N); gone <- FALSE
  for (r in seq_len(N)) {
    if (design$occ[r] == 1) { gone <- FALSE; next }   # the first visit is always observed
    if (!gone && ud[r] < 0) gone <- TRUE   # MCAR dropout hazard
    miss[r] <- gone || ui[r] < 0   # intermittent MCAR
  }
  y[miss] <- NA
  d <- design; d$y <- y
  d
}

# ---- Planned analysis ----

analyse <- function(d) {   # the planned analysis of one dataset -> list(status, estimate, p)
  d <- d[!is.na(d$y), , drop = FALSE]          # listwise: missing outcomes are not imputed
  d$g_cluster <- factor(as.character(d$cluster))
  f <- y ~ trt + (1 | g_cluster)
  sep <- glm(y ~ trt, family = binomial(), data = d, method = detectseparation::detect_separation)
  if (isTRUE(sep$outcome)) return(list(status = "failed:refused:separation", estimate = NA, p = NA))
  fitc <- function(ctl) lme4::glmer(f, data = d, family = binomial(), nAGQ = 1, control = ctl)
  fit <- tryCatch(fitc(lme4::glmerControl(tolPwrss = 1e-12)), error = function(e) if (grepl("PIRLS|pwrss", conditionMessage(e)))
    tryCatch(fitc(lme4::glmerControl()), error = function(e2) NULL) else NULL)   # recorded fallback
  if (is.null(fit)) return(list(status = "failed:error", estimate = NA, p = NA))
  msg <- as.character(unlist(fit@optinfo$conv$lme4$messages))
  conv <- isTRUE(fit@optinfo$conv$opt == 0) && all(grepl("singular", msg))   # a singular fit is valid
  est <- lme4::fixef(fit)[["trt"]]; se <- sqrt(diag(as.matrix(vcov(fit))))[["trt"]]
  p <- 2 * pnorm(-abs(est / se))   # Wald z
  if (!conv) return(list(status = "failed:nonconvergence", estimate = est, p = NA))
  if (!is.finite(p)) return(list(status = "failed:nonestimable", estimate = est, p = NA))
  list(status = "valid", estimate = est, p = p)
}

# ---- Monte Carlo interval ----
wilson <- function(k, n, conf, exact_at_ends = TRUE) {   # Clopper-Pearson when 0 or all replicates reject
  if (exact_at_ends && (k == 0 || k == n)) return(as.numeric(binom.test(k, n, conf.level = conf)$conf.int))
  z <- qnorm(1 - (1 - conf) / 2); ph <- k / n; den <- 1 + z^2 / n
  (ph + z^2 / (2 * n)) / den + c(-1, 1) * z / den * sqrt(ph * (1 - ph) / n + z^2 / (4 * n^2))
}

# ---- Simulation loop ----
RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed)
s <- .Random.seed
res <- data.frame(rep = seq_len(R), h1 = NA_character_, h2 = NA_character_, n_obs = NA_integer_,
                  status = NA_character_, estimate = NA_real_, p = NA_real_, reject = NA_integer_)
done <- 0
for (i in seq_len(R)) {
  s <- parallel::nextRNGStream(s); .Random.seed <- s   # stream i: independent of batching
  d <- simulate_one(); y <- d$y
  res$h1[i] <- sprintf("%.17g", sum(y, na.rm = TRUE))   # dataset identity
  res$h2[i] <- sprintf("%.17g", sum(y * seq_along(y), na.rm = TRUE)); res$n_obs[i] <- sum(!is.na(y))
  a <- tryCatch(suppressWarnings(suppressMessages(analyse(d))),
                error = function(e) list(status = "failed:error", estimate = NA, p = NA))
  res$status[i] <- a$status; res$estimate[i] <- a$estimate; res$p[i] <- a$p
  res$reject[i] <- as.integer(a$status == "valid" && a$p < alpha)   # a failure is a non-rejection
  done <- i
}
res <- res[seq_len(done), ]

# ---- Results ----
k <- sum(res$reject); n <- nrow(res); valid <- sum(res$status == "valid")
c(attempts = n, valid = valid, rejections = k, power_unconditional = k / n,
  power_conditional = if (valid > 0) k / valid else NA, mcse = sqrt(k / n * (1 - k / n) / n))
wilson(k, n, conf)   # 95 % interval of the unconditional power
table(res$status)   # failures by reason (never redrawn)
if ((n - valid) / n > 0.10) message("More than 10 % of the attempts failed: no validated recommendation.")

cat("SXOUT", jsonlite::toJSON(list(rep = res$rep, h1 = res$h1, h2 = res$h2, n_obs = res$n_obs, status = res$status,
  reject = res$reject, p = sprintf("%.17g", res$p)), auto_unbox = FALSE), "\n")
