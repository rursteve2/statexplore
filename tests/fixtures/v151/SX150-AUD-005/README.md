# SX150-AUD-005 — category identity of numeric-looking text levels (v1.5.1, mcar)

The data are inline in `tests/test_v151_mcar_category.py` (synthetic, deterministic lists: text levels "01", "1",
"1.0", "1e0", " 1", "001"). Expected counts / proportions are computed in the test from those lists (closed form).

`roundtrip_check.R`: independent native checker for the data sent to mice and handed back to R. It reads the
ORIGINAL data as text (`colClasses = "character"`) and, for every completed data frame that the app's
`ImputationSet.r_list_script()` built in the same R session, reports the factor levels, the table, whether every
originally observed cell equals the original text exactly and whether every imputed cell is one of the original
distinct texts. The test runs a real mice imputation (polyreg) through the app's R worker first.
