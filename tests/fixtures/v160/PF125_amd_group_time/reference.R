# PF125 native R reference (v1.6.0 workstream V). Written independently of the application's R code: plain lme4 /
# ordinal / mmrm calls on the CSV files, partitions read from folds_<case>.csv (written by tests/v160_amd_oracle.py,
# an independent numpy implementation of the partition contract). Marginal means of new clusters by stats::integrate
# (adaptive quadrature; a different rule from the application's Gauss-Hermite product rule) or closed form.
# Run: Rscript reference.R <fixture folder>  -> reference_r.json (digits = I(17)).
args <- commandArgs(trailingOnly = TRUE)
here <- if (length(args)) args[1] else "."
suppressPackageStartupMessages({ library(lme4); library(ordinal); library(mmrm); library(jsonlite) })
rd <- function(f) read.csv(file.path(here, f), stringsAsFactors = FALSE)
folds <- function(case) read.csv(file.path(here, paste0("folds_", case, ".csv")), stringsAsFactors = FALSE)
parts <- function(case) { f <- folds(case); lapply(sort(unique(f$part)), function(k)
  list(part = k, train = f$row_id[f$part == k & f$role == "train"], test = f$row_id[f$part == k & f$role == "test"])) }
out <- list()

# ---------------- V01 native ranking ----------------
g <- rd("long_gauss.csv"); g$trt <- factor(g$trt); g$subj <- factor(g$subj)
g$tq <- g$time - 2.5
rk <- list(
  lin_ri = lmer(y ~ time + trt + w + (1 | subj), data = g, REML = FALSE),
  lin_rs = lmer(y ~ time + trt + w + (1 + time | subj), data = g, REML = FALSE),
  quad_ri = lmer(y ~ tq + I(tq^2) + trt + w + (1 | subj), data = g, REML = FALSE),
  quad_rs = lmer(y ~ tq + I(tq^2) + trt + w + (1 + tq | subj), data = g, REML = FALSE))
out$growth_ranking <- lapply(rk, function(m) list(logLik = as.numeric(logLik(m)), df = attr(logLik(m), "df"),
                                                  AIC = AIC(m), BIC = BIC(m)))
cn <- rd("long_count.csv"); cn$trt <- factor(cn$trt); cn$subj <- factor(cn$subj)
ck <- list(
  poisson_ri = glmer(count ~ trt + time + (1 | subj), data = cn, family = poisson),
  poisson_rs = glmer(count ~ trt + time + (1 + time | subj), data = cn, family = poisson),
  nb2_ri = glmer.nb(count ~ trt + time + (1 | subj), data = cn),
  nb2_rs = glmer.nb(count ~ trt + time + (1 + time | subj), data = cn))
out$count_ranking <- lapply(ck, function(m) list(logLik = as.numeric(logLik(m)), df = attr(logLik(m), "df"),
                                                 AIC = AIC(m), BIC = BIC(m)))

# ---------------- V02 held-out predictions ----------------
pred_rows <- function(ids, p) data.frame(row_id = ids, pred = p)
# Gaussian quadratic growth, random intercept + linear slope, ML; new subjects: x'b
gauss_fit <- function(d) lmer(y ~ tq + I(tq^2) + trt + w + (1 + tq | subj), data = d, REML = FALSE)
out$gauss_cluster <- lapply(parts("gauss_cluster"), function(p) {
  m <- gauss_fit(g[p$train, ]); pred_rows(p$test, predict(m, newdata = g[p$test, ], re.form = NA)) })
# forecast: conditional on the subject's training modes
out$gauss_forecast <- lapply(parts("gauss_forecast"), function(p) {
  m <- gauss_fit(g[p$train, ]); pred_rows(p$test, predict(m, newdata = g[p$test, ], re.form = NULL)) })
# binary GLMM, new clinics: E_u[plogis(eta + u)], u ~ N(0, s^2) by integrate
b <- rd("clustered_binary.csv"); b$clinic <- factor(b$clinic)
out$binary_cluster <- lapply(parts("binary_cluster"), function(p) {
  m <- glmer(event ~ x + (1 | clinic), data = b[p$train, ], family = binomial)
  s <- attr(VarCorr(m)$clinic, "stddev")[[1]]; eta <- predict(m, newdata = b[p$test, ], re.form = NA)
  pr <- vapply(eta, function(e) integrate(function(u) plogis(e + u) * dnorm(u, 0, s), -Inf, Inf,
                                          rel.tol = 1e-12, abs.tol = 0)$value, 0)
  data.frame(row_id = p$test, pred = pr, eta = eta) })
# ordinal CLMM, new clinics: marginal class probabilities
o <- rd("clustered_ordinal.csv"); o$clinic <- factor(o$clinic); o$grade <- factor(o$grade, levels = 1:4, ordered = TRUE)
out$ordinal_cluster <- lapply(parts("ordinal_cluster"), function(p) {
  m <- clmm(grade ~ x + (1 | clinic), data = o[p$train, ])
  s <- sqrt(as.numeric(VarCorr(m)$clinic)); th <- m$alpha; be <- m$beta[["x"]]
  P <- t(vapply(o$x[p$test], function(x) { cum <- vapply(th, function(t) integrate(function(u)
      plogis(t - be * x - u) * dnorm(u, 0, s), -Inf, Inf, rel.tol = 1e-12, abs.tol = 0)$value, 0)
    diff(c(0, cum, 1)) }, numeric(4)))
  data.frame(row_id = p$test, p1 = P[, 1], p2 = P[, 2], p3 = P[, 3], p4 = P[, 4]) })
# NB2 GLMM random intercept, new subjects: E[exp(eta + u)] = exp(eta + s^2 / 2) (closed form)
out$count_cluster <- lapply(parts("count_cluster"), function(p) {
  m <- glmer.nb(count ~ trt + time + (1 | subj), data = cn[p$train, ])
  s2 <- as.numeric(VarCorr(m)$subj); eta <- predict(m, newdata = cn[p$test, ], re.form = NA)
  data.frame(row_id = p$test, pred = exp(eta + s2 / 2)) })
# crossed: new raters, known items -> x'b + item mode (new items: 0, identity link)
cr <- rd("crossed.csv"); cr$rater <- factor(cr$rater); cr$item <- factor(cr$item)
out$crossed_new_a <- lapply(parts("crossed_new_a"), function(p) {
  m <- lmer(y ~ x + (1 | rater) + (1 | item), data = cr[p$train, ], REML = FALSE)
  pred_rows(p$test, predict(m, newdata = cr[p$test, ], re.form = ~ (1 | item), allow.new.levels = TRUE)) })
out$crossed_new_both <- lapply(parts("crossed_new_both"), function(p) {
  m <- lmer(y ~ x + (1 | rater) + (1 | item), data = cr[p$train, ], REML = FALSE)
  pred_rows(p$test, predict(m, newdata = cr[p$test, ], re.form = NA)) })
# mmrm AR(1), REML; new subjects: x'b
g$occ <- factor(paste0("occ", g$time + 1), levels = paste0("occ", 1:6))
out$mmrm_cluster <- lapply(parts("mmrm_cluster"), function(p) {
  m <- mmrm(y ~ time + trt + w + ar1(occ | subj), data = g[p$train, ], reml = TRUE)
  X <- model.matrix(~ time + trt + w, g[p$test, ])
  pred_rows(p$test, as.numeric(X %*% coef(m)[colnames(X)])) })
out$versions <- list(R = R.version.string, lme4 = as.character(packageVersion("lme4")),
                     ordinal = as.character(packageVersion("ordinal")), mmrm = as.character(packageVersion("mmrm")))
writeLines(toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE), file.path(here, "reference_r.json"))
