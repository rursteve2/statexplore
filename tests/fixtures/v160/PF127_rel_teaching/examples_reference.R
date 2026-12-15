# PF127 (v1.6.0, workstream B): INDEPENDENT native-R references for the reliability worked examples
# ex.R01-ex.R08. Written from the formulas (not from StatExplore's generated scripts); psych / mvtnorm are used only
# where the route's estimand is defined by them (polychoric / tetrachoric correlations, Schmid-Leiman omega replay).
# Reads the byte-pinned CSVs in data/ and prints JSON (examples_expected.json in this folder); the same keys are
# appended to the PACKAGE file teaching_library/data/examples_expected.json (existing keys unchanged).
# Run (R 4.6.2): Rscript -e 'setwd("<this folder>"); .libPaths("<repo>/r/library"); source("examples_reference.R")'
rd <- function(id) read.csv(file.path("data", paste0(id, ".csv")))
alpha <- function(X) { k <- ncol(X); k / (k - 1) * (1 - sum(apply(X, 2, var)) / var(rowSums(X))) }
E <- list()
wb <- as.matrix(rd("ds.wellbeing6")[, paste0("wb", 1:6)]); n <- nrow(wb); k <- ncol(wb)
# R01 raw / standardized alpha, item-rest r and alpha if deleted (item 1), Feldt (1965) 95% interval
a <- alpha(wb); R <- cor(wb); rb <- mean(R[upper.tri(R)])
E$ex.R01 <- list(alpha = a, std_alpha = k * rb / (1 + (k - 1) * rb),
                 item_rest_1 = cor(wb[, 1], rowSums(wb) - wb[, 1]), alpha_drop_1 = alpha(wb[, -1]),
                 feldt_low = 1 - (1 - a) * qf(0.975, n - 1, (n - 1) * (k - 1)),
                 feldt_high = 1 - (1 - a) * qf(0.025, n - 1, (n - 1) * (k - 1)))
# R02 omega total: one-factor ML by direct minimisation of F = log|Sigma| + tr(R Sigma^-1) over (lambda, psi) with
# optim (L-BFGS-B, psi >= 0.005), then omega with the observed 1'S1 and the model-implied denominator
F <- function(th) { l <- th[1:k]; p <- th[k + 1:k]; S <- tcrossprod(l) + diag(p)
  as.numeric(determinant(S)$modulus) + sum(diag(R %*% solve(S))) }
best <- NULL
for (s in 0:4) { set.seed(100 + s); st <- c(rep(0.6, k) + if (s) rnorm(k, 0, 0.1) else 0, rep(0.5, k))
  o <- optim(st, F, method = "L-BFGS-B", lower = c(rep(-1, k), rep(0.005, k)), upper = c(rep(1.5, k), rep(1, k)),
             control = list(factr = 1, pgtol = 0, maxit = 10000))
  if (is.null(best) || o$value < best$value) best <- o }
l <- best$par[1:k]; if (sum(l) < 0) l <- -l; p <- best$par[k + 1:k]; s <- apply(wb, 2, sd); S <- cov(wb)
E$ex.R02 <- list(omega_obs = sum(l * s)^2 / sum(S), omega_model = sum(l * s)^2 / (sum(l * s)^2 + sum(p * s^2)))
# R03 Schmid-Leiman omega_h (replay of psych::omega with the declared options) and ECV from its loadings
sy <- rd("ds.symptoms12")[, -1]; Rs <- cor(sy)
om <- psych::omega(Rs, nfactors = 3, fm = "ml", n.obs = nrow(sy), rotate = "oblimin", flip = FALSE, plot = FALSE,
                   option = "equal")
g <- om$schmid$sl[, "g"]; gr <- om$schmid$sl[, 2:4]
E$ex.R03 <- list(omega_h = sum(g)^2 / sum(Rs), ecv = sum(g^2) / (sum(g^2) + sum(gr^2)))
# R05 odd / even split: r of the half sums, Spearman-Brown and Flanagan-Rulon
h1 <- rowSums(wb[, c(1, 3, 5)]); h2 <- rowSums(wb[, c(2, 4, 6)]); r <- cor(h1, h2)
E$ex.R05 <- list(r = r, sb = 2 * r / (1 + r), fr = 2 * (1 - (var(h1) + var(h2)) / var(h1 + h2)))
# R06 polychoric (two-step, correct = 0, no smoothing), ordinal alpha, MINRES latent omega, Green-Yang omega
po <- as.matrix(rd("ds.pain_ordinal5")[, -1]) + 1L
pc <- psych::polychoric(po, correct = 0, smooth = FALSE, global = TRUE, progress = FALSE)
rho <- pc$rho; kk <- ncol(po)
fa <- psych::fa(rho, nfactors = 1, fm = "minres", n.obs = nrow(po), rotate = "none")
lam <- as.numeric(fa$loadings[, 1]); if (sum(lam) < 0) lam <- -lam
tau <- lapply(seq_len(kk), function(j) unname(pc$tau[j, 1:3]))
p2 <- function(a, b, r) if (r >= 1) pnorm(min(a, b)) else
  as.numeric(mvtnorm::pmvnorm(upper = c(a, b), corr = matrix(c(1, r, r, 1), 2), algorithm = mvtnorm::TVPACK(abseps = 1e-14)))
cv <- function(ta, tb, r) sum(outer(seq_along(ta), seq_along(tb), Vectorize(function(i, j) p2(ta[i], tb[j], r) -
  pnorm(ta[i]) * pnorm(tb[j]))))
num <- 0; den <- 0
for (i in 1:kk) for (j in 1:kk) { num <- num + cv(tau[[i]], tau[[j]], lam[i] * lam[j])
  den <- den + cv(tau[[i]], tau[[j]], if (i == j) 1 else rho[i, j]) }
E$ex.R06 <- list(ordinal_alpha = kk / (kk - 1) * (1 - kk / sum(rho)),
                 omega_latent = sum(lam)^2 / (sum(lam)^2 + sum(1 - lam^2)), green_yang = num / den)
# R07 KR-20 (n - 1 variances) and KR-21 (population moments of the total)
qz <- as.matrix(rd("ds.quiz8")[, -1]); kq <- ncol(qz); tq <- rowSums(qz); M <- mean(tq); s2 <- mean((tq - M)^2)
E$ex.R07 <- list(kr20 = alpha(qz), kr21 = kq / (kq - 1) * (1 - M * (kq - M) / (kq * s2)))
# R08 same-sample comparison: alpha of all six items (A) vs items 1-5 (B) on identical respondents
E$ex.R08 <- list(alpha_a = alpha(wb), alpha_b = alpha(wb[, 1:5]), diff = alpha(wb) - alpha(wb[, 1:5]))
cat(jsonlite::toJSON(E, digits = I(17), auto_unbox = TRUE, pretty = TRUE))
