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
