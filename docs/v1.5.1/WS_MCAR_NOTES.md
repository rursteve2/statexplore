# v1.5.1 workstream `mcar` — notes

Branch `v151/mcar` (from main 6cb4473). Findings: SX150-AUD-001, -002, -003, -004, -005, -006, -010, plus a review of
every helper in `mi/pooling.py`. Baseline for every reproduction: `<v1.5.0 build worktree 241076d>` (pinned 241076d, read only).
Raw red / green outputs and reproduction logs: `evidence/work/mcar/redgreen/` and `evidence/work/mcar/repro/`
(not committed; the integrator copies what the evidence package needs).

New test files: `tests/test_v151_mcar_mcar.py` (AUD-001 / -002), `tests/test_v151_mcar_pooling.py` (AUD-003 /
-004 / -006 / -010 and adjacent pooling), `tests/test_v151_mcar_category.py` (AUD-005).
New fixtures (append only): `tests/fixtures/v151/SX150-AUD-001/`, `SX150-AUD-004/`, `SX150-AUD-005/`,
`SX150-AUD-POOL/` (each with README, generator / oracle script and recorded outputs).

Reproduction commands (Windows python of the project venv, `PYTHONPATH=<v1.5.0 build worktree 241076d>/src`):
`python reproduce.py <v1.5.0 build worktree 241076d>` for the round 1 probe and the round 2 probe (copies in
`evidence/work/mcar/repro/r1_reproduce.py`, `r2_reproduce.py`; outputs `r1_base_out.json`, `r2_base_out.json`; the
same probe on the candidate: `r1_cand_out.json`).

---------------------------------------------------------------------------------------------------------------------

## SX150-AUD-001 — Little's MCAR test depends on origin and units (P2, confirmed)

**Reproduction on 241076d.** Round 1 probe: PF02 MAR statistic 25.39183885060288, p 0.0025669710232101503; the same
data + 1e8 -> `refused / mi.mcar.singular_covariance`. Reproduced exactly (`r1_base_out.json`). Further red evidence
(`red_test_v151_mcar_mcar.txt`): exact power-of-two rescaling of ONE variable (x1 * 2^20, x3 * 2^-20) is also refused
as singular, and so are a shift of one variable (-3e5) and a mixed affine change; the near-singular positive control
after a 1e8 shift is refused.

**Reachability.** GUI: Missing data page -> "Little's MCAR test" (`gui/pages/missing_data.py` `run_mcar` calls
`mcar.little_mcar` on the GUI thread). Two ordinary triggers: (1) variables with a large origin relative to their
spread (timestamps, years-since-epoch in seconds, IDs-like measurements); (2) variables in very different units: the
singularity guard compared covariance eigenvalues on the RAW scale (smallest / largest < 1e-10), so e.g. income in
currency units (SD ~3e4) together with a proportion (SD ~0.3) — variance ratio 1e-10 — is refused as "singular".
Shifted data that did not trip the guard could also run the full 100,000 EM iterations on the GUI thread
(unit-dependent convergence criterion) — see timing below.

**Original impact.** Three outcomes on 241076d (`redgreen/AUD001_timing.txt`, PF02 MAR + offset): offset 1e5 ->
status ok with statistic 25.391703048349367 (3,264 EM iterations) — **a silently inaccurate number** (5.3e-6 relative,
outside the predeclared 1e-7 tolerance vs the native value 25.391838850602873); offset 1e7 -> 100,000 EM iterations,
38.7 s on the GUI thread, then `mi.mcar.nonconvergence`; offset 1e8 -> refused as singular. Unit changes of a single
variable -> refused as singular. Candidate: 35 iterations and 25.39183885060287x at every offset (0.02 s).

**Proposed severity: P2** (supported operation unavailable or silently inaccurate for ordinary data; GUI freeze;
reproduced via the public service API the GUI calls directly).

**Root cause.** `em_mvn` computed Sigma as raw second moments minus the outer product of the mean (catastrophic
cancellation for a large origin) and judged both convergence (|change| / max(1, |value|)) and singularity (eigenvalue
ratio of Sigma) on the raw scale, which is not invariant to units.

**Fix** (`src/statexplore/mi/mcar.py`): the EM runs on the variables standardized by their observed mean and SD
(`_standardize`; this is what norm::prelim.norm, the V15-PF02 native reference, does), convergence and the singularity
guard are evaluated on that scale, d2 is computed on the standardized scale with the standardized mu / Sigma, and the
reported mu / Sigma are transformed back (mu = c + s mu_z, Sigma = Sigma_z * s s'). Mathematically identical
statistic; the EM tolerance, the iteration cap, the eigenvalue threshold and the convention text are unchanged in
value. `EMEstimate` gained optional fields (`center`, `scale`, `mu_std`, `sigma_std`); `em_mvn` signature unchanged.
The module docstring records the numerics.

**Tests** (`tests/test_v151_mcar_mcar.py`): `test_SX150_AUD_001_mcar_statistic_invariant_to_origin_and_units`
(6 transforms x 2 data sets), `..._positive_control_unshifted_fixture_unchanged_and_matches_two_native_oracles`,
`..._audit_counterexample_offsets` (1e5 / 1e7 / 1e8), `..._em_mvn_public_helper_is_invariant`,
`..._near_singular_positive_control_matches_native`, `..._genuinely_singular_still_refused_after_shift_and_scale`.

**Independent oracles.** (a) Invariance law: every transform is exact in binary64 (PF02 values are multiples of
2^-10), so the expected values are the native V15-PF02 tight values; (b) native `norm::em.norm` (criterion 1e-12)
+ Little d2 in R on each transformed set; (c) an independent base-R EM written in `ref_aud001.R`. Reference library
(norm, naniar, mitml) in `evidence/work/mcar/reflib` (copied from the v1.5.0 reference library; `r/library` not
touched; kept in the private workspace, not in the evidence ZIP: third-party binaries, SX151-TEVID-OBS-05). Native norm itself loses up to 8e-8 relative on `affine_mixed` (centres in raw scale) — recorded; the
candidate agrees with the law to ~1e-15 there.

**Positive controls.** Unshifted PF02: candidate statistic 25.391838850602873 = native tight value to all printed
digits (v1.5.0: 25.39183885060288); all 12 `tests/test_v150_mi_mcar.py` tests and the predeclared-defaults tests pass
unchanged. Genuinely singular data (pf02_singular) stays refused under shift / scale.

**Residual.** The predeclared text `em_tol_meaning` ("max over parameters of |change| / max(1, |value|)") is now
applied on the standardized scale (documented in mcar.py; the v1.5.0 fixture file is immutable). Teaching text does
not describe the EM scale (checked `mi.MI02`); no change needed. **Owner decision: none required** (numerical
correction, convention unchanged). Kit/ATA: none of the accepted contracts cover the MI MCAR test (grep found no
MCAR case in `qa/ata_adapter/reference/contracts/`); propose a kit check "MCAR on PF02 + 1e8 equals PF02".

## SX150-AUD-002 — constant observed column raises LinAlgError (P2 provisional -> proposed P3)

**Reproduction.** Round 1 probe: `numpy.linalg.LinAlgError: Singular matrix` (reproduced, `r1_base_out.json`).
Also red: complete constant column, constant shifted column, two constant columns.

**Reachability / impact.** GUI `run_mcar` has no exception handler: the exception escapes the Qt slot to the global
exception hook (unhandled-error dialog) instead of the documented typed refusal. No wrong number. **Proposed P3**
(visible failure, no silent error; the GUI dialog was not exercised natively in this workstream).

**Root cause.** The initial Sigma is diag(observed variances): a zero variance makes the first `np.linalg.solve`
singular before the eigenvalue guard runs; no LinAlgError handling anywhere.

**Fix** (`mi/mcar.py`): `_run` refuses a variable with constant observed values BEFORE the EM
(`mi.mcar.singular_covariance`, the variable names in the detail); `_standardize` refuses a zero / nonfinite SD;
`em_mvn` and the d2 computation convert `LinAlgError` into the same typed refusal; a nonfinite EM estimate is refused.

**Adjacent patterns checked** (test `test_SX150_AUD_002_degenerate_patterns_return_typed_refusals`): complete constant
column, constant shifted column, two constant columns -> singular_covariance; single observed value ->
`mi.mcar.too_few_observations`; all-missing column -> `mi.mcar.all_missing_variable`; duplicated column and exact
linear combination -> singular_covariance; a pattern with one row is valid (positive control).

**Oracle.** Closed form (zero variance => singular Sigma); native behaviour recorded: norm stops ("system is
computationally singular"), naniar returns a number (documented divergence, as V15-PF02 adverse cases).

## SX150-AUD-003 — tiny positive lambda: ZeroDivisionError in Barnard–Rubin df (P3, confirmed)

**Reproduction.** `pool_scalar([0, 1e-90], [1, 1], inf)` -> `ZeroDivisionError` (reproduced).

**Reachability.** API / helper; a route reaches it only when estimates differ by < ~1e-77 relative to their SE with
infinite complete-data df (asymptotic routes) — practically only for (near) identical imputations. **P3.**

**Root cause.** `(m - 1) / (lam * lam)` with lam^2 underflowing to 0; the exact df (1.8e360) is beyond binary64.

**Fix** (`mi/pooling.py` `barnard_rubin_df`, `pool_scalar`): lam^2 below the normal range is never divided by;
(m - 1)(1/lam)^2 overflows cleanly to +inf (normal reference = the df -> infinity limit, within double precision),
with an explicit note; exact b = 0 vs underflowed b = 0 decided from the ESTIMATES (identical or not), not from
`b == 0`, both in the note and in the zero-within-variance reason.

**Adjacent defects found and fixed (same overflow / underflow class, own tests):**
1. complete-data df so large that nu_obs overflows (dfcom 1e200): inf / inf = NaN df (native mice: NaN too) -> same
   expression divided through (exact 60.5);
2. riv overflow (subnormal ubar): FMI NaN (native mice NaN) -> FMI = lambda + 2/(df + 3) * ubar/t (identical
   algebra; exact 1);
3. b or t overflow (estimates ~1e200 apart): status ok with NaN lambda / df / p -> typed `nonestimable /
   not_representable` (new reason id in `REASONS`);
4. `riv` written raw into `to_dict()` (inf would make the record non-JSON) -> spelled "Inf" like df (`ScalarPool`
   and `WaldTest`);
5. the "identical estimates" note was shown when b merely underflowed;
6. `math.fsum` raises OverflowError on an intermediate overflow, and `**` raises where `*` gives inf: pool_scalar
   (Q = [1e308, 1e308]), pool_vector (same) and d2 (statistics 1e308) crashed -> typed `not_representable`;
   `(x - qbar) ** 2` -> product;
7. `_lgamma_ratio` (deep t tail) used `y2 ** 3`: `log_p_t(50, df = 1e100)` raised OverflowError (reachable from
   pool_scalar with a huge finite df and |stat| > ~38) -> products (R oracle: log(2) + pt(-50, 1e100, log.p = TRUE));
8. Reiter expression `(1 + a) ** 2`, `c2 ** 3` -> products (huge r gives NaN -> `reiter_domain`, never an exception).

**Tests** (`tests/test_v151_mcar_pooling.py`): `test_SX150_AUD_003_tiny_positive_lambda_gives_normal_limit_not_ZeroDivisionError`,
`..._scalar_boundary_grid_matches_exact_algebra_and_R_tails` (11 cases), `..._exact_zero_b_and_underflowed_b_are_reported_differently`,
`..._df_tending_to_zero_gives_unbounded_interval_and_p_one`, `..._adjacent_nu_obs_overflow_and_riv_overflow_give_exact_values_not_nan`,
`..._adjacent_between_variance_overflow_is_typed_not_nan`, `..._adjacent_deep_tail_with_huge_finite_df_no_OverflowError`,
`..._adjacent_fsum_intermediate_overflow_is_typed`, `..._positive_controls_equal_native_mice`,
`..._vector_and_contrast_paths_inherit_the_stable_df`.

**Oracles.** `oracle_exact.py` (exact rationals: df, FMI, lambda, t; out-of-range values recorded with their exponent),
`oracle_pool.R` (native mice 3.20.0 pool.scalar; R pt / qt / pnorm / qnorm at the exact df). mpmath is not in the
venv; the high-precision role is taken by exact rationals + R tails. Where R's qt is unusable (df 1.1e-319) the
analytic limit (p -> 1, unbounded interval) is the reference.

**Positive controls.** V15-PF06 (186 tests) unchanged; ordinary cases equal native mice to 1e-12.

## SX150-AUD-004 — covariance symmetry check depends on units (P3, confirmed) + adjacent false refusals

**Reproduction.** `check_covariance([[1e-16,1e-16],[0,1e-16]])` -> '' (accepted) while x 1e16 -> asymmetric
(reproduced).

**Adjacent defect found (more important than the audit case).** Measured on 688 valid route covariances generated in
R (`tests/fixtures/v151/SX150-AUD-004`, kinds the MI routes pool: lm, glm, clm, the HC0 / HC3 sandwich exactly as
`analysis/robust.py`, multinom exactly as `sx_mn_vcov`; units 2^-20..2^20, rho 0..0.99999): **v1.5.0 refuses 102 of
them** as `asymmetric_covariance` (HC and multinom with collinear predictors; evidence
`redgreen/AUD004_route_matrices_base.txt`). Reachable: MI pooling of robust-SE regression or multinomial regression
with strongly correlated predictors (e.g. uncentred x and x^2) is refused with a misleading reason. A purely relative
64 eps max|A| rule (the docstring's wording) would refuse 117 (it is NOT a safe fix: it newly refuses valid matrices
in small units). Rounding asymmetry of a computed inverse / sandwich product is ~eps * condition number.

**Fix** (`mi/pooling.py` `_asymmetric`, `check_covariance`; `_sym_tol` removed): judged on the correlation scale
(|A_ij - A_ji| / sqrt(A_ii A_jj)), invariant to the units of every parameter, tolerance 64 eps max(1, kappa) where
kappa is the condition number of the correlation-scaled symmetric part, capped at `SYM_CORR_CAP = 1e-6`; zero matrix
symmetric; asymmetry in a zero-variance row refused. Measured in R: rel_corr / max(1, kappa) <= 2.8 on all 688
matrices (bound 64 => margin ~23x). Candidate refuses 0 of 688 (`AUD004_route_matrices_candidate.txt`), refuses the
audit example at every scale, and still refuses the V15-PF06 asymmetry control.

**Tests:** `test_SX150_AUD_004_gross_asymmetry_refused_at_every_scale`, `..._valid_route_covariances_from_R_are_accepted`,
`..._check_is_invariant_to_units_of_each_parameter`, `..._closed_form_threshold_and_zero_matrix`; PF06
`test_M08_psd_tolerance_is_rounding_only` passes unchanged.

**Callers checked.** `pool_vector` (per-imputation U from route fits), `d1` (U from `joint`, already symmetrized,
and direct callers), contrast / joint (inherit). Persisted records are not re-validated on read (sealed), so no
historical record changes status.

**Owner decision needed (tolerance policy).** This changes a validation tolerance (condition-aware instead of the
v1.5.0 absolute-for-small / relative-for-large rule). Options: (A) keep the candidate rule (no measured false
refusal, scale invariant, gross asymmetry >= 1e-6 in correlation units always refused); (B) pure relative 64 eps
(scale invariant but newly refuses 117/688 valid route matrices) — not recommended; (C) revert to v1.5.0 (keeps the
audit defect and 102/688 false refusals). Also confirm the cap 1e-6 (measured valid maximum 3.6e-9 at rho
0.9999999). Recommendation: A.

## SX150-AUD-005 — numeric-looking text categories collapsed (P2, confirmed; highest priority)

**Reproduction.** Round 1 probe: both "01" and "1" at 100 % in both groups (difference 0) instead of 2/3 vs 1/3 and
1/3 vs 2/3; declaring "01" missing left the level metadata EMPTY although "1" is observed three times (reproduced).

**Reachability.** GUI Missing data page: observed-vs-missing comparisons (`group_comparisons`), the frozen view's
level metadata (feeds the plan, the R data files and the imputation set), the imputation-plan warnings
(sparse / unobserved level, separation) — all via text variables whose codes look numeric (school grades "01"/"1",
ZIP-like codes "001", "1.0"/"1"). Additional GUI path found: the declared-missing-codes and structural-rule fields
parsed every token with `float()`, so `grade = 01` on a text variable became the number 1.0, which matched no cell
(`_same` is typed) while the float-fallback `_eq` removed BOTH "01" and "1" from the level metadata; the next step
(`engine.data_files`) then refuses an observed "1" as "not a declared level".

**Impact.** Wrong exploratory proportions (silently 0 differences), wrong / missing plan warnings (a sparse "01"
level hidden by the "1" count; separation hidden), and an emptied level set after a declaration. No wrong imputation
was produced: the R round trip itself keeps the levels distinct (see below).

**Root cause (one).** Two copies of a category comparator (`mi/missingness.py` `_eq`, `mi/plan.py` `_eq`) fell back to
`float(a) == float(b)`, collapsing typed text into numbers; plus the storage-unaware GUI code parser.

**Fix.** One authority in `mi/missingness.py`: `level_key()` (the storage-typed key engine/store already used) and
`same_level()` (text == text exactly, numbers as floats, text never equals a number, missing never equal);
`missingness._eq` and `plan._eq` are now `same_level`; `engine._level_index` / `data_files` and `diagnostics._values`
use `level_key` (identical semantics, single authority). GUI `parse_codes` / `parse_rules` take the dataset and keep
tokens of text-stored variables as typed text (`gui/pages/missing_data.py`, call site in `freeze`).

**Searched (all MI modules) for float()/to_numeric coercion of category keys:** missingness (`_eq` fixed; `_same`
already typed), plan (`_eq` fixed; distinct-value sets already tagged), engine / diagnostics / store (tagged keys,
correct; store not edited), routes (`_completed` compares categorical/string as objects, R reads string columns with
colClasses character; correct — not edited), mnar / sensitivity / edu_binding (no category keys), export/edu_data
`_norm` (typed), core filter (typed pandas comparison).

**Tests** (`tests/test_v151_mcar_category.py`, 13): group comparison for "1", "1.0", "1e0", " 1", "001" vs "01";
level metadata after declaring "01"; numeric-code positive control; `same_level` identity; plan sparse-level warning;
plan separation warning; data_files encoding; GUI parsing; **native mice round trip**
(`test_SX150_AUD_005_native_mice_round_trip_keeps_01_and_1_distinct`: real polyreg run through the app's R worker,
then the app's `r_list_script` + the independent `roundtrip_check.R` reading the ORIGINAL data as text: factor levels
"01", "1", "1.0", observed cells identical, imputed cells within the levels, tables equal).

**Oracle.** Closed-form counts from the test's own lists; native R checker. Red: 10 of 13 fail on 241076d; the
round trip and data_files tests PASS on 241076d too (the R bridge was already typed — confirmed, not a defect there).

**Residual.** Historical projects: frozen views store `levels` in their descriptors; a project frozen on v1.5.0 with a
collapsed (empty) level set is not rewritten (immutable history); re-freezing gives the correct levels. GUI
end-to-end (Qt page) not exercised for this finding beyond the parse functions. **No owner decision needed.**

## SX150-AUD-006 — D1 small complete-data df ZeroDivisionError (P3 provisional, confirmed)

**Reproduction.** `d1(Q = [[1,2]] x 20, U = I2 x 20, dfcom = 3)` -> ZeroDivisionError (reproduced).

**Reachability.** D1 joint tests with finite complete-data df (lm-type routes, residual df) when r = 0 exactly
(identical estimates across imputations, e.g. imputed variables not in the model) and dfcom = 3. Rare. **P3.**

**Root cause.** Reiter (2007) expression with a = 0 and v* = 2 gives c1 = 0, and the a^2 / (c2 c1) term divides 0 by
0 (Python raises; mitml returns NaN).

**Fix** (`mi/pooling.py` new `reiter_df`, used by `d1`): c1 / c2 formed as (v* - 2) - 2a, (v* - 4) - 4a (exact when
v* = 2 or 4); a^2 = 0 -> z = 1/c2, v = v* - 4a (the limit; along a -> 0 with v* = 2 the term -> -2a/c2 -> 0); exact
pole c1 = 0 or c2 = 0 with a > 0 -> v = 4 (1/z -> 0); |z| overflow -> 4; z = 0 / NaN or v <= 0 -> typed
`nonestimable / reiter_domain` (new reason; v1.5.0 mislabelled negative df as `reiter_t_lt_4`).

**Tests:** `test_SX150_AUD_006_D1_reiter_df_matches_exact_rational_reference` (210 points: dfcom 1..10 x 3 designs
x 7 spreads incl. tiny-r family), `..._audit_counterexample_is_a_typed_refusal_outside_the_domain`,
`..._tiny_r_next_to_vstar_2_is_refused_where_mitml_jumps_to_4`, `..._reiter_df_poles_and_limits_closed_form`,
`..._positive_control_pf06_regular_values_unchanged`. Worst df2 relative error vs exact rationals 3.3e-14.
(Updated after OWN-151-03: the fix workstream rewrote the two middle tests, which first asserted the limit v* = 2 /
continuity; see WS_FIX_NOTES.md G5-N1. The red run of the final tests on 241076d is
`evidence/work/evid_extra/aud006/red_final_pooling_AUD006_010_004_on_v150.txt`: 150 failed / 77 passed; the archived
`evidence/work/mcar/redgreen/red_test_v151_mcar_pooling.txt` belongs to the earlier version of the tests.)

**Oracles.** Exact rational Reiter / Li et al. (oracle_exact.py) and native mitml 0.4-5 `.D1` (mitml is itself
wrong at v* = 2 with subnormal a^2: df2 4 instead of ~2; recorded).

**Owner decision needed (applicability domain).** The Reiter expression is derived by matching moments that exist
only when c2 = v* - 4(1 + a) > 0. For small dfcom it returns, as in mitml, negative values (now refused) but also
POSITIVE values outside that domain that are not meaningful (e.g. dfcom 3, k(m-1) = 5, r = 1: df2 = 14.8 > v* = 2;
dfcom 2, r = 5: 71.9). The candidate keeps v1.5.0 / mitml behaviour for positive values (no method change).
Options: (A) keep (current); (B) refuse with `reiter_domain` whenever c2 <= 0 and r > 0 (r = 0 keeps v*); (C) refuse
whenever c2 <= 0 (also r = 0 for dfcom <= 5 — a new refusal of cases v1.5.0 / mitml accept). Recommendation: B, with
the table in `expected_exact.json` as evidence; needs owner approval as a method/domain change.

## SX150-AUD-010 — D2 near-zero r OverflowError (P3, confirmed)

**Reproduction.** `d2([1e-160, 2e-160], 1)` -> `OverflowError (34, 'Result too large')` (round 2 probe, reproduced).

**Root cause.** `(1 + 1/r) ** 2` raises in Python when the result exceeds binary64 (R gives Inf).

**Fix.** `w * w` (overflows to +inf, never raises): df2 = inf, F(k, inf) = chi-square(k)/k, with a note. Same defect
fixed in `d1` with infinite complete-data df (Li et al. formula, both t > 4 and t <= 4 branches) — adjacent.

**Tests:** `test_SX150_AUD_010_D2_tiny_equal_ordinary_large_statistics` (7 cases), `..._audit_counterexample_overflow`,
`..._adjacent_D1_infinite_dfcom_tiny_r_overflow`. Oracles: native mice `D2.chisq` / mitml `.D2` / `.D1` (R gives
df2 = Inf), exact 60-digit D2 algebra, R pchisq limit.

**Adjacent observation (not fixed, P4 proposal):** D2's riv is computed from square roots of the statistics; for
huge, nearly equal statistics (1e300) the sqrt differences sit at one ulp and riv is ill-conditioned (exact 4.1e267,
native and app 5.0e268). Identical to native mice; not an overflow. A difference form (d_i - d_j)/(s_i + s_j) would
fix it but changes pinned PF06 arithmetic: proposed for a later release / owner choice.

## Other pooling helpers reviewed (`mi/pooling.py`)

pool_scalar / barnard_rubin_df (fixed: AUD-003 + adjacent 1-5), pool_vector (inherits pool_scalar; check_covariance
fixed), contrast (rounding clamp of L'UL correct), joint / d1 (fixed: AUD-006, AUD-010 adjacent), d2 (fixed AUD-010;
riv conditioning observation), log_p_t / log_p_f / t_quantile (checked with df 1e10..1e300 and df 1e-319: scipy
stdtr / fdtrc accurate at huge df; t_quantile returns +-inf when the df -> 0 quantile is out of range — correct), FMI
(fixed riv overflow), df caps: none exist in pooling (mice 3.20 has no lambda floor; PF06 pins it). There is no D3 in
the code base.

## Timing (AUD-001, GUI thread) — `redgreen/AUD001_timing.txt`

| PF02 MAR + offset | v1.5.0 | candidate |
|---|---|---|
| 0 | ok 25.39183885060288, 35 it, 0.82 s* | ok 25.391838850602873, 35 it, 0.79 s* |
| 1e5 | ok 25.391703048349367 (wrong at 5e-6), 3,264 it, 1.22 s | ok 25.391838850602873, 35 it, 0.02 s |
| 1e7 | refused nonconvergence after 100,000 it, 38.7 s | ok 25.391838850602866, 35 it, 0.02 s |
| 1e8 | refused singular_covariance, 0.01 s | ok 25.391838850602866, 35 it, 0.02 s |

(* first call includes imports.)

## Test runs (counts)

New tests, candidate (green): `tests/test_v151_mcar_pooling.py` 247 passed; `tests/test_v151_mcar_mcar.py` 29 passed;
`tests/test_v151_mcar_category.py` 13 passed. Same files on 241076d (red, `PYTHONPATH=<v1.5.0 build worktree 241076d>/src`):
pooling 62 failed / 185 passed (passes = positive controls and grid points v1.5.0 already handled), mcar 18 failed /
11 passed, category 10 failed / 3 passed (the R round trip, data_files and `same_level`-free positive control pass on
v1.5.0: the R bridge was already typed). Raw: `redgreen/red_*.txt`, `redgreen/green_*.txt`.

Existing tests for every changed module (candidate, `redgreen/existing_*.txt`, `existing2_*.txt` after the last
pooling edit): test_v150_mi_mcar 12, mi_predeclared 6, mi_missingness 13, mi_plan 27, pool_pf06 186, pool_records 12,
mi_diagnostics 4, mi_mc 1, mi_mnar 9, mi_store 15, mi_engine 14, teach_sim 94, docs 18, kit_cases 10, rcode_routes 85,
migui_plan_gui 2, migui_gui 8, migui_pf15 8, migui_store 1, migui_explorer 2, migui_persist 2, migui_sens 1,
longitudinal_preflight 3 — 533 passed, 0 failed, 0 skipped (R present). Not the full suite.

## Files touched outside the MI core

- `src/statexplore/gui/pages/missing_data.py` (parse_codes / parse_rules / `_value` / `_is_text`, one call site) —
  merge risk with any workstream editing the Missing data page.
- `src/statexplore/mi/diagnostics.py`, `src/statexplore/mi/engine.py` (import + use `level_key`; no behaviour change).
- `mi/routes.py` NOT edited; `mi/store.py` NOT edited (its `_key` is equivalent to `level_key`; could be unified by
  the store owner).

## Proposed kit / ATA checks

- Kit: MCAR invariance (PF02 vs PF02 + 1e8 vs one variable x 2^20) and constant-column typed refusal.
- Kit: MI overview group comparison with text levels "01"/"1".
- Kit: MI robust-SE regression (HC3) with rho ~0.999 predictors pools (no asymmetric_covariance refusal).
- No accepted ATA contract output shape changed (no table / column / label changed; new note texts only in MI pooled
  records' notes lists and a new reason id).
