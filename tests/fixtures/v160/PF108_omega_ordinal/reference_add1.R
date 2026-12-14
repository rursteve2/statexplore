# PF108 addendum 1 native reference: polycor::polychor (two-step, ML = FALSE) per pair of ord5b -> reference_add1_r.json
args <- commandArgs(trailingOnly = TRUE); dir <- if (length(args)) args[1] else "."
d <- read.csv(file.path(dir, "ord5b.csv")); k <- ncol(d); rho <- diag(k)
for (i in 1:(k - 1)) for (j in (i + 1):k) rho[i, j] <- rho[j, i] <- polycor::polychor(d[[i]], d[[j]], ML = FALSE)
out <- list(polycor = as.character(packageVersion("polycor")), ord5b = list(polychor = lapply(seq_len(k), function(j) rho[, j])))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), pretty = TRUE), file.path(dir, "reference_add1_r.json"))
