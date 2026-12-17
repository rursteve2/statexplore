# PF128 - R education (T04 / T05): fresh native Rscript runs of the shipped educational code

Appended in Permanent Fixtures v0.19.0 (StatExplore v1.6.1, owner decision OWN-161-01 "practical fill"). PF v0.18.0
listed PF128 as ABSENT (OWN-160-25): the fresh-Rscript verification ran inside the source suite but no campaign folder
archived it. This folder archives one complete fresh run.

## What was run

`run_pf128.py` runs the education-code source tests of the v1.6.1 tree (list in the script: `test_v150_rcode_*`,
`test_v160_prefreeze_educode`, `test_v160_{efa,long,med,mixed,power,rel}_educode`, `test_v160_agree_integration`,
`test_v160_mi_gui`, `test_v160_mi_contrasts_gui`) with an archiving plugin. These tests generate "Your analysis in R"
from the PRODUCTION result (`export.edu_code.for_result` / the route builders), export it with consent through
`export.edu_data.export` (the GUI's function), run it in a FRESH ordinary `Rscript --vanilla` with only the pinned
library, and compare the R numbers with the stored result under their predeclared tolerances (each test's docstring;
`contract.json`). The plugin changes nothing in the tests: it copies every Rscript run (command, return code, verbatim
stdout / stderr, wall time, the run folder after the run: generated script, exported data, probe output) and records
which educational-code routes each test built.

Data: the seeded synthetic datasets of those tests (V15-PF15 generators `tests/v150_rcode_data.py` and the per-test
generators) - "its PF dataset" for every route is the dataset its source test uses.

## Files

| File | Content |
|---|---|
| `run_pf128.py` | the campaign runner (pytest + archiving plugin) |
| `contract.json` | routes, data, tiers, environment, warning policy |
| `native_results/SUMMARY.md` | counts: tests by outcome, Rscript runs by return code, route coverage, R / package versions |
| `native_results/runs/<nnnn>/` | one folder per fresh Rscript run (`run.json`, `stdout.txt`, `stderr.txt`, `files/`) |
| `native_results/runs.csv`, `tests.csv` | run index; per test: outcome, number of runs, routes built |
| `native_results/coverage.csv` | every route of `export.edu_code_routes.routes()`: status and whether a fresh native run exists |
| `native_results/junit.xml` | pytest's verdict per test (the comparison with the stored result is the test's assertion) |
| `native_results/environment.json` | R version, versions of every package the archived scripts load, Python, duration |
| `SHA256SUMS.txt` | file digests |

## Result of the archived run (2026-12-17, v1.6.1 tree)

- pytest: 344 passed, 1 skipped (the declared V150-REV-06 superseded test); 8.5 min.
- 298 Rscript runs archived: 297 runs of the tests + run 0298 = the runner's own package-version query (recorded by
  the same hook; listed under the last test in runs.csv). 295 return code 0; 3 non-zero BY DESIGN (adverse tests asserting a clear
  failure: missing input file, changed coding / rows, missing package with install instructions).
- Route coverage: 113 shipped routes (status not NOT_AVAILABLE), every one with at least one fresh native run in the
  suite (GAP 0); 5 NOT_AVAILABLE routes ship no code (owner decisions OWN-160-10).
- R 4.6.2; package versions in `native_results/environment.json` (irr / irrCAC are reported "not installed" in the
  application libraries: the generated code names them only in comments, e.g. "equivalent: irr::kappam.fleiss(X)
  (irr from CRAN)"; the shipped code does not load them).

Paths in the archive are sanitized (`<TMP>`, `<REPO>`, `<user>`). Results: see `native_results/SUMMARY.md`; the
route GAPs (shipped routes without a fresh native run in the suite) are itemised in
`docs/v1.6.1/PF019_ALTERNATIVE_EVIDENCE_REQUEST.md` of the repository.

## Rerun

    python tests/fixtures/v161/PF128_r_education/run_pf128.py --out <empty folder>   (application venv, repo root)
