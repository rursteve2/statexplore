# StatExplore Alpha.3 — Independent internal audit 3 (W1.03: C19–C22, C25–C26, C28–C39)

Auditor: independent internal auditor (did not write the code). Date: 2026-12-01.
Target: commit `f7f433b` (`dev/alpha3`, merge of `dev/alpha3-w103`: cb934e0, aa46f03, 432c8b9, 5f3ffe8), pinned read-only at `E:\sx_a3_aud3`.
Nothing in the repository or any worktree was modified. All probes, outputs and mutant tooling are in `E:\sx_a3_work\audit3\`; scratch in `E:\sx_tmp\aud3\`.

## 1. Scope and method

* **Read**: `analysis/margin.py`, `categorical.py`, `rank.py`, `inference_r.py`; the W1.03 diff of `analysis/framework.py`, `analysis/models.py`, `analysis/builders.py`, `gui/pages/analysis_builder.py`, `core/registry.py`; tests `tests/test_w1_03_*.py`, `tests/w103_util.py`; report `docs/w1/W1_03_REPORT.md`; spec rev1 §3.3, §4, §7, A-02; W1.03 work-package paragraph; CON-C19..C39.
* **Baseline**: the four W1.03 test files on the pinned checkout: `123 passed` (`baseline_tests.txt`).
* **Fixture integrity**: the SHA-256 pins in `tests/w103_util.py` (PF005, PF019_031, PF032_041, PF002, PF010_012) were matched against `StatExplore_Permanent_Fixtures_v0.16.0\SHA256SUMS*.txt`. All match the archive files.
* **Probes** (app R worker through `run_analysis`, the same path the GUI uses). The oracles are independent of the app: SciPy (`t`, `ttest_*`, `wilcoxon`, `mannwhitneyu`, `kruskal`, `friedmanchisquare`, `ks_2samp`, `binomtest`, `chisquare`), statsmodels (`mcnemar`, `cochrans_q`, `proportion_confint`, `confint_proportions_2indep`, `multipletests`), own closed forms, and full itertools enumeration of the permutation distributions:
  `probe_margin.py`/`probe_margin2.py` → `out_margin*.txt`; `probe_cat.py` → `out_cat.txt`; `probe_rank.py` → `out_rank.txt`; `probe_fw.py` → `out_fw.txt`; `probe_gui.py` → `out_gui.txt` (offscreen Qt); `probe_export.py` → `out_export.txt`; `probe_event.py` → `out_event.txt`.
* **Mutation testing**: `mutants.py` (+ `run.bat`) copies `src`, applies one textual mutant, and runs the relevant W1.03 test file(s). For the framework mutant it also runs the inherited `test_w1_02_ttests.py` and `test_w1_05_glm.py`. Output: `out_mutants.txt`.

## 2. Findings

| ID | Sev | Area | Location | Finding |
|---|---|---|---|---|
| AUD3-01 | **P2** | rank (C28) | `analysis/rank.py:48-58` (`_diffs`) + `:371` (spec has no ordinal policy) + `analysis/builders.py:213` (`_rank_ordinal`) | The one-sample sign test on an **ordinal** variable subtracts the user's reference value from category **positions** (1..k), not from the codes the user sees. When the codes are not 1..k, the test uses the wrong reference category and gives a wrong p. |
| AUD3-02 | **P2** | margin (C38/C39), GUI | `gui/pages/analysis_builder.py:322` (`setDecimals(4)`) used for `lower`, `upper`, `margin`, `mu` | Raw-unit margins and reference values are limited to 4 decimals. Typing a 5th decimal drops the keystroke without warning, and a margin with \|value\| < 5e-5 cannot be entered. This breaks "margin input units explicit and immutable" for small-unit outcomes. |
| AUD3-03 | P3 | framework (`text` kind) | `analysis/framework.py:202-205`; `margin.py` `_rationale` → table notes; `export/exporters.py:601-602` | The `text` option is not sanitised for control characters. A rationale containing NUL makes R fail ("nul character not allowed"). A rationale containing \x01 or \x0b runs fine, but **DOCX export then raises** `ValueError: All strings must be XML compatible`. Quoting and escaping are otherwise safe (no injection). |
| AUD3-04 | P3 | categorical (C25/C26) | `analysis/categorical.py:419, 428` (event option `slot="first"` / `"conditions"`); `framework.py` level validation against the first variable only | The event category must be a level of the **first** variable. A common incidence design (nobody has the event at baseline) cannot use "yes" as the event. The only workaround, event = "no", flips the meaning of the RD sign and of b and c. |
| AUD3-05 | P3 | rank (C32/C33/C35/C36) | `rank.py:139, 171, 262-269` | For ordinal outcomes the descriptive "median" columns, the KS `location` and the ECDF `value` column report category **positions**, not category codes or labels, with no label saying so. The test statistics are unaffected. |
| AUD3-06 | P3 | margin (spec §4.2) | `margin.py:263` (direction default `higher_better`); `specs()` `n_plots` 0 | Spec gaps: (a) the NI direction has a default, so the user does not have to state it before running (§4.2: "User must enter … direction … before run"); (b) no "specification timestamp" is stored with the rationale (only the result's run time); (c) there is no plot of the raw CI against the margins and zero. None of these is listed under the registry limitations. |
| AUD3-07 | P3 | registry | `core/registry.py:356, 362` (C30/C31 roles), C37 `conditions` role | The roles say "continuous or ordinal", but the specs refuse ordinal variables for both signed-rank tests and for the paired pairwise family (`_ordinal_policy(True, …)`). The record overstates what is supported. For C28 (AUD3-01) the ordinal claim is honest only for codes 1..k. |
| AUD3-08 | P3 | tests | `tests/test_w1_03_rank.py` | Test gaps: mutant M14 (auto exact threshold `n < 50` → `n <= 50`) **survives**, so the A-02 auto-exact boundary is not pinned; nothing covers AUD3-01 (ordinal one-sample sign test with non-1..k codes) or the GUI precision of margin entry (AUD3-02). |

### AUD3-01 — ordinal one-sample sign test uses positions as values (P2)

Reproduction (`probe_rank.py` §10, `out_rank.txt`): an ordinal variable with codes 0..4 (a 0-based Likert scale), values `[0,1,2,2,2,3,4,4,2,3]`, reference value 2 ("neutral"):

```
ordinal levels [0.0, 1.0, 2.0, 3.0, 4.0]
ordinal sign mu=2 app [{'n': 10, 'zeros': 1, 'positive': 8, 'negative': 1, 'nonzero': 9, 'p': 0.0390625, ...}]
expected (codes): pos 4 neg 2 zeros 4
```

Oracle: by the codes there are 4 values above 2, 2 below and 4 equal. The exact binomial two-sided p is `binomtest(4, 6, .5)` = **0.6875**. The app reports 8 / 1 / 1 and p = **0.039**, a false "significant" result. Cause: `_prep` calls `_rank_ordinal`, which replaces the ordinal column by positions (code 2 → position 3), and `_diffs` then computes `position - mu`. The option label ("Reference value (differences x - reference)") and the note say nothing about positions. `wilcoxon_one_sample` refuses ordinal variables. `sign_one_sample` has no `check` at all. The paired and independent rank tests are unaffected because positions are consistent on both sides.
Expected fix direction: either subtract the reference in code space (compare codes, or map the reference to its position), or refuse or relabel the reference for ordinal variables.

### AUD3-02 — 4-decimal spin boxes for raw-unit margins (P2)

Reproduction (`probe_gui.py`, `out_gui.txt`, offscreen Analysis Builder on a .sav file with an outcome around 1e-4):

```
equivalence_tost lower QDoubleSpinBox decimals 4 range -1e9 1e9
   setValue(0.00004) -> 0.0 ; setValue(0.123456) -> 0.1235 ; typed '0.00005' -> 0.0
noninferiority margin ... same;  equivalence_tost mu ... same;  wilcoxon_one_sample mu ... same
```

A prespecified margin such as 0.00025 or 0.12345 cannot be entered. The extra keystroke is dropped without a message, and the run records a margin that is not the prespecified one. The analysis API (`run_analysis`) accepts full precision, so only the GUI is affected. The widget is shared with the inherited options, but W1.03 is the first place where an arbitrary-scale raw-unit value decides the inference.

### AUD3-03 — control characters in the free-text option (P3)

`out_margin2.txt`: rationale `"nul\x00here"` → `Status.FAILED ['R error: nul character not allowed (<input>:46:87)']`.
`out_export.txt`: rationale `"pasted\x0bvertical tab"` or `"ctrl\x01char"` → the run is OK and XLSX export works, but `write_docx` fails with `ValueError All strings must be XML compatible…`.
Positive security result: quotes, backslashes, `");stop(` payloads, newlines, tabs, non-BMP Unicode and 200,000-character text are all embedded literally. `r_str` escapes them, and the GUI HTML escapes notes, so there is no injection path. `probs` is parsed in Python with `Fraction` and only numbers reach R.

### AUD3-04 — event category taken from the first variable only (P3)

`out_event.txt`: `base` is all "no" and `follow` is yes/no. McNemar and Cochran's Q with event = "yes" are refused with `'yes' is not a category of base`. With event = "no" the app runs with b = 5, c = 0, RD = +0.625; the "yes" coding would give RD = −0.625, and the two-sided p is the same. No wrong number is produced, but the natural coding is unavailable. The binom_exact limitation is recorded in the registry; these two are not.

## 3. Verified correct (with independent oracles)

**Margin (C38/C39)**: all of the following match SciPy at rel ≤ 1e-7 (`out_margin.txt`).
* One-sample with a nonzero reference and asymmetric margins.
* Paired with missing values in both columns (complete pairs only).
* Welch with 3 groups, explicitly chosen **reversed** order (C − A), and one missing outcome: estimate, SE, Welch df, p_lower, p_upper, 90% and 80% CIs.
* NI in all 4 direction × margin-sign combinations (p, decision bound, decision ↔ bound) at α = 0.025.

Further checks:
* Estimate exactly at L → p_lower = 0.5, not rejected.
* p_lower = 0.05000000000000005 (constructed p = α) → `boundary`, not equivalent; p = α(1 − 1e-6) → reject.
* Reversed, equal or NaN margins are refused before R and never reordered.
* `ci_level` = 1 − 2α.
* Zero SE (constant one-sample, constant paired difference, both Welch groups constant) → `zero_se`. One constant Welch group → valid df = n2 − 1.
* n = 1 or a Welch group of 1 or 0 → `insufficient_n`; n = 2 runs.
* ±1e308 margins give finite log10 p.
* The context test is always labelled as not evidence of equivalence.
* Mutants M01–M07 (orientation swap, CI at 1 − α, boundary counted as rejection, NI tail flip, wrong upper tail, pooled df, rationale dropped) are all **killed**.

**Categorical**: verified against statsmodels and SciPy (`out_cat.txt`).
* prop_one: score p and Wilson CI match statsmodels; the default is no correction.
* binom_exact matches `binomtest` (one-sided).
* prop_two (18/60 vs 9/60):
  * The pooled X² is correct.
  * The **Wald** and **Newcombe** RD intervals are separately labelled and both equal statsmodels.
  * RR (Katz log) and OR (Woolf/logit) equal statsmodels.
  * Zero cells: RR and OR are typed unavailable, and Newcombe still matches.
  * The group orientation follows the chosen group1/group2.
* GOF:
  * Probabilities map to categories in category order, and the table shows category next to probability.
  * Large numeric codes (100000), decimal and negative codes map correctly; X² = 3.75 and p equal SciPy.
  * Malformed lists are refused: European decimal commas, missing separators, inf, unicode fractions.
  * Probabilities are never rescaled.
* McNemar: b = event first only, c = event second only, checked against statsmodels for exact, asymptotic and asymptotic + Yates. Paired RD (b − c)/n and OR b/c are correct. event = "no" swaps b and c correctly. No discordant pairs → `no_informative_pairs` with a "not evidence of agreement" message. Exact + correction is refused. Mismatched labels are refused. 0/1 numeric coding works.
* Cochran's Q equals statsmodels with 2 incomplete blocks dropped. Pairwise exact McNemar BH matches `multipletests` to 2e-16. A zero denominator → `no_informative_blocks`.
* Mutants M08–M13 (correction default on, reversed probabilities, b/c swap, Newcombe limits swapped, Q factor k instead of k − 1, doubled-tail binomial) are all **killed**.

**Rank** (`out_rank.txt`):
* Forced-exact signed rank with ties and zeros equals full 2^n enumeration for all three alternatives. The exact rank sum with ties equals full C(N, n1) enumeration for all three alternatives (doubled-smaller-tail convention as documented).
* Auto selection: n = 49 → exact (= SciPy exact), n = 50 → asymptotic (= SciPy, no continuity correction). Auto with zeros drops them and goes exact on the reduced sample, as documented and labelled.
* U is for the first group in both explicit and `category_order` default orientation. PS = U/(n1 n2); rank-biserial = Cliff's δ (sign checked by direct pair counting).
* KW H and epsilon² (untruncated formula) are correct.
* Dunn: z, raw p and Holm p equal the independent pooled-rank, tie-corrected formula.
* Paired pairwise family on common complete blocks (18 of 20 rows) equals SciPy `wilcoxon(correction=False)` with BH.
* KS: exact untied = SciPy exact. Forced exact with ties is refused. Auto with ties → asymptotic plus a warning.
* Friedman Q and p equal SciPy (also with partly tied blocks); Kendall W = Q/(n(k − 1)).
* Degenerate inputs:
  * All values identical → refused.
  * An n1 = 1 group gives exact p = 1, equal to SciPy.
  * An identical pair inside the pairwise family is untested and not counted in m.
  * All-zero differences → `no_nonzero_differences`.
  * A KW group with n = 1 is handled.
* Runtime at the enumeration limits is fine: forced exact MW at N = 100 with ties takes 1.6 s; signed rank at n = 200 takes 0.12 s; N = 101 is refused, not switched.
* Mutants M15–M24 (U for the second group, continuity in signed rank, truncated ε², Dunn without tie correction, KS ties refusal removed, Holm→Bonferroni, zeros kept, probability-ordering two-sided, W with k) are all **killed**. M20 as first written turned out to be an equivalent mutant: `sx_d` is already complete-case. Its real version, M20b (pairwise deletion from `dat`), is **killed** by the PF012 `paired_complete` test. **M14 survives** (AUD3-08).

**Framework**:
* `constant_ok` is opt-in per spec, and only the 16 new keys use it (`out_fw.txt`).
* Inherited analyses still refuse a constant variable before R (t_one_sample, t_paired, t_welch, cor_pair). Mutant M25 (allow constant everywhere) is **killed** by inherited tests in `test_w1_02_ttests.py` and `test_w1_05_glm.py`.
* The `text` kind is used only by `rationale` (C38/C39) and `probs` (C22). Non-string values are refused. Every place a text option reaches R goes through `r_str` (rationale) or `Fraction` parsing (probs).
* The GUI `QLineEdit` read-back does not collide with other option widgets.

**Registry**:
* 18 records, one key per capability: C19–C22, C25–C26, C28–C39.
* All are `IMPLEMENTED_UNVERIFIED` and in `NEW_KEYS`.
* Operations are ordinary + code only.
* Effect intervals that do not exist are typed PROPOSED or unavailable.
* Limitations are honest, except for AUD3-06 and AUD3-07.

**Tests**:
* The oracles are independent: SciPy, statsmodels, enumeration, and pinned archive fixtures whose bytes match the v0.16.0 manifests.
* Tolerances are tight (1e-9 to 1e-12 relative, or the archive's per-key values).
* No vacuous assertions found. The two `or` assertions (`test_w1_03_categorical.py:172, 175`) are status guards next to substantive numeric assertions.
* 25 of 26 valid mutants are killed (M20 excluded as equivalent).

## 4. Verdicts

| Area | Verdict | Basis |
|---|---|---|
| Margin (C38/C39) | **GO-with-fixes** | Statistics correct in every probed design, direction and boundary. Fix AUD3-02 (GUI precision). AUD3-06 is follow-up documentation and spec work. |
| Categorical (C19–C22, C25–C26) | **GO** | All values match independent oracles. AUD3-04 is P3 usability. |
| Rank (C28–C37) | **GO-with-fixes** | Exact, asymptotic, ties and zeros all correct. Fix AUD3-01 (ordinal one-sample sign test). AUD3-05 is cosmetic. |
| Framework changes | **GO** | No bypass, and inherited constant refusals are intact. AUD3-03 (control characters break the R parse or DOCX export) should be sanitised. |
| Registry | **GO** | Honest. Correct the role wording (AUD3-07). |
| Tests | **GO-with-fixes** | Strong and independent. Add the auto-threshold boundary, the ordinal one-sample sign test and margin-precision tests (AUD3-08). |
