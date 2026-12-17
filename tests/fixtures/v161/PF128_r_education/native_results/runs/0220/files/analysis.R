# Your analysis in R (longitudinal): generalized linear mixed model (lme4::glmer)
# StatExplore result 4f6df3144835 (2026-12-17T01:28:53); generated from the recorded analysis, not from the current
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
# Recorded view: source file wb.csv | filters: none | derived: x_within_pid = center_within(x); x_mean_pid = group_mean(x)
# Long format: one row per observation; grouping variables identify the groups.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("ybin" = "character", "x" = "numeric", "x_mean_pid" = "numeric", "z" = "numeric", "pid" = "character"))
stopifnot(all(c("ybin", "x", "x_mean_pid", "z", "pid") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$ybin <- factor(your_data$ybin, levels = c("0", "1"))
your_data$pid <- factor(your_data$pid, levels = c("P001", "P002", "P003", "P004", "P005", "P006", "P007", "P008", "P009", "P010", "P011", "P012", "P013", "P014", "P015", "P016", "P017", "P018", "P019", "P020", "P021", "P022", "P023", "P024", "P025", "P026", "P027", "P028", "P029", "P030", "P031", "P032", "P033", "P034", "P035", "P036", "P037", "P038", "P039", "P040", "P041", "P042", "P043", "P044", "P045", "P046", "P047", "P048", "P049", "P050"))
# Within / between components recomputed exactly as StatExplore derived them (D04): the group means use
# every eligible row of the data view, before the complete-case selection of the model.
d04_eligible <- function(e) { e[is.na(e)] <- FALSE; e }
d04_derive <- function(op, x, g, e, weight) {
  x <- as.numeric(x); n <- length(x); ok <- e & !is.na(x)
  if (op == "center_grand" && weight == "observation") { out <- x - mean(x[ok]); out[!e] <- NA_real_; return(out) }
  ge <- e & !is.na(g)
  u <- unique(g[ok & !is.na(g)])
  gi <- match(g, u)
  gm_by <- vapply(seq_along(u), function(i) mean(x[ok & !is.na(gi) & gi == i]), 0)
  gm <- rep(NA_real_, n); sel <- ge & !is.na(gi); gm[sel] <- gm_by[gi[sel]]
  out <- rep(NA_real_, n)
  if (op == "group_mean") { out[ge] <- gm[ge]; return(out) }
  if (op == "center_within") { out[ge] <- x[ge] - gm[ge]; return(out) }
  grand <- if (weight == "observation") mean(x[ok]) else mean(gm_by)
  if (op == "center_grand") { out <- x - grand; out[!e] <- NA_real_; return(out) }
  out[ge] <- gm[ge] - grand
  out
}
your_data$x_within_pid <- d04_derive("center_within", your_data$x, g = your_data$pid, e = rep(TRUE, nrow(your_data)), weight = "observation")
your_data$x_mean_pid <- d04_derive("group_mean", your_data$x, g = your_data$pid, e = rep(TRUE, nrow(your_data)), weight = "observation")
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("ybin", "x", "x_mean_pid", "z", "pid"), drop = FALSE]))
stopifnot(nrow(your_data) == 362)   # the sample size of the StatExplore result
event <- tail(intersect(c("0", "1"), as.character(your_data$ybin)), 1)   # event = the last observed category (StatExplore's default)
your_data$y_event <- as.integer(as.character(your_data$ybin) == event)   # 1 = event, 0 = otherwise
your_data$pid_grp <- factor(as.character(your_data$pid))   # grouping factor pid

# ---- Fit ----
fit <- lme4::glmer(y_event ~ x + x_mean_pid + z + (1 | pid_grp),
  data = your_data, family = binomial(link = "logit"), nAGQ = 1L, control = lme4::glmerControl(tolPwrss = 1e-12))

# ---- Results ----
est <- lme4::fixef(fit); se <- sqrt(diag(as.matrix(vcov(fit))))
z <- est / se; crit <- qnorm(1 - (1 - 0.95) / 2)
tab <- cbind(estimate = est, se = se, z = z, p = 2 * pnorm(-abs(z)), lower = est - crit * se, upper = est + crit * se)
tab   # Wald z on the link scale, conditional on the random effects
exp(tab[, c("estimate", "lower", "upper")])   # odds ratios (conditional)
lme4::VarCorr(fit)   # random-effect SDs / correlations
logLik(fit)
# within / between / contextual effects of x (x, x_mean_pid): explicit contrasts L b
est <- lme4::fixef(fit)
L_within <- setNames(as.numeric(names(est) == "x"), names(est))
L_contextual <- setNames(as.numeric(names(est) == "x_mean_pid"), names(est))
L_between <- L_within + L_contextual
V <- as.matrix(vcov(fit))
wb <- t(sapply(list(within = L_within, between = L_between, contextual = L_contextual), function(L) {
  e <- sum(L * est); se <- sqrt(drop(t(L) %*% V %*% L)); crit <- qnorm(1 - (1 - 0.95) / 2)
  c(estimate = e, se = se, z = e / se, p = 2 * pnorm(-abs(e / se)), lower = e - crit * se, upper = e + crit * se) }))
wb   # link scale, Wald z
