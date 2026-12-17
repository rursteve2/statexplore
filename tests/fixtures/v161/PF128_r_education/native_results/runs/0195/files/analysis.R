# Your analysis in R: exploratory plot (bar_clustered)
# StatExplore result b60b3c229875 (2026-12-17T01:28:20); generated from the recorded analysis, not from the current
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
# Complete cases on the plotted variables.
data_file <- "analysis_data.csv"   # relative path: keep the file next to this script (or set your working directory)
if (!file.exists(data_file)) stop("Data file not found: ", data_file, ". Export the prepared data from ",
  "StatExplore (with your consent) next to this script, or point data_file to your own copy.", call. = FALSE)
your_data <- read.csv(data_file, check.names = FALSE, na.strings = "", fileEncoding = "UTF-8",
  colClasses = c("Gr\u00f6\u00dfe" = "character", "grp:a" = "character"))
stopifnot(all(c("Gr\u00f6\u00dfe", "grp:a") %in% names(your_data)))   # every analysis column is present
# Names that cannot be written literally in R code get a simple alias (original name -> R column):
#   "Gr\u00f6\u00dfe" -> groe_col
names(your_data)[match(c("Gr\u00f6\u00dfe"), names(your_data))] <- c("groe_col")
# Categories in the order StatExplore used (the first level is the reference category):
your_data$groe_col <- factor(your_data$groe_col, levels = c("large", "medium", "small"))
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("groe_col", "grp:a"), drop = FALSE]))

# ---- Plot data ----
your_data[["groe_col"]] <- factor(as.character(your_data[["groe_col"]]), levels = c("large", "medium", "small"))   # category order
your_data[["grp:a"]] <- factor(as.character(your_data[["grp:a"]]), levels = c("control", "therapy \u00e9"))
cnt <- as.data.frame(table(x = your_data[["groe_col"]], g = your_data[["grp:a"]]), responseName = "n")
tot <- ave(cnt$n, cnt$g, FUN = sum)
cnt$percent <- ifelse(tot > 0, 100 * cnt$n / tot, 0)   # percent within each group
cnt   # the plotted counts

# ---- Plot ----
p <- ggplot(cnt, aes(x = x, y = n, fill = g)) + geom_col(position = position_dodge()) +
  labs(x = "groe_col", y = "Count", fill = "grp:a")
p <- p + labs(title = "Clustered bar chart (by group): Gr\u00f6\u00dfe by grp:a", subtitle = paste0("n = ", nrow(your_data), " complete cases")) + theme_minimal()
print(p)   # ggsave("plot.png", p, width = 7, height = 4.8) saves it
