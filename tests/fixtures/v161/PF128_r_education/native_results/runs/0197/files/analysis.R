# Your analysis in R: exploratory plot (ordinal_dist)
# StatExplore result a886384584d5 (2026-12-17T02:12:19); generated from the recorded analysis, not from the current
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
  colClasses = c("rating" = "character", "grp:a" = "character"))
stopifnot(all(c("rating", "grp:a") %in% names(your_data)))   # every analysis column is present
# Categories in the order StatExplore used (the first level is the reference category):
your_data$rating <- factor(your_data$rating, levels = c("1", "2", "3", "4"))
your_data$`grp:a` <- factor(your_data$`grp:a`, levels = c("control", "therapy \u00e9"))
# Missing data: complete cases on the analysis variables (listwise deletion), unused categories dropped
your_data <- droplevels(na.omit(your_data[, c("rating", "grp:a"), drop = FALSE]))

# ---- Plot data ----
your_data[["rating"]] <- factor(as.character(your_data[["rating"]]), levels = c("1", "2", "3", "4"))   # category order
your_data[["grp:a"]] <- factor(as.character(your_data[["grp:a"]]), levels = c("control", "therapy \u00e9"))
cnt <- as.data.frame(table(x = your_data[["rating"]], g = your_data[["grp:a"]]), responseName = "n")
tot <- ave(cnt$n, cnt$g, FUN = sum)
cnt$percent <- ifelse(tot > 0, 100 * cnt$n / tot, 0)   # percent within each group
cnt   # the plotted counts

# ---- Plot ----
p <- ggplot(cnt, aes(x = g, y = percent, fill = x)) +
  geom_col(position = position_stack(reverse = TRUE), colour = "white") +
  geom_text(aes(label = ifelse(percent >= 5, sprintf("%.0f%%", percent), "")),
    position = position_stack(vjust = 0.5, reverse = TRUE), size = 3) +
  scale_fill_brewer(palette = "RdYlBu", direction = 1) + coord_flip() +
  labs(x = "grp:a", y = "% of valid responses", fill = "rating")
p <- p + labs(title = "Ordinal response distribution: rating by grp:a", subtitle = paste0("n = ", nrow(your_data), " complete cases")) + theme_minimal()
print(p)   # ggsave("plot.png", p, width = 7, height = 4.8) saves it
