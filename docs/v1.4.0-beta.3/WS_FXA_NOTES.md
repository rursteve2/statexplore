# Workstream FXA — Beta.3 internal audit corrections (BETA3-AUD-01, -02, -06, -12)

Branch `b3/fxa`, based on the audited commit ad0010f. Audit report: `E:\sx_b3_work\aud\BETA3_INTERNAL_AUDIT_REPORT.md`.
Raw outputs: `E:\sx_b3_work\fxa\` (below: `fxa\`). "Red" = the audited tree ad0010f (`E:\sx_b3_aud\src`, run with
`fxa\t_red.bat` / `fxa\py_red.bat`); these findings are beta.3 regressions or beta.3 kit gaps, so beta.2 is not the
relevant baseline (beta.2 had no rule 2 and no case B3).

| ID | Sev | Status |
|---|---|---|
| BETA3-AUD-01 | P3 | fixed pending verification |
| BETA3-AUD-02 | P3 | fixed pending verification (owner confirmation requested that the detector is accepted inside rule 2) |
| BETA3-AUD-06 | P3 | fixed pending verification |
| BETA3-AUD-12 | P4 | fixed pending verification (bullets 1-3); bullet 4 is a disclosed coverage gap, unchanged |

Commits: `1018166` (rule, registry, builder message, tests, release-notes rows), `0fd784a` (kit case B3, D03 tests),
plus this file.

## BETA3-AUD-01 — two-category fits flagged "not converged"

**Red (ad0010f).** Auditor: `aud\d03\app1.out`, `aud\d03\t1.out` (row K=2: `conv=1 it=0 dec=NA`, 3.05e-4 SE from the
MLE). Mine: `fxa\red\red_aud01_02_ad0010f.out`:
- `test_beta3_aud_01_two_category_comparison_is_the_converged_logistic_mle` FAILS: both fits
  `not converged to the maximum likelihood [multinom.fit.not_at_mle]: the design could not be rebuilt`;
- `test_beta3_aud_01_two_category_rule_equals_glm_binomial` FAILS: `convergence 1, newton_iter 0, decrement None`.

**Cause.** With two categories nnet fits one logistic output; `m$wts` has p + 1 weights (bias, coefficients), not
K (p + 1); the length guard returned "could not be rebuilt".

**What the other entry points do (checked).** Ordinary analysis: refuses fewer than three observed categories
(`builders.py:1278`, controlled message, unchanged). Discovery: invalid row "only 2 outcome categories"
(`rcode.py:365`, unchanged). The rule itself is reached with K = 2 by Model Comparison (common sample keeps two
categories; no category refusal there, as in beta.2) and by AMD validation refits (a training sample with an empty
level: nnet drops it, `m$lev` has 2 entries). Type II reduced models and null models have the same outcome as their
model, so K ≥ 3 there.

**Decision.** Fix the rule (any K ≥ 2) rather than add a comparison refusal: beta.2's comparison accepted two-category
common samples (reported converged), a two-category multinomial is a valid model whose MLE is the binary logistic
MLE, and the validation-refit path cannot be "refused" without failing a draw. A comparison refusal would be a new
restriction outside corrective scope.

**Fix** (`analysis/multinom_rule.py`, `sx_mn_polish`). For K = 2 the expected weight count is p + 1, the weight matrix
is `rbind(0, m$wts)` and the polished weights are written back as that single row.

**Green.** `fxa\green_aud01_02.out`; tests in `tests/test_b3_fxa.py`:
- `test_beta3_aud_01_two_category_comparison_is_the_converged_logistic_mle` — app-level Model Comparison: converged,
  no flag; logLik = statsmodels Logit = numpy K = 2 Newton (abs 1e-7); nested LR = 2 Δll.
- `test_beta3_aud_01_two_category_rule_equals_glm_binomial` — R level: two-level outcome (ill-scaled, Newton steps > 0),
  three-level factor with an empty level, factor predictor: coefficients within 1e-6 SE of `glm(binomial)` (tight
  control) and of the numpy reference, SE rel 1e-6, logLik equal. Scratch: `fxa\proto.out` (4 seeds: max |ΔB|/SE
  ≤ 6.5e-14 vs glm).
- `test_beta3_aud_01_other_entry_points_refuse_or_handle_two_categories` — preservation control (passes on red too).

## BETA3-AUD-02 — separation reported converged

**Red (ad0010f).** Auditor: `aud\d03\t2.out` (8 separated sets, `conv=0`). Mine (`fxa\red\red_aud01_02_ad0010f.out`):
`..._separation_is_flagged_and_agrees_with_an_independent_lp` FAILS (`sep1`: convergence 0);
`..._app_paths_flag_separation_never_converged` FAILS (only "possible separation", no identifier);
`..._statements_and_constants_agree` FAILS (no `SEPARATION`). The zero-false-flag test fails on red only because the
new R functions do not exist (structural; it is a no-regression control).

**Option chosen: a reliable detector** (preferred in the brief), not a disclosure. Design (R text in
`MULTINOM_R_HELPERS`, Python constants `SEPARATION`, `MN_FLAT_TOL`):
1. **Exact decision.** No finite MLE iff a direction D (reference block 0) has x_i'(D_{y_i} − D_k) ≥ 0 for every row
   and category, strictly for one (Albert & Anderson 1984). Decided by Konis's linear program — the one
   `detectseparation` solves for binary outcomes — on the augmented rows (e_{y_i} − e_k) ⊗ x_i: maximise Σ Zc subject
   to Zc ≥ 0, −1 ≤ c ≤ 1; separated iff max(Zc) > 1e-7. The rows are built in an orthonormal basis (×√n) of the
   design's column space computed from the SVD of the centred, scaled columns, so aliased directions cannot produce a
   spurious nonzero optimum and offset/scale cannot hide a direction.
2. **Solver.** `lpSolveAPI` directly (shipped: dependency of `detectseparation`'s ROI plugin, in `packages.lock.json`).
   `detectseparation`'s ROI route builds the same program but took 1.7 / 7.4 / 24 s at n = 2000 / 5000 / 10000, K = 5
   (direct: 0.09 / 0.14 / 0.37 s); its `lpSolveAPI` implementation returned FALSE on a separated n = 10000 set
   (`fxa\time2.R`, `fxa\time3.R`). If `lpSolveAPI` is missing or the LP fails, the fit is not presented as
   converged (reason "the separation check failed: …").
3. **When it runs (screen).** Whenever the fit is not stationary, OR the flatness (smallest eigenvalue of the
   information at the estimate relative to the information at B = 0; affine invariant) is ≤ 1e-8, OR the last Newton
   step dropped a direction (rank below (K − 1)·rank(X)). Derivation: along a separating direction v,
   v'Iv ≤ max δ · v'g and v'I₀v ≥ max δ² / (2K), so the decrement bounds the flatness by 2Kλ²: a separated fit with
   λ ≤ 1e-6 has flatness ≤ 2e-12·K, ≥ 1e4 below the screen. The bound needs the full Newton decrement; when the step
   dropped a direction (near-collinear designs, e.g. x = 1000 ± 0.001) the rank trigger runs the LP instead (found by
   the random-set comparisons: an earlier version without it missed one such set in each, `rand\r260`, test set `r044`).
4. **Result.** Separated: `converged = FALSE`, identifier `multinom.fit.separation` (stored as `sx_mn$id`, used by
   `sx_mn_flag` and the ordinary builder's message), reason "no finite maximum likelihood estimate exists: the
   predictors completely or quasi-completely separate the outcome categories (exact linear-programming check) …",
   nnet's estimate kept (beta.2's numbers, now flagged), status warning; the inherited "possible separation" warning
   stays. Stored diagnostics gain `flatness`, `separation`, `id`.

**Green** (`tests/test_b3_fxa.py`, `fxa\green_aud01_02.out`):
- `test_beta3_aud_02_separation_is_flagged_and_agrees_with_an_independent_lp` — oracle: scipy HiGHS LP written in the
  test from the definition, design built in Python, aliased directions removed by SVD. 11 separated sets (auditor's 8
  complete / quasi generator re-implemented, K = 2, empty factor cell, near-collinear split) all flagged; 7
  overlapping sets (strong effects, ill-scaled, K = 2) unflagged; 120 random small sets: verdicts equal the oracle
  for every set (both verdicts well represented).
- `test_beta3_aud_02_no_false_flags_on_the_d03_sweep_and_pf024` — the D03 sweep generator (200 fits, ratios 1..1e8,
  centred / offset 50 SD) + PF024 SX001 (age10, raw Age): 0 flagged, the LP forced on every fit says the MLE exists,
  min flatness 0.198 (≥ 1e4 × screen).
- `test_beta3_aud_02_app_paths_flag_separation_never_converged` — ordinary analysis (message, table, stored
  diagnostics), Model Comparison (only the separated model flagged), Discovery (separated rows carry the identifier
  in their flags, others none).
- `test_beta3_aud_02_statements_and_constants_agree` — R text = Python constants; C42 registry limitation names the
  identifier; module docstring; release notes.
- Scratch evidence: `fxa\sweep_check.out` (226 non-separated fits incl. the auditor's t1 fixtures, 0 flagged, 0 LP
  positives, min flatness 0.198); `fxa\oracle.out` (300 random sets, 89 separated, 300 / 300 agree with the
  oracle); `fxa\proto.out` (n = 5000, K = 5 separated fit: 0.90 s in total).

**Statements made true.** Module docstring (step 4 added, the untrue "e.g. complete separation: no MLE exists" clause
removed), C42 registry limitation (new line naming `[multinom.fit.separation]`), release notes: summary row (§1),
§2 items 5a / 5b, §9 item 2 (now: changed, owner confirmation requested).

**Not changed / for others.** `WS_D03_NOTES.md` lines 91, 137, 328-330 describe the pre-fix behaviour (D03
workstream's notes; superseded by this file). The capability register has no row for `multinom.fit.separation`
(registers are generated by `make_registers.py`, FXB / integrator). `manual_acceptance_v1.4.0.md` §4.10 is unaffected
(an ill-scaled, non-separated fit).

## BETA3-AUD-06 — p-values and intervals outside the kit comparison

**Red.** Auditor: `aud\kit\run_mut_p.out` (one-sided Wald p, CI at 9 SE, Type II `lower.tail = TRUE`: kit PASS).
Mine: `fxa\red\red_kit_mut_p_ad0010f.out` (same mutation, `fxa\mut_kit.py mut_p`: ill_scaled_mle, ratio_1e8,
type2_k4 all PASS); `fxa\red\red_test_d03_type2_mut_old_tests.out` and `..._wald_mut_old_tests.out` (the audited
`tests/test_b3_d03.py` passes 22 / 22 under the Type II p mutation and under the one-sided Wald p mutation).

**Fix.** Kit (`acceptance/cases_b3.py`), no new check id, count unchanged (330): `_wald_ok` (every coefficient row's
z and two-sided p vs scipy on the oracle's B / SE, abs 1e-5; both 95 % CI bounds within 4e-6 SE on the log scale, a
bound beyond exp()'s range must be no value / 0 / inf); `_lr_ok` (LR vs oracle abs 1e-6, df, p = scipy upper tail of
the oracle LR abs 1e-6 and of the row's own LR abs 1e-12). Used in `B3.d03.ill_scaled_mle` and `B3.d03.ratio_1e8`
(Wald rows + the model LR test of "Model fit" against an oracle null fit) and `B3.d03.type2_k4` (Wald rows + Type II
p of x, g, x:g). `tests/test_b3_d03.py`: `_compare_coefs` asserts z and two-sided p (CI bounds were already
asserted); the scale-ratio test asserts the model LR p and each Type II p; the K = 4 test asserts the Type II p.

**Green.** Kit case B3 from source: `fxa\acc_b3_only.out` — PASS 23 / 23 (`acc_b3.bat --only B3` = `python -m
statexplore --acceptance --fixtures E:\sx_a5_work\ata\kitfx --out E:\sx_b3_work\fxa\acc --only B3`). Mutations now
fail: `fxa\mut_p.out` (all three checks FAIL), `fxa\mut_p_type2only.out` (Type II only: exactly `B3.d03.type2_k4`
FAILS, on "Type II p = upper chi-square tail"), `fxa\mut_test_d03_wald.out` (12 of 22 tests FAIL),
`fxa\mut_test_d03_type2.out` (11 of 22 FAIL). Contract: ids, count and the b2-1 / earlier digests unchanged
(`tests/test_b3_kit.py` 10 passed, `fxa\t_b3_kit.out`).

## BETA3-AUD-12 — minor kit oracle weaknesses

**Red.** Auditor `aud\kit\probe_static.out`; mine `fxa\red\red_kit_family_ad0010f.out` (gamma / quasipoisson added
to the rules-5 change set: `B3.d03.family_scope` PASS).

**Fix** (`acceptance/cases_b3.py`):
- `B3.d03.family_scope`: "every other family" now iterates over all engine families (`discovery.space.FAMILIES`) plus
  `lmm` / `gee`, and asserts gamma and quasipoisson are among them.
- `B3.c23.historical_not_recorded`: the forged 0.10 claim must be refused with exactly
  `TypedResultError: stored typed record differs from its result (edited or stale record)` (any other exception no
  longer passes).
- `B3.d03.history_validation_replay`, `B3.val.mid_draw_replay`, `B3.val.multinomial_partial`: `_replay_facts` —
  exit 0, zero FAIL, every check PASS except NOT APPLICABLE optional archive files ("file …") or the documented
  UNAVAILABLE multinomial coefficient estimand, and at least 200 / 120 / 100 PASS (observed 208 / 134 / 109).
- Bullet 4 (no kit check compares a current multinomial Discovery row / Model Comparison / validation refit with the
  MLE) is the disclosed coverage gap of WS_KIT_NOTES `:86`; source tests cover it. Unchanged.
- Added to the existing `B3.d03.not_at_mle_flagged` (AUD-02 coverage, no new id): the R text / registry carry
  `multinom.fit.separation`, and a completely separated inline data set is flagged with it, converged FALSE.

**Green.** `fxa\mut_family.out` (both family mutations FAIL `B3.d03.family_scope`), `fxa\mut_static.out` (an
all-NOT-APPLICABLE replay and a NOT-APPLICABLE core check fail the replay facts; a non-specific error fails the forged
fact), kit B3 PASS 23 / 23.

## Tests run (this branch)

| Command (`t_fxa.bat <label> …`) | Result |
|---|---|
| `tests\test_b3_fxa.py` | 7 passed (`green_aud01_02.out`); red at ad0010f 6 failed, 1 passed (control) |
| `tests\test_b3_d03.py` | 22 passed (`d03b.out`) |
| `tests\test_b2_stat_multinom.py` | 4 passed |
| `tests\test_w1_08_compare.py` | 8 passed |
| `tests\test_w1_02_stats.py` | 50 passed |
| `tests\test_b3_kit.py -p no:randomly` | 10 passed |
| `tests\test_v134.py` | 35 passed |
| `tests\test_v135.py` | 210 passed |
| `tests\test_pb_d10.py` | 9 passed |
| `tests\test_discovery_families.py` | 8 passed |
| `tests\test_b3_val.py` | 27 passed |
| `tests\test_a7_valid.py` | 50 passed |
| `tests\test_b3_docs.py` | 6 passed |
| kit case B3 from source | PASS 23 / 23 |

## Functions touched outside the obvious area (merge risk)

- `analysis/builders.py` `_multinom_reg`: the non-convergence message uses the fit's own identifier (`m$sx_mn$id`)
  instead of the constant `sx_mn_id`.
- `core/registry.py` C42 `limitations`: one line added.
- `acceptance/cases_b3.py`: `_vs_reference`, `_mle_check`, `_d03_k4`, `_d03_flag`, `_d03_family`,
  `_d03_hist_validation`, the C23 historical check, the VAL replay facts; new helpers `_wald_ok`, `_lr_ok`,
  `_replay_facts`, `NA_ALLOWED`, constant `SEPARATION`.
- `tests/test_b3_d03.py`: assertions added (no existing assertion weakened).
- `docs/v1.4.0-beta.3/RELEASE_NOTES_v1.4.0-beta.3.md`: §1 row Decision 2, §2 items 5a / 5b, §9 item 2.

## Kit suggestions for the integrator

- Register row for `multinom.fit.separation` (capability register; `make_registers.py`) next to
  `multinom.fit.not_at_mle`; the kit check `B3.d03.not_at_mle_flagged` now covers it.
- Optional: a kit fact for a two-category Model Comparison (AUD-01) — covered by source tests only.

## Observations (not changed; for the owner)

- **Rule 2 and extreme offsets.** With a predictor ~1e6 SD away from zero (x = 1000 ± 0.001) the equilibrated
  Newton step drops the direction and the fit ends "not converged [multinom.fit.not_at_mle]" (honest, but not
  polished; 2 of 300 random sets, `fxa\r142.R`). Centring inside the Newton step would fix it; that changes rule 2's
  numerics beyond these findings, so it is reported, not done.
- **Typed record of a separated fit.** For the separated ordinary fit the typed-record builder raises "relative risk
  ratio: two-sided interval with a missing bound" (an RRR bound overflows). The audited tree raises the same
  (`fxa\red\red_typed_record_separated_ad0010f.out`); not caused by this change. Worth a look by the D03 / typed
  owners.
