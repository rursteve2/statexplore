# StatExplore v1.4.0 Beta.2 — Rev4 governing-scope extracts

Prepared 2026-12-09 for the Beta.2 consolidated corrective cycle (directive `StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md`, §2 and §10 item 4). Read-only extraction: no repository, package or annex was modified. Every quotation below is copied byte-for-byte from the named file with its 1-based line numbers (a leading UTF-8 BOM and CRLF line terminators, where present, are not shown; the CSV sources use CRLF) and the SHA-256 of the whole source file. `…` separates non-adjacent line ranges. The analysis paragraphs are the preparer's interpretation and are labelled as such; they are not owner decisions.

## 0. Source identity and integrity

- Original gated Rev4 package: `/mnt/e/sx_rev4_handoff/` (unpacked `StatExplore_v1.4.0_Gated_Master_Developer_Handoff_rev4`). `sha256sum -c SHA256SUMS.txt` run in that folder: all 84 listed files OK, no failure.
- Nested annexes (read with Python `zipfile`, extracted to `/mnt/e/sx_b2_work/scope/annex_extract/`; originals untouched):
  - `annexes/StatExplore_v1.4.0_Consolidated_Preparation_rev3.zip` sha256 `51b78087e81e4202a4bcad34f691f2a8658c427a1585bdf559759808200dc484`
  - `annexes/StatExplore_Application_Testing_Adapter_v0.2.0.zip` sha256 `e568e6c04111f8aecce336effe92f2aa2f7cbdb8f95a496c54a1c88d29b0a24b`
  - `annexes/StatExplore_Milestone0_Closure_and_Adapter_Intake.zip` sha256 `1998dd77750fdd33c84188e401c244930b326c9576955ff601b96dcb39b844d2`
- Byte identity of the unpacked copies quoted below with the annex originals (SHA-256 equal): Milestone A/B/C annexes (`approved/…`), `Statistical_Acceptance_Matrix_rev1.csv`, `Statistical_Capability_Matrix_rev5.csv`, `StatExplore_v1.4.0_Master_Feature_Specification_rev1.md`, `reference/Inherited_Gap_Register_rev5.csv`, `reference/Reference_Campaign_Index_rev5.csv`, `reference/Reference_Gap_Register_rev5.md` (Preparation_rev3.zip) and `reference/Acceptance_Test_Plan.md` (Adapter_v0.2.0.zip). Quotations therefore cite the `/mnt/e/sx_rev4_handoff/` path; the annex copy is identical.
- Precedence inside Rev4 (quoted in §4.1 below): the Rev4 master prompt controls gating/allocation; the approved annexes control mathematical contracts; QA_Policy_rev4 controls procedure. Later owner amendments are the alpha.4–beta.2 directives (`/mnt/e/Downloads/`, `/mnt/e/sx_a8_in/`, `/mnt/e/sx_b2_work/in/`). Developer/register documents in `/mnt/e/sx_b2_integ/docs` are quoted as *records of status*, not as owner amendments.
- `/mnt/e/Downloads/StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md` is byte-identical to the `/mnt/e/sx_b2_work/in/` copy (sha256 `bb77f02d…ecdf9`); `/mnt/e/sx_a8_in/` and `/mnt/e/Downloads/` copies of the Alpha.7 directive are identical (`1e7e39e6…649d`).
- **Not found in the supplied material:** the primary owner records for Priority 42A/44/45A (e.g. “Priority 45A Interim Acceptance Record Rev3”), i.e. the original wording of 45A-03, 44C–44F and 45A-07. They are quoted below only through the Beta.2 directive, the Alpha.7 directive (42A-02) and secondary evidence documents. The final record should attach the primary owner text.

## 1. C-08, ATA-W02, multinomial validation and bootstrap summaries

### 1.1 Governing Rev4 text

C-08 decision (master prompt and master feature specification):
**`/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md`** L119, L126 — sha256 `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af`

~~~~text
119: | C-01 | Retain existing AMD families and verified mixed/GEE; add all four A ordinary GLMs where eligible, survey configs individually; no unsupported mixed/GEE/survey combinations. |
…
126: | C-08 | Fixed candidate vs full discovery validation, train-only selection/preprocessing, group/time partitioning, seeds, outcome-specific metrics, leakage controls and limitations; fixed candidate after full discovery does not remove selection bias. |
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Master_Feature_Specification_rev1.md`** L47 — sha256 `11229fee913e66629271aa74d0a1718a55cc625e176335d0f86837c0a08a243a`

~~~~text
47: - C-08: fixed-candidate vs full discovery validation; training-only selection and preprocessing, appropriate independent/group/time split, seeds and exact partitions, outcome-specific metrics, leakage controls. Fixed-candidate validation after full-data discovery does not undo selection bias.
~~~~
C-08 detailed normative annex (Milestone C, approved without modification) and the C-01 family list:
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_C_Implementation_Draft_rev1.md`** L5, L8, L28–29 — sha256 `c1d093072d85a6e510fedc7c05a8ce5783260eee18db7f01bc296d450ff4a087`

~~~~text
5: Preserve Development Continuity rev2.4, all 28 PDS, seven G0–G6 gates, approved A/B decisions and consolidated scope. Corrective baseline must be explicitly accepted and independent adapter pilot verified before production feature work. Ordinary family fit, prediction and inference contracts must pass before discovery eligibility. Keep existing AMD workflows, history, validation, export privacy, exact transfer and tests 55–61. No future roadmap features by implication.
…
8: Retain verified Gaussian, binary/ordinal/multinomial logistic, mixed and GEE configurations. Add ordinary Poisson log, NB2 log, quasi-Poisson log and Gamma log only after A verification. Survey expansion limited to explicitly verified design/estimator combinations. No implied mixed/longitudinal versions of new GLMs. Nonparametric screening belongs in screening; margin tests in Analysis Builder. Registry must expose supported outcome, design, coding, link, offset, hierarchy, inference, prediction, validation and comparison options and reasons for refusal. Preserve family-specific coefficient/term/joint tests. Poisson/NB2 nested likelihood inference only when valid; boundary dispersion comparison must not use naive chi-square LRT. Quasi-Poisson uses verified dispersion-adjusted F inference, not ordinary likelihood LRT/AIC/BIC; Gamma inference follows verified A contract. Mixed fixed-effect likelihood comparison uses compatible ML fits; GEE uses validated Wald/QIC conventions. No failed fit silently substituted. Exposure offset is fixed coefficient log(exposure), positive finite exposure, retained across fits and prediction; count/mean ratios labeled correctly.
…
28: ## C-08 — Validation
29: Retain fixed-candidate and full discovery validation; clearly distinguish a prespecified candidate from one selected using full data (fixed-candidate CV does not undo selection bias). All selection, preprocessing, imputation if ever supported, scaling and tuning fit only within training partition; untouched test outcomes not used for choice. Group split by appropriate participant/cluster for new-group prediction; within-group forecast explicitly time ordered; no leakage across defined groups/time. Persist split identities and seed, stratification, train/test sample and all failure counts; reject impossible folds and class/level absence explicitly. Repeat discovery inside training for full procedure, nested tuning only verified. Bootstrap sampling unit appropriate to design; report failed replicates and stability, not naive post-selection inference. Metrics: Gaussian RMSE/MAE/out-of-sample R2 with denominator convention; binary AUC/Brier/log loss/calibration with event; multinomial class metrics and log loss; ordinal ranked probability score with order; count errors/deviance and exposure; Gamma response errors/deviance. Metric aggregation and missing prediction handling explicit; unavailable metrics marked unsupported. Compare same test data and target. No survey validation without verified design-aware sampling/metrics. Preserve existing export consent safeguards and clearly disclose derived row-level output.
~~~~
C-08 acceptance group (decision-level trace seed):
**`/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Acceptance_Matrix_rev1.csv`** L1, L24 — sha256 `41e2c36be2f7591f2e98d9db96317184f268911cfd8fe1807543b7b2cd4bfe68`

~~~~text
1: test_group,decision,approval,capability_links,reference_candidates,positive_acceptance,negative_controls,required_gates,status,binding
…
24: C-08,Validation,APPROVED 2026-11-29 without modifications,X09; X14,PF031; inherited 58/59,"Exact partitions, training-only discovery, metric definitions","Group/time leakage, invalid folds, wrong event",G0–G6 cumulative; G1 numerical where applicable; G2–G4 integration/replay/runtime,PLANNED — not executed,Expand into exact config + expected keys + tolerance + fixture hash + actual output path; independent review before execution
~~~~
W2.05 runbook and validation contract:
**`/mnt/e/sx_rev4_handoff/work_packages/W2_C+D.md`** L19 — sha256 `f8b261d0ce3858661446404581a0539f108c1f7f52c3e5b1f61072c2f5a04fa5`

~~~~text
19: Deterministic offline assistant asks study objective, outcome type/roles, measurement, dependence/repeated, time, survey and design, returns compatible methods, reasons, limitations and alternatives. Contradictions lead to clarification/refusal not automatic fit. Manual access remains. Use shared registry and versioned rules; test all decision branches and unsupported combinations, unknown/missing and override. Never call cloud LLM or infer design from p. Validation distinguishes fixed candidate (post-selection optimism disclosed) vs full discovery procedure (selection/preprocessing within training). Group/time splits preserve exact IDs, no overlap, temporal order and leakage; train-only factor levels, transforms, imputation (no new MI), model selection and thresholds. Use outcome-appropriate metrics and denominator, failed fits and partial/cancelled scope; resampling unit correct. Retain seeds/RNG and split/draw manifests, actual training/test model identities, predictions and uncertainty; do not use holdout to tune and report same as unbiased. Fable independently recomputes membership and metrics from raw predictions, mutate one value while preserving counts, verify rejected. Exact fit ID when fixed candidate; full procedure retrains explicitly. Do not claim validation removes selection bias by itself.
~~~~
**`/mnt/e/sx_rev4_handoff/contracts/Discovery_and_Visualization.md`** L13–14 — sha256 `2845f08fab1aa81552484dc30a1857db8a8741643e12e62fd14dc6d96174cfc7`

~~~~text
13: ## Validation and screening separation
14: For screening choose per-variable test based on declared design and types, not outcome data significance. Separate test family and adjustments from AMD. Show per-test roster and N, effects and CIs where verified, transfer only selected candidates; caution about exploratory inference and confounding. For validation choose fixed candidate vs full procedure before run; full procedure repeats all selection, preprocessing, tuning within training splits. For grouped/time validation no participant split across train/test unless explicitly supported design with correct estimand; preserve temporal order. Record training and test row/cluster IDs, seeds, realized n, preprocessing fit provenance, candidate selection, predictions and outcomes, metric formula/denominator and failure policy. Verify no leakage through global imputation, scaling, feature screening, category levels, target-derived transforms or cached fit; no new MI feature. Fixed candidate chosen using full data is not unbiased post-selection validation. Resampling uncertainty and bootstrap units reflect dependence. Failed folds/draws explicitly counted and policy applied; no silent deletion. Fable recomputes from raw artifacts without production comparator, mutates prediction/roster/metric to verify rejection.
~~~~
ATA-W02 and the related negative control NC14 (Acceptance_Test_Plan is “approved” per master L73, see §4):
**`/mnt/e/sx_rev4_handoff/qa_reference/Acceptance_Test_Plan.md`** L17–22, L29, L34, L58 — sha256 `4a1f96cb9f8efb056df7309e665b780dcf774d3adc60db82fc1b7968200450fa`

~~~~text
17: ## Seven corrective-risk workflow anchors for future regression reuse
18: 
19: | Case family | Required observable evidence | Independent check / negative control |
20: |---|---|---|
21: | ATA-W01 / AUD135-01 | Typed verifier results and exact row/term/candidate identities | Finite vs signed infinity vs invalid text; mutated p/IDs must fail |
22: | ATA-W02 / AUD135-02 | Bootstrap draw manifests, realized sizes, trace, coefficient/prediction/stability summaries | Independently recompute from draws and declared candidate universe; mutate one summary value while preserving row count; failed and empty-valid draws |
…
29: Use exact synthetic data and expected values from the original audit evidence/master prompt when binding W07, not a recreated substitute. Inherit all named audit tests, not only these anchors. Preserve v1.3.6 master prompt precedence.
…
34: - Validation: grouped/time splits with independent row/cluster IDs, no leakage, preprocessing learned within training, procedure versus fixed-model validation distinguished; bootstrap/holdout/fold metrics and uncertainty, failed fits/denominators and saved artifacts.
…
58: | NC14 | App returns incomplete bootstrap or validation scope as complete | FAIL manifest/count/identity |
~~~~
**`/mnt/e/sx_rev4_handoff/work_packages/W0_Adapter.md`** L32 — sha256 `474c8ae2d1128a4e9ce58dbcf29453d069c4516ce94379fd761658888996486b`

~~~~text
32: Map ATA-W01–07, inherited AUD134/135/136/140 and tests 55–61 to actual cases, not just counts. Reuse valid unchanged evidence with exact hashes and rationale; run all affected paths on candidate. W01 verifier typed results, W02 bootstrap draw manifests and summary recomputation, W03 stale export/consent, W04 cancelled validation and committed IDs, W05 budget boundary and cache, W06 worksheet identity, W07 historical ordinary export wrong view (original synthetic fixture and 9.7 vs 10.3 same n example from original audit). Verify required GUI behavior using Qt actual actions and installed/frozen path where applicable; distinguish headless A1 from A2 workflow and A3 UI. Cover A4 offline and matched performance as required; old owner run only qualifies exact current frozen QA pilot. Test source and frozen output parity, GUI display vs raw, row order, copy/export, historical/new settings, cancellation and progress. Retain all prior corrective cases; if requirement cannot be met, record BLOCKED and resolve or escalate; no mandatory gap waiver. No expansion into W1.
~~~~
**`/mnt/e/sx_rev4_handoff/testing/Testing_and_Evidence.md`** L44, L55 — sha256 `8c3b6205acbf28d66290a0b74d1729384a4d38fb303c30b9975cf66d3e2c2daf`

~~~~text
44: | NC14 | Incomplete bootstrap/fold/cancelled validation labeled complete; exact planned/attempted/committed scope fails. |
…
55: ATA-W01–07 original audit anchors remain: typed verifier; bootstrap realized draw summaries; stale export and consent; interrupted validation scope; budget edge; worksheet identity; historical ordinary replay on original sample. Map inherited requirements and tests 55–61 to exact case IDs and original fixtures; preserve qualifications 47C/51B/52D. Additional testing for each new surface: invalid measurement override, wrong formula/offset, reference/coding change, same N different sample, unsupported method path, extreme p sort/adjust, cancellation before/after commit, cache mutation, stale UI signal, history view vs current config, export consent toggled, disk/permission fault, project migration, clean R replay and wrong identity refusal, package missing and offline environment. Include actual GUI assertions (selection/key not screenshot only), row/term/candidate counts, display/copy/export roundtrip. Studio numerical payload and layer verification separately from visual quality. Independent test of verifier must not use same helper for actual and expected (common-mode bug). Test mutation changes just one semantic value while row count and hashes appear valid. Test invalid/corrupt archives without touching owner data.
~~~~
Multinomial in the ordinary-regression contract (C42, not validation) and the C42 capability row:
**`/mnt/e/sx_rev4_handoff/contracts/Statistical_Contracts.md`** L23 — sha256 `9cda06ccc46fee532d518d43001bc2a51932d6eae5ccc9451812f53065ced346`

~~~~text
23: Linear regression use actual model matrix and fit sample, intercept/coding and rank; coefficient and covariance keyed, residual df, fit metrics per native. Nested model tests require same sample, compatible design, true nesting and method. Hierarchical block contribution distinguish full vs reduced and effect definition. Binary logistic event and reference explicit; exp(beta) OR not risk ratio, probabilities via inverse link, marginal RR/RD only approved specific calculation. Detect separation/convergence, sparse levels, alias, huge coefficients; no automatic bias correction. Ordinal clm threshold sign convention and proportional odds (test only supported diagnostic), category order and probabilities; multinomial native nnet reference and per-category coefficients, covariance and prediction probability sum. No causal interpretation from observational regressions. Mixed and GEE inherited paths retained, no newly advertised advanced variants; verify native ML/REML, grouping/time, covariance, conditional/marginal and convergence. Survey later C design-based estimator distinct.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Capability_Matrix_rev5.csv`** L1, L43 — sha256 `400416f8afbbc2be152abc6b64f509d8886cd27ea6b63dd9892d326dc0f76b71`

~~~~text
1: id,name,milestone,action,source_route,reference_candidates,remaining_checks,application_status
…
43: C42,Multinomial logistic,A,A preserve/enhance existing,multinom_reg,PF024:multi.*,"Reference and category coefficients/probabilities, convergence, sparse categories.",NOT ESTABLISHED by this preparation; inherited behavior retained
~~~~
Rules on N/A, unsupported routes, severity and conflicts:
**`/mnt/e/sx_rev4_handoff/contracts/Architecture_and_Data_Contracts.md`** L14 — sha256 `0c7239cc21541bc5b504bb6e366172fe89ac8151fbe1c050c92b0f403c17c46f`

~~~~text
14: One authoritative capability/configuration registry, stable C/P/X IDs from approved matrices; preserve inherited production method IDs as aliases, not renamed labels. Separate feature status (retained legacy / proposed / implemented-unverified / verified-supported / unsupported) from execution status (ok/warning/invalid/nonestimable/failed/blocked/cancelled/partial). Configuration must encode valid outcome/predictor scales, design/roles, formula hierarchy, estimator/engine/link, contrast and effect direction, covariance, inference distribution/df, CI, null/alternative/margins, offset and weights semantics, package constraints, available operations (ordinary, AMD, screening, diagnostics, comparison, code, plot, prediction). Require exact configuration-level evidence before enabling new routes. Legacy support is not blanket newly verified status. Centralize eligibility and reason codes; UI disabled reason, worker rejection, code/replay, export, transfer and plot must agree. Invalid or unknown config must fail closed rather than fall back. If a user changes treatment to continuous, retain ordinal/nominal original metadata and explicit override; do not auto-promote variables. Use preflight to catch impossible combinations before expensive runs. Add registry parity tests: iterate advertised configs across surfaces, perturb one field, verify same refusal reason and zero fit side effects. Fable compares registry with actual R calls and UI selectors, including direct invocation bypass.
~~~~
**`/mnt/e/sx_rev4_handoff/testing/QA_Policy_rev4.md`** L17, L23 — sha256 `a8ec38e91db975c0c0441fd65314bf36f550ec97f8f288a489fa960aeae3a0a6`

~~~~text
17: Require complete coverage of predeclared applicable requirements and supported configurations. A single accurate check is worth more than many duplicated or weak checks. Do not multiply identical assertions merely to inflate counts. Confidence cannot be expressed as a scientifically calibrated probability of zero bugs from test totals; use a gate-based evidence scorecard and report residual risks. Tests should fail for a plausible incorrect implementation. Distinguish independent R reference verification, actual source app/R, frozen app, actual GUI, offline and installed execution. Mock, reference-only or static inspection is not proof of runtime correctness. A mandatory missing case is HOLD, not an exception. Legitimate N/A requires a written mapping to approved support boundaries and external review; exclusions are not passes. Unexpected warnings, crashes, flaky tests, skipped/xfail mandatory tests and unresolved discrepant observations are HOLD until resolved. Expected refusal or expected warning passes only when the exact predeclared behavior is observed and side effects meet contract.
…
23: - P0: critical integrity, safety/privacy or pervasive result corruption. P1: major functional/statistical failure, wrong sample/fit/estimand, material data disclosure or lost results. P2: moderate material functional or reliability failure, including missing required behavior. Severity follows impact, not implementation effort. P3: minor; only demonstrably cosmetic exceptions permitted. P4: enhancement outside current approved scope. A missing required test is a coverage blocker even when no confirmed defect exists.
~~~~
**`/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md`** L19, L52 — sha256 `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af`

~~~~text
19: Fable reviews every implementation group (predeclared contract + changed code + evidence), every correction, each A/B/C/D milestone and cumulative package candidate. Use R0–R11, with repeated correction cycles until gates pass, dedicated stress/reliability testing and two consecutive complementary final qualification rounds on immutable candidate. No arbitrary round cap; escalate persistent blockers. Mandatory gates are unchanged; the developer may use internal test builds and commits freely within authorized scope. A dependency fails if its required verification is absent or incompatible. Do not let later code rely on an unverified feature. At W0, W1, W2 and W3 stop for independent review and explicit owner approval; W4 needs approval of the exact publishable artifacts. Zero unresolved P0–P2 at acceptance; P3 fix unless demonstrably cosmetic and explicitly owner-approved for the exact candidate; P4 only genuine out-of-scope enhancement. Missing mandatory evidence blocks regardless of severity. If a new finding invalidates earlier evidence, invalidate and rerun relevant scope. Never grant exceptions by reducing coverage, setting N/A or labeling unsupported required functionality as future work. Keep alpha.2 immutable. Version labels are proposed, release count conditional. No separate public 1.3.7 or 1.4.1. No unapproved expansion into MI, agreement/EFA, ML, advanced longitudinal or other future areas.
…
52: If provisions conflict, preserve original source documents, record the exact conflict and its statistical/engineering consequences; do not silently choose a weaker contract. Seek owner approval for a genuine scope change or unresolved scientific decision; do not use a scope change or exception to waive a known P0–P2 defect or missing mandatory evidence. Only cosmetic P3 exceptions qualify under QA4-01. Approved statistical direction does not need repeated approval. Do not infer scope from a package merely being installed or a future fixture existing.
~~~~
Precedent for typed unavailability instead of zeros (C45 row of the Milestone A annex):
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_A_Statistical_Implementation_Draft_rev1.md`** L130 — sha256 `000a6679bf22a6adfb2e2311dd623af607f8ec00c5f49f1b275f2372e17eecc2`

~~~~text
130: | C45 | `stats::glm(family=quasipoisson(link="log"))`, Var=phi*mu | Pearson phi=chi²_Pearson/df_resid; t with residual df, Wald CI | exp(beta); nested quasi F=((D_R−D_F)/q)/phi_F on same rows/offset/design. No ordinary LL/AIC/BIC/LRT, no AIC-derived ranking. Typed unavailable, not zeros |
~~~~
### 1.2 Later amendments and status records

Origin of AUD135-02 (v1.3.6 corrective instruction):
**`/mnt/e/Downloads/StatExplore_v1.3.6_Development_Instructions.md`** L27 — sha256 `1c16c2c938edd97cebd041ed6005663c028f61f5720c49191a2301de9a5bb8fa`

~~~~text
27: - **AUD135-02 (P2):** Incomplete independent verification of exported statistical evidence, including bootstrap summaries and coefficient-level results.
~~~~
Historical non-availability of resampling stability for multinomial searches (v1.1.0 release notes):
**`/mnt/e/sx_b2_integ/docs/RELEASE_NOTES_v1.1.0.md`** L55–57 — sha256 `ac1a32610311e889d54600cc36554e3ed5bdfdde6702412c65c8f38c192fba70`

~~~~text
55: See README §10. In short: multinomial mixed models are approximate (PQL); repeated-measures discovery is
56: Gaussian only; resampling stability is not yet offered for ordinal/multinomial searches; source packages
57: with compiled code need Rtools; not yet tested on a freshly installed Windows machine.
~~~~
Owner directives — Alpha.5 REQ-05, Alpha.6 decision 1, Alpha.7 42A-02:
**`/mnt/e/Downloads/StatExplore_Alpha5_Consolidated_Correction_Directive_rev1.md`** L44 — sha256 `85a62f20505e1a982be233d67e29922bb8ca352eb638aa6cf3dcac51b6e4a921`

~~~~text
44: | REQ-05 (C-08/X09) | Fix split verification; complete approved eligible family metrics, training-only full procedure, group/time splits, fit budget, failed-fold accounting and native forecasts. Reconcile missing ordinal/multinomial metrics and survey-aware/GLMM or other unsupported configurations against eligibility contracts; unsupported routes must refuse explicitly. |
~~~~
**`/mnt/e/Downloads/StatExplore_Alpha6_PreBeta_Correction_Directive_FINAL_rev3.md`** L25, L37 — sha256 `faf4e44e57dbc0b9d3701729c25d09824a762cc678c103a06b378bd2c8e39635`

~~~~text
25: | REQ-05 | Strict validation identities; complete C-08 required metrics, eligibility and leakage controls per decision 1. |
…
37: 1. **AMD validation:** Implement required ordinal ranked probability score and multinomial class metrics/log loss, preserving class order, missing predictions and aggregation. Qualify design-aware survey and eligible GLMM/CLMM configurations only with verified sampling, estimands and metrics. Explicitly refuse unqualified combinations; map any remaining mandatory gap to a correction rather than blanket waiver.
~~~~
**`/mnt/e/Downloads/StatExplore_Alpha7_PreBeta_Correction_Directive_FINAL_rev2.md`** L27 — sha256 `1e7e39e696739ce89d0ede609e1db1be011b0edc953434d79e79f2ea19e7649d`

~~~~text
27: 42A-02 **Advanced AMD validation:** approved explicit v1.4 scope amendment to defer currently unqualified GLMM/CLMM/MMRM and survey AMD validation only, with stable explanatory refusal, capability registry/UI/teaching/release notes parity. No loss of existing eligible ordinary Gaussian, grouped/time Gaussian longitudinal, binary, count, Gamma, ordinal/multinomial paths or fixed/full discovery distinction. No substitution of model or target. C-08 requires training-only selection/preprocessing, group/time separation, appropriate sampling unit, failure roster, metrics and identities; no survey without verified design. For any previously approved eligible configuration affected by deferral, enumerate exact config/contract and consequence; obtain explicit owner resolution rather than deem it implemented. Future contract must define estimand, new vs existing groups, marginalization, design weights/sampling, aggregation and uncertainty before development. Deferral is a scope decision, not pass evidence.
~~~~
Developer status records (not owner decisions):
**`/mnt/e/sx_b2_integ/docs/v1.4.0-alpha.7/WS_V_NOTES.md`** L109, L122–128 — sha256 `12710504223f11f119264d2e073ed37f0a22db767e961760ae15a7b400445341`

~~~~text
109: | Multinomial (multinom) | single-level | holdout, K-fold, forecast; bootstrap selection frequency only | supported, verified (alpha.7); per-coefficient bootstrap estimands unavailable (n_coef 0: one coefficient per class contrast, not summarized) |
…
122: 
123: 1. GLMM validation (`amd.validation.family.glmm`) — required marginal / conditional prediction estimand not defined.
124: 2. CLMM validation (`amd.validation.family.clmm`) — same, for class probabilities.
125: 3. mmrm validation (`amd.validation.mmrm`).
126: 4. Survey-design-aware validation (`amd.validation.survey`) — AMD has no survey searches; C-08 permits none without
127:    verified design-aware sampling / metrics.
128: 5. Multinomial bootstrap per-coefficient estimand summaries (selection frequency is reported).
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/WS_VAL_NOTES.md`** L131 — sha256 `144c668babb6a60716f976683fbae54e939fe5f31dac860d70762539d21dc777`

~~~~text
131: - Multinomial bootstrap per-coefficient estimands: unchanged known gap from alpha.7 (not part of 42A-02).
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/BETA1_FINAL_EVIDENCE_RECONCILIATION.md`** L233–250 — sha256 `fe04c9337376c4eb34b7f0c79f0a433c3a212475fa1f9a345d9bca8c7f70e1e3`

~~~~text
233: ## 8. Multinomial AMD validation — bootstrap coefficient estimands
234: 
235: - **Behaviour at c311f9b.** For a multinomial (`nnet::multinom`) search, `stats::coef()` returns a class × term matrix;
236:   `sx_val_coef` (`discovery/validate.py:914-929`) keeps columns by `names(b)`, which is NULL for a matrix, so every draw
237:   records `n_coef = 0`: bootstrap coefficients and the "Bootstrap estimands" table are empty, and the table is omitted
238:   from the result (`tables.tab` skips empty tables). Selection frequency and selection stability over draws, held-out
239:   class-probability metrics (log loss, multiclass Brier, accuracy, per-class) and the fresh-R replay of all of them are
240:   produced and verified (`tests/test_a7_valid.py::test_owner_decision_1_categorical_forecast_and_bootstrap[multinomial]`,
241:   `…_multinomial_validation_preserves_class_order`, passed at c311f9b).
242: - **Not a loss of prior required capability.** v1.3.6 validated only Gaussian, binary, LMM and GEE searches
243:   (`SUPPORTED_FAMILIES`, v1.3.6 `discovery/validate.py:55,152`); alpha.5 the same; alpha.6 refused multinomial
244:   explicitly (`amd.validation.family.multinomial`, asserted by alpha.6 `tests/test_a6_val.py:563-575`). Multinomial
245:   validation first appeared in alpha.7 (owner decision 1) with class-probability metrics and selection stability; no
246:   release ever produced multinomial bootstrap coefficient estimands.
247: - **Disclosure — not explicit at c311f9b.** It is stated only in developer notes (`docs/v1.4.0-alpha.7/WS_V_NOTES.md`
248:   table and gap 5; `docs/v1.4.0-beta.1/WS_VAL_NOTES.md:131`), not in the application, the release notes or capability
249:   row C-08, and the "Bootstrap estimands" caption promises "one row per coefficient". The independent audit rates this
250:   P2 (BETA1-AUD-05). Disclosed now in README "Known limitations" and the register addendum (C-08 note). An in-app note
~~~~
Beta.2 directive (current owner direction):
**`/mnt/e/sx_b2_work/in/StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md`** L23, L60–66, L134 — sha256 `bb77f02dfe6a1136fa955c2b66915e1dd02734f0b231fd74ed85dc984d5ecdf9`

~~~~text
23: | 45C-D03 | Correct AUD-05 disclosure, reporting/export and non-vacuous replay. Conditional limited deferral of multinomial category-specific coefficient bootstrap summaries only if consistent with binding C-08 and ATA-W02; see §4. |
…
60: ## 4. AUD-05 — Multinomial bootstrap coefficient estimands
61: 
62: At Beta.1 `discovery/validate.py:914–929`, `names(b)` assumes a coefficient vector, whereas multicategory `coef(multinom)` is a class × term matrix. Draws can record zero coefficients and replay can compare empty records. Preserve supported multinomial fitting, class-probability validation (class order, event/reference semantics, log loss, multiclass Brier, accuracy, per-class metrics), selection frequency/stability, scope/partition and actual reproducible R replay. No regression in ordinary, ordinal or other eligible validation paths.
63: 
64: Proposed narrow residual scope: category-specific multinomial bootstrap coefficient summaries are unavailable (never a prior implemented capability; multinomial validation was previously refused). This may be deferred only if C-08 and ATA-W02 and all approved configurations permit it, or after explicit owner amendment. Provide exact clause crosswalk, not merely a COVERED label or historical nonexistence argument. If required, present a targeted owner decision with impact and implementation options before freezing; do not assume authorization to waive. Do not hurriedly implement new estimands just to fill a table.
65: 
66: Mandatory correction even if deferral allowed: explicit in-app status before/at analysis and in results, reports, capability registry, README/release notes and export manifests; no misleading promise of per-coefficient rows, no zero interpreted as estimate, no claim of successfully replayed unavailable estimand. Represent unavailability distinctly from failed draw, empty valid draw, missing data and supported estimand. Version any contract changes explicitly, preserving historical records and compatibility; no hidden refit. Test new and historical records, correct disclosure, valid and failed draws, missing categories, class/reference order, all supported metrics and stability, seed/replay, negative mutation of supported summaries, missing/altered unavailability status, and contrast with eligible non-multinomial coefficient summaries. Existing ATA verdict vocabulary must not be changed without authorized contract revision.
…
134: - 42A-02 and 45A-03: limited deferred GLMM, CLMM, MMRM and survey AMD validation; specific PB-D02 scope acknowledged; stable refusal, historical records preserved; do not remove ordinary eligible Gaussian, grouped/time Gaussian longitudinal, binary/count/Gamma/ordinal/multinomial or fixed/full discovery distinctions.
~~~~
### 1.3 Analysis (preparer's interpretation)

**Does any binding clause require category-specific multinomial bootstrap coefficient summaries?** No clause found.

1. **C-08** (master L126, MFS L47, Milestone C L29, W2.05, D&V L14) requires: fixed-candidate vs full-procedure distinction, training-only selection/preprocessing, group/time partitioning, seeds/partitions, failure counts, a design-appropriate bootstrap unit with *“report failed replicates and stability, not naive post-selection inference”*, and outcome-specific **metrics** — for multinomial exactly *“multinomial class metrics and log loss”*; *“unavailable metrics marked unsupported.”* No C-08 text names bootstrap coefficient summaries, for multinomial or any family.
2. **ATA-W02 / AUD135-02** (ATP L22, W0 L32, T&E L55) is a **verification obligation on evidence the application exports**: *“independently recompute from draws … mutate one summary value … failed and empty-valid draws”*. Its origin (v1.3.6 instructions L27) is *“Incomplete independent verification of exported statistical evidence, including bootstrap summaries and coefficient-level results.”* It defines the evidence that must be independently recomputable when produced; it does not add an estimand to a family. At v1.3.6 multinomial searches had no validation at all (reconciliation L242–246; v1.1.0 notes L56), so W02 could not have been written against multinomial coefficient draws.
3. **Statistical_Contracts L23** (*“multinomial native nnet reference and per-category coefficients, covariance and prediction probability sum”*) governs the **ordinary C42 fit**, not AMD validation resampling. It is relevant only in that any multinomial coefficient output must be keyed per category (class × term), never collapsed.
4. **Later owner amendments** only added multinomial *metrics*: Alpha.5 REQ-05 (*“Reconcile missing ordinal/multinomial metrics”*), Alpha.6 decision 1 (*“multinomial class metrics/log loss, preserving class order”*), Alpha.7 42A-02 (*“No loss of existing eligible … ordinal/multinomial paths”*). None requires coefficient summaries. 42A-02 deferred only GLMM/CLMM/MMRM/survey validation; it does **not** cover this gap, and its last sentences require that any affected eligible configuration be enumerated and resolved explicitly — the alpha.7 developer gap 5 (WS_V_NOTES L128) was never put to the owner, hence BETA1-AUD-05.

**What the clauses do require of the multinomial bootstrap path (mandatory, independent of any deferral):**
- ATA-W02 / NC14 / QA_Policy §2: a replay that compares two empty coefficient records is a vacuous pass and must not be reported as verification (*“Tests should fail for a plausible incorrect implementation”*; NC14 *“incomplete bootstrap … scope labeled complete”*). Supported summaries (selection frequency/stability, class-probability metrics) must be recomputed from draws, with one-value mutation and failed/empty-valid draw controls.
- Architecture §3 L14, Milestone C L8 and A-06: unavailability must be an explicit status/reason code that agrees across UI, worker, code/replay, export and registry, distinct from execution failure (status vocabulary `ok/warning/invalid/nonestimable/failed/blocked/cancelled/partial`).
- Milestone A C45 precedent (*“Typed unavailable, not zeros”*, Milestone A L130): no zero may stand for an unavailable coefficient.
- QA_Policy L17: *“Legitimate N/A requires a written mapping to approved support boundaries and external review”* — the disposition must be written up as a clause crosswalk and externally reviewed.
- QA_Policy L23: AUD-05 is a P2 (*“missing required behavior”* / misleading availability) and cannot be waived; the correction (disclosure + non-vacuous replay) is mandatory.

**Proposed disposition (per directive §4):** multinomial **category-specific bootstrap coefficient summaries = UNAVAILABLE (typed, by design, reason code)**; not a failed draw, not an empty valid draw, not missing data. Disclose before/at analysis, in results, report, capability registry (C-08 row), README/release notes and export manifest; caption no longer promises “one row per coefficient” for multinomial; replay verifies the supported summaries non-vacuously and verifies that the unavailability status is present and unaltered (negative controls: status removed/altered, fabricated coefficient rows, zero rows). Versioned contract change for the record field; historical Beta.1 records remain readable and are labelled as produced before the status existed. Keep selection frequency/stability and all class-probability metrics (no regression of 42A-02 eligible paths).

**Conflict with any clause:** No. The disposition is consistent with C-08 (*“unavailable metrics marked unsupported”*), ATA-W02 (applies to summaries actually produced) and 42A-02 (no loss of the eligible multinomial path). Two alternatives **would** conflict: (i) removing bootstrap validation for multinomial entirely (loses verified selection stability → conflicts with 42A-02 *“No loss of existing eligible … multinomial paths”*); (ii) keeping the silent empty table/replay (conflicts with ATA-W02, NC14, QA_Policy §2 and AUD-05 P2).

**Owner decision needed:** Not strictly (no binding requirement is waived). Because the gap was previously undisclosed and 45C-D03 allows deferral *“only if consistent with binding C-08 and ATA-W02 … or after explicit owner amendment”*, a short confirmation is recommended for the record. Draft:

> **OD-B2-01 (confirmation of scope boundary, not a waiver).** *Clauses:* Acceptance_Test_Plan.md L22 (ATA-W02 “coefficient/prediction/stability summaries”); C-08 (master L126; Milestone C L29). *Finding:* BETA1-AUD-05 (P2). *Impact:* multinomial AMD validation offers selection frequency/stability and class-probability metrics; per-category bootstrap coefficient summaries are not produced. *Options:* **A (recommended)** confirm that ATA-W02 applies to summaries the application produces; multinomial category-specific bootstrap coefficient summaries are typed UNAVAILABLE with full disclosure and non-vacuous replay of supported metrics/stability (no new estimand, no new dependency, no ATA verdict-vocabulary change). **B** require implementation in v1.4.0: new class × term estimand contract (reference category, classes absent from a resample, aggregation, interval method), new independent reference, versioned ATA contract, re-execution of C-08 qualification — a major statistical expansion under 42A-06. **C** refuse bootstrap validation for multinomial — not recommended (removes verified stability; conflicts with 42A-02).

### 1.4 Summary — item 1
- **Governing text:** master L126; MFS L47; Milestone C L8, L29; W2.05; D&V L14; ATP L22/L58; W0 L32; T&E L44/L55; Statistical_Contracts L23; QA_Policy L17/L23; Architecture L14.
- **Later amendments:** Alpha.5 REQ-05; Alpha.6 decision 1; Alpha.7 42A-02 (+ 45A-03 via Beta.2 directive L134); Beta.2 directive 45C-D03 and §4.
- **Proposed interpretation:** no binding requirement for multinomial category-specific bootstrap coefficient summaries; typed UNAVAILABLE + disclosure + non-vacuous replay satisfies C-08/ATA-W02.
- **Conflict:** No (alternatives (i)/(ii) above would conflict).
- **Owner decision needed:** No (strictly); optional confirmation OD-B2-01 drafted.

## 2. C23 / C27 typed-record coverage (A-02, A-06)

### 2.1 Governing Rev4 text

Capability rows (action *“A preserve/enhance existing”* — not the *“Retain inherited / later milestone as scoped”* action used for C47/C52):
**`/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Capability_Matrix_rev5.csv`** L1, L24, L28 — sha256 `400416f8afbbc2be152abc6b64f509d8886cd27ea6b63dd9892d326dc0f76b71`

~~~~text
1: id,name,milestone,action,source_route,reference_candidates,remaining_checks,application_status
…
24: C23,Chi-square independence,A,A preserve/enhance existing,assoc_table,PF002:chi_square_sparse; PF011:PF011_2x2; PF022,"Pearson no correction, margins, sparse warning; verify Yates, larger tables and effect definition.",NOT ESTABLISHED by this preparation; inherited behavior retained
…
28: C27,2x2 effect measures,A,A preserve/enhance existing,assoc_2x2,PF011:PF011_2x2; PF022:rd.* / rr.* / fisher.*; PF002,"Signed RD, OR, RR, zero-cell and conditional-vs-sample effects; corrections and design interpretation.",NOT ESTABLISHED by this preparation; inherited behavior retained
~~~~
**`/mnt/e/sx_rev4_handoff/testing/Capability_Contract_Register.csv`** L1, L24, L28 — sha256 `3c0104ea292ba9cf66b0983294953b9bef24238194554e4d013e32386f5341bc`

~~~~text
1: id,name,milestone,action,source_route,reference_candidates,remaining_checks,application_status,contract_id,exact_configuration,exact_fixture_member_sha256,oracle_case_and_keys,tolerances_and_reason,effective_native_call,actual_observation_path,status,fable_review,external_review
…
24: C23,Chi-square independence,A,A preserve/enhance existing,assoc_table,PF002:chi_square_sparse; PF011:PF011_2x2; PF022,"Pearson no correction, margins, sparse warning; verify Yates, larger tables and effect definition.",NOT ESTABLISHED by this preparation; inherited behavior retained,CON-C23,,,,,,,NOT_RUN,PENDING,PENDING
…
28: C27,2x2 effect measures,A,A preserve/enhance existing,assoc_2x2,PF011:PF011_2x2; PF022:rd.* / rr.* / fisher.*; PF002,"Signed RD, OR, RR, zero-cell and conditional-vs-sample effects; corrections and design interpretation.",NOT ESTABLISHED by this preparation; inherited behavior retained,CON-C27,,,,,,,NOT_RUN,PENDING,PENDING
~~~~
Check cards CON-C23 / CON-C27:
**`/mnt/e/sx_rev4_handoff/contracts/Capability_Check_Cards.md`** L159–164, L187–192 — sha256 `335556bea613bd442572d45754cc40245b7cbe84c313b1015580cd23966429d0`

~~~~text
159: ## CON-C23 — Chi-square independence
160: **Allocation:** A; **Action:** A preserve/enhance existing.
161: **Inspection lead:** `assoc_table`.
162: **Candidate reference:** PF002:chi_square_sparse; PF011:PF011_2x2; PF022.
163: **Specific acceptance gap / Fable challenge:** Pearson no correction, margins, sparse warning; verify Yates, larger tables and effect definition.
164: Before enabling the applicable new route, bind exact configuration, canonical input/sample or design assumptions, native method, mandatory semantic output keys and per-key tolerance to the approved annex; run a positive case and a targeted adverse case for the gap above. Retain baseline behavior unless an approved change applies. Record native versus presentation/replay evidence separately; never infer support from reference presence. For inherited/future-only routes preserve existing behavior rather than expand.
…
187: ## CON-C27 — 2x2 effect measures
188: **Allocation:** A; **Action:** A preserve/enhance existing.
189: **Inspection lead:** `assoc_2x2`.
190: **Candidate reference:** PF011:PF011_2x2; PF022:rd.* / rr.* / fisher.*; PF002.
191: **Specific acceptance gap / Fable challenge:** Signed RD, OR, RR, zero-cell and conditional-vs-sample effects; corrections and design interpretation.
192: Before enabling the applicable new route, bind exact configuration, canonical input/sample or design assumptions, native method, mandatory semantic output keys and per-key tolerance to the approved annex; run a positive case and a targeted adverse case for the gap above. Retain baseline behavior unless an approved change applies. Record native versus presentation/replay evidence separately; never infer support from reference presence. For inherited/future-only routes preserve existing behavior rather than expand.
~~~~
Milestone A annex — milestone allocation, registry statuses (incl. `retained_legacy`), typed result contract, C23/C27 method contracts, A-06 summary:
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_A_Statistical_Implementation_Draft_rev1.md`** L13–14, L23, L25–36, L77, L81, L165 — sha256 `000a6679bf22a6adfb2e2311dd623af607f8ec00c5f49f1b275f2372e17eecc2`

~~~~text
13: - A1 — shared capability registry, typed result/estimand/provenance records; backwards-compatible adapters for existing results, common inference/effect/interval schema, independent adapter extensions and test manifests. Do not rewrite working estimators wholesale.
14: - A2 — existing ordinary tests and regression enhancements (C01–12, C15–17, C23–24, C27, C40–42); new correlation/categorical methods C18–22, C25–26; nonparametric C28–37; margin tests C38–39.
…
23: One authoritative registry, stable existing C/P/X IDs and production keys, one record per method plus supported configuration variants. Keep capability ID distinct from UI label and fit engine. Store version, design requirements (independent, paired, complete blocks, clustered, survey), outcome/predictor scales, permitted roles, link, fit/estimator, inference/df/covariance/CI conventions, options/defaults, sample policy, effect and plot payload capabilities, packages/version compatibility, available operations (ordinary fit, AMD, screening, code, predictions, plotting, comparison), limitations and independent evidence IDs. Ordinary, AMD and plot eligibility independent; a supported ordinary fit does not imply AMD eligibility. A config states `proposed`, `implemented_unverified`, `verified_supported`, `unsupported`, or `retained_legacy` with reason; execution status separate (`ok`, `warning`, `invalid_input`, `nonestimable`, `fit_failed`, `blocked_dependency`, `cancelled`, `partial`). Names illustrative; normalize with current schema rather than breaking legacy records. No unsupported config is selectable as supported. GUI/CLI/transfer/code paths consult same validator. Explicit override for measurement treatment retains original metadata and audit record, not silently recoding ordinal variables.
…
25: ### 2.2 Typed result contract
26: 
27: Preserve existing tables/history and build canonical typed records behind them. Required:
28: 
29: 1. Source: dataset revision/content ID, realized analysis view, ordered stable row and group/pair IDs, sample counts at import/filter/analyzed, exclusions by reason (not double counted), treatment/factor order/reference mapping, actual design and weights/offsets. Pairwise results carry sample IDs/count per pair; repeated measures carry participants and observations separately. Do not export identifying row values without consent; internal verification must still test exact membership.
30: 2. Specification: capability/config/version, explicit estimand, response units, null value and alternative, confidence level/interval sidedness, margin where relevant, effect direction/reference, model terms/hierarchy/contrasts, sample policy, covariance and inference distribution/df, seed/RNG and resampling unit if any.
31: 3. Fit: immutable fit ID, engine/function/packages/runtime, effective model matrix metadata/columns/rank, coefficients keyed to terms/categories, covariance keyed by same coefficient IDs, residual df, fit metrics with applicability and warnings. A non-model test may use a test ID without pretending it has a model fit. If data or fit-affecting spec changes, new identity; if display changes, no refit.
32: 4. Hypothesis: stable key and estimand link, statistic/distribution/df, raw p with directly computed log probability where supported, adjusted p and adjusted log probability, adjustment algorithm and family ID/membership/count, eligibility/exclusion policy and status. Distinguish underflow from exact mathematical zero, missing and invalid. No log reconstructed from a rounded zero. Retain historical log-unavailable status. Compare p on log scale when finite. For discrete exact procedures with underflow, use a validated stable algorithm or report unavailable, not a fabricated tail.
33: 5. Effect: ID, estimate, unit/scale/null, denominator/standardization, direction, CI method/level/sidedness, applicability and reason; explicitly distinguish effect and test estimand if not identical (e.g. omnibus F and marginal contrast). Preserve raw signed estimates; do not silently truncate negative unbiased omega/epsilon estimates. No universal small/medium/large labels as clinical thresholds.
34: 6. Diagnostics: design assertions vs observed diagnostic statistics; applicability, assumptions, severity, interpretation, native warnings. Do not claim passing normality tests proves normality, or automatically choose the analysis by a p-value. Known repeated IDs invalidate ordinary independence unless design accounts for them; retain inherited safe behavior but distinguish descriptive output from valid inference.
35: 7. Prediction/plot: exact fit ID, grid ID, x/group/facet/category mapping, conditional vs standardized vs raw, response/link units, exposure, interval type and level, estimate/lower/upper keyed to grid; support missing/not applicable without fabrication. Renderer never substitutes fit. A can supply payloads and retain existing plots; full renderer choice in D.
36: 8. Reproduction: actual code, preprocessing, formula, packages/versions, seed, sample and design, privacy-consent-aware bundle inventory. Teaching/export/renderers consume typed record, not reverse-parse formatted strings. Historical incompatible analysis remains viewable with explicit reproduction refusal. New records must serialize, roundtrip, and be reproducible without a GUI in clean R.
…
77: | C23 | Existing Pearson chi-square independence, explicit Yates only 2x2 | Observed/expected counts, standardized residuals, V=sqrt(chi²/[n*min(r−1,c−1)]), signed phi only orientation declared; zero margins guard |
…
81: | C27 | Existing 2x2 effect measures: a,b exposed event/no event; c,d comparison event/no event | OR=ad/bc, RR=[a/(a+b)]/[c/(c+d)], RD=a/(a+b)−c/(c+d); chosen log/Wald/exact/score CI only verified. Explicit 0.5 all-cell correction optional, never silent. Case-control designs do not identify population risk from sample proportions |
…
165: A-06 — Shared effects/result/registry contract, preserve raw effects and exact inference labels; method-specific CI unavailable only with transparent reason and approved disposition when mandatory. Future renderer uses same fit/grid/interval, no refit. Preserve CSV schema with supplemental underflow-safe fields and legacy readability.
~~~~
Decision text A-02 / A-06 and acceptance group A-02:
**`/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md`** L88, L92, L108 — sha256 `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af`

~~~~text
88: | A-02 | Kendall, one/two proportions, exact binomial, goodness of fit, McNemar, Cochran Q, sign, Wilcoxon signed-rank, Mann–Whitney, Kruskal–Wallis, Friedman, suitable two-sample KS, Dunn/pairwise Wilcoxon. Exact/asymptotic labels, ties/zeros/paired identity, explicit estimand; TOST/NI one-sample/paired/independent Welch raw-unit margins and direction. |
…
92: | A-06 | Central registry and immutable typed shared statistical results; consistent raw and standardized effects, sign, denominators, null, units, estimand, applicable CI and reasons for unavailable intervals. Preserve existing supported inference. |
…
108: 1. Bind each A/B capability/configuration to exact cases before coding; use 56 statistical + 12 research design + 14 cross-cutting IDs and the relevant approved annex/crosswalk. The 40 acceptance rows are decision groups, not the final check count. Map to exact PF member/key/config/tolerance or justified new additive oracle. Candidate package inventory is not a license-cleared lockfile.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Master_Feature_Specification_rev1.md`** L10, L12, L22 — sha256 `11229fee913e66629271aa74d0a1718a55cc625e176335d0f86837c0a08a243a`

~~~~text
10: A owns stable capability/config IDs, typed results, estimator dispatch and canonical effect/interval definitions. B consumes these for diagnostics, comparison, missingness, teaching, R views, design computations, basic plots, persistence. C uses the same registry and sample/fit contracts for AMD, survey, screening, assistant and validation. D uses a single typed numerical plot payload for renderer adapters, not competing statistical implementations. Retain existing code paths and working UI; incrementally migrate without loss of capabilities or history. Registry eligibility is per method/design/link/estimator/prediction/interval/validation configuration, not per broad family. Store supported, unavailable, invalid, failed, partial, cancelled and verified states with reasons. The same supported/refused status must appear across UI, fit dispatch, code, plotting, assistant and discovery.
…
12: All numerical results must be traceable to dataset content/revision, realized rows, participant/cluster identities, coding and reference levels, weights/offset, estimand, estimator/fit settings, package/runtime, seeds, warnings, convergence, and immutable fit ID. Store sample rosters separately from raw display; compare exact identities, not only n. Preserve current schema compatibility/refusal policy; no silent regeneration of legacy analysis. A new fit or changed sample gets a new identity. Cache and worker reuse require exact data/fit identity. Never pass expected reference answers to production workers. Independent comparator uses declared keys, full membership, tolerances, finite/log-tail policy and fails on missing/duplicate/extra/wrong keys. A displayed numeric 0 due to underflow is not a true exact p of zero; retain compatible numeric field plus explicit display/log10 raw/log10 adjusted and status. Export consent and isolated bundles remain mandatory; derived row-level predictions and plots may disclose data even without source CSV. Disclose; no claim of anonymization.
…
22: - A-06: common effects table with raw and standardized measures, direction/units/denominator/null/CI/estimand, explicit unavailable reasons; registry and shared result contract. No unsupported effect CI offered as reliable.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Acceptance_Matrix_rev1.csv`** L1, L3 — sha256 `41e2c36be2f7591f2e98d9db96317184f268911cfd8fe1807543b7b2cd4bfe68`

~~~~text
1: test_group,decision,approval,capability_links,reference_candidates,positive_acceptance,negative_controls,required_gates,status,binding
…
3: A-02,Nonparametric and margin tests,APPROVED 2026-11-29 without modifications,C18–39,PF002; PF005; PF012; PF022; PF023; PF027; PF037,"Match exact/asymptotic statistic and tail, margins, direction and family","Ties/zeros, invalid margins, all-zero differences",G0–G6 cumulative; G1 numerical where applicable; G2–G4 integration/replay/runtime,PLANNED — not executed,Expand into exact config + expected keys + tolerance + fixture hash + actual output path; independent review before execution
~~~~
Architecture_and_Data_Contracts — scope note, registry status, typed result contract:
**`/mnt/e/sx_rev4_handoff/contracts/Architecture_and_Data_Contracts.md`** L2, L14, L16–22 — sha256 `0c7239cc21541bc5b504bb6e366172fe89ac8151fbe1c050c92b0f403c17c46f`

~~~~text
2: Read approved Milestone A §2, ARCH-01–03 and full PDS first. The following are conceptual contracts, not commands to rename existing APIs or impose a new storage format. Inspect the accepted source and compatible adapters before deciding implementation. Source paths below are under `src/statexplore/`; recheck in current authorized checkout.
…
14: One authoritative capability/configuration registry, stable C/P/X IDs from approved matrices; preserve inherited production method IDs as aliases, not renamed labels. Separate feature status (retained legacy / proposed / implemented-unverified / verified-supported / unsupported) from execution status (ok/warning/invalid/nonestimable/failed/blocked/cancelled/partial). Configuration must encode valid outcome/predictor scales, design/roles, formula hierarchy, estimator/engine/link, contrast and effect direction, covariance, inference distribution/df, CI, null/alternative/margins, offset and weights semantics, package constraints, available operations (ordinary, AMD, screening, diagnostics, comparison, code, plot, prediction). Require exact configuration-level evidence before enabling new routes. Legacy support is not blanket newly verified status. Centralize eligibility and reason codes; UI disabled reason, worker rejection, code/replay, export, transfer and plot must agree. Invalid or unknown config must fail closed rather than fall back. If a user changes treatment to continuous, retain ordinal/nominal original metadata and explicit override; do not auto-promote variables. Use preflight to catch impossible combinations before expensive runs. Add registry parity tests: iterate advertised configs across surfaces, perturb one field, verify same refusal reason and zero fit side effects. Fable compares registry with actual R calls and UI selectors, including direct invocation bypass.
…
16: ## 4. Typed result contract and migration
17: Keep existing results/tables readable through versioned adapters. Do not use formatted strings as a canonical numeric source. Conceptual record fields:
18: - `schema_version`, `capability_id`, `config_id`, `effective_spec`, `status`, `limitations`, `source`, `analysis_view`, `sample`, `test_id/fit_id`, `run_id`, `result_id`, `created_at`, `engine`, `packages`, `warnings`.
19: - `estimand`: quantity, target population, unit, orientation, conditional/marginal, link/response, null, alternative, confidence level, interval type, effect denominator and coding. For model results native terms/category IDs, coefficient order, covariance rows/columns, aliases/rank, df, likelihood/criteria eligibility. Do not assign fictitious model fits to tests.
20: - `hypotheses`: stable keys, estimate, statistic, distribution and df, raw p and native stable log-tail if supported, adjusted p/log-p, family ID/method/membership/denominator, eligibility/status, CI if applicable. Nulls on appropriate scale; preserve underflow separately from exact zero, missing or invalid. `effects`: estimate/unit/denominator/null/CI method/level/status. `diagnostics`: exact algorithm, model/sample, thresholds and design limitations. `predictions`: exact fit/grid/target/scale, intervals, conditioning, weights, exposure. `replay`: script hash, data/view/config/seed/runtime identity, consent and reproducibility state.
21: 
22: Serialization must be type-aware, reject invalid numeric values unless explicitly allowed by contract (signed infinity for certain metrics may be legitimate), preserve NaN/missing status without coercion, stable keys and order semantics. Unknown legacy fields remain viewable; migration creates versioned new record without pretending missing historical provenance exists. Roundtrip all supported results and special values through project/save/load/export. Verify numeric equivalence and identities; separately test formatted display, copy and export. Unknown/newer schema must fail gracefully rather than overwrite. A result reconstructed from old data cannot receive a historical fit ID unless exact identity verified; otherwise label new fit or refuse.
~~~~
Statistical_Contracts — categorical inference:
**`/mnt/e/sx_rev4_handoff/contracts/Statistical_Contracts.md`** L15 — sha256 `9cda06ccc46fee532d518d43001bc2a51932d6eae5ccc9451812f53065ced346`

~~~~text
15: Pearson r computed on exact eligible pair, test t=r sqrt((n-2)/(1-r²)) and appropriate CI (native Fisher z where supported), edge |r|=1 and constant variables explicit. Spearman ranks/ties and Kendall variant (tau-b or native declared), exact vs asymptotic behavior and p/CI definitions; no Pearson CI for ranks unless independently approved method. Partial correlation controls and model rank, actual df based on controls, pairwise matrix per-cell N/roster; no pairwise regression covariance. Categorical contingency tests use explicit row/column ordering, expected counts, df, correction/exact/simulated option; Fisher alternative and odds ratio convention matched (conditional vs cross product), McNemar uses discordant pairs only and correction option; Cochran Q/paired blocks as applicable. Effects phi, Cramer V, OR/RR/RD etc only approved definitions/intervals; event and denominator visible, zero cells handling explicit rather than silent correction. Sparse expected counts diagnostic not automatic test switch; independent native p and estimate verification. Use A annex C18–27 exact method names and route scope. Test empty/structural zero, all concordant, invalid pairing and swapped categories. Survey weighted variants are separate C routes, not ordinary weighted counts.
~~~~
W1 work package (W1.01 typed record via adapters; W1.03 covers C18–39 incl. C23/C24/C27; W1.06 historical effects via versioned adapter; W1.10 exit):
**`/mnt/e/sx_rev4_handoff/work_packages/W1_A+B.md`** L7, L12–13, L22, L32 — sha256 `9f0bb781f9a97699517648f0d83bac297f5579932c65e547ec75cf0b81d933dd`

~~~~text
7: Record accepted QA/adapter scope, source ancestry and all open gaps. Identify actual current builder, native call, result schema, GUI and replay callers for each relevant capability. Build registry and typed record via backward-compatible adapters; start with one existing t-test vertical slice. Preserve legacy IDs and native convention. Add registry parity tests across analysis, existing AMD, code, plot and transfer; sample/provenance/typing/identity negative controls; test old project and export before broad rollout. Independently prove no regressions with canonical fixtures. Fable audits architecture and identity boundaries before subsequent slices. Plan dependencies and exact oracle contracts; no broad refactor.
…
12: ## W1.03 — Categorical, rank, margin procedures (A-02)
13: Use exact A annex C18–39 contracts. Separate Pearson chi-square vs correction/exact/simulated tests, paired nominal vs independent and design-adjusted later C, effect denominators and signed orientation. Add supported rank and complete-block methods with exact/asymptotic/tie/zero conventions, post-hoc family and interval definitions. Reject incompatible exact request rather than silently switch; seeded simulation explicitly requested and logged if supported. Verify tests on ties, zero differences, unbalanced groups, all identical values, sparse table, ordered categories, multiple comparisons and missing pairs/blocks. For TOST define raw lower/upper margin, target difference/sign, two component p-values and max p, equivalent CI convention; strict boundary not equivalence. NI requires beneficial direction and one-sided bound; distinguish failure to demonstrate inferiority from noninferiority. Verify one/paired/independent variants exact approved method and matched nuisance assumptions; never infer NI from nonsignificant superiority. Keep margin input units explicit and immutable. Fable tests reversed margin, wrong side, CI level, exact boundary and effect sign. Use candidate PF005/027/037 only after exact matching; add reference if actual gap.
…
22: For each approved effect use explicit definition, signed direction, null and scale, denominator, correction and CI method. Map effect to hypothesis/contrast or distinct estimand; avoid a universal d from t for Welch and repeated cases. Preserve negative unbiased omega/epsilon estimates (not truncate silently), ratio intervals transform endpoints, don't claim clinical importance from threshold. Independent tests of effect estimate and interval, small n, perfect/constant data, zero cells and sign. If interval unsupported for configuration, explicit reason; do not advertise if required scope not complete. Read full A annex effect table; retain historical effects via versioned adapter. Fable verifies displayed/exported values and CI labels, not just raw estimate.
…
32: 
~~~~
### 2.2 Later amendments and status records

No owner amendment concerning C23/C27 typed records was found (alpha.3 owner decisions `docs/v1.4.0-alpha.4/OWNER_DECISIONS_ALPHA3.md` do not mention them). Developer records:
**`/mnt/e/sx_b2_integ/docs/w1/W1_PROVISIONAL_INTAKE.md`** L38–41 — sha256 `34e8c4f2a73f7490bbb06474963a098b4c5284e2cfb3e71c06a7c5541dca63a8`

~~~~text
38: * `src/statexplore/core/registry.py`: immutable registry, one record per production key (parity with `SPECS`
39:   enforced), C01–C04 explicit configurations (`implemented_unverified`), every other key `retained_legacy` with no
40:   advertised operation beyond the existing ordinary analysis; unknown key / configuration / operation fail closed.
41: * `src/statexplore/core/typed_result.py`: versioned adapter deriving the Architecture §4 record (capability, config,
~~~~
**`/mnt/e/sx_b2_integ/docs/w1/W1_03_REPORT.md`** L223–225 — sha256 `4f7310583df3a4f67e904e217a4cf0f39cc3b4083af1b7c3c3134dc66a18f7d0`

~~~~text
223: - One-sided KS; exact tied KS; Pratt zero handling; Monte Carlo exact; frequency-weight (aggregated table) input;
224:   continuity-corrected Wilson verified independently; typed-result adapters (`core/typed_result.py` covers C01–C04 only).
225: - C23 / C24 / C27 (inherited `assoc_table`, `assoc_2x2`) untouched.
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_capability_crosswalk.csv`** L1, L24, L28 — sha256 `d349c21817fcb5040ebdfbc318acdcb4cf6b37ee02512b7a153bb96dcd8ab633`

~~~~text
1: rev4_id,title,rev4_remaining_checks,disposition,exact_tests,test_outcomes,adapter_noenv_prelim,kit_checks,ata_cases,decision_or_reason,missing
…
24: C23,Chi-square independence,"Pearson no correction, margins, sparse warning; verify Yates, larger tables and effect definition.",COVERED,tests/test_association.py::test_G_chisq_options_are_reported; tests/test_association.py::test_G_rxc_table_cramers_v; tests/test_eda_categorical.py::test_F_crosstab_matches_scipy; tests/test_eda_categorical.py::test_F_crosstab_sparse_suggests_fisher; tests/test_w1_08_key_facts.py::test_chi_square_facts_vs_scipy,pytest@c311f9b: 5 nodes: 5 passed,,,,"Pearson (no correction) and user-selected Yates vs SciPy, r x c with Cramer's V, sparse warning. Note: assoc_table remains RETAINED_LEGACY in the registry (no CON-C23 typed configuration record).",
…
28: C27,2x2 effect measures,"Signed RD, OR, RR, zero-cell and conditional-vs-sample effects; corrections and design interpretation.",COVERED,tests/test_association.py::test_G_estimates_and_cis_match_references; tests/test_association.py::test_G_zero_cells; tests/test_association.py::test_G_reversing_event_and_groups; tests/test_association.py::test_G_unadjusted_vs_adjusted_are_separate; tests/test_alpha3_audit9.py::test_aud9_01_risk_and_odds_ratios_include_one,pytest@c311f9b: 5 nodes: 5 passed,,,,"Signed RD (Newcombe), OR (Woolf), RR (Katz), conditional vs sample OR, zero cells (Haldane only on request), reversal.",
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_acceptance_groups_crosswalk.csv`** L1, L3 — sha256 `bf846baec18ea1f6ac6b9ce9fbd6fcfd2c0ecbfe3db25ceb8b3db636e00c8b03`

~~~~text
1: rev4_id,title,capability_links,rev4_negative_controls,disposition,exact_tests,test_outcomes,adapter_noenv_prelim,kit_checks,ata_cases,decision_or_reason,missing
…
3: A-02,Nonparametric and margin tests,C18–39,"Ties/zeros, invalid margins, all-zero differences",PARTIAL,tests/test_w1_03_rank.py::test_pf002_mann_whitney[*]; tests/test_w1_03_rank.py::test_pf002_sign_test_and_all_zero_status; tests/test_w1_03_rank.py::test_exact_conditional_signed_rank_vs_enumeration[*]; tests/test_w1_03_margin.py::test_pf005_bad_margin_refused_before_r; tests/test_w1_03_margin.py::test_noninferiority_every_design_and_direction_vs_scipy[*]; tests/test_w1_03_rank.py::test_dunn_vs_independent_formula[*],pytest@c311f9b: 19 nodes: 19 passed,,,"ATA-104 CONTRACT_PASS+GUI_PASS; ATA-105 CONTRACT_PASS+GUI_PASS; ATA-106 CONTRACT_PASS+GUI_PASS; ATA-107 CONTRACT_PASS+GUI_PASS; ATA-R02 REFUSAL_PASS [frozen pilot ATA-CONTRACT-1.8.0, STRICT_REPLAY consistent]","Exact/asymptotic statistic and tail, margins, direction and family; ties/zeros, invalid margins, all-zero differences executed.","Within C18-C39: C24 Fisher Monte Carlo (fisher_mc) unexecuted and r x c exact p only range-checked; C55-type design-adjusted not in group. (C23 / C27 verified only by inherited legacy tests, no typed CON record.)"
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/BETA1_FINAL_EVIDENCE_RECONCILIATION.md`** L161 — sha256 `fe04c9337376c4eb34b7f0c79f0a433c3a212475fa1f9a345d9bca8c7f70e1e3`

~~~~text
161: - **A-02** C23 / C27: inherited tests only, no typed contract record.
~~~~
**`/mnt/e/sx_b2_work/in/StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md`** L98 — sha256 `bb77f02dfe6a1136fa955c2b66915e1dd02734f0b231fd74ed85dc984d5ecdf9`

~~~~text
98: | A-02 / C23 / C27 | Pearson/Yates/r×c, Cramér V, risk difference/OR/RR and interval orientation, zero-cell corrections preserved. Determine exact typed-record obligation for retained legacy configurations from Rev4; provide typed evidence if required; do not mandate unnecessary architecture migration if contract permits legacy records. |
~~~~
### 2.3 Analysis (preparer's interpretation)

What Rev4 requires for C23/C27 (retained legacy `assoc_table` / `assoc_2x2`):

1. **Registry record — required; `retained_legacy` status is permitted.** Milestone A L23 lists `retained_legacy` as a legitimate feature status *“with reason”*; Architecture L14: *“Legacy support is not blanket newly verified status.”* The registry entry must exist (one record per production key, stable C IDs, aliases preserved) and must not claim `verified_supported` without configuration-level evidence.
2. **Configuration-level verification — required.** C23/C27 are in the A2 *“existing ordinary tests and regression enhancements”* group (Milestone A L14) and in W1.03 (*“Use exact A annex C18–39 contracts”*). The CON cards and A annex L77/L81 fix the checks: Pearson without correction; explicit Yates only 2×2; r×c; expected counts and standardized residuals; V = sqrt(χ²/[n·min(r−1,c−1)]); signed phi only with declared orientation; zero-margin guard; OR/RR/RD with the a,b,c,d orientation, only verified CI methods; 0.5 correction explicit and never silent; case-control caveat — each with a positive and a targeted adverse case.
3. **Typed result record — expected, via a backward-compatible adapter; no storage migration.** Milestone A §2.2 (L25–36) says *“Preserve existing tables/history and build canonical typed records behind them. Required:”* items 1–8, and *“Teaching/export/renderers consume typed record, not reverse-parse formatted strings.”* A-06 (master L92) requires *“immutable typed shared statistical results”*; W1.01 *“Build registry and typed record via backward-compatible adapters”*. Architecture L2 limits the means: *“conceptual contracts, not commands to rename existing APIs or impose a new storage format”*, and L22 *“Keep existing results/tables readable through versioned adapters.”* No clause exempts `retained_legacy` capabilities from the typed record; the only explicit “preserve existing behavior rather than expand” wording (check-card boilerplate) refers to *“inherited/future-only routes”*, whereas C23/C27 carry the action *“A preserve/enhance existing.”*

**Proposed interpretation:** Rev4 does not require an architecture or persistence migration of legacy records, but it does expect C23/C27 results to be represented by a canonical typed record (estimand/orientation, hypotheses with p/log-p, effects V/phi/OR/RR/RD with CI method and explicit unavailable status for zero cells, sample identity) produced by a **read-only versioned adapter** over the existing legacy tables — the same mechanism already used for the W1.03 kinds (two-proportion RD/RR/OR) and `cor_matrix`. Registry status may stay `retained_legacy` (or move to `verified_supported` only with the evidence of point 2). Minimal compliant scope: adapter + typed-vs-legacy numerical equality + save/load/export roundtrip + negative controls (swapped orientation, silent correction, zero-cell coercion) + registry configuration records. Legacy projects stay readable; no recomputation of history.

**Conflict:** No, provided the adapter-based typed record is supplied. If the candidate leaves C23/C27 with no typed record, that is a departure from Milestone A §2.2 (*“Required”*) and A-06 and would need an owner decision (clause: Milestone A L25–36 / master L92; impact: teaching/export consume formatted legacy tables for these two capabilities; options: (a) add adapter — recommended, low risk, no migration; (b) owner-approved explicit retained-legacy exception for C23/C27 typed records, disclosed in the capability register).

### 2.4 Summary — item 2
- **Governing text:** capability rows C23/C27; CON-C23/C27; Milestone A L13–14, L23, L25–36, L77, L81, L165; master L88/L92/L108; MFS L10/L12/L22; Architecture L2/L14/L16–22; Statistical_Contracts L15; W1.01/W1.03/W1.06/W1.10.
- **Later amendments:** none by the owner; Beta.2 directive L98 asks for determination.
- **Proposed interpretation:** registry record (retained_legacy allowed) + configuration-level evidence + typed record via read-only versioned adapter; no storage migration.
- **Conflict:** No (if adapter supplied).
- **Owner decision needed:** No — only if the developer proposes to omit typed records for C23/C27.

## 3. G21 — power (P01–P12, reference campaigns, PF054, clustered design)

### 3.1 Governing Rev4 text

Inherited gap G21 (two identical Rev4 copies):
**`/mnt/e/sx_rev4_handoff/reference_mappings/Inherited_Gap_Register_rev5.csv`** L1, L22 — sha256 `3650618ee70b95302f455ed49b8fa0380c2b33a4b57576ec32b03604ab06626c`

~~~~text
1: id,prior_reference,remaining_focus,status
…
22: G21,PF015/054,Full model-refitting power,OPEN for actual application/configuration acceptance
~~~~
**`/mnt/e/sx_rev4_handoff/testing/Inherited_Gap_Register.csv`** L1, L22 — sha256 `3650618ee70b95302f455ed49b8fa0380c2b33a4b57576ec32b03604ab06626c`

~~~~text
1: id,prior_reference,remaining_focus,status
…
22: G21,PF015/054,Full model-refitting power,OPEN for actual application/configuration acceptance
~~~~
P01–P12 capability rows:
**`/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Capability_Matrix_rev5.csv`** L1, L58–69 — sha256 `400416f8afbbc2be152abc6b64f509d8886cd27ea6b63dd9892d326dc0f76b71`

~~~~text
1: id,name,milestone,action,source_route,reference_candidates,remaining_checks,application_status
…
58: P01,One-sample t power/design,B,New/expanded design calculation,Research Design (proposed),PF007:one_t; PF015:lower/upper,"direction, minimal integer N, MDE",NOT ESTABLISHED
59: P02,Paired t power/design,B,New/expanded design calculation,Research Design (proposed),PF007:paired_t,"pair SD, one/two-sided, minimal N/MDE",NOT ESTABLISHED
60: P03,Independent t power/design,B,New/expanded design calculation,Research Design (proposed),PF007:two_t/unequal_t; PF041B:unequal_t_power,"allocation, Welch vs pooled planning distinction, minimal N/MDE",NOT ESTABLISHED
61: P04,One proportion power/design,B,New/expanded design calculation,Research Design (proposed),PF007:one_prop,"approximation and boundaries, MDE inversion",NOT ESTABLISHED
62: P05,Two proportions power/design,B,New/expanded design calculation,Research Design (proposed),PF007:two_prop,"allocation and null/alternative variance, MDE inversion",NOT ESTABLISHED
63: P06,Pearson correlation power/design,B,New/expanded design calculation,Research Design (proposed),PF007:correlation,Fisher-z approximation and bounds,NOT ESTABLISHED
64: P07,One-way ANOVA power/design,B,New/expanded design calculation,Research Design (proposed),PF007:anova,"balanced integer groups, noncentral F",NOT ESTABLISHED
65: P08,Overall regression power/design,B,New/expanded design calculation,Research Design (proposed),PF015:overall_k3/overall_k6; PF041B:regression_power_and_MDE,"noncentrality convention, MDE",NOT ESTABLISHED
66: P09,Incremental regression power/design,B,New/expanded design calculation,Research Design (proposed),PF007:incremental_r2; PF041B:regression_power_and_MDE,"tested/full df, minimal integer N",NOT ESTABLISHED
67: P10,Chi-square power/design,B,New/expanded design calculation,Research Design (proposed),PF007:chi_square,noncentral chi-square and design feasibility,NOT ESTABLISHED
68: P11,Attrition/allocation power/design,B,New/expanded design calculation,Research Design (proposed),PF007; PF041B:unequal_t_power,per-arm rounding and achieved power; recruitment counts,NOT ESTABLISHED
69: P12,Cluster design effect power/design,B,New/expanded design calculation,Research Design (proposed),PF015:cluster_20_10/cluster_8_0/cluster_8_5,integer cluster recruitment; approximation only,NOT ESTABLISHED
~~~~
Reference campaign index (PF007/PF015/PF041 in scope; PF054 future roadmap):
**`/mnt/e/sx_rev4_handoff/reference_mappings/Reference_Campaign_Index_rev5.csv`** L1, L8, L16, L42, L55 — sha256 `cf9ed4bf6f773c7462829fa9f75e17a74fbb9f99094caf92018598ae6bdfd9a1`

~~~~text
1: campaign,topic,authoritative_case,reference_release,runner_job,archived_R_evidence,windows_verdict,comparisons,scope,app_status,current_release_scope,application_status,proposed_milestone
…
8: PF007,Prospective power,PF007,1.4.0–1.4.1,PF004_007,PF004_007/evidence/PF004_007_R_Results_20261127_140415.zip,PASS,86,Exact archived configuration only,Not established by reference run,Combined v1.4.0 reference candidate,NOT ESTABLISHED by archived reference run,B
…
16: PF015,Power,PF015,1.4.0–1.4.1,PF013_018,PF013_018/evidence/R_verification/PF013_018_R_Results_20261127_204233.zip,PASS,24,Exact archived configuration only,Not established by reference run,Combined v1.4.0 reference candidate,NOT ESTABLISHED by archived reference run,B
…
42: PF041,Power,PF041B,1.4.0–1.4.1,PF034_041B,PF034_041B/evidence/archives/PF034_041B_R_Results_20261127_211503.zip,PASS,28,Exact archived configuration only,Not established by reference run,Combined v1.4.0 reference candidate,NOT ESTABLISHED by archived reference run,B
…
55: PF054,Known-covariance power,PF054,1.7.0,PF049_054,PF049_054/evidence/PF049_054_R_Results_20261127_220952.zip,PASS,48,Exact archived configuration only,Not established by reference run,Future roadmap reference — no new feature authorization,NOT ESTABLISHED by archived reference run,Future roadmap only
~~~~
**`/mnt/e/sx_rev4_handoff/reference_mappings/Reference_Gap_Register_rev5.md`** L10 — sha256 `f93c7b2ab2e3050012ce18c760e11da9a7eaa54d493f501b61e505f9c224dfb1`

~~~~text
10: | B power | PF007/015/041B | Unequal t and regression MDE already have reference cases; confirm matching assumptions; targeted margins, attrition and integer cluster recruitment gaps |
~~~~
B-02 decision, annex and contracts:
**`/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md`** L98, L110 — sha256 `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af`

~~~~text
98: | B-02 | Dedicated prospective N/power/MDE workspace for approved t/ANOVA/correlation/proportion/chi-square/regression/margin designs, unequal allocation, attrition, basic cluster design effect; exact vs approximate, integer rounding and achieved power, curves and reproducible code; no routine observed power. |
…
110: 3. Integrate B functionality into each verified method. Verify prospective power and feasible allocation/attrition/cluster rounding, comparisons on valid common sample, deterministic narrative fact checks, exact five-view code/export, fault-injected persistence and plotted coordinates. Reconcile targeted reference gaps (tied tests, Welch/rank effect CIs, BCa, margin variants, power rounding, recovery) against existing fixtures before adding anything. Preserve existing projects and historical safe refusal.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Master_Feature_Specification_rev1.md`** L28, L73 — sha256 `11229fee913e66629271aa74d0a1718a55cc625e176335d0f86837c0a08a243a`

~~~~text
28: - B-02: dedicated prospective sample size/power/MDE workspace, exact vs approximation explicitly labeled; one/paired/independent t, proportions, correlation, ANOVA, chi-square, overall/incremental regression, verified mean TOST/NI; allocation, attrition, simple cluster design-effect approximation. Round to feasible integer groups/clusters, report achieved power and boundary, no routine observed post-hoc power or advanced mixed power simulation.
…
73: Use `Statistical_Capability_Matrix_rev5.csv` (82 IDs: 56 C,12 P,14 X), `Statistical_Acceptance_Matrix_rev1.csv` (40 approved decision groups), and `reference/Reference_Gap_Register_rev5.md`. These are planning and traceability artifacts. A group is not a single executed check. Developer must publish configuration-specific immutable test inventory before execution: case ID, requirement(s), canonical input member/hash, variable roles, coding and design, expected key(s)/oracle, method-specific tolerance, required status, app route, raw output path, negative controls and pass/blocked semantics. Independent reviewer verifies binding and actual outputs. `reference/Exact_Reference_Key_Index.csv` is an index of stored source rows (some planned native-interface keys, not frozen numeric values); it does not certify coverage. Use authoritative revision PF014B/PF026B/PF029B/PF034C/PF041B; PF003 large simulation evidence referenced by original archive, PF008 integrity only, PF039 limited. PF042–085 future scope, no new requirements from their presence. Do not duplicate or rewrite canonical fixtures or rerun all 85 without reason. Add only exact justified reference gaps under permanent fixture version control.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_B_Implementation_Draft_rev1.md`** L8–9 — sha256 `2e07974269208c1293064b57e67563d8293781d1398f2c6a655a1bfbf8a772b1`

~~~~text
8: ## B-02 Research Design
9: Dedicated workspace independent of imported data. Modes solve for prospective power, required integer sample size, minimum detectable effect (MDE). Inputs: design, alternative, alpha, target power, effect metric and sign, allocation, nuisance assumptions, attrition. Output per-arm and total analyzable and recruitment counts, achieved power, assumptions, curve coordinates, R code. Initial candidate designs: one-sample/paired/independent t (equal and unequal allocation), one-way ANOVA, Pearson correlation, one/two proportions, chi-square, overall/incremental linear regression, verified mean TOST/noninferiority; simple cluster design-effect adjustment only. Exact configurations conditional on reference verification. No routine observed power or complex mixed-model simulation. Do not equate pooled variance planning with Welch inference unless separately verified. Record one/two-sided convention, direction and power definition; t routines use noncentral t, ANOVA noncentral F, overall regression f²=R²/(1−R²), incremental f²=(R²full−R²reduced)/(1−R²full), with numerator tested df and residual df from full design. Declare noncentrality convention; PF015 overall regression uses n*f². Use verified native stats/pwr calls or independent numerical inversion; show actual integer power and demonstrate preceding feasible allocation misses target. Attrition ceil(n/(1−a)) per arm; equal cluster sizes design effect 1+(m−1)ICC, label approximation, round to feasible whole clusters. Reject invalid probabilities, effect/margin direction, zero variance, impossible target, overflow and unsupported designs. Curves use same exact function as scalar result; stable solver bounds and explicit nonconvergence. For equivalence use probability of both one-sided rejections, not product of marginal powers; require true effect and margins. For noninferiority specify beneficial direction. No silent approximation; distinguish exact versus approximate design.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Acceptance_Matrix_rev1.csv`** L1, L9 — sha256 `41e2c36be2f7591f2e98d9db96317184f268911cfd8fe1807543b7b2cd4bfe68`

~~~~text
1: test_group,decision,approval,capability_links,reference_candidates,positive_acceptance,negative_controls,required_gates,status,binding
…
9: B-02,Research Design,APPROVED 2026-11-29 without modifications,P01–12; C38–39,PF007; PF015; PF041B,"Scalar/curve agreement, feasible integer boundary, direction, recruitment","Invalid input, unsupported power, wrong allocation/margin",G0–G6 cumulative; G1 numerical where applicable; G2–G4 integration/replay/runtime,PLANNED — not executed,Expand into exact config + expected keys + tolerance + fixture hash + actual output path; independent review before execution
~~~~
**`/mnt/e/sx_rev4_handoff/contracts/Statistical_Contracts.md`** L33 — sha256 `9cda06ccc46fee532d518d43001bc2a51932d6eae5ccc9451812f53065ced346`

~~~~text
33: Prospective power: approved P01–12 and verified margins only. Noncentral t/F/chi-square or exact documented approximation as B annex; define alternative, alpha, effect, nuisance assumptions, allocation, n per arm/total, tested/full df, noncentrality. Pearson Fisher-z approximation labeled where used; proportions exact/approx method matched. Overall regression f²=R²/(1-R²), incremental f²=(R²full-R²reduced)/(1-R²full); PF015 overall n*f² convention, exact matching. Integer n minimal for feasible design, verify achieved power and preceding feasible allocation; MDE solved direction/metric with stable bracket and explicit nonconvergence. Attrition ceil per arm n/(1-a); simple equal-cluster design effect 1+(m-1)ICC and whole cluster rounding with approximation label; no complex mixed simulation or observed power. Equivalence joint rejection probability, not product. Test alpha/power/effect bounds, zero variance, impossible direction/margins, invalid ICC/allocation, extreme n and overflow. Curves same calculation as scalar; independent direct R/formula and integer check; display assumptions and code. No data import required. Research design result independent of model fit, versioned and persisted.
~~~~
**`/mnt/e/sx_rev4_handoff/work_packages/W1_A+B.md`** L24 — sha256 `9f0bb781f9a97699517648f0d83bac297f5579932c65e547ec75cf0b81d933dd`

~~~~text
24: ## W1.07 — Research Design and diagnostics (B-01/B-02)
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_CONSOLIDATED_SCOPE_PLAN.md`** L24 — sha256 `6f8f98d165dc2e2fbc4b999f84e76085fbcefa3897620d5f52412d986e7f402e`

~~~~text
24: | Research Design and Power | 1.4.0 | B | dedicated prospective power, N and MDE for P01–12; means/proportions/correlation/ANOVA/regression/chi-square, sidedness, allocation, attrition, explicit equal-size ICC design effect; no observed post-hoc power or mixed-model simulation expansion |
~~~~
Scope-inference prohibition:
**`/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md`** L52 — sha256 `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af`

~~~~text
52: If provisions conflict, preserve original source documents, record the exact conflict and its statistical/engineering consequences; do not silently choose a weaker contract. Seek owner approval for a genuine scope change or unresolved scientific decision; do not use a scope change or exception to waive a known P0–P2 defect or missing mandatory evidence. Only cosmetic P3 exceptions qualify under QA4-01. Approved statistical direction does not need repeated approval. Do not infer scope from a package merely being installed or a future fixture existing.
~~~~
### 3.2 Later amendments and status records

**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_inherited_gaps_crosswalk.csv`** L1, L22 — sha256 `87d0c6a1b838f3903eeb4b2f22a4be0a611294bfea9e252511006cd213ad2ce8`

~~~~text
1: rev4_id,title,prior_reference,disposition,exact_tests,test_outcomes,adapter_noenv_prelim,kit_checks,ata_cases,decision_or_reason,missing
…
22: G21,Full model-refitting power,PF015/054,NOT_IN_V1_4_SCOPE,tests/test_w1_07_design.py::test_pf015_regression_signed_t_and_clusters,pytest@c311f9b: 1 nodes: 1 passed,,,,"Full model-refitting / known-covariance power is PF054, 1.7.0 'Future roadmap only' (Rev4 reference_mappings/Reference_Campaign_Index_rev5.csv); Rev4 P01-P12 are analytic designs only (P12 'approximation only'). PF015 analytic part covered.",
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_capability_crosswalk.csv`** L1, L69 — sha256 `d349c21817fcb5040ebdfbc318acdcb4cf6b37ee02512b7a153bb96dcd8ab633`

~~~~text
1: rev4_id,title,rev4_remaining_checks,disposition,exact_tests,test_outcomes,adapter_noenv_prelim,kit_checks,ata_cases,decision_or_reason,missing
…
69: P12,Cluster design effect power/design,integer cluster recruitment; approximation only,COVERED,tests/test_w1_07_design.py::test_pf015_regression_signed_t_and_clusters; tests/test_w1_07_design.py::test_aud4b_01_clusters_are_whole_per_arm[*],pytest@c311f9b: 3 nodes: 3 passed,,,,PF015 three cluster design-effect cases; whole clusters per arm.,
~~~~
**`/mnt/e/sx_b2_work/in/StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md`** L27, L104 — sha256 `bb77f02dfe6a1136fa955c2b66915e1dd02734f0b231fd74ed85dc984d5ecdf9`

~~~~text
27: | 45C-D07 | G21 full model-refitting power appears outside original v1.4 scope; verify final governing Rev4 P01–P12/reference campaign before closure; preserve analytic clustered design. |
…
104: G21: original planning and evidence crosswalk support analytical designs only (P12 approximation, PF054 future roadmap). Verify binding Rev4 source; preserve whole-cluster rounding, design effect 1+(m−1)ICC, assumptions, recruitment/attrition, boundary checks and reference results. No full model-refitting/simulation-based power expansion unless governing requirement conflicts and owner approves disposition. G15/G18 future expansions likewise not authorized; preserve inherited mediation/reliability. No future version number is authorized for any deferred feature by this directive.
~~~~
### 3.3 Analysis (preparer's interpretation)

- **v1.4 power scope is analytic only.** B-02 (master L98, MFS L28, Milestone B L9, Statistical_Contracts L33, W1.07, scope plan L24): P01–P12 with noncentral t/F/χ², Fisher-z, regression f² conventions (PF015 n·f²), attrition ceil(n/(1−a)) per arm, *“equal cluster sizes design effect 1+(m−1)ICC, label approximation, round to feasible whole clusters”*, achieved power and preceding-feasible-allocation check, same function for curves. Explicit exclusions: *“No routine observed power or complex mixed-model simulation”* (Milestone B L9); *“no complex mixed simulation or observed power”* (Statistical_Contracts L33); *“no … advanced mixed power simulation”* (MFS L28); *“no observed post-hoc power or mixed-model simulation expansion”* (scope plan L24).
- **P12** = *“integer cluster recruitment; approximation only”*, references PF015 `cluster_20_10 / cluster_8_0 / cluster_8_5`.
- **PF054** (*“Known-covariance power”*) is reference release **1.7.0**, *“Future roadmap reference — no new feature authorization”*, *“Future roadmap only”* (Campaign Index L55); MFS L73 *“PF042–085 future scope, no new requirements from their presence”*; master L52 *“Do not infer scope from … a future fixture existing.”*
- **G21’s “OPEN for actual application/configuration acceptance”** is the generic status of all 27 inherited gap rows (it records that application acceptance is pending), not a scope grant. Its in-scope content is the PF015 analytic portion (P08 overall regression n·f², P12 clusters); the PF054 “full model-refitting” portion is outside v1.4.
- **Proposed interpretation:** full model-refitting / simulation-based power is **not** in v1.4 scope. Score G21 as two parts: PF015 analytic part → must be COVERED by executed evidence (whole-cluster rounding per arm, 1+(m−1)ICC, attrition/recruitment counts, boundary/invalid inputs, achieved power, reference values from PF015/PF007/PF041B); PF054/refitting part → NOT_IN_V1_4_SCOPE citing Campaign Index L55, MFS L73, Milestone B L9 (not “PASS”, not “DEFERRED” as a waiver). Preserve the approximation label in app/report/code.
- **Conflict:** No. **Owner decision needed:** No. (Directive 45C-D07 asks only for verification, which the above provides.)

### 3.4 Summary — item 3
- **Governing text:** G21 row; P01–P12; Campaign Index PF007/015/041/054; master L98/L110; MFS L28/L73; Milestone B L9; Statistical_Contracts L33; W1.07; scope plan L24; acceptance B-02.
- **Later amendments:** none changing scope; Beta.2 45C-D07 and L104 (preserve analytic clustered design).
- **Proposed interpretation:** analytic designs only; PF054/full refitting future roadmap (1.7.0); preserve 1+(m−1)ICC and whole-cluster rounding.
- **Conflict:** No. **Owner decision needed:** No.

## 4. G0–G6 and ATA-G0–G6 gate definitions

### 4.1 Rev4 master prompt (controlling)
**`/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md`** L16, L19, L22, L32–38, L42–52, L76, L163–176 — sha256 `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af`

~~~~text
16: Read `AGENTS.md`, `testing/QA_Policy_rev4.md`, `testing/Continuous_Qualification.md`, `testing/Stress_and_Reliability.md` and `testing/Fable_Audit_Protocol.md` before beginning. The six owner-approved QA4 policies control all execution. They override contrary historical procedural language (not mathematical scope). Initialize ledgers from `agent_templates/`. `testing/Decision_Execution_Matrix.csv` is a 40-row task-level trace seed; `testing/Capability_Contract_Register.csv` is an 82-row (56 C + 12 P + 14 X) contract seed, and `testing/Inherited_Gap_Register.csv` preserves 27 open inherited gap records. The original capability and acceptance matrices and exact key index remain normative candidate-reference sources, not final evidence. Every row expands into configurations and actual assertions before code; do not claim these row counts are executed test counts. The work packages and contracts explain the cross-cutting behaviors; the preserved approved annexes contain exact statistical conventions and detail. When a reference gap is identified, first inspect current PF archive and matching native call; add a versioned independent reference only for an actual gap, never rewrite existing expected answers. All new templates start unverified.
…
19: Fable reviews every implementation group (predeclared contract + changed code + evidence), every correction, each A/B/C/D milestone and cumulative package candidate. Use R0–R11, with repeated correction cycles until gates pass, dedicated stress/reliability testing and two consecutive complementary final qualification rounds on immutable candidate. No arbitrary round cap; escalate persistent blockers. Mandatory gates are unchanged; the developer may use internal test builds and commits freely within authorized scope. A dependency fails if its required verification is absent or incompatible. Do not let later code rely on an unverified feature. At W0, W1, W2 and W3 stop for independent review and explicit owner approval; W4 needs approval of the exact publishable artifacts. Zero unresolved P0–P2 at acceptance; P3 fix unless demonstrably cosmetic and explicitly owner-approved for the exact candidate; P4 only genuine out-of-scope enhancement. Missing mandatory evidence blocks regardless of severity. If a new finding invalidates earlier evidence, invalidate and rerun relevant scope. Never grant exceptions by reducing coverage, setting N/A or labeling unsupported required functionality as future work. Keep alpha.2 immutable. Version labels are proposed, release count conditional. No separate public 1.3.7 or 1.4.1. No unapproved expansion into MI, agreement/EFA, ML, advanced longitudinal or other future areas.
…
22: The following retains prior scope and stage requirements with active QA wording updated. The verbatim earlier masters are in `history/`. The owner pilots are completed, GEE adoption and full W0 qualification remain open. In a procedural conflict the six owner decisions in QA_Policy_rev4.md control. No other scope changes.
…
32: | Stage | Proposed delivery label | Content | Advancement condition |
33: |---|---|---|---|
34: | W0 | alpha.2-QA-ATA follow-up, only if needed | Complete current adapter verification | ATA-G0–G6 satisfied in an explicitly approved scope; owner authorizes W1 |
35: | W1 | v1.4.0-alpha.3 | A + B, one combined feature delivery | A and B independently traceable, prerequisite checks and feature gates passed; owner authorizes W2 |
36: | W2 | v1.4.0-alpha.4 | C + D, one combined feature delivery including full approved Visualization Studio | C and D independently traceable and accepted; owner authorizes release qualification |
37: | W3 | v1.4.0-beta.1 / RC if required | Integrated full-scope release qualification | Final seven gates and exact release artifact acceptance |
38: | W4 | v1.4.0 | Publish approved complete release | Explicit owner release approval, final artifact identity verified |
…
42: ## 1. Authoritative inputs and precedence
43: Read the attached compact handoff package and unpack its preserved nested annexes. Confirm their checksums. Do not start from memory, a summary, or a newly invented feature list.
44: 
45: 1. `StatExplore_Milestone0_Closure_and_Adapter_Intake.zip` — formal owner acceptance and continuity rev2.6; supersedes historical HOLD/alpha.1 baseline status.
46: 2. This master prompt — current gating and consolidated build sequence. It does not change approved mathematical methods or permit new unsupported configurations.
47: 3. `StatExplore_v1.4.0_Consolidated_Preparation_rev3.zip` — normative master feature specification rev1 and four `approved/` detailed milestone annexes, A crosswalk, capability matrix rev5, acceptance matrix rev1, reference gap register rev5, dependency manifest rev3, exact reference-key index, historical continuity and teaching requirements. All **40** detailed decisions A-01–06, B-01–09, C-01–10 and D-01–15 were approved without modification. Approval-pending and obsolete version/status text within the preserved annexes is historical; this prompt supersedes allocation/status only. Preserve all **24** original design decisions (D01–18, UI-01–03, ARCH-01–03), **28** PDS and **seven** feature gates. Retain 92 inherited requirements, 17 historical groups, named defect register, tests 55–61 and qualifications 47C/51B/52D; never infer blanket closure from a test count.
48: 4. `StatExplore_Application_Testing_Adapter_v0.2.0.zip` (as received) and current developer source `statexplore-1.4.0-alpha.2-QA-ATA-source.zip` (adapter v0.2.1); current QA evidence report, PF034C-R1 proposal, architecture, evidence and acceptance contracts. v0.2.1 is the working QA integration, not a replacement for the accepted baseline or proof of adapter acceptance.
49: 5. `owner_pilot/` — completed offline owner pilot, review, transcript and independent replay. These supplement, not replace, the QA evidence and original online evidence.
50: 6. Existing large assets, retained separately: accepted alpha.2 source/portable/kit/evidence/checksums, current QA source/portable/pilot kit/evidence/checksums, original historical evidence and tests; Permanent Fixtures v0.16.0 and Unified Permanent Fixture Runner v0.2.0 Windows Verified. Identify exact archive hashes; suffixes such as `(2)` do not change identity. No need to retransmit archives already held and verified by the developer.
51: 
52: If provisions conflict, preserve original source documents, record the exact conflict and its statistical/engineering consequences; do not silently choose a weaker contract. Seek owner approval for a genuine scope change or unresolved scientific decision; do not use a scope change or exception to waive a known P0–P2 defect or missing mandatory evidence. Only cosmetic P3 exceptions qualify under QA4-01. Approved statistical direction does not need repeated approval. Do not infer scope from a package merely being installed or a future fixture existing.
…
76: - ATA-G0 accepted baseline; G1 exact approved pilot contracts and oracle; G2 verified worker/controller/negative controls; G3 fresh real application/R results and independent review; G4 actual workflow and inherited regression trace (ATA-W01–07 and applicable AUD134/135/136/140, tests 55–61); G5 Windows launcher, GUI and offline/performance evidence as applicable; G6 reviewed evidence, declared scope and owner acceptance. Distinguish these gates from feature G0–G6.
…
163: ## 6. Nonnegotiable standards and gates for every feature package
164: The authoritative 28 PDS are in the preserved continuity ledger (rev2.4 §4); all apply. For quick enforcement: PDS01 independent R; 02 inherited regression; 03 AMD eligibility; 04 assumptions; 05 teaching; 06 educational R; 07 exact R; 08 audit; 09 history; 10 offline Windows; 11 matched performance; 12 explicit limitations; 13 acceptance gates; 14 immutable identity; 15 log-domain; 16 cache; 17 leakage; 18 determinism; 19 cancellation/budget; 20 comparability; 21 traceability; 22 numerical references; 23 no unapproved material deferral; 24 verify verifier; 25 fixture immutability; 26 plot fidelity; 27 shared registry; 28 estimand/interpretation integrity. Keep exact full ledger operative, not just this summary.
165: 
166: | Feature gate | Required exit |
167: |---|---|
168: | G0 | Accepted predecessor, exact commit/archive identity, inherited requirements, pinned case/fixture inventory and baseline evidence. |
169: | G1 | Actual statistical implementation independently verified against matched configuration, exact keys, invalid/edge cases; no unsupported inference. |
170: | G2 | Results, diagnostics, effects, teaching, code, plots, registry, UI integration with exact fit identity. |
171: | G3 | Complete applicable inherited/new regression, negative controls, actual fresh R reproduction, identity and export. |
172: | G4 | Matched performance, cancellation, resources, offline packaging and upgrade within owner-existing-computer scope (QA4-05), and explicit limits of untested environments. |
173: | G5 | Independent audit of delivered actual source/build/raw evidence; not developer self-certification. |
174: | G6 | Owner targeted testing and explicit acceptance of stable checkpoint. |
175: 
176: Every gate must name scope, exact case IDs, results, exceptions and evidence. Report FAIL, BLOCKED, REVIEW, NOT_RUN, NOT_APPLICABLE (justified), DEFERRED (historical or genuine out-of-scope, not a waiver of mandatory coverage) distinctly; do not count them as passes. Zero unresolved P0–P2; only owner-approved cosmetic P3 exceptions; P4 out-of-scope backlog. Mandatory missing evidence blocks. A planned method that is not implemented is not automatically N/A. No lowering tolerances after observing failures without independent scientific justification and reviewed contract revision. No suppressing failed cases, omitting warnings, changing expected answers, reusing stale output or calling tests passed because a process exited. No future release expansion (MI, new measurement, advanced longitudinal/survival/SEM/meta/causal/IRT/ML/Bayesian/networks) beyond inherited capabilities and approved v1.4.0. Preserve psych/lmerTest, R dependency closure and fully offline flexplot. Preserve local privacy, no telemetry/mandatory internet. Distinguish code-only from anonymized exports, including derived predictions/figures.
~~~~
### 4.2 Gate ledger template, QA policy, continuous qualification, scorecard

**`/mnt/e/sx_rev4_handoff/agent_templates/RELEASE_GATES.md`** L1–13 — sha256 `711373317baefde099321fde9e32d7f643cfc80f3c33824a68f0050bbfb9fe61`

~~~~text
1: # Gate ledger — initial state
2: 
3: | Gate | Status | Evidence / acceptance |
4: |---|---|---|
5: | ATA-G0 | Accepted baseline | alpha.2 owner approval |
6: | ATA-G1 | OPEN | exact contracts; GEE adoption pending |
7: | ATA-G2 | OPEN | complete applicable negative controls |
8: | ATA-G3 | PARTIAL | owner online/offline initial frozen pilot; broader scope pending |
9: | ATA-G4 | OPEN | actual workflow and inherited trace |
10: | ATA-G5 | PARTIAL | offline current machine passed; remaining GUI/installed/performance as applicable |
11: | ATA-G6 | OPEN | independent review and owner acceptance required |
12: 
13: For A, B, C, D and final release create a separate G0–G6 table; all future gates NOT_RUN until authorized. Each gate lists exact scope, candidate hashes, mandatory inventory, outcomes, exceptions, raw evidence and independent/owner decision. Zero open P0–P2, cosmetic P3 only with explicit owner approval; mandatory missing evidence HOLD. Record per-group rounds and two final consecutive qualification rounds. Fable internal review does not equal G5 external independent audit or G6 owner approval.
~~~~
**`/mnt/e/sx_rev4_handoff/testing/QA_Policy_rev4.md`** L1–33 — sha256 `a8ec38e91db975c0c0441fd65314bf36f550ec97f8f288a489fa960aeae3a0a6`

~~~~text
1: # Rev4 — Owner-approved quality assurance and release confidence policy
2: **Approved 2026-11-29. Controlling procedure for W0–W4.**
3: 
4: ## 1. Six owner decisions (binding)
5: | ID | Owner decision | Enforcement |
6: |---|---|---|
7: | QA4-01 | Zero P0–P2 defects; cosmetic P3 exceptions require owner approval. | No open known P0/P1/P2 in a candidate submitted for acceptance. P3 default fix; cosmetic-only exception requires named finding, evidence of no material impact and explicit owner approval before GO. P4 is a genuinely out-of-scope enhancement, not an unfinished requirement. |
8: | QA4-02 | Fable audits after each implementation group, after corrections and at milestone completion. | Every group, not just high-risk groups, has a frozen commit audit. Every corrective commit has independent retesting. Separate A, B, C and D cumulative audits; combined W1/W2 submission. |
9: | QA4-03 | No arbitrary maximum correction/testing rounds. | Repeat until every applicable acceptance condition is met. Escalate persistent blockers with root cause, failed approaches, evidence and choices; never waive gates due to elapsed time, context or budget. |
10: | QA4-04 | Dedicated stress/reliability testing required. | Large datasets, repeated analyses, process and memory lifecycle, cancellation, recovery, failure injection and matched baseline performance. Predeclare workloads and thresholds; run through each applicable phase and full final candidate. |
11: | QA4-05 | Only test on owner's existing computer for Windows installation and upgrade. | Final real install/upgrade qualification on that machine, using backed-up copies and isolated test data. Clean machine/VM compatibility NOT QUALIFIED, not PASS; not a required test for this release. Developer retains source/automated preflight and package inspection; no separate clean machine or VM requirement. |
12: | QA4-06 | External independent verification and owner approval remain mandatory. | Opus and Fable cannot accept a milestone, exception or release. External reviewer validates evidence and recommends GO/HOLD; only owner authorizes progression/publishing. |
13: 
14: This is a quality policy, not authorization to change approved estimators, scope, or release sequence. It supersedes conflicting historical procedural language about P2 deferral, limited audit frequency, and clean-machine/VM qualification. Preserved specifications, QA designs, prior continuity ledgers and history are immutable evidence of prior decisions. Follow their substantive requirements except the explicit procedural overrides above. Do not reinterpret other historical exceptions as new waivers. Any new change to scope, scientific convention, or mandatory gate needs explicit owner approval; no agent can use a scope change to disguise a defect. No new unapproved feature families. The owner has not accepted W0 yet.
15: 
16: ## 2. Confidence means evidence, not test volume
17: Require complete coverage of predeclared applicable requirements and supported configurations. A single accurate check is worth more than many duplicated or weak checks. Do not multiply identical assertions merely to inflate counts. Confidence cannot be expressed as a scientifically calibrated probability of zero bugs from test totals; use a gate-based evidence scorecard and report residual risks. Tests should fail for a plausible incorrect implementation. Distinguish independent R reference verification, actual source app/R, frozen app, actual GUI, offline and installed execution. Mock, reference-only or static inspection is not proof of runtime correctness. A mandatory missing case is HOLD, not an exception. Legitimate N/A requires a written mapping to approved support boundaries and external review; exclusions are not passes. Unexpected warnings, crashes, flaky tests, skipped/xfail mandatory tests and unresolved discrepant observations are HOLD until resolved. Expected refusal or expected warning passes only when the exact predeclared behavior is observed and side effects meet contract.
18: 
19: ## 3. Quality gates and owner burden
20: Use the existing ATA-G0–G6 and G0–G6, with the new testing rounds as evidence, not substitute gates. The implementation group can be a bounded vertical slice under a work-package task ID; record all group IDs before proceeding. Split large groups where necessary, but never omit a group audit. Do not ask owner to test work known to fail. All internal rounds may run without separate releases. W0 already has initial online/offline owner pilot evidence on the exact QA binary; do not repeat unchanged tests. W1 and W2 are consolidated deliveries with distinct internal A/B/C/D milestones. W3 qualifies exact candidate; W4 verifies identity and publishes only approved bytes. One consolidated owner launcher per designated checkpoint and targeted manual checks only where automation cannot establish actual behavior. If changed artifacts invalidate required owner evidence, request only the affected retest plus mandatory qualification; explain why.
21: 
22: ## 4. Defect handling and closure
23: - P0: critical integrity, safety/privacy or pervasive result corruption. P1: major functional/statistical failure, wrong sample/fit/estimand, material data disclosure or lost results. P2: moderate material functional or reliability failure, including missing required behavior. Severity follows impact, not implementation effort. P3: minor; only demonstrably cosmetic exceptions permitted. P4: enhancement outside current approved scope. A missing required test is a coverage blocker even when no confirmed defect exists.
24: - Log each finding with exact candidate/build, requirement, reproduction, observed/expected, raw evidence, severity, root cause, impacted surfaces and status. Distinguish suspected defect, confirmed defect and coverage gap. Preserve all failed runs and original classifications; justify changes in classification and have Fable and external reviewer verify them.
25: - Every confirmed reproducible bug gets a permanent regression test. Show red on faulty predecessor where possible, green on fixed commit, and check affected dependencies. If red reproduction is impossible (e.g. unavailable runtime), document why and obtain independent verification of an equivalent fault probe; mandatory coverage cannot disappear.
26: - Fable reviews fixes independently from the exact new commit, checks the regression test itself, and records verified closure; external review remains necessary at checkpoint. Do not mark fixed simply because code changed. Repeat until no material blockers. If a defect recurs, reopen its original ID and investigate systemic causes (shared builder, schema, data identity, caching or comparator). No suppression, blanket catch, timeout increase, broadened tolerance or removed assertion as a substitute for root cause.
27: - For P3 exceptions, provide screenshots or precise reproduction, affected platforms, evidence of no effect on statistical values, inference, access, readability, privacy, persistence or workflow completion, mitigation, and owner's dated acceptance for exact candidate. A noncosmetic P3 is not eligible; fix or classify correctly. P4 backlog is separate and cannot enter pass numerator. Open P0–P2 cannot be waived under Rev4.
28: 
29: ## 5. Candidate qualification target
30: At each delivery require 100% of applicable mandatory predeclared requirements verified, numerical checks, negative controls, regressions, workflow and replay cases passed, required packaging/offline evidence in approved scope, and zero unexplained failures, skips, flakes, pending mandatory review, or unresolved material defects. Use exact denominators and per-case results; no averaging away a failed configuration. At final W3 require at least two consecutive successful, complementary qualification rounds on the same immutable publishable candidate as specified in `testing/Continuous_Qualification.md`. Require complete evidence and no mandatory unverified configurations. A fresh process or repeated run is evidence of stability, not independent numerical truth; maintain separate oracles. The final external review and owner approval are still required, even if all metrics are green. No promise of a bug-free release.
31: 
32: ## 6. Windows environment boundary
33: Required Windows installation/upgrade and owner-environment qualification are limited to the owner's existing computer. Developer may perform internal Windows/frozen automated tests and offline preflight in available environments, without a separate clean-machine or VM obligation; these do not replace required owner-environment evidence. Record OS build, architecture, display scaling, R runtime, existing environment, install route, exact artifact hash and whether offline was owner-attested or instrumented. Do not ask owner to provision a VM, reimage, uninstall working applications, remove global packages, or modify production projects. Preserve accepted portable baseline and backups; use side-by-side installation/test profile where supported, synthetic fixtures and disposable copies. Developer prepares reproducible preflight, package tree manifest, dependency checks and rollback plan before requesting owner execution. Existing-computer testing does not establish fresh-machine compatibility or universal Windows support. Record untested environments as OUT_OF_SCOPE (owner QA4-05), not PASS or a product defect. Actual failure of the required install/upgrade on owner machine is still a release blocker. If safe isolated upgrade cannot be achieved, HOLD and present a safe alternative for explicit owner decision. No automatic waiver of DPI/readability, package integrity, dependencies, offline functionality, or compatibility with supported historical project files on the owner's machine. Other platform claims must be limited to evidence.
~~~~
**`/mnt/e/sx_rev4_handoff/testing/Continuous_Qualification.md`** L25–30, L32–40 — sha256 `d59be1a9a3182aec1e562d8f42b8b44506da5f6858128dc7943c1265c53de2a7`

~~~~text
25: ## 3. Per-phase application
26: - W0: eight exact pilot contracts, additive GEE adoption, verifier NC01–22, workflow ATA-W01–07, actual GUI/frozen scope, inherited cases, cancellation, stale exports, wrong archive retry and output completeness. Verify the actual verifier against independent oracle. Preserve accepted alpha.2 and completed owner pilot; only targeted new tests if justified. Exit requires ATA-G0–G6, external review and owner approval before production changes.
27: - W1: A statistical core/GLM/effects and B design/diagnostics/teaching/code/standard plots/persistence. Run method vertical slices across import, model, native results, display, code, export and save/reopen. Independently qualify A, then B, and interactions. Confirm previously accepted model families and AMD unchanged or intentionally updated with regression. Fable audit each group and A/B separately. W1 cumulative package must include both gate tables.
28: - W2: C AMD/screening/guidance/validation and D Studio/engine/plot numerical fidelity. Exhaustive small-space enumeration against independent expected set; deterministic order under fixed seed; large space budget, resume, cancel and memory; exact fit transfer/plot grid, numerical layer extraction, code and export privacy. Test complete end-to-end workflows crossing A–D. Fable audits C and D separately and combined candidate. No new engine option advertised without capability and oracle coverage.
29: - W3: full inherited and new case inventory, clean source provenance, production distributable, all runtime dependencies, owner current-machine offline installer/upgrade, complete release stress/resilience and two complementary successful qualification rounds. Require zero material defects, no missing mandatory scope. No separate RC necessary if candidate meets all requirements; new material changes trigger requalification.
30: - W4: verify exact approved artifact hashes, tag/source tree, release notes/scope and published assets. No rebuild after approval without requalification. Final publication authorization explicit.
…
32: ## 4. Two final qualification rounds (minimum)
33: Freeze publishable candidate: exact source SHA, tree hash, portable/installer/executable hashes, R/Python/Qt/dependency manifests, immutable test inventory revision, fixtures and oracle versions. Capture baseline environment and test runner identity. Before owner request developer preflights all cases they can execute. For owner Windows-only paths provide one self-contained launcher with both rounds and concise manual checklist, not separate unnecessary downloads. An installation test may be performed once per exact artifact with second round exercising installed path; no destructive reinstall required. Use copies/backups, no owner data in stress tests.
34: - Q1: normal representative qualification, full required cumulative suite, real R replay, actual packaged/GUI workflows, offline environment, actual installer/upgrade and baseline measured stress. Save exact statuses and raw evidence.
35: - Q2: same immutable candidate, fresh processes/sessions and isolated output, repeat mandatory automated suite and stability-sensitive paths; complementary adverse inputs, alternate valid ordering/seed where predeclared, cancel/recovery/stale-state probes, repeated stress and independently selected Fable cases. No need to duplicate irreversible owner operations or require different hardware. One-time required installer/upgrade evidence may be shared if exact bytes and environment unchanged and independently checked; explicitly report reuse rather than claim second install. Q2 still includes actual installed application launch and use where applicable. New case selection must be frozen before scoring and cannot weaken Q1 obligations.
36: - Both rounds: full applicable inventory accounted for, mandatory failures/skips/flakes zero, distinct run IDs, actual environment and fixture/oracle identities, all material findings closed. Do not cherry-pick two passes from intermittent failures; a failure resets streak until root cause resolved, then rerun required rounds. Changing publishable binary, installer, runtime dependencies or relevant source means new candidate and two qualification rounds. Changing verifier/oracle/contract means new evidence revision, independent validation and rerun affected comparisons/rounds; do not carry stale pass. Pure documentation change with unchanged artifacts and no changed claims may retain evidence with documented impact review and renewed artifact approval as needed.
37: - Distinct complementary conditions do not make two runs statistically independent; report stability and scope, not a fabricated probability of correctness. Fable independently reviews raw evidence from both; external reviewer verifies and owner approves exact candidate. If owner machine cannot execute required tests, HOLD and report precise blocker. Clean machine/VM intentionally outside approved qualification scope.
38: 
39: ## 5. Stop and escalation
40: Repeat corrections without arbitrary cap. If recurring failures or no progress, pause affected group, prepare blocker report with reproducer, root cause hypotheses, attempted fixes and consequences, risk, alternative bounded solutions and exact decision needed. Continue unrelated authorized groups only if dependencies and evidence isolation permit. Never rush release, hide failed tests or convert mandatory cases to deferred. If Opus or Fable unavailable, mark relevant round BLOCKED; no substitution without explicit approval. Internal round results never advance W1–W4 absent authorization. Use `agent_templates/RELEASE_CONFIDENCE_SCORECARD.md` at each stop, with per-milestone summaries and evidence refs. A scorecard is a gate checklist, not a numeric quality probability.
~~~~
**`/mnt/e/sx_rev4_handoff/agent_templates/RELEASE_CONFIDENCE_SCORECARD.md`** L1–36 — sha256 `7346e5ab6392de1a86ba3e595d7b662700e26dd19f79f680c018daf7943e974d`

~~~~text
1: # Release confidence scorecard — blank template (NOT_RUN)
2: Do not compute a probability of no bugs. This is an evidence-based gate checklist. Complete separately for W0, A, B, C, D, combined W1/W2, final W3 and W4 as applicable; all applicable entries required. Record exact numerator/denominator, case IDs, raw evidence and exclusions. Reconcile original frozen inventory; exclusions never count as passes.
3: 
4: Package / milestone / group scope:
5: Candidate SHA / source and distributable hashes / environment:
6: Approved test inventory / reference and oracle version:
7: 
8: | Criterion | Required | Actual | Evidence / exclusions / review |
9: |---|---|---|---|
10: | Mandatory requirements verified | 100% applicable | NOT_RUN | |
11: | Applicable numerical comparisons | 100% | NOT_RUN | |
12: | Applicable negative controls | 100% | NOT_RUN | |
13: | Applicable inherited/new regression | 100% | NOT_RUN | |
14: | Applicable workflows/GUI | 100% | NOT_RUN | |
15: | Applicable fresh R replay | 100% | NOT_RUN | |
16: | Applicable stress/recovery | 100% | NOT_RUN | |
17: | Required offline/packaging/upgrade on existing owner PC | 100% applicable | NOT_RUN | |
18: | Groups with required Fable audits | 100% | NOT_RUN | |
19: | Corrections independently verified | 100% applicable | NOT_RUN | |
20: | Unexplained failures/skips/flakes | 0 | NOT_RUN | |
21: | Mandatory unverified configurations / blocked / pending review | 0 | NOT_RUN | |
22: | Open known P0/P1/P2 (separate counts) | 0 each | NOT_RUN | |
23: | Open noncosmetic or unapproved cosmetic P3 | 0 | NOT_RUN | |
24: | Cosmetic P3 approvals | All open cosmetic P3 explicitly approved | NOT_RUN | |
25: | Final consecutive qualification rounds Q1/Q2 | At least 2 on immutable candidate (W3 only) | NOT_RUN | |
26: | External review | GO for exact scope/candidate at package stop | NOT_RUN | |
27: | Owner acceptance | Explicit exact candidate and next authority | NOT_RUN | |
28: 
29: Planned / executed / PASS / FAIL / BLOCKED / REVIEW / NOT_RUN / justified N/A / approved cosmetic exceptions:
30: Unexpected warnings, flakes, repeated failures and corrective evidence:
31: Scope limitations (clean machine/VM OUT_OF_SCOPE per QA4-05; actual current owner PC details):
32: Known residual risks and supported configurations:
33: Fable final recommendation and exact SHA:
34: External independent recommendation:
35: Owner decision and date:
36: Final GO/HOLD (HOLD unless all required criteria and approvals met):
~~~~
### 4.3 ATA gates (Acceptance_Test_Plan) and testing layers

**`/mnt/e/sx_rev4_handoff/qa_reference/Acceptance_Test_Plan.md`** L1–15 — sha256 `4a1f96cb9f8efb056df7309e665b780dcf774d3adc60db82fc1b7968200450fa`

~~~~text
1: # Implementation and acceptance plan — proposed
2: 
3: ## Stage gates (all pending)
4: 
5: | Gate | Required evidence | Completion rule |
6: |---|---|---|
7: | ATA-G0 | Accepted v1.3.6 source/build, owner decision, inherited/audit register, source diff and pinned dependencies | No implementation against unaccepted baseline |
8: | ATA-G1 | Complete pilot case contracts, reviewed output mappings and independent sample identities; existing reference contracts resolved | Every case has explicit estimand/engine and exact oracle; no guessed mappings |
9: | ATA-G2 | Controller, worker, extraction and comparison unit tests including negative controls | All applicable controls pass; mocked tests labeled and excluded from app execution gates |
10: | ATA-G3 | Fresh A1 real R/app run, raw outputs and independent review | Every selected required check passes, no unexplained warnings, missing metrics or identity mismatch |
11: | ATA-G4 | A2 workflows and inherited AUD135/AUD134/55–61 coverage trace | Dedicated real execution tests; existing v1.3.6 gate evidence remains authoritative and is not replaced |
12: | ATA-G5 | Windows launcher, selected A3 Qt installed-path workflows, A4 offline/performance evidence | Actual Windows/installed runs; no source-only substitute; unresolved clean-machine gate tracked |
13: | ATA-G6 | Versioned developer/independent handoff, owner approval, reproducible one-run evidence archive | Accepted scope stated, gaps and limitations documented, no automatic baseline overwrite |
14: 
15: G0 is a hard prerequisite for implementation. G1–G6 are proposed follow-on work, not additions to the active corrective patch. Pilot cases do not cover all existing functionality. Map every supported method and relevant inherited requirement to a dedicated case or gap before broader release automation; retain full existing regression suite and owner gates.
~~~~
**`/mnt/e/sx_rev4_handoff/testing/Testing_and_Evidence.md`** L18 — sha256 `8c3b6205acbf28d66290a0b74d1729384a4d38fb303c30b9975cf66d3e2c2daf`

~~~~text
18: These layers supplement, never replace, seven feature gates and ATA-G0–G6. A1 real app/R vs A2 workflow vs A3 actual GUI/installed vs A4 offline/performance distinguished. R0 reference verification not app pass. Static read, mock, formula only, screenshot and process exit alone not equivalent to execution. Separate declared/executed/pass/fail/blocked/review/not_run/justified N/A/owner-deferred counts. A case can pass numerical anchors but not full observation contract. Gate cannot pass from percentage alone.
~~~~
### 4.4 W3 / W4 work packages

**`/mnt/e/sx_rev4_handoff/work_packages/W3_Qualification.md`** L4, L7, L13, L21–22 — sha256 `faa061d905e97572563e1be5f3cb167292e1c769faf7eda7646209490d83cdfb`

~~~~text
4: **Not authorized until both C and D accepted and owner GO.** Scope freeze cumulative A–D; no new statistical feature. Release candidate if corrections require it; final qualification always mandatory. Use exact G0–G6 and release gate matrix from Rev2, PDS and inherited obligations. Owner QA4-05 limits Windows qualification to existing owner computer; other required checks remain mandatory.
…
7: Opus reconcile all 40 decisions, 28 PDS, 24 original decisions, 92 inherited requirements, 17 historical groups, named audits, tests 55–61 and qualifications 47C/51B/52D against actual code, supported config registry and evidence. Enumerate exposed methods/options, menus, code/plot/export paths, supported and unsupported combos. No phantom implementation or silent downgrade. Mark missing or unsupported-required BLOCKED not N/A. All 82 capability/design/crosscutting seeds expanded as appropriate; 85 permanent campaigns preserved; reference-only future campaigns not current scope. Fable independently sample registry vs actual UI and R code; identify untested variants and differences from approved defaults. Complete requirement-to-case trace, open defects and approved dispositions; only owner may approve a genuine scope change; no material defect deferral or mandatory gap waiver under Rev4. Check dependency lock and exact predecessor commit.
…
13: Build source ZIP, portable and installer from same clean candidate SHA, record build commands/tools/compiler/Python/Qt/R versions and source hashes, dependency lock/transitive package list, ABI and license notices, executable and full tree hashes. No hidden internet runtime, telemetry, missing packages or required Python/R install; bundled R paths verified, local optional package installation deliberate. Test on owner’s existing Windows computer only: offline portable and installer, normal launch, upgrade from supported predecessor on copied projects, uninstall/reinstall and rollback of isolated test installation where safely supported (no user data loss; never remove the working baseline), permission/non-admin as supported, Unicode/space/long paths, local project and backup paths, missing/blocked dependency, R package versions. Test DPI/scaling and physical readability, monitor/window resizing, keyboard/copy/export and screen reader where feasible; explicitly record environment and limits. Do not claim actual installed-path from headless evidence or clean-machine/VM compatibility from current-computer testing. Record QA4-05 environment boundary; use backed-up copies and no destructive reinstall. Compare exact artifact tree/commit; generate manifest from actual built output, not expected template. Fable audits build script and asset manifest, verify included files and exclusions (no secrets, private owner data, oracle shipped in production runtime, test datasets inadvertently included). QA runner separate from runtime.
…
21: ## Rev4 final confidence checkpoint
22: Follow Continuous_Qualification.md §4 for Q1 and Q2. Exact immutable candidate, fresh processes, full mandatory inventory, complementary independent challenge and stress, one consolidated owner Windows launcher. Review current-computer installation/upgrade and offline evidence within scope; no clean machine requirement. Both rounds must pass consecutively, no unresolved P0–P2, no unapproved cosmetic P3, no unexplained failures/skips or mandatory gaps. Any changed release bytes restart required qualification. Complete confidence scorecard, Fable final audit, external review and exact owner approval before W4.
~~~~
**`/mnt/e/sx_rev4_handoff/work_packages/W4_Release.md`** L1–7 — sha256 `1c2bba6c101a89033268c412207b8af6bea6a2fa39d96ac6c14e0fcba70529f5`

~~~~text
1: # W4 — Stable v1.4.0 publication
2: 
3: **Rev4 quality mandate:** Apply QA_Policy_rev4.md, Continuous_Qualification.md and Stress_and_Reliability.md in `testing/`. Every implementation group has predeclared contracts, R1–R4 tests and Fable audit, correction/retest R5–R6 as needed, cumulative R7–R9 at milestone completion; external R10 and owner R11 at package stops. Zero unresolved P0–P2; only owner-approved cosmetic P3 exceptions. Mandatory missing evidence HOLD. No fixed correction limit. Windows installation/upgrade qualification on owner existing computer only.
4: ## W4.01 — Publish exact approved release
5: **No publication without explicit owner approval of exact candidate.** Developer confirms accepted SHA, source archive, portable, installer, manifest and evidence hashes match approved record. Any changed bytes or dependencies require requalification as appropriate; do not rebrand a different binary as tested. Fable verifies final hashes, release notes and scope against acceptance report; external reviewer/owner gates separate. Only publish approved files, release notes, checksum manifest, support/migration/rollback documentation and licenses. Do not publish private raw owner evidence, local paths, personal datasets, credentials or oracle contents unintentionally. Retain restricted accepted evidence, exact source/build provenance, fixtures/runner, test inventories, defect dispositions, reference versions and continuity records. Document supported configurations and limitations accurately; no claim all possible statistics verified or bug-free. Confirm public asset hashes after publication and record tag/commit; if mismatch stop promotion and investigate. Keep accepted alpha.2 and other historical records immutable; provide rollback to last accepted release without overwriting user projects. No new v1.5/1.6 work under this authority. Final owner report scope A+B+C+D, exact version, gates, open limitations, instructions and archive paths.
6: 
7: Rev4 release check: verify both final qualification rounds on exact published bytes, zero unresolved known P0–P2, no open noncosmetic P3, cosmetic P3 only with explicit owner record, all applicable mandatory gates and external/owner approval. Publish accurate current-computer qualification limitations; do not claim clean-machine or VM compatibility. W4 identity mismatch is HOLD, not an exception.
~~~~
### 4.5 Original seven-gate definitions (D18) and annex restatements

**`/mnt/e/sx_rev4_handoff/approved_specifications/Original_Decisions_PDS_and_Gates.md`** L76–92 — sha256 `d42ed45bb1b9f1d5ea499b7d42d430fa317ad588f8865b3e8586f12a74c5c88a`

~~~~text
76: Severity policy: P0 critical (statistical corruption/data loss), P1 major (incorrect inference/identity/major function), both must be resolved before unsafe affected capability ships; safe explicit refusal may be accepted if documented. P2 moderate requires fix or explicit owner-approved safe deferral. P3 minor can be documented for later; P4 enhancement backlog. No missing test counts as passed.
77: 
78: ### Seven-gate feature release process (approved D18)
79: 
80: | Gate | Deliverable and exit criterion |
81: |---|---|
82: | 0 Baseline | Verified accepted predecessor, commit/hash, existing capability and inherited register, fixture inventory and baseline tests |
83: | 1 Statistical implementation | Method-specific real-R/independent reference agreement; invalid configs and edge cases exercised |
84: | 2 Integration | Results/diagnostics/effects/teaching/code/plots, consistent registry and GUI behavior |
85: | 3 Regression/reproduction | Full old+new suite, negative controls, portable reproduction, exact sample/model/estimand comparisons |
86: | 4 Performance/packaging | Matched benchmarks, cancellation, resources, offline Windows installer, upgrade on copies, explicit gaps |
87: | 5 Independent audit | Review actual delivered source and evidence; independently reproduce material findings; report limitations |
88: | 6 Owner acceptance | Targeted GUI tests, disposition/GO-NO-GO, explicit stable baseline approval |
89: 
90: Separate master prompts and separate acceptance for 1.4.0 and 1.4.1. Previous rough estimates of 25–35 owner tests and 6–11 hours per release are planning estimates only, not guaranteed workloads. Risk-based owner testing is complementary to developer comprehensive testing. Full inherited obligations never shrink because feature scope is split.
91: 
92: **Current allocation note:** the preceding historical requirement for separate 1.4.0/1.4.1 master prompts is superseded by the owner's combined release decision. Preserve all 28 standards and gate definitions; the one final combined master will use cumulative internal checkpoints. Exact archived ledger wording recovered, not a new owner approval or claim that original chat transcripts were searched.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Master_Feature_Specification_rev1.md`** L75 — sha256 `11229fee913e66629271aa74d0a1718a55cc625e176335d0f86837c0a08a243a`

~~~~text
75: G0: accepted predecessor, source/portable/installer provenance as applicable, exact requirements/fixture/test inventory. G1: independent real-R or formula/native oracle matched to exact configurations and edge cases. G2: result/registry/diagnostics/effect/code/plot/GUI integration. G3: all inherited and new regressions, negative controls, actual fresh R replay and identity. G4: matched benchmarks, cancellation and resource scope, actual offline packaging/installer/upgrade verification or explicitly approved safe disposition. G5: independent audit of actual delivered source and raw evidence. G6: owner targeted GUI test and explicit approval. Gates are cumulative, not interchangeable with ATA-G0–G6. Each checkpoint retains earlier requirements, publishes commit/archive hashes, exact test IDs, raw outputs, failures/blocked and deviations, regression and benchmark evidence, dependency and license manifest, and reproducible portable build. Do not relabel missing checks pass. P0/P1 unsafe block; P2 fix or owner-approved safe deferral; P3/P4 document as applicable. No claim of publication certification.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_C_Implementation_Draft_rev1.md`** L38 — sha256 `c1d093072d85a6e510fedc7c05a8ce5783260eee18db7f01bc296d450ff4a087`

~~~~text
38: PF003 multiplicity, PF004 extreme log tails, PF029B enumeration/GLM-related exact configurations, PF030 screening, PF031 grouped/time validation, PF019/036 survey. Mapping is campaign-level, not proof of exact coverage; inspect actual keys and authoritative corrections before binding tests. Reuse A GLM references and inherited tests 55–61, exact sample rosters and independent adapter. Add targeted reference gaps only after mapping; do not rerun all 85 campaigns by default. Negative controls: wrong count/sign/offset, missing/duplicate hypothesis, wrong family or log-tail order, train/test overlap and preprocessing leakage, wrong survey design/domain/event, unsupported estimator advertised, stale transfer/cache, wrong resume order and consent violation. G0 accepted baseline; G1 independent R numerical and edge cases; G2 integrated GUI/registry/teaching/code/plot; G3 regression and reproduction incl negative controls; G4 matched performance/packaging; G5 independent audit; G6 explicit owner acceptance. No new R or app execution performed in this draft. All ten C decisions are proposals awaiting owner approval; BY, export schema additions, metric choices and rule/UX details are proposed implementation choices, not already approved guarantees. Exact fixture coverage and accepted-runtime binding remain open.
~~~~
Superseded Rev2 wording of G4 (history only, shows the QA4-05 change):
**`/mnt/e/sx_rev4_handoff/history/MASTER_rev2.md`** L143–153 — sha256 `4229e327e7bb99a678968cfc7d4753319df44210d892a13ff0926e76d80c681a`

~~~~text
143: | Feature gate | Required exit |
144: |---|---|
145: | G0 | Accepted predecessor, exact commit/archive identity, inherited requirements, pinned case/fixture inventory and baseline evidence. |
146: | G1 | Actual statistical implementation independently verified against matched configuration, exact keys, invalid/edge cases; no unsupported inference. |
147: | G2 | Results, diagnostics, effects, teaching, code, plots, registry, UI integration with exact fit identity. |
148: | G3 | Complete applicable inherited/new regression, negative controls, actual fresh R reproduction, identity and export. |
149: | G4 | Matched performance, cancellation, resources, offline packaging and upgrade or specifically approved safe disposition. |
150: | G5 | Independent audit of delivered actual source/build/raw evidence; not developer self-certification. |
151: | G6 | Owner targeted testing and explicit acceptance of stable checkpoint. |
152: 
153: Every gate must name scope, exact case IDs, results, exceptions and evidence. Report FAIL, BLOCKED, REVIEW, NOT_RUN, NOT_APPLICABLE (justified), DEFERRED (owner-approved) distinctly; do not count them as passes. P0/P1 unsafe failures block affected release, P2 fix or explicit safe owner-approved deferral, P3/P4 document. A planned method that is not implemented is not automatically N/A. No lowering tolerances after observing failures without independent scientific justification and reviewed contract revision. No suppressing failed cases, omitting warnings, changing expected answers, reusing stale output or calling tests passed because a process exited. No future release expansion (MI, new measurement, advanced longitudinal/survival/SEM/meta/causal/IRT/ML/Bayesian/networks) beyond inherited capabilities and approved v1.4.0. Preserve psych/lmerTest, R dependency closure and fully offline flexplot. Preserve local privacy, no telemetry/mandatory internet. Distinguish code-only from anonymized exports, including derived predictions/figures.
~~~~
### 4.6 Later amendments

**`/mnt/e/Downloads/StatExplore_W0_Formal_Acceptance_and_W1_Authorization.md`** L10, L75 — sha256 `bde5f03c71b232b5d27ed4de22053f5a08474ca9afea07e5d9b20f4c082fa634`

~~~~text
10: The owner formally accepts Application Testing Adapter v0.3.3 delivered in QA-ATA.5 within the verified scope and closes W0 within that scope. The owner approves transferring W0-D12, W0-D13 and W0-D14 to mandatory Alpha.3 corrective work, without waiving these defects. Preserve all outstanding workflow, performance and applicable release qualification requirements. The owner authorizes integration of the accepted adapter into Alpha.3 and completion of Milestones A+B under Revision 4 and the approved development policies. All three P2 defects must be corrected and independently verified before Alpha.3 acceptance.
…
75: - Preserve outstanding workflow, performance, reliability and applicable release qualification requirements, including expanded A2 workflow coverage, comprehensive A4 performance qualification and physical display scaling where applicable. Scoped W0 acceptance does not establish these capabilities.
~~~~
**`/mnt/e/Downloads/StatExplore_Alpha5_Consolidated_Correction_Directive_rev1.md`** L69 — sha256 `85a62f20505e1a982be233d67e29922bb8ca352eb638aa6cf3dcac51b6e4a921`

~~~~text
69: Do not change scientific tolerances, expected reference values, historical schemas or qualification gates merely to achieve green tests. Independent qualification will cover unresolved defects and the required statistical, GUI, replay, privacy, stress, offline, package and install/upgrade evidence. No clean-machine/VM requirement under QA4-05; second-computer portable test is supplemental. Required owner-existing-computer installation/upgrade and physical GUI checks remain outstanding. Stable requires zero unresolved P0–P2, only explicitly approved cosmetic P3 exceptions, complete applicable coverage, G0–G6 and ATA gates, two complementary successful rounds on the exact immutable candidate, and explicit owner acceptance. No W3 or publishing authorization in this directive. No arbitrary limit on correction rounds. Request explicit decision for any scientific scope change or unresolved mandatory configuration.
~~~~
**`/mnt/e/Downloads/StatExplore_Alpha6_PreBeta_Correction_Directive_FINAL_rev3.md`** L54 — sha256 `faf4e44e57dbc0b9d3701729c25d09824a762cc678c103a06b378bd2c8e39635`

~~~~text
54: Beta readiness requires verified residual fixes, applicable approved feature completion, no material unresolved statistical/privacy/identity/reliability defects, and complete traceability. Formal stable acceptance: Rev4 G0–G6 and ATA-G0–G6, zero unresolved P0–P2, only explicitly approved cosmetic P3, all applicable requirements and evidence, two consecutive complementary successful qualification rounds on the same exact immutable publishable build, explicit owner acceptance. Material candidate changes/failures reset qualification as applicable; no rebuild after approval without requalification. Q1 full normal cumulative qualification; Q2 fresh-process repeat mandatory automated suite and complementary adverse/stress/recovery ordering. Verify actual installed operation and safe offline upgrade on owner's existing PC with isolated synthetic copies/backups; clean-machine/VM installation remains deferred by owner and not mandatory under QA4-05. Physical DPI 100/125/150%, original problematic 1536x864 logical resolution, screen-reader/accessibility scope, install/upgrade/rollback/uninstall and remaining ATA negative/interrupted-run controls carry forward. Do not change Windows long-path policy; controlled refusal if unsupported. Full current inventory of 37 external IDs retained; favorable evidence does not establish formal closure. No beta/stable publication authorization in this directive.
~~~~
**`/mnt/e/Downloads/StatExplore_Alpha7_PreBeta_Correction_Directive_FINAL_rev2.md`** L50 — sha256 `1e7e39e696739ce89d0ede609e1db1be011b0edc953434d79e79f2ea19e7649d`

~~~~text
50: Beta readiness: corrected residuals and applicable approved features, no material unresolved statistical/privacy/identity/reliability defects, complete traceability, independent evidence. Stable: Rev4 G0–G6 and ATA-G0–G6; zero open P0–P2, only explicit approved cosmetic P3; two consecutive complementary successful rounds on exact same immutable publishable build (Q1 full normal cumulative; Q2 fresh process mandatory automated repeat plus complementary adverse/stress/recovery). Material change/failure resets as applicable; no rebuild after approval without requalification. Explicit owner release authorization required. No publication authorized by this directive.
~~~~
**`/mnt/e/Downloads/Developer_Evidence_Request.md`** L5 — sha256 `038e512f3743e2940ee78682f2e784da25a6ab2705f6b56029d1e043139df381`

~~~~text
5: Q1 and Q2 on same Beta.1 candidate were favorable, with 4 last-bit raw failures in each round explained by matched Windows predecessor diagnostic under approved 45A-06; no tolerance change. 44C–F deferred to v1.8; distribution portable-only. Please do not rebuild or publish yet. We are reconciling existing evidence for final acceptance and request no discretionary feature change.
~~~~
**`/mnt/e/sx_b2_work/in/StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md`** L24, L80, L139–140, L142–163 — sha256 `bb77f02dfe6a1136fa955c2b66915e1dd02734f0b231fd74ed85dc984d5ecdf9`

~~~~text
24: | 45C-D04 | Correct ATA-01/02, resolve six failures, both interruption archive contracts and cross-runtime replay. |
…
80: Four tests need `ATA_CURRENT_KILLED`: `test_proc09_10_killed_and_never_started_gui`, `test_proc09_erasing_the_kill_cannot_make_a_pass`, `test_proc10_fabricated_gui_record_after_failed_a1`, `test_xver07_current_killed_archive`. Two need `ATA_KILLED_SOURCE_ZIP`: `test_erasing_the_kill_is_not_a_pass`, `test_killed_run_replays_and_never_passes` (historical 0.6.0 source pilot contract in test descriptions). Provide appropriate pinned genuine killed-worker archives for both contracts, or versioned independently reviewed equivalent successor coverage. Never fabricate an archive by relabeling. Deliberate interrupt must not mark unstarted or killed work as success; test missing/altered process ledger, fabricated GUI records, failed A1 and clean retry. Preserve Q2 interruption evidence but do not assume it substitutes for exact archive contracts. NC01–NC22: retain all 62 adapter nodes and NC14 dedicated workflow tests. ATA-W01–W07: maintain existing real workflow and kit evidence. Dedicated A2 adapter automation not automatically required (Acceptance_Test_Plan permits authoritative inherited workflow evidence); A4 actual offline/performance remains required.
…
139: - 44C (display scaling 100/125/150%, 1536×864 logical resolution), 44D accessibility/screen reader, 44E offline installer/upgrade, 44F rollback/uninstall deferred by owner to v1.8 (supersedes v1.6). Clean-machine/VM qualification deferred. Record DEFERRED — OWNER APPROVED, not PASS. Does not waive actual material GUI defects, ordinary portable usability, offline behavior, historical compatibility, privacy, numerical correctness or recovery.
140: - 45A-07: stable distribution Windows x64 portable-only. Retain installer privately/unqualified; do not publish it as stable or claim installed qualification. Adaptive display precision and all v1.5+ discretionary features excluded.
…
142: ## 10. Developer submission gate (one consolidated candidate)
143: 
144: Internally complete corrections and test iterations before submitting a release candidate; do not send separate public releases for each issue. Submit one immutable candidate only after applicable requirements are implemented, conditional scope conflicts resolved, red/green controls and full internal qualification pass, and no material known unresolved P0–P2 or mandatory missing evidence. An internal audit HOLD is not ready for independent acceptance. Document residual P3s individually for explicit owner decision; no blanket waiver. Developer fresh-context audit does not substitute for independent external qualification or owner authorization.
145: 
146: Deliver a single coordinated candidate handoff containing:
147: 
148: 1. Exact commit/tag/build identifiers, clean tree, ancestry and full change inventory against c311f9b (including docs/test/QA-only changes separately). Source ZIP, Windows x64 portable ZIP, privately retained installer (not authorized stable), acceptance kit, ATA pilot kit/controller and evidence ZIP, SHA256SUMS, embedded build/version metadata, dependency locks and runtime inventories, provenance/packaging notes. Keep Beta.1 release files and original predecessor evidence unchanged. Submit privately or as an explicitly pre-release candidate only per existing authorized workflow; no stable publication or claim of acceptance.
149: 2. Per-finding correction report with severity/impact and actual Beta.1 red vs corrected green evidence; systematic context audit inventory; positive, negative, actual GUI/frozen and native/reference tests; all new and historical controls with named nodes, exact identities and reproducible scripts. If a prior source suspicion cannot reproduce, give precise reasoning and positive controls; do not close by silence.
150: 3. Full final-commit source suite (all applicable collected files), complete configured ATA suite (all supported runtimes, both killed-worker contracts), acceptance kit, strict review, native R and actual Windows frozen tests. Preserve 276 previous frozen IDs, 39 ATA contract/refusal cases, 32 GUI routes, 55 anchors, historical 188 records and all independent inventories or explicitly version/map successors without weakening coverage. Detailed per-node JUnit, console, collection/skip/warning classifications, runtime versions, hashes, raw/published derivation and independent audit outputs. Explain actual skipped controls; no mandatory uncovered skip. Distinguish developer tests, real runtime tests, source oracles and independent reference calculations.
151: 4. Updated 321-row register and Rev4 crosswalks, exact source/kit/ATA evidence, historical/independent audit closure, new requirement rows and approved deferral/limitation records. Include original governing Rev4 documents or exact excerpts for disputed scope and gate definitions; identify any remaining owner decision, explicitly no undisclosed requirements exceptions. Machine-readable IDs and outcomes, avoid delimiter ambiguity in parameterized node names. Document evidence consistency fixes and evidence privacy verification. Return internal audit findings and dispositions, including reproducible raw outputs or privacy-safe derivatives.
152: 5. Matched A4 and other performance evidence (§8), offline portable, portability/long-path and recovery records; versioned manual acceptance plan mapping ISO/TI/VAL/D10/RP/P and prior checks to actual required remaining physical steps; exact synthetic fixtures and simple instructions for only genuinely necessary owner actions. Do not label automated GUI tests as owner physical tests.
153: 6. Updated release notes, capabilities, known limitations, reproduction and support instructions, future maintenance/deferral register. No claims of unsupported multinomial estimands, full model-refitting power, installed operation, or fully qualified accessibility. Clearly distinguish development version label from release authorization. Include concise final GO/HOLD recommendation and remaining mandatory gaps. All public derivatives sanitized, no private raw data, machine/profile identifiers or unnecessary path disclosure.
154: 
155: ## 11. Independent qualification and stable authorization (45C.4–45D)
156: 
157: Independent reviewer will ingest the exact corrected candidate, verify artifacts against pinned hashes and build provenance, inspect source/delta and original governing contracts, perform independent statistical reference work and deterministic adverse regressions, then repin existing Combined v0.7.0/Final v0.8.0 runners and canonical fixtures to new immutable candidate (do not merely relabel old runners). Reuse historical coverage rather than recreate infrastructure. Produce new versioned combined runner(s) only after actual artifact identities are known; include new correction controls, configured ATA and killed-worker verification, all identified statistical gaps, historical tests and performance controls. Minimize manual owner testing by consolidating sessions. Source-level checks cannot substitute for required actual Windows/frozen/physical evidence.
158: 
159: Q1: full normal cumulative independent qualification on exact publishable artifact, all applicable mandatory numerical/native/frozen/ATA, regressions, privacy, integrity, replay and reference checks. Q2: fresh process, unique run ID, mandatory automated repeat plus complementary adverse, recovery, cancellation, interruption, stress, path/relocation and applicable physical portable qualification. Both rounds same exact artifact bytes; retain every raw failure and individual disposition, independently verify evidence inventories and hashes. Prior Beta.1 Q rounds are valuable baseline/history, not successful rounds on changed Beta.2. Material failure/change resets qualification as applicable under Rev4. No tolerance relaxation or automatic acceptance from aggregate totals. No third round merely for cosmetic naming when bytes unchanged.
160: 
161: Physical portable checklist: reconcile actual required ISO 1–4 (EDA, Model Comparison, Analysis Builder windows, Studio tabs on switch), TI 1–2 (held values, Example Finder), VAL 1–2 (deferral wording and eligible run), D10 1–3 (standardized targets, class contrasts, PRED-NO-ROWS), RP 1 (direct Rscript bundle replay), P 1–3 (offline start/title/one-sample t), plus applicable targeted Teaching/Visualization Studio and new identity/consent regressions. Distinguish predecessor owner evidence, current automated GUI and current physical checks. Use deterministic GUI triggers for race defects; do not require owner to race import completion manually. Verify physical steps expressly mandatory on final candidate; honor v1.8 deferrals. Offline owner attestation not independent network monitoring.
162: 
163: Final independent record must explicitly score original G0–G6 and ATA-G0–G6 using governing definitions and approved amendments, with per-gate artifact identity, mandatory inventory, actual outcomes, residuals and decision. G0 provenance/baseline; G1 statistical; G2 integration; G3 regression/reproducibility; G4 performance/packaging; G5 independent acceptance; G6 explicit owner authorization (summary only, exact governing texts control). ATA gates additionally cover contract/refusal, negatives, Windows/workflow, replay and owner evidence according to actual plan. Zero unresolved material P0–P2; only explicitly approved acceptable residual P3s; all applicable mandatory requirements satisfied; two successful complementary rounds; owner explicit release authorization required. Do not represent deferred as pass or an unsupported estimand as reproduced.
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/BETA1_FINAL_EVIDENCE_RECONCILIATION.md`** L142–145 — sha256 `fe04c9337376c4eb34b7f0c79f0a433c3a212475fa1f9a345d9bca8c7f70e1e3`

~~~~text
142: From the Rev4 crosswalk (`rev4/`: 82 C/P/X rows 76 COVERED / 6 PARTIAL; 40 acceptance groups 38 / 2; 40 decision rows
143: 38 / 2; 27 inherited gaps 20 / 4 / 3 not in v1.4 scope; NC01–22 + ATA-W01–07 29 / 29 COVERED) and the register crosswalk. Approved deferrals (42A-02; owner
144: decisions 2, 4, 5; the 2026-12-08 v1.8 deferral of display scaling, accessibility, installation, upgrade, rollback,
145: uninstall) and refusals by design are cited per row and are not listed here.
~~~~
### 4.7 Analysis — scoring notes (preparer's interpretation)

Feature gates (master L166–174 controlling; D18 originals L80–88 preserved): **G0** accepted predecessor / exact identity / inherited requirements / pinned inventory; **G1** independent statistical verification incl. invalid/edge cases, *“no unsupported inference”*; **G2** results/diagnostics/effects/teaching/code/plots/registry/UI with exact fit identity; **G3** complete regression + negative controls + fresh R reproduction + identity/export; **G4** matched performance, cancellation, resources, offline packaging and upgrade *“within owner-existing-computer scope (QA4-05)”*; **G5** independent audit (not self-certification; Fable ≠ G5, RELEASE_GATES L13); **G6** owner targeted testing and explicit acceptance. Status vocabulary and *“DEFERRED (historical or genuine out-of-scope, not a waiver of mandatory coverage)”* per master L176.

ATA gates (ATP L7–13): **ATA-G0** accepted baseline; **ATA-G1** complete contracts/oracles; **ATA-G2** controller/worker/comparison unit tests incl. negative controls (mocks excluded from app gates); **ATA-G3** fresh A1 real R/app run with independent review; **ATA-G4** A2 workflows and AUD135/134/55–61 trace — *“Dedicated real execution tests; existing v1.3.6 gate evidence remains authoritative and is not replaced”*; **ATA-G5** Windows launcher, A3 Qt installed-path workflows, A4 offline/performance — *“no source-only substitute”*; **ATA-G6** versioned handoff, owner approval, reproducible one-run archive. Master L76 restates them and requires distinguishing them from feature G0–G6.

Points the final record must handle explicitly:
1. **Release-level gates also require** (QA_Policy §5, Continuous_Qualification §4, W3 L21–22, W4 L7): two consecutive complementary rounds Q1/Q2 on the same immutable bytes; zero open P0–P2; P3 only cosmetic with owner approval; zero unexplained failures/skips/flakes; external GO; explicit owner authorization. Beta.2 directive §11 restates these.
2. **G4 / ATA-G5 / W3.03 installer, upgrade, rollback, uninstall, DPI, accessibility:** Rev4 text requires them on the owner's existing computer; the owner later deferred 44C–44F to v1.8 and set 45A-07 portable-only (Beta.2 directive L139–140; Developer_Evidence_Request L5; reconciliation L144). These elements must be scored **DEFERRED — OWNER APPROVED**, never PASS, and the gate decision must state the residual. The **installed-path** part of ATA-G5 (*“selected A3 Qt installed-path workflows … Actual Windows/installed runs”*) falls under 44E/45A-07; the portable A3/A4 parts remain mandatory. Primary owner record for 44C–F/45A-07 not in the supplied files (see §0).
3. **ATA-G4 wording vs directive §5:** ATP L11 requires *“Dedicated real execution tests”* of the A2 workflows; the Beta.2 directive (L80) says dedicated **adapter automation** is not automatically required because inherited workflow evidence is authoritative. Reading consistent with both: each ATA-W01–07 needs real (non-mock) execution evidence on the candidate, which may come from the application's own real workflow tests and kit, not necessarily the ATA controller. W0 acceptance L75 keeps *“expanded A2 workflow coverage”* outstanding. Not a conflict, but the scorer should cite the specific executed tests per W-anchor.
4. **ATA-G0–G6 were accepted for W0 only within scope** (W0 acceptance L10, adapter v0.3.3); the final record must re-score them for the Beta.2 candidate (Alpha.6 L54, Alpha.7 L50: *“Stable: Rev4 G0–G6 and ATA-G0–G6”*).
5. **Clean-machine/VM:** OUT_OF_SCOPE / NOT QUALIFIED (QA4-05), not PASS and not a defect.

**Conflict:** No conflict between the gate definitions and later amendments; the amendments narrow G4/ATA-G5 physical/installer elements by explicit owner deferral. **Owner decision needed:** No new decision; attach the primary 44C–F/45A-07 owner record to the final gate record.

## 5. G15 / G18 (mediation / reliability) and the v1.8 deferrals 44C–44F, 45A-07

### 5.1 Governing Rev4 text
**`/mnt/e/sx_rev4_handoff/reference_mappings/Inherited_Gap_Register_rev5.csv`** L1, L16, L19 — sha256 `3650618ee70b95302f455ed49b8fa0380c2b33a4b57576ec32b03604ab06626c`

~~~~text
1: id,prior_reference,remaining_focus,status
…
16: G15,PF063/065,Linear path only; inherited mediation and identification,OPEN for actual application/configuration acceptance
…
19: G18,PF045C–048/062–067/080–085,"Full fitted latent/IRT, reliability and EFA variants",OPEN for actual application/configuration acceptance
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Capability_Matrix_rev5.csv`** L1, L48, L53 — sha256 `400416f8afbbc2be152abc6b64f509d8886cd27ea6b63dd9892d326dc0f76b71`

~~~~text
1: id,name,milestone,action,source_route,reference_candidates,remaining_checks,application_status
…
48: C47,Mediation,A/B/C inherited,Retain inherited / later milestone as scoped,mediation,inherited; PF063/PF065 future reference only,Retain inherited bootstrap/identification; no new causal mediation.,NOT ESTABLISHED by this preparation; inherited behavior retained
…
53: C52,Reliability/measurement existing,A/B/C inherited,Retain inherited / later milestone as scoped,alpha; measurement.py,inherited; PF045C–048 future references only,Retain reliability existing; no EFA/agreement expansion.,NOT ESTABLISHED by this preparation; inherited behavior retained
~~~~
**`/mnt/e/sx_rev4_handoff/reference_mappings/Reference_Campaign_Index_rev5.csv`** L1, L46, L63–66, L81 — sha256 `cf9ed4bf6f773c7462829fa9f75e17a74fbb9f99094caf92018598ae6bdfd9a1`

~~~~text
1: campaign,topic,authoritative_case,reference_release,runner_job,archived_R_evidence,windows_verdict,comparisons,scope,app_status,current_release_scope,application_status,proposed_milestone
…
46: PF045,Reliability,PF045C,1.6.0,PF045_047C,PF045_047C/evidence/archives/PF045_047C_R_Results_20261127_214745.zip,PASS,43,Exact archived configuration only,Not established by reference run,Future roadmap reference — no new feature authorization,NOT ESTABLISHED by archived reference run,Future roadmap only
…
63: PF062,Fixed CFA covariance,PF062,1.9.0,PF055_085,PF055_085/evidence/PF055_085_R_Results_20261127_222655.zip,PASS,73,Exact archived configuration only,Not established by reference run,Future roadmap reference — no new feature authorization,NOT ESTABLISHED by archived reference run,Future roadmap only
64: PF063,OLS path model,PF063,1.9.0,PF055_085,PF055_085/evidence/PF055_085_R_Results_20261127_222655.zip,PASS,20,Exact archived configuration only,Not established by reference run,Future roadmap reference — no new feature authorization,NOT ESTABLISHED by archived reference run,Future roadmap only
65: PF064,Fixed latent structural model,PF064,1.9.0,PF055_085,PF055_085/evidence/PF055_085_R_Results_20261127_222655.zip,PASS,27,Exact archived configuration only,Not established by reference run,Future roadmap reference — no new feature authorization,NOT ESTABLISHED by archived reference run,Future roadmap only
66: PF065,Linear indirect effect,PF065,1.9.0,PF055_085,PF055_085/evidence/PF055_085_R_Results_20261127_222655.zip,PASS,7,Exact archived configuration only,Not established by reference run,Future roadmap reference — no new feature authorization,NOT ESTABLISHED by archived reference run,Future roadmap only
…
81: PF080,Fixed Rasch,PF080,1.12.0,PF055_085,PF055_085/evidence/PF055_085_R_Results_20261127_222655.zip,PASS,50,Exact archived configuration only,Not established by reference run,Future roadmap reference — no new feature authorization,NOT ESTABLISHED by archived reference run,Future roadmap only
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_CONSOLIDATED_SCOPE_PLAN.md`** L33, L65 — sha256 `6f8f98d165dc2e2fbc4b999f84e76085fbcefa3897620d5f52412d986e7f402e`

~~~~text
33: Detailed method inventory and existing/conditional scope: use unchanged rev3 matrix and rev4 overlay; do not convert conditional configurations to supported claims. New methods, supported configurations and package redistribution rights require actual verification. No advanced missing-data/MI, reliability/agreement/EFA expansion, advanced multilevel modeling, survival, zero-inflated/hurdle, diagnostic accuracy, CFA/SEM, meta-analysis, causal inference or IRT added here beyond existing inherited functionality. Future roadmap v1.5–1.12 remains provisional as recorded. No unnecessary ML/network features.
…
65: Current: v1.3.6 HOLD; targeted corrective follow-up proposed as v1.3.7. After accepted corrective baseline and verified adapter pilot, finalize combined v1.4.0 implementation master prompt against actual production registry, exact original 28 PDS and seven gates; get owner approval of bounded catalog and stage contracts. Original 1.4.1 features now planned within v1.4.0; no separate public feature release required. v1.4.x corrective patches as necessary; v1.5 MI, v1.6 reliability/agreement/EFA, v1.7 advanced multilevel/growth, v1.8 survival/count extensions/diagnostic accuracy, v1.9 CFA/SEM, v1.10 meta, v1.11 causal, v1.12 IRT remain provisional. No later feature work authorized. This overlay does not replace historical decisions or accepted archives.
~~~~
**`/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_Development_Continuity_rev2.4.md`** L43 — sha256 `2b5dc8a16a96c4fd1fc63710de22aeb3186c69e4ededfffca01d136db5de726b`

~~~~text
43: Dedicated Visualization Studio and integrated analysis UI already approved; retain exact AMD Visualize Model separate from Open Full Analysis, original fit identity and plot code. In 1.4.0 build shared model/prediction/registry interfaces without implementing the full 1.4.1 Studio. Existing features (AMD, plots, survey, persistence) remain operational in both releases. Later roadmap unchanged: 1.5 missing data/imputation; 1.6 reliability/agreement/EFA; 1.7 multilevel/longitudinal; 1.8 survival/advanced count/diagnostic accuracy; 1.9 CFA/SEM; 1.10 meta-analysis; 1.11 causal inference; 1.12 IRT; 1.13 prediction/ML; 1.14 Bayesian; 1.15 networks; 2.0 integrated teaching/research. No premature advanced methods.
~~~~
**`/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md`** L57 — sha256 `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af`

~~~~text
57: - Windows installation/upgrade qualification is on the owner’s existing computer only (QA4-05); clean machine/VM not required and not qualified. Provenance, physical scaling and other required checks on that computer remain mandatory; do not claim untested environments.
~~~~
Rev4 text on the elements later deferred (installer/upgrade/DPI/accessibility):
**`/mnt/e/sx_rev4_handoff/work_packages/W3_Qualification.md`** L13 — sha256 `faa061d905e97572563e1be5f3cb167292e1c769faf7eda7646209490d83cdfb`

~~~~text
13: Build source ZIP, portable and installer from same clean candidate SHA, record build commands/tools/compiler/Python/Qt/R versions and source hashes, dependency lock/transitive package list, ABI and license notices, executable and full tree hashes. No hidden internet runtime, telemetry, missing packages or required Python/R install; bundled R paths verified, local optional package installation deliberate. Test on owner’s existing Windows computer only: offline portable and installer, normal launch, upgrade from supported predecessor on copied projects, uninstall/reinstall and rollback of isolated test installation where safely supported (no user data loss; never remove the working baseline), permission/non-admin as supported, Unicode/space/long paths, local project and backup paths, missing/blocked dependency, R package versions. Test DPI/scaling and physical readability, monitor/window resizing, keyboard/copy/export and screen reader where feasible; explicitly record environment and limits. Do not claim actual installed-path from headless evidence or clean-machine/VM compatibility from current-computer testing. Record QA4-05 environment boundary; use backed-up copies and no destructive reinstall. Compare exact artifact tree/commit; generate manifest from actual built output, not expected template. Fable audits build script and asset manifest, verify included files and exclusions (no secrets, private owner data, oracle shipped in production runtime, test datasets inadvertently included). QA runner separate from runtime.
~~~~
**`/mnt/e/sx_rev4_handoff/testing/QA_Policy_rev4.md`** L11, L33 — sha256 `a8ec38e91db975c0c0441fd65314bf36f550ec97f8f288a489fa960aeae3a0a6`

~~~~text
11: | QA4-05 | Only test on owner's existing computer for Windows installation and upgrade. | Final real install/upgrade qualification on that machine, using backed-up copies and isolated test data. Clean machine/VM compatibility NOT QUALIFIED, not PASS; not a required test for this release. Developer retains source/automated preflight and package inspection; no separate clean machine or VM requirement. |
…
33: Required Windows installation/upgrade and owner-environment qualification are limited to the owner's existing computer. Developer may perform internal Windows/frozen automated tests and offline preflight in available environments, without a separate clean-machine or VM obligation; these do not replace required owner-environment evidence. Record OS build, architecture, display scaling, R runtime, existing environment, install route, exact artifact hash and whether offline was owner-attested or instrumented. Do not ask owner to provision a VM, reimage, uninstall working applications, remove global packages, or modify production projects. Preserve accepted portable baseline and backups; use side-by-side installation/test profile where supported, synthetic fixtures and disposable copies. Developer prepares reproducible preflight, package tree manifest, dependency checks and rollback plan before requesting owner execution. Existing-computer testing does not establish fresh-machine compatibility or universal Windows support. Record untested environments as OUT_OF_SCOPE (owner QA4-05), not PASS or a product defect. Actual failure of the required install/upgrade on owner machine is still a release blocker. If safe isolated upgrade cannot be achieved, HOLD and present a safe alternative for explicit owner decision. No automatic waiver of DPI/readability, package integrity, dependencies, offline functionality, or compatibility with supported historical project files on the owner's machine. Other platform claims must be limited to evidence.
~~~~
### 5.2 Later amendments and status records

**`/mnt/e/Downloads/StatExplore_Alpha6_PreBeta_Correction_Directive_FINAL_rev3.md`** L54 — sha256 `faf4e44e57dbc0b9d3701729c25d09824a762cc678c103a06b378bd2c8e39635`

~~~~text
54: Beta readiness requires verified residual fixes, applicable approved feature completion, no material unresolved statistical/privacy/identity/reliability defects, and complete traceability. Formal stable acceptance: Rev4 G0–G6 and ATA-G0–G6, zero unresolved P0–P2, only explicitly approved cosmetic P3, all applicable requirements and evidence, two consecutive complementary successful qualification rounds on the same exact immutable publishable build, explicit owner acceptance. Material candidate changes/failures reset qualification as applicable; no rebuild after approval without requalification. Q1 full normal cumulative qualification; Q2 fresh-process repeat mandatory automated suite and complementary adverse/stress/recovery ordering. Verify actual installed operation and safe offline upgrade on owner's existing PC with isolated synthetic copies/backups; clean-machine/VM installation remains deferred by owner and not mandatory under QA4-05. Physical DPI 100/125/150%, original problematic 1536x864 logical resolution, screen-reader/accessibility scope, install/upgrade/rollback/uninstall and remaining ATA negative/interrupted-run controls carry forward. Do not change Windows long-path policy; controlled refusal if unsupported. Full current inventory of 37 external IDs retained; favorable evidence does not establish formal closure. No beta/stable publication authorization in this directive.
~~~~
**`/mnt/e/Downloads/Developer_Evidence_Request.md`** L5 — sha256 `038e512f3743e2940ee78682f2e784da25a6ab2705f6b56029d1e043139df381`

~~~~text
5: Q1 and Q2 on same Beta.1 candidate were favorable, with 4 last-bit raw failures in each round explained by matched Windows predecessor diagnostic under approved 45A-06; no tolerance change. 44C–F deferred to v1.8; distribution portable-only. Please do not rebuild or publish yet. We are reconciling existing evidence for final acceptance and request no discretionary feature change.
~~~~
**`/mnt/e/sx_b2_work/in/StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md`** L28, L95, L104, L139–140, L165 — sha256 `bb77f02dfe6a1136fa955c2b66915e1dd02734f0b231fd74ed85dc984d5ecdf9`

~~~~text
28: | 45C-D08 | Preserve prior owner decisions, v1.8 physical deferrals, portable-only stable policy, numerical pins, privacy and two successful complementary qualification rounds. |
…
95: | C47 mediation | Existing inherited linear path/indirect effect only. Independently verify bootstrap percentile CI using matched draws or justified resampling protocol; path a/b/c', indirect effect, sample identity/missingness, invalid roles and failed draws with denominators and reproducible seed. No new causal mediation. |
…
104: G21: original planning and evidence crosswalk support analytical designs only (P12 approximation, PF054 future roadmap). Verify binding Rev4 source; preserve whole-cluster rounding, design effect 1+(m−1)ICC, assumptions, recruitment/attrition, boundary checks and reference results. No full model-refitting/simulation-based power expansion unless governing requirement conflicts and owner approves disposition. G15/G18 future expansions likewise not authorized; preserve inherited mediation/reliability. No future version number is authorized for any deferred feature by this directive.
…
139: - 44C (display scaling 100/125/150%, 1536×864 logical resolution), 44D accessibility/screen reader, 44E offline installer/upgrade, 44F rollback/uninstall deferred by owner to v1.8 (supersedes v1.6). Clean-machine/VM qualification deferred. Record DEFERRED — OWNER APPROVED, not PASS. Does not waive actual material GUI defects, ordinary portable usability, offline behavior, historical compatibility, privacy, numerical correctness or recovery.
140: - 45A-07: stable distribution Windows x64 portable-only. Retain installer privately/unqualified; do not publish it as stable or claim installed qualification. Adaptive display precision and all v1.5+ discretionary features excluded.
…
165: Stable publication: recommend promoting the exact independently qualified portable artifact without modifying embedded metadata or executable solely to remove beta designation. Plan any desired stable version-label/build metadata before freeze if needed; once qualified, no rebuild, repack, binary patch or metadata change that alters qualified artifact without impact assessment and required requalification. Public stable tag/release metadata and names must truthfully describe the underlying artifact, checksum and version; preserve commit and byte lineage. Verify published download fingerprints against accepted artifacts. If exact stable-label semantics require a different executable, settle this before final rounds, not after. Stable distribution portable-only; keep installer privately and withhold stable support claim. No publication until independent GO and separate explicit owner authorization.
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_inherited_gaps_crosswalk.csv`** L1, L16, L19 — sha256 `87d0c6a1b838f3903eeb4b2f22a4be0a611294bfea9e252511006cd213ad2ce8`

~~~~text
1: rev4_id,title,prior_reference,disposition,exact_tests,test_outcomes,adapter_noenv_prelim,kit_checks,ata_cases,decision_or_reason,missing
…
16: G15,Linear path only; inherited mediation and identification,PF063/065,NOT_IN_V1_4_SCOPE,tests/test_analyses.py::test_mediation,pytest@c311f9b: 1 nodes: 1 passed,,,,"PF063 (OLS path) and PF065 (linear indirect effect) are 1.9.0 'Future roadmap only' (Rev4 reference_mappings/Reference_Campaign_Index_rev5.csv); Rev4 C47 'Retain inherited ... no new causal mediation'. Inherited mediation retained (see C47, PARTIAL for missing adverse control).",
…
19: G18,"Full fitted latent/IRT, reliability and EFA variants",PF045C–048/062–067/080–085,NOT_IN_V1_4_SCOPE,tests/test_analyses.py::test_cronbach_alpha,pytest@c311f9b: 1 nodes: 1 passed,,,,"PF045-048 (1.6.0), PF062-067 (1.9.0), PF080-085 (1.12.0) are 'Future roadmap only' (Rev4 reference_mappings/Reference_Campaign_Index_rev5.csv); Rev4 C52 'no EFA/agreement expansion'. Existing Cronbach alpha retained.",
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/BETA1_FINAL_EVIDENCE_RECONCILIATION.md`** L293–296 — sha256 `fe04c9337376c4eb34b7f0c79f0a433c3a212475fa1f9a345d9bca8c7f70e1e3`

~~~~text
293: 
294: **Physical portable steps** (`manual_acceptance_v1.4.0-beta.1.md`). Reported favorable by the reviewer: TS (Teaching
295: Studio A → B), Visualization Studio, portable relocation, recovery, interruption. Deferred to v1.8: display scaling,
296: accessibility, installation / upgrade / rollback / uninstall. **Remaining, unless already part of Q1 / Q2:** ISO 1–4
~~~~
**`/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/audit/BETA1_FINAL_AUDIT_REPORT.md`** L328 — sha256 `8425000f068b222c7cf0bed3bd468b84007b585905910782279fc5b382231ed1`

~~~~text
328: - Physical DPI, accessibility, installer/upgrade/rollback/uninstall (deferred to v1.8 by the owner) and clean machine.
~~~~
### 5.3 Analysis (preparer's interpretation)

- **G15 (mediation):** Rev4 C47 = *“Retain inherited bootstrap/identification; no new causal mediation”*; PF063 (OLS path) and PF065 (linear indirect effect) are 1.9.0 *“Future roadmap only”*. In scope: the inherited linear path/indirect-effect mediation with its bootstrap, to be verified (Beta.2 directive L95: matched draws, a/b/c', sample identity, invalid roles, failed-draw denominators, seed). Out of scope: any new path-model/causal mediation.
- **G18 (reliability/latent):** Rev4 C52 = *“Retain reliability existing; no EFA/agreement expansion”*; PF045C–048 (1.6.0), PF062–067 (1.9.0), PF080–085 (1.12.0) future roadmap only; scope plan L33 excludes reliability/agreement/EFA/CFA/IRT expansion. Existing Cronbach alpha retained.
- **44C–44F and 45A-07:** recorded in the supplied material only as owner decisions restated in the Beta.2 directive §9 (L139–140), the Developer Evidence Request (L5) and the Beta.1 reconciliation (L144, L295, “2026-12-08”). Alpha.6 L54 (*“carry forward”*) is superseded by them. Score as **DEFERRED — OWNER APPROVED**, not PASS; they do not waive material GUI defects, ordinary portable usability, offline behaviour, compatibility, privacy, numerical correctness or recovery (L139). Installer retained privately and unqualified (L140, L165).
- **Version labels:** “v1.8” for 44C–F is the owner's own target (*“supersedes v1.6”*); it is unrelated to the Rev4 roadmap item “1.8 survival/advanced count/diagnostic accuracy” (Continuity L43). Beta.2 L104: *“No future version number is authorized for any deferred feature by this directive”* — so G15/G18/G21 future items must not be given a version number in Beta.2 documents beyond citing Rev4's provisional roadmap.
- **Conflict:** No. **Owner decision needed:** No (attach primary owner record for 44C–F/45A-07 when available).

### 5.4 Summary — item 5
- **Governing text:** G15/G18 rows; C47/C52; Campaign Index PF045/062–065/080; scope plan L33/L65; Continuity L43.
- **Later amendments:** 44C–44F → v1.8 and 45A-07 portable-only (Beta.2 L139–140; Developer_Evidence_Request L5); Alpha.6 L54 superseded for those items.
- **Proposed interpretation:** inherited mediation/reliability retained and verified; expansions not in v1.4; deferrals scored DEFERRED — OWNER APPROVED.
- **Conflict:** No. **Owner decision needed:** No.

## 6. Overall conclusion

| Item | Conflict with binding clause | Owner decision needed |
|---|---|---|
| 1 C-08 / ATA-W02 multinomial bootstrap coefficient summaries | No (typed UNAVAILABLE + disclosure + non-vacuous replay is consistent; removing multinomial bootstrap or keeping silent empty replay would conflict) | No (optional confirmation OD-B2-01 drafted in §1.3) |
| 2 C23/C27 typed records | No, if a read-only versioned typed adapter is supplied; omission would depart from Milestone A §2.2 / A-06 | No (only if typed records are to be omitted) |
| 3 G21 power | No; analytic P01–P12 only, PF054 future 1.7.0 | No |
| 4 G0–G6 / ATA-G0–G6 | No; installer/upgrade/DPI/accessibility elements scored DEFERRED — OWNER APPROVED | No (attach primary 44C–F/45A-07 record) |
| 5 G15/G18, 44C–F, 45A-07 | No | No |

## 7. Source files quoted (SHA-256)

| SHA-256 | File |
|---|---|
| `038e512f3743e2940ee78682f2e784da25a6ab2705f6b56029d1e043139df381` | `/mnt/e/Downloads/Developer_Evidence_Request.md` |
| `85a62f20505e1a982be233d67e29922bb8ca352eb638aa6cf3dcac51b6e4a921` | `/mnt/e/Downloads/StatExplore_Alpha5_Consolidated_Correction_Directive_rev1.md` |
| `faf4e44e57dbc0b9d3701729c25d09824a762cc678c103a06b378bd2c8e39635` | `/mnt/e/Downloads/StatExplore_Alpha6_PreBeta_Correction_Directive_FINAL_rev3.md` |
| `1e7e39e696739ce89d0ede609e1db1be011b0edc953434d79e79f2ea19e7649d` | `/mnt/e/Downloads/StatExplore_Alpha7_PreBeta_Correction_Directive_FINAL_rev2.md` |
| `bde5f03c71b232b5d27ed4de22053f5a08474ca9afea07e5d9b20f4c082fa634` | `/mnt/e/Downloads/StatExplore_W0_Formal_Acceptance_and_W1_Authorization.md` |
| `1c16c2c938edd97cebd041ed6005663c028f61f5720c49191a2301de9a5bb8fa` | `/mnt/e/Downloads/StatExplore_v1.3.6_Development_Instructions.md` |
| `ac1a32610311e889d54600cc36554e3ed5bdfdde6702412c65c8f38c192fba70` | `/mnt/e/sx_b2_integ/docs/RELEASE_NOTES_v1.1.0.md` |
| `12710504223f11f119264d2e073ed37f0a22db767e961760ae15a7b400445341` | `/mnt/e/sx_b2_integ/docs/v1.4.0-alpha.7/WS_V_NOTES.md` |
| `144c668babb6a60716f976683fbae54e939fe5f31dac860d70762539d21dc777` | `/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/WS_VAL_NOTES.md` |
| `fe04c9337376c4eb34b7f0c79f0a433c3a212475fa1f9a345d9bca8c7f70e1e3` | `/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/BETA1_FINAL_EVIDENCE_RECONCILIATION.md` |
| `8425000f068b222c7cf0bed3bd468b84007b585905910782279fc5b382231ed1` | `/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/audit/BETA1_FINAL_AUDIT_REPORT.md` |
| `bf846baec18ea1f6ac6b9ce9fbd6fcfd2c0ecbfe3db25ceb8b3db636e00c8b03` | `/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_acceptance_groups_crosswalk.csv` |
| `d349c21817fcb5040ebdfbc318acdcb4cf6b37ee02512b7a153bb96dcd8ab633` | `/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_capability_crosswalk.csv` |
| `87d0c6a1b838f3903eeb4b2f22a4be0a611294bfea9e252511006cd213ad2ce8` | `/mnt/e/sx_b2_integ/docs/v1.4.0-beta.1/final_evidence/rev4/rev4_inherited_gaps_crosswalk.csv` |
| `4f7310583df3a4f67e904e217a4cf0f39cc3b4083af1b7c3c3134dc66a18f7d0` | `/mnt/e/sx_b2_integ/docs/w1/W1_03_REPORT.md` |
| `34e8c4f2a73f7490bbb06474963a098b4c5284e2cfb3e71c06a7c5541dca63a8` | `/mnt/e/sx_b2_integ/docs/w1/W1_PROVISIONAL_INTAKE.md` |
| `bb77f02dfe6a1136fa955c2b66915e1dd02734f0b231fd74ed85dc984d5ecdf9` | `/mnt/e/sx_b2_work/in/StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md` |
| `48e2dc12529f7e000922754be4229ef023fd264cac878fd3be8d35e390b180af` | `/mnt/e/sx_rev4_handoff/01_MASTER_IMPLEMENTATION_PROMPT.md` |
| `7346e5ab6392de1a86ba3e595d7b662700e26dd19f79f680c018daf7943e974d` | `/mnt/e/sx_rev4_handoff/agent_templates/RELEASE_CONFIDENCE_SCORECARD.md` |
| `711373317baefde099321fde9e32d7f643cfc80f3c33824a68f0050bbfb9fe61` | `/mnt/e/sx_rev4_handoff/agent_templates/RELEASE_GATES.md` |
| `d42ed45bb1b9f1d5ea499b7d42d430fa317ad588f8865b3e8586f12a74c5c88a` | `/mnt/e/sx_rev4_handoff/approved_specifications/Original_Decisions_PDS_and_Gates.md` |
| `2b5dc8a16a96c4fd1fc63710de22aeb3186c69e4ededfffca01d136db5de726b` | `/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_Development_Continuity_rev2.4.md` |
| `6f8f98d165dc2e2fbc4b999f84e76085fbcefa3897620d5f52412d986e7f402e` | `/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_CONSOLIDATED_SCOPE_PLAN.md` |
| `11229fee913e66629271aa74d0a1718a55cc625e176335d0f86837c0a08a243a` | `/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Master_Feature_Specification_rev1.md` |
| `000a6679bf22a6adfb2e2311dd623af607f8ec00c5f49f1b275f2372e17eecc2` | `/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_A_Statistical_Implementation_Draft_rev1.md` |
| `2e07974269208c1293064b57e67563d8293781d1398f2c6a655a1bfbf8a772b1` | `/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_B_Implementation_Draft_rev1.md` |
| `c1d093072d85a6e510fedc7c05a8ce5783260eee18db7f01bc296d450ff4a087` | `/mnt/e/sx_rev4_handoff/approved_specifications/StatExplore_v1.4.0_Milestone_C_Implementation_Draft_rev1.md` |
| `41e2c36be2f7591f2e98d9db96317184f268911cfd8fe1807543b7b2cd4bfe68` | `/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Acceptance_Matrix_rev1.csv` |
| `400416f8afbbc2be152abc6b64f509d8886cd27ea6b63dd9892d326dc0f76b71` | `/mnt/e/sx_rev4_handoff/approved_specifications/Statistical_Capability_Matrix_rev5.csv` |
| `0c7239cc21541bc5b504bb6e366172fe89ac8151fbe1c050c92b0f403c17c46f` | `/mnt/e/sx_rev4_handoff/contracts/Architecture_and_Data_Contracts.md` |
| `335556bea613bd442572d45754cc40245b7cbe84c313b1015580cd23966429d0` | `/mnt/e/sx_rev4_handoff/contracts/Capability_Check_Cards.md` |
| `2845f08fab1aa81552484dc30a1857db8a8741643e12e62fd14dc6d96174cfc7` | `/mnt/e/sx_rev4_handoff/contracts/Discovery_and_Visualization.md` |
| `9cda06ccc46fee532d518d43001bc2a51932d6eae5ccc9451812f53065ced346` | `/mnt/e/sx_rev4_handoff/contracts/Statistical_Contracts.md` |
| `4229e327e7bb99a678968cfc7d4753319df44210d892a13ff0926e76d80c681a` | `/mnt/e/sx_rev4_handoff/history/MASTER_rev2.md` |
| `4a1f96cb9f8efb056df7309e665b780dcf774d3adc60db82fc1b7968200450fa` | `/mnt/e/sx_rev4_handoff/qa_reference/Acceptance_Test_Plan.md` |
| `3650618ee70b95302f455ed49b8fa0380c2b33a4b57576ec32b03604ab06626c` | `/mnt/e/sx_rev4_handoff/reference_mappings/Inherited_Gap_Register_rev5.csv` |
| `cf9ed4bf6f773c7462829fa9f75e17a74fbb9f99094caf92018598ae6bdfd9a1` | `/mnt/e/sx_rev4_handoff/reference_mappings/Reference_Campaign_Index_rev5.csv` |
| `f93c7b2ab2e3050012ce18c760e11da9a7eaa54d493f501b61e505f9c224dfb1` | `/mnt/e/sx_rev4_handoff/reference_mappings/Reference_Gap_Register_rev5.md` |
| `3c0104ea292ba9cf66b0983294953b9bef24238194554e4d013e32386f5341bc` | `/mnt/e/sx_rev4_handoff/testing/Capability_Contract_Register.csv` |
| `d59be1a9a3182aec1e562d8f42b8b44506da5f6858128dc7943c1265c53de2a7` | `/mnt/e/sx_rev4_handoff/testing/Continuous_Qualification.md` |
| `3650618ee70b95302f455ed49b8fa0380c2b33a4b57576ec32b03604ab06626c` | `/mnt/e/sx_rev4_handoff/testing/Inherited_Gap_Register.csv` |
| `a8ec38e91db975c0c0441fd65314bf36f550ec97f8f288a489fa960aeae3a0a6` | `/mnt/e/sx_rev4_handoff/testing/QA_Policy_rev4.md` |
| `8c3b6205acbf28d66290a0b74d1729384a4d38fb303c30b9975cf66d3e2c2daf` | `/mnt/e/sx_rev4_handoff/testing/Testing_and_Evidence.md` |
| `474c8ae2d1128a4e9ce58dbcf29453d069c4516ce94379fd761658888996486b` | `/mnt/e/sx_rev4_handoff/work_packages/W0_Adapter.md` |
| `9f0bb781f9a97699517648f0d83bac297f5579932c65e547ec75cf0b81d933dd` | `/mnt/e/sx_rev4_handoff/work_packages/W1_A+B.md` |
| `f8b261d0ce3858661446404581a0539f108c1f7f52c3e5b1f61072c2f5a04fa5` | `/mnt/e/sx_rev4_handoff/work_packages/W2_C+D.md` |
| `faa061d905e97572563e1be5f3cb167292e1c769faf7eda7646209490d83cdfb` | `/mnt/e/sx_rev4_handoff/work_packages/W3_Qualification.md` |
| `1c2bba6c101a89033268c412207b8af6bea6a2fa39d96ac6c14e0fcba70529f5` | `/mnt/e/sx_rev4_handoff/work_packages/W4_Release.md` |
