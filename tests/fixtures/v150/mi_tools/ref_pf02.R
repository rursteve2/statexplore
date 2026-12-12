# V15-PF02 independent references for Little's (1988) MCAR test. Reference library only (norm, naniar); never the app.
# Oracle 1 (native): naniar::mcar_test (norm::em.norm, default convergence criterion 1e-4) -- recorded as published.
# Oracle 2 (native, tight): norm::prelim.norm / em.norm(criterion = 1e-12, maxits = 100000) ML estimates, then
#   d2 = sum_j n_j (ybar_j - mu_j)' Sigma_jj^-1 (ybar_j - mu_j) over patterns with >= 1 observed variable,
#   df = sum_j p_j - p, p = pchisq(d2, df, lower = FALSE), log p from pchisq(log.p = TRUE). Sigma is the ML (divide
#   by n) EM estimate. This is the contract convention; rows with every variable missing are excluded.
# Oracle 3 (fixed parameters): the same d2 with the KNOWN generator mu / Sigma (pf02_known_params.json), df = sum_j p_j
#   (no parameters estimated), used to check the app's statistic function independently of any EM.
# Usage: Rscript ref_pf02.R <case folder>
args <- commandArgs(TRUE); stopifnot(length(args) == 1)
root <- args[1]
options(digits = 17)
suppressPackageStartupMessages({ library(norm); library(naniar) })
little <- function(X, mu, S) {
  M <- is.na(X)
  key <- apply(M * 1, 1, paste, collapse = "")
  keep <- rowSums(!M) > 0
  d2 <- 0; pj <- 0; pats <- list()
  for (k in sort(unique(key[keep]))) {
    r <- which(key == k & keep)
    o <- !M[r[1], ]
    yb <- colMeans(X[r, o, drop = FALSE])
    dv <- yb - mu[o]
    d2 <- d2 + length(r) * drop(t(dv) %*% solve(S[o, o, drop = FALSE], dv))
    pj <- pj + sum(o)
    pats[[length(pats) + 1]] <- list(pattern = k, rows = length(r), observed = sum(o))
  }
  list(d2 = d2, sum_pj = pj, n_patterns = length(pats), patterns = pats, n_used = sum(keep),
       n_all_missing = sum(!keep))
}
em_tight <- function(X) {
  s <- prelim.norm(X)
  th <- em.norm(s, showits = FALSE, criterion = 1e-12, maxits = 100000)
  getparam.norm(s, th)
}
out <- list()
for (f in c("pf02_mar", "pf02_mcar")) {
  X <- as.matrix(utils::read.csv(file.path(root, paste0(f, ".csv"))))
  nan <- naniar::mcar_test(as.data.frame(X))
  par <- em_tight(X)
  L <- little(X, par$mu, par$sigma)
  p <- ncol(X)
  df <- L$sum_pj - p
  out[[f]] <- list(
    naniar = list(statistic = nan$statistic, df = nan$df, p_value = nan$p.value, missing_patterns = nan$missing.patterns),
    tight = list(statistic = L$d2, df = df, p_value = pchisq(L$d2, df, lower.tail = FALSE),
                 log_p = pchisq(L$d2, df, lower.tail = FALSE, log.p = TRUE), n_patterns = L$n_patterns,
                 n_used = L$n_used, n_all_missing = L$n_all_missing, patterns = L$patterns,
                 mu = as.numeric(par$mu), sigma = unname(par$sigma)))
  kp <- jsonlite::fromJSON(file.path(root, "pf02_known_params.json"))
  K <- little(X, kp$mu, kp$sigma)
  out[[f]]$known_params <- list(statistic = K$d2, df = K$sum_pj,
                                p_value = pchisq(K$d2, K$sum_pj, lower.tail = FALSE))
}
# adverse inputs: what the native tools do (documented; the app refuses these with capability ids)
adv <- list()
for (f in c("pf02_singular", "pf02_categorical", "pf02_complete", "pf02_allmissing", "pf02_toofew")) {
  X <- utils::read.csv(file.path(root, paste0(f, ".csv")))
  r <- tryCatch({ t <- naniar::mcar_test(X); list(ok = TRUE, statistic = t$statistic, df = t$df, p_value = t$p.value) },
                error = function(e) list(ok = FALSE, error = conditionMessage(e)),
                warning = function(w) list(ok = FALSE, warning = conditionMessage(w)))
  adv[[f]] <- r
}
out$adverse_native_behaviour <- adv
out$session <- list(r = R.version.string, norm = as.character(packageVersion("norm")),
                    naniar = as.character(packageVersion("naniar")))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), null = "null", na = "null", pretty = TRUE),
           file.path(root, "expected.json"), useBytes = TRUE)
cat("ok\n")
