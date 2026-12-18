# General template: Scale reliability (Cronbach's alpha)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): psych 2.6.9
# Install once if needed (type it yourself in RStudio): install.packages(c("psych"))
for (pkg in c("psych")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(psych)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): five items of one scale
f <- rnorm(100); items <- as.data.frame(sapply(1:5, function(i) round(3 + f + rnorm(100, 0, 0.8))))

# ---- Workflow ----
psych::alpha(items, check.keys = FALSE)
