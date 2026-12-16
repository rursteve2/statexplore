# StatExplore 1.6.0: release notes (DRAFT — candidate, qualification pending)

> Links are relative to `docs/v1.6.0/`. Draft written before the freeze. Every qualification field below is
> **PENDING** until the frozen candidate exists and its evidence is bound; nothing here is reported as a pass without
> evidence.

**Status: candidate, qualification pending.** One consolidated feature release (former 1.6 and 1.7 scope) on top of
the published v1.5.1 build `2d8f5fd`. The application reports version **1.6.0**; its build metadata carries no
candidate label (`_build.json` `"candidate": null`; the qualified bytes are published unchanged). Publication follows
OWN-160-01: when every mandatory gate (G0–G6) is green, a normal GitHub release marked Latest, same exact qualified
bytes. The qualification is developer-side (operator agent + fresh-context AI review), **not independent human
certification**.

## 1. Candidate identity

| Field | Value |
|---|---|
| Version / candidate label | 1.6.0 / none |
| Build commit | `3b4309b` (frozen 2026-12-15; the full id is the source ZIP comment and `_build.json` commit) |
| Portable SHA-256 | `92c336a7e55c9c28fb1ae8ffaa33f64280fbb74a1641d79225ba33238f963647` (`StatExplore.exe` `5066ef98…df15`) |
| Acceptance kit | `SX-ACC-1.6.0-1` (483 checks / 12 measurements), SHA-256 `9aa72e7a…148e5c` |
| ATA adapter / contract | 0.11.0 / ATA-CONTRACT-1.10.0; ATA kit SHA-256 `e15a8ca3…acc2d5`; runtime pin `INVENTORY_BOUND_160` bound (8882 files, 159 packages) |
| Qualification runner | 1.0.0-F160.0 (`BINDING_F160.json` bound and sealed except `perf.*` (owner-attended) ; Q1 evidence pinned) |
| Permanent Fixtures | v0.18.0 private `606117b2…ad6ba4d2`, public-1 `0b954b22…0238c21e` (`tools/pf018/`) |
| R package additions | GLMMadaptive 0.9-9 only (OWN-160-05; separate pinned library) |

### 1.1 Assets
The portable, source, acceptance kit and ATA pilot kit are the exact qualified bytes. `StatExplore-1.6.0-Evidence.zip`
and `StatExplore-1.6.0-Qualification-Runner.zip` are **privacy derivatives** (host / user identifiers redacted; the
runner derives from the bound runner `runner_bound_raw.zip` 8955941…, Q1 20ebb6c6… → eedfce1c…, Q2 803bf2cb… →
392f086c… inside the evidence); every changed member with original / derivative SHA-256 and redaction counts is in
[qualification/DERIVATIVE_LEDGER_v1.6.0.csv](qualification/DERIVATIVE_LEDGER_v1.6.0.csv) (also inside the evidence ZIP).
Planned asset names:
`StatExplore-1.6.0-portable.zip`, `statexplore-1.6.0-source.zip`, `StatExplore-1.6.0-Acceptance-Kit.zip`,
`StatExplore-1.6.0-ATA-Pilot-Kit.zip`, `StatExplore-1.6.0-Qualification-Runner.zip`, `StatExplore-1.6.0-Evidence.zip`,
`StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip`, the 8 INT-151-11 cleaned derivatives (OWN-160-13) and
`SHA256SUMS.txt`. Every public asset passes the identifier gate (OWN-160-14).

## 2. What is new

Workstream notes (`WS_*_NOTES.md`) hold the contract, implementation, tests and residual limitations per requirement.

| Area | Requirements | Notes |
|---|---|---|
| Shared data: scoring, lineage, reshape, centring; report profile X01 | D01–D04, X01, X04 | `WS_INFRA_NOTES.md`, `WS_INFRA2_NOTES.md` |
| Reliability, item analysis, scale development | R01–R10 | `WS_REL_NOTES.md` |
| Rater agreement, ICC, Bland–Altman (MOVER, OWN-160-16), CCC, SEM / MDC | A01–A09 | `WS_AGREE_NOTES.md` |
| PCA and exploratory factor analysis | F01–F09 | `WS_EFA_NOTES.md` |
| Structured mixed models, GLMM (GLMMadaptive), predictions, VPC, influence | L01–L05, L09–L10 | `WS_MIXED_NOTES.md` |
| Within-between, growth, residual covariance | L06–L08 | `WS_LONG_NOTES.md` |
| Multilevel mediation and moderation | M01–M05 | `WS_MED_NOTES.md` |
| Simulation power and planning | P01–P06 | `WS_POWER_NOTES.md` |
| Multiple imputation expansion | I01–I08 | `WS_MI_NOTES.md` |
| Structured Model Discovery, grouped / time-aware validation | V01–V04 | `WS_AMD_NOTES.md` |
| Teaching Studio, "Your analysis in R", integration and reporting | T01–T05, 02 integration | `WS_INTEG2_NOTES.md`, `WS_IFIX_NOTES.md`, `WS_PREFREEZE_NOTES.md` |

"Your analysis in R" (OWN-160-10): 7 of the 11 v1.5.x NOT_AVAILABLE routes now have a concise route verified in a
fresh native Rscript against the production results (`edu.mixed.mblogit`, `edu.other.mixed_comparison`,
`edu.other.model_comparison`, `edu.other.approach_comparison`, `edu.other.count`, `edu.eda.eda_plot`,
`edu.other.teaching_plot`; tests `tests/test_v160_prefreeze_educode.py`). AMD validation, Statistical Screening
(non-count), internal stability summaries and R Console stay NOT_AVAILABLE with their reasons.

## 3. Compatibility and changed defaults

- New typed records write `sx-typed-result/0.12`; older readers refuse newer schemas; stored results and archives are
  never rewritten.
- Word / PDF / HTML exports default to the X01 report profile (INT-160-01); the v1.4 profile is a warned legacy option.
- The GUI inventory adds the new workspaces to the inherited 19 sections (INT-160-02).

## 4. Known limitations, refusals and disclosures

### 4.1 Calibration failures shipped as typed refusals (OWN-160-09)

| Refusal id | Route | Predeclared check and result | Evidence |
|---|---|---|---|
| `m01.random_slopes.unverified` | M01 multilevel mediation with random a / b paths | K5 joint MC coverage J30 0.817 / 0.796 (15.6 % fits without PD apVar), J100 0.945 / 0.921 (between FAIL) | `WS_MED_NOTES.md` (calibration), `tests/test_v160_med_calibration.py` |
| `v02.validation.glmm.uncalibrated` | V02 GLMM (binary, Laplace) predictive validation | mean(y − p̂) 0.00224 = 7.2 MCSE (> 4) | `WS_AMD_NOTES.md` (calibration table), `tests/fixtures/v160/PF125_amd_group_time/CALIBRATION.md` |
| `i05.pool.calibration_failed` | I05 pooled alpha, ICC(1), variance components | C3 FAIL: alpha bias 5.5 / 8.8 MCSE, ICC bias −0.025 / −0.039, I1 withheld 7.8 % | `WS_MI_NOTES.md` §9, `tests/fixtures/v160/PF123_mi_calibration/RESULTS.md` |
| `i06.efa.pooled_inference` | I06 pooled factor-loading inference | C4 FAIL: 43 % withheld (Heywood bootstrap fits), loading bias up to 6 MCSE | `WS_MI_NOTES.md` §9 |
| `mi.route.r14.refused` | I08 survey-design imputation (OWN-160-08) | C5 REVIEW: mean coverage 0.914 (z 3.70); every check must pass | `WS_MI_NOTES.md` §9 |

Raw replicate evidence for these rows (calibration scripts, per-replicate JSON Lines / CSV, logs and summaries) is in
the release evidence `StatExplore-1.6.0-Evidence.zip`, folder `calibration` (subfolders `m01_med`, `v02_amd`,
`mi_c1_c5`; privacy-scanned); the committed summaries are the files named in the table.

### 4.2 Owner-decided refusals and scope
- **EFA rotation default:** oblimin / geomin rotations use Kaiser normalization (labelled in the output), which differs
  from the `psych::fa` default; results compared with psych without normalization differ accordingly.
- **OWN-160-17:** pooling MMRM / GEE after imputation is not implemented; typed refusal `i04.pool.unsupported_model`
  with the LMM / GLMM alternative (roadmap backlog).
- **OWN-160-11:** two-level imputation of ordinal / nominal variables with more than two categories is refused
  (`i03.multilevel_categorical`) with alternatives; jomo is not added.
- **OWN-160-07:** omega hierarchical via Schmid–Leiman and exploratory bifactor only; confirmatory bifactor refused.
- **OWN-160-19:** a consented smoothed correlation matrix is a sensitivity display (smoothed matrix + sensitivity
  table); KMO, Bartlett and EFA on it stay refused; no eigenvalue floor.
- **OWN-160-06:** glmmTMB is a test reference only (not shipped).

### 4.3 Known estimator properties (P4, OWN-160-18)
Four predeclared calibration checks missed their band because of a known finite-sample property; the routes ship with
disclosure (no tolerance changed): `P4-R08-ALPHA-BIAS`, `P4-PF112-C2-PHI`, `P4-P02-GEE-NULL`, `P4-I03-RANDOM-SLOPE`.
Texts, numbers and evidence: [KNOWN_ESTIMATOR_PROPERTIES.md](KNOWN_ESTIMATOR_PROPERTIES.md).

### 4.4 Permanent Fixtures v0.18.0 gaps (accepted known gap, OWN-160-25)
PF121, PF128 and PF130 have no fixture folder; present campaigns lack per-campaign verifiers and acceptance addenda
(inventory `PF105_130/CAMPAIGN_INVENTORY_v0180.csv` inside the library). Nothing was fabricated.

### 4.5 Offline and performance qualification were not run before this release (OWN-160-23)
The offline firewall-block qualification (OWN-160-02) and the matched performance comparison (PERF-REV-1 / PERF-REV-2)
were **not run before the release**: the owner deferred them to post-release manual testing (OWN-160-23, precedent
OWN-150-09 / -12). G4 is DEFERRED, not PASS. The prepared contract, session and commands in
[OWNER_ATTENDED_STEPS.md](OWNER_ATTENDED_STEPS.md) are the post-release procedure; the unattended new-workload smoke run
is deferred with them. No offline or performance claim is made for 1.6.0 until those results are published.

### 4.6 Performance scope (PERF-REV-2, OWN-160-21)
The matched four-version comparison is complete in scope (2 warm-ups + 20 repeats). Of the new-only workloads only
LM-W02, MI-W11, ME-W01 and PW-W01 are calibrated and timed; SC-W01 / W02, RE-W01 / W02, AG-W01, FA-W01 / W02, LM-W01 / W03,
ED-W01, AM-W01, MI-W01 … W10 and TE-W01 … W03 get a functional smoke run only - **no timing claim is made for them**.

### 4.7 Qualification runner (OWN-160-22)
Three runner tool fixes were made after the freeze commit (d662610, 86168db, c15635e) and applied to the bound runner;
the product bytes are unchanged and the source ZIP of the build commit carries the pre-fix runner tools. Diffs and frozen
copies are kept with the evidence.

## 5. Decisions
Owner decisions OWN-160-01 … OWN-160-25 and integrator decisions INT-160-01 / -02:
[OWNER_DECISIONS_CHAT.md](OWNER_DECISIONS_CHAT.md); registers `decision_register_v1.6.0.csv` (generated by
`make_registers.py`).

## 6. Qualification (G4 DEFERRED by the owner; G5 GO; G6 READY)

| Gate | Content | Status |
|---|---|---|
| G0 | identity: frozen candidate `3b4309b`, hashes above, ancestry 2d8f5fd / 241076d / fa919a9, `_build.json` 1.6.0 / null / clean, runtime pin | developer-side PASS (runner `identity_g0` PASS in Q1) |
| G1 | science: v1.6 source stages, route crosswalk, PF v0.18.0 | PASS (G5 GO); PF v0.18.0 identity only and PF121 / PF128 / PF130 absent accepted as a known gap (OWN-160-25) |
| G2 | acceptance kit on the real display + ATA | kit 483 / 483 PASS, N1 9 / 9, 0 Qt widget dialogs; ATA pilots 49 + 2 / 32 GUI; configured ATA 447 + 15 subtests ACCOUNTED |
| G3 | suite of record (clean extract, frozen roster) | RECONCILED: 9693 PASS, 0 FAIL, 264 declared skips of 9957 |
| G4 | matched performance (PERF-REV-1 + PERF-REV-2, OWN-160-20 / -21) and offline firewall-block run (OWN-160-02) | **DEFERRED (owner, OWN-160-23) - not run before the release, not passed**; post-release procedure: [OWNER_ATTENDED_STEPS.md](OWNER_ATTENDED_STEPS.md) |
| G5 | Q1 / Q2 + fresh-context review | **PASS - GO** ([qualification/G5_REVIEW.md](qualification/G5_REVIEW.md)); Q1 46 PASS_WITHIN_SCOPE / 16 REVIEW_REQUIRED, Q2 32 / 8, 0 FAIL / BLOCKED stages (raw check-level FAIL Q2-POWER-ENV = historical anchor host; 2 BLOCKED stages of an earlier Q1 run retried after a runner patch) |
| G6 | acceptance / identifier gate / publication record | READY - no open P0–P2, P3 closed, P4 dispositioned, identifier gate PASS on the bundle; publication awaits the owner's authorization (OWN-160-01) |

## 7. Records
Registers (generated, PENDING qualification fields): `decision_register_v1.6.0.csv`, `defect_register_v1.6.0.csv`,
`Gate_Register_v1.6.0.csv`, `Run_Register_v1.6.0.csv`, `requirements_traceability_v1.6.0.csv`;
`capability_register_v1.6.0.csv`; binding documents in `binding/`.
