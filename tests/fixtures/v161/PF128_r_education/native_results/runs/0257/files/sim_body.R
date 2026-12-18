# Your analysis in R: model-refitting power simulation
# Status ILLUSTRATIVE_TEMPLATE (a stochastic simulation loop): written for YOUR declared design and planned
# analysis. With the same seed it draws the same datasets in the same order as StatExplore (one L'Ecuyer-CMRG stream
# per replicate), but it is not StatExplore's engine (no journal, batches or worker processes; simplified failure
# reasons). Copy or export it; StatExplore never runs it.
# Prospective planning from stated assumptions: no data are used. Power = P(the planned test rejects | this data-
# generating process).
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Settings ----
seed <- 160917; alpha <- 0.05; conf <- 0.95
R <- 5   # fixed number of replicates

# ---- Design ----
# The design is identical in every replicate (rows in the pinned order).
arms <- c(5, 5)   # units per arm at the assignment level: control, treatment
J <- sum(arms); unit_trt <- rep(c(0, 1), arms)
times <- c(0, 1, 2)   # visit schedule
m <- rep(length(times), J)
design <- data.frame(cluster = rep(seq_len(J), m), occ = sequence(m))
design$trt <- unit_trt[design$cluster]
design$time <- times[design$occ]
unit <- design$cluster
N <- nrow(design)
G <- matrix(c(0.5, 0.05, 0.05, 0.1), 2, 2, byrow = TRUE)   # level-2 random-effect covariance

simulate_one <- function() {   # draws in the pinned order
  U <- matrix(rnorm(J * 2), J, 2) %*% chol(G)   # 3. level-2 effects
  eta <- 0 + 0.4 * design$trt * design$time + U[unit, 1] + U[unit, 2] * design$time
  z <- rnorm(N); e <- 1 * z         # 7. outcome
  y <- eta + e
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
  # CONTROL, not a refitted analysis: GLS z test with the TRUE covariance (variances known)
  X <- model.matrix(~ trt + time + trt:time, d); u <- d$cluster
  Z <- cbind(1, d$time)
  V <- (Z %*% G %*% t(Z)) * outer(u, u, "==") + diag(1^2, nrow(d))
  Vi <- solve(V); C <- solve(t(X) %*% Vi %*% X); b <- C %*% t(X) %*% Vi %*% d$y
  k <- match("trt:time", colnames(X))
  list(status = "valid", estimate = b[k], p = 2 * pnorm(-abs(b[k] / sqrt(C[k, k]))))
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
