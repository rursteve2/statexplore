# Your analysis in R: exploratory plot (correlation)
# StatExplore result 05126d1a2018 (2026-12-17T02:12:25); generated from the recorded analysis, not from the current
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
  colClasses = c("score (pre)" = "numeric", "log(x)" = "numeric", "back`tick" = "numeric"))
stopifnot(all(c("score (pre)", "log(x)", "back`tick") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "back`tick" -> back_tick_col
names(your_data)[match(c("back`tick"), names(your_data))] <- c("back_tick_col")

# ---- Plot data ----
r <- cor(your_data[, c("score (pre)", "log(x)", "back_tick_col")], use = "pairwise.complete.obs", method = "pearson")   # each r on the rows complete on that pair
r
long <- as.data.frame(as.table(r), stringsAsFactors = FALSE); names(long) <- c("row", "col", "r")
long$row <- factor(long$row, levels = rev(c("score (pre)", "log(x)", "back_tick_col")))
long$col <- factor(long$col, levels = c("score (pre)", "log(x)", "back_tick_col"))

# ---- Plot ----
p <- ggplot(long, aes(x = col, y = row, fill = r)) + geom_tile(colour = "white") +
  geom_text(aes(label = sprintf("%.2f", r)), size = 3.2) +
  scale_fill_gradient2(limits = c(-1, 1), low = "#2166ac", mid = "white", high = "#b2182b") +
  labs(x = NULL, y = NULL, fill = "Pearson r")
p <- p + labs(title = "Correlation heatmap: score (pre), log(x), back`tick", subtitle = paste0(sum(complete.cases(your_data)), " rows are complete on every variable")) + theme_minimal()
print(p)   # ggsave("plot.png", p, width = 7, height = 4.8) saves it
