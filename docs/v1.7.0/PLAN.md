# StatExplore v1.7.0 CFA/SEM + internal v1.6.4 corrections — development plan

Governing input: owner handoff "StatExplore_v1.7.0_CFA_SEM_Approved_Handoff" (23 Dec 2026, 16 SHA-256 verified; private copy
outside the repo). Base: v1.6.3 build 45b4b87 (records main 2f3a4ec9, docs only after the build). No public v1.6.4.
Private release candidate only: NO tag, NO GitHub release, NO Latest change without separate explicit owner authorization.

## Owner decisions
| ID | Decision |
|---|---|
| OWN-170-01 | Scope A–E incl. multigroup, continuous + ordinal invariance, validity diagnostics, latent mediation. Latent moderation DEFERRED (refuse, never fit reduced). |
| OWN-170-02 | Interface: guided builder + editable diagram + synchronized validated syntax. |
| OWN-170-03 | Numbering: v1.7.0 CFA/SEM, v1.8.0 meta-analysis, v1.9.0 survival/counts/diagnostic accuracy, v1.10.0 causal. Historical records untouched. |
| OWN-170-04 | 44C–F stay deferred to the public v1.8 deadline; portable Windows qualification mandatory now. |
| OWN-170-05 | Bundle lavaan 0.7-4 (+ pbivnorm, quadprog; archived) and semTools (one pinned download) in the offline R library. |
| OWN-170-06 | Fable reviews at milestones: v1.6.4 corrections and the final integrated candidate (repeat to zero open P0–P2); fresh-context independent agents review each group A–E. |
| OWN-170-07 | Parallelism: maximum (6–8 agents) until the owner asks to slow down. |
| OWN-170-08 | Matched timing: target = final v1.7.0 portable; optional block = v1.6.3 (replaces v1.6.1); required baselines v1.4.0, v1.5.0, v1.5.1. Owner runs it. |

## Dependency plan and checkpoints
| Step | Workstream (branch) | Depends on | Checkpoint / output |
|---|---|---|---|
| 1 | v164/fix — AUD163-001, AUD163-002, time matrix + historical regressions | base | CP1: private corrective commit, red on 45b4b87 / green, diff, before/after evidence |
| 1 | v164/run — FREEZE163-02/03 runner root + interruption/cleanup/sealing | base | CP1 |
| 1 | v164/rec — v1.6.3 private archive mapping (34 refs), SX163OB manifest, register extension scaffold | base | CP1 |
| 1 | v170/infra — R packages (lavaan, semTools), SemModel definition, syntax allowlist parser, R generation, engine runner, result contract, persistence, invalidation | base | CP2: infra merged into dev/v170 |
| 1 | v170/oracle — independent numerical references (pure Python/NumPy, no lavaan) for all fixtures | base | frozen refs tests/fixtures/v170 |
| 2 | Independent verification of v1.6.4 corrections (fresh agent + Fable milestone) | CP1 | merge into dev/v170, correction tests repeated in integrated tree |
| 3 | v170/cfa (B), v170/sem (C), v170/meas (D: reliability/AVE/HTMT + invariance), v170/gui (A builder/diagram/syntax + E results/exports/teaching) | CP2 | each group: positive case, unsupported-input test, independent review |
| 4 | v170/integ — registration, assistant, reports, five R views, projects, stress | 3 | CP3: integrated tree green |
| 5 | v170/kit — ATA cases, acceptance kit, runner FQ170, owner bundle SX170OB, perf protocol v1.7.0 | 4 | |
| 6 | freeze — build, suite of record, Q1/Q2, real display, native R, registers, evidence; Fable final review | 5 | CP4: private qualified RC |

Estimated agent time: step 1 ≈ 3–5 h, step 2 ≈ 1–2 h, step 3 ≈ 4–8 h per group in parallel, step 4 ≈ 3 h, step 5 ≈ 3 h,
step 6 ≈ 4–6 h + review rounds. Owner-attended checks (real Excel §2.23, offline G4, matched timing) run after CP4.

## Test coverage
Tracker 03 rows C01–C04, A01–A03, B01–B08, C05–C08, D01–D04, E01–E03, Q01–Q03 map to test IDs in
docs/v1.7.0/verification_tracker_v1.7.0.csv. Each row gets route-level tests plus at least one negative control.
Numerical acceptance: algebra 1e-10; lavaan vs independent oracle estimates 1e-6 (ML/MLR point estimates and SE), fit
statistics 1e-6 relative, WLSMV vs independent DWLS reference 1e-5; tolerances predeclared here, never widened later.

## Requested deviations
None yet. Any deviation is recorded here before merging.
<!-- v170/cfa (group B) entries; DEV-170-01 (ML optimizer pin) is recorded by v170/path -->
- **DEV-170-B01 (cfa, MLR scaled test).** Predeclared: YB "h1 structured, observed A1". lavaan 0.7-4
  `lav_test_yb` sets `h1.information = "unstructured"` for `test = "yuan.bentler.mplus"` whatever
  `h1.information` says, and its h0 trace uses the observed (Hessian) information: a combination the oracle does not
  contain. Scaling factor 1.0073243 vs the oracle 1.0132318 (observed A1) / 1.0087674 (unstructured, expected A1);
  scaled chi-square, scaled CFI/TLI/RMSEA and the MLR SB2001 differences (B07) inherit it. ML statistics, MLR
  estimates and robust SEs agree to <= 1.3e-9. The options were not changed: the MLR scaled quantities are labelled
  "R-replay verified only" until the oracle adds this variant (owner / oracle question). Strict xfail tests
  `test_B02_mlr_scaled_test_vs_predeclared_variant`, `test_B07_mlr_sb2001_vs_predeclared_oracle_variant`.
- **DEV-170-B02 (cfa, WLSMV SE and test statistics).** The predeclared NACOV reading holds: lavaan's NACOV and DWLS
  weights equal the oracle `outer` variant to 9e-8 (not `hessian`), estimates and thresholds agree to 1.3e-7, and
  the scaled-shifted a / shift / tr(U Gamma) to 8e-8. But lavaan's DWLS chi-square is (N-1)/N times the oracle's
  N*sum w (r - rho)^2 (5.98413 vs 5.98912; baseline 3716.75 vs 3719.85), so the scaled-shifted chi-square
  differs by 7.8e-3, scaled CFI by 2.2e-6 and scaled RMSEA by 2.0e-5; the robust SEs differ by up to 3.2e-4
  (loadings / factor correlation) and 5.6e-5 (thresholds) - a sandwich convention not resolved here. Not tuned; labelled "R-replay verified only"; strict xfail
  `test_B04_wlsmv_se_and_test_statistics_vs_outer` (owner / oracle question).

## Predeclared reference variants (set 2026-12-23, before any app-vs-oracle comparison)
The oracle (v170/oracle 51ffe007) freezes labelled variants where lavaan conventions could not be confirmed without
lavaan. Rule: the app passes these options EXPLICITLY to lavaan and is compared only with the matching variant:
- ML/MLR: `information="observed"`, `h1.information="structured"`, `observed.information="hessian"`; ML test uses the N
  divisor (`likelihood="normal"`). Expected-information SEs are reported only where the app labels them as such.
- MLR scaled test: Yuan–Bentler (lavaan "yuan.bentler.mplus"), structured h1, observed A1 variant.
- WLSMV: NACOV variant is chosen by reading the lavaan 0.7-4 source/documentation (not by trying both against output);
  the reading is recorded in WS_CFA_NOTES.md before the first comparison.
A mismatch with the predeclared variant is a deviation recorded here, never resolved by switching variants afterwards.
Quantities without an independent reference (robust Brosseau-Liard/Savalei fit indices, MLR scaled test with FIML,
ordinal multigroup invariance + threshold test, designed non-convergence) are labelled "R-replay verified only /
no independent reference" in results registers unless a later reference is added.
