# Your analysis in R: Light's kappa
# StatExplore result 0daca2ecc71e (2026-12-17T02:17:37); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file m_nominal.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("r1" = "character", "r2" = "character", "r3" = "character", "r4" = "character", "r5" = "character"))
stopifnot(all(c("r1", "r2", "r3", "r4", "r5") %in% names(your_data)))   # every analysis column is present
# category index of every rating in the declared order (union of the raters' categories)
X <- cbind(match(your_data$r1, c("1", "2", "3")), match(your_data$r2, c("1", "2", "3")), match(your_data$r3, c("1", "2", "3")), match(your_data$r4, c("1", "2", "3")), match(your_data$r5, c("1", "2", "3")))
K <- 3; categories <- c("1", "2", "3")
X <- X[rowSums(!is.na(X)) > 0, , drop = FALSE]   # subjects without any rating are excluded

# ---- Fit ----
kappa2 <- function(a, b) { t <- table(factor(a, levels = 1:K), factor(b, levels = 1:K)) / length(a)
  pe <- sum(rowSums(t) * colSums(t)); (sum(diag(t)) - pe) / (1 - pe) }
light <- function(i) mean(combn(ncol(X), 2, function(pr) kappa2(X[i, pr[1]], X[i, pr[2]])))
stopifnot(!anyNA(X))   # fully crossed raters
kappa <- light(seq_len(nrow(X))); kappa   # equivalent: irr::kappam.light(X)
