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
- DEV-170-01 (group C, 2026-12-24): lavaan's default optimizer (nlminb) stops early on the C06 serial model (estimates up
  to 3.2e-6 from the oracle; tightening nlminb gives non-convergence). All ML/MLR fits are pinned to
  `optim.method="BFGS"`, `control=list(reltol=1e-14)` (worst C06 gap 4.9e-9). Tolerance unchanged. Disclosure: the
  choice was made on lavaan's own gradient norm, but the probe that showed it also printed the oracle differences, so it
  was not blind. Accepted by the integrator as an optimizer convergence setting (not a reference-variant choice);
  convergence of every route under the pin is checked by groups B/C/D. Probe log kept in the private evidence.
- DEV-170-02 (group C): bootstrap intervals are percentile only (lavaan's bias-corrected type lacks the acceleration
  constant, so no BCa); owner question.
- DEV-170-D01 (meas, 2026-12-24; RESOLVED by DEV-170-03: the predeclared variant was not lavaan's statistic; D's MLR scaled differences are now compared with the corrected oracle variant lavaan_yb_mplus, the old-variant xfail is kept as history): MLR Yuan-Bentler (mplus) scaling factors from lavaan 0.7-4 with the predeclared options (information = observed, h1.information = structured) differ from every oracle variant (configural 1.003186 vs predeclared h1_structured_A1_observed 1.011819); the SB2001 differences inherit it (metric vs configural 2.7319 vs 2.7442). Recorded, not tuned: test_D02_mlr_scaled_difference_vs_oracle_predeclared_variant is xfail(strict). Cross-check that remains: lavTestLRT equals the SB2001 formula on lavaan's own per-model statistics (1e-8). Needs workstream cfa / oracle review of the oracle's structured-h1 A1 computation.
- DEV-170-D02 (meas, 2026-12-24; RESOLVED by DEV-170-01: under the app-wide BFGS / reltol 1e-14 pin the estimates agree within 1e-6, the xfail was removed): lavaan's default nlminb convergence leaves 3 of 154 compared estimates of the partial-invariance and D04 models 1.06e-6 to 1.23e-6 from the oracle (tolerance 1e-6; chi-squares within 1e-6 relative). Tolerance not widened, optimizer not changed (estimation settings are a cross-group decision); xfail(strict) test_D02_D04_partial_and_structural_estimates_vs_oracle_1e6. Probe: rel.tol 1e-11 / 1e-12 make nlminb report non-convergence; optim.method GN reaches 5e-8, BFGS reltol 1e-14 7e-10.
<!-- v170/cfa (group B) entries -->
- **DEV-170-03 (oracle correction, cfa; resolves meas DEV-170-D01).** The predeclared MLR variant ("h1 structured,
  observed A1") is not what lavaan computes for `test = "yuan.bentler.mplus"`, and none of the oracle's frozen YB
  variants was lavaan's statistic: lavaan 0.7-4 (`lav_test_yb`) forces the UNSTRUCTURED h1 information for A1 / B1 and
  takes the h0 term as sum f_g tr(Delta' B1(structured) Delta E^-1) with E the observed (Hessian) h0 information,
  while the oracle used one h1 point and (D'A1D)^-1. Correction (integrator instruction, 2026-12-24): new oracle
  variant `lavaan_yb_mplus` (tools/oracle170/semcore.py `yb_scaling_lavaan`, derived from first principles with the
  information choices read from the source; derivation and source references in WS_CFA_NOTES.md 0.3); old variants
  kept in the JSON, labelled "not lavaan's statistic" (`variant_notes`); all references regenerated (append-only:
  no existing value changed); oracle self-test added. The app's MLR options were NOT changed. App vs the corrected
  variant (1e-6 rel): scaled statistics, scaling factors, scaled CFI/TLI/RMSEA and baseline <= 1.6e-7 rel (single
  and four invariance steps); B07 SB2001 <= 1.6e-8 rel. The comparison with the old predeclared variant stays a strict
  xfail as history.
- **DEV-170-B02 (cfa, WLSMV SE and test statistics) - RESOLVED (review B round 1, integrator decision):** the
  differences were genuine lavaan 0.7-4 conventions, now made explicit and verified. NACOV / weights = oracle `outer`
  (9e-8); lavaan's DWLS objective is 0.5 (N-1)/N F (test T = (N-1) sum w e^2), the robust.sem vcov uses the observed
  (Hessian) bread (`information.bread = "observed"`, lavaan's WLSMV default, now pinned in the call and recorded in
  `lavaan_options`) and divides by N - G. New oracle variant `lavaan_wlsmv_observed_bread`
  (tools/oracle170/case_b04_d03.py `wlsmv_lavaan`, derived from first principles with the choices read from the
  source; old variants kept, labelled in `wlsmv_variant_notes`; regeneration append-only). App vs the variant: SE /
  CI / indices <= 6.4e-6 abs (1e-5), chi-squares <= 2.4e-7 rel (1e-6). Disclosed in WS_CFA_NOTES.md review round 1.

## Predeclared reference variants (set 2026-12-23, before any app-vs-oracle comparison)
The oracle (v170/oracle 51ffe007) freezes labelled variants where lavaan conventions could not be confirmed without
lavaan. Rule: the app passes these options EXPLICITLY to lavaan and is compared only with the matching variant:
- ML/MLR: `information="observed"`, `h1.information="structured"`, `observed.information="hessian"`; ML test uses the N
  divisor (`likelihood="normal"`). Expected-information SEs are reported only where the app labels them as such.
- MLR scaled test: Yuan–Bentler (lavaan "yuan.bentler.mplus"), structured h1, observed A1 variant.
  Clarification (v170/fix2, final review F-6, P4): for MLR the standard errors (`se = "robust.huber.white"`) and the
  scaled test (`test = "yuan.bentler.mplus"`) are lavaan 0.7-4's MLR defaults and are NOT passed by the single-model
  fit (the bootstrap refits pass their own `se` / `test`); the values in force are recorded in every result
  (`lavaan_options`) and asserted by test_v170_cfa_oracle, and the invariance route passes `test` explicitly. All other
  options above are passed explicitly.
- WLSMV: NACOV variant is chosen by reading the lavaan 0.7-4 source/documentation (not by trying both against output);
  the reading is recorded in WS_CFA_NOTES.md before the first comparison.
A mismatch with the predeclared variant is a deviation recorded here, never resolved by switching variants afterwards.
Quantities without an independent reference (robust Brosseau-Liard/Savalei fit indices, MLR scaled test with FIML,
ordinal multigroup invariance + threshold test, designed non-convergence) are labelled "R-replay verified only /
no independent reference" in results registers unless a later reference is added.
