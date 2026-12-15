# Workstream ifix (integration fixes) — v1.6.0 notes

Branch `v16/ifix` from `dev/v160` 884d4d4 (A, B, C, D, E + infra2 merged). Worktree `E:\sx_v16_ifix`. Scratch, red /
green evidence and logs: `E:\sx_v160_work\ifix\` (`redgreen\`), `E:\sx_v160_work\logs\ifix_run.txt`. Owner decision
used: OWN-160-16 (A08). Superseded inherited / workstream tests are listed per task with their exact node ids.

## Status

| Task | Status | Commits |
|---|---|---|
| 1 T06 worked examples (11 merged-tree failures) | DONE | 5217ae3 |
| 2 A08 MOVER interval (OWN-160-16) | DONE — calibration PASS, MOVER ships as default | c0d215a (protocol), 7c39fc7 (code), aeac419 (raw MC), 2124be1 (lesson, notes) |
| 3 historical binding of `test_v151_docs.py` | DONE | cc0e1d8 |
| 4 D01 `factor_score` + F03 pairwise-validation opt-out | DONE | 35fefdc |
| 5 registry / teaching integration | DONE (see residuals) | 52de1da |
| 6 merged-tree selection re-run | DONE: 2348 passed, 8 declared skips, 0 failed | (on 52de1da) |

## 1. T06 worked examples (tests/test_v150_teach_examples.py)

**Cause.** The inherited T06 tests bind `teaching_library` to the immutable v1.5.0 fixture V15-PF14: generator bytes of
EVERY dataset, `examples.expected() == V15-PF14 reference`, and "every registry analysis has a worked example" (which
the new agreement keys lacked). Workstreams B, D, E had pinned their datasets / references in PF127 sub-folders.

**Fixture (append-only).** `tests/fixtures/v160/PF127_registry/REGISTRY.json` + README: the v1.6.0 registry of all 13
new datasets (byte-pinned CSV per dataset) and the four native-R references (script, committed output with SHA-256,
example ids). New campaign folder `tests/fixtures/v160/PF127_agree_teaching/`: four agreement datasets
(`teaching_library/datasets_agree.py`, seeds 160301-160304: `ds.ulcer_staging`, `ds.wound_area`,
`ds.mobility_raters_long`, `ds.bp_devices_long`), worked examples ex.A01-A09, ex.A09m (`examples_agree.py`, one per
agreement key), independent native-R reference `examples_reference.R` (direct formulas; each checked against irr 0.85
from the oracle library to 1e-10 inside the script; lme4 REML for ICC_vc) run BEFORE any app run. Fresh `Rscript
--vanilla` runs of the rel / efa / mixed references reproduced their committed outputs byte for byte (table in the
registry README). Package file `data/examples_expected.json` appended (CRLF, existing bytes kept except the comma after
the previous last entry), manifest regenerated.

**Finding (oracle defect, disclosed).** ex.A03 was first referenced with `irr::kripp.alpha(ordinal)` = 0.829248; the app
gave 0.829485. irr 0.85 weights the pairs of COMPLETE data by 1 instead of 1/(m_u - 1), so its N - 1 correction is wrong
with > 2 raters and no missing value (nominal / interval differ too). The reference now uses a direct Krippendorff
(2011) implementation validated on his published example (.743 / .815); the app was not used to build it
(PF127_registry/README.md "Disclosure"). PF109 cases contain missing values, where irr is right.

**Superseded inherited tests (historical checks kept):**
- `tests/test_v150_teach_examples.py::test_T06_dataset_generator_is_byte_pinned[*]` — parametrized over the 12 V15-PF14
  datasets only (was: every dataset); v1.6.0 datasets: `tests/test_v160_ifix_teach.py::test_T06_v160_dataset_generator_is_byte_pinned[*]`.
- `::test_T06_shipped_expected_equals_native_R_reference` — the V15-PF14 subset of `expected()` must equal V15-PF14
  (was: whole file); replacement `::test_T06_v160_shipped_expected_equals_v15_plus_registry_references` (V15 ∪ PF127
  references exactly, disjoint).
- `::test_T06_every_registry_analysis_has_a_worked_example` — inherited (non-extension) keys against V15-PF14 example
  ids; replacement `::test_T06_v160_every_registry_analysis_has_a_worked_example` (v1.5 keys vs V15-PF14, new keys vs
  PF127; adverse control `::test_T06_v160_red_control_a_missing_example_is_detected`).

**Tests.** `tests/test_v160_ifix_teach.py` (47: registry, byte pins, documentation, reference SHA-256, shipped file,
coverage, agreement examples through the production route vs native R, tiers: relative 1e-7; 1e-4 for the REML values
of ex.A06, predeclared in `examples_agree.py`). The inherited `test_T06_V15_PF14_worked_example_matches_native_R`
also runs every new example. Red: `E:\sx_v160_work\logs\merge1_884d4d4.txt` (11 failed) and
`ifix\redgreen\red_baseline_884d4d4.txt`; green: `ifix\redgreen\t06_green.txt` (518 passed over the teaching files).

## 2. A08 MOVER (OWN-160-16)

See the addendum in `WS_AGREE_NOTES.md` (pinned variant, calibration, shipped behaviour). Summary: the MOVER (Zou 2013,
Stat Methods Med Res 22(6):630-642; Zou & Donner 2008) on the unchanged Bland & Altman (2007) true-value-varies
estimates, predeclared in `tests/fixtures/v160/PF110_icc_ba/mc/PROTOCOL.md` amendment 2 and committed (c0d215a)
before the code and the run. MC-A08-MOVER (design identical to MC-A08-FULL, R = 2000, one R process, pinned source
snapshot of 7c39fc7, resumable driver `mc_mover.py`): upper 0.9530 (z +0.62), lower 0.9560 (z +1.23), 0 withheld ->
**PASS**. MOVER is the default (`interval = "mover"`); the cluster bootstrap stays selectable with flag
`a08.ci.bootstrap_uncalibrated`; true_constant / LMM: interval withheld (`a08.mover.unverified_method`); no
replicates: `a08.mover.undefined`. Lesson method.A08 v2 (status supported), references `zou_2013`, `zou_donner_2008`,
capability text, education code (MOVER branch, fresh-R CF 1e-10).
Tests: `tests/test_v160_ifix_a08.py` (12: numpy oracle unbalanced, conf / level, Zou balanced formulation, boundary
exact chi-square, undefined, withheld methods, labelled bootstrap, flag texts, fresh-R education code, MC re-scoring
from the committed raw CSV tied to the shipped default). Red: `ifix\redgreen\red_baseline_884d4d4.txt` (9 failed).
**Workstream test adjusted:** `tests/test_v160_agree.py::test_A08_cluster_bootstrap_bootfix` now passes
`interval = "cluster_bootstrap"` explicitly (assertions unchanged) because the owner decision changed the default.

## 3. Historical binding of tests/test_v151_docs.py

`docs/v1.6.0/HISTORICAL_TEST_BINDING.md` (precedent `docs/v1.5.1/HISTORICAL_TEST_BINDING.md`). `tests/v160_binding.py`
computes `on_v151_build()` (src_digest == cb880f61…4542, build 2d8f5fd). Bound (declared skips elsewhere, unchanged
bodies): `tests/test_v151_docs.py::test_V151_docs_registers_are_reproducible`,
`::test_V151_docs_src_digest_is_the_candidate_build`,
`::test_V151_docs_capability_register_has_every_live_id_and_carries_v150`, and the v1.5.1 counterpart
`tests/test_v150_docs.py::test_V151_docs_v150_registers_are_history_not_regenerated` (true only on the v1.5.1 tree).
Fail-closed counterparts `tests/test_v160_ifix_docs.py` (4). Verified on a tree of records commit e475285 (last
dev/v160 commit before the first v1.6.0 source change): 38 passed, 6 skipped (the bound tests RAN and passed;
`ifix\redgreen\rec151_binding.txt/.xml`); on this branch 38 passed, 6 declared skips; before: 4 failed (`docs_red.txt`).

## 4. D01 factor_score derived variables; F03 pairwise opt-out

**Contract.** `core/factor_scores.py` (docstring): from a STORED `fa_efa` result with scores
(values.supplement.factor.scores), never refitted: score_j = Σ_i W[i,j] (x_i − centre_i) / scale_i with the stored
weights and TRAINING means / SDs; rows with a missing item NA (F08 rule). Op `factor_score` in `core/derive.py`
(closed list) with params {solution (schema `sx-factor-solution/1`: result_id, method, items, factors, centre, scale,
weights), solution_digest (SHA-256 of canonical JSON), factor}; validation recomputes the digest; creation also
requires the stored scores to be reproduced on the stored rows (rel 1e-10). The lineage node stores the params (solution
id + digest = provenance). R twin `sx_factor_score` (codegen; emitted only when such a variable exists, all other
scripts byte-identical). Refusal ids (new, `extensions/ws_ifix.py`): `d01.derive.factor_solution_mismatch`,
`d01.derive.factor_scores_unavailable`. GUI: Factor Analysis > 4 EFA: "Save factor scores as variables…" (enabled for
an EFA result with scores; name per factor, ConfirmDeriveDialog preview, confirmation recorded, project-switch guard);
the generic Derive dialog does not offer the op.
**Pairwise opt-out.** `AnalysisSpec.pairwise_when = (option, value)` (default None: unchanged). When the request declares
it, the shared per-variable checks use each variable's own available rows. Set for fa_matrix / fa_pca / fa_retention /
fa_efa with `("matrix", "pearson_pairwise")`; the spec's `_matrix_check` keeps the per-pair n >= 3 and constant rules.
**Tests.** `tests/test_v160_ifix_d01.py` (10): numpy oracle (W = R^-1 P Φ from the stored pattern / Φ, training
means / SDs) and the stored scores; lineage node; R twin == Python; refusals (edited digest, unknown factor, changed
data, scores none, PCA); digest canonical / sensitive; GUI; pairwise: flag declared only for the 4 specs, listwise still
refused, pairwise with no complete row runs and equals numpy pairwise r (rel 1e-10). Red: collection error on 884d4d4
(`d01_red_baseline_884d4d4.txt`) and `pairwise_red_baseline.txt` (REFUSED: "x1 has no non-missing values"); green
`d01_green.txt`, `pairwise_green.txt`.
**Workstream test superseded:** `tests/test_v160_efa_pf111.py::test_F03_pairwise_matrix_per_pair_n_and_pd_check_cf`
asserted the documented limitation (`pytest.raises(AnalysisInputError)` on the no-complete-row fixture); now that
fixture must run and match the oracle's pairwise matrix and per-pair n (the rest of the test unchanged).

## 5. Registry / teaching integration

- **Roster:** 22 ids declared outside the roster appended via `docs/v1.6.0/binding/gen/roster_b.py` (workstream column
  `INT`; prefix of the CSV byte-identical; 632 -> 654 rows); `CONTRACTS.md` / `WS_BIND_NOTES.md` counts + addendum.
  Using `INT` keeps every workstream test that filters its own letter valid (C, D, E, A).
- **Learn about this:** `teaching_library/render.py` `_mixed_structured_routes` for `mixed_structured` (workspace
  model or Analysis Builder options) and `mixed_struct_compare`: family first (Gaussian -> L02, GLMM -> L04;
  approximation only for non-Gaussian), engine / method / inference, structure, offset. Every other new kind already
  reached its lesson through the registry branch (tested for all 22 kinds).
- **Stale lessons (versioned in place, v1.5.1 precedent: version + 1, reviewed 2026-12-15, historical sentence kept
  and qualified "not in StatExplore 1.5; available from 1.6: …"):** method.C52, C43, C44, C48,
  unsupported.reliability_efa (status generic: every topic now available except CFA / SEM),
  unsupported.advanced_multilevel (still unsupported for within/between models and mixed-model power, which workstreams
  F / H have not merged); glossary ICC / omega / kappa definitions and exercise groupD feedback (existing 1.6 glossary
  pattern). Read-time notice: the generic "unsupported" notice now says "this StatExplore release" (was "1.5") and names
  the lesson's update note; conditional non-MI lessons get a neutral conditional notice (was MI-specific text).
- **writer.TESTED:** GLMMadaptive 0.9-9 (additions lock), GPArotation, mvtnorm (v1.6.0 edu routes). Inherited
  `tests/test_v150_rcode_static.py::test_R05_tested_package_versions_match_the_pinned_library` now also reads
  `r/packages_v160_additions.lock.json` (v1.5 lock still checked first and unchanged).
- **SIM ids:** allocation table in `EXTENDING.md` (SIM12 rel, SIM13 agree, SIM14 mixed, SIM15 efa, SIM16 long, SIM17
  power reserved).
- **Tests:** `tests/test_v160_ifix_registry.py` (16). Red on 884d4d4: 15 failed (`t5_red_baseline_884d4d4.txt`).

## 6. Merged-tree selection

`E:\sx_v160_work\runifix.bat` = `runmerge1.bat` with this worktree's paths plus the five `test_v160_ifix_*` files and
`test_v151_docs.py` / `test_v150_docs.py`, run on 52de1da (no edit during the run): **2348 passed, 8 skipped, 0
failed** in 15:51 (`E:\sx_v160_work\logs\ifix_run.txt`, JUnit `ifix_run.xml`: 2356 tests, 0 failures, 0 errors). Was
2192 passed / 11 failed on 884d4d4 (merge1). Skips (all declared): the privacy-gate test without the private identity
file, `test_v150_rcode_routes::test_R04_MI_plan_code_fits_per_imputation_and_pools_by_rubin` (V150-REV-06 superseded),
the two v1.5.0-bound and the four v1.5.1-bound docs tests (section 3).

## Files touched outside new files (merge risk for F, G, H)

`analysis/framework.py` (AnalysisSpec.pairwise_when + 8 lines in validate), `analysis/factor.py` (4 spec kwargs),
`analysis/agreement.py` / `agreement_r.py` (A08 option + R), `core/derive.py` (op), `rbridge/codegen.py` (twin),
`gui/derive_dialogs.py` (1 line), `gui/pages/factor.py` (button), `export/edu_code_routes/agreement.py`, `writer.py`
(TESTED), `extensions/ws_agreement.py` (3 flags), `teaching_library/{datasets,examples}.py` (append hooks),
`render.py`, lessons C43/C44/C48/C52/A08/unsupported.*, glossary.json, exercises/groupD.json, references/agreement.json,
data/examples_expected.json, manifest.json (regenerate at merge), docs/v1.6.0/binding gen + CSV, CONTRACTS.md,
WS_BIND_NOTES.md, EXTENDING.md, WS_AGREE_NOTES.md; tests: test_v150_teach_examples.py, test_v151_docs.py,
test_v150_docs.py, test_v150_rcode_static.py, test_v160_agree.py, test_v160_efa_pf111.py.
**F / H merge:** when within/between models (F) or mixed-model power (H) land, update
`unsupported.advanced_multilevel` (and C48) again and register SIM16 / SIM17 as allocated.

## Residual limitations / open items

- **Pre-existing, outside this selection (integrator):** `tests/test_a5_teach.py::test_EXT_A4_08_every_level_and_style_renders_for_every_analysis_kind`
  fails on 884d4d4 too (its WIDE_SLOTS / LONG_SLOTS inventory must equal BY_KEY; every v1.6.0 key is missing) — needs a
  superseded-test disposition like T06 (not named in this brief; not changed).
- Flake seen once: `tests/test_v160_efa_teach.py::test_T03_F_worked_example_matches_app[ex.F02]` -> "R error: unable to
  start png() device" under machine load (other agents' R processes); passed on rerun (6/6) and in the full selection.

- `gen/xwalk.py` / `gen/pkgs.py` write to the bind worktree's absolute paths (ran once by mistake; output identical,
  bind worktree clean). Should be made relative like make.py.
- A08 MOVER uses a Satterthwaite-type approximation for MSB with unequal replicates (calibrated on the MC-A08-FULL
  design only, 24 subjects, 1-4 replicates); true_constant / LMM ship without an interval by default.
- The factor-score derived variable is computed for every row with complete items (including rows outside the
  solution's sample, e.g. after a filter change), with the frozen training weights; the binding check covers the
  solution's own rows.
- Proposed kit / PF: PF127 registry as a PF v0.18.0 campaign; MC-A08-MOVER raw evidence into PF110; kit GUI case
  "Save factor scores as variables" (confirmation + lineage) and "Agreement: repeated BA with MOVER interval".

## Round 2 (2026-12-15, after the merges of F long, H power and ifix; dev/v160 09a7bc5 merged fast-forward)

Broad merged-tree run `E:\sx_v160_work\logs\merge2.txt`: 8 failed / 2841 passed. Fixes (commit 6e119a1):
1. **Roster** (`gen/roster_b.py`, workstream `INT`, appended, prefix byte-identical): +16 ids of F (`l06.wb.inconsistent`,
   `l06.wb.conditional`, `l07.time.undeclared`, `l08.resid.*` (4), `l08.df.unavailable`, `l08.nonlinear.reml_unverified`,
   `l08.option.unsupported`) and H (`p01.known_cov_family`, `p03.capacity_exceeded`, `p06.excess_failures`,
   `p06.partial_result`, `p06.resume_mismatch`, `p06.too_many_processes`); 670 rows; CONTRACTS / WS_BIND_NOTES counts.
   **Lesson routing:** `render._mixed_longitudinal_routes` for Longitudinal Growth & Covariance workspace results
   (component first: wb / Mundlak -> method.L06, growth form -> L07, residual structure / nonlinear -> L08, then the
   structured family routes); Analysis Builder `mixed_longitudinal` results already reached L07 / L08. Power results are
   not stored project results and have no typed kind (WS_POWER_NOTES 4), so no result routing is needed.
   Tests: `test_v160_ifix_registry.py::test_INT_every_declared_refusal_id_is_a_roster_row`,
   `::test_INT_every_new_kind_reaches_its_lesson`, `::test_INT_mixed_longitudinal_workspace_routes_by_component[*]`.
2. **PF127 registry:** datasets ds.typing_wb, ds.hip_mobility, ds.bp_visits (F) and ds.pilot_wards, ds.pilot_scale (H);
   references PF127_long_teaching (key_map ex.L06-08 -> app ids ex.W06-08, documented in that fixture) and
   PF127_power_teaching (ex.SP01 / SP04). Fresh `Rscript --vanilla` reruns of both references reproduced the committed
   outputs byte for byte (registry README).
3. `tests/test_v160_power_teach.py::test_T03_glossary_terms_and_library_files_registered`: the 7 power terms are looked
   up by name (present once, contiguous, in order; their `see` lessons checked) instead of "the last 7 entries".
4. `tests/test_v150_docs.py::test_T02_docs_method_coverage_has_every_matrix_row_and_the_live_code_status` (v1.5.0
   records): **root cause fixed, not bound.** H's education routes cited the v1.6.0 requirement ids P01-P06 as
   `method_ids`, which in the v1.5 coverage matrix (06) are different methods (P01 = one-sample t power), so the
   published v1.5 status of P01 saw an ILLUSTRATIVE_TEMPLATE route. The power routes now cite `v1.6:P01` ...
   (`export/edu_code_routes/power.py`); `tests/test_v160_power_educode.py` line 66 updated accordingly; new guard
   `test_v160_ifix_registry.py::test_INT_v160_edu_routes_do_not_reuse_v15_coverage_method_ids`. No other extension route
   reuses a v1.5 coverage id.
5. **EXT-A4-08 supersession (INT-160-02 pattern):** `tests/test_a5_teach.py::test_EXT_A4_08_every_level_and_style_renders_
   for_every_analysis_kind` keeps its slot inventory as the historical check of the inherited (non-extension) keys;
   replacement `tests/test_v160_ifix_report.py::test_EXT_A4_08_v160_every_level_and_style_renders_for_every_v160_kind[*]`
   runs EVERY v1.6.0 key (23, none excluded) through its production route on its PF127 worked example and requires every
   level x style with all report sections non-empty and no None / nan (24 passed).
Also: `unsupported.advanced_multilevel` (status generic: every topic now available, L02 / L04 / L06 / P01 / P06) and
`method.C48` (L06, P01 / P06 added) updated within the same unpublished v1.6.0 revision (version stays 2); SIM16 (long)
and SIM17 (power) filled in the EXTENDING.md allocation table and the uniqueness test now requires every hooked SIM id
to be in the table and vice versa; `gen/xwalk.py` / `gen/pkgs.py` read and write relative to the worktree (regenerated
byte-identical).

**Round 2 result:** `E:\sx_v160_work\runifix2.bat` (= `runmerge2.bat` with this worktree's paths +
`test_v160_ifix_report.py`) on 6e119a1: **2891 passed, 8 skipped, 0 failed** in 26:25 (`logs\ifix_run2.txt`, JUnit
`ifix_run2.xml`: 2899 tests, 0 failures, 0 errors). Skips are the same 8 declared ones as round 1. Red: `logs\merge2.txt`
(8 failed). Remaining for the next round: workstreams G (med), I (mi), V (amd) - their ids, datasets / examples and
kinds will need the same registry / routing / EXT-A4-08 coverage (the tests fail closed when a new key, id or dataset is
not registered).

## Round 3 (2026-12-15, ws `ifix3`; branch `v16/ifix3` from dev/v160 aa8e211, all feature workstreams merged)

Baseline (`E:\sx_v160_work\logs\merge3_46def8d.txt`, before the MI merge): 6 failed (registry 2, teach 3, test_a6_gui
fit [1093-614-1.25]). Red / green evidence: `E:\sx_v160_work\ifix3\redgreen\`. New tests: `tests/test_v160_ifix_round3.py`
(32; named `ifix_round3` so the kit's FQ160 stage rule maps it to stage v160_ifix). Owner decisions applied: OWN-160-09, -10, -17, -18, -19.

| Task | Status | Commit |
|---|---|---|
| 1 roster ids (med 14, amd 5, mi 14), MI lesson routing, PF127 med, AMD worked example | DONE | 03463e7, 4470af9 |
| 2 test_a6_gui fit 1093 x 614 @ 1.25 | DONE (Mlmed page) | 01fa50d |
| 3 typed 0.12 records of amd_structured_search / _validation; MI 1.1 kit note | DONE | 0238e0b |
| 4 OWN-160-17 / -18 / -19 | DONE | 10352ac, a99c94e |
| 5 v1.6.0 capability register generator + test (v1.5.1 test already bound) | DONE | e87bada |
| 6 stale inherited texts (MI09, AMD deferrals, 7 other lessons, MI-R19 text) | DONE | 230d1c5 |
| 7 broad runner | see "Round 3 result" | |
| J1 `agree_ba_repeated` typed record ("non-numeric value 'interval_method'") | DONE | 7c0f0dc (after merge c194497) |
| J2 readable growth-basis term labels (mixed_longitudinal) | DONE | 7c0f0dc |
| K2 typed records of Structured Mixed / Longitudinal PAGE fits (kit W16.mixed.typed / W16.long.typed) | DONE | 1d9b31a (after merge ab272e3) |

### 1. Registration, routing, PF127
- **Roster:** `gen/roster_b.py` round-3 block (workstream `INT`, appended; CSV prefix byte-identical): 33 rows = WS_MED 14
  (`m01.no_within_variance`, `m01.random_slopes.{design,unverified,bootstrap}`, `m03.{few_clusters,collinear_paths,
  mc_joint_unavailable}`, `m04.{concurrent,moderator_level,modmed_random,mc_cov_unavailable,unstable_bootstrap}`,
  `m05.{uncentred_level1,moderator_values}`; flags = I, the rest REFUSE_WITH_REASON), WS_AMD item 1 (5), WS_MI new ids
  (14: `i02.score.definition`, `i03.{level2_inconsistent,cluster_invalid,method_level}`, `i04.pool.{unsupported_model,
  imputation_design}`, `i05.pool.calibration_failed`, `i07.contrast.{invalid_spec,unknown_term,basis,route}`,
  `i07.joint.{invalid,rank_deficient,d2_quasi}`). 703 rows, 281 distinct ids (CONTRACTS.md, WS_BIND_NOTES addendum 3).
  `tests/test_v160_ifix_registry.py`: `INT_IDS_R3`, counts 71 INT / 703 rows.
- **Learn about this:** mlmed kinds already reached method.M01 / M05 (KIND_LESSON extended). New: MI pooled records of
  the v1.6.0 routes (recorded production key: `mixed_lmm` / `mixed_glmm` (route id MI-R12 / MI-R13) -> mi.MI18,
  `mi_alpha` / `mi_icc1` / `mi_vc_oneway` / `mi_efa` / `mi_survey_glm` -> mi.MI18, any spec with a `custom` block ->
  mi.MI16) now list the v1.6.0 lesson first (`render._mi_v160_routes`); inherited records route unchanged. The two
  AMD kinds route to method.V01 / V02 (render branch of workstream V; now asserted with their stored specs).
  Tests `::test_INT3_mi_v160_pooled_records_reach_the_v160_lessons_first[*]` (red `mi_routing_red_aa8e211.txt`),
  `::test_INT3_mi_inherited_pooled_record_routes_unchanged`.
- **PF127:** datasets ds.ward_strain / ds.overtime_support and reference PF127_med_teaching (ex.M01, ex.M05) registered;
  a fresh `Rscript --vanilla` run reproduced the committed output byte for byte (SHA-256 de71953c…). MI worked examples:
  not added (MI flows are not registry analyses; the registry test does not require them; WS_MI_NOTES T01-T04).
- **AMD worked example ex.V01** (lesson method.V01, `teaching_library/examples_amd.py`): growth roster on ds.hip_mobility
  (linear / piecewise knot 4 x random intercept / + correlated slope, ML, AIC) through `discovery.amd16.run_search`
  (surface "mixed", dispatched by id like ex.W06). Independent native-R reference `tests/fixtures/v160/PF127_amd_teaching/
  examples_reference.R` (four lme4 formulas written from the definitions, bobyqa rhoend 1e-12) run BEFORE the app;
  tolerance relative 1e-6 (objective tier; k, n, selected index exact) declared before the app run; two fresh runs
  identical (8c033a5d…). Selected: candidate 4 (piecewise + random slope), dAIC 36.3. Inherited
  `test_v150_teach_examples.py::test_T06_V15_PF14_worked_example_matches_native_R[ex.V01]` passes;
  `::test_INT3_amd_worked_example_registered_with_the_independent_reference`.

### 2. Window fit at 1093 x 614 @ 1.25
Cause: the merged Multilevel Mediation & Moderation page (minimum width 806 = settings column 420 + PathDiagram minimum
360 + frames) pushed the window to 1100 px. PathDiagram minimum width 360 -> 320 (the drawing scales with the width;
the a / b labels are now drawn beside the M box so they never overlap it at the minimum width; screenshots
`redgreen\pathdiagram_320.png` / `_360.png`). Widest page now the Visualization Studio (776); window 1093. Test
unchanged: `tests/test_a6_gui.py::test_ext_a5_05_every_page_fits_and_results_keep_their_width[1093-614-1.25]` green
(`redgreen\a6_fit_green.txt`, 25 passed with test_v160_med_gui); red = baseline log.

### 3. Typed 0.12 records of the Structured Model Discovery kinds
- `core/typed_result.py`: `TypedKind(capability=..., request_keys=...)` for WORKSPACE kinds (no Analysis Builder spec,
  hence no core.registry row: the registry / builder parity of the inherited kinds is kept). The record uses that
  Capability; the request identity (test ID) includes the stored inputs named by `request_keys` (search: spec;
  validation: spec + models). Inherited kinds and every other 0.12 kind: unchanged code path.
- `discovery/amd16_typed.py`: capabilities V01 / V02 (IMPLEMENTED_UNVERIFIED, no operations) and the record bodies from
  the stored numeric payloads (roster: logLik / k / AIC / BIC / n / status / refusal per candidate, ranking, counts,
  rows digest; validation: per-part and pooled metrics (NaN -> None), partition digest, seed, counts, failed parts).
  Registered by `extensions/ws_amd.py` TYPED_KINDS.
- `discovery/amd16.search_provenance`: the search result now carries `analysis_provenance` built from its candidates'
  own provenance when every fitted candidate analysed the identical synchronized data (content / view / input SHA-256 /
  load script); `script_sha256` = SHA-256 of the search result's recorded script (the candidates' scripts in roster
  order), candidate fingerprints listed. Otherwise no provenance (no test ID, the result stays untyped and says so).
  The validation result already had provenance (session.run).
- Tests: `::test_INT3_V01_V02_typed_kinds_are_workspace_kinds_outside_the_builder_registry`,
  `::test_INT3_V01_search_typed_record_012_native_values_verified_and_tamper_refused` (PF125 native lme4 reference:
  logLik OBJ 1e-6, k exact, AIC / BIC 2e-6, ranking = native argmin; verify_stored; edited AIC refused; another rule ->
  another test ID and the stored record refused as stale; no provenance -> no record),
  `::test_INT3_V02_validation_typed_record_012_verified_and_tamper_refused` (pooled RMSE recomputed from the stored
  predictions and the CSV, 1e-12; tamper / other seed refused). Red `amd_typed_red_aa8e211.txt` (3 failed), green
  `amd_typed_green.txt`. Inherited typed suites (test_w1_03_typed, test_w1_02_typed_more, med / rel typed) pass.
- **Kit / ATA note (MI pooled schema `sx-mi-pooled-result/1.1`):** records with a `custom` block (I07) and every I02-I08
  record are schema 1.1; specs without custom content still write 1.0 byte-identically. A v1.5.1 reader refuses 1.1
  ("preserved, not interpreted"). The kit / ATA adapter needs a 1.1 reader entry: read `custom.contrasts`,
  `custom.joint_tests`, `custom.margin_decisions`, `custom.identities`, the I04 fields (`route_id` MI-R12 / MI-R13 with
  `production_key` mixed_lmm / mixed_glmm, `df_com` "Inf", `notes`), I05 (`terms` with `scale`, back-transformed
  `ratio`), I06 (`I06.efa.*` route ids), I08 (`mi.route.r14.refused` while the gate is FAIL); no inherited 1.0 shape
  changed (WS_MI_NOTES 7 / 12). Proposed kit check: a 1.1 record round trip (read, verify, refuse in a v1.5.1 reader).
  For the typed 0.12 AMD records: an ATA case per kind (record present at fit, verify_stored, tamper refused).

### 4. Owner decisions
- **OWN-160-17:** `mi/pooled_mixed.REFUSED_MODELS` (mmrm, gee) -> `i04.pool.unsupported_model` with detail naming the
  model and OWN-160-17; `validate()` refuses an MMRM / residual-covariance StructuredModel explicitly (was reaching
  "exactly one grouping factor"). GUI: the Pooled mixed model family list shows "MMRM (residual covariance) - not
  available after MI" and "GEE (marginal model) - not available after MI"; Run shows "Unavailable: <reason>: <detail>.
  Supported alternative: use the LMM / GLMM route with a two-level imputation, or the complete-case analysis in the
  mixed-model workspace [i04.pool.unsupported_model]" before any set check or fit. Tests
  `::test_OWN_160_17_I04_mmrm_gee_pooling_is_a_typed_refusal_with_lmm_glmm_alternative`,
  `::test_OWN_160_17_gui_shows_the_typed_refusal[mmrm|gee]`; red `own17_red_0238e0b.txt` (3 failed).
- **OWN-160-18:** single authority `core/known_properties.py` (4 ids, one disclosure text each) ->
  result notes: rel_alpha "Reliability coefficients" table notes (spec finalize), fa_efa "Factor correlations (Phi)"
  notes (oblique only), simulation messages of every GEE design (`design/simulate.run`), pooled-record notes of every
  I04 model with a random slope; lessons (limitations): method.R01, method.F07, method.P01 (the P02 GEE route is taught
  there), mi.MI18; document `docs/v1.6.0/KNOWN_ESTIMATOR_PROPERTIES.md` (evidence paths per property). No tolerance /
  band / seed changed. Tests `::test_OWN_160_18_*` (3; adverse controls: varimax has no Phi note, a non-GEE design and a
  random-intercept pooled model carry no note).
- **OWN-160-19:** with consented smoothing the KMO refusal detail, the check message and the EFA `f02.efa.non_pd` detail
  now say "the consented smoothing is a sensitivity display only (owner decision OWN-160-19): KMO, Bartlett and factor
  extraction are never computed on the smoothed matrix ..." (the smoothed run used to say "Nothing was smoothed." and the
  alternative told the user to consent to smoothing). Emitted only into scripts that request consented smoothing: every
  other fa_matrix / fa_efa script is byte-identical (checked; both changed scripts parsed in R). `f02.efa.non_pd`
  alternative reworded. Test `::test_OWN_160_19_smoothed_matrix_downstream_refusals_state_sensitivity_only`; red
  `own18_19_red_10352ac.txt` (4 failed with OWN-160-18).

### 5. Capability register v1.6.0
`test_v151_docs.py::test_V151_docs_capability_register_has_every_live_id_and_carries_v150` was already bound (round 1).
New generator `docs/v1.6.0/make_capability_register.py` -> `docs/v1.6.0/capability_register_v1.6.0.csv` (652 rows:
299 carried v1.5.1 rows, 263 v1.6.0 refusal / flag ids, 27 capabilities incl. the 2 AMD workspace kinds, 32 extension
education routes, 25 mi_pool rows, 3 UI ids, 2 MI capabilities, 1 new NOT_AVAILABLE route). Roster disposition per id
(refusal / flag) or per family (capabilities); no G0-G6 claims. Test
`::test_V160_capability_register_is_generated_and_has_every_live_id` (bytes = generator output; live ids recomputed
independently; dispositions recomputed from the roster; v1.5.1 rows carried; adverse control). HISTORICAL_TEST_BINDING
section added.

### 6. Stale inherited texts (versioned, v1.5.1 precedent: version + 1, reviewed 2026-12-15, history kept and qualified)
mi.MI09 v3 (update sentence: MI-R12 / MI-R13 for lme4 models via I04, MMRM / GEE refused OWN-160-17, contrasts and
transformed / factor routes in mi.MI16 / mi.MI18; R14 / R15 / R16 remainder, R18-R20, R22 still refused),
concept.power_planning v2 (P01 / P06), concept.repeated_data v2 (L06, L02), crosscutting.VAL v2 and crosscutting.X09 v2
(CLMM / mmrm for new clusters in Structured Model Discovery, V02), method.C47 v2 (multilevel moderated mediation M01),
method.C49 v2 (L04), power.P12 v2 (P01). Inherited AMD deferral texts: `registry.AMD_VALIDATION_V160_NOTE` appended to
`amd_validation_deferred_text` (CLMM: new clusters, mmrm: new subjects in Structured Model Discovery; GLMM: refused
there too; survey unchanged; the inherited wording and the deferral set are unchanged) and the Validation panel note;
`mi.route.r19.refused` text points to V03 training-only MI. Tests `::test_INT3_stale_lessons_*[*]` (8),
`::test_INT3_inherited_amd_deferral_texts_point_to_structured_discovery`; red `stale_red_e87bada.txt` (9 failed).
Not changed (still true or not reachable): `mi.design.weights_clusters` (declared, never raised; part of the frozen
v1.5.1 capability text set), mi.MI12 (conditional lesson describing the v1.5 contract), mi.MI14 (MI-R15 still refused),
method.R02 "CFA v1.8", lessons stating intervals not in this release (still true).

### Extra items (coordinator, after the kit / integ2 merges)
- **J1:** the A08 MOVER change of round 1 added a text field `interval_method` (and a text `withheld` flag id) to the
  agreement payload; `agreement.typed_body` refused every text field it did not list. Both are now listed (record
  builds; numeric fields still checked). Test `::test_INT3_agree_ba_repeated_typed_record_builds_and_verifies` (ex.A08:
  record, verify_stored, edited label refused); red `a08_typed_red_c194497.txt`.
- **J2:** `long_basis.readable_tables(result, tfs)` replaces each `sx_B_<hash>(<var>)` in TEXT cells with the documented
  token text (`long_basis.text`, e.g. "(week − 4)₊", "ns2(week; knots 4)"); applied by the Analysis Builder spec
  (`finalize`) and `long_struct.run` (workspace). column_id / term_id (token codes) and numbers unchanged; the typed
  record does not carry the label. Test `::test_INT3_mixed_longitudinal_fixed_effects_show_readable_basis_terms` (ex.W07;
  no `sx_B_` in any table, label = `long_basis.text` of the stored token); red `long_terms_red_c194497.txt`.
- **K2:** page fits store `StructOptions` (diagnostics, plots, influence, vpc, contrasts, long, ...) as options; the 0.12
  path passed them to `registry.configured`, which refused them as undeclared. `TypedKind(presentation_options=...)`
  (core/typed_result.py): these keys (mixed_struct.PAGE_OPTIONS = every StructOptions field except conf) are left out of
  the CONFIGURATION check only, unless the spec declares them; they remain in the request identity (test ID); any other
  undeclared key is still refused. Used by mixed_structured and mixed_longitudinal. `tests/test_v160_kit_gui.py`: OPEN
  emptied (W16.mixed.typed / W16.long.typed must PASS). Test `::test_INT3_workspace_structured_results_get_typed_records
  [mixed_structured|mixed_longitudinal]`; red `w16_typed_red_ab272e3.txt` (the exact "undeclared option(s)" refusal).

- **Studio (follows J1):** with the A08 record now typed, `test_v160_integ2_studio.py::test_J_V_every_kind_drawn_or_refused_
  with_its_typed_reason` requires a Studio payload: `viz/typed_viz._agreement` gained an A08 branch (bias and limits of
  agreement with their stored interval rows, none when withheld; interval label = the stored `interval_method`).

### Files touched outside new files (merge risk)
`core/typed_result.py` (TypedKind fields, test_identity workspace keys, 0.12 capability source), `core/registry.py`
(AMD_VALIDATION_V160_NOTE), `discovery/amd16.py` (search_provenance), `extensions/ws_amd.py` (TYPED_KINDS),
`extensions/ws_efa.py` (f02.efa.non_pd alternative), `analysis/factor.py` (OWN-160-19 text, Phi finalize),
`analysis/reliability.py` (alpha finalize), `design/simulate.py` (GEE note), `mi/pooled_mixed.py`, `mi/amd_mi.py`,
`gui/pages/missing_data.py` (two family entries + refusal), `analysis/agreement.py` (typed text fields), `analysis/long_basis.py` / `long_struct.py` (labels, finalize, presentation options), `analysis/mixed_struct.py` (PAGE_OPTIONS), `viz/typed_viz.py` (A08 payload), `gui/pages/mlmed.py` (PathDiagram), `gui/widgets/
validation_panel.py`, `teaching_library/{render.py,examples.py,data/examples_expected.json,manifest.json}`, 13 lessons;
docs/v1.6.0/binding gen + CSV + CONTRACTS / WS_BIND_NOTES, HISTORICAL_TEST_BINDING.md; tests
`test_v160_ifix_registry.py` (own round-1 test: R3 ids, counts, KIND_LESSON), `test_v160_kit_gui.py` (OPEN emptied, as instructed); runner `E:\sx_v160_work\runifix3.bat`.

### Open issues / for the integrator
- `tests/test_v160_kit_fq160.py::test_F160_stage_rules_new_and_inherited` fails on dev/v160 itself since the integ2
  merge: the kit's predeclared FQ160 stage rule (`tools/fq160/f160_rules.WS160`) has no `integ2` workstream, so the six
  `tests/test_v160_integ2_*.py` files fall into `v160_other`. Adding `integ2` also needs the synthetic tree of
  `::test_F160_roster_freeze_and_suite_of_record` (an empty stage is refused): kit-owned, not changed here.
- Flaky on this shared machine (not caused here): `tests/test_v160_power_engine.py::test_P06_cancel_partial_not_final_
  and_no_stray_r` counts every Rscript.exe; the stray pid in the failing runs was another agent's kit ATA worker
  (`E:\sx_v160_work\kit\ata\emu160\...Rscript.exe`, evidence `redgreen\P06_stray_is_kit_ata_rscript.txt`); passes
  when no other job starts R. `tests/test_v160_mi_factor.py::test_I06_pooled_inference_gated_by_calibration_and_invalid_
  bootstrap` failed once in the first broad run (invalid-bootstrap counts) and passed alone (3/3) and in the second run.
- OWN-160-10 says 7 of the 11 v1.5.1 NOT_AVAILABLE education-code routes are added in v1.6.0; in this tree all 11 are
  still NOT_AVAILABLE (capability register: every carried `edu.*` row live_status NOT_AVAILABLE). Not in this scope.
- Final records: list the four P4 properties (release notes, defect register) from KNOWN_ESTIMATOR_PROPERTIES.md; list
  OWN-160-17 (I04 MMRM / GEE) and OWN-160-09 refusals (m01.random_slopes.unverified, v02.validation.glmm.uncalibrated,
  i05.pool.calibration_failed, i06.efa.pooled_inference, mi.route.r14.refused) with their evidence.
- Proposed kit / PF: PF127_amd_teaching as part of the PF127 campaign; kit GUI checks "MI pooled mixed model: MMRM /
  GEE refusal line" and "consented smoothing: sensitivity-only refusal text"; MI 1.1 reader (section 3).

### Round 3 result
`E:\sx_v160_work\runifix3.bat` (file list regenerated from this tree: all 92 `tests/test_v160_*.py` + 20 inherited
files, `E:\sx_v160_work\ifix3\runifix3_files.txt`) on fd24a8c (dev/v160 2353c13 + kit round 2 merged):
**3548 passed, 11 skipped, 1 failed** in 29:45 (`E:\sx_v160_work\logs\ifix3.txt`, JUnit `ifix3.xml`: 3560 tests,
1 failure, 0 errors). The failure is `tests/test_v160_kit_fq160.py::test_F160_stage_rules_new_and_inherited`: the six
`test_v160_integ2_*.py` files have no FQ160 stage (open issue above; present on dev/v160 since the integ2 merge, not
caused here). Skips: the 8 declared skips of rounds 1-2 + 3 declared privacy-gate skips (SX_OWN16014_PARENTS) of the
merged kit / infra2 tests. Earlier runs: 230d1c5 (before the merges) 3277 passed / 2 failed (P06 stray R = another
agent's kit ATA worker; I06 once, passed alone), `logs\ifix3_run1_230d1c5.txt`; 1d9b31a 3547 passed / 2 failed (the
stage rule above + the integ2 Studio A08 check, fixed in fd24a8c), `logs\ifix3_run2_1d9b31a.txt`.
