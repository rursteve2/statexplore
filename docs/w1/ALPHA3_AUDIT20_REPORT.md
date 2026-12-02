# ALPHA3-AUD20: corrective re-audit of AUD19-01..05 and new defects in c7d2574..ea74df6

Target: `a3/ui` @ `ea74df6` (corrections `8243e2f`, `0a80e9b`, `77cc4b1`; report `ea74df6`), pinned read-only at
`E:\sx_a3_aud20` (Windows git worktree, detached, `core.autocrlf=false`, R library junction; clean tree). Predecessor:
`c7d2574` (ALPHA3-AUD19, pin `E:\sx_a3_aud19b`). Diff `c7d2574..ea74df6`: 6 files, +548 / −33 (`src/`: `plots.py` +100/−28,
`covstruct.py` +18/−1, `mixed.py` +6/−4; new `tests/test_alpha3_audit19.py` (21 tests); report; lessons).

Scope: closure of AUD19-01..05 against AUD19 §2/§5; soundness of the AUD19-01 acceptance rule; the AUD19-04 R helper
`sx_pred_var` (withholding rule, its threshold claim, the verifier's rounding bound, frozen tables, generated R, old
projects); new defects in the diff; the AUD19 mutant set + the developer's X01–X10 + my own V01–V20; the requested
regression files.

Auditor: independent; I did not write or change any code under review. `E:\sx_a3_dev_ui` was not touched. Nothing was
written to C:. No process I did not start was stopped. One pytest process at a time.

Evidence is in `E:\sx_a3_work\audit20\` (scratch `E:\sx_tmp\aud20\`):
- developer tests red / green: `red_aud19_on_c7d2574.out` (c7d2574 src + ea74df6 tests), `green_aud19_on_ea74df6.out`;
- my probes `test_aud20_probes.py` → `aud20_probes_new.out` (ea74df6) and `aud20_probes_old.out` (c7d2574);
  table dumps `hrs_tables_new.json` / `hrs_tables_old.json`, comparison `tables_cmp.out`;
- AUD19-01 oracle: `p01_sig.R` → `p01_sig.csv` (30,600 R `format(signif(v, 4))` strings), `p01_check.py` → `p01_check.out`
  (exact `fractions` / `Decimal` oracle);
- AUD19-04 oracles (fresh `Rscript --vanilla`, R 4.6.2, pin library; own grid, own `model.matrix`, own vcov, centred
  refit): `p04_hrs.R` → `p04_hrs.out` / `p04_hrs.csv` (HRS, 20 fits), `p04_slope.R` → `p04_slope.out`, `p04_cov.R` →
  `p04_cov.out` (uncentred covariate), `p04_ata.R` → `p04_ata.out` (ATA-006 / -008 data);
- saved projects: `BC MAKE` (c7d2574) / `BC CHECK` lines in the probe logs;
- mutants: `mutants20.py` (developer's `mutants19_recheck.py` re-pointed at my pin + V01–V20) → `mutants20.out`,
  `mutants20_run.log`;
- regression: `reg.bat` → `reg.out`, `reg.xml`; runners `pt.bat`, `red.bat`, `pta20new.bat`, `pta20old.bat`, `rs.bat`,
  `py.bat`, `mut20.bat`.

Oracles (none is the application's output): fresh Rscript refits with **centred** time / covariates (same model, well
conditioned) evaluated on my own prediction grid; R's own `format(signif(v, 4))`; exact rational arithmetic; tampers
whose effect is known by construction; the c7d2574 source as the "before" behaviour.

## 1. Closure table (AUD19)

| Item | Verdict | Evidence |
|---|---|---|
| AUD19-01 (P2) held-at rounding | **VERIFIED_FIXED (residue: AUD20-02, P3)** | `p01_check.out`: 30,600 R strings (means of integer / 1- / 3-decimal data at n 40–1000, 5th-digit ties at 12 scales 1e-5..1e6, decade boundaries, negatives) — **0 false failures**. App, own data (`aud20_probes_*.out` R lines), lme4 / glmer / GEE: means 2.0785, 3.1235, −3.0785 give `CHECK FAILED` on c7d2574 and `problems = []` on ea74df6; ±1 unit off a tie is accepted (the other correct rounding, by design), ±2 units flagged. Soundness: see AUD20-02 (wrong text accepted just above a power of ten). |
| AUD19-02 (P3) cluster_random | **VERIFIED_FIXED** | C lines: lme4, local IDs, `cluster_random=False`: c7d2574 false "participants … differ"; ea74df6 `[]`, participants claimed, a row moved to another participant flagged; `cluster_random=True` unchanged (clean, tamper flagged). |
| AUD19-03 (P3) ':' in levels | **VERIFIED_FIXED** | L lines, lme4 / glmer / GEE, with and without time × group: time levels `1`, `1:30`, `2` (a level that is a prefix of another and contains ':'), series levels `a`, `a:b`. c7d2574: false x and series failures in all 6 fits; ea74df6: `[]`, x and series claimed, swap of x(1 ↔ 1:30) and swap of series labels flagged in all 6. Interaction columns `sx_time1:30:v003a:b` correctly treated as interactions. |
| AUD19-04 (P3) ill-conditioned band | **FIXED with new P3 (AUD20-01)** | The false failure is gone (BC / T lines), withholding is consistent between R (plot band, trajectory table, glmer probabilities) and the verifier, R parses, frozen tables are untouched on well-conditioned designs. But the threshold c > 1e8 withholds **accurate** intervals on realistic data (HRS raw-quadratic year: all bands and trajectory CIs NA where the raw-basis band is within 1.3e-3 of the centred oracle) and the "accuracy up to 5.4e7" claim does not hold in general → AUD20-01. |
| AUD19-05 (P3) survivors | **VERIFIED_FIXED (new gaps: AUD20-03)** | `mutants20.out`: the 13 applicable AUD19 survivors all KILLED on my pin (see §3); W11 retirement accepted (the complete row rule in `_check_series` subsumes it; my L probes show reference and non-reference labels both checked). |
| Red / green | **CONFIRMED** | `test_alpha3_audit19.py` with c7d2574 src: **15 failed, 6 passed** (the 14 reported + the X08 killer added in 77cc4b1); the 6 passing are the AUD19-05 killers of already-correct behaviour. On ea74df6: **21 / 21**. |

## 2. Findings

### AUD20-01 (P3, CONFIRMED behaviour; DESIGN QUESTION on the threshold): `WALD_COND_MAX = 1e8` withholds accurate intervals on realistic data and its accuracy claim is overstated
**Where.** `analysis/covstruct.py:143-146` (`WALD_COND_MAX`, comment), `sx_pred_var` (`covstruct.py:399-411`), used by
`mixed.py:1151` (glmer probabilities), `mixed.py:1292` (trajectory table), `plots.py:995` (plot band); verifier
`plots.py:633-680`.

**Observed (fresh-R centred-refit oracle, `p04_hrs.csv`, `p04_cov.out`; app: H / T lines).**
- HRS test data (`hrs_least_missing_1000.csv`, 1,000 participants × 16 waves), raw quadratic in **YEAR** (1992–2022):
  c = 6.3e8–2.4e9 → the app withholds **all 100 band rows** (H3 lme4, H7 GEE) and all 100 × 2 CIs of the
  "Population-level trajectory" table (H3). Against the centred refit the raw-basis band variance is off by only
  **7.5e-5 (lme4), 1.9e-5 (lme4 + covariates), 2.7e-4 (Gaussian GEE), 1.3e-3 (binary GEE)** (≤ 6.6e-4 in SE).
  On c7d2574 the same fits drew these bands and verified clean (`aud20_probes_old.out` H3 / H7 `problems []`), so for
  this dataset the change removes correct output.
- Uncentred **covariate** (mean 2000, sd 0.1; time 0–4, well conditioned): c ≈ 2e8 → every band row withheld although
  the error is 4.5e-5 (lme4) / 4.2e-6 (GEE). The note and the verifier then advise "centre or rescale **the time
  variable**", which is not the cause.
- Re-opening an older saved HRS-type result (band drawn, c > 1.001e8) now shows `CHECK FAILED: … cannot be computed
  reliably` (by the rule; the 2015-based case was reproduced in BC CHECK) even when that band is accurate to ~1e-4.
- Conversely c does not certify accuracy: at c ≈ 3–5e5 the raw-basis band differed from the centred oracle by 4.6e-5
  (binary GEE), 3.0e-4 (lme4 random slope, WAVE quadratic) and **0.14** (lme4 random slope on raw YEAR: the default
  optimizer stops at REML 75,700 vs 71,998 for the centred fit, `p04_slope.out`). In the app that last fit is
  WARNING with "Model failed to converge with 1 negative eigenvalue" (H5), so it is not silent — but the band is drawn
  and the window claims it "from the stored coefficient covariance" (true: the verifier checks consistency, not
  accuracy). The code comment "accurate to 2.4e-5 up to 5.4e7" is a property of the developer's sweep data
  (optimizer-tolerance driven), not of c; the sweep output itself is not archived in `E:\sx_a3_work\ui\aud19\p04`.

**Impact.** Not a wrong number: every interval shown is consistent with its fit, and withheld ones are declared. The
cost is lost, correct output (trajectory CIs, plot band, glmer conditional CIs) for raw-quadratic calendar-year time —
the obvious first model on HRS-type panels — and misleading advice when the cause is a covariate. Error vs c in all
oracle runs (mine and the developer's): ≤ 2.3e-4 up to c ≈ 5e9, 6e-4..6e-2 at 7.5e10, up to 1.3e2 at ≥ 3.6e11.

**Fix (owner decision).** Either raise the threshold to ~1e10 (the floating-point part of the error, ≈ n²·u·c, stays
< 1e-4; my data shows ≤ 2.3e-4 total error below 5e9), or keep 1e8 but say in the note "is ill-conditioned (an
uncentred time variable or covariate)" and name the variable with the largest |x_j|·sqrt(V_jj) / sqrt(xVx') term. The
real fix remains the AUD19 / developer DESIGN QUESTION: fit time (and continuous covariates) centred and transform
back. Also state the GEE case in the Plots window itself (GEE has no trajectory table, so the only explanation of a
missing band is the line in the verification list).

### AUD20-02 (P3, CONFIRMED): the held-at rule accepts a wrong 4-digit text when the value lies just above a power of ten
**Where.** `analysis/plots.py:799-806` (`_rounds_to`): the half-unit is taken from the **design value's** decade
(`floor(log10(abs(v)))`), not from the shown text's.

**Reproduction.** `p01_check.out`: of 765,301 candidate texts around the 30,600 values, 4,374 genuinely wrong texts
(beyond the 1e-9 tie slack) are accepted; all have |v| in [10^k, 1.0005·10^k); worst 4.9997 units of the text's own
4th digit (relative 5.0e-4), e.g. v = 100.04 accepts "99.99". App (R lines, lme4 / glmer / GEE): x held at
10.0004 (shown "10"): the texts 9.996, 9.997, 9.998, 9.999 are **not** flagged; held at 100.04: "99.99" not flagged.

**Impact.** A wrong held-at label (up to 5 units of its last digit, ≤ 0.05 %) would be certified "checked"; only for
held values within 0.05 % above a power of ten. No false failure results (0 / 30,600), and the label itself is produced
by R from the same value, so this is a verifier-strength gap, not a wrong display today.

**Fix.** Use the text's decade: `abs(v - shown) <= 0.5 * 10 ** (floor(log10(abs(shown))) - 3) * (1 + 1e-9)` with
`shown != 0` (this is the AUD19 proposal). It keeps all 30,600 R strings accepted (the shown value 10 for v = 9.9996
has half-unit 0.005 and is correct). Test: v = 10.0004 with "9.996", v = 100.04 with "99.99".

### Observations (not findings)
- `sx_pred_var` evaluates `a <= 1e+08 * q`: q ≤ 0 or NaN → NA (no band) — strictly better than c7d2574's `pmax(…, 0)`
  (a zero-width band) for the payload, and the trajectory table's previous `sqrt(negative)` NaN.
- The rounding bound 4(n²+2)·u·Σ|x V x| is negligible on ordinary designs: tol / var = 3.7e-9…5.3e-9 on HRS (c ≈ 4.6e5,
  n = 4–5), 6e-12 on categorical time; the existing rel 1e-8 tolerance dominates. Widening one band edge by 3e-8 × the
  band width is flagged on every HRS fit (1e-8 is not, as before). Near the threshold (T lines, c = 4.9e7 lme4 /
  6.9e7 GEE) the largest unflagged widening is ≤ 1e-7 × width. It cannot hide a real band error.
- Bands are drawn on every well-conditioned design swept: HRS WAVE / YEAR linear, WAVE quadratic, categorical WAVE,
  time × sex, lme4 / glmer / GEE Gaussian / binary, with uncentred birth year held at its mean (c ≤ 4.8e5); synthetic
  offsets 0–100 (c ≤ 6.9e7). ATA-006 / ATA-008 data: c = 2.5 / 1.9.
- Frozen tables: on the 10 HRS fits with c ≤ 1e8, every table (names, columns, rows, cells, notes) is **identical** between
  c7d2574 and ea74df6 (`tables_cmp.out`); only H3 differs (200 CI cells NA + the note). Table and column inventories
  never change (the note is appended to the existing note). ATA-006's inventory includes "Population-level
  trajectory"; its data has c = 2.5, so ATA is unaffected. ATA itself was not re-run.
- Generated R: `mixed.build` for 3 time forms × {mixed, GEE} × {Gaussian, binary} parses (P lines); the executed
  scripts of new withheld fits parse and define `sx_pred_var` before use (W lines). The helper is in `MIXED_R_HELPERS`,
  which every path that calls it includes (`_prep` with helpers, compare-mixed header, discovery setup).
- Old projects: a project with 6 results saved on c7d2574 (lme4 continuous / categorical / year-quadratic, GEE year-
  quadratic, glmer, binary GEE) opens on ea74df6; Plots window, every panel CSV and the report render; save + reopen
  keeps `plot_data` identical; well-conditioned results verify `[]`; the two year-quadratic results (c = 4.8e12 / q ≤ 0)
  report "cannot be computed reliably" — correct for those (the developer's oracle: 0.3 % / ×390 off).
- New withheld fits: Plots window and CSV render (empty lo / hi cells), report renders without exception (it does not
  mention the withheld interval: the report does not use the trajectory table).
- `_check_held` for a held level returns "not checked" when the level's column cannot be found by exact name — declared,
  not claimed (V18 below).

## 3. Mutants (`mutants20.py`, `mutants20.out`)
Test set: the AUD17 14 files + `test_alpha3_audit17.py` + `test_alpha3_audit19.py` (16 files, baseline 183 passed); one
worker; one textual change per copy of the pinned `src`; `-x`.

- **The AUD19 survivors (13 applicable):** Y09, Y10, W02, W03, W04, W06, W08, W09, W14, W16, W18, W28, W30 — **all KILLED**.
- **Developer's X01–X09:** all **KILLED** (X08 by the 77cc4b1 test); X10 (control) SURVIVED as expected.
- **My V01–V20 (mutants of 8243e2f):** 10 KILLED (V03 threshold 1e12, V04 threshold 1e5, V06 trajectory note,
  V13 widened ends, V14 withheld "done" line, V15 `_interacts`, V19 cluster rule, V20 always draw — V20 duplicates X05),
  **12 SURVIVED → AUD20-03**.
- Totals: **43 mutants, 30 KILLED, 13 SURVIVED** (1 control, 12 test-strength gaps).

### AUD20-03 (P3, test strength): survivors among the mutants of 8243e2f
The code paths are correct in my probes; there is no test of their own:
- **glmer "Predicted probabilities" withholding** — V05 (CI never withheld), V07 (its note dropped): no test fits an
  ill-conditioned glmer (the year-quadratic glmer does not converge), so the third use of `sx_pred_var` is untested.
  A test can use an uncentred covariate (mean 2000, sd 0.02; `p04_cov.R` gives c ≈ 5e9 with a converging fit).
- **Verifier rounding bound and margins** — V08 (bound removed), V09 (bound × 1e6), V10 / V11 (the 1e-3 margins
  widened to 0.5 / ×10), V12 (the between-ends rule removed): every test band has c ≤ ~1e5 or c ≈ 1e13, so nothing
  exercises a drawn band near the threshold. V08 is expected to give a false failure there (R and Python sums differ by
  ~n²·u·c ≈ 2e-7 of the variance at c = 7e7, above rel 1e-8) — SUSPECTED, not demonstrated. Test: the T probe's
  offset-100 quadratic (c ≈ 5–7e7, drawn, must verify `[]`) plus a widening of 1e-6 × width that must be flagged.
- **Held-at rule** — V01 (tie slack 1e-9 → 1e-3), V02 (zero branch accepts any text): no test of a value 1.0004 ×
  half-unit away, none of a held value 0.
- **Exact-name lookup of predictor levels** — V16 (alias pattern off) and V17 (display-name cross-check off) cover each
  other (as W11 / W30 did); V18 (a held level whose column is not found is skipped yet "held-at values" claimed).

## 4. Runs (on the pin, one pytest process at a time)
- Requested set (`reg.out`, `reg.xml`): `test_backward_compat` 5, `test_gui` 8, `test_alpha3_audit1` 28, `_audit11` 15,
  `_audit14` 19, `_audit17` 18, `_audit19` 21, `_audit2_3` 71, `_audit9` 18, `_d12_d14` 30, all 21 `test_w1_*` files
  405 (6 skipped: `test_w1_01_contracts`, mu only for one-sample) — **644 collected: 638 passed, 6 skipped, 0 failed**
  (165.6 s). The full 72-file suite was not run (integrator).
- Developer tests red / green: see §1. My probes: 28 probe tests on ea74df6, 23 on c7d2574 (logging, no assertions).

## 5. Verdict

| Package | Verdict |
|---|---|
| B-07 (plots) | **GO-with-fixes.** AUD19-01..05 closed (red on c7d2574 / green on ea74df6, own probes, mutants). Open P3: AUD20-01 (over-conservative withholding, misleading advice — owner decision), AUD20-02 (decade boundary in the held-at rule), AUD20-03 (12 surviving mutants of the corrections). |
| B-03 (mixed vs GEE identity) | **GO.** No change in the diff; W28 killed. |
| B-05 (reporting / key facts) | **GO.** Unchanged; reports render for withheld fits. |
| Exports | **GO.** Unchanged; Plots CSV writes empty cells for withheld rows. |

**Overall: GO-with-fixes** — no P0–P2 open. The P3s are a threshold / wording decision (AUD20-01) and a one-line
verifier fix with two tests (AUD20-02), plus killing tests for AUD20-03.

**Limitations.**
- No frozen / installed build; ATA not re-run (reasoned from inventories, the c of the ATA data and table identity).
- The accuracy-vs-c relation is measured on HRS, synthetic offsets and one uncentred covariate; it is driven by
  optimizer tolerances and will differ on other data.
- GUI checks offscreen (real Qt widgets, real R). The full 72-file regression was not run.
- This audit is a recommendation, not gate acceptance, and not a guarantee of zero defects.
