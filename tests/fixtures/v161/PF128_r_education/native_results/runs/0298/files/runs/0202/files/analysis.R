# Your analysis in R: exploratory plot (missing)
# StatExplore result 5652b396e25b (2026-12-17T01:28:30); generated from the recorded analysis, not from the current
# settings.
# Status EXACT_EQUIVALENT: same data, coding, model and method as the StatExplore result; the developer tests run
# this code in a fresh R session and compare its numbers with the stored result.
# Runs in ordinary R / RStudio. Nothing here installs packages or uses the network.

# ---- Setup ----
# Packages (tested versions): ggplot2 4.0.4
# Install once if needed (type it yourself in RStudio): install.packages(c("ggplot2"))
for (pkg in c("ggplot2")) if (!requireNamespace(pkg, quietly = TRUE))
  stop("Package '", pkg, "' is not installed. Install it once (see the comment above) and run again.", call. = FALSE)
library(ggplot2)

# ---- Data ----
# your_data: the prepared analysis data of this result, analysis_data.csv (StatExplore: 'Export prepared data',
# written only with your consent). It holds the rows of the recorded analysis view, one column per variable
# below, categories written as their labels. With your own copy, keep the same columns and coding.
# Recorded view: source file basic.csv | filters: none
# All rows (pairwise / per-variable missingness).
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("score (pre)" = "numeric", "log(x)" = "numeric", "falls" = "numeric"))
stopifnot(all(c("score (pre)", "log(x)", "falls") %in% names(your_data)))   # every analysis column is present

# ---- Plot data ----
mis <- data.frame(variable = c("score (pre)", "log(x)", "falls"), percent = 100 * colMeans(is.na(your_data[, c("score (pre)", "log(x)", "falls"), drop = FALSE])))
mis$variable <- factor(mis$variable, levels = mis$variable[order(mis$percent)])
mis

# ---- Plot ----
p <- ggplot(mis, aes(x = variable, y = percent)) + geom_col(fill = "#b2182b") + coord_flip() +
  geom_text(aes(label = sprintf("%.1f%%", percent)), hjust = -0.1, size = 3) +
  scale_y_continuous(limits = c(0, 105)) + labs(x = NULL, y = "% missing")
p <- p + labs(title = "Missing data (% per variable): score (pre), log(x), falls", subtitle = paste0(nrow(your_data), " rows; missing = empty cells")) + theme_minimal()
print(p)   # ggsave("plot.png", p, width = 7, height = 4.8) saves it
