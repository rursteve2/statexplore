# StatExplore 1.4.0-alpha.6 — release notes (pre-release)

**Date:** 2026-12-07. **Scope:** the consolidated correction of Alpha.5 requested by the external review of build
`8d0a0c6` (Alpha.5 consolidated correction directive, rev 1, 2026-12-05), including the five owner decisions approved
on 2026-12-05.

**Status:** developer pre-release for independent qualification. The developer ran unit, build and smoke tests; see
[`docs/v1.4.0-alpha.6/EVIDENCE.md`](v1.4.0-alpha.6/EVIDENCE.md). Alpha.5 is not accepted; beta, stable publication and
W3 are not authorized. The last stable release is 1.3.6.

**Deliverables** (in [`docs/v1.4.0-alpha.6/`](v1.4.0-alpha.6/)):
- **Defect register** `defect_register_v1.4.0-alpha.6.csv`: 245 records. All 231 alpha.5 records are carried forward,
  plus the 8 external IDs alpha.5 lacked (EXT-A4-21, EXT-A5-01..07; 36 external IDs in all) and 6 development /
  integration records. Every record has an `alpha6_category` (fixed pending verification, known open, suspected,
  coverage gap, unsupported by approved contract, approved owner decision) and an `alpha6_rationale`. Overlapping IDs
  are linked; none were merged or deleted.
- **Capability matrix** `capability_register_v1.4.0-alpha.6.csv`, with refused configurations and their stable
  capability identifiers.
- **Testing interfaces** `TESTING_INTERFACES.md` (ATA adapter 0.6.0, acceptance kit `SX-ACC-1.4.0a6-1`).
- **Install / upgrade / rollback** `UPGRADE_AND_ROLLBACK.md` (isolated profiles, copied projects).
- **Evidence** `EVIDENCE.md`; **dependencies** `DEPENDENCIES.md`; per-workstream notes `WS_A..F_NOTES.md`.

Every correction has a developer regression test named after its ID. Its status is `CORRECTED_PENDING_VERIFICATION`
until your independent verification.

## 1. Data, model and result identity

- **EXT-A4-07 (P1, reopened):** "verified" now requires every identity to be present and exact.
  - `core/binding.verify_result` returns `unverifiable` when the script fingerprint is missing (alpha.5 said verified),
    when the analysed n is missing, or when a binding lacks rows, data identity or script hash.
  - New `sample_metadata()` / `verify_result(sample=...)`: n, row fingerprint, fit identity, data content/view identity
    and partition.
  - Export refuses a mismatch; the runnable bundle refuses a missing script hash. AMD *Visualize Model* reuses a stored
    analysis only when it is verified; otherwise it offers a new fit.
  - The Studio (drawing, Compare models, prediction grids and the direct table helper) requires the same, plus the
    verified validation partition (A6-I03). Historical results still load and display; they are not drawn.
- **EXT-A5-03:** the typed record schema is now `sx-typed-result/0.10-provisional` (pinned per-kind layout
  fingerprints). The two genuine 0.9 layouts are read by one exact rule; inconsistent layouts are refused. Genuine
  fixtures from real fits are committed. Historical records are unchanged.
- **EXT-A5-01 (and REQ-08):** Compare models requires the same data content and view, rows, response coding,
  estimand, grid, scale and interval level. Same row numbers on different data are refused, never overlaid. Comparison
  now also covers t-test estimates (Welch vs pooled) and one-factor group means.
- **Cross-platform typed records (§5):** the cause of the 48/135 refusals on Linux is last-bit differences of the C
  library's `log10` / `atanh`. From schema 0.10 these values are computed with Python `decimal` (same bits on every
  platform). Records of 0.9 and older still verify only on Windows x64 (known open, A6-XPLAT). No tolerance was added.

## 2. Statistical validity of plots, grids and splits

- **EXT-A3-03:** stored plot estimates, CI/PI bounds, interval status, actual exposure values and fit identity are
  re-verified. Covariance must be finite, symmetric and PSD within a derived roundoff tolerance; a materially negative
  derived variance is refused, not clamped; changed or missing intervals and a tenfold exposure change are refused.
  Legacy band withholding is unchanged. *Consequence:* multi-predictor Poisson/NB2 results with exposure fitted before
  alpha.6 are no longer drawn (their exposure values cannot be verified).
- **EXT-A4-01:** drawn layers must form an exact, complete roster (layer, series, facet, position, interval pairing,
  declared nullability), for ggplot2 and base R.
- **EXT-A5-02 (and REQ-10):** prediction-grid requests are validated before R (non-finite or overflowing contrast end
  points, order, cardinality, settings, exposure). Every R output is checked against an independent Python
  recomputation, so reproducing the stored band no longer validates an edited grid. Eligible scope now includes
  several predictors, factors, raw polynomials and interactions, conditional and standardized targets, factor
  contrasts, slopes and exposure, for identity/log/logit links. Mixed/GEE, class probabilities, splines, survey, other
  links and prediction intervals are refused with `PRED-*` capability ids.
- **EXT-A4-21:** new verifier `discovery/partition.py` with stable check ids. It checks planned rosters and the rows R
  actually used per part (training-only fitting, prediction only on test rows, selection on training rows), bootstrap
  multiplicities and failed-fold accounting, for AMD validation and the Validation workspace. No fitted leakage was
  found. It exposed two pre-existing defects:
  - **A6-D02 (P2):** a row without a planned fold was silently in every training part of an unordered split.
  - **A6-D01 (P3):** a forecast with rows lacking a time value planned a part R never ran.

## 3. Reporting, teaching and Research Design

- **EXT-A5-04:** ANOVA results report each group's analysed n, observed mean, SD, SE and t CI, computed in R from the
  analysed complete cases (one-way, factorial per factor and cell, ANCOVA), shown first and exported (xlsx sheet, docx
  section, report). They are labelled as raw descriptives, distinct from EMMs and model SEs. Welch ANOVA's group table
  gains SE and CI columns after its frozen columns. Frozen ATA table inventories are unchanged.
- **Reporting refinements:** effect-table definitions, interval methods and "not available" reasons move into numbered
  notes on screen (full text kept in xlsx/docx). Primary results come first. Linear-regression interpretation now
  summarizes the overall model, then every predictor in model order with direction and CI, then limitations (no
  significance ranking). Key facts gain an "Overall model test" line.
- **EXT-A3-07:** every Research Design path (validate, solve n, MDE, power, report, R code) refuses Booleans, text,
  fractional dimensions, non-finite numbers and huge integers (10**400) with a message, before any engine runs.

## 4. The five owner decisions (2026-12-05)

1. **Mean equivalence (TOST) and noninferiority power:** one-sample, paired and pooled two-group designs. TOST power is
   the joint rejection probability (Owen's Q form), noninferiority the fixed-direction shifted-null noncentral t.
   Minimal n is the first n reaching the target, with the preceding n verified below it. Impossible targets and
   unsupported designs are refused. R replay code with a self-check is generated.
   - **External reference campaign A6-MEQ-1** (`tests/fixtures/a6/mean_equiv_power/`): PowerTOST 1.5-7 and TOSTER
     0.8.6 from CRAN in a separate library (not bundled; no new production dependency); 1,640 TOST rows, 2,160
     noninferiority rows, 19 minimal-n specifications. Maximum deviation 4.2e-10 (TOST) and 5.9e-13 (noninferiority);
     19/19 minimal n agree. Negative controls (product of marginal powers; unscaled paired SD) fail by >1000x.
     Caveat: TOSTER reuses PowerTOST's Owen's Q code, so the two packages form one algorithmic lineage; StatExplore's
     integration is independent of it.
2. **AUD23-04 privacy:** `tests/fixtures/v1_0_project.sxp` is replaced by its sanitized derivative; the nested v1.3.6
   acceptance zip by `…033106.public-1.zip` (structure, names, order and numbers kept; internal checksums updated; a
   note member maps each changed member's original and new hash). See
   `docs/v1.3.6/acceptance/PUBLIC_DERIVATIVE_NOTE.md`. Originals are kept privately; history is not rewritten.
3. **C56 survey rank teaching:** versioned supplement `TRL-rev1-S1`; the Teaching Library rev1 hash is unchanged. Two
   groups: mean rank-score contrast (comparison minus reference), design t, df = degf(design) − 1, two-sided, no CI.
   Three or more: F = Chisq/(k − 1) on (k − 1, degf(design) − k + 1). Unsupported pairing, unordered outcomes and
   JKn/Fay are refused. The rank route stores a typed record (`values.rank_test`) with capability ids.
4. **Centred polynomial time (AUD19-04):** the default for new, non-transferred quadratic fits on the Mixed page.
   API, stored, historical and transferred specifications keep their recorded value (raw by default); centring a
   transfer shows as a lineage modification.
5. **Proportion MDE (REQ-12):** at least 5 expected events and 5 non-events in every group at both the null and the
   alternative (eligibility heuristic only). Actual counts, the normal-approximation warning, the direction and the
   calibration statement (not a guarantee) are shown; outside the domain the MDE is refused. Alpha.5 missed the
   group-2 null cell; that case is now refused.

## 5. Approved functionality completed

- **REQ-01:** exposure offsets in AMD Poisson / NB2 / quasi-Poisson searches (positive and finite; missing values
  refused, never imputed), transferred exactly to the full analysis (identity verified). Exposure for Gamma, Gaussian
  and longitudinal searches is refused.
- **REQ-02 / REQ-03:** preserved; existing suites pass.
- **REQ-04:** typed survey rank record; refusals carry capability ids; checked against `survey::svyranktest` in a fresh
  R session (Taylor and replicate designs, 2 and 3 groups, all score types).
- **REQ-05:** verified splits and failed-fold accounting. Refused with stable ids: `amd.validation.family.ordinal`,
  `.multinomial`, `.glmm`, `.clmm`, `amd.validation.mmrm`, `amd.validation.survey`, and the quasi/GEE/per-model AIC and
  p-structure rules.
- **REQ-06:** Studio recents and favourites now persist (drawing marks the project as changed) and stay per project;
  the list choice is remembered.
- **REQ-07:** raw flexplot routes verified. Fitted flexplot is refused per class, now also in the render/export API
  (A6-I01). ggplot2 / base draw the verified payload.
- **REQ-09:** view-only zoom, pan and tooltips; tooltips are switched off when the drawn layers fail verification.
- **REQ-11:** survey and validation Studio summaries are bound to the sample identity and the verified partition, and
  labelled as per-row values or metrics.

## 6. GUI, reliability and installation

- **EXT-A5-05:** responsive layout on 12 pages (shared `PanelSplit`): collapsible list and options panes, a result
  pane that keeps at least 360 px, View and Go menus, toggles (Ctrl+B navigation, Ctrl+Shift+O options,
  Ctrl+Shift+M expand results), wrapping action rows and word-boundary wrapping. The window minimum is 1070×572. At
  1536×864 the Analysis Builder result pane grows from 372 to 556 px; nothing is clipped at 1280×720 or 1366×768.
- **EXT-A5-06:** confirmed as a product limit (Windows `LongPathsEnabled` = 0), not only the harness. Exports now
  refuse a destination whose files would exceed the path limit before writing anything, with the needed length and
  the longest usable folder. Machine policy is not changed. The self-test prints destination and path lengths.
- **Isolated profiles:** `--profile <dir>` or `STATEXPLORE_PROFILE_DIR` keeps settings, recovery copies, snapshots,
  the R user library and the log in one folder (see `UPGRADE_AND_ROLLBACK.md`). Without it nothing changes.
- **Setup:** an upgrade now replaces the bundled `_internal`, `R` and `rlib` folders completely.

## 7. Testing interfaces

- **EXT-A5-07:** ATA adapter 0.6.0 with new contract `ATA-CONTRACT-1.6.0` for candidate 1.4.0-alpha.6.
  - `--candidate-runtime` checks a hash-pinned candidate inventory (157 packages, 8,844 files, R identity) against
    the unchanged Alpha.2 anchors and historical locks plus an explicit list of 13 approved additions (flexplot 0.27.0
    and its dependencies). Any unapproved, missing, changed or extra file fails.
  - New cases ATA-207/208 (flexplot raw routes and fitted refusal) and ATA-209 (strict binding).
  - Real-page routes for ATA-201..205 and 207..209; ATA-206 is scored through the API only.
- **Acceptance kit `SX-ACC-1.4.0a6-1`:** 232 mandatory checks (the 209 earlier checks unchanged, digest-pinned, plus
  case A6 with 23 checks for the alpha.6 corrections) and the same 10 measurements. Case A6 uses real R fits on
  generated synthetic data and takes about 20 s.

## Known limitations

- Ordinal / multinomial AMD validation metrics and survey-aware, GLMM and CLMM validation are refused (owner scope
  question below).
- Repeated-measures and mixed ANOVA have no observed cell descriptives (coverage gap).
- Historical typed records (0.9 and older) verify only on Windows x64.
- Fitted flexplot remains refused. Different-data comparisons are refused rather than shown side by side.
- Real-display GUI, physical DPI (100/125/150 %), screen readers, the installed upgrade on the owner's computer, the
  frozen ATA pilot on the owner's machine, stress and performance are for independent qualification. Clean-machine
  installation is an owner-approved deferral.

## Open owner decisions

1. AMD validation for ordinal / multinomial outcomes, survey designs, GLMM / CLMM: confirm refusal, or schedule them
   as required configurations.
2. Exposure for Gamma and for longitudinal count searches: confirm refusal.
3. Prediction grids (REQ-10): confirm mixed/GEE, class probabilities, splines, survey-weighted predictions and
   prediction intervals stay unsupported; and whether standardized predictions should average with each row's own
   exposure (currently the stated exposure).
4. Fitted flexplot: keep refused, or authorize an explicitly labelled refit mode.
5. Different-data comparisons: approve or decline a labelled side-by-side view.
6. Historical typed records on non-Windows platforms: accept Windows x64 as the supported scope.
7. AUD23-04: confirm the second user-folder name found and replaced in the nested case-57 project of the v1.3.6
   acceptance zip.
8. Drawing a Studio plot now marks the project as changed (so recents persist): confirm.
