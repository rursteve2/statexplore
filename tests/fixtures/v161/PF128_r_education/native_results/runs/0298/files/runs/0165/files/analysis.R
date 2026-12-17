# General template: Pooled predictions
# ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): mice 3.20.0
# Install once if needed (type it yourself in RStudio): install.packages(c("mice"))
for (pkg in c("mice")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(mice)

# ---- Example data (replace with your own) ----
set.seed(2026)   # EXAMPLE DATA (made up): outcome y, numeric age, factor treatment, some missing values
my_data <- data.frame(age = round(runif(150, 20, 70)), treatment = factor(sample(c("control", "drug"), 150, TRUE)))
my_data$y <- 10 + 0.2 * my_data$age + 3 * (my_data$treatment == "drug") + rnorm(150, 0, 4)
my_data$y[sample(150, 25)] <- NA; my_data$age[sample(150, 15)] <- NA

# ---- Workflow ----
method <- mice::make.method(my_data)            # review: pmm for numeric, logreg for binary factors ...
pred <- mice::make.predictorMatrix(my_data)       # review: which variables predict which
method; pred
imp <- mice::mice(my_data, m = 20, maxit = 10, method = method, predictorMatrix = pred, seed = 1501, printFlag = FALSE)
plot(imp)                                     # convergence: chains should mix
mice::densityplot(imp)                        # imputed vs observed distributions
fit <- with(imp, lm(y ~ age + treatment))                       # the SAME model in every completed data set
pooled <- mice::pool(fit)
summary(pooled, conf.int = TRUE)              # Rubin's rules: never average SEs or p-values
nd <- data.frame(age = 50, treatment = factor("drug", levels = levels(my_data$treatment)))
preds <- sapply(fit$analyses, function(m) predict(m, nd, se.fit = TRUE)[c("fit", "se.fit")])
mice::pool.scalar(unlist(preds["fit", ]), unlist(preds["se.fit", ])^2, n = nrow(my_data))[c("qbar", "t")]
