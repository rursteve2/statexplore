# StatExplore 1.5.0: release notes (stable, portable-only, Windows x64)

> Links are relative to `docs/v1.5.0/`. Every value is filled from the actual evidence of the qualified build `241076d`
> (Evidence ZIP); deferred items are stated as deferrals, never as passes.

**Qualification status.** These notes describe one consolidated feature release built from the owner's *v1.5.0
consolidated development handoff* (revision 1.0, 2026-12-11) and the owner's decisions of 2026-12-11 and 2026-12-12
(§6). The final qualification of the exact frozen candidate (Q1, Q2, matched performance, real display, offline,
fresh-context AI review) is recorded in §7 and in `Final_Acceptance_Record_v1.5.0.md`; while a stage has not run it is
shown as PENDING and never as PASS. Publication follows the owner's conditional, delegated authorization (handoff
decision OD18 / OD26): the exact qualified portable is published unchanged (no rebuild, no repack, no metadata change)
and its public SHA-256 is verified against §1.1. This is developer-side qualification by a developer / operator agent
and a separate fresh-context AI review agent; it is not independent human certification.

- **Baseline:** published v1.4.0 stable (build `fa919a9`, portable `1d997e3e…`), hashes verified before development.
- **Version metadata set before freeze.** The executable reports **`1.5.0`** (window title `StatExplore 1.5.0`) and
  `_build.json` has `"candidate": null`.
- **New runtime dependency:** R package mice 3.20.0 (GPL ≥ 2) only. `r/packages.lock.json` and the R worker are
  unchanged (accepted ATA pins).

## 1. Candidate identity

| Item | Value |
|---|---|
| Build commit | `241076d25c36bd223b39f2f4e69f76267b7ecfb0` (tag `v1.5.0`) |
| `_build.json` | `"version": "1.5.0"`, `"candidate": null`, `"clean": true`, `"src_digest"` `ac6b466d08d6543df29f604a00820e9133c504a1d710f1098d56045b190f5711` (367 files) |
| `StatExplore.exe` SHA-256 | `d3bce7c56e43140ca3731b7a15e64ff13d9242583e8c1601b97535fd17c0a50b` |
| Runtime | R 4.6.2 (bundled; runtime inventory pin `CANDIDATE_INVENTORY_1.5.0`, 8866 files, 158 packages, `51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66`), Python 3.11.1 (frozen) |
| Acceptance kit contract | `SX-ACC-1.5.0-1`: 396 mandatory checks and 12 measurements = `SX-ACC-1.4.0-1` unchanged (345) + C15 7 + P15 5 + R15 4 + T15 4 + M15 11 + G15 11 + N1 9 |
| ATA adapter / contract | adapter 0.10.0, `ATA-CONTRACT-1.9.0` (= 1.8.0 byte-identical + ATA-216 … ATA-219) |
| Permanent Fixtures | v0.17.0 (v0.16.0 carried byte-identical + PF086 … PF104, append-only) |
| Qualification runner | `1.0.0-F150.2`, derived from the v1.4.0 bound runner `0.9.2-F140.3`. F150.1 added the owner's performance deferral (OWN-150-09). F150.2 added the offline deferral (OWN-150-12) and accepts the cmd.exe line ending of the ATA settings file. |
| Provenance | `tools/sx_provenance.py`: OVERALL PASS (source archive commit and src_digest equal the build) |

### 1.1 Assets

> Verify every file against `SHA256SUMS.txt` itself; this table is a copy for reading.

| Asset | SHA-256 |
|---|---|
| `StatExplore-1.5.0-portable.zip` (the qualified artifact; the only program download) | `3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458` |
| `statexplore-1.5.0-source.zip` (source of the build commit) | `6c8387bf9cdd3baa4e0f5f58d9c3546f52d9a26bf124d9a2eb32136fc03d5c6e` |
| `StatExplore-1.5.0-Acceptance-Kit.zip` (`SX-ACC-1.5.0-1`) | `786fbb7f80ee0796c1c6ed3444916ffc580856a2014bcbd78fa9400baa6050fb` |
| `StatExplore-1.5.0-ATA-Pilot-Kit.zip` (adapter 0.10.0) | `03f85b94e5e650502b594ff9627d424f23c33f5332ce9b3143b48f602251343f` |
| Permanent Fixtures v0.17.0, public archive (`StatExplore_Permanent_Fixtures_v0.17.0` sanitized public derivative, decision OWN-150-08; file name `StatExplore_Permanent_Fixtures_v0.17.0.public-1.zip`) | `6889fd9714066d6acdd410b10568f94ed8305f70dfe5e259615d0343f2f5108f` |
| Final qualification runner `1.0.0-F150.2` (file name `StatExplore-1.5.0-Qualification-Runner.zip`) | `2fc19b5944a99129a860e85778f4d9dced168eae199b656993d283345f78885e` |
| `StatExplore-1.5.0-Evidence.zip` (consolidated qualification evidence, sanitized) | in `SHA256SUMS.txt` of the release (the archive contains these notes, so its hash cannot appear in them) |
| `SHA256SUMS.txt` | the file itself |

No installer is published (portable-only; installer, upgrade and clean-machine qualification stay deferred to v1.8,
decision INH-150-01).

## 2. What is new

### 2.1 Missing data and multiple imputation (new section "Missing Data & Imputation")

- **Overview and patterns** (M01, M02): every cell is classified (observed, blank, invalid, declared missing code,
  structural "not applicable"); counts use both denominators (all rows / eligible rows); pattern table,
  co-missingness, missingness map (display sample above 2,000 rows, labelled) and observed-vs-missing comparisons
  (Welch / Wald with Holm adjustment). The page never claims a missingness mechanism: MAR and MNAR cannot be told apart
  from the observed data.
- **Little's MCAR test** (M03) for continuous variables (ML EM convention), with typed refusals (for example
  `mi.mcar.categorical_variable`, `mi.mcar.singular_covariance`); a non-significant result does not prove MCAR.
- **Imputation plan** (M04, M05; OD11, OD12): a recommendation with a rationale for every choice (predictive mean
  matching for continuous, logistic for binary, multinomial for nominal and proportional-odds for ordinal variables;
  `norm` as a verified alternative), passive variables from a closed expression grammar, structural cells, bounds
  (PMM only), predictor matrix and visit order. You adjust it and must confirm it before anything runs. The number of
  imputations is adaptive (m = max(20, % incomplete rows), rounded half up) with a Monte Carlo error rule; a resource
  budget never lowers m silently (`mi.plan.budget_exceeded` with an explicit smaller-plan alternative); m = 1 is refused
  (`mi.plan.m_one`).
- **Run and diagnostics** (M07): one chain per imputation on independent L'Ecuyer-CMRG streams (decision INT-150-09),
  progress and cancel; a cancelled, crashed or failed run is an explicitly incomplete set that cannot be pooled; trace,
  distribution, donor and event diagnostics.
- **Imputation sets** (M06; OD13, OD23): stored separately from the original data (which never change), compressed,
  checksummed, with size limits, a trust root and deletion tombstones; results that depend on a deleted set stay
  viewable with "Replay unavailable `[mi.store.deleted]`". Row-level export only with explicit consent. Manifests carry
  a neutral data-folder placeholder, never a local path (OWN-150-03).
- **Pooled analyses** (M08–M10, M13; OD08, OD17, OD24): Rubin's rules with Barnard–Rubin degrees of freedom (as mice
  3.20.0), FMI and λ reported separately, exact log p when p underflows, vector pooling with D1 / D2 joint tests,
  contrasts and predictions. The pooled result is the default view; per-imputation estimates and the between-imputation
  variability are shown with it. Supported routes and configurations are listed in `mi_route_matrix_v1.5.0.csv`:
  t-tests (one-sample, independent, Welch, paired), linear regression / ANCOVA with contrasts, logistic, Poisson with
  or without exposure, NB2 / quasi-Poisson / Gamma, robust (HC0–HC5) regression, ordinal and multinomial regression,
  one-way / factorial ANOVA (Type III), Pearson correlation, one proportion (logit Wald, labelled; INT-150-02),
  chi-square association (D2), equivalence / non-inferiority, and predictions at explicit grids.
- **Sensitivity** (M11; OD14): complete-case comparison (labelled as a different sample with both n), an alternative
  plan, and delta-adjusted MNAR scenarios for continuous (outcome units) and binary (log-odds) variables with a scenario
  set locked before any result, a tipping table and a sign-reversal flag.
- **Code & Audit:** the confirmed plan, the exact R reproduction code of the set and of the pooled analysis, and the
  educational code.

### 2.2 Teaching Studio 2.0 (new section; the earlier Teaching Studio stays)

A versioned library (126 lessons, 469 production routes covered, 0 uncovered) with four levels (beginner,
intermediate, advanced, mathematical) that share the same statistical facts; 73 worked examples on 12 synthetic
nursing, clinical and general datasets (opened as a sandbox project, your project is never changed); seeded
simulations SIM01–SIM11 with cancel, reset and replay; 220 optional exercises; reporting examples in APA 7, clinical
and general style written from the result's own numbers; glossary and formula operators. **Learn about this…** on
every result opens the lesson bound to that exact result (T01–T09; OD01, OD04–OD07, OD10, OD19, OD20, OD22, OD25).

### 2.3 Educational R code (View Code ▸ "Your analysis in R")

The code window opens on a short runnable R workflow for the analysis (setup, fit, results, diagnostics, plots) with
brief explanations, the recorded data preparation (exact names, level order, missing-data policy, `stopifnot` on the
row count) and the packages it needs; a general template and the unchanged full reproducibility code (five views) are
the other tabs. Copy / save only: StatExplore never runs this code and has no run button for it (R01–R06; OD02, OD03,
OD15, OD16, OD21). Every script states its status: `EXACT_EQUIVALENT` (agreement with the app's result verified in a
fresh `Rscript` for 73 route cases and 11 study-design configurations), `EQUIVALENT_ESTIMAND_DIFFERENT_METHOD` (with
the differences listed; for example the short MI code, whose draws differ from the app's while its pooling of the
app's own imputations reproduces the pooled result, INT-150-08), `ILLUSTRATIVE_TEMPLATE` or `NOT_AVAILABLE` (with the
reason and a pointer to the exact code). Exporting the data file next to the code needs your consent.

### 2.4 Adaptive numerical display precision (A11)

One central formatter: at least 4 significant digits and 3 decimals by default (the accepted ATA display contract,
INT-150-05), expanded up to 8 significant digits to keep adjacent values and interval ends apart and on the correct
side of bounds; p never shown as 0 (`< 1e-300` with the log10 p when known); NaN `n/e`, infinities `∞`. Settings ▸
Display precision; View ▸ Exact values (Ctrl+Shift+X) and "Copy exact values". Stored results, digests, typed records
and exports are unchanged; Word / PDF / report exports follow the display policy only when you opt in (INT-150-06,
INT-150-10).

### 2.5 Corrections carried from 1.4.0

| ID | Change | Evidence |
|---|---|---|
| F140-OD-01 | Typed coefficient wording comes from the fit's verified design columns: spline / polynomial basis, transformed, interaction, conditional main effect, reference level and intercept rows are described as what they are; stored v1.4 records get a read-time notice, never a rewrite; numbers unchanged. | `tests/test_v150_carry_a07.py` (8; 8 red on v1.4.0); kit C15.a07.* |
| F140-AUD-T01 | A refused control shows "Unavailable: reason [UI-…]" next to it (keyboard reachable, accessible, cleared on a switch); ids declared once in the registry. | `tests/test_v150_carry_a08.py` (11 red on v1.4.0), `tests/test_v150_fix_a08.py` (the last two tooltip-only sites, V150-A08-01); kit C15.a08.* |
| F140-QUAL-01 | Every requested Studio drawing now ends visibly (drawn, refused / failed with a reason, or "not made" after a project / data change); the kit's A7 timeout records the redraw log. Root cause of the single v1.4.0 occurrence not established: P4 monitoring item (OWN-150-05). | `tests/test_v150_carry_a09.py` (4 red on v1.4.0) |
| F140-QUAL-04 | The acceptance kit operates native Windows file dialogs from a separate UI Automation process (no in-process native-dialog crash); new real-display-only case N1; a full run with an in-process widget dialog fails. | `tests/test_v150_carry_a10.py`; real-display B2 / B3 re-run @@PENDING:real_display_b2_b3 |

Inherited display defects found and fixed in 1.5.0 (red on v1.4.0): V150-PREC-01 … V150-PREC-06 (p 0.000, small
estimate 0.000, infinite interval end blank, data grid 0.000000, R² 0.99996 shown 1.000, interval end equal to the
estimate), V150-MIGUI-01 (missing percentage 0.0%, and 99.95 % shown as 100.0%), V150-A08-01 (two tooltip-only
refusals) and V150-TEST-01 (an R warm-up completion delivered to a closed window; `gui/state.py`). New-code defects found before release are listed in
`defect_register_v1.5.0.csv` (V150-MI-01, V150-MI-02, V150-MIGUI-03, V150-KIT-01, V150-TEACH-01).

## 3. Compatibility

- **Projects.** A project without imputation sets is written in format 2 exactly as by 1.4.0. A project that holds
  imputation sets is written as **format 3**; 1.4.0 refuses to open it ("newer version") instead of dropping the sets
  on its next save (INT-150-07). Projects of 1.3.x / 1.4.x open unchanged; migration happens on a copy with a backup.
- **Typed records and history.** Typed result schema 0.11 is unchanged; 1.4 reads 1.5 records and vice versa. Pooled
  MI results use the new schema `sx-mi-pooled-result/1.0`. Historical records are never rewritten; corrections are
  read-time notices.
- **Exports.** Exports keep the v1.4 text format unless you opt in to the display policy; exact exports (CSV, XLSX,
  typed JSON, Copy tables) are full precision as before.
- **Acceptance kit / ATA.** Every inherited kit check, threshold and fixture of `SX-ACC-1.4.0-1` is unchanged; ATA
  contract 1.8.0 is carried byte-identical in 1.9.0; v1.4 evidence archives replay with `--legacy`.

## 4. Known limitations and refusals

Refused combinations show a stable capability id and a visible reason; none of them is a silent fallback.

| Area | Refused or limited | Id / reason |
|---|---|---|
| MI routes | Linear mixed / longitudinal / MMRM, GLMM / CLMM / GEE, survey analyses and design-aware multilevel / survey imputation (MI-R12, MI-R13, MI-R14, MI-R20) | `mi.route.r12.refused`, `mi.route.r13.refused`, `mi.route.r14.refused`, `mi.route.r20.refused`: no verified design-aware imputation; no new R packages (owner decision OWN-150-04). Single-level plans on clustered data carry `mi.plan.single_level_fcs` |
| MI routes | Mediation / nonlinear effect sizes (MI-R15), reliability / EDA (MI-R16) | `mi.route.r15.refused`, `mi.route.r16.refused` |
| AMD + MI | Model discovery on imputed data (MI-R18), holdout / CV / bootstrap validation with imputation (MI-R19) | `mi.route.r18.refused` (no verified pooled selection method); `mi.route.r19.refused` (mice 3.20.0 `ignore=` leaks held-out information for polr / polyreg); OD09 |
| MI routes | Every other analysis key | `mi.route.r22.refused` |
| Partial routes | ANOVA: Type III one-way / factorial only (RM / mixed / Welch ANOVA, Tukey, SS I / II refused); correlation: Pearson only; proportions / tables: prop_one (logit Wald, labelled), Pearson chi-square (D2); predictions: explicit data-independent grids only (AME / standardized margins, prediction intervals refused) | route capability ids (`mi_route_matrix_v1.5.0.csv`) |
| Pooled metrics | No pooled AIC / BIC / R² / standardized beta / profile CI / averaged omnibus F; no LRT / D2 / D3 for quasi or Gamma; D3 not implemented (INT-150-04) | `mi.metric.*` |
| MNAR | Ordinal / nominal targets, multilevel data, bounded targets | `mi.mnar.unsupported_type`, `mi.mnar.multilevel`, `mi.mnar.constraint` |
| Educational R code | `NOT_AVAILABLE` routes (list INT-150-11, approved by the owner, OWN-150-11): multinomial mixed model (PQL), nlme with an uncorrelated slope or a nested cluster, locally numbered mixed-model ids, forced-exact pairwise Wilcoxon, ordinal one-sample sign / signed-rank, categorical-coded survey weights / FPC, EDA plots, Screening / AMD validation / comparisons, MI Welch t, interactions / polynomial terms under MI | reason shown; the full reproducibility code stays available |
| MI GUI | Custom contrasts / joint tests for pooled analyses are not editable in the window (V150-MIGUI-02); the Analysis Builder's results cannot be sent to the MI workspace | API exists; analysis is specified in the Pooled Analyses tab |
| MI method (pmm) | With the default continuous method, predictive mean matching, regression slopes can be attenuated when the missing values sit in one tail of a predictor. In the 500-replicate PF102 study (n = 200), slope coverage was 0.900 and 0.926 against a 0.95 target, with bias of about −0.03. The same replicates imputed with `norm` met every band. Interactions are also attenuated under pmm: even with the passive product term xz in the plan, the PF102 interaction cell (n = 300) had coverage 0.856 and bias −0.057 (about −11 %), against 0.392 and −0.179 without it. For such data, consider choosing `norm` in the plan and include interaction terms in the imputation model. | V150-PF17-01 (P4), owner decision OWN-150-10; `docs/v1.5.0/pf17/PF17_RESULTS.md` |
| Typed wording | `lm_hierarchical` records no design structure: its coefficients read "not verified" | F140-OD-01 note |
| p-value display (P4) | Next to a user-chosen alpha (equivalence / non-inferiority, alpha from 0.001 to 0.25), a p value within rounding of alpha can display as alpha itself; for example, p = 0.0249996 shows "0.0250". The decision always uses the unrounded value, and the exact value is available on request. | G5 review F5 |
| MI reports (P4) | Pooled MI reports do not restate m, the imputation method or the Rubin pooling rule; these are recorded in the imputation set and its plan | G5 review F9 |
| Display | Pages that compose their own HTML (Research Design, Screening grid, Discovery detail, Studio) update on their next display, not live | A11 |
| Residual items | F140-QUAL-01 (P4 monitoring, OWN-150-05); F140-AUD-P4-3, F140-AUD-P4-4, F140-AUD-P4-6, BETA3-RB-05, M-01 (P4, carried, owner-accepted for 1.4.0); open: V150-TEACH-OBS-01, V150-MIGUI-02 | `defect_register_v1.5.0.csv` |
| Deferred to v1.8 | Installed operation, installer / upgrade / rollback / uninstall, physical display scaling, accessibility, clean-machine / VM qualification | INH-150-01: deferred, never PASS |

## 5. Owner decisions and recorded defaults

The complete, append-only register is `decision_register_v1.5.0.csv` (handoff decisions OD01–OD26, owner decisions,
integrator defaults, review lists). Decisions of this cycle:

| ID | Date | Decision |
|---|---|---|
| OWN-150-01 | 2026-12-11 | Offline check = temporary Windows Firewall outbound block per program (portable exe + bundled R) |
| OWN-150-02 | 2026-12-11 | Matched performance runs in an idle window the owner provides |
| OWN-150-03 | 2026-12-12 | MI test run permitted; privacy fix merged (set manifests carry a placeholder, not the local work folder) |
| OWN-150-04 | 2026-12-12 | MI-R12 / R13 / R14 / R20 refused with a reason; no new R packages |
| OWN-150-05 | 2026-12-12 | F140-QUAL-01 reclassified to a P4 monitoring item |
| OWN-150-06 | 2026-12-12 | Real-display runs allowed when prompted |
| OWN-150-07 | 2026-12-12 | The offline firewall block also covers the bundled `Rterm.exe` and `R.exe` |
| OWN-150-08 | 2026-12-12 | The carried PF055_085 files are published as a sanitized public derivative, verified against the private originals. The files contain the owner's account name in repository URLs, not an e-mail address; the owner confirmed the sanitized copy after that finding. |
| OWN-150-09 | 2026-12-12 | Performance qualification deferred: no matched run against v1.4.0 and no new-workload calibration or timing. Recorded as DEFERRED_OWNER_APPROVED, not PASS. |
| OWN-150-10 | 2026-12-12 | PF102 (V15-PF17): the pmm cells outside the predeclared bands are documented as known limitation V150-PF17-01. No application change. |
| OWN-150-11 | 2026-12-12 | The list of educational R code routes that show NOT_AVAILABLE (INT-150-11) is approved as-is |
| OWN-150-12 | 2026-12-13 | The elevated offline (firewall-block) check is deferred to the next version and recorded as DEFERRED_OWNER_APPROVED, not PASS. Q1 and Q2 carry network-monitor evidence only (the network was monitored, not disconnected). Publication proceeds without further owner approval once all remaining checks pass. |

Integrator defaults recorded for owner ratification (status PROPOSED_PENDING_OWNER_RATIFICATION): INT-150-01 Welch
df_com = minimum; INT-150-02 prop_one logit Wald, labelled; INT-150-03 glm default convergence, disclosed; INT-150-04
D3 not implemented; INT-150-05 numfmt 3-decimal floor kept (ATA display contract); INT-150-06 exports in v1.4 format
unless opted in; INT-150-07 project format 3 only with imputation sets; INT-150-08 short MI educational code labelled
`EQUIVALENT_ESTIMAND_DIFFERENT_METHOD` (not exact for draws); INT-150-09 one chain per imputation on L'Ecuyer streams;
INT-150-10 Word / PDF exports follow the display policy only when opted in. Also recorded: INT-150-11 (educational
code NOT_AVAILABLE list, open for owner review), INT-150-12 (historical test binding of the v1.4.0 records),
INT-150-13 (README-dependent v1.4.0 record tests successor-aware), INT-150-14 (PF102 calibration design = the pinned
design.json; pending ratification), INT-150-15 (performance design of the new MI / education workloads; pending
ratification). Decisions in force from earlier releases: INH-150-01
(v1.8 deferrals), INH-150-02 (v1.4 waivers do not carry over).

## 6. Test summary

| Item | Result |
|---|---|
| Source suite of record (pinned roster, build tree) | 6159 tests, 0 failed, 247 declared runtime skips (ATA candidate environment set), on the build tree; the same suites also passed inside Q1 (suite_g1..8, v150_*) |
| Frozen acceptance kit `SX-ACC-1.5.0-1` on the real display (396 checks, 0 in-process widget dialogs) | 396 / 396 PASS on the frozen build inside Q1 (real display, 16 native dialogs, 0 in-process widget dialogs, 12 measurements). Two earlier real-display runs stalled on dialog automation, which was fixed as V150-KIT-RD-01 / -02 |
| N1 native dialogs (9 checks, real display) | 9 / 9 PASS (Q1 native_dialogs) |
| Configured ATA run (adapter 0.10.0) and frozen pilot | Configured run: ACCOUNTED (qualification mode), 421 / 421, 15 subtests, RECONCILED. Frozen pilot: 41 CONTRACT_PASS + 2 REFUSAL_PASS, 32 GUI_PASS, anchors 55 / 55. An earlier configured run was REJECTED on 5 stale adapter tests (V150-ATA-CFG-01) |
| Q1 (broad) | GO (fresh-context reviewer). `SX_F150_Q1_20261213_181743_7a06b326.zip`: 35 stages, 27 PASS_WITHIN_SCOPE and 8 REVIEW_REQUIRED, all dispositioned. The REVIEW_REQUIRED stages are the Q2-POWER-ENV environment identity (all 10 power designs reproduce), declared skips, and R warnings in PF091 / PF092 (outputs reproduce). A predecessor Q1 on fead1af failed two v1.5 test suites because of a test-harness library path (V150-Q1-01, fixed); it is kept in the evidence |
| Q2 (complementary) | GO (fresh-context reviewer). `SX_F150_Q2_20261213_192959_2906b10d.zip`: 26 stages, 20 PASS_WITHIN_SCOPE, 6 REVIEW_REQUIRED, all dispositioned: path_long (the app correctly refuses an over-long export path), Q2-POWER-ENV, declared skips, and R warnings in PF091 / PF092. The Q1 archive was pinned and unchanged; no stage was retried |
| Matched performance v1.4.0 vs v1.5.0 | DEFERRED_OWNER_APPROVED (OWN-150-09). There was no matched run and no new-workload calibration or timing, so this is not a pass. The acceptance kit's own measurements (cases 60, 61, A3, B1) are the only timing evidence. |
| Offline (firewall block) | DEFERRED_OWNER_APPROVED (OWN-150-12). The firewall-block round was not run; Q1 and Q2 network-monitor evidence only (the network was monitored, not disconnected). Not a pass. |
| Permanent Fixtures v0.17.0 runner | PF086–PF104: 12 PASS, 2 REVIEW (R warnings only, outputs reproduce), 6 NOT_RUN as declared; public derivative verified against the private archive |
| V15-PF17 (PF102) 500-replicate calibration run | 2000 results, 0 failed. All 4 predeclared-criteria MI cells (DGP 1-2) were evaluated: both means met the bands, and both pmm slope cells did not (a known pmm limitation; a `norm` diagnostic rerun meets every band). For DGP 3 the design states expectations only, not bands, and both were met: the misspecified model visibly attenuates the interaction, and the passive term reduces that attenuation, though residual attenuation remains (coverage 0.856). Passed with an owner-approved deviation (OWN-150-10). |
| Fresh-context AI review (G5) | GO for this build. The review was carried out by a fresh-context AI reviewer, developer-side and not independent. Part A found no statistical defect: it recomputed PF06 / PF07 / PF08 / PF102 independently. Its findings were either closed or recorded as P4 (V150-REV-05 / -06 / -09); Q1 and the final review were GO. The reports are in the evidence ZIP (`review/`) |

Developer-side workstream runs before the freeze (not candidate-bound, not qualification): mi 100 passed; pool 288
passed; teach 94 (simulations) + 174 (examples) + GUI 30 passed; rcode 213 passed; prec 172 passed; carry A07 8, A08
12, A09 4, A10 3 passed + 1 declared skip (opt-in real-display test); migui 24 passed; kit 21 + PF v0.17.0 10 passed.
Each fix of an inherited defect has a red run on the exact v1.4.0 source (§2.5). Registers: `Test_Register_v1.5.0.csv`
maps every requirement and defect to its exact test node ids and, once imported, their outcomes.

## 7. Verification

1. Download the assets of the release `v1.5.0` and `SHA256SUMS.txt`; check them: `sha256sum -c SHA256SUMS.txt`
   (or PowerShell `Get-FileHash -Algorithm SHA256 <file>` and compare). The portable must equal
   `3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458`.
2. The tag `v1.5.0` resolves to the build commit `241076d25c36bd223b39f2f4e69f76267b7ecfb0` (tag `v1.5.0`); `statexplore-1.5.0-source.zip` is the source
   of that commit: `python tools/sx_provenance.py` compares its digest with `_build.json` `src_digest`.
3. Unzip the portable, start `StatExplore\StatExplore.exe`: the window title is `StatExplore 1.5.0`, the status bar
   reads `R ready: R version 4.6.2`, `_internal\statexplore\_build.json` has `"candidate": null`.
4. Optional: run the acceptance kit on the real display (`Run_Acceptance.cmd "<path>\StatExplore.exe" -RealDisplay`),
   expected 396 / 396 PASS and "0 Qt widget dialog interaction(s)"; see `manual_acceptance_v1.5.0.md`.
5. Public verification by the integrator after publication: downloaded portable SHA-256 `3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458` (equal to the qualified portable),
   release Latest and not a pre-release (Latest, not a draft, not a pre-release; published 2026-12-14 00:47 UTC; tag `v1.5.0` -> `241076d`).

## 8. Records and reproducibility

| Record | Where |
|---|---|
| Registers | [requirements_traceability_v1.5.0.csv](requirements_traceability_v1.5.0.csv), [method_coverage_v1.5.0.csv](method_coverage_v1.5.0.csv), [mi_route_matrix_v1.5.0.csv](mi_route_matrix_v1.5.0.csv), [defect_register_v1.5.0.csv](defect_register_v1.5.0.csv), [decision_register_v1.5.0.csv](decision_register_v1.5.0.csv), [Gate_Register_v1.5.0.csv](Gate_Register_v1.5.0.csv), [Test_Register_v1.5.0.csv](Test_Register_v1.5.0.csv), [Run_Register_v1.5.0.csv](Run_Register_v1.5.0.csv), [capability_register_v1.5.0.csv](capability_register_v1.5.0.csv) (every capability and refusal id, from the live code), `rev4/` (Rev4 / NC / ATA-W crosswalks carried with v1.5 status) |
| Generator | [make_registers.py](make_registers.py): `python docs/v1.5.0/make_registers.py` with the application's Python (add `--junit <files> --label <name>` to import the suite of record); integrity test `tests/test_v150_docs.py` |
| Final acceptance | [Final_Acceptance_Record_v1.5.0.md](Final_Acceptance_Record_v1.5.0.md), [Final_Release_Acceptance_Checklist_v1.5.0.md](Final_Release_Acceptance_Checklist_v1.5.0.md) (delegated authorization; no owner signature) |
| Manual / real-display plan | [manual_acceptance_v1.5.0.md](manual_acceptance_v1.5.0.md) |
| Workstream notes | [WS_MI_NOTES.md](WS_MI_NOTES.md), [WS_POOL_NOTES.md](WS_POOL_NOTES.md), [WS_MIGUI_NOTES.md](WS_MIGUI_NOTES.md), [WS_TEACH_NOTES.md](WS_TEACH_NOTES.md), [WS_RCODE_NOTES.md](WS_RCODE_NOTES.md), [WS_PREC_NOTES.md](WS_PREC_NOTES.md), [PRECISION_POLICY.md](PRECISION_POLICY.md), [WS_CARRY_NOTES.md](WS_CARRY_NOTES.md), [WS_KIT_NOTES.md](WS_KIT_NOTES.md), [KIT_ATA_NOTES.md](KIT_ATA_NOTES.md), [KIT_PF017_NOTES.md](KIT_PF017_NOTES.md), [KIT_FQ150_NOTES.md](KIT_FQ150_NOTES.md), [HISTORICAL_TEST_BINDING.md](HISTORICAL_TEST_BINDING.md) |
| Evidence | release asset `StatExplore-1.5.0-Evidence.zip` (Q1, Q2, performance, kit, ATA, real display, offline, review) |

Report problems through GitHub Issues with the window title, the `_build.json` version and the steps; never attach
personal or patient data.
