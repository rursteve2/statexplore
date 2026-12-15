# Workstream I (mi) — multiple-imputation expansion, v1.6.0

Branch `v16/mi` (from dev/v160 9122d33). Registration: `src/statexplore/extensions/ws_mi.py` (REFUSALS for every i0x id,
UI_REFUSALS `UI-MI-CON-NO-BASE`, `UI-MI-CON-EMPTY`, `UI-MI-PMM-NO-PLAN`, TEACHING_ROUTES). Plan flags
`mi.plan.pmm_tail_risk` / `mi.plan.pmm_interaction_risk` are MI capabilities (`mi/capabilities.py`, kind warning).
The v1.5.1 MI engine, plans, masks, streams, set schemas 1/2, Reiter-domain refusal (OWN-151-03) and every v1.5.1
route are unchanged: inherited suites run after the last engine / plan / routes change (section 10) pass.

Calibration designs and bands: `tests/fixtures/v160/PF123_mi_calibration/PREDECLARED.md`, committed (6c330ce) before any
replicate; addendum 1 (C4 invalid-fit rule) committed before any C4 result. Results: section 9.

## I07 (CORE) — custom pooled contrasts, joint tests, margin decisions, sensitivity — DONE
- Contract: `mi/contrasts.py` docstring. Weights keyed by stable R coefficient ids (display `var=Level` accepted); per
  coefficient identity table (model term, factor, reference level, treatment / sum-to-zero coding); optional `basis`
  (refused `i07.contrast.basis` when the run's coefficients differ). Contrast = Rubin on L'Q_i / L'U_iL (T_L = L'TL),
  Barnard-Rubin df with the route's complete-data df; sidedness two.sided / greater / less with matching one-sided
  bound; confidence level = the analysis level (other level refused `i07.contrast.invalid_adjustment`); Holm (default)
  / Bonferroni / none over the contrast family on the log scale; margin decisions (noninferiority / TOST) per contrast,
  not multiplicity-adjusted (labelled); joint tests D1 (Reiter / Li df, Reiter domain kept) or D2 (refused for quasi /
  Gamma `i07.joint.d2_quasi`), rank check `i07.joint.rank_deficient`. Other refusals: `i07.contrast.invalid_spec`,
  `i07.contrast.unknown_term`, `i07.contrast.route`, `i07.joint.invalid`.
- Records: a spec with custom content writes schema `sx-mi-pooled-result/1.1` (new layout; v1.5.1 reader refuses it
  "preserved, not interpreted"); specs without it serialise byte-identically to v1.5.1 (schema 1.0, no `custom` key).
  Display tables: coefficient identities, custom contrasts, margin decisions, custom joint tests.
- GUI: Pooled Analyses tab, `gui/pages/mi_contrast_editor.py` (bound to the shown result: basis, coding statement,
  level; weights table, null, alternative, margins, joint rows incl. defined contrasts, adjustment, visible refusals);
  "Run pooled analysis with these contrasts" reruns the LOCKED stored spec on the same set (also for I04 records).
  Sensitivity: `_base` keeps the custom block; complete-case comparator computes the same contrasts on complete cases;
  alternative-plan comparison and delta tipping accept `contrast:<id>` (Sensitivity term list).
- Education: concise code section "Custom contrasts and joint tests" (pool_contrast / pool_D1 / pool_D2 / p.adjust /
  margin lines) on the app's own imputations.
- Tests: `tests/test_v160_mi_contrasts.py` (34; PF124 oracle, CF tier; 11 pre-fit refusal controls, rank / unknown /
  basis / route refusals, algebra controls), `tests/test_v160_mi_contrasts_gui.py` (2; real GUI flow, locked rerun,
  stored tables, fresh native Rscript reproduction of contrasts / Holm / D1 on the app's long export rel 1e-8,
  complete-case comparator with contrasts, delta term list, project-switch clearing, accessibility).

## I01 (CORE) — PMM guidance — DONE (guidance); calibration C1 see section 9
- `mi/pmm_guidance.py`: tail metric (OLS linear predictor of missing vs observed rows; flag beyond >= 0.05 or outer
  tails >= 0.30, >= 5 evaluable rows), interaction / nonlinear risk (declared analysis terms `x*z; x^2` and nonlinear
  passive terms; states whether a compatible passive term is in the plan), guidance stored as plan rationale entries
  `pmm_guidance:<target>` (plan identity unchanged) and reported in pooled-result messages; `norm_alternative` (new
  plan, overrides recorded, must be confirmed and run separately; bounds refused); `compare_sets` side by side.
  Defaults unchanged (OWN-150-10); no silent substitution; "no universal guarantee" text.
- GUI: Plan tab "Analysis terms" field, guidance table + warnings with ids, "Make the norm alternative plan" button;
  Sets tab "Compare imputed values".
- Tests: `tests/test_v160_mi_pmm.py` (6; numpy-recomputed metric, flags tail vs MCAR, norm set bit-identical to a
  hand-written native mice script, observed cells, pmm never outside observed range), `tests/test_v160_mi_gui.py`
  (I01 tests).

## I03 — two-level imputation — DONE (VERIFY; calibration C2)
- `mi/multilevel.py`, `plan.METHODS` + 2l.norm, 2l.lmer, 2l.bin, 2lonly.norm, 2lonly.pmm; `TargetSpec.cluster/random`
  (omitted from to_dict when unset -> v1.5.1 plan ids unchanged); engine: integer cluster codes, predictorMatrix -2 / 2,
  codes verified after each chain, level-2 constant-within-cluster check. Refusals `i03.multilevel_categorical`
  (OWN-160-11), `i03.crossed`, `i03.three_level`, `i03.level2_inconsistent`, `i03.cluster_invalid`, `i03.method_level`,
  `i03.irregular_time_wide` (`check_wide_schedule`; wide plans themselves are ordinary single-level plans).
  `i03.flatten_grouped`: raised at pooling time when a mixed model is pooled on a set whose analysis variables were
  imputed single-level (the plan-time `mi.plan.single_level_fcs` warning is unchanged); a 2l set with another cluster
  gives `i04.pool.imputation_design`.
- GUI: Plan tab cluster / level-2 / random-slope fields; method editor lists only 2l methods for a two-level plan.
- Tests: `tests/test_v160_mi_multilevel.py` (7; native replay bit-identical for 2lonly.norm + 2l.lmer with random
  slope + 2l.bin; broadcast; refusals; edu code), GUI test in `test_v160_mi_gui.py`.

## I04 — pooled mixed-model fixed effects — DONE for lmer / glmer (VERIFY; calibration C2); MMRM / GEE REFUSED
- `mi/pooled_mixed.py`: lmer (REML/ML) / glmer binomial-Poisson Laplace, one grouping factor; Rubin with df = Inf
  (CONTRACTS decision); any failure / convergence message withholds (`i04.pool.failed_fit`), singular = warning;
  `i04.pool.estimand_mismatch`; set must be two-level with the model's grouping factor (`i04.pool.imputation_design`);
  `i04.pool.unsupported_model` for AGHQ, several grouping factors, trials, MMRM / GEE / CLMM. Native pool.scalar
  cross-check. Custom contrasts (I07) work on I04 records.
- MMRM / GEE pooling were NOT implemented or calibrated: they are refused (`i04.pool.unsupported_model`). OWN-160-09
  pre-approves refusal only after a failed calibration, so this is NEEDS-OWNER (see section 11).
- GUI: "Pooled mixed model" group in the Pooled Analyses tab. Concise code (lme4 per completed set + pool_fixef).
- Tests: `tests/test_v160_mi_pooled_mixed.py` (9; PF122 oracle CF), GUI test (fresh-R concise code rel 1e-8).

## I02 — questionnaire items and derived scoring — DONE (VERIFY)
- `mi/items.py`: item recommendation (polr / logreg / polyreg / pmm by type), `check_plan` (`i02.score.definition`,
  `i02.score_items_inconsistent`), `score_frames` (confirmed D02 definition per completed dataset; observed scores
  verified unchanged by `routes.check_completed`), `passive_expr` for simple sum / mean scales.
- GUI: "Pooled measurement and survey routes" group, route "Scale score" (pooled mean of the score).
- Tests: `tests/test_v160_mi_items.py` (2; numpy score oracle, Rubin written out), GUI test.

## I05 — pooled alpha / ICC(1) / variance components — implemented; release per C3 (section 9)
- `mi/transformed.py`: ln(1 - alpha) with the van Zyl et al. (2000) normal-theory variance (DEVIATION from the roster's
  "bootstrap within-variance": closed form, same estimand, documented in PREDECLARED C3 before results), ICC(1) Fisher z,
  log variance components (balanced one-way only); `i05.pool.bounded_naive`, `i05.pool.singular` (boundary in any
  imputation, unbalanced), `i05.pool.missing_within_var`, `i05.pool.calibration_failed` gate (`CALIBRATION`).
- Tests: `tests/test_v160_mi_transformed.py` (4; PF123 oracle CF; boundary control from the oracle).

## I06 — EFA after MI — aligned summary DONE; pooled inference per C4 (section 9)
- `mi/factor_mi.py`: reference = factanal of the average correlation matrix (labelled exploratory), alignment by
  Tucker congruence, descriptive aligned summary; pooled inference (bootstrap B = 100, Rubin df = Inf) gated by
  `CALIBRATION`; refusals `i06.efa.structure_mismatch`, `i06.efa.unaligned_average`, `i06.efa.pooled_inference`.
- Tests: `tests/test_v160_mi_factor.py` (3; PF123 oracle ROT / BOOTFIX, invalid-bootstrap counts equal the oracle).

## I08 — survey-design MI feasibility (OWN-160-08) — implemented, gated by C5 (section 9)
- `mi/survey_mi.py`: calibrated configuration only (strata + PSU + weights, stratum / PSU / log-weight predictors,
  single-level set, svyglm + svymean, Barnard-Rubin with degf); flag `i08.survey.feasibility`; refusals
  `i08.survey.unsupported_design`, `mi.route.r14.refused` (gate). `mi.route.r15.refused`, `mi.route.r22.refused` kept.
- Tests: `tests/test_v160_mi_survey.py` (3; gate, 7 design refusals, PF122 survey oracle CF with gate opened).

## Teaching (T01-T04)
- Lessons `mi.MI16` (I07), `mi.MI17` (I01), `mi.MI18` (I02-I06, I08); exercises `groupMI16.json` (5); references
  `groupMI16.json` (4 new keys); manifest regenerated (193 files, 0 problems). Teaching routes `mi:I0x.*` via hook.
  Not added: worked examples in `examples.py` (MI flows are not registry analyses) and no new SIM (none required).
- T04 concise code: I07 contrasts, I04 lmer / glmer, I05 alpha, I03 2l predictor codes; verified in fresh native
  Rscript on the app's long export (GUI tests). Status EQUIVALENT_ESTIMAND_DIFFERENT_METHOD (mice draws differ).
- Fix in inherited code path: the concise MI code no longer emits `mice::densityplot(imp)` when every imputed variable
  is categorical (it stopped the script with a formula error); a comment line is written instead.
- Tests: `tests/test_v160_mi_teach.py` (3), `tests/test_v150_teach_library.py` (native-R check of the new lessons /
  exercises, 1040 pass).

## 9. Calibration results (PF121-PF123; native R; scripts + RESULTS.md + summary.json in
`tests/fixtures/v160/PF123_mi_calibration/`, raw per-replicate CSVs and logs in `E:\sx_v160_work\mi\calib\`)
Run 06:31-09:45, full predeclared R, no seed changed or replicate redrawn.
- C1 (I01): PASS. Flag rate TAIL 1.000, MCAR 0.034; norm in TAIL bias -0.005, coverage 0.954; MCAR pmm / norm pass.
  pmm in TAIL (characterisation): bias -0.059, coverage 0.808 (V150-PF17-01 reconfirmed; the guidance + norm
  alternative address it; PMM default unchanged per OWN-150-10).
- C2 (I03 / I04 LMM, cells A-C): REVIEW_REQUIRED - one isolated check, cell C (random slope) coefficient of w
  coverage 0.919 vs band 0.920 (z 3.14); 5 mice 2l.lmer failures ("non-conformable arguments") and 14 non-converged
  analysis replicates in cell C, counted. Cells A, B PASS. GLMM cell D: PASS. Routes SHIP (an isolated REVIEW is not
  FAIL under CONTRACTS 0.1); REVIEW item for the reviewer / owner: random-slope configuration.
- C3 (I05): FAIL. alpha bias -0.0036 / -0.0086 (within delta but 5.5 / 8.8 MCSE; complete-data alpha already -0.002,
  diagnostics.json); ICC bias -0.025 / -0.039, log sigma_b^2 bias -0.25 / -0.17, I1 withheld 7.8 %. Shipped as typed
  refusal `i05.pool.calibration_failed` for alpha, ICC(1) and variance components (OWN-160-09 pre-approved); the code,
  CF-verified algebra and GUI stay (gate `transformed.CALIBRATION`). Likely cause (unverified): the 2l.lmer imputation
  model without the cluster mean of the auxiliary shrinks the between-cluster variance.
- C4 (I06 pooled loading inference): FAIL (withheld 43 % from Heywood bootstrap fits; loading bias up to 6 MCSE).
  Shipped as refusal `i06.efa.pooled_inference`; the aligned descriptive summary ships. The 5 % withheld limit for C4
  is addendum 1 (committed before C4 results).
- C5 (I08 survey): REVIEW_REQUIRED (mean coverage 0.914, z 3.70; slope passes). OWN-160-08 requires every check to
  pass -> route stays refused (`mi.route.r14.refused`, gate `survey_mi.CALIBRATION = FAIL`).

## 10. Tests run (all pass unless stated)
New: test_v160_mi_contrasts (34), _contrasts_gui (2), _pmm (6), _gui (4), _multilevel (7), _pooled_mixed (9),
_transformed (4), _factor (3), _survey (3), _items (2), _teach (3).
Inherited, after the last change of the module: test_v150_pool_routes_core/_cond/_records/_refusals/_sensitivity/_pf06,
test_v151_pool2 (681); test_v150_migui_gui/_pf15/_sens/_persist, test_v150_pool_predictions, test_v150_rcode_routes,
test_v151_superseded (113 + 2 skipped by design); test_v150_mi_plan/_engine/_store/_mnar/_diagnostics,
test_v150_migui_gui/_plan_gui/_sens (80); test_v150_teach_library (1040), test_v160_infra_hooks, test_v160_power_teach,
test_v160_mixed_teach, test_v151_teach_mi (95).
Pre-existing failure, not caused here: tests/test_v151_docs.py::test_V151_docs_capability_register_has_every_live_id
fails on dev/v160 already (new live ids of other workstreams); my new MI capability ids add to it (integrator: new
v1.6.0 capability register).

## 11. Owner decisions / open issues
- I04 MMRM / GEE pooling: not implemented / not calibrated -> refused. Options: (a) accept as refused in v1.6.0;
  (b) implement + calibrate (C2-like study) in a follow-up.
- I06 pooled loading inference / I05 / I08 release status follows section 9 (OWN-160-09 / OWN-160-08).
- Lesson mi.MI09 (v1.5 text) still says MI-R12-R16 are refused; true outside the new routes, but the integrator may
  want a versioned lesson update (not edited here: inherited bytes).

## 12. Files touched outside `mi/` (merge risk)
`gui/pages/missing_data.py` (new groups, editor wiring, plan fields), `gui/pages/mi_contrast_editor.py` (new),
`export/edu_code_routes/mi.py` (contrast / mixed / alpha code, densityplot guard), `extensions/ws_mi.py` (new),
`teaching_library/data/*` (3 lessons, groupMI16 exercises / references, manifest), `docs/v1.6.0/WS_MI_NOTES.md`,
tests and fixtures under `tests/fixtures/v160/PF12x_*`. Proposed kit / ATA / PF: PF121 (pmm + multilevel + items
tests), PF122 (mixed / survey fixtures), PF123 (bounded / EFA + calibration), PF124 (contrasts); ATA: none of the
inherited output shapes changed (schema 1.0 records unchanged); new record schema 1.1 needs a reader entry in the kit.
