# StatExplore 1.7.0: release notes (frozen candidate `3d2316f9`, qualified on its frozen bytes)

> Links are relative to `docs/v1.7.0/`. Raw results of the frozen candidate are recorded below and in the registers;
> gate verdicts are the independent final review's. Nothing of the v1.6.3 qualification (build `45b4b87`) is
> transferred to v1.7.0. The owner-run checks (G4) are open (section 6).

**Status: frozen release candidate (build `3d2316f9`).** A feature release on top of the published v1.6.3: confirmatory
factor analysis and structural equation modelling (CFA / SEM, groups A–E of the owner's specification, OWN-170-01), plus
the internal v1.6.4 corrections (never released separately). The application reports version **1.7.0**; its build
metadata carries no candidate label (`_build.json` `"candidate": null`). Release: the owner authorized an independent
release decision (OWN-170-09) **only** when the frozen candidate is qualified (Q1 / Q2 and the gates on the same frozen
bytes) **and** the Fable final review of that candidate reports zero open P0–P2 and no unapproved P3. The
qualification is developer-side (operator agent + independent reviews), **not independent human certification**.

## 1. Candidate identity

| Field | Value |
|---|---|
| Version / candidate label | 1.7.0 / none |
| Build commit | `3d2316f9c3df75801374d7aa395372003e86a318` (frozen candidate; `_build.json` 1.7.0, candidate null, clean, src_digest `dd5a0e33…`) |
| Portable / exe SHA-256 | `StatExplore-1.7.0-portable.zip` `7850e9094d9d2570feeeef426c93d3c070045716ee20ac6e1eaf10e672213ecf` / `StatExplore.exe` `f76fc4a23d24d88f6faf480ef56cddc0f2f879a5c61ddde9a96e6bd8580fba19` |
| Acceptance kit | `SX-ACC-1.7.0-1` = `SX-ACC-1.6.3-1` unchanged (509 checks / 12 measurements) + case S170 (23 checks, one per tracker row A01–E03 + input regeneration) = 532 / 12 |
| ATA adapter / contract | 0.12.0 / ATA-CONTRACT-1.11.0 (= 1.10.0 byte-preserved + ATA-228 … ATA-233 SEM capture); runtime rule CANDIDATE_INVENTORY_1.7.0 (163 R packages, 8957 files; bound: the real build reproduces the pin `cfffa717…`) |
| Qualification runner | F170 1.0.0-F170.0 (Q1 91 stages, Q2 45; per-stage measured root rule, contained stage trees, sealed attempts); performance protocol PERF170-REV-1 |
| R packages | v1.6.0 library unchanged + `r/library_v170`: lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8, semTools 0.5-10 (pinned in `r/packages_v170_additions.lock.json`; GPL notices in THIRD-PARTY-NOTICES.md; OWN-170-05) |
| Owner bundle | SX170OB (37 files, `SHA256SUMS.txt` `f59af2298a85ea648362e7b64e0be7f4150ffa00b47dfb69f8d48a6e08519d5f`; relocated preflight READY) |
| Permanent Fixtures | PF v0.19.0 / v0.19.1 preserved and pinned; cumulative PF v0.19.2 PENDING (PF192-P01 … P03), tracked separately from the new fixtures `FX170-*` |

## 2. New: CFA and SEM (page "CFA / SEM")

- **One model, three views (A, OWN-170-02):** a guided builder, an editable diagram and validated lavaan-style syntax
  edit one model definition (allowlist parser; free-form R is never executed). A refused edit keeps the previous model
  and shows the refusal id, reason and supported alternative. Undo / redo and compare copies. Any model or data change
  marks results as previous results; a previous result is never exported as current.
- **Data checks before fitting (A):** analysis N vs imported N with reasons, per-group counts, missing patterns, empty
  categories, zero variance, duplicate columns and non-positive-definite covariance matrices; ID-like and sequential
  integer columns are refused as indicators unless confirmed; ordinal / binary items must be declared (ordered or
  explicit continuous). An explicit EFA → CFA copy records the source and warns when the same cases are used.
- **CFA (B):** one-factor, correlated-factor and second-order models with cross-loadings, residual covariances, marker or
  unit-variance scaling and fixed / free / equality constraints; ML and MLR with listwise or FIML, WLSMV for ordered
  items (thresholds, probit link, delta or theta parameterization; complete cases; ordinal FIML refused); admissibility
  checks (Heywood cases, under-identification, |r| >= 1, non-PD, non-convergence) before interpretation; raw and
  standardized estimates, SE, CI, R², residuals, model and baseline tests, CFI / TLI / RMSEA (interval) / SRMR with the
  standard / scaled / robust variant named; no fit judgment at df = 0; nested tests with estimator-specific corrections
  (ML LR, MLR Satorra–Bentler 2001, WLSMV DIFFTEST; never a subtraction of robust chi-squares); modification indices as
  exploratory prompts that need confirmation.
- **Paths and latent SEM (C):** identified recursive models with observed / latent predictors, covariates and several
  outcomes; observed and latent mediation (parallel, serial), named indirect, direct and total effects with delta-method
  SE, path products and sums verified; seeded percentile bootstrap for continuous ML routes with attempted / failed /
  retained counts; no causal wording. Latent moderation is refused with an explanation and the source model preserved.
- **Measurement quality and groups (D):** model-based omega, AVE and HTMT / HTMT2 with definitions, denominators, item
  direction and the latent-response scale for ordered items, without validity verdicts; multigroup CFA and structural
  paths; continuous configural → metric → scalar → strict and ordered (Wu–Estabrook) invariance sequences, auditable
  partial invariance, a latent-means gate (scalar or partial scalar with at least two anchors per factor; exogenous
  factors only) and structural equality tests kept apart from measurement tests.
- **Results (E):** unstandardized and standardized publication diagrams (SVG / PDF / PNG), compact table and narrative,
  Beginner / Intermediate (default) / Advanced explanations, a synthetic psychiatric-nursing worked example (invented
  items, not a validated measure), the five R views (complete script replay, educational route `edu.sem`,
  visualization, sensitivity, design), a publication export with SHA-256 manifest and a data-checked portable script;
  projects save / reopen / autosave the SEM state (project format 5; older projects open with a backup).

## 3. Corrections (internal v1.6.4)

| Finding | Severity | Change | Evidence |
|---|---|---|---|
| AUD163-001 | P2 | Date / time coding: invalid UTC offset fields (`+01:60`, `+00:99`, `-0060`) were normalised into a valid, shifted time; now refused before parsing (hours 00–23, minutes 00–59, both signs and forms) with `d03.reshape.invalid_spec` and no write; `+02:00` control 3,600 s. | `v1.6.4/CORRECTIONS_v1.6.4.md`; `tests/test_v164_aud163.py` |
| AUD163-002 | P2 (API-only exposure; OWN-164-02) | The two fall-back folds of one aware wall time in object storage merged into one instant; now distinct in either order (two visits, one eligible, 3,600 s); naive times never get a zone. | same |
| FREEZE163-02 / -03 | P3 | Runner root limit derived per stage from measured depths; stage trees contained, interrupted attempts kept and sealed. **CORRECTED** in the successor runner F170, verified on the frozen build: Q1 from a 5-character root, longer roots refused before any stage; operator interrupt / resume / seal demonstrated on its runner (registers F003 / F004; re-record ratification INT-170-09). | `v1.6.4/RUNNER_v1.6.4.md`; register F003 / F004 |
| Reviews | P1–P4 | Every P0–P2 finding of the v1.6.4 milestone review (R164-*), the group reviews B, C, D, E, G and the final reviews (R170F-*, including the built-bytes acceptance findings ACC-1 matplotlib in the frozen build and ACC-2 R-worker race) is corrected, each with its fix commit and tests; the remaining P3 / P4 items are disclosed below. | `defect_register_v1.7.0.csv` |

Disclosed, not changed (P3 / P4): R164-05 (red evidence of the runner tests), R164-10 (aware-datetime encoding about
35% slower), R170E-P3-5 (a Stop with no R request in flight is not honoured), R170E-P4-3 (lavaan version text
`0.7.4`), R170G-7-LABELS (large-diagram labels); R164-11 is an owner decision (OQ170-01). The integration-assigned
group findings (R170B-P1-1, R170B-P2-3, R170C-P3-1 … P4-4, R170E-P3-2, R170G-6-ENG, R170G-9-PVAL) and REC7-01 are
CORRECTED (`defect_register_v1.7.0.csv`).

## 4. Deviations (recorded before acceptance; owner ratification pending)

| Id | What | Decision |
|---|---|---|
| DEV-170-01 | ML and MLR fits pinned to BFGS / reltol 1e-14 (lavaan's nlminb stopped early on C06); tolerance unchanged; the motivating probe was not blind | INT-170-01 |
| DEV-170-02 | Bootstrap intervals percentile only (no BCa) | INT-170-02 |
| DEV-170-03 | Oracle corrected for lavaan's `yuan.bentler.mplus` MLR scaling (resolves DEV-170-D01); app unchanged | INT-170-03 |
| DEV-170-B02 | WLSMV SE / test convention of lavaan 0.7-4 made explicit (`information.bread = "observed"`) with a source-derived oracle variant | INT-170-04 |
| DEV-170-D02 | nlminb estimate gaps 1.06e-6 … 1.23e-6 resolved by the DEV-170-01 pin | INT-170-05 |

## 5. Known limitations, refusals and disclosures

- **Latent moderation** (latent interactions) is deferred and refused (OWN-170-01); some written forms are refused under
  the latent-interaction explanation (all written forms, R170C-P4-1 corrected).
- **No BCa bootstrap** (percentile only, DEV-170-02); **multigroup and ordered bootstrap are refused**.
- **Standardized defined effects** (indirect / total, std.all) are shown **without SE**.
- **FIML multigroup invariance** has no independent numerical reference (R-replay verified only); likewise robust
  Brosseau-Liard / Savalei fit indices, the MLR scaled test with FIML, ordinal multigroup invariance with the threshold
  test and designed non-convergence (labelled "R-replay verified only / no independent reference").
- **Strict ordinal invariance under the theta parameterization is untested.**
- **Large models:** diagram labels become illegible at "fit view" for large models (e.g. 6 factors × 6 items); use zoom
  (R170G-7-LABELS). **Diagram node positions** dragged by the user are kept for the session only (not saved).
- A regression-only observed variable has no per-item treatment selector in the builder (syntax or measure level).
- Ordinal / binary items start as "not declared" (INT-170-08); ordered indicators default to the delta
  parameterization (INT-170-06).
- Ordinal FIML, clustered, weighted / survey and pooled-imputation SEM are not offered (refused with a reason).
- The kit check S170.E03 uses 200,000 rows; the million-row stress run is in the source suite (INT-170-11). No SEM
  workload was added to the matched timing (INT-170-10).
- The runner's POSIX process-group branch is untested (Windows only).
- Disclosed review items: object columns of distinct aware datetimes encode about 35% slower (R164-10); the narrative
  prints the lavaan version as R reports it (`0.7.4` = lock `0.7-4`); a Stop pressed when no R request is in flight is
  not honoured (R170E-P3-5).
- Display scaling, accessibility, installer, upgrade, rollback / uninstall and clean-machine qualification stay deferred
  to v1.8 (OWN-170-04).

## 6. Owner checks (G4) and open owner questions

| Check | Status |
|---|---|
| Offline G4 (A1 rehearsal + A2 candidate round) | **OWNER_DEFERRED** (OWN-170-10, 2026-12-24; not run, never a pass). The runner rules of F170 keep offline as a REQUIRED round (`f170_rules`: REQUIRED, never DEFERRED, PENDING_OWNER until run); that runner status and the owner's deferral are the same open item, not two different results |
| Matched timing PERF170-REV-1 (v1.4.0 / v1.5.0 / v1.5.1 / v1.7.0; optional v1.6.3 block) | PENDING_OWNER (PERF170-C1 / -C2 to confirm) |
| Real Excel §2.23 C1 – C6 (`EXCEL_CHECKLIST_v1.7.0.md`) | PENDING_OWNER |

Open owner questions: OWN-164-01 (offset hour range), OWN-164-02 (spring-gap wall times; AUD163-002 exposure class),
OQ170-01 (quoted chat sentences, R164-11), OQ170-02 (synthetic-example wording), PERF170-C1 / -C2, the ratification of
INT-170-01 … INT-170-12, OWN-FX2-01 (FIML row rule disclosure), and the carried open items of earlier versions (OWN-TIME-01 … -04,
PERF163-C1 / -C2; `decision_register_v1.7.0.csv`).

## 7. Qualification of the frozen candidate `3d2316f9` (raw results; verdicts are the final review's)

| Run | Raw result | Register |
|---|---|---|
| Self-test `--full` of the built exe | OK (incl. SEM diagram SVG / PDF / PNG) | — |
| S170 on the built exe (right after the build) | 23 / 23 PASS | F005 |
| Acceptance kit SX-ACC-1.7.0-1, real display, run alone | 532 / 532 PASS, 0 FAIL / 0 BLOCKED; `-NativeDialogs` 9 / 9 PASS | F005 |
| ATA 0.12.0 pilots (source / frozen) + killed pilot | 55 CONTRACT_PASS + 2 REFUSAL_PASS + 32 GUI_PASS each; killed: genuine time-limit failures | F006 |
| Configured ATA suite (qualification mode, CPython 3.11 + 3.13) | ACCOUNTED 492 / 492 + 15 subtests; RECONCILED | F006 |
| Suite of record (both R addition libraries; kit files in their own stage) | RECONCILED: 10973 nodes / 70 stages, 10702 PASS, 0 FAIL / ERROR / NOT_RUN, 271 declared skips, 0 undeclared | F007 |
| Runner F170 Q1 (5-character runner root) | 91 stages: 70 PASS_WITHIN_SCOPE + 21 REVIEW_REQUIRED, 0 FAIL / BLOCKED | F001, F003 |
| Runner F170 Q2 | 45 stages: 36 PASS_WITHIN_SCOPE + 9 REVIEW_REQUIRED, 0 FAIL / BLOCKED | F002 |
| FREEZE163-03 interrupt / resume / seal on the frozen runner | 14 / 14 checks OK | F004 |
| Native R: worked-example reference on the bundled R | byte-identical to `examples_expected_v170.json` | — |
| Release assembly + privacy gates (`tools/release/mk_release_v170.py`) | 8 assets, every input = the qualified manifest, both privacy gates PASS (0 identity hits; 287 reviewed non-identity residuals declared by exact member + value: third-party binaries, synthetic fixtures, one synthetic probe, the published PF archives); assets `SHA256SUMS.txt` `1219fd29…` | F011 |

The declared skips were declared before this attempt's suite of record (the v1.6.3 list of 266 plus 6 justified rows
added during the freeze attempts: one source-layout test and five strict history xfails; `WS_FREEZE_NOTES.md`).
Registers: `decision_register_v1.7.0.csv`, `defect_register_v1.7.0.csv`, `capability_register_v1.7.0.csv`,
`requirements_traceability_v1.7.0.csv`, `register_v1.7.0.csv`; manual acceptance plan `manual_acceptance_v1.7.0.md`;
owner steps `OWNER_ATTENDED_STEPS_v1.7.0.md`; freeze notes `WS_FREEZE_NOTES.md`.
