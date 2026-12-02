# ALPHA3-AUD19: corrective re-audit of AUD17-01..05, the AUD17 cumulative regression, and new defects in 08a9917

Target: `a3/ui` @ `c7d2574` (corrections in `08a9917`, report in `c7d2574`), pinned read-only at `E:\sx_a3_aud19b`
(Windows git worktree, detached, `core.autocrlf=false`, R library junction; clean working tree). Predecessor: `77602ab`
(ALPHA3-AUD17, pinned at `E:\sx_a3_aud17b`). Diff `77602ab..08a9917`: 8 files, +434 / −64 (`src/`: 5 files —
`plots.py` +201/−64, `safe_text.py`, `reporting.py`, `compare_mixed.py`, `compare_approaches.py`; tests: new
`test_alpha3_audit17.py`, two assertions updated in `test_alpha3_audit11.py` / `test_alpha3_audit14.py`).

Scope:
- the corrections for AUD17-01..05 (W1_08_09_REPORT.md, section "AUD17 corrections") against the AUD17 §5 criteria;
- the AUD17 mutant set re-run on the pin (Z16, Y04, Y05 in particular) plus new mutants of 08a9917;
- the cumulative regression the developer could not complete (crash at ~85 %, one unidentified failure);
- new defects in 08a9917: correctness, false verification claims, backward compatibility of saved projects,
  export neutralisation.

Auditor: independent; I did not write or change any code under review. `E:\sx_a3_dev_ui` was not touched. Nothing
was written to C:. No process I did not start was stopped. Another agent's full suite ran concurrently for part of the
time (noted where it matters).

Evidence is in `E:\sx_a3_work\audit19\` (scratch in `E:\sx_tmp\aud19\`):
- red / green of the developer's tests: `red_aud17_on_77602ab.out` (77602ab src + c7d2574 tests), `green_aud17_on_c7d2574.out`;
- my probes: `test_aud19_probes.py` → `aud19_probes.out` (+ `aud19_probes_run.out`, `n6_run.out`); the same new-defect
  probes on the 77602ab source → `aud19_probes_on_77602ab.out`;
- R vs Python rounding oracle: `sig.R` / `sig.csv`, `sig2.R` / `sig2.csv`;
- spreadsheet cases: `st_probe.py` → `st_probe.out`;
- saved-project compatibility: `test_aud19_bc.py` → `aud19_bc.out` (fit + save on 77602ab, open + verify on c7d2574);
- mutants: `mutants19.py` (imports `audit17\mutants17.py`, re-anchors, adds W01–W30) → `mutants19.out` / `mutants19_run.log`;
- regression: `mkfull19.py` (= `E:\sx_a3_work\mkfull.py` with my own TEMP / basetemp / recovery dir) → `full.bat`,
  `full_g1..8.txt/.xml`; developer-crash analysis: `collect_final6.out`, `final6_files.txt`, `compare_mixed_alone.out`;
- runners: `pt.bat`, `red.bat`, `pta17.bat`, `pta19.bat`, `py.bat`, `rs.bat`, `mut19.bat`.

Oracles (none is the application's own output): a fresh `Rscript --vanilla` (R 4.6.2, pin library) refit of lmer /
glmer / geeglm (Gaussian and binary) with **my own** prediction grid, `model.matrix(~ t + g + x, nd)` and
`vcov` / `geese$vbeta` at conf 0.90; R's own `format(signif(v, 4))` against Python's `f"{v:.4g}"`; tampers whose
effect is known by construction; the 77602ab source as the "before" behaviour.

## 1. Closure table (AUD17)

| Item | Verdict | Evidence |
|---|---|---|
| AUD17-01 (P2) x positions / clustered participants | **VERIFIED_FIXED (regression: AUD19-03)** | `aud19_probes.out` C1–C4, own data (time levels 0/2/5/9; text `base/wk4/wk8/end`; T = 5 quadratic). Categorical (lme4, glmer, GEE): reference x +10, reference x[0] +0.5, swap involving the reference (0↔9), swap 2↔5, all x +1 — all DETECTED, with the level named. Text levels: every exchange (incl. the reference) DETECTED. Quadratic (lme4, glmer, GEE): x +1, x[7] +0.01, x reversed — DETECTED, "x positions" claimed only when checked. Clustered lme4: one row to another participant, a merge, one row to another site — DETECTED; consistent relabel not flagged (same partition, correct). Older results: x / participants declared "NOT checked" (`aud19_bc.out`). New false failure for labels containing ":" → AUD19-03. |
| AUD17-02 (P3) labels / held-at | **VERIFIED_FIXED (regression: AUD19-01, P2)** | C1 / C5: reference series `ctl`→`placebo` and ctl↔trt DETECTED (glmer, GEE; lme4 by its table); held `h`→`zz` "is not a level", `h`→`c` "not the level the prediction used", held x +1 in the last shown digit DETECTED; held text / renamed held name / no `held_levels`: not flagged and declared. Factor order declared for results without `factor_names`. But the new 4-significant-digit comparison raises **false CHECK FAILED** on correct plots → AUD19-01. |
| AUD17-03 (P2) glmer / GEE band | **VERIFIED_FIXED (residue: AUD19-04)** | `V` is stored and the band recomputed for every engine. Fresh-R oracle (own grid / design / vcov, conf 0.90, 100 grid rows): max rel \|Δlo\| / \|Δhi\| = 3.0e-15 / 1.3e-15 (glmer), 3.2e-15 / 1.3e-15 (binary GEE), 4.4e-15 / 4.4e-15 (Gaussian GEE), 4.2e-15 / 4.2e-15 (lme4). Band shift +0.005 / +0.01, hi[2] +1e-7, V × 1.1, and `conf` 0.90→0.95 in the payload: all DETECTED for glmer / GEE (lme4 also by its table). Numerical residue on ill-conditioned designs → AUD19-04. |
| AUD17-04 (P3) plain-number exemption | **VERIFIED_FIXED** | `st_probe.out` (45 cases): `-inf`, `+inf`, `-nan`, `-Infinity`, `-1_000`, `+1_0`, `-1e309`, `-١`, `-１`, `-1,5`, `-1 `, `-1\n`, `--1`, `+-1`, `-`, `+`, `-e5`, `-0x10`, `-1.5.2` prefixed; `-1`, `+2`, `-1.5e3`, `-.5`, `+3.`, `-1E+05`, `-0`, `+.5e-3`, `-12345678901234567890` not. Formula starts (`=`, `@`, tab, CR) prefixed. |
| AUD17-05 (P3) mutants / cosmetics | **VERIFIED_FIXED** | Z16, Y04, Y05, Y07, Y08, Y11, Y21, Y23, Y34 all KILLED on the pin (`mutants19.out`). Compare-mixed and builder comparisons record `options.conf`; "CI not available" / "the estimated estimate" no longer printed next to an OR interval (`test_aud17_05_*`, W26 / W27 / W29 killed). |
| Red / green | **CONFIRMED** | `tests/test_alpha3_audit17.py` with the 77602ab source: **15 failed, 3 passed** — exactly as reported; the 3 passing are the Z16 / Y11 / Y21–Y23 killers of behaviour already correct. Note: the text-level test and Y05 are red through `KeyError: 'time_levels'`, and the quadratic / clustered tests through the claim assertion before the tamper; the *behavioural* red (tamper NOT DETECTED on 77602ab) is established independently by AUD17's probes. On c7d2574: 18 / 18 pass; with `test_alpha3_audit11.py` and `_audit14.py`: 52 / 52. |

AUD17 §5 criteria: the five named tests are red on 77602ab and green on c7d2574 (CONFIRMED); Y04 / Y05 / Z16 killed
(CONFIRMED). The expected "GO-with-fixes" is nevertheless not reached because 08a9917 introduces a P2 (AUD19-01).

## 2. New findings

All four are **false "CHECK FAILED" statements on correct plots** introduced by 08a9917: the Plots window replaces its
"Checked against this result" text with `CHECK FAILED: …` (`plot_view.py:306-314`). None of them occurs on 77602ab
(`aud19_probes_on_77602ab.out`: N1, N2, N5 all `problems=[]`). In every case the plotted values are correct (fresh-R
oracle / the result's own tables agree).

### AUD19-01 (P2, CONFIRMED): the held-at number check rejects correct values because R and Python round differently
**Where.** `analysis/plots.py:731-733` (`_check_held`): `float(f"{row[j]:.4g}") != shown`, where `shown` is R's
`format(signif(v, 4))` (`mixed_payload_r`, `held = …`). R's `signif` does not round the binary double correctly at
5th-digit ties (e.g. 2.0785 → R "2.078", Python "2.079"; 3.1235 → R "3.124", Python "3.123").

**Reproduction.**
- `aud19_probes.out` C1: three ordinary fits on random data (seed 11, `x = round(rnorm, 3)`, 144 rows; lme4, glmer,
  GEE) — untampered: `CHECK FAILED: the held-at value x = 3.084 is not the value the prediction used`.
- N1: glmer with mean(x) at 3.0785 / 3.0125 / 2.9965 / 3.1235 / 3.0465 → 4 of 5 flagged.
- Rate (`sig2.R`, 20,000 sample means, R vs Python on the same double): **4.5 % overall**; 24 % for 1-decimal data with
  n = 40, 13.7 % n = 400, 6 % n = 160; 0.2–1.4 % for 3-decimal data. Integer-valued covariates (age, counts) are the
  high-rate case.

**Impact.** A false verification claim in the B-07 window for roughly one model in twenty with a numeric covariate
held at its mean (more with coarse data): a correct plot is reported as not matching its fit, and the list of checks
that did pass is hidden. It never hides a wrong plot, so it is not P1; it is frequent, user-visible, and in the gated
package's verification statement, so it is not cosmetic. Mutant W12 (back to 1e-3) is killed, so the test pins the
strict rule rather than the right one.

**Fix.** Accept the shown value if the design value lies within half a unit of its 4th significant digit:
`abs(row[j] - shown) <= 0.5 * 10 ** (floor(log10(abs(shown))) - 3) * (1 + 1e-9)` (and `row[j] == shown == 0`), or
store the unrounded held mean in the payload and compare it exactly with the design. Tests: mean(x) = 3.0785 and
3.1235 (both rounding directions) and an integer covariate; keep the "+1 in the last shown digit" tamper.

### AUD19-02 (P3, CONFIRMED): clustered models fitted without a cluster variance report a false participant failure
**Where.** `analysis/plots.py:766-768`: the (id, cluster) fingerprint is computed whenever `spec.cluster` is set; R
hashes the cluster block only when `s.cluster and s.cluster_random` (`mixed.py:818-819`).

**Reproduction.** N5: `MixedSpec(..., cluster="site", cluster_random=False)` (lme4; the composite-participant
workflow-B candidate refit path, `mixed.py:124-127`) → `CHECK FAILED: the participants of the grey observed
trajectories differ from the fit's grouping`. On 77602ab: no problem (clustered participants were then skipped).

**Fix.** Include the cluster block only when `spec.get("cluster") and spec.get("cluster_random", True)`. Test: the N5 fit.

### AUD19-03 (P3, CONFIRMED): a ":" in a time or series level label gives a false x / series failure
**Where.** `analysis/plots.py:679-680` (`_check_x`) and `:699-701` (`_check_series`) keep only columns without ":" to
exclude interactions; a level such as `09:00` or `2:1` has a main-effect column `sx_time09:00` / `g=2:1` that is
excluded, so its rows are taken for the reference level.

**Reproduction.** N2a (text time `09:00 / 12:00 / 15:00 / 18:00`, lme4): `CHECK FAILED: plotted trajectory x 2.0 is
not the time value of its design row's level 09:00` (also with time × group, N2d). N2b (series levels `1:1 / 2:1`,
glmer): `plotted series label 2:1 does not match the prediction's design row`. Held levels with ":" are fine (N2c).
None of these on 77602ab.

**Fix.** Look the main-effect columns up by exact name from the stored levels (`"sx_time" + lv` for `lv in
levels[1:]`; `f"{sv}={lv}"` for the series) instead of filtering by ":". Tests: N2a / N2b.

### AUD19-04 (P3, CONFIRMED false failure; SUSPECTED accuracy residue): the band recompute fails on ill-conditioned designs
**Where.** `analysis/plots.py:633-652` (`_check_band`): Python's `Σ x_j V_jk x_k` vs R's
`rowSums((X %*% V) * X)` compared at rel 1e-8.

**Reproduction.** N3 / N6: raw quadratic time on a calendar-year scale (2015…2019): lme4 max rel |band difference|
2.8e-3, Gaussian GEE 3.3e-5 → `CHECK FAILED: the plotted interval band at grid row … is not the model's Wald band`.
Same models with time 0…4: 5.8e-15, no problem. Largest term / variance ratio 2.1e12 (lme4); for GEE the Python sum
is negative at one row (se clamped to 0). Year-scale continuous time (linear) and time × 1000 + 50000 are fine.

**Impact.** A false failure for year-scale quadratic time (plausible but uncommon). SUSPECTED, outside the diff: with
this conditioning the stored band itself (R side, same formula) carries cancellation error of a similar size; a
centred-time refit oracle was not run. DESIGN QUESTION for the owner: centre time inside `poly(..., raw = TRUE)` or use
orthogonal polynomials for the fit.

**Fix.** Scale the tolerance by the conditioning of the quadratic form (e.g. accept when
`|var_py − var_R| ≤ 1e-12 · Σ|x_j V_jk x_k|`), or compute the band from a QR / centred basis on both sides.

### AUD19-05 (P3, test strength): survivors among the mutants of 08a9917
(`mutants19.out`; full list in §3.) The code paths are correct in my probes; there is no test of their own:
- legacy results (no `V`): Y09 (containment off), Y10 (band NOT-checked line removed), W06 (band claimed without V) —
  every test fits fresh results, so the backward-compatible branch is untested (`aud19_bc.out` shows it works);
- band: W02 (z ignores `conf`: only 0.95 tested; my probe B at 0.90 shows it is right), W03 (hi not compared), W04
  (tolerance 1e-3: the tampers are too large);
- categorical structure guards: W08 (other dummies not required 0), W09 (design columns vs stored levels);
- series: W11 / W30 cover each other (the reference rule and "label in levels" are each untested alone);
- declarations: W14 (a held number missing from the design is skipped but claimed), W16 (clustered participants
  NOT-checked line), W18 (series NOT-checked line);
- W28: the builder comparison's recorded level (only compare-mixed is tested).

### Observations (not findings)
- The categorical x check compares x with `time_level_values` from the same payload; a consistent edit of both is not
  caught (the AUD14 check of numeric labels, `float(label) == x`, was dropped). Cheap to restore for numeric labels.
- `glmer` with a cluster (C4, N5) is refused at fit ("fitted model is not the requested model": grouping
  `sx_id:sx_cluster`) on both 77602ab and c7d2574 — pre-existing, outside the diff, safe (no result shown).
- Text time levels still take alphabetical order (AUD17 DESIGN QUESTION, unchanged as recorded).

## 3. Mutants (`mutants19.py`, `mutants19.out`)
Test set: the AUD17 14 files + `test_alpha3_audit17.py` (15 files; baseline 162 passed). 3 workers, one textual change
per copy of the pinned `src`. Re-anchored on 08a9917's rewritten lines: Y04, Y08, Y10, Z11; Y03 retired (its code
was replaced by the exact level mapping that Y04 now covers).

- AUD11 survivors N03, N04, N11, N15, N17, N19, N21: all KILLED.
- AUD14 set Z01–Z28: all KILLED, **including Z16**; Z29 (control) survived as expected.
- AUD17 set Y01–Y35 (34 after Y03): KILLED except Y02 (equivalent, as in AUD17), **Y09, Y10** (AUD19-05).
  **Y04, Y05, Y07, Y08, Y11, Y21, Y23, Y34 KILLED.**
- New W01–W30 (mutants of 08a9917): 18 KILLED; 12 SURVIVED (W02, W03, W04, W06, W08, W09, W11, W14, W16, W18, W28,
  W30; see AUD19-05).
- Totals: **100 mutants, 84 KILLED, 16 SURVIVED** (1 control, 1 equivalent, 14 test-strength gaps).

## 4. Regression
Cumulative run on the pin, **every test file (72)**, generated by `mkfull.py` (8 groups, one pytest process at a
time): **1,876 collected — 1,635 passed, 241 skipped, 0 failed, 0 errors** (group times 4.5 / 3.6 / 1.3 / 12.1 /
21.8 / 2.6 / 1.7 / 41.1 min). Skips: 234 in `test_v140a2.py` (pandas ≥ 3 copy-on-write controls), 6 in
`test_w1_01_contracts.py` (mu only for one-sample), 1 screenshot evidence test. Group 8 includes the 41-min
`test_review_bootstrap_on_100k_rows_keeps_row_100000` (its own 3,600 s timeout) and ran while another agent's full
suite was active. No stack overflow.

**The developer's crashed run (`E:\sx_a3_work\ui\logs\final6.txt`).** The "F" is the 669th test. Collecting the
cumulative set (the AUD17 42-file set + `test_alpha3_audit17.py` = 43 files, 754 tests, alphabetical) on the pin puts
test 669 at `test_w1_08_compare_mixed.py::test_gaussian_mixed_vs_gee_explicit_refits_vs_statsmodels` (file range
668–671; `collect_final6.out`). That test passes alone on the pin (4 / 4 in 12 s, `compare_mixed_alone.out`) and in
my group 8. The crash dump shows the main thread failing inside `pytest_timeout_set_timer` → `threading.start` with
≥ 18 R-worker reader threads alive — thread / stack exhaustion of a single long process, not a code path of the diff.
**Attribution: environment (SUSPECTED for the single F, whose traceback was never printed; CONFIRMED that the test and
the whole suite pass on c7d2574).**

Re-run probes: developer's `test_alpha3_audit11/14/17.py` 52 / 52 on the pin. Saved-project compatibility
(`aud19_bc.out`): a project with 8 results fitted and saved on 77602ab (lme4 continuous / categorical / quadratic /
clustered, glmer, binary GEE, Gaussian GEE, factorial ANOVA) opens on c7d2574; every result verifies with
`problems = []`, no exception; the missing checks are declared ("NOT checked: the x positions" / "series labels" /
"held-at values" / "participants" / "interval band … fitted before it was stored"); Plots window, Plots CSV and report
render; save + reopen on c7d2574 keeps `plot_data` identical.

## 5. Verdict

| Package | Verdict |
|---|---|
| B-03 (mixed vs GEE identity) | **GO-with-fixes.** No change to identity; the comparison now records its level. Open: AUD19-05 (W28 test only). |
| B-05 (reporting / key facts) | **GO.** AUD17-05 wording fixed and killed (W26, W29). |
| B-07 (plots) | **HOLD.** AUD17-01 / -03 are fixed (fresh-R oracle agrees to 4e-15; every listed tamper detected), but 08a9917 introduces AUD19-01 (P2): a false "CHECK FAILED" on ~4.5 % of correct plots with a numeric held covariate. P3: AUD19-02, -03, -04, -05. |
| Exports | **GO.** AUD17-04 fixed; no new export issue; numbers untouched. |

**Overall: HOLD** — one P2 open (AUD19-01), which the protocol does not allow to be excepted. The fix is one line
plus a test. Expected after correction: GO-with-fixes (P3s AUD19-02..05), provided a test with a tie mean (both
rounding directions) and an integer covariate is red on c7d2574 and green after, and the N5 / N2 cases are added.

**Limitations.**
- No frozen / installed build; ATA not re-run (plot data gained `V`, `time_levels`, `time_level_values`,
  `series_levels`, `held_levels`, `cluster`; tables are unchanged).
- GUI checks offscreen (real Qt widgets, real R). Spreadsheet behaviour of AUD17-04 reasoned, not observed in Excel.
- AUD19-04's accuracy residue (the stored band itself on year-scale quadratic time) is SUSPECTED; no centred-time
  oracle was run.
- The regression shared the machine with another agent's suite for part of the run; no timeouts resulted.
- This audit is a recommendation, not gate acceptance, and not a guarantee of zero defects.
