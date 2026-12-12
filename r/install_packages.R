# Installs the R packages StatExplore needs into the project-local library (r/library).
# Usage (from the project root):  Rscript r/install_packages.R [phase]
args <- commandArgs(trailingOnly = TRUE)
phase <- if (length(args)) as.integer(args[[1]]) else 13L

packages <- list(
  `1` = c("jsonlite", "psych", "ggplot2"),
  `2` = c("car", "afex", "emmeans", "effectsize", "ppcor", "lmtest", "detectseparation"),
  `3` = character(),
  `4` = character(),
  `5` = c("lme4", "lmerTest", "nlme", "mmrm", "performance"),
  `6` = character(), `7` = character(), `8` = character(), `9` = character(), `10` = character(),
  # v1.1: ordinal/multinomial models, GEE, survey analysis, mosaic plots, Kenward-Roger df
  `11` = c("ordinal", "nnet", "mclogit", "geepack", "survey", "vcd", "pbkrtest"),
  # v1.4.0-alpha.4 (Visualization Studio): flexplot's CRAN dependencies; flexplot itself is installed below from a
  # pinned GitHub commit (it is not on CRAN)
  `12` = c("forcats", "patchwork", "ggsci", "party"),
  # v1.5.0: multiple imputation (mice 3.20.0, GPL (>= 2); all its Imports were already shipped)
  `13` = c("mice")
)
wanted <- unique(unlist(packages[as.character(seq_len(phase))]))

script_dir <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))))
lib <- Sys.getenv("STATEXPLORE_R_LIB", file.path(script_dir, "library"))
dir.create(lib, recursive = TRUE, showWarnings = FALSE)
.libPaths(c(lib, .libPaths()))

missing <- wanted[!vapply(wanted, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) {
  message("Installing: ", paste(missing, collapse = ", "), " into ", lib)
  install.packages(missing, lib = lib, repos = "https://cloud.r-project.org", type = "binary")
}
for (p in wanted) message(sprintf("%-10s %s", p, as.character(utils::packageVersion(p, lib.loc = .libPaths()))))

# flexplot 0.27.0, GitHub dustinfife/flexplot commit 15aae1b8bcf2440d8254377e947f0ba8a2e6168c (GPL-2, pure R).
# Source tarball SHA-256 67545700561ef48e9c9c9692d30b34698b345d2dffd7e8ee7ff5aa6286f562ad.
if (phase >= 12 && !requireNamespace("flexplot", quietly = TRUE)) {
  sha <- "15aae1b8bcf2440d8254377e947f0ba8a2e6168c"
  tgz <- file.path(tempdir(), paste0("flexplot_", sha, ".tar.gz"))
  download.file(paste0("https://codeload.github.com/dustinfife/flexplot/tar.gz/", sha), tgz, mode = "wb")
  got <- tolower(system2("certutil", c("-hashfile", shQuote(tgz), "SHA256"), stdout = TRUE)[2])
  if (!identical(gsub(" ", "", got), "67545700561ef48e9c9c9692d30b34698b345d2dffd7e8ee7ff5aa6286f562ad"))
    stop("flexplot tarball checksum mismatch")
  install.packages(tgz, lib = lib, repos = NULL, type = "source", INSTALL_opts = c("--no-docs", "--no-test-load"))
}
