# pool2 — oracle for SX151-POOL-F1 (deep t / F tails)

`expected.json` is produced by `gen_expected.R` (R 4.6.2, base `pt` / `pf` with `lower.tail = FALSE, log.p = TRUE`,
written with `jsonlite::toJSON(digits = NA)`, i.e. 15 significant digits). No randomness and no application code:
the grid (t: 15 z x 15 df; F: 9 x x 9 (d1, d2)) is defined in the R script itself. Regenerate with
`Rscript gen_expected.R expected.json` (jsonlite from the shared R library).
