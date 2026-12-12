# V15-PF01 independent reference (base R only): typed cell states, denominators, patterns, co-missingness, membership.
# Rules (predeclared in V15-PF01/README.md), applied per cell with this precedence:
#   structural (rule: preg not applicable where sex == 1; declared structural code -8 in mood)  >
#   declared missing code (999 in score, declared in the case dictionary only)  >  invalid (nonfinite: inf / -inf)  >
#   blank (system missing)  >  observed.
# An observed value in a not-applicable cell stays OBSERVED and is counted as an inconsistency.
# Views: "all" (40 rows) and "filtered" (rows with site != 4; 10 rows removed, each counted once).
# Usage: Rscript ref_pf01.R <case folder>
args <- commandArgs(TRUE); stopifnot(length(args) == 1)
root <- args[1]
options(digits = 17)
raw <- utils::read.csv(file.path(root, "pf01_states.csv"), colClasses = "character", na.strings = character(0))
num <- function(x) ifelse(x == "", NA_character_, x)
vars <- c("age", "score", "weight_kg", "preg", "mood")
state_of <- function(d) {
  S <- matrix("observed", nrow(d), length(vars), dimnames = list(NULL, vars))
  for (v in vars) {
    txt <- d[[v]]
    val <- suppressWarnings(as.numeric(num(txt)))
    blank <- txt == ""
    inval <- !blank & !is.na(val) & !is.finite(val)
    declared <- if (v == "score") (!blank & !is.na(val) & val == 999) else rep(FALSE, nrow(d))
    struct <- rep(FALSE, nrow(d))
    if (v == "preg") struct <- d$sex == "1" & blank
    if (v == "mood") struct <- !blank & !is.na(val) & val == -8
    s <- rep("observed", nrow(d))
    s[blank] <- "blank"; s[inval] <- "invalid"; s[declared] <- "declared"; s[struct] <- "structural"
    S[, v] <- s
  }
  S
}
out <- list()
for (view in c("all", "filtered")) {
  d <- if (view == "all") raw else raw[raw$site != "4", , drop = FALSE]
  S <- state_of(d)
  pv <- list()
  for (v in vars) {
    s <- S[, v]
    na_cell <- if (v == "preg") d$sex == "1" else rep(FALSE, nrow(d))
    pv[[v]] <- list(n = nrow(d), observed = sum(s == "observed"), blank = sum(s == "blank"),
                    declared = sum(s == "declared"), invalid = sum(s == "invalid"),
                    structural = sum(s == "structural"), eligible = sum(s != "structural"),
                    missing_eligible = sum(s %in% c("blank", "declared", "invalid")),
                    observed_not_applicable = sum(na_cell & s == "observed"))
  }
  miss <- S %in% c("blank", "declared", "invalid"); dim(miss) <- dim(S)
  per_row <- rowSums(miss)
  key <- apply(S, 1, function(r) paste(ifelse(r == "structural", "S", ifelse(r == "observed", "0", "1")), collapse = ""))
  tab <- table(key)
  pats <- data.frame(pattern = names(tab), rows = as.integer(tab), stringsAsFactors = FALSE)
  pats <- pats[order(-pats$rows, pats$pattern), ]
  co <- crossprod(miss * 1)
  dimnames(co) <- list(vars, vars)
  ids <- unique(d$pid)
  waves <- table(d$pid)
  complete_pairs <- sum(waves == 2)
  sc <- S[, "score"] == "observed"
  broken <- 0L
  for (p in names(waves)[waves == 2]) { r <- d$pid == p; if (sum(sc[r]) == 1) broken <- broken + 1L }
  out[[view]] <- list(rows = nrow(d), rows_removed_by_filter = nrow(raw) - nrow(d), per_variable = pv,
                      per_row_missing_counts = as.list(table(factor(per_row, levels = 0:length(vars)))),
                      rows_complete = sum(per_row == 0), patterns = pats, comissing = unname(co),
                      participants = length(ids), participants_with_two_waves = complete_pairs,
                      pairs_broken_by_score_missing = broken, clusters = length(unique(d$site)),
                      row_ids = as.integer(d$row_id))
}
# PF042 reuse: SX009 masks / counts (same definitions as PF042 calculate_R.R)
a <- utils::read.csv(file.path(root, "SX009_Missingness.csv"))
for (m in c("mcar", "mar", "mnar")) {
  mask <- is.na(a[[paste0("y_", m)]])
  out[["pf042"]][[m]] <- list(n_missing = sum(mask), mask_rows = which(mask))
}
out$session <- list(r = R.version.string)
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = I(17), null = "null", na = "null", pretty = TRUE),
           file.path(root, "expected.json"), useBytes = TRUE)
cat("ok\n")
