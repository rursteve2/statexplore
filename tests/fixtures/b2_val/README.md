# Beta.1 multinomial bootstrap validation fixture (BETA1-AUD-05, historical record)

`beta1_multinomial_bootstrap_validation.sxp` (SHA-256 `921a0ab2e1888f08e8b1b26329a8693aa07afb6901f96d86c00a7cbb3f887651`)
was written by `make_fixture.py` running the UNMODIFIED v1.4.0-beta.1 code (build tree at commit c311f9b, reported
version `1.4.0-beta.1`). Synthetic data only (240 rows, seed 5205).

It holds one single-level multinomial AMD search (outcome `y` with three unordered categories, reference = the first
category; candidates `x`, `g`, `z`, main effects) and the one AMD validation record the beta.1 code produced for it:
whole pipeline, p rule, rows target, holdout 25 % + bootstrap B = 4, seed 7, status COMPLETE.

As recorded by beta.1 (the defect BETA1-AUD-05): validation record schema 2, no coefficient-estimand declaration, every
fitted bootstrap draw `n_coef = 0`, an empty estimand table, and a stored reproduction script whose coefficient-identity
check passes over zero records. `tests/test_b2_val.py` checks that the record still opens and replays unchanged, is
labelled as a historical record whose coefficient estimands were unavailable but undisclosed, is exported with the
schema-1 evidence columns its stored script declares, and is never rewritten.

Privacy: scanned (all SQLite cells, raw and zlib-decompressed) for the builder's user / computer name, profile paths
and e-mail; no hits (positive control: the data file name and R helper names were found).
