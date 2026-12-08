# StatExplore 1.4.0-alpha.7 — release notes (pre-release)

**Date:** 2026-12-08. **Scope:** the consolidated pre-beta correction of Alpha.6 requested by the independent
qualification of build `80ff1bf` (Alpha.6 pre-beta correction directive, Final Rev3, 2026-12-07), including the eight
owner-approved scope decisions (2026-12-07).

**Status:** one consolidated corrected candidate for independent beta-readiness qualification. The developer ran unit,
build and smoke tests and the actual button routes (see [`docs/v1.4.0-alpha.7/EVIDENCE.md`](v1.4.0-alpha.7/EVIDENCE.md)).
Alpha.6 is not accepted; beta and stable publication are not authorized. The last stable release is 1.3.6.
Supported platform for v1.4 qualification: **Windows x64 only** (owner decision 6).

**Deliverables** (in [`docs/v1.4.0-alpha.7/`](v1.4.0-alpha.7/)):
- **Defect register** `defect_register_v1.4.0-alpha.7.csv`: 250 records. All 245 alpha.6 records carried forward
  (none merged or deleted), plus EXT-A6-01 (37 external IDs in all) and 4 development / integration records. New columns
  `alpha7_category` / `alpha7_rationale` on every record.
- **Capability register** `capability_register_v1.4.0-alpha.7.csv`, with refused configurations and their stable
  capability identifiers.
- **Requirements traceability register** `requirements_traceability_v1.4.0-alpha.7.csv`: every directive item
  (4 defects, REQ-01..12, the RM/mixed ANOVA gap, decisions 1–8) → implementation, positive and negative tests,
  evidence, status, remaining gaps.
- **Testing interfaces** `TESTING_INTERFACES.md` (ATA adapter 0.7.0 / ATA-CONTRACT-1.7.0, acceptance kit
  `SX-ACC-1.4.0a7-1`), **install / upgrade / rollback** `UPGRADE_AND_ROLLBACK.md`, **evidence** `EVIDENCE.md`,
  **dependencies** `DEPENDENCIES.md` (no new dependencies), per-workstream notes `WS_S/P/V/T/K_NOTES.md`,
  **privacy** `PRIVACY_DECISION7_VERIFICATION.md`.

Every correction has positive and negative developer tests named after its ID. Its status is
`CORRECTED_PENDING_VERIFICATION` until independent verification; favourable evidence closes nothing formally.

## 1. The four required corrections

- **EXT-A6-01 (P2) — Studio "Save plot to project" did nothing on an actual click.** Your static hypothesis was
  confirmed with a real `qtbot.mouseClick`: Qt's `clicked(bool)` passed `False` into `save_plot(name)`, which skipped
  the dialog and failed at `name.strip()`. The button and Ctrl+Shift+S now use a zero-argument adapter that always opens
  the naming dialog; programmatic named saves are kept. Every outcome is visible (no plot, stale plot, cancel, blank
  name, failure, success); the Saved list and dirty state change only after a successful save. Tested through real
  clicks / key presses: save, favourite by button and Ctrl+D, Enter / Delete, project save, reopen and a fresh window
  restore the plot and favourite flag, no refit. The same bug class was found and fixed in three other buttons
  (A7-D01); a static check now guards the whole GUI.
  In the real main window Ctrl+Shift+S was also the Save Project As key, so Qt fired neither (found by the kit
  workstream): while the Studio page is shown, File > Save Project As keeps its menu entry without the key.
- **EXT-A3-03 (P2) — historical bounds without covariance.** Reproduced on the genuine alpha.3 ATA-108 record (the
  1048.38621272 edit passed before). Bands without stored covariance must be finite, paired, ordered (lower ≤
  estimate ≤ upper), inside the link's range and symmetric on the identity / log / logit link scale; even a consistent
  band is then marked **unverified and withheld** (`BAND-UNVERIFIED-NO-COVARIANCE`). The original result, its estimate
  line, coefficients and tables stay readable, with the reason shown. No covariance is invented; no refit mode was
  added. Current robust (HC), log, logit and exposure routes still verify. *Consequence:* results saved before
  covariance was stored now show the fitted line without its band.
- **EXT-A3-07 (P2) — Research Design public boundaries.** Every public entry (power, solve_n, MDE, curve, report, R code,
  recruitment, cluster, the equivalence kernels; UI and generated code) checks type (bool, str, None, complex), NaN, ±Inf,
  integers too large for a float and the design domain before any arithmetic or worker, raising a controlled
  `DesignError`. Zero effect stays computable through `power()` for curves / MDE / null cases. 108 reports and power
  values are bit-identical to alpha.6. Found and fixed: power at f = 0 / w = 0 used SciPy's noncentral distribution,
  which returned a wrong tail (A7-D02).
- **EXT-A4-21 (P2) — partition verification.** Both the inherited helper (`validate.check_split` → `verify_split`) and the
  newer verifier check the exact schema, the complete roster and strict integer identities **before** any coercion:
  fold 0.9, fold `False`, row id 1.9 and a missing row id are refused (check ids `schema.fields`, `id.malformed`,
  `fold.malformed`), as are extra, missing, empty and illegal partitions. All 8 adverse controls were red on alpha.6.
  Bootstrap multiplicities and group / time rules preserved; malformed stored records get no partition identity.

## 2. Approved Rev4 functionality completed

- **REQ-10 / decision 3 — prediction grids.** A prediction basis is stored with each new fit and bound to the fit's own
  design (exact check sums); grids are rebuilt through it (no refit, no basis refitted on a grid) and every estimate,
  SE and bound is recomputed independently. New verified routes:
  - linear regression with spline terms (`ns()` etc.), conditional target, CI and contrasts;
  - linear mixed models and GLMMs: fixed effects only, **random effects set to 0** (labelled; not marginal over the
    random effects), fixed-effect covariance; population-averaged label for identity links only;
  - GEE: population-averaged mean with the fit's robust sandwich covariance;
  - survey-weighted glm: design-based covariance and design df; weights unchanged;
  - ordinal (clm) and multinomial (multinom) class probabilities: one row per class in the stored order, summing to 1;
  - **prediction intervals: opt-in only**, unweighted Gaussian lm only (σ² + se², t on the residual df).
  Refused with stable `PRED-*` ids: standardized targets on the new route, GLMM marginal over random effects, PI
  elsewhere, slopes on the new route, mmrm / clmm / mblogit, class contrasts, > 20,000 analysed rows, and results of
  the new classes fitted before alpha.7 (re-run them). The fixed-exposure standardized estimand is unchanged.
- **REQ-05 / decision 1 — AMD validation.** Single-level ordinal (log loss, multiclass Brier, ranked probability score
  / (K−1), accuracy, per-class table) and multinomial (log loss, Brier, accuracy, per-class) validation, class order
  preserved, unpredicted rows counted, verified against independent refits and fresh-R replays. Still refused with ids:
  GLMM, CLMM, mmrm (no prediction for new participants without random-effect integration) and survey (AMD has no
  survey design).
- **REQ-01 / decision 2 — exposure.** Poisson / NB2 / quasi-Poisson offsets applied exactly once in fit, transfer, R
  replay and validation (the R helper stops otherwise). Gamma and longitudinal exposure refused
  (`amd.exposure.gamma`, `amd.exposure.longitudinal`); exposure without a family is refused instead of crashing (A7-D03).
- **Repeated-measures / mixed ANOVA cell descriptives (disclosed gap).** New block "Cell descriptives (observed)":
  participants and observations per cell, observed mean, SD, SE and a t interval valid for that cell's mean alone (cells
  share participants; the note says not to compare cells with it). Observed means are labelled as not model-based;
  EMMs are named separately. Ordinary / Welch / factorial group summaries unchanged.
- **REQ-02, 03, 04, 07, 08, 09, 11, 12** preserved and re-tested (see the traceability register).

## 3. Owner decisions 4–8

- **4 Fitted flexplot:** refusal stays class-specific with its own explanation; ggplot2 / base offered; raw flexplot
  verified; no refit mode.
- **5 Different-data comparisons:** still refused; no different-data mode.
- **6 Platform:** Windows x64 only. A6-XPLAT is now an accepted decision; historical readers, strict checks and
  tolerances unchanged.
- **7 Privacy:** the private original → public derivative mapping was verified (13/13 checks): only user-folder name
  bytes differ, SQLite content is identical, the second identifier occurs only in the nested case-57 project, no
  identifier remains in any form, and both originals remain in repository history. The identifiers are not disclosed.
  Your attestation of the case-57 mapping is still pending.
- **8 Studio dirty flag:** drawing still records per-project recents, but when only plot metadata changed the
  unsaved-changes prompt says exactly that (no data, fit, sample or result changed) with Save / Discard / Cancel.

## 4. Testing interfaces and developer evidence

- **Acceptance kit `SX-ACC-1.4.0a7-1`:** 255 checks = the 232 alpha.6 checks unchanged + case A7 (23 checks, each
  correction with a positive and a negative side). On the frozen portable: **255 / 255 PASS**.
- **ATA adapter 0.7.0 / `ATA-CONTRACT-1.7.0`:** 1.6.0 unchanged + ATA-210 (Studio save / favourites / reopen through
  real clicks, decision 8), ATA-211 (historical ATA-108 band), ATA-212 (partition controls), ATA-213 (fresh robust
  band); candidate lock 1.4.0-alpha.7 (runtime identical to alpha.6). Frozen pilot on the release executable: 35
  CONTRACT_PASS, 2 REFUSAL_PASS, 31 GUI_PASS, anchors 55/55, strict replay CONSISTENT.
- **Pinned full suite:** 3,154 passed, 242 declared skips, 1 failure under load (the 100k-row replay test; passes alone,
  A7-P01). Details: `EVIDENCE.md`, `TESTING_INTERFACES.md`, `WS_K_NOTES.md`.

## Known limitations

- Prediction gaps listed in §2; validation refusals listed in §2.
- Mixed-model prediction intervals use z and the model-based covariance (labelled), not Satterthwaite / Kenward-Roger.
- Results fitted before alpha.7 do not gain the new prediction routes or the RM cell block (stored results are never
  refitted).
- Physical DPI 100/125/150 %, 1536×864 logical resolution, screen reader, frozen real-display clicks, installed
  upgrade / rollback / uninstall: independent environment. Clean-machine install: owner-approved deferral.
- Historical typed records of schema 0.9 and older verify only on Windows x64 (decision 6).
- A7-P01 (pre-existing): running a large exported `validation_reproduce.R` directly with `Rscript` is very slow
  (100k-row bootstrap ~25 min); `Rscript -e "source('validation_reproduce.R')"` takes seconds.
- While the Studio page is shown, Save Project As has no keyboard shortcut (Ctrl+Shift+S saves the plot).

## Open owner decisions

1. Mixed-model prediction intervals: keep z / model-based covariance (labelled), or switch to Satterthwaite /
   Kenward-Roger.
2. GLMM / CLMM / mmrm / survey AMD validation: remain refused for v1.4 (explicit), or authorize a verified contract.
3. Attest the case-57 original-to-derivative mapping (decision 7).
4. A7-P01: emit a short launcher that `source()`s large reproduction scripts (a versioned bundle change), or keep.
5. The independent consolidated run reported 12 failures; their list was not supplied with the directive.
   The developer's pinned full suite on this candidate is reported in `EVIDENCE.md`.
