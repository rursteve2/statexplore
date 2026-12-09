# Beta.2 multinomial search on ill-scaled predictors (B2-STAT-D03, historical record)

`beta2_multinomial_ill_scaled.sxp` (SHA-256 `32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35`) was
written by `make_fixture.py` running the UNMODIFIED v1.4.0-beta.2 code (build tree at commit 8f8621a). Synthetic data
only (300 rows, seed 3103): outcome `y` with three unordered categories (reference = the LAST category, 3), predictors
`cost` (mean 5000, SD 100), `rate` (SD 0.01) and a noise predictor `z` (SD 1).

It holds one single-level multinomial search (main effects, 7 rows) fitted under fit rules 4 = multinomial fitting
rule 1 (nnet's own stop), and one AMD validation record of it (fixed candidate `cost + rate`, holdout 25 % + bootstrap
B = 3, seed 3). As recorded by beta.2, the rows are not at the maximum likelihood: `cost + rate + z` has a LOWER
log-likelihood (-254.659) than its nested `cost + rate` (-254.510).

`tests/test_b3_d03.py` checks that the search stays labelled history under fit rules 5 (not continued, never reused),
that its regenerated candidate script reproduces the stored row under its ORIGINAL rule (and not under rule 2), and
that the validation record replays with its own stored script, unchanged.

Privacy: scanned (all SQLite cells, raw and zlib-decompressed) for the builder's user / computer name, profile paths
and e-mail; no hits (positive control: the data file name and `sx_disc_fit_rules` were found). The only path is the
scratch build folder on the data drive.
