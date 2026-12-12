# V15-PF11 native oracle: per-imputation link-scale predictions with predict(se.fit = TRUE) at an explicit grid
# (plain R on the PF07 fixed completions), pooled by mice 3.20.0 pool.scalar with the route's complete-data df,
# inverse link of the pooled estimate and bounds; plus the INVALID naive alternatives (mean of per-imputation
# response-scale predictions and of their interval ends) recorded so the tests can prove the app does not use them.
# Usage: Rscript oracle_native.R <fixture_dir> <app_library>
args <- commandArgs(TRUE); stopifnot(length(args) == 2); fx <- args[1]; .libPaths(args[2])
options(digits = 17); suppressPackageStartupMessages({ library(mice); library(jsonlite) })
pf07 <- file.path(fx, "..", "V15-PF07")
long <- read.csv(file.path(pf07, "PF07_completions.csv")); obs <- read.csv(file.path(pf07, "PF07_data.csv"))
grid <- fromJSON(file.path(fx, "grid.json"), simplifyVector = FALSE)
cd <- function(i) { d <- long[long$.imp == i, names(obs)]; d$grp <- factor(d$grp, 1:2, c("A", "B"))
  d$arm3 <- factor(d$arm3, 1:3, c("Control", "Low", "High")); d$ev <- as.integer(d$ybin == 1); d }
nd <- function(rows) { g <- do.call(rbind, lapply(rows, as.data.frame))
  if (!is.null(g$grp)) g$grp <- factor(g$grp, 1:2, c("A", "B")); if (!is.null(g$arm3)) g$arm3 <- factor(g$arm3, 1:3, c("Control", "Low", "High")); g }
cfg <- list(P1 = list(fit = function(d) lm(y ~ x1 + x2 + grp + arm3, data = d), dfc = 154, inv = identity),
            P2 = list(fit = function(d) glm(ev ~ x1 + grp, data = d, family = binomial()), dfc = Inf, inv = plogis),
            P3 = list(fit = function(d) glm(count ~ x1 + grp + offset(log(time)), data = d, family = poisson(),
                                            control = glm.control(epsilon = 1e-11, maxit = 200)), dfc = Inf, inv = exp))
rows <- list(); add <- function(c, k, v) rows[[length(rows) + 1L]] <<- data.frame(config = c, key = k, value = format(v, digits = 17))
for (c in names(cfg)) {
  g <- nd(grid[[c]]$rows); fits <- lapply(1:5, function(i) cfg[[c]]$fit(cd(i)))
  pr <- lapply(fits, function(f) predict(f, newdata = g, type = if (inherits(f, "glm")) "link" else "response", se.fit = TRUE))
  for (r in seq_len(nrow(g))) {
    Q <- vapply(pr, function(p) p$fit[[r]], 0); U <- vapply(pr, function(p) p$se.fit[[r]]^2, 0)
    p <- mice::pool.scalar(Q, U, dfcom = cfg[[c]]$dfc); se <- sqrt(p$t)
    cr <- if (is.infinite(p$df)) qnorm(0.975) else qt(0.975, p$df)
    z <- c(link = p$qbar, se = se, df = p$df, fmi = p$fmi, link_low = p$qbar - cr * se, link_high = p$qbar + cr * se,
           response = cfg[[c]]$inv(p$qbar), response_low = cfg[[c]]$inv(p$qbar - cr * se), response_high = cfg[[c]]$inv(p$qbar + cr * se))
    for (k in names(z)) add(c, paste0("row", r, ".", k), z[[k]])
    for (i in 1:5) { add(c, paste0("row", r, ".imp", i, ".link"), Q[i]); add(c, paste0("row", r, ".imp", i, ".var"), U[i]) }
    crc <- if (is.infinite(cfg[[c]]$dfc)) qnorm(0.975) else qt(0.975, cfg[[c]]$dfc)
    add(c, paste0("row", r, ".naive_mean_response"), mean(cfg[[c]]$inv(Q)))
    add(c, paste0("row", r, ".naive_mean_low"), mean(cfg[[c]]$inv(Q - crc * sqrt(U))))
  }
}
write.csv(do.call(rbind, rows), file.path(fx, "expected.csv"), row.names = FALSE)
writeLines(capture.output(sessionInfo()), file.path(fx, "logs", "oracle_native_session.txt"))
cat("ok\n")
