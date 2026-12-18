# General template: Independent-samples t-test (Student, equal variances)
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): car 3.1-5
# Install once if needed (type it yourself in RStudio): install.packages(c("car"))
for (pkg in c("car")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(car)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): replace my_data with your own data frame
my_data <- data.frame(score = c(rnorm(30, 50, 10), rnorm(30, 55, 10)), group = factor(rep(c("control", "treatment"), each = 30)))

# ---- Workflow ----
test <- t.test(score ~ group, data = my_data, var.equal = TRUE)
test                                               # difference = control minus treatment
car::leveneTest(score ~ group, data = my_data, center = median)   # equal-variance screen
boxplot(score ~ group, data = my_data)
