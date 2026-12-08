# Pre-beta workstream VAL — owner decision 42A-02 (AMD validation scope deferral)

Branch `pb/val` (base b30350d). Tests: `tests/test_pb_val.py` (every name starts `test_42a_02_`). Statuses use the
directive's vocabulary; nothing here is a formal closure. **The deferral is a scope decision, not pass evidence.**

## 42A-02 — fixed pending verification

### What changed

| File | Change |
|---|---|
| `src/statexplore/core/registry.py` | New single source of the AMD validation scope: `AMD_VALIDATION_FAMILIES` (eligible run families), `AMD_VALIDATION_DEFERRED` (4 stable ids -> what is deferred), `AMD_VALIDATION_DEFERRAL` ("owner scope decision 42A-02"), `amd_validation_deferred_text(id)` (stable user text; unknown id -> `RegistryError`). `REGISTRY_VERSION` NOT bumped (integrator decision; it is written into typed records). |
| `src/statexplore/discovery/validate.py` | `SUPPORTED_FAMILIES` now read from the registry (same set). `VALIDATION_CAPABILITIES` texts of the 4 deferred ids = registry text + specific reason. New `deferred(run, cfg)`, `declares_survey(run)`, `_mmrm_structures(run, cfg)`, `deferral_notes(record, run)`. `refusals()` and `feasibility()` use `deferred()`; feasibility problems read `"[<id>] <stable text>"`. `GRAMMAR` / record layout unchanged. |
| `src/statexplore/analysis/validation.py` (Validation & Uncertainty workspace) | `ValidationInputError` gains `.capabilities` (backwards compatible). New `_refuse_deferred(run)` called at the start of `stability`, single-level `procedure_cv` and `procedure_cv_longitudinal` (replaces the old mmrm message there); same ids / text as the panel; raised before any R call. |
| `src/statexplore/gui/widgets/validation_panel.py` | (localized, 3 spots) a permanent hint label `deferred_note` listing the deferred configurations with ids; `refresh()` sets Run / Preview tooltips to the stable reason (cleared otherwise); `_show()` appends `deferral_notes` (display only) for a stored record of a now-deferred configuration. `start()` / `_done()` untouched (ISO may edit them). |

Stable capability ids (reused, unchanged): `amd.validation.family.glmm`, `amd.validation.family.clmm`,
`amd.validation.mmrm`, `amd.validation.survey`. Text pattern (all four): *"AMD validation of <what> is deferred from
v1.4 (owner scope decision 42A-02): it is not qualified in this release. This is a scope deferral, not a verified result
and not a failed test; nothing is split or fitted, and no other model or target is validated in its place. Reason:
<specific>."*

### Deferred scope (exact)

| Configuration | Id | Where refused |
|---|---|---|
| Binary GLMM (`glmer_ri` / `glmer_rs`; run.family `glmm`), any target / mode / procedure | `amd.validation.family.glmm` | AMD panel + API (`refusals`, `feasibility`, `ValidationRunner`), workspace stability / procedure CV |
| Ordinal CLMM (`clmm_ri` / `clmm_rs`; run.family `clmm`) | `amd.validation.family.clmm` | same |
| mmrm, workflow A (`structure` = `mmrm_us/cs/ar1`) | `amd.validation.mmrm` | same |
| mmrm, workflow B: whole pipeline whose compared structures include an mmrm structure; or fixed candidate whose structure is mmrm | `amd.validation.mmrm` | AMD panel + API (workspace never offered workflow B) — **NEW refusal, see "Affected configurations"** |
| Any search that declares a survey design / weights (`settings.survey`, `design == "survey"`, `weights`) | `amd.validation.survey` | same. No shipped AMD route can create such a search (SearchSettings has no design field); the guard is tested with a real search carrying a declared design |

Still eligible (unchanged): Gaussian, binary, Poisson / NB2 / quasi-Poisson / Gamma (with exposure), ordinal,
multinomial (single-level); Gaussian LMM workflow A (lme4 / nlme) for participant / cluster / participant-in-cluster /
forecast / bootstrap; GEE; Gaussian workflow B without mmrm structures; a FIXED non-mmrm candidate of a workflow B search
that also compared mmrm structures (only that model is fitted). Fixed vs pipeline distinction unchanged. Other refusals
(AIC for quasi / Gamma / GEE / per-model samples, p rule for workflow B) unchanged.

### Tests (`tests/test_pb_val.py`)

| Test | Kind | What it shows |
|---|---|---|
| `test_42a_02_registry_is_the_single_source_of_scope_and_text` | pure | registry ids == the 4; eligible set == `SUPPORTED_FAMILIES`; every deferred capability text starts with the registry text and says scope deferral / not verified / nothing fitted / no substitution; non-deferred refusals keep their texts |
| `test_42a_02_refusal_matrix_defers_only_the_four_configurations` | pure | glmm, clmm, mmrm A, mmrm B pipeline, mmrm B fixed-mmrm, survey (2 forms) -> exactly their id; every eligible family, LMM A, GEE, workflow B without mmrm and a fixed `ri` candidate of a B search with mmrm -> not deferred |
| `test_42a_02_teaching_content_makes_no_deferred_validation_claim` | pure | teaching parity (below) |
| `test_42a_02_deferred_configurations_refused_through_the_real_api_nothing_fitted` | native R | real searches: GLMM via glmer (run.family glmm), CLMM, mmrm A, workflow B with mmrm, survey-declared search: feasibility problem `[id] ...scope deferral`, `ValidationRunner` raises `ValidationError` with the id, a counting R-session proxy sees 0 requests, no record stored; workspace `stability` / `procedure_cv` raise `ValidationInputError(capabilities=[id])` with 0 R requests (workflow B procedure CV keeps its inherited "Workflow B" refusal) |
| `test_42a_02_gui_deferred_configurations_disabled_with_reason_nothing_fitted` | GUI, real `set_project` | per deferred search: panel note lists the ids; Run and Preview disabled with the `[id]` reason tooltip; feasibility text shows it; a real mouse click on Run does nothing; calling `start()` directly (guard independent of button state) shows the stable refusal; `ValidationRunner.execute` never called, no record; Validation & Uncertainty page: real clicks on "Resampling stability" and "Full-procedure CV" show `[id]`; `_finish` (the only R entry) never called, no result added |
| `test_42a_02_single_level_families_still_validate[8 families]` | native R, positive | gaussian, binomial, poisson, nb2, quasipoisson, gamma, ordinal, multinomial: whole pipeline (holdout + 3-fold CV, p rule) and a fixed candidate both COMPLETE, right metric kind and finite metrics, verified roster + partition identity, search identities, no failed parts; fixed: every scored part's selected key == the requested candidate's key and the post-selection disclosure is shown; pipeline: keys are candidates of the same search |
| `test_42a_02_gaussian_fixed_candidate_predictions_equal_an_independent_training_refit` | native R | no model substitution: held-out predictions == statsmodels OLS of THAT formula on the training rows only (1e-8), test rows disjoint from training |
| `test_42a_02_grouped_and_time_gaussian_longitudinal_paths_still_validate[7]` | native R, positive | LMM participant, cluster, participant-in-cluster, forecast (time origin), bootstrap; GEE participant; workflow B (ri vs nlme_ri, AIC) — all eligible and COMPLETE; per part: no row overlap, no participant / cluster overlap for grouped targets, forecast training strictly earlier folds |
| `test_42a_02_historical_workflow_b_mmrm_records_still_open_with_provenance` | pure (fixture) | historical records (below) |
| `test_42a_02_gui_historical_record_opens_and_eligible_candidate_still_runs` | GUI + R | real `open_project` of the fixture: both stored records show with the partition identity and the historical-deferral note; pipeline refused with `[amd.validation.mmrm]` tooltip; switching to the fixed `ri` candidate re-enables Run (empty tooltip), a real click runs it to COMPLETE (selected `ri [#0]`, verified roster, no deferral note); stored records unchanged |

Red on the base code (run against an archive of b30350d with the same tests): 20 of 23 failed; the 3 that passed
(teaching scan, independent-refit check, LMM bootstrap case) do not depend on new code, as expected for positive
controls; the other positive controls fail on base only because they also call the new `deferral_notes`. Behavioural
reds (not just missing names): the
base feasibility text had no capability id; on base the workflow B + mmrm configuration was ACCEPTED and validated
(the fixture records were produced that way); the historical record showed no deferral note.

### Existing C-08 / REQ-05 tests rerun (safeguards on eligible paths)

`tests/test_a7_valid.py` + `tests/test_a6_val.py`: 112 passed (EXT-A4-21 strict identities / roster verification,
ordinal / multinomial metrics vs independent refits with fresh-R replay, exposure offsets, workspace roster
verification, refusal ids). Also rerun: `test_validation.py`, `test_v132.py`, `test_v133.py`, `test_v133_gui.py`, `test_w1_01_contracts.py` (175 passed, 6 skipped: inherited `mu exists only for the one-sample test`); `test_v134.py`, `test_v135.py`, `test_v136.py`, `test_v136_gui.py`, `test_a6_gui.py` (335 passed). Not rerun: `test_v140a1.py` (contains the 100k-row replay test, A7-P01 / PERF scope), `test_a5_screen.py`, `test_a5_integration.py`. C-08 items and their evidence:

- training-only selection / preprocessing: `roster.selection` / `roster.fit_outside_train` actual-roster checks
  (`test_a6_val.py::test_ext_a4_21_actual_roster_mutations_fail_on_their_own_checks`, workspace roster tests), leaky
  z-score / centred variables refused (`test_v133.py`, unchanged code), independent refit check above;
- group / time separation: `test_a7_valid.py::test_ext_a4_21_*` (unit overlap, chronology), the new longitudinal
  positive controls;
- sampling unit: bootstrap draws of the declared unit (`test_a6_val.py::test_ext_a4_21_bootstrap_*`, new
  `lmm_bootstrap` case);
- failure roster: `test_a6_val.py::test_ext_a4_21_failed_part_accounting`, `test_a7_valid.py::
  test_owner_decision_1_ordinal_pipeline_and_class_absence`;
- metrics and identities: `test_owner_decision_1_*`, `test_req_01_*`, `test_ext_a4_21_stored_record_*`;
- no survey without verified design: new survey negative controls (API + GUI).

No missing safeguard was found, so none was added beyond the tests above.

### Teaching parity — no change needed (established by test)

Teaching texts that mention validation are only `viz/teach.py` `TEXT["table_folds"]` / `["table_holdout"]` (Studio
cards for the workspace's cross-validation / holdout of single-level lm / glm models; never a deferred family). The
approved Teaching Library rev1 cards (`analysis/teaching_cards.py`, verbatim, frozen by SHA-256) and supplement S1
make no AMD validation claim; card C49 (non-Gaussian mixed) already says setting random effects to zero is not a
marginal prediction. `test_42a_02_teaching_content_makes_no_deferred_validation_claim` pins this. If the owner wants a
positive teaching statement of the deferral, it needs a library supplement (owner decision), not an edit of rev1 text.

## Item 4 — previously approved eligible configurations affected

How established: (a) git history of `SUPPORTED_FAMILIES` and the refusal conditions in `discovery/validate.py` from its
first commit 03bcbd0 (v1.3.3) through alpha.7; (b) `analysis/validation.py` history (75ec32d v1.2 introduced GLMM /
CLMM together with the workspace refusal; v1.3.2 ff7b4f3 refused mmrm and workflow B); (c) `docs/v1.3.3/
capability_matrix_v1.3.3.md` and `validation_methods.md`; (d) alpha.5 / alpha.6 / alpha.7 release notes and WS notes,
`capability_register_v1.4.0-alpha.7.csv` C-08 row, `requirements_traceability_v1.4.0-alpha.7.csv` REQ-05 / DEC-1;
(e) approved specs (Milestone C C-08 text, Acceptance Matrix C-08, consolidated scope plan); (f) a probe of the
alpha.7 code.

| Config | Contract / record reference | Before (alpha.7) | Consequence now | Owner resolution needed |
|---|---|---|---|---|
| GLMM (glmer) validation, all targets | v1.3.3 capability matrix "refused: marginal prediction needs integration"; alpha.6/7 notes "REFUSED" | refused since v1.3.3 (workspace since v1.2) | same refusal, now labelled 42A-02 deferral | no (never approved eligible) |
| CLMM validation | same | refused since v1.3.3 | same | no |
| mmrm validation, workflow A | v1.3.3 matrix "refused: no new-participant prediction implemented" | refused | same | no |
| Survey AMD validation | C-08 "No survey validation without verified design"; alpha.5-7 notes | impossible (AMD takes no design); id registered | same, plus an active guard | no |
| **Gaussian workflow B search comparing `mmrm_us` / `mmrm_cs` / `mmrm_ar1` with lme4 / nlme structures: AMD validation, whole pipeline (AIC; can select mmrm) or fixed mmrm candidate; any target / mode** | NOT in any approved list: v1.3.3 matrix lists mmrm AMD validation as "refused" and mmrm AMD workflow as "A"; `validation_methods.md` prediction table has no mmrm row; alpha.7 WS_V table phrased mmrm refusal as "structure workflow B excepted" (descriptive of code, not an approval) | **ACCEPTED by the code** since v1.3.3 (mmrm predicted with `predict.mmrm`, conditional = FALSE, i.e. marginal fixed-effects mean; no independent reference or verified contract) | **now refused** `amd.validation.mmrm` (pipeline if any mmrm structure is in the pool; fixed only if the candidate is mmrm). Fixed non-mmrm candidates of such searches and workflow B without mmrm still validate. Stored records of this configuration still open unchanged (historical note) | **yes — please acknowledge**: this was an undocumented code path, not an approved eligible configuration, but users of v1.3.3..alpha.7 could have run it. Options: (1) accept the refusal under 42A-02 (recommended; consistent with the documented mmrm refusal); (2) authorize a future mmrm marginal-prediction contract. |

No previously APPROVED eligible configuration is affected.

## Item 5 — historical records

- GLMM / CLMM / workflow A mmrm / survey: no stored validation record can exist (refused in every version that had the
  feature: AMD validation since v1.3.3, workspace since v1.2/v1.3.2; AMD never took a survey design).
- Workflow B + mmrm: records can exist. Fixture `tests/fixtures/pb_val/a7_workflow_b_mmrm_validation.sxp` (README +
  generator next to it) was produced by the unmodified alpha.7 code. They open, re-verify (`partition.verify_record`:
  verified, identity `e02ea17c...`), keep search id / fit identity / config / numbers, export, survive save-reopen
  byte-equal as dicts, and the panel adds a display-only note "Historical record [amd.validation.mmrm]: produced before
  owner scope decision 42A-02 ... not evidence that it is supported". The record itself is never modified; nothing is
  refitted.

## Residuals / not done

- Capability register CSV, requirements traceability, README and release notes not edited (integrator). Suggested C-08
  register note: "42A-02: GLMM / CLMM / mmrm (workflow A and workflow B pools / fixed candidates with mmrm) / survey AMD
  validation deferred from v1.4 with stable ids amd.validation.family.glmm / .family.clmm / amd.validation.mmrm /
  amd.validation.survey (scope deferral, not pass evidence); registry: core/registry.AMD_VALIDATION_DEFERRED".
- A project file whose AMD search settings carry an unknown `survey` key would lose it on load
  (`SearchSettings.from_dict` drops unknown keys) — no StatExplore version writes such a key; noted, not changed.
- Future contract (42A-02): estimand, new vs existing groups, marginalization, design weights / sampling, aggregation
  and uncertainty must be defined before any of these is developed.
- Multinomial bootstrap per-coefficient estimands: unchanged known gap from alpha.7 (not part of 42A-02).

## Release-notes-ready paragraph

> **AMD validation scope (owner decision 42A-02).** Automated Model Discovery validation of binary mixed models (GLMM,
> lme4::glmer), ordinal mixed models (CLMM, ordinal::clmm), marginal mmrm models (including a workflow B structure
> comparison that could select or fix an mmrm structure) and survey designs is **deferred from v1.4**. These requests
> are refused before anything is split or fitted, with stable identifiers (`amd.validation.family.glmm`,
> `amd.validation.family.clmm`, `amd.validation.mmrm`, `amd.validation.survey`) and the same text in the Validation
> tab, the Validation & Uncertainty workspace and the capability registry. This is a scope decision, not a verified
> result and not a failed test; no other model or target is validated in their place. Validation of single-level
> Gaussian, binary, count (Poisson / NB2 / quasi-Poisson, with exposure), Gamma, ordinal and multinomial searches,
> Gaussian longitudinal (lme4 / nlme) and GEE searches, workflow B without mmrm structures and fixed non-mmrm
> candidates, and the fixed-candidate / whole-pipeline distinction are unchanged. Validation records of workflow B
> searches with mmrm structures saved by earlier versions still open unchanged and are marked as historical records
> of a deferred configuration.

## Functions touched outside the obvious area (merge-conflict risk)

- `core/registry.py`: new block after `AMD_DESTINATIONS` (constants + `amd_validation_deferred_text`).
- `analysis/validation.py`: `ValidationInputError.__init__`, new `_refuse_deferred`, first lines of `stability`,
  `procedure_cv`, `procedure_cv_longitudinal` (also dropped the now-unused `STRUCTURES` import there).
- `gui/widgets/validation_panel.py`: `__init__` (label after the intro), `refresh()` (two tooltip blocks), `_show()`
  (one block after the summary). `gui/pages/validation.py`: not edited.
