# Workstream infra (v170/infra) — notes

Branch `v170/infra` from dev/v170 9ac9f00b; worktree <drive>/sx7_infra. API for later workstreams: `SEM_API.md`.

## Done
1. **R packages (OWN-170-05).** lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8 installed from the archived v1.6.0
   copies (<v1.6.0 work folder>/rpkg_archive, SHA256SUMS verified OK) and semTools 0.5-10 (latest CRAN Windows binary for R
   4.6, built R 4.6.2, downloaded once to <v1.7.0 work folder>/rpkg_archive_v170 with SHA256SUMS.txt) into
   <v1.7.0 work folder>/rlib_v170 with the app's R 4.6.2. semTools needs lavaan (>= 0.7-2), methods, graphics, pbivnorm,
   stats, utils: nothing else was missing (mnormt, numDeriv in r/library; MASS recommended). Lock
   `r/packages_v170_additions.lock.json` (versions, SHA-256 of the binary zips, license GPL (>= 2), source).
   THIRD-PARTY-NOTICES.md: one row for the four packages with CRAN source links (the v1.6.0 GLMMadaptive precedent
   added no row — it relied on the generic "R packages" row and docs/v1.6.0/binding/PACKAGE_REGISTER.csv; v1.7.0 lists
   them explicitly as the brief asks).
   Wiring: `locate.ADDITION_LIBRARIES` (v160, v170) / `r_library_extras()`; `r_libs_env` puts both on R_LIBS (worker
   and package-manager Rscript); package-manager inventory counts both as core; `packaging/build.py` merges both into
   rlib/ (each checked against rlib as merged so far) and lists both for the regenerated bundle lock; frozen self-test
   (`--selftest --full`) fits a CFA and loads semTools. `STATEXPLORE_R_LIB_EXTRA` now accepts an os.pathsep list (a
   single path keeps its v1.6.0 meaning). Not changed: worker.R, r/packages.lock.json, the v1.6.0 lock, the v1.6.0
   acceptance-kit case V16 runtime (`cases_v160._runtime`, GLMMadaptive only), historical FQ16x runners.
2. **Model definition** `src/statexplore/analysis/sem/` (model, syntax, binding, estimators, refusals).
3. **Preflight** (preflight.py): analysis N + reasons, per-group counts, missing patterns, zero variance, duplicate
   columns, non-PD covariance, empty ordered categories, reverse-scored mapping, case rows.
4. **Engine** (engine.py): lavaan::sem through RSession (isolated worker request, recorded script = data load +
   body), output-block registry, typed contract `sx-sem-result/1`, sample cross-check against lavaan's case.idx.
   Routes exercised: continuous ML CFA (continuous.csv, 2 correlated factors), multigroup FIML / listwise
   (missing.csv), WLSMV ordered multigroup (ordinal.csv), observed paths with := effects (paths.csv).
5. **Invalidation + persistence** (state.py; core/project.py format 5 `PROJECT_VERSION_V170`, meta "v170";
   exporters.export refuses stale SEM results).
6. **Tests** tests/test_v170_sem_infra.py (88 tests). Fixture copies tests/fixtures/v170/inputs/ (6 CSVs,
   byte-identical, SHA256SUMS; `.gitattributes` `-text` so line endings can never change).
7. Docs: SEM_API.md, this file.

## Successor edit to an inherited test
- `tests/test_v160_infra_d01.py::test_D01_unreadable_or_edited_lineage_refuses_project`: the "newer format" probe
  writes version 6 instead of 5 (format 5 is now readable) — accepted-version set grows by one; nothing else changed.

## Tests run (targeted, Windows venv, R 4.6.2)
- `t_infra final`: test_v170_sem_infra.py + inherited test_v160_infra_d01, test_backward_compat, test_f140_iso,
  test_w1_01_contracts, test_v160_infra_x04, test_v150_rcode_static, test_v160_integ2_rrepro: **302 passed, 6
  skipped** (inherited parametric skips "mu exists only for the one-sample test"); log
  <temp>/infra\final_tests.log.
- `python -m statexplore --selftest --full` (source run): OK, incl. "CFA (lavaan 0.7.4, semTools 0.5.10): ok";
  log <temp>/infra\selftest.log.
- Exact replay: the recorded script rerun in a fresh `Rscript --vanilla` gives bit-identical estimates and SEs.

## Design decisions (for review)
- SEM refusal ids live in `analysis/sem/refusals.py`, not in the v1.6.0 `extensions` REFUSALS hook (that hook feeds
  the frozen v1.6.0 ROUTE_ROSTER / capability register tests). A v1.7.0 register can be generated from
  `refusals.definitions()` by integ.
- Labels / factor names are mapped to `sx_l<i>` / `sx_f<i>`; observed variables to their dataset alias; lavaan never
  sees user text. Syntax dialect = lavaan syntax plus back-quoted names.
- treat_continuous is the explicit acknowledgement for analysing ordinal / binary / numeric-nominal codes as
  continuous (applied as an analysis-specific treatment; project data unchanged).
- Product terms and factors used as "labels" are refused at parse; a dataset variable used as a label is refused at
  bind (ambiguous). Zero variance within a group also reports the resulting non-PD covariance (both blockers listed).
- lavaan defaults (meanstructure, fixed.x, information) are left at lavaan's choice and recorded in
  `lavaan_options`; B may decide to pin them explicitly (that changes no model hash).

## Open items / for later workstreams
- Not done here (by brief scope): fit indices beyond the basic block, MI, residuals, R², standardized SE choice (B);
  bootstrap with counts (C); reliability/AVE/HTMT and the invariance sequence (D); GUI builder/diagram/results and
  wiring of `SemSlot` into AppState, autosave, compare views (GUI); EFA → CFA copy and the "same cases used for
  exploration and confirmation" warning (needs the EFA result's case rows: compare with `preflight.rows_sha256`).
- Educational R script route for SEM (EDU_CODE_ROUTES) + `writer.TESTED` entries for lavaan/semTools need the
  documented successor edit of test_v150_rcode_static R05 (reads the v170 lock).
- A v1.7.0 suite-of-record runner must set `STATEXPLORE_R_LIB_EXTRA` to BOTH additions libraries (pathsep list) or
  leave it unset; FQ163's `--extra-lib` (single path) would drop lavaan.
- Frozen build not run here (packaging/build.py change covered by the merge test and source review only).

## Owner questions
- None blocking. Confirm that listing lavaan/pbivnorm/quadprog/semTools explicitly in THIRD-PARTY-NOTICES.md (beyond
  the generic R packages row) is wanted in the release notices.
