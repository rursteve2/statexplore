# General template: 2 x 2 effect measures (odds ratio, risk ratio)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Base R only (package stats): no extra packages are needed.

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): two categorical variables
my_data <- data.frame(exposure = factor(sample(c("no", "yes"), 200, TRUE)))
my_data$outcome <- factor(ifelse(runif(200) < ifelse(my_data$exposure == "yes", 0.35, 0.2), "ill", "well"), levels = c("ill", "well"))

# ---- Workflow ----
tab <- table(my_data$exposure, my_data$outcome)[c("yes", "no"), ]   # rows: exposed first; cols: event first
a <- tab[1, 1]; b <- tab[1, 2]; c <- tab[2, 1]; d <- tab[2, 2]
or <- a * d / (b * c); exp(log(or) + c(-1, 1) * 1.96 * sqrt(1/a + 1/b + 1/c + 1/d))
(a / (a + b)) / (c / (c + d))   # risk ratio
