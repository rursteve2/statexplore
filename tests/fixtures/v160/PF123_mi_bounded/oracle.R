.libPaths(c("E:/sx_v16_mi/r/library", "E:/sx_v16_mi/r/library_v160"))
# PF123 bounded-coefficient oracle (independent of StatExplore): psych::alpha raw_alpha per completed dataset and the
# van Zyl, Neudecker & Nel (2000) variance written out; stats::aov mean squares for ICC(1) / variance components;
# transformed-scale Rubin pooling with df = Inf. Writes expected.csv.
args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grep("^--file=", args)])))
l1 <- utils::read.csv(file.path(here, "items_completions.csv"))
m <- 5; out <- list()
rubin <- function(q, u) { qb <- mean(q); ub <- mean(u); b <- var(q); t <- ub + (1 + 1 / m) * b
  df <- (m - 1) / ((1 + 1 / m) * b / t)^2; c(qbar = qb, ubar = ub, b = b, t = t, df = df,
  lo = qb - qt(0.975, df) * sqrt(t), hi = qb + qt(0.975, df) * sqrt(t)) }
Q <- U <- A <- numeric(m)
for (i in 1:m) {
  X <- as.matrix(l1[l1$.imp == i, paste0("i", 1:5)]); n <- nrow(X); k <- 5; S <- cov(X); j <- rep(1, k)
  a <- suppressWarnings(psych::alpha(X, warnings = FALSE))$total$raw_alpha
  tot <- drop(t(j) %*% S %*% j); tr <- sum(diag(S)); S2 <- S %*% S
  va <- 2 * k^2 / ((k - 1)^2 * tot^3) * (tot * (sum(diag(S2)) + tr^2) - 2 * tr * drop(t(j) %*% S2 %*% j)) / n
  A[i] <- a; Q[i] <- log(1 - a); U[i] <- va / (1 - a)^2
  out[[paste0("alpha.imp", i)]] <- a; out[[paste0("alpha.var", i)]] <- va
}
r <- rubin(Q, U); for (nm in names(r)) out[[paste0("alpha.", nm)]] <- r[[nm]]
out[["alpha.est"]] <- 1 - exp(r[["qbar"]]); out[["alpha.ci_low"]] <- 1 - exp(r[["hi"]]); out[["alpha.ci_high"]] <- 1 - exp(r[["lo"]])
for (set in c("cluster", "cluster2")) {
l2 <- utils::read.csv(file.path(here, paste0(set, "_completions.csv")))
Qz <- Uz <- Qb <- Ub <- Qw <- Uw <- numeric(m)
for (i in 1:m) {
  d <- l2[l2$.imp == i, ]; d$g <- factor(d$g); J <- nlevels(d$g); kk <- nrow(d) / J; N <- nrow(d)
  tab <- summary(stats::aov(y ~ g, data = d))[[1]]; msb <- tab[1, "Mean Sq"]; msw <- tab[2, "Mean Sq"]
  icc <- (msb - msw) / (msb + (kk - 1) * msw); out[[paste0(set, ".icc.imp", i)]] <- icc
  out[[paste0(set, ".sb.imp", i)]] <- (msb - msw) / kk
  Qz[i] <- 0.5 * log((1 + (kk - 1) * icc) / (1 - icc)); Uz[i] <- kk / (2 * (kk - 1) * (J - 2))
  sb <- (msb - msw) / kk; Qb[i] <- log(sb); Ub[i] <- (2 * msb^2 / (J - 1) + 2 * msw^2 / (N - J)) / (kk^2 * sb^2)
  Qw[i] <- log(msw); Uw[i] <- 2 / (N - J)
}
for (nm in c("z", "b", "w")) { r <- switch(nm, z = rubin(Qz, Uz), b = rubin(Qb, Ub), w = rubin(Qw, Uw))
  for (x in names(r)) out[[paste0(set, ".", nm, ".", x)]] <- r[[x]] }
zinv <- function(z, k) (exp(2 * z) - 1) / (exp(2 * z) + k - 1)
out[[paste0(set, ".icc.est")]] <- zinv(out[[paste0(set, ".z.qbar")]], 4)
out[[paste0(set, ".icc.ci_low")]] <- zinv(out[[paste0(set, ".z.lo")]], 4)
out[[paste0(set, ".icc.ci_high")]] <- zinv(out[[paste0(set, ".z.hi")]], 4)
}
out <- out[!vapply(out, function(x) is.nan(x) || is.na(x), TRUE)]   # NaN = log of a boundary component (refusal control)
vals <- vapply(out, function(x) formatC(x, digits = 17, format = "g"), "")
utils::write.csv(data.frame(key = names(out), expected = vals), file.path(here, "expected.csv"), row.names = FALSE)
cat(length(out), "values\n")
