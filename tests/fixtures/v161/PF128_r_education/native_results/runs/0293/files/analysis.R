# Your analysis in R: repeated-measures limits of agreement
# StatExplore result 630d10428015 (2026-12-17T02:17:43); generated from the recorded analysis, not from the current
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
# Recorded view: source file ba_replicates.csv | filters: none
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("subject" = "numeric", "A" = "numeric", "B" = "numeric"))
stopifnot(all(c("subject", "A", "B") %in% names(your_data)))   # every analysis column is present

# ---- Fit ----
d0 <- data.frame(s = as.character(your_data$subject), A = your_data$A, B = your_data$B)
d0 <- d0[!is.na(d0$s), ]
z <- qnorm(1 - (1 - 0.95) / 2)
d0 <- d0[!is.na(d0$A) & !is.na(d0$B), ]; d0$d <- d0$B - d0$A; subj <- sort(unique(d0$s))
stat <- function(ids) { d <- Reduce(rbind, lapply(seq_along(ids), function(j) cbind(d0[d0$s == ids[j], ], u = j)))
  n <- length(ids); N <- nrow(d); mi <- as.numeric(table(factor(d$u, levels = seq_len(n)))); gm <- mean(d$d)
  sm <- tapply(d$d, d$u, mean); msb <- sum(mi * (sm - gm)^2) / (n - 1)
  msw <- sum((d$d - sm[as.character(d$u)])^2) / (N - n); lam <- (N^2 - sum(mi^2)) / ((n - 1) * N)
  sdv <- sqrt(max((msb - msw) / lam, 0) + msw)   # Bland & Altman (2007), unequal replicates
  c(bias = gm, lower = gm - z * sdv, upper = gm + z * sdv) }
est <- stat(subj); est

# ---- Interval ----
# MOVER (Zou 2013, Stat Methods Med Res 22:630-642) on the Bland & Altman (2007) estimates
a <- 1 - 0.95; n <- length(subj); mi <- as.numeric(table(d0$s)); N <- sum(mi); gm <- mean(d0$d)
sm <- tapply(d0$d, d0$s, mean); msb <- sum(mi * (sm - gm)^2) / (n - 1)
msw <- sum((d0$d - sm[d0$s])^2) / (N - n); lam <- (N^2 - sum(mi^2)) / ((n - 1) * N); sb <- (msb - msw) / lam
se <- sqrt(max(sb, 0) * sum(mi^2) / N^2 + msw / N); b_ci <- gm + c(-1, 1) * qt(1 - a / 2, n - 1) * se
if (sb >= 0) { t1 <- msb / lam; t2 <- (1 - 1 / lam) * msw; v <- t1 + t2
  v_ci <- v + c(-1, 1) * sqrt(c((t1 * (1 - (n - 1) / qchisq(1 - a / 2, n - 1)))^2 + (t2 * (1 - (N - n) / qchisq(1 - a / 2, N - n)))^2,
                               (t1 * ((n - 1) / qchisq(a / 2, n - 1) - 1))^2 + (t2 * ((N - n) / qchisq(a / 2, N - n) - 1))^2))
} else { v <- msw; v_ci <- (N - n) * msw / qchisq(c(1 - a / 2, a / 2), N - n) }   # boundary: s2_between set to 0
s <- sqrt(v); ls <- sqrt(max(v_ci[1], 0)); us <- sqrt(v_ci[2]); lo <- gm - z * s; up <- gm + z * s
ci <- rbind(c(b_ci[1], lo - sqrt((gm - b_ci[1])^2 + z^2 * (us - s)^2), up - sqrt((gm - b_ci[1])^2 + z^2 * (s - ls)^2)),
            c(b_ci[2], lo + sqrt((b_ci[2] - gm)^2 + z^2 * (s - ls)^2), up + sqrt((b_ci[2] - gm)^2 + z^2 * (us - s)^2))); ci
