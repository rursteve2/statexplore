# StatExplore 1.4.0-beta.1 — release notes (pre-release candidate)

**Candidate for independent beta-readiness qualification. This is NOT an accepted beta and NOT a stable release.**
Input: the owner's *Alpha.7 pre-beta correction directive Final Rev2* (2026-12-08, review of build 5d36ac7) with the
12 Alpha.6 failed observations. Alpha.7 remains unaccepted. Decision 42A-06: one corrected candidate, provisionally
designated beta.1, for independent qualification; the version label does not authorize beta or stable publication.
1.3.6 remains the "latest" stable download.

Registers, traceability, evidence, testing interfaces, workstream notes and the upgrade guide:
[`docs/v1.4.0-beta.1/`](v1.4.0-beta.1/). Every correction below is **fixed pending verification**; nothing is closed
by developer pass counts.

## 1. Mandatory corrections

- **EXT-A7-03 (P1) — Teaching Studio cross-project state.** After switching from project A to a new project B, A's
  result, plot, report, generated R code and graph saving stayed available. Now every transient result, code, report,
  artifact, comparison-add and export is bound to the project / data identity captured at Draw
  (`AppState.context()`) and a request generation. A switch (new, open, replacement of the same object, same file name
  with a different identity, empty project) or a data / metadata change clears the output and disables the actions
  before the editor reloads; a late completion of an earlier request is dropped (not shown, not recorded); every action
  re-checks validity whatever its button state; nothing is drawn automatically and saved results are kept. A model of
  another dataset sent to the Teaching Studio is refused; the Example Finder window closes on a switch.
- **Same defect class on other pages (PB-D01, P1, found by the mandatory audit).** On the comparison, EDA, mixed,
  screening, survey, validation, discovery and R console pages a worker result finishing after a project switch was
  shown **and saved into the new project**. All pages now clear output, disable actions and close result windows on a
  switch, and drop previous-project completions. Same-project data changes keep the existing exact-data binding of
  results (B-09). The page × state matrix is in `WS_ISO_NOTES.md`.
- **EXT-A7-01 (P2) — Teaching Studio input validation.** Held values must be finite numbers (NaN, ±Inf, Boolean,
  text refused), held categories existing levels, the confidence level a number strictly between 0 and 1, the
  moderator mode `sd` or `quantiles`; unknown or duplicate axes and unsupported renderer / format are refused. All as
  a controlled `TeachingInputError` before any R code or worker; the display shows "Not drawn: <reason>"; stored results
  are unchanged.
- **EXT-A7-02 (P2) — Example Finder diagnostics.** Uses the saved structured assumption statuses; messages are read
  clause by clause, so neutral ("Levene p = .41"), negated ("no convergence problems"), not-done and unknown messages
  are not listed as problems. A significant test is shown as "Assumption problem flagged" (not a proven violation).
- **PB-D03 (P2, pre-existing):** the model editor dropped a binary model's event category (and a multinomial
  reference), so a model shown in the Teaching Studio could be redrawn with the default event. Fixed.

## 2. Approved decisions (42A-01 … 42A-06)

- **42A-01 / 42A-03 — D-10 prediction grids completed.** On the stored-basis route: **standardized targets** (average
  of the inverse link over the analysed rows — not the inverse link of the average — with a Jacobian delta-method SE)
  for spline lm, mixed / GLMM (random effects 0, labelled not marginal), MMRM, GEE (robust), survey (design-weighted)
  and class probabilities (clm, multinom, and now clmm and mblogit); **discrete contrasts** and **slopes** (central
  differences through the stored basis, step stated) for mean classes and class probabilities; **class-specific
  contrasts** with the joint covariance in the stored class order. Mixed / MMRM / CLMM / mblogit intervals are labelled
  model-based normal-quantile (z) large-sample approximations (no Satterthwaite / Kenward–Roger, no exact
  small-sample claim); GEE robust z; no prediction interval for mixed, GEE, survey or class models. Verified against
  independent native R refits and a fresh Rscript replay. Individual refusals: `PRED-NO-ROWS` (> 20,000 analysed
  rows: rows not stored, the basis cannot be re-proven), `PRED-BUDGET` (200,000 row predictions), `PRED-MIXED-MARGINAL`
  (GLMM / CLMM population target), results without a stored basis (`PRED-MIXED` / `PRED-GEE` / `PRED-CLASS-PROB` /
  `PRED-SURVEY`; refit explicitly to create a new result), alpha.7 survey bases without row weights
  (`PRED-SURVEY-AVERAGE`). The survey standardized interval uses the design-based coefficient covariance with the
  sample's covariate rows held fixed and says so (`PRED-SURVEY-MARGIN-VARIANCE`; owner question below).
- **42A-02 — AMD validation scope.** Automated Model Discovery validation of GLMM (`lme4::glmer`), CLMM
  (`ordinal::clmm`), mmrm (including a workflow B structure comparison that could select or fix an mmrm structure,
  PB-D02) and survey designs is **deferred from v1.4**: refused before anything is split or fitted with
  `amd.validation.family.glmm`, `amd.validation.family.clmm`, `amd.validation.mmrm`, `amd.validation.survey` and one
  text (from `core/registry.py`) in the Validation tab, the Validation & Uncertainty workspace and the registry. This is
  a scope decision, not a verified result. Validation of single-level Gaussian, binary, count (with exposure), Gamma,
  ordinal and multinomial searches, Gaussian longitudinal (lme4 / nlme) and GEE searches, workflow B without mmrm and
  the fixed-candidate / whole-pipeline distinction are unchanged. Earlier validation records of workflow B searches with
  mmrm structures still open unchanged, marked as historical records of a deferred configuration. No previously
  approved eligible configuration is affected (evidence in `WS_VAL_NOTES.md`).
- **42A-04 — privacy.** The independent 16/16 mapping evidence is acknowledged; the candidate's public artifacts were
  scanned afresh (see `EVIDENCE.md`).
- **42A-05 / §4 — A7-P01 replay performance: fixed, no exception requested.** Matched benchmark on one exported
  100,000-row bundle: direct `Rscript validation_reproduce.R` took 1,869–2,118 s (alpha.7) and 1,875 s (alpha.6);
  `source()` 7.5–8.4 s. Root cause: Rscript's file-mode console re-parses an unfinished top-level expression after
  every line — quadratic in the lines of one expression, and the draw-manifest literal spans 31,424 lines. Exported
  portable scripts now begin with a 10-line base-R launcher that `source()`s the same file once when run directly
  (inert when sourced, echoed or edited). Corrected direct run: 7.77–7.89 s (median 7.81); every run 123 checks,
  0 FAIL, byte-identical check roster. The 100k-row test now passes alone in 27 s (alpha.7: 1,553 s). Seed, row
  multiplicity, tolerances, data hashes and consent checks are unchanged.
- **42A-06:** this candidate.

## 3. Testing interfaces and developer evidence

- **Acceptance kit `SX-ACC-1.4.0b1-1`:** 276 checks = the 255 alpha.7 checks unchanged (a7-1 / a6-1 / a5-1 digests
  asserted) + case B1 (21 checks, 2 measurements: Teaching Studio A→B on a real MainWindow, isolation of EDA and
  comparison, input refusals, finder, AMD deferral, D-10 standardized / contrast / slope / class contrast vs
  independent R, PRED-NO-ROWS, direct-run launcher).
- **ATA adapter 0.8.0 / `ATA-CONTRACT-1.8.0`:** 1.7.0 preserved (37 cases, 31 A3 routes, 55 anchors, historical 188
  roster) + ATA-214 (clm standardized class probabilities, contrast, slopes) and ATA-215 (Teaching Studio A→B,
  input refusals, finder; A1 + A3); runtime unchanged (pin 622b2490); legacy replay of the alpha.7 archives.
- Frozen-build results, pinned full suite and privacy scan: `docs/v1.4.0-beta.1/EVIDENCE.md`.

## Known limitations

- Physical DPI 100/125/150 %, 1536×864 logical resolution, screen reader, frozen real-display clicks, installed
  upgrade / rollback / uninstall: independent environment. Clean-machine install: owner-approved deferral. All
  developer GUI evidence is offscreen Qt with real widgets and signals.
- Reproduction bundles exported by alpha.7 or earlier stay slow when run directly with `Rscript`; use
  `Rscript -e "source('validation_reproduce.R')"`.
- On the direct-run path a syntax error now stops before anything runs, and warnings are printed once at the end.
- A Discovery search or validation run started in the previous project runs to its end for that project's in-memory
  record after a switch; it is not shown in or credited to the new project.
- Prediction refusals listed in §2; results fitted before 1.4.0-alpha.7 have no stored basis (explicit refit creates a
  new result).
- Historical typed records of schema 0.9 and older verify only on Windows x64 (decision 6 of Alpha.6).
- While the Studio page is shown, Save Project As has no keyboard shortcut (Ctrl+Shift+S saves the plot).

## Open owner decisions

1. **Survey standardized prediction variance:** accept the labelled coefficient-part design variance (covariate rows
   held fixed), or require the full predictive-margin variance (would need PSU / strata / FPC of every design row in a
   new basis version).
2. **More than 20,000 analysed rows:** keep the budget refusal, or approve storing a deterministic probe subset so
   conditional predictions become re-provable (standardized would stay refused).
3. **PB-D02:** acknowledge that refusing AMD validation of workflow B searches with mmrm structures falls under 42A-02
   (it was accepted unverified by alpha.7 code), or authorize a future mmrm validation contract.
4. **Running work after a project switch:** keep letting a previous project's Discovery search / validation run finish
   for that project's in-memory record, or cancel it automatically on a switch.
5. **Same-project data / metadata change:** results computed before the change are still accepted on result pages with
   their own data record (B-09); the Teaching Studio clears on every metadata change. Confirm, or require clearing on
   all pages.
