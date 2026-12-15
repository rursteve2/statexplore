# Workstream B (rel) — reliability, item analysis and scale development: notes

Branch `v16/rel` (from `dev/v160`, with the one permitted merge of `v16/infra` at `6d0c050`/`9b09337` for the
registration hooks). Binding followed: `docs/v1.6.0/binding/CONTRACTS.md` §0 and §2, `ROUTE_ROSTER.csv` (70 rows,
workstream B), `PF_ALLOCATION.md` (PF107, PF108), owner decisions OWN-160-07 (omega hierarchical exploratory only) and
OWN-160-09 (VERIFY routes ship as typed refusals if their predeclared calibration fails).

## 1. Files

| Area | Files |
|---|---|
| Engine (R builders, pinned contract in the module docstring) | `src/statexplore/analysis/reliability.py`, `analysis/reliability_r.py` (R helper library written into every script) |
| Typed refusals | `analysis/route_refusals.py` (RouteRefusal = `core.refusals.Refused` + `AnalysisInputError`; typing of in-script refusals) |
| R09 / R10 | `analysis/item_screening.py` (pure Python), `analysis/scale_assistant.py` (versioned, user-confirmed workflow) |
| Registration (infra hooks) | `src/statexplore/extensions/ws_reliability.py`: NEW_KEYS, REFUSALS (28 ids), ANALYSIS_SPECS, CAPABILITIES, TYPED_KINDS (schema 0.12), EDU_CODE_ROUTES, GUI_PAGES (+ SIM_IDS / TEACHING_ROUTES from the teaching sub-worker, see §6) |
| GUI | `gui/pages/reliability.py` (Reliability workspace), `gui/pages/scale_dev.py` (Scale Development workspace) |
| Education code (T04) | `export/edu_code_routes/reliability.py` |
| Tests | `tests/test_v160_rel_alpha.py`, `test_v160_rel_omega.py`, `test_v160_rel_scale.py`, `test_v160_rel_educode.py`, `tests/v160_rel_oracle.py` (independent numpy/scipy oracles), teaching tests (§6) |
| Fixtures | `tests/fixtures/v160/PF107_reliability/` (generate.py, CSVs, expected.json, reference.R → reference_r.json, mc_calibration.R), `tests/fixtures/v160/PF108_omega_ordinal/` (generate.py, expected.json, reference.R → reference_r.json; addendum generate_add1.py / ord5b / expected_add1.json / reference_add1*) |

Fixture commits precede every app run against them (56eadfd, e314e4f, dcf0fcc).

## 2. Production keys and routes

| Key | Roster routes | GUI |
|---|---|---|
| `rel_alpha` | R01.alpha.raw/std/item_stats/negative_retained, R04.item_rest.corrected, R04.if_deleted.alpha.same_sample, R04.if_deleted.changed_n_flag, R08.ci.alpha.feldt/bootstrap_bca, R08.ci.cluster_bootstrap | Reliability workspace; also listed in the Analysis Builder (family "Reliability") |
| `rel_omega` | R02.* (ml, model_implied, standardized, weighted), R04.if_deleted.omega.same_sample, R08.ci.omega.bootstrap_bca | same |
| `rel_omega_h` | R03.omega_h.schmid_leiman.ml, R03.omega_h.exploratory_bifactor | same |
| `rel_split_half` | R05.* , R08.ci.splithalf.bootstrap_bca | same |
| `rel_kr` | R07.* (+ Feldt for KR-20) | same |
| `rel_ordinal` | R06.* | same |
| `rel_compare` | R08.compare.same_sample.paired_bootstrap, R10.compare.same_sample | Reliability + Scale Development |
| `item_screening` (Python result kind) | R09.* | Reliability ("Item screening") + Scale Development step 1 |
| `ScaleAssistant` | R10.* | Scale Development workspace |

The inherited `alpha` (psych::alpha, C52, ATA-frozen) is untouched (byte-unchanged builder).

## 3. Pinned contract per requirement (decided before code; follows CONTRACTS §2)

Common: listwise complete cases on all items (+ declared cluster) after view filters, excluded n reported; categorical
items enter with explicit label→code mapping (nominal >2 categories / text codes refused as input errors); R-side
refusals return `refusal = list(id, detail)` → status INVALID, `values["refusal"]` = {id, reason, detail,
alternative}; pre-run refusals raise `RouteRefusal` (no R work: tested with a session that fails on any call).

- **R01** raw α = k/(k−1)[1 − Σs²ⱼ/s²_X] (sample covariance), standardized α = k r̄/(1+(k−1)r̄). Negative α reported as
  computed (+ explanatory check, status WARNING). Constant item → standardized α NA with `r01.alpha.std.constant_item`
  (raw kept, WARNING). Constant total → `r01.alpha.zero_total_variance`. k < 2 → `r01.alpha.too_few_items`.
  Pairwise → `r01.alpha.pairwise`. Item table: n, mean, SD, min/max, floor/ceiling at the declared lowest/highest
  category (continuous: observed, labelled `range_source`), counts out of n; inter-item r matrix.
- **R04** item–rest r = Pearson(xⱼ, X − xⱼ) and α/ω if deleted on the identical sample; zero variance →
  `r04.item_rest.zero_variance` per row. Changed-N coefficients only in a separate table "If deleted: changed sample
  (different N)" flagged `r04.if_deleted.changed_sample` (only rows whose sample differs).
- **R02** `stats::factanal(covmat = R, factors = 1, rotation = "none")`, 10 deterministic starts (1−SMC; 9 log-normal
  perturbations sd 0.3, Mersenne-Twister seed 1606), objective-only selection, all attempts retained (table
  "Optimizer starts"). λ rescaled by item SD. Primary ω_t = (Σλ)²/1'S1; model-implied (Σλ)²/((Σλ)²+Σψ) always shown;
  standardized (1'R1) and weighted (w'λ)²/w'Sw. Heywood = uniqueness within 1e-4 of factanal's bound 0.005 →
  `r02.omega.heywood` (no clipping); all starts unconverged → `r02.omega.nonconvergence`; k < 3, constant item or
  singular R → `r02.omega.underidentified`; correlated errors → `r02.omega.correlated_errors`; ordinal/binary items
  without the explicit "treat as interval" confirmation → `r02.omega.ordinal_unconfirmed`. Fit χ² (Bartlett), df, p,
  RMSEA, max |residual r| shown as diagnostics, never as a gate. Negative loadings → check (WARNING), never reversed.
- **R03** (OWN-160-07) Schmid–Leiman: `psych::omega(R, nfactors = g, fm = "ml", rotate = "oblimin", flip = FALSE,
  option = "equal")`; psych's silent Promax replacement and an unconverged oblimin (re-checked with
  `GPArotation::oblimin` on the same orthogonal loadings) are refused. Exploratory bifactor: unrotated ML extraction
  (`psych::fa`, g+1 factors) + `GPArotation::bifactorT` from 10 deterministic starts (identity + `Random.Start` after
  `set.seed(1606+s)`), criterion-only selection. ω_h = (Σg)²/1'R1, ω_t = 1 − Σu²/1'R1, ECV, ω_hs per group (items
  assigned by largest group loading). **Deviation recorded:** the analysed matrix is the item correlation matrix
  (standardized items; psych default `covar = FALSE`), i.e. "S" in the contract's (Σg)²/1'S1 is R. Refusals:
  `r03.omega_h.two_group_factors`, `r03.omega_h.cfa_bifactor`, `r03.omega_h.unidentified` (unrotated EFA),
  `r03.omega_h.inadmissible` (Heywood, negative general loadings, second-order |γ| ≥ 1, rotation failure, constant
  item). No interval (not verified; stated in the table note). `bifactorQ` (oblique) not offered: an oblique bifactor
  has no unique variance decomposition for ω_h (see §8).
- **R05** declared split only: odd/even (first half = odd positions), first/last (first ⌈k/2⌉), one seeded random split
  (Mersenne-Twister, `sort(sample.int(k, k %/% 2))`, seed recorded), user positions. SB = 2r/(1+r) only for equal
  halves (both-coefficients mode: SB row NA with `r05.sb.unequal_halves`; SB-only on unequal halves refused before R);
  Flanagan–Rulon for any split; `r05.split.search_max`; `r05.sb.undefined` (constant half, r = −1, constant total).
  Composition table always.
- **R06** psych::polychoric / tetrachoric(correct = 0, smooth = FALSE, global = TRUE); any unobserved declared category
  or empty bivariate cell → `r06.polychoric.sparse_cell` (binding rule; see §8); min eigenvalue ≤ 0 →
  `r06.polychoric.non_pd`; ordinal α (Zumbo) and latent ω (one-factor MINRES) labelled latent-response;
  Green & Yang (2009) observed sum-score ω from the MINRES λ and thresholds with bivariate normal probabilities
  (mvtnorm TVPACK, abseps 1e-14), item score increments from the declared numeric codes (text categories: 0..C−1);
  denominator = same formula with the polychoric ρ (ρᵢᵢ = 1). "Use a latent coefficient as observed reliability" →
  `r06.latent_as_observed`. Bootstrap re-estimates the matrix per replicate; a sparse / non-PD / inadmissible replicate
  is invalid. ≤ 8 categories.
- **R07** KR-20 with n−1 variances (= raw α), KR-21 with population moments; `r07.kr21.unequal_difficulty` flag when
  max p − min p exceeds the configurable descriptive threshold (default 0.05); non-0/1 → `r07.kr.non_binary`; Feldt
  for KR-20 on request.
- **R08** bootstrap: B = 2000 default, seed recorded; index matrix from ONE L'Ecuyer-CMRG stream
  (`RNGkind("L'Ecuyer-CMRG","Inversion","Rejection"); set.seed(seed)`; replicate b = `sample.int(units, units, TRUE)`),
  stored as SHA-256 of its text form (one replicate per line, comma-separated, "\n") plus all replicate values; the full
  matrix only on request (internal option, tests). BCa: z₀ = Φ⁻¹(#{θ* < θ̂}/B_valid), jackknife acceleration on the
  same units, endpoints type-7 quantiles; percentile type 7. Invalid replicates counted, never redrawn, excluded; > 5 %
  → interval withheld `r08.ci.unstable_bootstrap` (counts shown); undefined z₀ / jackknife → withheld (same id).
  Feldt (1965): 1 − (1−α̂)F_{1−a/2} … with df (n−1, (n−1)(k−1)); refused with a cluster variable. Cluster bootstrap
  resamples clusters (units = factor levels of the cluster column) with leave-one-cluster-out jackknife. Wald →
  `r08.ci.unverified_method`. Comparison: both versions on the identical listwise sample of the union of their items,
  paired resamples; "each version on its own cases" → `r08.compare.different_samples`.
- **R09** per item: n_rows, n_answered (denominator), ordinary missing, structural (declared codes or a mask)
  separately; declared categories incl. unobserved (count 0 = "empty"); numeric items without declared categories:
  observed values (≤ 20 distinct) labelled `category_source = observed values`; sparse = count < configurable threshold
  (default 5, labelled descriptive); floor/ceiling at declared extremes with %; declared reverse items shown, never
  inferred; listwise inter-item r (structural = not answered), n shown. Nothing removed or recoded.
- **R10** steps screening → factor (records the PCA/EFA result reviewed) → reliability → score definition; advance only
  after confirmation (`r10.unconfirmed_step`); `auto_remove` refused (`r10.auto_removal`); retention changes are drafts
  until an explicit, reasoned confirmation creates a new immutable version (digest SHA-256), later steps must be
  re-confirmed; cancel discards only the draft (history kept); payload `sx-scale-dev/1`, newer payload / digest mismatch
  refused; versions compared through a same-sample `rel_compare` request; stored results on different samples →
  descriptive side-by-side with `r08.compare.different_samples`.

Tolerances: the binding tiers of CONTRACTS 0.1 (CF, OBJ, PAR, ROT, SF, BOOTFIX, MC), never widened. Predeclared R03
calibration (in the test module docstring before the first app run): ω_h recovery within abs 2e-3 on exact population
matrices (SL on hier3 / hier4, bifactor on bif3).

## 4. Tests and evidence (pass counts at the end of the run; see final message)

PF107 (`tests/fixtures/v160/PF107_reliability`): generator seeds 107001–107007; expected values from
`tests/v160_rel_oracle.py`; `reference.R` (independent native R: psych::alpha, index SHA for the declared rule).
PF108 (`.../PF108_omega_ordinal`): seeds 108001–108009 (+108106 addendum); scipy ML / numpy SL / Plackett bivariate
normal / pairwise polychoric ML / ULS / Green–Yang oracle; `reference.R` with the oracle library (polycor::polychor,
psych::omega replay, lavaan confirmatory bifactor, oracle-only).

| Requirement | Test node ids | Oracle / tier |
|---|---|---|
| R01, R04 | test_v160_rel_alpha.py::test_R01_R04_alpha_item_analysis_tau300_cf_and_psych, ::test_R04_if_deleted_changed_n_is_separate_and_flagged, ::test_R01_cong50_small_n, ::test_R01_negative_alpha_retained_not_clipped, ::test_R01_constant_item_std_alpha_refused_raw_kept, ::test_R01_zero_total_variance_typed_refusal | numpy CF; native psych::alpha |
| refusals before R | ::test_R0x_refusals_before_r[8 cases], ::test_R08_feldt_refused_with_cluster, test_v160_rel_omega.py::test_R02_refusals_before_r[4], ::test_R03_refusals_before_r[3], ::test_R06_latent_as_observed_refused | EXACT ids, no R call |
| R08 | ::test_R08_alpha_bca_bootfix_on_pinned_index (B = 2000, index SHA = native reference), ::test_R08_percentile_and_seed_reproducible, ::test_R08_cluster_bootstrap_resamples_clusters, ::test_R08_split_half_bca_bootfix, ::test_R08_compare_same_sample_paired_bootfix, omega ::test_R08_omega_bca_bootfix, ::test_R08_unstable_bootstrap_withholds_interval, ::test_R08_ordinal_percentile_bootfix | BOOTFIX (numpy on identical resamples) |
| R05 | ::test_R05_declared_splits_cf[3], ::test_R05_unequal_halves_sb_row_refused_fr_reported, ::test_R05_random_split_is_one_seeded_split_native_r, ::test_R05_undefined_half_refused | numpy CF; fresh R for the split draw |
| R07 | ::test_R07_kr20_equals_alpha_kr21_restrictive_warned, ::test_R07_threshold_is_configurable_descriptive | numpy CF |
| R02 | test_v160_rel_omega.py::test_R02_omega_one500_obj_par_and_variants, ::test_R02_heywood_refused_not_clipped, ::test_R02_nonconvergence_refused, ::test_R02_ordinal_items_need_explicit_interval_treatment | OBJ / PAR (scipy ML) |
| R03 | ::test_R03_schmid_leiman_calibration_and_independent_sl[hier3, hier4], ::test_R03_bifactor_calibration_and_rotation_criterion, ::test_R03_inadmissible_refused | calibration (exact population matrices), native psych replay, numpy SL, ROT criterion, lavaan oracle-only |
| R06 | ::test_R06_ordinal_latent_and_green_yang[ord5b, ord4, bin5], ::test_R06_green_yang_formula_matches_known_dgp, ::test_R06_sparse_cells_refused[sparse, ord5], ::test_R06_non_pd_refused | CF thresholds, PAR polychoric vs pairwise ML and polycor, PAR ULS, SF Green–Yang, MC (population vs n = 2·10⁶ simulation) |
| typed 0.12 | test_v160_rel_alpha.py::test_R01_R08_typed_record_schema_012_roundtrip | verify_stored |
| R09 | test_v160_rel_scale.py::test_R09_screening_counts_denominators_structural_floor_ceiling_numpy (PF105 data), ::test_R09_declared_categories_including_empty_and_threshold_configurable | numpy counts, EXACT |
| R10 | ::test_R10_workflow_requires_confirmation_and_versions_are_immutable, ::test_R10_no_automatic_removal_and_cancel_keeps_history, ::test_R10_payload_roundtrip_digest_and_newer_payload_refused, ::test_R10_compare_same_sample_request_and_different_samples_refused | state machine |
| GUI | ::test_R01_R08_reliability_workspace_runs_and_shows_refusals, ::test_R10_scale_development_workspace_confirmation_flow | real widgets, offscreen, real R |
| T04 | test_v160_rel_educode.py::test_T04_reliability_route_agrees_in_fresh_R[10 cases], ::test_T04_cluster_bootstrap_and_weighted_omega_point_to_full_code | fresh Rscript vs stored result, atol 1e-10 |

MC calibration (R08, predeclared script `PF107_reliability/mc_calibration.R`, committed dcf0fcc before the run; app
helper code `rel_helpers.R` SHA-256 ec2c9cc2…beff2): results in §5.

Red/green: no correction of inherited behaviour was made (all new routes), so there is no red/green pair. The one
shared-code change (framework hook typing in-script refusals) is additive and inert for every inherited builder (no
inherited script returns `refusal`).

## 5. MC calibration results

Evidence JSON: `E:\sx_v160_work\rel\evidence\mc_alpha.json`, `mc_cluster.json`, `mc_omega.json` (script
`tests/fixtures/v160/PF107_reliability/mc_calibration.R`, helpers SHA-256 ec2c9cc2…beff2 = REL_R at the run).
Population α = 0.813319, ω = 0.816864. Coverage criterion 3·√(.95·.05/R) = 0.0146 (R = 2000), 0.0207 (R = 1000),
0.0292 (R = 500).

| Check | n = 100 | n = 300 | Verdict |
|---|---|---|---|
| α BCa coverage (B = 2000, R = 2000) | 0.9430 | 0.9480 | PASS |
| α percentile coverage | 0.9365 | 0.9470 | PASS (n = 100 at 2.8 MCSE) |
| α Feldt coverage | 0.9505 | 0.9510 | PASS |
| point bias of α̂ vs population α (≤ 3 MCSE and ≤ δ = 0.01) | −0.00404 (5.9 MCSE) | −0.00177 (4.7 MCSE) | **FAIL as predeclared** on the 3-MCSE part; within δ |
| cluster bootstrap BCa coverage (G = 30, m = 10, ICC .2, R = 1000) | 0.932 (2.6 MCSE) | – | PASS (respondent bootstrap on the same data: 0.917, shows why clustering matters) |
| ω BCa coverage (R = 500, B = 1000; reduced, declared) | 0.938 (1.2 MCSE) | 0.932 (1.8 MCSE) | PASS (criterion 0.0292 for R = 500) |
| ω point bias (secondary, not gated) | −0.0031 (2.3 MCSE) | −0.0004 (0.5 MCSE) | within δ |
| ω invalid replicates (Heywood / nonconvergence) | 528 of 500 000 (0.11 %) | 0 | no interval withheld |

The α bias "failure": sample α is a biased estimator of population α; its exact expectation under the DGP is
1 − (1 − α)(n − 1)/(n − 3) (Feldt 1965) = 0.809474 (n = 100) / 0.812063 (n = 300); the simulated means 0.809276 and
0.811545 are within 0.29 and 1.38 MCSE of that expectation. The estimator is the contract's (unchanged); the
predeclared criterion did not allow for the known finite-sample bias. Recorded as FAIL with this explanation, no rerun,
no tolerance change: **integrator / owner disposition needed** (criterion vs estimator).


## 6. Teaching (T01–T03, alpha/omega simulation SIM12)

- Lessons (version 1, four levels each, 3 reporting styles, refusal ids named for refused options, no universal
  cutoffs, reliability ≠ validity / unidimensionality): `teaching_library/data/lessons/method.R01.json` (covers R04),
  `method.R02`, `R03`, `R05`, `R06`, `R07`, `R08`; 11 exercises `data/exercises/groupR.json`; 15 references
  `data/references/groupR.json`; 8 glossary terms appended (existing entries untouched).
- Synthetic datasets `teaching_library/datasets_rel.py`: `ds.wellbeing6` (nursing), `ds.symptoms12`,
  `ds.pain_ordinal5` (clinical; no empty bivariate cells), `ds.quiz8` (general); worked examples `examples_rel.py`
  `ex.R01`–`ex.R08` run through the app and compared with an independent native R reference
  (`tests/fixtures/v160/PF127_rel_teaching/examples_reference.R` → `examples_expected.json`, written before the app run).
- SIM12 "Alpha and omega: number of items, correlation and multidimensionality" (`teaching_library/sim_reliability.py`,
  registered through `simulate.py` additive dispatch + hook `SIM_IDS = ("SIM12",)`): sliders items, loading, loading
  spread, factors, factor correlation, unreversed negative items, n, replications; population α, ω and ω_h by closed
  forms (ω_h shown as not identified with 2 factors); explanation text depends on the settings (negative α, zero
  loading, lower-bound case, "high α is not unidimensionality"); seed replay, cancel, 6 invalid-control refusals.
  ROUTE_ROSTER assigns the SIM12–SIM17 catalog to workstream J: SIM12 is used here for alpha/omega (first roster row);
  J must not reuse it.
- Tests `tests/test_v160_rel_teach.py` (43): oracles are `tests/v160_rel_oracle.py` numpy formulas; SIM12 population
  values vs an explicit-loop covariance construction over 7 settings, MC sample alpha vs the Feldt expectation
  1 − (1−α)(n−1)/(n−3).
- Manifest regenerated with `tools/teach_library_manifest.py` (157 files, 133 lessons); regenerate again at merge.

Integrator issues from teaching:
1. `tests/test_v150_teach_examples.py` (inherited, NOT edited): 5 failures —
   `test_T06_dataset_generator_is_byte_pinned[ds.wellbeing6|ds.symptoms12|ds.quiz8|ds.pain_ordinal5]` and
   `test_T06_shipped_expected_equals_native_R_reference` — because they look only in `tests/fixtures/v150/V15-PF14`, while
   `test_T06_every_registry_analysis_has_a_worked_example` (same file) forces examples for the new `rel_*` keys. The
   equivalent checks run against the v1.6 fixture (`test_T03_rel_datasets_byte_pinned_to_PF127`,
   `test_T03_rel_shipped_expected_equals_PF127_native_R_reference`). Needs a superseded-test disposition (every
   workstream adding analyses hits it).
2. Inherited lesson `method.C52.json` and `unsupported.reliability_efa` still say omega / ordinal alpha / intervals are
   "not implemented in this release": now stale for v1.6. Not edited (historical content; versioned update + read-time
   notice needed — integrator / teaching owner).

## 7. Merge risk / files outside the workstream area

- `analysis/framework.py` (+10 lines after the `raw is None` branch: typed in-script refusal → INVALID). Workstream A
  has uncommitted edits to framework.py in its worktree; the integrator should keep both.
- Merge of `v16/infra` into `v16/rel` (permitted); my earlier direct edits to `builders.py` / `registry.py` were reverted
  (f7768a7) in favour of the hooks.
- `tests/test_gui.py::test_sidebar_sections` pins `len(SECTIONS) == 19`; the two new workspaces (GUI_PAGES hook) make it
  21. Not edited (existing test); needs an integrator/owner disposition (superseded-test record) — every workstream
  adding a page hits it.

## 8. Residual limitations / decisions for the owner or integrator

1. R06 empty-cell rule (binding: any empty bivariate cell refused, no continuity correction) refuses many realistic
   5-category datasets (PF108 ord5, n = 4000, has one empty corner cell). It is conservative and matches the binding;
   an owner may want "empty cells allowed in ML (no correction)" instead. Not changed.
2. R03: no `bifactorQ` (oblique) route (no unique ω_h variance decomposition); no interval for ω_h.
3. Omega MC calibration ran with R = 500 datasets and B = 1000 per n (run time), not R = 2000 / B = 2000; declared
   before the run (coverage MCSE ≈ 0.0097 instead of 0.0049). Passed at that precision; a full-size run is open.
8. Alpha point-bias MC check FAIL as predeclared (known Feldt finite-sample bias of sample alpha; §5) — needs a
   disposition of the criterion, not of the estimator.
4. R06 BCa bootstrap is slow (jackknife re-estimates the polychoric matrix n times: ~4.5 min for n = 2000, B = 200);
   default interval for R06 is "none".
5. Score definition step of R10 records the confirmed version and points to A's Score definition tool; direct
   hand-off to `core.scoring` and project persistence of the assistant (payload `sx-scale-dev/1`) await the merge of
   workstream A's D02 / project payload; the factor step records the PCA/EFA result reviewed (workstream D).
6. Not integrated yet: Visualization Studio adapter for reliability intervals, Guided Assistant / Reports entries,
   "Learn about this" binding for the new kinds.
7. Education code: cluster-bootstrap, weighted-omega, omega-comparison and R06-bootstrap results are NOT_AVAILABLE
   with a pointer to the full reproduction code (tested).

## 9. Proposed kit / ATA / PF checks

- PF107/PF108 cases as kit cases (inputs + expected.json; tolerances as in §4).
- ATA: inherited `alpha` unchanged (no contract change); new kinds need new ATA cases if the kit covers v1.6 kinds.
- Kit GUI check: Reliability page pairwise → `[r01.alpha.pairwise]` visible; Scale Development "Next step" before
  confirmation → `[r10.unconfirmed_step]`.
