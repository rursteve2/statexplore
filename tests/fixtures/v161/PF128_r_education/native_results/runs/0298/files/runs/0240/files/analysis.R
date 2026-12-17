# Your analysis in R: multilevel moderation (conditional effects at declared moderator values)
# StatExplore result 8110a0e5466e (2026-12-17T01:30:13); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): lme4 2.1-0
# Install once if needed (type it yourself in RStudio): install.packages(c("lme4"))
for (pkg in c("lme4")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(lme4)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file mod_glmm.csv | filters: none
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("y" = "character", "x" = "numeric", "w" = "numeric", "cluster" = "character"))
stopifnot(all(c("y", "x", "w", "cluster") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$y <- factor(your_data$y, levels = c("0", "1"))
your_data$cluster <- factor(your_data$cluster, levels = c("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40", "41", "42", "43", "44", "45", "46", "47", "48", "49", "50", "51", "52", "53", "54", "55", "56", "57", "58", "59", "60"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("y", "x", "w", "cluster"), drop = FALSE]))
stopifnot(nrow(your_data) == 729)   # the sample size of the StatExplore result
event <- tail(intersect(c("0", "1"), as.character(your_data$y)), 1)   # event = the last observed category (StatExplore's default)
your_data$y_event <- as.integer(as.character(your_data$y) == event)   # 1 = event, 0 = otherwise
your_data$cluster_grp <- factor(as.character(your_data$cluster))   # grouping factor cluster

# ---- Fit ----
fit <- lme4::glmer(y_event ~ x + w + x:w + (1 | cluster_grp),
  data = your_data, family = binomial(link = "logit"), nAGQ = 1L, control = lme4::glmerControl(tolPwrss = 1e-12))

# ---- Results ----
est <- lme4::fixef(fit); se <- sqrt(diag(as.matrix(vcov(fit))))
z <- est / se; crit <- qnorm(1 - (1 - 0.95) / 2)
tab <- cbind(estimate = est, se = se, z = z, p = 2 * pnorm(-abs(z)), lower = est - crit * se, upper = est + crit * se)
tab   # Wald z on the link scale, conditional on the random effects
exp(tab[, c("estimate", "lower", "upper")])   # odds ratios (conditional)
lme4::VarCorr(fit)   # random-effect SDs / correlations
logLik(fit)

# ---- Conditional effects ----
b <- lme4::fixef(fit); V <- as.matrix(vcov(fit)); w_values <- c(-1, 0, 1)
ix <- grep(":", names(b)); jx <- match("x", names(b))   # X x W and X columns
slope <- function(L) { e <- sum(L * b); se <- sqrt(drop(t(L) %*% V %*% L))
  df <- Inf   # Wald z (link scale)
  c(estimate = e, se = se, df = df) }
Ls <- lapply(w_values, function(w) { L <- rep(0, length(b)); L[jx] <- 1; L[ix] <- w; L })
if (length(w_values) > 1) Ls[[length(Ls) + 1]] <- replace(rep(0, length(b)), ix, w_values[length(w_values)] - w_values[1])
cond <- t(sapply(Ls, slope)); cond   # conditional effect of X at each W value (last row: last minus first)
