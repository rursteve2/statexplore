# v1.5.1 workstream `teach` — teaching, educational design code, p-value text

Branch `v151/teach` from 6cb4473 (= v1.5.0 build 241076d + records). Baseline for every red run: `<v1.5.0 build worktree 241076d>`
(241076d, read-only). Evidence: `evidence/work/teach/` (`repro_base.json` = the round 3-5 audit probe
`in/rounds/remaining/reproduce.py` run unmodified against 241076d; `redgreen\*_red.txt` / `*_green.txt`).

Test files (all new): `tests/test_v151_teach_design.py`, `tests/test_v151_teach_sim.py`,
`tests/test_v151_teach_report.py`, `tests/test_v151_teach_mi.py`, `tests/test_v151_teach_content.py`.
Fixture: `tests/fixtures/v151/SX150-AUD-015/` (generator, expected values, README).

| file | green (candidate) | red (241076d) |
|---|---|---|
| test_v151_teach_design.py | 42 passed | 40 failed, 2 passed (both positive controls: two-proportion scan consistency, equivalence full-script self-check) |
| test_v151_teach_sim.py | 42 passed | 42 failed (incl. the positive control, which only fails because the key was renamed; same value) |
| test_v151_teach_report.py + _content.py + _mi.py | 56 passed | 34 failed, 22 passed (passes = positive controls and capability checks that already held, listed in `report_content_mi_red.txt`) |

Commands: green `cmd.exe /c 'evidence/work/t_teach.bat L tests\test_v151_teach_<x>.py'`; red the same with
`evidence/work/teach/base_t.bat` (PYTHONPATH = `<v1.5.0 build worktree 241076d>/src`).

---------------------------------------------------------------------------------------------------------------------

## SX150-AUD-015 — educational research-design R code labelled EXACT but recruitment / clusters differ (P2)

**Reproduction (241076d).** `repro_base.json`: two groups d = 0.5, ratio 2, attrition 0.2, m = 10, ICC 0.05: app
n1 = 48, n2 = 96, recruited 180 (60 + 120), clusters 9 + 18 = 27; generated code printed `ceiling(n / (1 - 0.2))` = 60
("per arm", first arm only) and `ceiling(n * de / 10)` = 7 (analysable n of one arm, attrition ignored). ANOVA f = 0.25,
k = 3: app N = 159, recruited 201 (67/arm), clusters 30; code printed 199 (total mislabelled "per arm") and 24.
Status `EXACT_EQUIVALENT` in both.

**Reachability.** GUI: Research Design page > code window > "Your analysis in R" tab (default tab;
`gui/edu_code_panel.install(design=...)` -> `export.edu_code.for_result(None, design=report)`). Every design with
attrition > 0 or cluster size > 1 and (two arms / ANOVA / clusters) printed wrong counts. The app's own displayed
numbers and the full reproducibility script were right.

**Severity.** P2 confirmed: a false exact-equivalence claim on planning numbers a user may copy into a protocol.

**Root cause.** `export/edu_code_routes/design.py` wrote its own simplified recruitment lines instead of the app's
rule (design/power.recruited_arms / cluster: per-arm ceiling, clusters of the RECRUITED arm).

**Fix.** `export/edu_code_routes/design.py`: `arms_at(n)` (analysable per arm), `recruit()` and `clusters()` in exact
whole-number form, `plan_at(n)` printing analysable / recruited / clusters / participants per arm and in total, for the
minimal n and the planned n; scope note (MDE and curve values are in the Full reproducibility code); illustrative curve
limited to <= 200 sizes. If R's double arithmetic cannot be guaranteed exact for the entered decimals (products >= 2^53,
only absurd API inputs), the status becomes `EQUIVALENT_ESTIMAND_DIFFERENT_METHOD` with a disclosed difference
(`design.power.r_exact_counts` / `r_exact_n2`).

**Tests.** `test_SX150_AUD_015_edu_design_reproduces_full_recruitment_plan_in_fresh_R[...]` (26 configurations:
one/paired/two-sample t with ratios 1, 0.5, 1.1, 1.5, 2, 3, one-sided and negative effects, one/two proportions above
and below, correlation +/- and one-sided, ANOVA k = 3/4/5, regression overall / incremental, chi-square; attrition-only,
cluster-only, combined, none; exact attrition / allocation / ICC boundaries; tiny effects d = 0.05 / 0.06; with and
without planned n), `..._audit_counterexamples_exact_values`, `..._status_downgrades_when_R_arithmetic_cannot_be_exact`,
`..._scope_note_and_bounded_plot`, `..._fixture_expectations`.

**Oracles.** Each generated script is parsed and then run in a FRESH `Rscript --vanilla` (no app, no worker): native R
power functions find the minimal n (must equal the app's) and power (rel 1e-6); the per-arm plan printed by R must
equal independent `fractions.Fraction` arithmetic on the entered decimals AND the app report, per arm and total.

**Supplementary native red (added 2026-12-14 after the independent test-evidence review).** The archived
`design_red.txt` main-test failures on 241076d come from the v1.5.1-only R helper `plan_at`, not from the defect. The
right-reason red is `evidence/work/evid_extra/aud015/native_red.py`: the generator of each tree writes the script for
the two audit cases, a fresh `Rscript --vanilla` runs it, and the printed numbers are compared with
`fractions.Fraction` arithmetic. 241076d (`base_241076d.json`): R prints 60 / 7 for two groups (exact plan 180
recruited, 27 clusters) and 199 / 24 for the ANOVA (exact 201, 30), labelled EXACT_EQUIVALENT. Candidate
(`cand_86f4f34.json`): R prints 60 / 120 / 180 recruited, 9 / 18 / 27 clusters and 67 x 3 = 201, 10 x 3 = 30.

**Linear n search (static concern).** App: galloping + bisection (two proportions: vectorised exhaustive scan to
MAX_N = 100,000), unchanged. Educational script: linear `while` from the smallest valid n (ANOVA in steps of k) — kept
for clarity; bounded because code is generated only for a report whose minimal n exists below MAX_N. Measured worst
case (one-sample d = 0.0095, n = 86,970): 7.3 s in R; two-group ratio 1.5 d = 0.02 (n = 32,705): 0.65 s. v1.5.0's plot
additionally evaluated every n up to 2n (about 174,000 calls in that case); now at most 200.

## SX151-TEACH-A01 (adjacent, new) — the app's own rounding at exact whole-number boundaries (P3)

**Found while building the integer oracle for AUD-015.** `math.ceil(n / (1 - attrition))`, `ceil(ratio * n)` and
`ceil(n * DE / m)` were evaluated in binary floating point: 21 / (1 - 0.3) = 30.000000000000004 -> 31 recruited (true
30); 1.1 x 50 -> n2 = 56 (true 55); 100 x 1.1 / 2 -> 56 clusters (true 55). GUI-reachable (attrition 3 decimals, ICC 4,
ratio 3 decimals); e.g. attrition 0.3 is wrong at arms 21, 42, 84, 161, ... (7,202 of the 197,901 combinations attrition 0.01-0.99 x n 1-1999 checked). Effect:
one participant / cluster per arm too many, or n2 one too large (power then slightly overstated; the minimal n can be
one too small). The full reproducibility R scripts repeated the same floating-point expression, so their self-check
agreed with the app (false agreement).

**Fix.** `design/power.py`: `entered()` (shortest repr decimal of the entered float as a Fraction), `inflate()`,
`clusters_for()`, `design_effect_exact()`, `n2_exact()` (used by `_n2`, `recruited_arms`, `recruitment`, `cluster`,
the vectorised two-proportion scan); `design/equivalence.py` (`_n2`, `recruitment`). R generators (`r_code` of both
engines and the educational script) use whole-number forms `ceiling(x * Q / (Q - P))`, `ceiling(n * P / Q)`,
`ceiling(x * DN / (m DD))` (`r_recruit_def`, `r_n2_def`, `r_clusters_def`). Values off the boundaries are unchanged
(all existing design tests pass, including PF007 / PF015 fixtures and the R self-check tests).

**Tests.** `test_SX151_TEACH_A01_app_rounds_exact_boundaries_exactly[...]` (6), `..._two_prop_scan_uses_exact_n2`,
`..._equivalence_recruitment_exact`, `..._full_reproducibility_script_self_check_ok_at_boundaries[...]` (3, fresh R),
`..._equivalence_full_script_counts_exact`. Oracle: Fraction arithmetic and hand values (21/0.7 = 30 etc.).
**Note for the owner:** this changes app output at exact boundaries (one fewer recruited / cluster / n2); historical
design reports are not stored records (recomputed from the specification), so nothing stored changes.

## SX150-AUD-016 — SIM11 interval labelled `ci90` at every alpha (P2 proposed -> P3 actual)

**Reproduction (241076d).** seed 7, 100 reps: alpha 0.05 / 0.10 / 0.20 all return keys `ci90_low` / `ci90_high`
(actual levels 90 / 80 / 60 %); the Teaching Studio prints the keys verbatim ("One simulated sample").
**Reachability.** GUI Teaching Studio > Simulations > SIM11 with a non-default alpha. Simulation results are not stored
in projects or exported (only `record()`: parameters / seed / counts); no saved artefact depends on the keys
(grep of src, tests, contracts: only simulate.py). **Severity.** P3: a wrong label in a teaching display; decisions and
numbers were correct. Proposed P3 (audit P2).
**Fix.** `teaching_library/simulate.py`: one-sample keys `ci_low`, `ci_high` + explicit `ci_level` (= 1 - 2 alpha);
`SimResult.labels` (new optional field) with dynamic labels ("lower end of the 80% interval (TOST)"); notes state the
level and that the ordinary test uses a fixed two-sided 0.05; `alpha` control now `< 0.5` (open upper bound): alpha =
0.5 (a 0% zero-width interval) is refused by the existing typed `SimError` naming the control ("must be < 0.5").
Title "Equivalence and noninferiority" -> "Equivalence (TOST) vs a non-significant test"; assumptions say noninferiority
is not simulated (taught in C39 / Research Design). `gui/pages/teaching_studio.py` shows the labels (empirical,
reference, one-sample lists). Old keys are not kept: nothing historical reads them.
**Tests.** `test_SX150_AUD_016_sim11_interval_level_matches_native_R_for_every_alpha` (alpha 0.0001 ... 0.4999; native R
`t.test(var.equal = TRUE, conf.level = 1 - 2 alpha)` on the same seeded first sample, rel 1e-10),
`..._degenerate_alpha_refused[0.5, 0.50001, 0.6]`, `..._title_matches_tost_scope_and_fixed_ordinary_alpha`,
`..._decisions_unchanged_positive_control` (same values as v1.5.0's `ci90_*`), `..._gui_shows_dynamic_level`.

## SX150-AUD-017 — SIM10 unconditional bias statement (P3)

**Reproduction.** seed 7, 200 reps, m = 5, rho = 0, MAR: CC bias 0.0069 (MCSE 0.0059), expected 0; note said "the
complete-case mean is biased; under MNAR both are biased". **Fix.** `simulate.py`: `sim10_notes()` builds the
statement from mechanism / rho / strength (MCAR: no bias expected; MAR with rho = 0 or strength 0: NOT expected to be
biased; MAR otherwise: CC expected biased, MI approximately unbiased; MNAR strength 0: effectively MCAR; MNAR otherwise:
both expected biased, bias grows with strength); a Monte Carlo uncertainty note (compare with MCSE); new reference
`expected_bias_complete_case` (analytic for this DGP, Gauss-Hermite, `expected_cc_bias()`). Numerical engine unchanged.
**Tests.** `test_SX150_AUD_017_sim10_note_is_conditional_on_the_setting[...]` (27: 3 mechanisms x rho 0.6/-0.6/0 x
strength 1.5/-1/0), `..._expected_cc_bias_reference_and_mc_agreement[...]` (7; oracle: brentq + scipy `quad` on the
normal density, simulated CC bias within 4.5 MCSE), `..._audit_counterexample_rho0_mar`. Exploration of all 18
combinations (`explore\s10.py`): every simulated CC bias agrees with the analytic value.

## SX150-AUD-018 — "p = < 1e-300" in teaching reports (P3)

**Reproduction.** `fact_line(Fact(p=0, log10_p=-400))`: clinical / general "effect: p = < 1e-300 (log10 p = -400.00)";
APA "p < .001". **Root cause.** `f"p = {fmt_p(...)}"` where fmt_p may return a bound. **Sibling sites found and fixed:**
`render.fact_line` adjusted p, `analysis/teaching_finder.py` (3 sites: search examples, adjusted p, assessment detail),
and lesson crosscutting.X14 (see C01). `analysis/reporting.fmt_p_text` already handled bounds (kept; now passes the
log tail for custom floors). **Fix.** New `core.numfmt.p_phrase()` (single authority: "p = x" or "p < bound (log10 p =
...)"); used by `render.fact_line`; `teaching_finder._pp`. **Tests.** `test_SX150_AUD_018_*` (11): every style, adjusted
p, positive control, every rendered lesson (126 x 4 levels) and report style scanned for "= <digit".

## SX150-AUD-019 — custom p floor rounded into a false bound (P3 provisional -> P4 actual, API only)

**Reproduction.** `Policy(p_floor=1.49e-10)`, p = 1.4e-10 -> "< 1e-10" (false). **Reachability.** Not GUI-reachable:
`gui/preferences._DISPLAY_FIELDS` persists only mode / sig / max_sig / decimals / apply_to_exports; p_floor exists only
in the API (validated). Proposed P4. **Fix.** `numfmt._floor_text`: the exact shortest round-trip text of the floor
(1e-300 unchanged). Sibling: `numfmt._bound_text` stated a reference ROUNDED (e.g. "> 0.1235" for a level 0.123456 when
p was 0.12346); now the exact level when the formatted one is not exact (default references 0.1/0.05/0.01/0.001
unchanged). `reporting.fmt_p_text` passes log10 p to fmt_p, so a custom floor keeps the log tail. Display only; no
inferential value changed. **Tests.** `test_SX150_AUD_019_*` (10): floors 1.49e-10, 1e-10, 2.5e-50, 9.99e-5,
1.234567e-20, 1e-300, 5e-324 with p at / either side; exact-rational truth of the bound; log tail consistency.

## V150-REV-05 — p within rounding of a user alpha displayed as alpha (P4 carried) — fixed

`gui/result_view.table_cells`: a table row that records its own significance level (`alpha` column together with
`ci_level` / `bound_level`: the equivalence / noninferiority tables of analysis/margin.py) passes it to `fmt_p(refs=)`;
a Cronbach's alpha column is not used. `analysis/reporting.margin_results` passes the row alpha to `fmt_p_text(refs=)`.
p = 0.0249996 vs alpha 0.025 now shows 0.0249996. **Tests.** `test_V150_REV_05_*` (10; oracle: exact side of alpha).
**Residual:** Word / PDF exports (`export/exporters.py`, v1.4 text profile, byte-frozen by V15-PREC01) still print
4 decimals; the opt-in display-policy export path also calls `fmt_cell` without the alpha. Not changed (shared file,
frozen profile) — integrator / owner decision.

## SX151-TEACH-A02 (adjacent) — teaching APA style rounded onto / across .05 (P3)

`render.apa_p(0.0499996)` -> "p = .050" (reads as not significant). Fixed: digits are added until the shown value is on
the same side of every conventional level as p ("p = .0499996"). Tests `test_SX151_TEACH_A02_*` (11). **Not fixed
(same pattern, inherited stored text):** `analysis/interpret.py:16` and `analysis/teaching.py:538` (`p = {p:.3f}`) are
v1.4 inherited interpretation texts stored with results — changing them changes stored / ATA-checked bytes; owner /
integrator decision.

## V150-REV-06 — plan-only MI educational code labelled EXACT (P4 carried) — fixed at the record route

Reachable only through a stored record with a plan and no app binding (legacy key `mi_plan_edu`, or `mi_edu` without
`app`; production always writes `app`). `export/edu_code.for_result` now labels such records
`EQUIVALENT_ESTIMAND_DIFFERENT_METHOD` with `PLAN_ONLY_DIFFERENCES` (`edu_code_routes/mi.plan_only_status`). The
generator `for_plan()` itself is unchanged because two accepted v1.5.0 tests assert its unbound status is EXACT
(`tests/test_v150_migui_pf15.py::test_R04_V15_PF15_MI_ADV_status_never_exact_and_unbound_record_keeps_rcode_contract`,
`tests/test_v150_rcode_routes.py` (the `for_plan` lm test, `s.status == EXACT_EQUIVALENT`)). **Integrator:** those tests
encode the label for direct generator calls; no user route reaches that label any more. Tests `test_V150_REV_06_*` (3).

## V150-REV-09 — pooled MI reports do not restate m, method, pooling (P4 carried) — fixed (Teaching Studio report)

`teaching_library/render.mi_disclosure()` adds to `result_report` of a stored `mi_pooled` result: "Multiple
imputation: m = 20 completed data sets (of N planned when different); imputation method(s): y: pmm, x: norm; the
analysis fitted in each completed data set and pooled by Rubin's rules (complete-data df: ...; sx-mi-pooling/1.0)" —
read from the sealed record only. Already present before: result `missing_data` text (m, plan id, Rubin's rules),
pooled table title (m), provenance line. Not changed: `analysis/reporting` (B-05 Methods text) does not handle the
`mi_pooled` kind (not typeable). Tests `test_V150_REV_09_*` (4).

## Verification items (Outstanding_Verification_and_Acceptance, teaching)

- SIM11 dynamic level: done (AUD-016). APA / clinical / general underflow: done (AUD-018; APA "p < .001").
- MI method / number / pooling disclosure: REV-09 above.
- **No internal Run control for educational code: confirmed.** `gui/edu_code_panel.py` buttons: Copy code, Save .R…,
  Copy required packages, Explanation, Export code + data… ; Teaching Studio code tab: Copy code, Save .R…. No import of
  rbridge / R console / worker in edu_code*, edu_code_panel, teaching_studio code tab (grep). The Teaching Studio "Run"
  button runs the numpy simulations only. Existing test `test_v150_teach_gui.py::test_R06_code_tab_copy_save_no_run_button`
  passes.

## Focused content review (lessons / exercises touching the changed routes) — adjacent findings, all fixed

Reviewed: power.P01-P12, power.EQ, concept.power_planning, method.C38, C39, concept.nonsig_vs_equivalence (18 lessons,
32 exercises: every numeric example and numeric answer recomputed); missing-data / MI lessons concept.missing_mechanisms,
crosscutting.X04, mi.MI01-MI15 (17 lessons, 28 exercises). Confirmed errors (tests in `test_v151_teach_content.py`):

- **C01** crosscutting.X14 (mathematical): "evaluates to p = < 1e-300 (underflow)" and "1 - pnorm(9) gives < 1e-300"
  — R returns exactly 0 (native R checked); kinds of `p_naive` / `p_cancel` -> estimate (shows 0).
- **C02** exr.P04.domain: premise false (p0 0.05 vs p1 0.10 gives n = 185, 9.25 expected events, no warning) -> p1 =
  0.15 (n = 53, 2.65 events, the app warns), design stated. Oracle: independent normal-approximation scan.
- **C03** exr.nonsig_equiv.outcomes: 90% CI -0.9..1.7 with 95% CI -1.1..1.9 impossible (ratio 1.154 < 1.1916) ->
  95% CI -1.15..1.95. Key unchanged.
- **C04** concept.missing_mechanisms (advanced): unconditional "both CC and standard MI are biased" under MNAR ->
  conditional wording (same pattern as AUD-017).
- **C05** method.C39 (intermediate): regulatory bound side stated for higher-is-better only -> both directions.
- **C06** mi.MI03 (integrator addendum, V150-PF17-01): all four levels now say PMM can leave an interaction attenuated
  even with the product term in the imputation model (PF17: coverage 85.6 %, bias -0.06 vs -0.18); exercises
  exr.MI03.pmm_values / exr.MI03.single do not touch interactions (checked, unchanged).
Changed lessons bumped to version 2. Doubtful / style items not changed (reviewer notes): C38 beginner wording; margin
sign conventions EQ vs C39; nonsig_vs_equivalence "90% CI" without "at alpha 0.05"; X04 "only sensitivity analyses
help" under MNAR; R = 1 coding inconsistent across lessons; MI09/MI10 wording; exr.MI03.pmm_values cites "Little 1988"
under the MCAR-test reference key. method.C39 still lists SIM11 (TOST only); SIM11 now states that noninferiority is
not simulated — kept as a related contrast.

## Needed integrator / kit / ATA actions

1. **Teaching library manifest changed** (content fixes C01-C06): `acceptance/contract.py TEACHING_LIBRARY_MANIFEST`
   must become `3a05b2a6056388061627f5934133469e2e1123a7ce4f3f7c15bbd3a13f6e06ca` (file_digest of the new
   manifest.json); until then `tests/test_v150_kit_cases.py::test_KIT150_T15_teaching_case_passes_on_this_tree` fails on
   T15.library_loads only (verified; all other T15 checks PASS). Kit contract id bump per the integrator's process.
2. Kit cases to re-run: A5/A6 research-design cases (`A6.design.*`, `A6.equiv.power`), T15, P15 (precision).
   ATA: ATA-114 compares `DesignSpec` asdict only (unchanged); ATA-218 edu routes are analysis routes (design route not
   listed) — no contract change expected; run the pinned ATA source pilot because numfmt `_bound_text` / `_floor_text`
   changed (default outputs unchanged; x19 shown-value checks use the default floor).
3. REV-06 tests encoding the direct-generator label (above). REV-05 export residual. A02 inherited texts.

## Existing tests run for changed modules (candidate tree, all pass)

test_w1_07_design 38, test_v150_rcode_routes 85, test_w1_08_code_views 7, test_a5_teach 82, test_a6_tch 123,
test_a7_teach 400, test_alpha3_audit2_3 71, test_b2_hist_partial 16, test_v150_rcode_static 114,
test_v150_teach_examples 174, test_v150_teach_library 832, test_v150_teach_sim 94, test_v150_teach_gui 30,
test_v150_prec_policy 90, test_v150_prec_v14_profile 11, test_v150_prec_gui 8, test_v150_prec_defects 6,
test_v150_pool_records 12, test_a6_tch_report 13, test_w1_08_reporting 10, test_w1_08_key_facts 7, test_pb_teach 64,
test_research_tools 4, test_pb_acceptance 14, test_v150_migui_sens 1, test_v150_migui_gui 8, test_v150_migui_pf15 8,
test_a6_tch_c56 15, test_alpha3_audit9 18, test_alpha3_audit11 15, test_alpha3_audit14 19, test_alpha3_audit17 18,
test_w0 35, test_f140_interp 19, test_b3_c23 30, test_v150_carry_a07 8, test_b2_fix 39, test_w1_08_missing 10,
test_a4_dispositions 3. test_v150_kit_cases: 9 passed, 1 failed (T15 manifest pin, item 1). Not run: full suite,
test_a7_acceptance (kit-level), real-display GUI.

## Files touched outside the teaching area (merge risk)

`src/statexplore/core/numfmt.py` (p_phrase, _floor_text, _bound_text), `src/statexplore/gui/result_view.py`
(table_cells alpha refs), `src/statexplore/analysis/reporting.py` (fmt_p_text refs / log tail; margin_results),
`src/statexplore/analysis/teaching_finder.py`, `src/statexplore/export/edu_code.py` (for_result MI branch),
`src/statexplore/export/edu_code_routes/mi.py`, `src/statexplore/design/power.py`, `src/statexplore/design/equivalence.py`,
`src/statexplore/gui/pages/teaching_studio.py` (labels). worker.R, packages.lock, version, README, registers untouched.

## Owner decisions needed

- A01 changes app numbers at exact boundaries (correct per the documented rule; one fewer recruited / cluster / n2).
- AUD-019 severity P4 (API-only) and AUD-016 P3 (label only) proposed downgrades.
- REV-05 export path and A02 inherited interpretation texts (frozen bytes): leave, or change with new golden records.
