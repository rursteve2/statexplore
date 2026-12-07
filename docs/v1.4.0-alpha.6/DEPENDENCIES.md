# Dependency inventory — StatExplore 1.4.0-alpha.6

Generated from the built portable (`rlib/packages.lock.json`, build commit `80ff1bf`) and the development environment
that built it (`.venv`, Python 3.11.1). **No R or Python production dependency was added in alpha.6.** Binary SHA-256s
of the shipped files are in the release `SHA256SUMS.txt`; every bundled R file is pinned in the testing adapter's
`qa/ata_adapter/reference/runtime/Candidate_Runtime_Inventory_1.4.0-alpha.6.json` (8,844 files).

Correction to the alpha.5 inventory: it listed 144 packages; the shipped alpha.5 library (identical to alpha.6) has
157: the 144 of the Alpha.2 baseline (byte-identical) plus the 13 approved additions marked * (flexplot 0.27.0
and its dependencies, bundled since alpha.4; approval list `Approved_R_Package_Additions_1.4.0-alpha.6.csv`).

## R (R version 4.6.2 (2026-10-29 ucrt)), bundled library: 157 packages

| Package | Version |
|---|---|
| abind | 1.4-8 |
| afex | 1.5-1 |
| backports | 1.5.1 |
| base | 4.6.2 |
| bayestestR | 0.20.0 |
| boot | 1.3-32 |
| brio | 1.1.5 |
| broom | 1.0.13 |
| callr | 3.8.0 |
| car | 3.1-5 |
| carData | 3.0-6 |
| checkmate | 2.3.4 |
| class | 7.3-24 |
| cli | 3.6.6 |
| cluster | 2.1.8.3 |
| codetools | 0.2-20 |
| coin * | 1.4-6 |
| colorspace | 2.1-4 |
| compiler | 4.6.2 |
| cowplot | 1.2.0 |
| cpp11 | 0.5.5 |
| crayon | 1.5.3 |
| data.table | 1.18.6.1 |
| datasets | 4.6.2 |
| datawizard | 1.5.0 |
| DBI | 1.3.0 |
| Deriv | 4.3.6 |
| desc | 1.4.3 |
| detectseparation | 0.4.0 |
| diffobj | 0.3.10 |
| doBy | 4.7.2 |
| dplyr | 1.2.1 |
| effectsize | 1.0.3 |
| emmeans | 2.0.4 |
| estimability | 2.0.0 |
| evaluate | 1.0.5 |
| farver | 2.1.2 |
| flexplot * | 0.27.0 |
| forcats * | 1.0.1 |
| forecast | 9.0.2 |
| foreign | 0.8-92 |
| Formula | 1.2-6 |
| fracdiff | 1.5-4 |
| fs | 2.1.0 |
| geepack | 1.3.13 |
| generics | 0.1.4 |
| ggplot2 | 4.0.4 |
| ggsci * | 5.2.0 |
| glue | 1.8.1 |
| GPArotation | 2026.8-2 |
| graphics | 4.6.2 |
| grDevices | 4.6.2 |
| grid | 4.6.2 |
| gtable | 0.3.6 |
| insight | 1.7.0 |
| isoband | 0.3.0 |
| jsonlite | 2.0.0 |
| KernSmooth | 2.23-27 |
| labeling | 0.4.3 |
| lattice | 0.23-1 |
| libcoin * | 1.0-13 |
| lifecycle | 1.0.5 |
| lme4 | 2.1-0 |
| lmerTest | 3.2-1 |
| lmtest | 0.9-40 |
| lpSolveAPI | 5.5.2.0-17.15 |
| magrittr | 2.0.5 |
| MASS | 7.3-66 |
| Matrix | 1.7-6 |
| MatrixModels | 0.5-4 |
| matrixStats * | 1.5.0 |
| mclogit | 0.9.15 |
| memisc | 0.99.31.8.3 |
| methods | 4.6.2 |
| mgcv | 1.9-4 |
| minqa | 1.2.8 |
| mitools | 2.7 |
| mmrm | 0.3.19 |
| mnormt | 2.1.2 |
| modelr | 0.1.11 |
| modeltools * | 0.2-25 |
| multcomp * | 1.4-32 |
| mvtnorm | 1.4-2 |
| nlme | 3.1-171 |
| nloptr | 2.2.1 |
| nnet | 7.3-21 |
| numDeriv | 2016.8-1.1 |
| ordinal | 2026.7-26 |
| otel | 0.3.0 |
| parallel | 4.6.2 |
| parameters | 0.30.0 |
| party * | 1.3-23 |
| patchwork * | 1.3.2 |
| pbkrtest | 0.5.5 |
| performance | 0.19.0 |
| pillar | 1.11.1 |
| pkgbuild | 1.4.8 |
| pkgconfig | 2.0.3 |
| pkgload | 1.5.3 |
| plyr | 1.8.9 |
| ppcor | 1.1 |
| praise | 1.0.0 |
| processx | 3.9.0 |
| ps | 1.9.3 |
| psych | 2.6.9 |
| purrr | 1.2.2 |
| quantreg | 6.1 |
| R6 | 2.6.1 |
| rbibutils | 2.4.1 |
| RColorBrewer | 1.1-3 |
| Rcpp | 1.1.2 |
| RcppArmadillo | 15.6.2-1 |
| RcppEigen | 0.3.4.0.2 |
| Rdpack | 2.6.6 |
| reformulas | 0.4.4 |
| registry | 0.5-1 |
| reshape2 | 1.4.5 |
| rlang | 1.3.0 |
| ROI | 1.0-2 |
| ROI.plugin.lpsolve | 1.0-2 |
| rpart | 4.1.27 |
| rprojroot | 2.1.1 |
| S7 | 0.2.2 |
| sandwich * | 3.1-3 |
| scales | 1.4.0 |
| slam | 0.1-56 |
| SparseM | 1.84-2 |
| spatial | 7.3-19 |
| splines | 4.6.2 |
| stats | 4.6.2 |
| stats4 | 4.6.2 |
| stringi | 1.8.9 |
| stringr | 1.6.0 |
| strucchange * | 1.6-0 |
| survey | 4.5 |
| survival | 3.8-12 |
| tcltk | 4.6.2 |
| testthat | 3.3.2 |
| TH.data * | 1.1-5 |
| tibble | 3.3.1 |
| tidyr | 1.3.2 |
| tidyselect | 1.2.1 |
| timeDate | 4052.112 |
| TMB | 1.9.25 |
| tools | 4.6.2 |
| translations | 4.6.2 |
| ucminf | 1.2.3 |
| urca | 1.3-4 |
| utf8 | 1.2.6 |
| utils | 4.6.2 |
| vcd | 1.4-14 |
| vctrs | 0.7.3 |
| viridisLite | 0.4.3 |
| waldo | 0.6.2 |
| withr | 3.0.3 |
| yaml | 2.3.12 |
| zoo | 1.9-1 |

## Reference environment (NOT shipped; owner decision 1 reference campaign A6-MEQ-1)

Separate R library on the developer machine (`E:\sx_a6_ref\rlib`, system R 4.6.2), used only to generate
`tests/fixtures/a6/mean_equiv_power/` (manifest with package-directory SHA-256s). Reference functions:
`PowerTOST::power.TOST(method = 'exact', logscale = FALSE)`, `PowerTOST::power.noninf(logscale = FALSE)`, `PowerTOST::sampleN.TOST (cross-check)`, `TOSTER::power_t_TOST`

| Package | Version |
|---|---|
| base64enc | 0.1-6 |
| cli | 3.6.6 |
| cowplot | 1.2.0 |
| cpp11 | 0.5.5 |
| cubature | 2.1.4-1 |
| distributional | 0.9.0 |
| dplyr | 1.2.1 |
| farver | 2.1.2 |
| generics | 0.1.4 |
| ggdist | 3.3.3 |
| ggplot2 | 4.0.5 |
| glue | 1.8.1 |
| gtable | 0.3.6 |
| isoband | 0.3.0 |
| jmvcore | 28.3 |
| jsonlite | 2.0.0 |
| labeling | 0.4.3 |
| lifecycle | 1.0.5 |
| magrittr | 2.0.5 |
| mvtnorm | 1.5-0 |
| numDeriv | 2016.8-1.1 |
| pillar | 1.11.1 |
| pkgconfig | 2.0.3 |
| PowerTOST | 1.5-7 |
| purrr | 1.2.2 |
| quadprog | 1.5-8 |
| R6 | 2.6.1 |
| RColorBrewer | 1.1-3 |
| Rcpp | 1.1.2 |
| rlang | 1.3.0 |
| S7 | 1.0.0 |
| scales | 1.4.0 |
| stringi | 1.8.9 |
| stringr | 1.6.0 |
| tibble | 3.3.1 |
| tidyr | 1.3.2 |
| tidyselect | 1.2.1 |
| TOSTER | 0.8.6 |
| utf8 | 1.2.6 |
| vctrs | 0.7.3 |
| viridisLite | 0.4.3 |
| withr | 3.0.3 |

## Python runtime packages (frozen into the application)

| Package | Version |
|---|---|
| colorama | 0.4.6 |
| contourpy | 1.3.3 |
| cycler | 0.12.1 |
| et_xmlfile | 2.0.0 |
| fonttools | 4.68.0 |
| formulaic | 1.2.2 |
| interface_meta | 2.0.1 |
| kiwisolver | 1.5.1 |
| lxml | 6.1.3 |
| matplotlib | 3.11.2 |
| narwhals | 2.29.0 |
| numpy | 2.4.6 |
| openpyxl | 3.1.5 |
| packaging | 26.3 |
| pandas | 3.1.1 |
| patsy | 1.0.3 |
| pillow | 13.0.0 |
| pyarrow | 26.0.1 |
| Pygments | 2.21.0 |
| pyparsing | 3.3.3 |
| pyreadstat | 1.3.8 |
| PySide6 | 6.12.0 |
| PySide6_Addons | 6.12.0 |
| PySide6_Essentials | 6.12.0 |
| PySide6_Pdf | 6.12.0.140 |
| PySide6_WebEngine | 6.12.0.140 |
| python-dateutil | 4.0.0 |
| python-docx | 1.2.0 |
| scipy | 1.17.1 |
| shiboken6 | 6.12.0 |
| statsmodels | 0.15.0 |
| typing_extensions | 4.16.0 |
| tzdata | 2026.6 |
| wrapt | 2.5.2 |

## Build and test tools (not shipped as application features)

| Package | Version |
|---|---|
| altgraph | 0.17.5 |
| iniconfig | 2.3.1 |
| pefile | 2024.8.26 |
| pip | 26.3 |
| pluggy | 1.7.0 |
| pyflakes | 4.1.0 |
| pyinstaller | 6.22.3 |
| pyinstaller-hooks-contrib | 2026.10 |
| pytest | 9.2.0 |
| pytest-qt | 4.5.0 |
| pytest-timeout | 2.4.0 |
| pywin32-ctypes | 0.2.3 |
| setuptools | 65.5.0 |

Installer: Inno Setup (packaging/statexplore.iss). R: 4.6.2 bundled in the portable and installer (`R\`).
