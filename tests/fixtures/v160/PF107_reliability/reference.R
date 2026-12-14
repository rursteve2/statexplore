# PF107 native R reference (independent of StatExplore's generated scripts): psych::alpha and base-R formulas on the
# fixture CSVs, plus the declared bootstrap index rule (one L'Ecuyer-CMRG stream from set.seed(seed); replicate b draws
# sample.int(n, n, replace = TRUE)) written here from the contract text, with the SHA-256 of the index text.
# Run: Rscript reference.R <fixture dir>  -> reference_r.json
args <- commandArgs(trailingOnly = TRUE); dir <- if (length(args)) args[1] else "."
rd <- function(f) { d <- read.csv(file.path(dir, f)); d[stats::complete.cases(d), , drop = FALSE] }
idx_sha <- function(n, B, seed) {
  RNGkind("L'Ecuyer-CMRG", "Inversion", "Rejection"); set.seed(seed)
  rows <- character(B)
  for (b in seq_len(B)) rows[b] <- paste(sample.int(n, n, replace = TRUE), collapse = ",")
  tf <- tempfile(); con <- file(tf, "wb"); writeLines(rows, con, sep = "\n"); close(con)
  unname(as.character(tools::sha256sum(tf)))
}
out <- list(psych_version = as.character(packageVersion("psych")), r_version = R.version.string)
for (f in c("tau300", "cong50", "rasch300")) {
  d <- rd(paste0(f, ".csv"))
  a <- psych::alpha(d, check.keys = FALSE, warnings = FALSE)
  out[[f]] <- list(n = nrow(d), raw_alpha = a$total$raw_alpha, std_alpha = a$total$std.alpha,
                   r_drop = unname(a$item.stats$r.drop), alpha_drop = unname(a$alpha.drop$raw_alpha))
}
out$index <- list(
  tau300_B2000_seed20261214 = list(n = 294L, B = 2000L, seed = 20261214L, sha256 = idx_sha(294L, 2000L, 20261214L)),
  cong50_B2000_seed7 = list(n = 50L, B = 2000L, seed = 7L, sha256 = idx_sha(50L, 2000L, 7L)))
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), pretty = TRUE), file.path(dir, "reference_r.json"))
