# Workstream `mi` — missing data and multiple imputation service layer (v1.5.0)

Branch `v15/mi` (from `dev/v150` 0c911c2). Requirements M01–M07 and the imputation side of M11; fixtures V15-PF01..PF05,
V15-PF10a (new sub-case for the MNAR engine), V15-PF13, the storage part of V15-PF16, V15-PF17 (design + runner).
New package `src/statexplore/mi/` (service layer only, no GUI). Developer-side evidence; not independent certification.

## 1. Status per requirement

| Req | Item | Status | Main tests |
|---|---|---|---|
| M01 | Typed per-cell states, masks, denominators, frozen view, row identity, rows removed once, id/time/cluster membership | implemented+tested | `test_v150_mi_missingness.py::test_M01_*` |
| M02 | Overview: per-variable / per-row counts, patterns, co-missingness, observed-vs-missing comparisons (Welch / Wald, Holm, multiplicity disclosed), heatmap payload (labelled display sample) | implemented+tested | `test_v150_mi_missingness.py::test_M02_*` |
| M03 | Little's MCAR test (EM ML convention) with typed refusals | implemented+tested (2 oracles) | `test_v150_mi_mcar.py::*` |
| M04 | Plan (versioned, hashable), recommendation with rationale + flags, PMM / logreg / polyreg / polr core + norm alternative, passive variables, structural masks, bounds, purpose | implemented+tested (native replay) | `test_v150_mi_plan.py::test_M04_*`, `test_v150_mi_engine.py::test_M04_*` |
| M05 | Adaptive m (predeclared rule), MC-error rule, budget never silently lowers m, m = 1 refused, extension on new streams | implemented+tested (rule table, designed MC experiment) | `test_v150_mi_plan.py::test_M05_*`, `test_v150_mi_mc.py`, `test_v150_mi_engine.py::test_M05_*` |
| M06 | Imputation sets: lossless separate storage, checksums, trust root, bounded decompression, atomic write, project persistence (format 3), deletion tombstones, explicit export consent, R hand-off | implemented+tested | `test_v150_mi_store.py::*`, `test_v150_mi_engine.py::test_M06_*` |
| M07 | Diagnostics payloads, logged events / review, failure accounting, cancel / crash = incomplete | implemented+tested | `test_v150_mi_diagnostics.py::*`, `test_v150_mi_engine.py::test_M07_*` |
| M11 (imputation side) | Delta-adjusted MNAR: mnar.norm (continuous), mnar.logreg (binary); refusals for ordinal / nominal / multilevel / bounds / invalid delta | implemented+tested (native + algebra) | `test_v150_mi_mnar.py::*` |
| PF17 | Repeated-data calibration (3 DGPs, 500 replicates predeclared) | **known open**: runner + 10-replicate smoke done; the 500-replicate run is left to the integrator (long run) | `tests/fixtures/v150/mi_tools/pf17_run.py` |

Not done / out of this workstream: the Missing Data & Imputation GUI workspace (`migui`), pooling and its comparison /
tipping presentation (`pool`), design-aware multilevel / survey imputation (MI-R12/R13/R14/R20: no verified engine; see
§9), multivariate blocks (refused with `mi.plan.block_multivariate`; not reachable from the API), AMD+MI (M12, not mine).

## 2. Design

### 2.1 `mi/missingness.py` (M01, M02)
* `freeze_view(ds, variables, MissingSpec, part="train", design_keys=...) -> FrozenView`: binds the analysis to the
  dataset's content and view identities (`core.identity`), selected variables with coding (levels in declared order;
  declared / structural codes are not levels), row ids (raw index) and 1-based positions, a frozen (read-only) value
  frame, `states` (int8 `CellState`) and `applicable` masks, the sample flow (each excluded row counted once at the
  first filter / holdout step) and membership (id / time / cluster roles + declared keys: units, rows per unit,
  duplicated unit-time rows, pairs broken per variable). `view_hash` hashes all of it; `verify_current(ds)` refuses
  (`mi.view.stale`) when the dataset changed.
* States (predeclared precedence): STRUCTURAL > DECLARED > INVALID > BLANK > OBSERVED. DECLARED = the dataset's own
  user-missing codes (reused from `Dataset.user_missing_mask`, the importers' SPSS semantics) plus codes declared in
  the MI `MissingSpec` (a sentinel such as 999 only when declared). INVALID = nonfinite numeric. STRUCTURAL = a missing
  cell in a not-applicable cell (`StructuralRule`, FilterSpec operators) or a declared structural code. Observed values
  in not-applicable cells stay observed and are counted (`observed_not_applicable`).
* Overview: `variable_summary` (both denominators: all rows and eligible = non-structural; percentages `None` for a
  zero denominator), `row_summary`, `patterns` ('0' / '1' / 'S', sorted rows desc then text), `comissingness`,
  `group_comparisons` (exploratory; raw + Holm p, comparison count), `heatmap_payload` (viz payload of non-observed
  cells; display sample above 2000 rows, labelled), `overview(...)`. Caveat text: no mechanism claim.
* Reuse: `core.missing` (sample-flow convention), `core.identity` (identities, typed bit-exact column encoding,
  `freeze`), `core.derive` filter semantics, `viz.payload`.

### 2.2 `mi/mcar.py` (M03)
`little_mcar(view, variables) -> MCARResult` (status ok / refused + capability id, statistic, df, p, log p, log10 p,
patterns, n used / excluded, EM mu / Sigma / iterations / convergence, convention and caveat texts). Convention: ML EM
(divide by n), d² over patterns with ≥ 1 observed variable, df = Σ p_j − p; rows with every variable missing excluded
and counted; EM tolerance 1e-12 (relative change), 100,000 iterations. `little_statistic(X, mu, Sigma)` is the
fixed-parameter statistic. Refusals: `mi.mcar.categorical_variable`, `too_few_variables`, `complete_data` (N/A),
`all_missing_variable`, `too_few_observations` (each variable ≥ 3 observed, ≥ p + 2 usable rows), `too_few_patterns`
(df ≤ 0), `singular_covariance` (eigenvalue ratio < 1e-10, checked at every EM iteration), `nonconvergence`,
`structural_cells`, `invalid_cells`. A categorical variable in the default selection is refused, never dropped.

### 2.3 `mi/plan.py` (M04, M05)
* `ImputationPlan` (schema `sx-mi-plan/1`, frozen dataclass): view hash + identities, plan variables (view order),
  roles (target / auxiliary / passive / key), `TargetSpec` (method, predictors, donors, bounds) in visit order,
  `PassiveSpec` (closed expression grammar `Expr`: variables, finite constants, + − × ÷, ^ constant, log / exp / sqrt /
  abs — never R text), m, maxit, seed, purpose (inference / prediction), outcome, MNAR deltas, user overrides, RNG
  kind, mice version. `plan_id` = SHA-256 of the canonical statistical content (rationale excluded);
  `to_json` / `from_json` (identity verified). `visit_sequence()` puts each passive right after its last visited
  source. `describe()` = exact plan + "a completed set is not automatically valid for every analysis".
* `recommend(view, targets, purpose, auxiliaries, passives, outcome, seed, limits, maxit, donors) -> Recommendation`
  (plan, flags, m rule, size / time estimate). Defaults: continuous → pmm (donors 5), binary → logreg, nominal →
  polyreg, ordinal → polr; `norm` is a verified alternative (native replay in V15-PF10a). Predictors = every other plan
  variable except, each WITH a rationale line: keys (id / time / cluster / declared design keys), the outcome for
  purpose prediction, a passive derived from the target, variables with structural cells, auxiliaries with missing
  values that are not imputed, predictors constant where the target is observed. Inference keeps the outcome.
* `assess(plan, view)`: hard refusals raise (`mi.plan.*`: m / maxit / seed / donors / method eligibility / unknown
  method / key target / invalid cells / constraint impossible / constraint with a non-PMM method / passive invalid /
  cycle / passive predicts its source / passive inconsistent / prediction outcome); flags (blocking or warning):
  all-missing target, zero variance (target, predictor, or predictor constant where the target is observed), sparse
  category (< 5), unobserved level, separation (quasi / complete), collinearity (pairwise |r| > 0.999, rank),
  missing key, too few / few donors, incomplete predictor, predictor with unimputed (structural) cells, budget,
  user override of m, single-level FCS on clustered data. `require_runnable` refuses while a blocking flag remains.
* Adaptive m (OD12): `adaptive_m` / `m_from_pct`: m = max(20, round_half_up(% rows with ≥ 1 eligible missing target
  cell)); never lowered for the budget (blocking `mi.plan.budget_exceeded` + explicit alternative; `with_m(m,
  recommended=...)` records the override); `monte_carlo_precision(Q_i, U_i)` = B, T, MC SE √(B/m), relative MC SE, target
  10 % of √T, `m_needed = ceil(B / (0.1 √T)²)` and the suggested number of additional imputations (applied only through
  `engine.extend`). `estimate(plan, view)` = size / time estimate before a run (labelled as an estimate).

### 2.4 `mi/engine.py` (M04, M05, M07)
* Dedicated `RWorker` per run (no state reuse with the analysis session or other runs); each chain is ONE
  self-contained isolated request (`isolate=True`, B3-MAN-01; guarded by `tests/test_f140_iso.py`).
* Data transfer: `data.csv` (numeric cells as C99 hex text — exact; categorical as 1-based level index; non-observed
  empty) and `where.csv` (eligible missing cells of imputed variables). Setup script: unordered factors `L1..Lk` in
  declared order, `method`, `pred`, `where`, `visit` (integer column indices — a single character name is a mice
  keyword), `blots` (donors, MNAR `ums`). Passive method `~I(<expr in aliases>)`. No user text reaches R.
* Streams: imputation k = `RNGkind("L'Ecuyer-CMRG","Inversion","Rejection"); set.seed(seed)`, `parallel::nextRNGStream`
  applied k times; `mice(m = 1, maxit = 1, seed = NA)` then `mice.mids(maxit = 1)` per further iteration (proven
  identical to one call), so every iteration's imputed values are summarised (trace). RNG kind reset in `finally`.
* Verification per chain: mice version; methods actually used = plan (else `mi.engine.method_changed`, chain failed);
  predictor matrix = plan, except removals that mice logged (recorded as `predictors_removed`, set `needs_review`);
  imputed rows = planned cells; finite values; PMM donor membership (exact equality with observed originals); level
  range; bounds; passive relation (rel / abs 1e-12). Targets without eligible missing cells get method "" (mice does
  the same). No fallback to another imputer.
* `run(plan, view, workdir, ds=, options=, progress=, cancel=, is_current=, journal=, streams=, base=, lineage=)`:
  progress per chain; cancel kills the worker immediately → `incomplete` set; failures counted; `is_current()` false →
  `mi.engine.stale_context` (nothing returned); `ds` changed → `mi.view.stale`; journal = an incomplete set rewritten
  atomically after each chain, `recover_journal` always returns an incomplete set. `extend(base, view, add, workdir)` =
  NEW set with the parent's imputations unchanged + `add` imputations on the next unused streams; lineage records the
  parent set id, manifest SHA-256, parent / new streams; a stream is never reused. `reproduction_script(...)` = exact
  R code (ordinary R, no row-level data embedded). The manifest records the setup script with a neutral data-folder
  placeholder (`engine.DATA_DIR_PLACEHOLDER`), never a local or profile path.

### 2.5 `mi/store.py` (M06)
* `ImputationSet` (schema `sx-mi-set/1`): manifest (set id, status complete / incomplete / failed / needs_review,
  plan content + id + rationale, scenario hash, view description, variables with levels and method, layout, masks with
  where-hashes and structural counts, engine (R, mice, RNG, flags at run), inputs (data / where hashes, exact setup
  script and chain function), estimate vs actual, m planned / completed / failed, failures, streams, lineage, review
  (events, acknowledgement), privacy, original SHA-256, per-imputation stream / completed SHA-256 / imputed-cell SHA-256
  / per-column SHA-256, member inventory). Archive = deterministic ZIP (`manifest.json`, `original.parquet` (observed
  originals ONCE), `states.bin`, `where.json`, `imp_NNNN.bin` (imputed cells only), `chains.json`).
* Read (`from_bytes(data, expected_manifest_sha256, limits)` / `load`): exact inventory, declared and actual
  decompressed size bounded per member, member SHA-256, manifest SHA-256 vs the trust root, canonical manifest,
  dimensions, positions = eligible missing cells, level ranges, finiteness, status / count consistency; every failure
  is `mi.store.integrity` or `mi.store.size_limit`. `completed(i)` re-verifies the recorded completed-data SHA-256.
* Atomic `save` (temp in same folder, fsync, read-back validation, replace). `ResourceLimits` (OD23, configurable).
* Project: additive `imputation_sets` table (`ProjectSets`): archive + trust root per set; deletion keeps a tombstone
  (dependent results stay viewable; `replay_status` = `mi.store.deleted`; never recreated). `attach` refuses a set made
  from other data. Dependents convention: `result.values["imputation_set"]["set_id"]`.
* Export only with `ExportConsent(row_level=True)`: individual CSVs or long format with `.imp` / `.id`; `.imp = 0`
  only with `include_original=True`; written through `export.safe_text.frame_csv` (spreadsheet safety).
* Eligibility: `is_complete`, `eligible_for_pooling` (complete, m ≥ 2, reviewed if mice logged events),
  `require_poolable()` (`mi.store.incomplete`), `acknowledge_review(set, note)` (new manifest / trust root, events kept).

### 2.6 `mi/diagnostics.py` (M07)
`trace_payload` (numeric: mean / SD panels per chain; categorical: category proportions per chain), 
`distribution_payloads` (ECDF, Gaussian-KDE density (Scott) on a common grid, histogram on shared Sturges bins,
Tukey boxes; categorical: proportions), every series label with its denominator; `donor_plausibility` (PMM: share of
observed values = 1, distinct donors, max reuse, ranges); `events` (planned / completed / failed, failures, logged
events, warnings, review); `summary(set)`. All `viz.payload.Payload` objects (mode "mi"), pass `viz.payload.check`,
payload ids deterministic (no refit).

### 2.7 `mi/mnar.py` (M11 imputation side; MI-R21)
`DeltaScenario.of({target: delta}, label)`, `mnar_plan(base, view, scenario)` (continuous → `mnar.norm`, delta in
outcome units; binary → `mnar.logreg`, delta on the log-odds of the second declared category; everything else
unchanged; refusals `mi.mnar.unsupported_type` (ordinal / nominal), `mi.mnar.multilevel` (cluster or repeated rows),
`mi.mnar.constraint` (bounds), `mi.mnar.delta_invalid` (nonfinite, non-number, no exact positional text),
`mi.mnar.no_target`), `mar_reference_plan` (norm / logreg: the exact zero-delta equivalent),
`run_scenarios(base, view, scenarios, workdir)` (common random numbers: same seed and streams). Each set carries its
`scenario_hash`; observed cells untouched (verified).

### 2.8 `mi/capabilities.py`, `mi/defaults.py`
All MI capability ids (refusal / blocking / warning / unavailable) with reasons; `MIRefusal(capability_id, detail)`.
Registry hook: `core.registry.mi_capability(id)` (fail closed). `defaults.py` = the predeclared constants
(`tests/fixtures/v150/mi_predeclared_defaults.json`, pinned before the implementation by
`tests/test_v150_mi_predeclared.py`) and `ResourceLimits`.

## 3. Predeclared defaults and thresholds
`tests/fixtures/v150/mi_predeclared_defaults.json` (schema `sx-mi-defaults/1`, committed in 7cea45e before any
implementation): cell-state codes / precedence; m floor 20, rule max(20, round-half-up(% incomplete rows among
targets)), m ∈ [2, 500], MC SE target 10 % of √T and the extension rule; maxit 10 (1..200); donors 5 (1..50), block
when observed < donors, warn when < 10 × donors; sparse category < 5; collinearity |r| > 0.999 + rank; Little
conventions, EM tolerance 1e-12 / 100,000 iterations, minimum observations, singularity ratio 1e-10, tolerances vs the
native references; passive tolerance 1e-12; RNG kind; resource limits (max m 500, 5,000,000 imputed cells per
imputation, 512 MiB archive, 1 GiB member, 3600 s, 2 GiB per project); heatmap cap 2000, display seed 20261211;
comparison methods.

## 4. Fixtures and independent references (all pinned before the implementation commits)

| Case | Oracle(s) | Produced by | Commit |
|---|---|---|---|
| V15-PF01 | base-R state rules + PF042 accepted n_missing (67 / 87 / 164) and masks | `mi_tools/ref_pf01.R` | 7cea45e |
| V15-PF02 | (1) `norm::em.norm(criterion 1e-12)` + Little d² in R; (2) fixed-parameter d² with the generator's mu / Sigma; naniar::mcar_test 1.1.0 recorded (adverse inputs: naniar returns numbers, e.g. df 0, p 0) | `mi_tools/ref_pf02.R` (reference library `E:\sx_v150_work\mi\reflib`: norm 1.0-11.1, naniar 1.1.0 + deps; never the app library) | 7cea45e |
| V15-PF03 | native mice 3.20.0, PF044 data / model, stream protocol, hex values | `mi_tools/ref_mice_cases.R` | 7cea45e |
| V15-PF04 | same, logreg / polyreg / polr / pmm + reversed ordinal order | same | 7cea45e |
| V15-PF05 | same, passive w/h², x·z, structural preg | same | 7cea45e |
| V15-PF13 | rule table, budget / invalid cases, extension chains 1..8, MC experiment design (40 sets, bounds [0.4813, 1.7383]) | `V15-PF13/pf13_cases.json`, `ref_mice_cases.R` | 7cea45e |
| V15-PF16 (storage) | adverse list → capability ids | `mi_pf16_storage_cases.json` | 7cea45e |
| V15-PF10a | native mnar.norm / mnar.logreg (deltas 0, −0.5, 1.25 / 0, 1, −2) + norm / logreg; algebra in the script header | `mi_tools/ref_mnar.R` | 4b786a4 (before mnar.py da4d12c) |
| V15-PF17 | design: 3 DGPs, 500 replicates, seeds, criteria | `V15-PF17/design.json` | 7cea45e |

Inputs are dyadic rationals (exact decimal text) or byte copies of SX009 (SHA-256 checked against the accepted
PF042-048 manifest). `INPUTS.sha256` per case; run log `mi_tools/ref_run.log`; R 4.6.2, mice 3.20.0.
Comparison rules: exact for states / counts / masks / patterns / replay (bit-identical hex); Little vs tight native:
statistic abs 1e-7 + rel 1e-7, p rel 1e-6, mu / Sigma abs 1e-7 (optimizer class: both sides converged to 1e-12);
fixed-parameter rel + abs 1e-12; MNAR shift abs 1e-12 × max(1, |value|) (one rounding); passive 1e-12.
Positive / negative controls: MAR data significant and MCAR data not (Little); separation / sparse / collinear /
too-few-donor data flagged; tampered / bomb / masquerade archives refused; cancel / crash → incomplete;
misspecified-interaction DGP in PF17 (adverse, attenuation visible in the smoke).

Observed results (this branch): Little vs tight native: pf02_mar d² 25.3918388506, df 9, p 0.00256697 (naniar
25.39185841 with its 1e-4 criterion); pf02_mcar d² 10.2028281 , p 0.3343. PF13 MC experiment ratio 0.873 (bounds
0.48–1.74). PF17 smoke (10 replicates; NOT a calibration claim): CC bias of mean_y −0.146 (MC SE 0.023) vs MI 0.030
(0.032); misspecified interaction MI bias −0.150 (0.020) vs congenial −0.038 (0.026) —
`tests/fixtures/v150/V15-PF17/smoke_10reps_summary.json`.

## 5. Tests (exact commands, this branch, final run)

```
cmd.exe /c 'E:\sx_v150_work\t_mi.bat final tests\test_v150_mi_predeclared.py tests\test_v150_mi_missingness.py tests\test_v150_mi_mcar.py tests\test_v150_mi_plan.py tests\test_v150_mi_engine.py tests\test_v150_mi_store.py tests\test_v150_mi_diagnostics.py tests\test_v150_mi_mnar.py'
cmd.exe /c 'E:\sx_v150_work\t_mi.bat mcx tests\test_v150_mi_mc.py'
cmd.exe /c 'E:\sx_v150_work\t_mi.bat reg tests\test_f140_iso.py tests\test_w1_registry.py tests\test_backward_compat.py tests\test_project.py tests\test_w1_09_persistence.py'
```
Counts are in the final message (all real R runs; no skips). Node ids: `tests/test_v150_mi_*.py::test_M0x_*` /
`test_M11_*` (74 functions; 101 collected cases including parametrizations).

## 6. Matrix rows (fill-in proposals)

07 Requirements traceability:

| Req | status | implementation_path | test_node_ids | evidence |
|---|---|---|---|---|
| M01 | IMPLEMENTED_TESTED (dev) | `mi/missingness.py` | `test_v150_mi_missingness.py::test_M01_*` | V15-PF01 expected.json, PF042 |
| M02 | IMPLEMENTED_TESTED (dev); GUI = migui | `mi/missingness.py` | `::test_M02_*` | V15-PF01 |
| M03 | IMPLEMENTED_TESTED (dev) | `mi/mcar.py` | `test_v150_mi_mcar.py::*` | V15-PF02 (norm EM + fixed parameters) |
| M04 | IMPLEMENTED_TESTED (dev); GUI confirmation = migui | `mi/plan.py`, `mi/engine.py` | `test_v150_mi_plan.py::test_M04_*`, `test_v150_mi_engine.py::test_M04_*` | V15-PF03/04/05 native replay |
| M05 | IMPLEMENTED_TESTED (dev) | `mi/plan.py`, `mi/engine.py::extend` | `test_v150_mi_plan.py::test_M05_*`, `test_v150_mi_mc.py`, `test_v150_mi_engine.py::test_M05_*` | V15-PF13 |
| M06 | IMPLEMENTED_TESTED (dev) | `mi/store.py`, `core/project.py` | `test_v150_mi_store.py::*`, `test_v150_mi_engine.py::test_M06_*` | V15-PF16 storage list |
| M07 | IMPLEMENTED_TESTED (dev) | `mi/diagnostics.py`, `mi/engine.py` | `test_v150_mi_diagnostics.py::*`, `test_v150_mi_engine.py::test_M07_*` | real runs |
| M11 | PARTIAL: imputation side IMPLEMENTED_TESTED; comparison / tipping / CC comparator = pool | `mi/mnar.py` | `test_v150_mi_mnar.py::*` | V15-PF10a |

08 MI route matrix: **MI-R21** — implementation_status IMPLEMENTED_TESTED (engine side), eligible_configuration
"continuous target: mnar.norm (delta in outcome units); binary target: mnar.logreg (delta on log-odds of the second
declared category); single-level data only; no bounds", estimator_and_pooling_reference "mice 3.20.0
mice.impute.mnar.norm / mnar.logreg; pooling = pool workstream", actual_tests `tests/test_v150_mi_mnar.py`, evidence
V15-PF10a, disposition "ordinal / nominal / multilevel MNAR refused with ids". **MI-R20** (advanced multilevel / survey
imputation) — NOT IMPLEMENTED: no verified design-aware engine (mice 2l.* methods need packages / contracts not in the
pinned library or not verified); single-level plans on clustered data carry `mi.plan.single_level_fcs`; keys never
imputed (`mi.plan.role_key_target`). Needs owner decision (§9).

06 method coverage (actual ids / tests / evidence columns): MI01 → `mi.missingness` (`test_v150_mi_missingness.py`,
V15-PF01); MI02 → `mi.mcar` (`test_v150_mi_mcar.py`, V15-PF02); MI03 → pmm + norm (`test_v150_mi_engine.py`,
`test_v150_mi_mnar.py`, V15-PF03 / PF10a); MI04 → logreg, MI05 → polyreg, MI06 → polr (V15-PF04); MI07 → passive /
structural / bounds (V15-PF05); MI10 → `mi.diagnostics` (+ MNAR engine); MI11 → `mi.mnar` (V15-PF10a); MI12 → refused
(see above). Teaching / code / report columns belong to teach / rcode.

## 7. Files touched outside `src/statexplore/mi/` (merge risk)
* `src/statexplore/core/registry.py`: appended `mi_capability()` at the end (no existing line changed).
* `src/statexplore/core/project.py`: `PROJECT_VERSION_MI = 3`; `Project.imputation_sets` (`mi.store.ProjectSets`);
  `format_version()` (3 only when the project holds sets, else 2 — byte-compatible for every other project); the
  migration backup condition uses the effective version; `validate_written` additionally counts `imputation_sets` for
  format 3; `_write` writes the table only when sets exist; `open` accepts versions ≤ 3 and reads the table if present.
  Conflicts likely if another workstream also bumps the project version or adds a table: keep one effective-version
  function. Existing project tests pass (`test_backward_compat`, `test_project`, `test_w1_09_persistence`).
* No change to `worker.R`, `packages.lock.json`, `__init__.py` version, README, release notes, ATA contracts.

## 8. Public API for the `pool` and `migui` workstreams

```python
from statexplore.mi import missingness, mcar, plan, engine, store, diagnostics, mnar, capabilities, defaults

# frozen view + overview (migui: Overview / Patterns)
view = missingness.freeze_view(ds, names, missingness.MissingSpec.make(declared={...}, structural_codes={...},
                               rules=[missingness.StructuralRule(var, cond_var, op, value)]),
                               part="train", design_keys={"wt": "weight"})
view.view_hash; view.verify_current(ds); view.is_current(ds); view.state(name); view.missing_mask(name)
missingness.overview(view).to_dict(); missingness.variable_summary / row_summary / patterns / comissingness
missingness.group_comparisons(view, indicators=None, compared=None, conf=0.95)   # DataFrame; attrs n_comparisons, caveat
missingness.heatmap_payload(view, cap=2000)                                        # viz Payload
# Diagnostics/MCAR
r = mcar.little_mcar(view, variables)   # r.status, r.capability_id, r.reason, r.statistic, r.df, r.p_value, r.log_p,
                                         # r.log10_p, r.patterns, r.to_dict()
# Imputation plan (OD11: recommend -> user adjusts -> confirm)
rec = plan.recommend(view, targets, "inference"|"prediction", auxiliaries=[...], passives={"bmi": plan.Expr.var("w") /
                     plan.Expr.var("h") ** 2}, outcome=None, seed=..., limits=defaults.ResourceLimits(), maxit=10, donors=5)
rec.plan, rec.flags (Flag.capability_id / severity / variable / reason), rec.m_rule, rec.estimate, rec.runnable
p2 = rec.plan.with_m(m, recommended=rec.plan.m); rec.plan.with_changes(targets=(plan.TargetSpec(...), ...), maxit=...)
plan.assess(p2, view) -> [Flag]; plan.require_runnable(p2, view); p2.describe(); p2.to_json(); plan.ImputationPlan.from_json
plan.estimate(p2, view); plan.monte_carlo_precision(q_list, u_list)   # MC SE rule after a preliminary pooled fit
# Run & diagnostics
s = engine.run(p2, view, workdir, ds=ds, progress=cb, cancel=threading.Event(), is_current=callable, journal=path)
s2 = engine.extend(s, view, add, workdir); engine.recover_journal(path); engine.reproduction_script(p2, view, dir, streams)
diagnostics.trace_payload(s, var); diagnostics.distribution_payloads(s, var); diagnostics.donor_plausibility(s, var)
diagnostics.events(s); diagnostics.summary(s)
# Imputation sets (pool input)
s.set_id; s.manifest; s.manifest_sha256; s.status; s.m; s.is_complete; s.eligible_for_pooling; s.require_poolable()
s.completed(i, categorical=False) -> DataFrame (plan columns in view order, original dtypes / codes, index = row ids
"row_id"; structural cells stay missing); s.completed_all(); s.row_ids(); s.variables (alias, levels, labels, method)
code, long = s.r_list_script(csv_path, var_name="sx_mi_data", ds=ds)   # write `long` to csv_path, run `code` in R:
                                        # list of m data.frames (sx_id + alias columns, factors labelled like the app)
store.attach(project, s); project.imputation_sets.get(set_id); store.delete_set(project, set_id, confirm=True)
store.replay_status(project, set_id); store.acknowledge_review(s, note); s.export_long(path, store.ExportConsent(True))
# MNAR sensitivity (pool presents comparison / tipping)
sets = mnar.run_scenarios(p2, view, [mnar.DeltaScenario.of({"y": d}, label) for d in grid], workdir)
mnar.mar_reference_plan(p2, view, scenario)    # the bit-exact zero-delta comparator (norm / logreg)
s.manifest["scenario_hash"], s.manifest["plan"]["mnar"]
# Refusals: capabilities.MIRefusal(.capability_id, .reason, .detail); capabilities.MI_CAPABILITIES; registry.mi_capability
```
Conventions for `pool`: refuse a set unless `require_poolable()` passes; store `result.values["imputation_set"] =
{"set_id", "manifest_sha256"}` on pooled results (deletion dependency check); the fixed analysis model must use only
plan variables; a set with `mi.plan.single_level_fcs` in `manifest["engine"]["flags_at_run"]` must not feed multilevel
/ longitudinal / survey routes without a design-aware contract; m = `s.m` (completed), not the planned m.

## 9. Open issues / owner decisions
1. **Project format 3** (needs integrator / owner acceptance): written only when a project holds imputation sets; v1.4
   refuses such files ("newer version") instead of dropping the sets on its next save. Alternative: always write 2 and
   accept silent loss in older versions (not recommended).
2. **RNG design**: one chain per imputation on L'Ecuyer streams (independent, extendable, replayable) instead of a single
   `mice(m, seed)` call; the `rcode` workstream's concise educational code that uses `mice(m=, seed=)` gives different
   draws — it must be labelled illustrative, or use `engine.reproduction_script` for exact replay.
3. **MI-R20 / MI-R12–R14 design-aware imputation**: not implemented (no verified engine in the pinned library); refused
   / warned. Mandatory-scope impact: multilevel / survey MI routes cannot be fed by verified design-aware imputation in
   v1.5 unless a contract (e.g. mice 2l.pan / 2l.lmer with pan / lme4, or jomo) is approved and verified — needs owner
   decision (additional packages need approval).
4. **PF17 long run**: `python tests/fixtures/v150/mi_tools/pf17_run.py run --design tests/fixtures/v150/V15-PF17/design.json --out <E:\...\pf17.jsonl> --reps 500 --work <E:\...\pf17w>`
   then `... summarize ...`; estimated 1.5–3 h on this machine (≈ 2,000 engine runs of m = 10). Report the cells with
   their MC SE against the design criteria.
5. Constraints are verified (never clamped): only PMM accepts bounds; `norm` / `mnar.norm` with bounds are refused.
6. Multivariate blocks / formulas beyond the predictor matrix are not offered (interactions / transforms via passive
   variables); `mi.plan.block_multivariate` reserved.
7. Observed-vs-missing comparisons give differences + CI only (no standardized effect size); multiplicity via Holm.

## 10. Proposed kit / ATA checks
* MI-K01: open a project with a set, verify `imputation_sets` trust root and one `completed(i)` hash (format 3).
* MI-K02: tampered set blob in a project → `mi.store.integrity` visible next to the control (migui).
* MI-K03: cancel during a run → set status incomplete, pooled analysis button disabled with `mi.store.incomplete`.
* MI-K04: plan with m = 1 / budget exceeded → visible refusal ids; no run starts.
* MI-K05: Little's test on a categorical variable → `mi.mcar.categorical_variable` shown, no statistic.
* MI-K06: exported long CSV only after explicit consent; `.imp`/`.id` columns; spreadsheet-safe text.
* ATA: a pinned replay of V15-PF03 through the frozen candidate (hex-identical imputations).
