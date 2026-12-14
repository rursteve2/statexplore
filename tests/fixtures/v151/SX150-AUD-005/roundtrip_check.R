# SX150-AUD-005 native round-trip checker (v1.5.1, mcar workstream). Written independently of the app's R code.
# Inputs: the ORIGINAL synthetic data (original.csv, written by the test from its own Python lists, every column
# read as text so "01", "1", "1.0" stay what was typed) and `sx_mi_data`, the list of completed data frames the app's
# ImputationSet.r_list_script() built in this R session. For every imputation it reports, from R's own objects:
#   levels(factor), table of the factor (as text), whether every ORIGINALLY observed cell equals the original text
#   exactly, and whether every imputed cell is one of the original distinct texts.
# Usage (sourced after the app's script): sx_check(<original.csv>, <alias>, <column name>, <out.json>)
sx_check <- function(orig_csv, alias, name, out_json) {
  o <- utils::read.csv(orig_csv, colClasses = "character", na.strings = "", check.names = FALSE)[[name]]
  obs <- !is.na(o)
  distinct <- sort(unique(o[obs]))
  res <- lapply(sx_mi_data, function(d) {
    f <- d[[alias]]
    v <- as.character(f)
    list(is_factor = is.factor(f), levels = I(levels(f)), table = as.list(table(v)),
         observed_identical = isTRUE(all(v[obs] == o[obs])),
         imputed_in_levels = isTRUE(all(v[!obs] %in% distinct)), n_imputed = sum(!obs),
         original_distinct = I(distinct))
  })
  jsonlite::write_json(res, out_json, auto_unbox = TRUE, digits = I(17))
}
