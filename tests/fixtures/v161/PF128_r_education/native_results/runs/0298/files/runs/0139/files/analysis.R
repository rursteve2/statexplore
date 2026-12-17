# General template: Negative binomial (NB2) regression
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): MASS 7.3-66
# Install once if needed (type it yourself in RStudio): install.packages(c("MASS"))
for (pkg in c("MASS")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(MASS)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): counts with an exposure time
my_data <- data.frame(ward = factor(sample(c("A", "B"), 100, TRUE)), days = runif(100, 5, 30))
my_data$falls <- rpois(100, my_data$days * exp(-3 + 0.5 * (my_data$ward == "B")))

# ---- Workflow ----
fit <- MASS::glm.nb(falls ~ ward + offset(log(days)), data = my_data)
summary(fit)
