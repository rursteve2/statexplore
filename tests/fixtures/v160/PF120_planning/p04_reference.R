# PF120 P04 native reference (v1.6.0, workstream H): closed forms written from the cited papers, independently of
# StatExplore code. Usage: Rscript p04_reference.R designs.json expected_p04.json
args <- commandArgs(trailingOnly = TRUE)
D <- jsonlite::fromJSON(args[1], simplifyVector = FALSE); cf <- D$conf; z <- qnorm(1 - (1 - cf) / 2)
df2 <- function(type, n, k) if (type == "ICC1") n * (k - 1) else (n - 1) * (k - 1)
bonett_icc <- function(r, k, w) ceiling(8 * z^2 * (1 - r)^2 * (1 + (k - 1) * r)^2 / (k * (k - 1) * w^2) + 1)
ew_icc <- function(r, n, k, type) {
  d1 <- n - 1; d2 <- df2(type, n, k); c0 <- 1 + k * r / (1 - r); a <- 1 - cf
  qa <- qf(1 - a / 2, d1, d2); qb <- qf(1 - a / 2, d2, d1)
  g <- function(x) { F <- c0 * x; FL <- F / qa; FU <- F * qb; ((FU - 1) / (FU + k - 1) - (FL - 1) / (FL + k - 1)) * df(x, d1, d2) }
  integrate(g, 0, Inf, rel.tol = 1e-12, subdivisions = 2000L)$value
}
out <- list()
out$icc_width <- lapply(D$icc_width, function(c) {
  nb <- bonett_icc(c$rho, c$k, c$w); n <- 3
  while (ew_icc(c$rho, n, c$k, c$type) > c$w) n <- n + 1
  list(bonett_n = nb, exact_n = n, width_at_exact_n = ew_icc(c$rho, n, c$k, c$type)) })
out$icc_width_at_n <- lapply(D$icc_width_at_n, function(c) list(expected_width = ew_icc(c$rho, c$n, c$k, c$type)))
pw <- function(c, n) { d1 <- n - 1; d2 <- df2(c$type, n, c$k); t0 <- c$rho0 / (1 - c$rho0); t1 <- c$rho1 / (1 - c$rho1)
  pf((1 + c$k * t0) / (1 + c$k * t1) * qf(1 - c$alpha, d1, d2), d1, d2, lower.tail = FALSE) }
out$icc_power <- lapply(D$icc_power, function(c) { n <- 3; while (pw(c, n) < c$target) n <- n + 1
  list(power_at_n = pw(c, c$n), n_for_target = n) })
out$alpha <- lapply(D$alpha, function(c) {
  nb <- ceiling(8 * c$k / (c$k - 1) * (1 - c$alpha)^2 * z^2 / c$w^2 + 2)
  ew <- function(n) { d1 <- n - 1; d2 <- (n - 1) * (c$k - 1); a <- 1 - cf; (1 - c$alpha) * (n - 1) / (n - 3) * (qf(1 - a / 2, d1, d2) - qf(a / 2, d1, d2)) }
  n <- 4; while (ew(n) > c$w) n <- n + 1
  list(bonett_n = nb, feldt_width_at_n = ew(c$n), exact_n = n) })
zp <- qnorm(0.975)
ew_loa <- function(n, s) { a <- 1 - cf; c4 <- sqrt(2 / (n - 1)) * exp(lgamma(n / 2) - lgamma((n - 1) / 2))
  s * c4 * (qt(1 - a / 2, n - 1, zp * sqrt(n)) - qt(a / 2, n - 1, zp * sqrt(n))) / sqrt(n) }
out$loa <- lapply(D$loa, function(c) list(expected_width = ew_loa(c$n, c$sigma)))
out$loa_n <- lapply(D$loa_n, function(c) { n <- 3; while (ew_loa(n, c$sigma) > c$w) n <- n + 1; list(n = n) })
# kappa: exact expectation by full enumeration of the 2 x 2 multinomial (FCE 1969 non-null variance, Wald width)
out$kappa <- lapply(D$kappa, function(c) {
  pi <- c$prevalence; k <- c$kappa; q <- pi * (1 - pi); n <- c$n
  pr <- c(pi^2 + k * q, q * (1 - k), q * (1 - k), (1 - pi)^2 + k * q)
  g <- expand.grid(a = 0:n, b = 0:n, c = 0:n); g <- g[g$a + g$b + g$c <= n, ]; g$d <- n - g$a - g$b - g$c
  lp <- lfactorial(n) - lfactorial(g$a) - lfactorial(g$b) - lfactorial(g$c) - lfactorial(g$d) +
    g$a * log(pr[1]) + g$b * log(pr[2]) + g$c * log(pr[3]) + g$d * log(pr[4])
  P <- exp(lp)
  tab_w <- function(a, b, cc, d) { t <- matrix(c(a, cc, b, d), 2, 2) / n  # rows = rater A (1, 0), cols = rater B (1, 0)
    r <- rowSums(t); cm <- colSums(t); po <- sum(diag(t)); pe <- sum(r * cm)
    if (1 - pe <= 1e-12) return(NA_real_)
    kk <- (po - pe) / (1 - pe); W <- diag(2); ws <- outer(as.vector(W %*% cm), as.vector(crossprod(W, r)), "+")
    v <- (sum(t * (W - ws * (1 - kk))^2) - (kk - pe * (1 - kk))^2) / (n * (1 - pe)^2)
    2 * z * sqrt(max(v, 0)) }
  w <- mapply(tab_w, g$a, g$b, g$c, g$d)
  ok <- !is.na(w)
  list(p_undefined = sum(P[!ok]), expected_width_defined = sum(P[ok] * w[ok]) / sum(P[ok])) })
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), pretty = TRUE), args[2])
cat("p04 reference written\n")
