# PF108 native R reference (independent of StatExplore's generated scripts). Run with the ORACLE library first on
# .libPaths(): polycor::polychor (two-step, ML = FALSE) per item pair; psych::omega with the declared options (replay);
# lavaan confirmatory bifactor omega_h on bif3 (oracle only, informational: OWN-160-07 refuses CFA in the app).
# Run: Rscript reference.R <fixture dir>  -> reference_r.json
args <- commandArgs(trailingOnly = TRUE); dir <- if (length(args)) args[1] else "."
rd <- function(f) read.csv(file.path(dir, paste0(f, ".csv")))
out <- list(versions = list(psych = as.character(packageVersion("psych")),
                            polycor = as.character(packageVersion("polycor")),
                            lavaan = as.character(packageVersion("lavaan")),
                            GPArotation = as.character(packageVersion("GPArotation"))))
for (f in c("ord5", "ord4", "bin5")) {
  d <- rd(f); k <- ncol(d); rho <- diag(k)
  for (i in 1:(k - 1)) for (j in (i + 1):k)
    rho[i, j] <- rho[j, i] <- polycor::polychor(d[[i]], d[[j]], ML = FALSE)
  out[[f]] <- list(polychor = lapply(seq_len(k), function(j) rho[, j]))
}
for (f in c("hier3", "hier4")) {
  d <- rd(f); g <- if (f == "hier3") 3 else 4
  om <- psych::omega(stats::cor(d), nfactors = g, fm = "ml", n.obs = nrow(d), rotate = "oblimin", flip = FALSE,
                     plot = FALSE, option = "equal")
  out[[f]] <- list(psych_omega_h = om$omega_h, psych_omega_t = om$omega.tot, general = unname(om$schmid$sl[, "g"]))
}
d <- rd("bif3"); nm <- names(d)
model <- paste0("G =~ ", paste(nm, collapse = " + "), "\n",
                "S1 =~ ", paste(nm[1:4], collapse = " + "), "\n", "S2 =~ ", paste(nm[5:8], collapse = " + "), "\n",
                "S3 =~ ", paste(nm[9:12], collapse = " + "), "\n")
fit <- lavaan::cfa(model, data = d, orthogonal = TRUE, std.lv = TRUE)
L <- lavaan::inspect(fit, "std")$lambda; R <- stats::cor(d)
out$bif3 <- list(lavaan_cfa_omega_h = sum(L[, "G"])^2 / sum(R), lavaan_converged = lavaan::inspect(fit, "converged"))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), pretty = TRUE), file.path(dir, "reference_r.json"))
