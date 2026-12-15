# PF127_amd_teaching (v1.6.0, integration round 3, Structured Model Discovery worked example)

Worked example ex.V01 (lesson method.V01; route `discovery.amd16.run_search`, workstream V) on the byte-pinned dataset
`../PF127_long_teaching/data/ds.hip_mobility.csv` (generator `teaching_library.datasets_long._mobility`, seed 160602;
no new dataset). Synthetic data only.

| File | How produced |
|---|---|
| `examples_reference.R` | written from the candidate definitions (four lme4 formulas: linear / piecewise growth with a knot at 4 weeks x random intercept / random intercept + correlated linear slope; ML; AIC / BIC from logLik and its df; rule smallest AIC, ties -> lower index); not from StatExplore's generated scripts |
| `examples_expected.json` | `Rscript --vanilla examples_reference.R <fixture>/../PF127_long_teaching/data/ds.hip_mobility.csv <repo>/r/library > examples_expected.json` (R 4.6.2, pinned library), run BEFORE any app run of ex.V01; SHA-256 8c033a5d7739da2dd25f373c863be834c4bbb0edde9d3da0f007437fd34a6d1d; a second fresh run reproduced it byte for byte |

Order of work: reference script written and run; its entry appended to the package file
`teaching_library/data/examples_expected.json` (existing bytes and CRLF kept, comma after the previous last entry);
tolerance declared in `teaching_library/examples_amd.py` (relative 1e-6 for logLik / AIC / BIC: the objective tier of the
V01 search tests; parameter counts, n and the selected index exact); only then was the example run through the
production route (`tests/test_v150_teach_examples.py::test_T06_V15_PF14_worked_example_matches_native_R[ex.V01]`).
Reference result: candidate 4 (piecewise growth, random intercept + slope) selected, AIC 36.3 below the next candidate.
