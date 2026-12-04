# StatExplore 1.4.0-alpha.5 — release notes (pre-release)

**Date:** 2026-12-03. **Scope:** the consolidated correction of Alpha.4 requested by the external review of build
`38c1dfe` (Alpha.4 consolidated correction directive, rev 1). The directive held Alpha.4 acceptance and authorized
corrective development. It also asked for the approved A–D functionality to be completed, and for the eight approved
Alpha.3 decisions to be implemented in full.

**Status:** developer pre-release for independent verification. The developer ran unit, build and smoke tests; see
[`docs/v1.4.0-alpha.5/EVIDENCE.md`](v1.4.0-alpha.5/EVIDENCE.md). This is not a stable release. W3 qualification and
stable publication are not authorized. The last stable release is 1.3.6.

**Deliverables** (in [`docs/v1.4.0-alpha.5/`](v1.4.0-alpha.5/)):
- **Defect register:** `defect_register_v1.4.0-alpha.5.csv`, 231 records. It carries all 201 alpha.4 records forward and
  adds the 28 external IDs plus two integration defects. Overlapping findings are linked in the notes; none were merged
  or deleted.
- **Capability matrix:** `capability_register_v1.4.0-alpha.5.csv`.
- **Testing interfaces:** `TESTING_INTERFACES.md`.
- **Scope notes for teaching and design:** `WSD_SCOPE_NOTES.md`.
- **Evidence:** `EVIDENCE.md`.
- **Dependency inventory:** `DEPENDENCIES.md`.
- **Privacy and evidence hygiene:** [`docs/a5/PRIVACY_AND_EVIDENCE_HYGIENE.md`](a5/PRIVACY_AND_EVIDENCE_HYGIENE.md).

Every external finding below has a correction and a developer regression test named after its ID. Its status is
`CORRECTED_PENDING_VERIFICATION` until your independent verification.

## 1. Statistical identity, privacy and data integrity

**Category codes and result bindings**
- **EXT-A4-03 (P1):** in the Studio, category codes that share a display label stay separate. They get the same
  de-duplicated names as the R factor levels ("Same", "Same [1]"), and any remaining clash is refused.
- **EXT-A4-07 (P1):** a new shared verifier, `core/binding.verify_result`, returns verified, mismatch or unverifiable.
  - It checks the data identity recorded at fit time, the script, the analysed rows and the plot-data binding.
  - Export, Visualize Model and the Studio all call it.
  - The Studio additionally needs the exact result id, analysed rows and n.
  - Historical results without a binding still load, but are not drawn in the Studio.
- **EXT-A4-16 (P1):** every Studio drawing records one snapshot: project, data identity, settings, payload and
  presentation ids.
  - Export and save are refused once the drawing is stale.
  - A project or data change invalidates drawings that are still in progress.

**Spreadsheet protection** (EXT-A3-02, P1, and OWNER-DQ-01)
- One shared writer, `export/safe_text` (`cell_text`, `tsv_text`, `csv_text`), now handles every clipboard table and
  every presentation CSV.
- A tab or line break inside a copied cell becomes a space. CSV is quoted per RFC 4180, including a lone CR.
- A formula hidden behind leading white space is protected.
- Numbers are written exactly and never prefixed.
- Exact replay files are unchanged.

**Consent and failed exports**
- **EXT-A4-04 (P1):** every row-level plot output needs consent: raw points, outliers, and the flexplot replay data,
  which is now a separate file. The disclosure states the actual layers, row counts and columns. Copying individual
  rows asks for confirmation.
- **EXT-A4-14 (P1):** removal of a failed or cancelled export is now verified, and anything left behind is reported.
  - Studio exports are staged and published only after verification.
  - Unrelated files are never touched.
  - A process killed mid-export leaves a clearly marked `.partial` / `.incomplete` folder.

**Guided Assistant intent**
- **EXT-A4-11 (P1):** rule set `c07-2`. Survey comparisons now ask the number of groups and the dependence.
  - A paired survey comparison is refused with a reason.
  - A clustered one-sample question is refused instead of being routed to a model that drops the reference value.
  - Every one of the 614 answer paths is checked against the registry's eligibility.

**Recorded samples and comparisons**
- **EXT-A3-08:** when two groups are chosen from a larger dataset, the sample flow records the two groups, the excluded
  groups and the analysed rows. This covers t, rank, TOST and noninferiority tests.
- **EXT-A3-06:** AIC/BIC deltas need a recorded, identical response, rows, coding, likelihood and offset; otherwise the
  delta is blank with a reason (`analysis/ic_compat`). This applies to approach and mixed comparisons and to the AMD
  ranking.

**Screening records**
- **EXT-A4-05:** hypothesis identity covers event, reference, comparison, sidedness and design. Family id `fam-v2` and
  a run identity are recorded. Screening schema `sx-screening/2`; v1 records load as legacy.
- **EXT-A4-06:** a duplicate or unplanned result row refuses the run. Each row is checked for method-specific
  completeness and consistency. An incomplete family is declared with planned / valid m, and stored records are
  re-validated.

## 2. Visualization and reproducibility

**Plot verification**
- **EXT-A3-01 / AUD22-01:** the band-withholding threshold comes from the fit's own executed script. Editing stored
  metadata no longer grants a legacy exemption.
- **EXT-A3-03:** plot data now stores the covariance, quantile df and grid design.
  - Bands are recomputed.
  - The covariance is checked against the coefficient table's SEs.
  - Exposure and the two-group intervals are verified.
  - Missing required values are refused.
- **EXT-A4-01:** drawn layers are verified as complete (panel, series, coordinates) tuples. Missing, extra, duplicated
  or swapped values fail.
- **EXT-A4-18:** exports verify the exported render itself (layers, payload id, data SHA-256); a mismatch leaves
  nothing behind.

**R code and histograms**
- **EXT-A3-04:** generated R code has one section per displayed panel (nine panel types, including ANOVA, paired and
  longitudinal). Panels that are not drawn are listed with reasons.
- **EXT-A4-02:** histogram bins are right-closed with the first bin closed, as R `hist()` does, and the explanation
  says so.

**CSV and preview files**
- **EXT-A4-19:** exact replay CSVs are labelled as not spreadsheet-protected. An optional protected copy is written by
  the shared writer.
- **EXT-A4-17:** only the drawing on screen keeps preview files. They are removed on failure, supersession,
  project/data change and exit.

## 3. Teaching, design and reliability

**Teaching reports**
- **EXT-A3-05:** Welch pairwise reports name both groups, the direction, the interval and the multiplicity.
- **EXT-A4-08:** survey reports render with list-form variable metadata. Every teaching level and style is rendered
  for every result kind in the tests.
- **EXT-A4-09:** TOST and noninferiority results state the margins, both component tests, max p, the matching
  (1 − 2α) interval and the actual conclusion. The conventional difference test is shown separately.
- **EXT-A4-12:** one-sided bounds, direction and level survive every style.
- **EXT-A4-13:** plot teaching describes only the layers actually drawn. One-factor plots get a group-means text.

**Assistant, Research Design and the R worker**
- **EXT-A4-10:** for a paired ordinal outcome the Assistant recommends the sign test, not the signed-rank test.
- **EXT-A3-07:** Research Design refuses fractional, Boolean, mistyped and overflowing inputs with a message.
- **EXT-A4-20:** generated Research Design R code replays power, counts, MDE and the displayed curve with a
  self-check.
- **EXT-A4-15:** a malformed, partial or oversized worker message gives a controlled `RProtocolError`.
  - The worker is restarted.
  - Request ids carry a random nonce, so a stale result can never be delivered.

## 4. Completed A–D functionality

**Discovery and screening**
- **REQ-01:** Poisson, NB2, quasi-Poisson and Gamma families are available in Automated Model Discovery (single-level).
  - Fits use the approved IRLS control (F-04).
  - Each candidate gets an exact infinite-estimate preflight.
  - NB2 fits at the boundary are refused.
  - Quasi families have no AIC/BIC/LR ranking and use deviance F tests.
  - "Open full analysis" runs the alpha.3 GLM on the search sample.
- **REQ-02:** count screening (declared count outcome; Poisson, NB2 or quasi-Poisson) and design-adjusted survey
  screening (Taylor and replicate designs except JKn/Fay; domain subsets of the full design).
- **REQ-03:** BY and Bonferroni adjustment in AMD, in the log domain, with family ids.
- **REQ-04:** survey rank test (`svyranktest`; Wilcoxon, van der Waerden or median scores). Unsupported designs are
  listed and refused.
- **REQ-05:** AMD validation adds:
  - family metrics (count and Gamma deviance);
  - failure accounting;
  - time-ordered forecast splits (training-only fits on earlier occasions), in the GUI and the API.

**Visualization Studio**
- **REQ-06:** favourites, recent plots, keyboard navigation and accessible names.
- **REQ-07:** raw flexplot routes are numerically verified. Fitted flexplot is refused for each class with its reason:
  flexplot would refit the model.
- **REQ-08:** a "Compare models" mode for exact-identity line/band panels.
- **REQ-09:** zoom, pan and tooltips. They change the view only; nothing is refitted.
- **REQ-10:** editable prediction grids, a marginal effect, contrasts and exposure.
  - Computed from the stored coefficients and covariance.
  - A self-check must reproduce the stored band first.
  - Only one linear numeric predictor is supported; other models are refused with reasons.
- **REQ-11:** Survey and Validation results open in the Studio, bound to the result and its table's SHA-256.

**Research Design**
- **REQ-12:** proportion MDE for P04/P05 inverts the app's own power function in the entered direction. Inputs outside
  the validated domain are refused with a reason.
- **Mean TOST / noninferiority power:** not implemented. There is no verified reference or bundled package; see
  `WSD_SCOPE_NOTES.md` §1. Owner decision requested.

## 5. The eight approved Alpha.3 decisions
- **AUD10-06:** a separate effect-size table is shown and exported (xlsx sheet, docx/PDF section). It gives each
  effect's definition, interval method, level and sidedness, or the reason the interval is unavailable. The frozen
  ATA-003 tables are unchanged.
- **AUD10-07:** prediction intervals carry the residual and design screens of their own fit. Families without a valid
  interval are refused.
- **OWNER-DQ-01:** default protection everywhere, through the shared writer described in section 1.
- **OWNER-DQ-02:** alphabetical order is used only as a nominal display fallback.
  - Declared chronology is kept.
  - Order-based structures need a declared order.
  - Equal spacing is never inferred from text.
- **AUD19-04:** an option for centred ordinary polynomial time, with the centre saved, hierarchy kept and predictions
  on the original scale. The default stays raw so earlier identities are preserved. Historical raw results keep their
  withholding.
- **F-04 and QUAL-04:** retained, with guard tests.
- **AUD21-02:** neutral "Typed record unavailable (cause)" wording, with distinct causes, provenance and a history
  column.

**Privacy (AUD22-06, AUD23-01, AUD23-02)**
- Public derivatives of redacted evidence are valid XML again; the original hashes are documented.
- The build privacy scan now finds escaped, percent-encoded, UTF-16-LE/BE and compressed forms, and has no
  `--release-only` bypass.
- AUD23-04 needs an owner decision.

## 6. Defects found during integration
- **A5-D01 (P2, pre-existing since v1.3.5):**
  - Cause: an AMD validation chunk's hard fit cap stayed active in the shared R session.
  - Effect: later ordinary mixed-model fits in the same session failed with "fit budget reached".
  - Fix: the cap is now always removed when the chunk ends, including on error.
  - Test: `tests/test_a5_integration.py`, red before the fix and green after.
- **A5-D02 (P2, pre-existing):** Cronbach's alpha failed with an R error when the items were ordinal (labelled)
  variables. Ordinal and binary items are now scored by their numeric codes, and nominal or text-coded items are refused
  with a reason. Test: `tests/test_a5_integration.py`.

## 7. Testing interfaces
- **ATA adapter 0.5.0:**
  - Expects candidate version 1.4.0-alpha.5.
  - New additive contract `ATA-CONTRACT-1.5.0` adds cases ATA-201..206 with 95 checks: screening, Assistant, Studio
    raw and fitted plots (actual rendered layers and export manifest), binding verdicts, and an AMD Poisson search with
    BY families.
  - The cases use synthetic, hash-pinned fixtures with a dual R + Python reference. Inherited contracts are unchanged.
- **Acceptance kit `SX-ACC-1.4.0a5-1`:** adds case A5 (24 checks, 209 in total). It stays fail-closed.

## Known limitations
- No GUI-route (A3) scoring for the new adapter cases ATA-201..206; the adapter does not test flexplot.
- REQ-08 compares only line/band panels. REQ-10 supports only one linear numeric predictor.
- Forecast validation needs a numeric time variable.
- REQ-05 does not offer survey-aware, ordinal, multinomial or GLMM validation.
- AMD offers no exposure offsets.
- The longitudinal panel R code is not replay-tested by the developer.
- Folders left by a crashed session are listed but not swept.
- Real-display GUI, physical DPI, frozen GUI pilot, stress, performance, pandas 2.x runtimes and installer upgrade are
  for the independent environment. Clean-machine installation is an owner-approved deferral.

## Open owner decisions
- Mean TOST / noninferiority power planning: adopt a reference or confirm the deferral (WSD_SCOPE_NOTES §1).
- AUD23-04: accept, or regenerate the two pinned fixtures that contain the owner's first name.
- C56 survey rank teaching card: the approved Teaching Library rev1 text (verbatim, hash-pinned) still says the
  method is deferred; a library revision is needed now that C56 is implemented (REQ-04).
- Optional: make centred polynomial time the default for new, non-transferred fits (currently opt-in); confirm the
  proportion-MDE domain threshold (5 expected events and non-events per group).
