# ALPHA3-AUD15: corrective re-audit of AUD13-01..11

**Target:** `a3/stats` @ `b01506e`, pinned read-only at `E:\sx_a3_aud15b`. The working tree is clean.
**Predecessors:**
- `577908e` (AUD13 target), exported with `git archive` to `E:\sx_tmp\aud15\p577`.
- `41491ee`, the AUD13 export at `E:\sx_tmp\aud13\prev41`.

**Scope:** `git diff 577908e b01506e`, 10 files, +15083 / -48. It contains:
- `builders.py`, `assessment.py`, `registry.py`, `typed_adapters.py`, `typed_result.py`;
- the 41491ee fixture and its generator;
- `test_alpha3_audit13.py`, `test_w1_03_typed.py`;
- report §10.

**Requirements:** W1_A+B.md (W1.02, W1.03, W1.06, W1.07, W1.09); Milestone A draft rev1 (C09, C25, C39); Statistical_Edge_Case_Register_rev2; QA_Policy_rev4 severity; Fable_Audit_Protocol.md.

**Auditor:** independent. I did not write or change any code under review.
- Probes, outputs and the mutant runner are in `E:\sx_a3_work\audit15\`. Scratch is in `E:\sx_tmp\aud15\`.
- Runners: `py.bat` / `pt.bat` (pin), `pyprev.bat` (41491ee), `py577.bat` (577908e), `rs.bat` (Rscript 4.6.2).
- The installed packages are car 3.1.5, afex 1.5.1 and emmeans 2.0.4.
- The developer's report was used only to locate claims.

**Oracles (none from application output):**
- `rmo.py` (AUD13): orthonormal Helmert / Kronecker within-contrasts, a multivariate between regression (Type III, sum coding), traces, GG, Lecoutre HF, Mauchly with the Anderson p as in `stats::mauchly.test`, partial and Bakeman generalized eta², and equal-weight EMMs with pooled SE. It is re-validated against PF021 rm.1-rm.13 to rel <= 1.3e-13 (`p00_shape.out`).
- New in AUD15:
  - a within-pairwise oracle: per-participant contrast d = Y·c averaged over the other within factors; group means with equal weights; pooled SE over groups; df n − G; Holm.
  - `stats::mauchly.test` directly (`mau.R`);
  - SciPy / statsmodels for the W1.03 checks.

## 1. Closure table (AUD13)

| Item | Verdict | Evidence |
|---|---|---|
| AUD13-01 (P1) GG / HF / Mauchly silently dropped for small-unit data | **CLOSED for the reported trigger; the correction's own WARNING path is defective → AUD15-01 (P1), AUD15-02 (P2)** | See the evidence notes below the table. |
| AUD13-02 (P2) within pairwise from the grand fit | **CLOSED** | See the evidence notes below the table. |
| AUD13-03 (P2) 0.6 records of 41491ee refused | **CLOSED for 41491ee; the same defect recurs for 0.6 records written by 577908e → AUD15-03 (P2)** | See the evidence notes below the table. |
| AUD13-04 (P2) McNemar b = 0 untyped | **CLOSED, with residual AUD15-04 (P3)** | `p08_w103.out`, `p17_roundtrip.out`: b = 0 / c = 5 in both column orders gives a typed record; the matched OR is nonestimable with the reason "b = 0: … boundary (its log is −infinite)"; p 0.0625 and RD −0.2 / −0.1667 are correct. The displayed table still says "Matched odds ratio 0, ok" (AUD15-04). |
| AUD13-05 (P2) NI typed two-sided | **CLOSED** | See the evidence notes below the table. |
| AUD13-06 (P3) very-high-SNR data refused | **CLOSED** | Unit effects with error SD 1e-6, 1e-7 and 1e-9 now run (`p01b`). F / p match to <= 1.1e-10 (1e-6) and 1.8e-10 / 9.6e-9 (1e-7). At 1e-9 the error is 5e-6 rel in p, which is the data precision (11 significant digits of error on values near 50). Exact zeros are still refused at offset 0, ×1e-8, 1e12, in mixed designs, in the between stratum only and in the B / A:B strata only. |
| AUD13-07 (P3) duplicated / centred afex warnings | **CLOSED** | `p03_rm_edges.out`: one "Missing values" message with the raw values (28.61234 NA 26.44783); one aggregation message. |
| AUD13-08 (P3) "Not estimable (code)" typed failed | **CLOSED** | `p08d_signzero.out`, `p18_nonest.out`: sign one-sample / paired all-zero, TOST and NI zero SE are typed `nonestimable` with the builder's full text as the reason. |
| AUD13-09 (P3) family includes untested pairs | **CLOSED** | `p08c_family.out`: Cochran with e1 ≡ e2 gives family size 2, members e1−e3 / e2−e3, Holm 0.038422 = own Holm over 2; the untested pair has family None. The paired pairwise Wilcoxon with an all-zero pair gives size 2. |
| AUD13-10 (P3) mixed B-01 boundary rule | **CLOSED** | `p09_mixed_b01.out`: with a correlation of −1, the slope variance 0.232 and the residual 0.00268 are now `no_detected_concern`. The correlation item is serious, "Singular fit" is serious, and Convergence is `no_detected_concern`. |
| AUD13-11 (P2) 27 surviving mutants | **PARTIAL**: 42 / 53 killed, 9 real survivors (3 claimed killed in §10) | §3 |
| AUD10-06 / AUD10-07 (owner) | OPEN (owner) | Unchanged. |

**Evidence: AUD13-01 (CLOSED for the reported trigger).**
- `p02_small_units.out`: the AUD13 data at scales 1, 1e-3, 1e-4 and 1e-5 all give OK, GG df 1.1485 / 12.634, p_GG 0.066532 (oracle 0.0665325), HF 0.59798, Mauchly W 0.25861; the typed record is GG and B-01 is review.
- `p01b_oracle15.out`, 25 genuine designs: pure RM k3 at ×1, ×1e-8, ×1e-12, ×1e8, ×1e12; offsets 1e9 / 1e12; between-participant SD 1e8 and 1e10; RM 3x2 at ×1 / ×1e-8 / ×1e8; RM 3x3 at offset 1e6; mixed 5/9 × k3 at ×1 / ×1e-8 / ×1e8 / between SD 1e8; mixed 4/6/9 × 3x2 at ×1 / ×1e-8 / offset 1e9; mixed 4/6/9 × k2 at ×1e-8.
  - F, df, p, MSE, pes, ges, Mauchly W / p (≤ 2 contrasts), GG, HF, p_unc / p_GG / p_HF, EMM mean / SE / CI and within-pairwise estimate / SE / t / Holm p / df agree with `rmo` to <= 6e-15. The exceptions are data-limited cases where the oracle shares the same double rounding: values of 1e10 with error 0.1 give ≤ 1e-5 in p, and an offset of 1e9 with error 0.1 gives 1.4e-6 in pairwise p.
  - Pairwise CIs are Bonferroni-simultaneous as declared in the note; they match my own Bonferroni t intervals to 12 digits (`p13` d).
- `p13` (c): identical data at ×1, ×1e-8 and ×1e8 give identical status and messages (6 seeds).
- The typed record / B-01 decide triviality by within contrasts: `p13` e1/e2 and `p19` give "not computed" / `not_assessable`. Display names with spaces or symbols work (`p14_names.out`).

**Evidence: AUD13-02 (CLOSED).**
- `p11_rm_pairs.out`: between SD 1e6 and 1e7 with error 0.1 give c0−c2 SE 0.03711530644 vs the oracle 0.03711530644 (rel 0) and Holm p 0.00305917 = own.
- `p01b`: between SD 1e8 and 1e10 (RM) and 1e8 (mixed 5/9) match to rel <= 9e-16. Unbalanced mixed and two within factors are also exact.

**Evidence: AUD13-03 (CLOSED for 41491ee).**
- AUD13's own 41491ee project (`p05_read41.out`): **18 / 18 stored**.
- The developer's fixture (SHA-256 `d0ce99cf…a143`, equal to the pinned value) is genuine. My regeneration with `make_41491ee_records.py` on the 41491ee export (`E:\sx_tmp\aud15\regen41`) differs only in volatile fields: script / load-script hashes (temp path), plot file names and elapsed time. The typed records differ in no fact (`p15_fixcmp.out`). Both the fixture and my regeneration read "stored" 15 / 15.
- Tampers (assessment status, p_raw) are refused.
- The 0.5 reader still works: AUD12's a82cda5 project gives 9 stored and 2 migrated (`p04_read_a82.out`).
- 0.7 records written by the pin survive save / `Project.open` with "stored" for 5 kinds (`p17_roundtrip.out`).

**Evidence: AUD13-05 (CLOSED).**
- `p08_w103.out`: higher_better M −0.4 gives `estimand.alternative` 'greater', config `C39:noninferiority:cfg1:direction=higher_better`, p 0.0050004 (own t), bound −0.21593 'lower'.
- lower_better M 0.4 gives 'less', `…direction=lower_better`, p 0.038125, bound 0.37573 'upper'.

**AUD12 / AUD13 regression:**
- PF021 rm.1-rm.13 matches (`p00_shape.out`, ≤ 1.3e-13).
- `p12_rm_more.out` is unchanged: offset 1e12, a group of size 1, two between factors.
- W1.03 sign / binomial / McNemar / Cochran / KS / Dunn / pairwise Wilcoxon / TOST checks are as in AUD13 (`p08_w103.out`). The 3 "MISMATCH" lines for independent pairwise Wilcoxon with ties are the probe's alternative continuity convention and are identical to AUD13's accepted output.

**ATA-001..005 frozen inventories: UNCHANGED.** `inv_pin15.json` is byte-identical to AUD13's `inv_pin13.json` (SHA-256 `9d452d64…1ab6`). ATA-006..008: `mixed.py`, `survey.py` and `ata_pilot.py` are not in the diff.

## 2. New findings

### AUD15-01 (P1, CONFIRMED): when every within term's error SSP is singular, sphericity is still dropped silently; the ANOVA note claims Greenhouse-Geisser over an uncorrected p and the status is OK
**Requirement:** A annex C09 (GG primary; a correction "where defined"; "two levels no correction needed"), W1.02, B-01 (no false assumption statement; native warnings shown), and the AUD13-01 correction's own contract ("any within term with more than one within contrast that still lacks sphericity output is stated … status WARNING").

**Where:** `src/statexplore/analysis/builders.py:617-624`.
- `sx_sph_terms` is taken from `rownames(sx_sum$pval.adjustments)`.
- In car 3.1.5 `summary.Anova.mlm`, `table2` (pval.adjustments) is `na.omit`-ed only `if (nrow(table3) > 0)`, where table3 holds the Mauchly rows (`car_s2.R` output).
- When **no** term has a Mauchly row (every within term singular), the singular terms stay in pval.adjustments with NA epsilons. They therefore count as "having sphericity": `sx_nosph` is empty, and the fallback at `:623` is false for the same reason.
- The SSP warning was muffled at `:566`, so nothing is reported.

**Observed:**
- `p19_fewsubj.out`: **fewer participants than within levels** (n − 1 < k − 1, so the error SSP has rank ≤ n − 1 and GG / HF / Mauchly are undefined). This is an ordinary small pilot or single-case RM design.

  | Case | Pin b01506e | Oracle / 41491ee |
  |---|---|---|
  | n 4, k 6 | **Status OK, no message**; ANOVA df1 5, **p 0.01611**; note "within-subject effects use the Greenhouse-Geisser correction"; no Sphericity / Within-subject tables | p_unc 0.01611; at the GG lower bound 1/(k−1): p 0.1382. 41491ee: **WARNING** "one or more error SSP matrix: … corrections not available" (`p19_fewsubj_prev41.out`) |
  | n 3, k 4 | OK, no message, df1 3, p 0.3877, "GG" note | 41491ee WARNING |

- `p13_rm_paths.out` (e1 / e2): n 12, k 3, a within error confined to one contrast direction (exactly, or with an extra 1e-6 noise). The pin gives OK, no message, df 2, p 0.03431 under the GG note. The oracle gives GG 0.5000, **p_GG 0.07246**.
- In all these cases the typed record and B-01 correctly say "none: sphericity could not be computed … UNCORRECTED" / `not_assessable`. The displayed result and its status contradict the typed record.
- Partial singularity is handled: in a 3x3 design where A's stratum is singular and B's is not, the result is WARNING "could not be computed for: A, A:B" and the note is changed (`p13` e4).

**Impact:**
- A p-value that is not GG-corrected (here 0.016 instead of ≤ 0.138) is shown as the primary GG-corrected result with status OK. This is the same failure class as AUD13-01, which was rated P1, on a supported configuration that is common in small studies.
- 41491ee and alpha.2 warned; 577908e and b01506e do not. This is a regression that is still open.
- The developer's test covers only the typed layer, with tables removed by hand (`test_aud13_01_uncomputed_sphericity_is_never_trivial`). No real run reaches the R WARNING path (mutants N06 / N07, §3).

**Fix:** decide "has sphericity" from finite values, not row names. For example, use `sx_sph_terms <- rownames(pa)[is.finite(pa[, "GG eps"])]`, or use `rownames(sx_sum$sphericity.tests)`. Add real-run red tests: n 4 × k 6 RM, and a rank-1-error k 3 RM, both requiring WARNING, the changed note and no "GG" claim.

### AUD15-02 (P2, CONFIRMED): false WARNING and false "UNCORRECTED / sphericity could not be computed" statement for a between factor (≥ 3 groups) × a two-level within factor
**Where:**
- `builders.py:618`: `sx_nosph` selects within terms with `sx_at[["num Df"]] > 1`. num Df includes the **between** df, so g:B with 3 groups and a 2-level B has num Df 2 although it has one within contrast.
- When another within term has a Mauchly row, car's pval.adjustments omits the one-contrast term, so g:B is listed as "could not be computed".
- The typed layer uses `within_df` (`typed_adapters.py:264-273`) and correctly says "two levels … trivially" / `not_applicable`.

**Observed:**
- `p13` b2: 3 groups (5/6/7) × A(3) × B(2) gives Status **WARNING**, "Check: Sphericity … could not be computed for: g:B. Their df and p in the ANOVA table are UNCORRECTED". The ANOVA note becomes "Type III. UNCORRECTED df and p for g:B …".
- B-01 then contains both "Sphericity: g:B not_applicable" and a review_recommended "could not be computed for: g:B" item.
- The same happens in `p01b` for mixed 4/6/9 × 3x2 at ×1, ×1e-8 and offset 1e9.
- Controls without the warning: 2 groups × 3x2, 3 groups × A(2), 3 groups × 2x2 (b1, b3, b4). The numbers themselves are correct.

**Impact:** a common mixed design gets a false WARNING and a false statement in the ANOVA note and the B-01 assessment (the one-contrast term needs no correction). The status and the typed / B-01 records contradict each other. This was introduced by b01506e.

**Fix:** count within contrasts in R (the product of (levels − 1) over the within factors of the term), exactly as `_within_df` does. Add a test for 3 groups × A(3) × B(2) with status OK and an unchanged note.

### AUD15-03 (P2, CONFIRMED): every schema-0.6 typed record written by 577908e is refused as "edited or stale"
**Requirement:** W1.09 / B-08 backward compatibility. Same defect class as AUD12-02 and AUD13-03.

**Where:** `typed_result.py:405-423`, `_as_schema_06`, and `:430`. The "0.6-provisional" label covers **two layouts**:
- 41491ee: no `package`, n only where the check carried its own, builder rows typed `diagnostic`, no `p_reported`;
- 577908e: `package`, fit-level n, `assumption`, `p_reported` (AUD12-05), still labelled 0.6.

The projection reproduces only the 41491ee layout.

**Observed:** `p16_gen.py` was run with the 577908e export (`py577.bat`) → `E:\sx_tmp\aud15\rec577.json`, then read by the pin (`p16_read.out`). **7 of 7** stored records are refused:
- lm, McNemar, sign, TOST and RM give "stored typed record differs from its result (edited or stale record)". The diffs are `assessment[*].package` missing in fresh and `n` 40 → None.
- Both NI records give "made under another statistical configuration", because the config ID changed for AUD13-05; that refusal is defensible, since the stored record had the wrong side.
- The same generator with 41491ee is read as "stored" (lm).
- The 41491ee small-units RM record is refused because it holds the false "two levels / trivially" fact (`not_applicable` vs `not_assessable` now). That refusal is acceptable as "stale".

**Impact:** a false integrity accusation, and the loss of typed and B-01 views, for every typed result saved by the immediately preceding development build (577908e and round 3, which added the AUD12-05 fields). It has the same scope and rating as AUD13-03.

**Fix:** tell the two 0.6 layouts apart: try both projections, or key on the presence of `package` / `n_source`, as a versioned sub-layout. Add a genuine 577908e fixture made with `git archive`, as was done for 41491ee.

### AUD15-04 (P3, CONFIRMED): McNemar b = 0: the display says "Matched odds ratio 0, status ok" while the typed record says not estimable
**Where:**
- `categorical.py:333`: the builder status for b = 0 is "ok" with estimate 0.
- `typed_adapters.py:925-928` overrides this to nonestimable.
- For c = 0 the builder itself says "unavailable: c = 0 (infinite)".

**Observed:** `p17_roundtrip.out`: the "Paired effect measures" row is `['Matched odds ratio', 0, …, 'ok', …]`, and the typed effect is `nonestimable` with the reason "b = 0: …".

**Fix:** use one convention in the builder and the adapter (AUD13-04's fix text asked for both). Add a display assertion.

### AUD15-05 (P3, CONFIRMED, pre-existing, upstream): Mauchly p for terms with ≥ 3 within contrasts is car's mis-coded value, not `stats::mauchly.test`
**Where:** car 3.1.5, `summary.Anova.mlm` → local `mauchly()`. The w2 term uses `3 * p + 2` with p = `nrow(P)` (number of cells) where Anderson / `stats::mauchly.test` use `3 * pp + 2` (`mau.R` prints the source). The app displays car's value (`builders.py` Sphericity table) without disclosure.

**Observed:** `p13` (a), RM 3x3 A:B (4 contrasts): app 0.016690 vs `stats::mauchly.test` 0.016599 (rel 5.4e-3). W, and every term with ≤ 2 contrasts (w2 = 0), are exact. PF021 has only 2 contrasts and cannot detect this.

**Impact:** a small error in a displayed assumption-test p for factors with ≥ 4 levels or 3x3+ interactions. It is upstream and pre-existing.

**Fix:** compute Mauchly p from W yourself, or disclose it as car's convention. Add a 3x3 test against `stats::mauchly.test`.

### Observations (no finding)
- `make_41491ee_records.py` docstring says "GENUINE schema-0.5 typed records"; the assert and the content are 0.6 (trivial).
- "R warning: HF eps > 1 treated as 1" makes many clean RM results WARNING. This is pre-existing (41491ee has the same), scale-invariant (`p13` c), and shown once.

## 3. Mutants (`mutants15.py`; 19 test files incl. `test_alpha3_audit13.py`, `-x`)

**53 mutants**: 21 AUD13 survivors re-run, 2 AUD13 survivors re-targeted to the changed code (M09b, W12b), and 30 new mutants of the AUD13 corrections (N01-N30). Each mutant makes one textual change in a copy of the pinned `src`.

**Run 1 omitted the test file.** My first run (`mutants15_run1_no_aud13tests.out`) accidentally omitted `test_alpha3_audit13.py`. All of its 46 survivors were re-run with that file included (`mutants15_rerun.out`).

**Result: 42 KILLED, 11 SURVIVED.** Two survivors are equivalent or near-equivalent:
- **N02** (the grand fit is not rescaled): `sx_sg` is applied and undone consistently, and the between strata have no sphericity output.
- **W03** (the McNemar effect status is ignored): every non-ok row already carries estimate None, and the b = 0 case is set to None before that line.

That leaves **9 real survivors**:

| Mutant | What survives | Note |
|---|---|---|
| M03 ges not recomputed | afex's ges = the exact-strata ges on the test data | Report §10 says the AUD13-02 test "kills M03"; it does not. |
| W01 sign CI `sides` forced two-sided | not asserted | Report §10 claims W01 is killed; only W02 is. |
| W07 TOST decision forced "equivalent" | the α .10 test data are equivalent; no non-equivalent case | Report §10 claims W07 is killed. |
| N04 grand-fit (between) MSE not mapped back to the user's units | no test checks a between-term MSE at a non-unit scale | A wrong displayed value would pass. |
| **N06** "could not be computed" check never emitted | no real-run test reaches the R WARNING path | Same root cause as AUD15-01 / -02. |
| **N07** ANOVA note never changed to "UNCORRECTED" | same | Same root cause as AUD15-01 / -02. |
| N24 paired pairwise Wilcoxon family counts untested pairs | only the Cochran family is tested | AUD13-09 is half covered. |
| N25 Residual can be flagged "at the boundary" | the AUD13-10 test does not assert the Residual row with a small residual and no ±1 correlation | |
| N27 singularity is treated as a convergence concern | not asserted | |

**Killed (42):**
- M05, A21-A24, B02-B04, B08, B09, W02, W06, W08, W11-W15, M09b, W12b;
- N01, N03, N05, N08-N23 (excluding N24), N26, N28-N30.

The developer's new tests kill most of the AUD13 survivors and most of the new mutants. The surviving set is concentrated in exactly the paths where AUD15-01 / -02 were found.

**AUD13-11: PARTIALLY CLOSED.** 9 real survivors remain, 3 of which (M03, W01, W07) are claimed as killed in report §10. They are tracked under the verdict as a P2 coverage gap.

## 4. Test runs
- **Pin suite:** test_backward_compat, all test_alpha3_* (incl. audit13), all test_w1_*, test_gui, test_mixed, test_survey (30 files): **687 passed, 6 skipped, 0 failed** (`suite15.out`). The 6 skips are the declared W1 contract skips.
- `test_alpha3_audit13.py` alone: 34 passed.

## 5. Verdict
**Closed:**
- AUD13-02, -05, -06, -07, -08, -09 and -10 are closed.
- AUD13-04 is closed with a cosmetic-class residual (AUD15-04).
- AUD13-03 is closed for 41491ee: genuine fixture verified by independent regeneration, and 18 / 18 of AUD13's own project records stored.
- AUD13-01 is closed for its reported trigger: small or huge units, offsets and spreads give identical GG / HF / Mauchly / p, matching an independent oracle to <= 1e-14, and the typed / B-01 layers never call a multi-contrast term trivial.
- ATA-001..005 are byte-identical, and the suite is green.

**However:**
- **AUD15-01 (P1):** the new WARNING path never fires when every within term's SSP is singular. For example, with fewer participants than levels (n 4 × k 6), the app shows an uncorrected p (0.016 vs ≤ 0.138) under a "Greenhouse-Geisser" note with status OK, while 41491ee warned. The displayed result also contradicts its own typed record.
- **AUD15-02 (P2):** a false WARNING and a false "UNCORRECTED" statement for ≥ 3 groups × a two-level within factor next to a multi-level within factor.
- **AUD15-03 (P2):** every 0.6 record written by 577908e is refused as edited.
- **P3:** AUD15-04 and AUD15-05.
- **AUD13-11 (P2, coverage gap):** 9 real surviving mutants, including both lines of the new WARNING path (N06, N07) and three that report §10 claims are killed (M03, W01, W07).

**Overall: NO-GO (HOLD) for `b01506e`.** It is expected to become GO-with-owner-items once:
- AUD15-01 to -03 are corrected with real-run red / green tests;
- the mutant survivors in §3 are killed;
- the P3 items are fixed or owner-dispositioned;
- AUD10-06 is dispositioned.

**Limitations:**
- No frozen build, installer, GUI-interactive or ATA candidate-source pilot was run; ATA-006..008 were not re-executed (no source change).
- Mutants ran against 19 named test files with `-x`, not the full suite.
- The developer's red log was not re-executed.
- There is no guarantee of zero remaining errors.
