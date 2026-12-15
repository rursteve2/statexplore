# PF111 native reference (independent of the application's generated scripts). Run from any directory:
#   Rscript.exe E:/sx_v16_efa/tests/fixtures/v160/PF111_factor_matrices/reference.R
# Oracle library first (polycor), then the bundled library (psych, GPArotation). Writes reference_r.json.
.libPaths(c("E:/sx_v160_work/rlib_oracle", "E:/sx_v16_efa/r/library"))
suppressPackageStartupMessages({ library(psych); library(polycor); library(jsonlite) })
here <- "E:/sx_v16_efa/tests/fixtures/v160/PF111_factor_matrices"
rd <- function(f) read.csv(file.path(here, paste0(f, ".csv")), colClasses = "numeric")
out <- list(versions = list(R = R.version.string, psych = as.character(packageVersion("psych")),
                            GPArotation = as.character(packageVersion("GPArotation")),
                            polycor = as.character(packageVersion("polycor"))))
quiet <- function(expr) { w <- character(); m <- character()
  v <- withCallingHandlers(expr, warning = function(x) { w <<- c(w, conditionMessage(x)); invokeRestart("muffleWarning") },
                           message = function(x) { m <<- c(m, conditionMessage(x)); invokeRestart("muffleMessage") })
  list(value = v, warnings = w, messages = m) }

for (case in list(list("cont12", 3), list("cont24", 4))) {
  nm <- case[[1]]; m <- case[[2]]
  d <- rd(nm); d <- d[complete.cases(d), ]; n <- nrow(d); R <- cor(d)
  e <- eigen(R, symmetric = TRUE)
  fa_ml <- quiet(psych::fa(R, m, n.obs = n, fm = "ml", rotate = "none"))
  fa_pa <- quiet(psych::fa(R, m, n.obs = n, fm = "pa", rotate = "none", min.err = 1e-6, max.iter = 1000))
  fa_mr <- quiet(psych::fa(R, m, n.obs = n, fm = "minres", rotate = "none"))
  fan <- factanal(covmat = R, factors = m, n.obs = n, rotation = "none")
  k <- psych::KMO(R)
  b <- psych::cortest.bartlett(R, n = n)
  pc <- prcomp(d, scale. = TRUE)
  out[[nm]] <- list(n = n, eig_R = e$values, eig_S = eigen(cov(d), symmetric = TRUE)$values,
    prcomp_sdev = pc$sdev, prcomp_rotation_abs = abs(unname(pc$rotation)),
    kmo = k$MSA, msa = unname(k$MSAi), bartlett_chi2 = b$chisq, bartlett_df = b$df, bartlett_p = b$p.value,
    smc = unname(psych::smc(R)),
    ml_h2 = unname(fa_ml$value$communality), ml_objective = unname(fa_ml$value$criteria["objective"]),
    ml_uniq = unname(fa_ml$value$uniquenesses), ml_warnings = I(fa_ml$warnings), ml_STATISTIC = unname(fa_ml$value$STATISTIC),
    factanal_uniq = unname(fan$uniquenesses), factanal_objective = unname(fan$criteria["objective"]),
    factanal_STATISTIC = unname(fan$STATISTIC), factanal_dof = unname(fan$dof), factanal_converged = fan$converged,
    pa_h2 = unname(fa_pa$value$communality), pa_iterations = length(fa_pa$value$communality.iterations),
    pa_messages = I(fa_pa$messages),
    minres_h2 = unname(fa_mr$value$communality), minres_objective = unname(fa_mr$value$criteria["objective"]),
    ml_L_unrotated = unname(unclass(fa_ml$value$loadings)))
  fu <- factanal(covmat = R, factors = m - 1, n.obs = n, rotation = "none")
  out[[nm]]$underfactored <- list(m = m - 1, factanal_uniq = unname(fu$uniquenesses),
    factanal_objective = unname(fu$criteria["objective"]), factanal_STATISTIC = unname(fu$STATISTIC),
    factanal_dof = unname(fu$dof))
}
d <- rd("rankdef"); out$rankdef <- list(eig_R = eigen(cor(d), symmetric = TRUE)$values)
for (nm in c("ord8", "bin6")) {
  d <- rd(nm)
  pc <- if (nm == "bin6") quiet(psych::tetrachoric(d, correct = 0, smooth = FALSE)) else
    quiet(psych::polychoric(d, correct = 0, smooth = FALSE))
  pp <- matrix(1, ncol(d), ncol(d))
  for (i in 1:(ncol(d) - 1)) for (j in (i + 1):ncol(d))
    pp[i, j] <- pp[j, i] <- polycor::polychor(d[[i]], d[[j]], ML = FALSE)
  out[[nm]] <- list(psych_rho = unname(pc$value$rho), psych_tau = unname(as.matrix(pc$value$tau)),
                    polycor_rho = pp, warnings = I(pc$warnings))
}
d <- rd("mixed")
dm <- d; for (j in 4:6) dm[[j]] <- ordered(dm[[j]])
hc <- polycor::hetcor(dm, ML = FALSE, std.err = FALSE)
mc <- quiet(psych::mixedCor(d, c = 1:3, p = 4:6, correct = 0, smooth = FALSE))
out$mixed <- list(hetcor_two_step = unname(hc$correlations), psych_mixedCor = unname(mc$value$rho),
                  warnings = I(mc$warnings))
d <- rd("pairwise_npd")
out$pairwise_npd <- list(R = unname(cor(d, use = "pairwise.complete.obs")), pair_n = unname(psych::pairwiseCount(d)))
d <- rd("heywood"); R <- cor(d)
fh <- factanal(covmat = R, factors = 2, n.obs = nrow(d), rotation = "none")
ph <- quiet(psych::fa(R, 2, n.obs = nrow(d), fm = "ml", rotate = "none"))
out$heywood <- list(factanal_uniq = unname(fh$uniquenesses), psych_ml_h2 = unname(ph$value$communality),
                    psych_warnings = I(c(ph$warnings, ph$messages)))
M <- as.matrix(read.csv(file.path(here, "corr12_matrix.csv")))
out$corr12_matrix <- list(kmo = psych::KMO(M)$MSA, bartlett_chi2 = psych::cortest.bartlett(M, n = 490)$chisq)
writeLines(jsonlite::toJSON(out, digits = I(17), auto_unbox = TRUE, pretty = TRUE),
           file.path(here, "reference_r.json"), useBytes = TRUE)
cat("ok\n")
