# ALPHA3-AUD16: corrective re-audit of AUD15-01..05 and the AUD15 mutant survivors

**Target:** `a3/stats` @ `686c4a6`, pinned read-only at `E:\sx_a3_aud16b`. The working tree is clean (only the untracked `r/library` junction).
**Predecessors:**
- `b01506e` (AUD15 target), exported with `git archive` to `E:\sx_tmp\aud16\pb015`.
- `577908e`, the AUD15 export at `E:\sx_tmp\aud15\p577`.

**Scope:** `git diff b01506e 686c4a6`, 9 files, +18864 / -20:
- `builders.py` (`_anova_rm`);
- `categorical.py` (`_mcnemar`);
- `typed_result.py` (`verify_stored`, `_as_schema_06_577908e`);
- the 577908e fixture and its generator;
- the 41491ee generator docstring;
- `test_alpha3_audit13.py` (one tolerance);
- the new `test_alpha3_audit15.py`;
- report §11.

`typed_adapters.py`, `assessment.py`, `registry.py`, `mixed.py`, `survey.py` and `ata_pilot.py` are unchanged. I inspected their callers of the changed tables.

**Requirements:** W1_A+B.md (W1.02, W1.03, W1.06, W1.07, W1.09); Milestone A draft rev1 (C09, C25); Statistical_Edge_Case_Register_rev2; Fable_Audit_Protocol.md (passes 1-4 and 7 executed; 5-6 not in scope).

**Auditor:** independent. I did not change any code under review. The developer's report was used only to locate claims.
- Probes, outputs and runners are in `E:\sx_a3_work\audit16\`. Scratch is in `E:\sx_tmp\aud16\`.
- Runners:
  - `py.bat` / `pt.bat` run the pin;
  - `pyb015.bat` runs b01506e;
  - `py577_16.bat` runs 577908e;
  - `pym03.bat` runs a hand-made mutant copy;
  - `rs.bat` runs Rscript 4.6.2 `--vanilla`.
- Installed packages: car 3.1.5, afex 1.5.1, emmeans 2.0.4.

**Oracles (none from application output):**
- `rmo.py` (AUD13/15). The only change is a guard that avoids a Python ZeroDivisionError when dfe = 1. It is re-validated against PF021 rm.1-rm.13 to rel <= 1.3e-13 (`p00_shape.out`).
- New in AUD16:
  - A rank-based singularity decision per within stratum from the eigenvalues of each term's error SSP (`p20_sph_matrix.py: singular_terms`). It is independent of car's `singular` flag.
  - `stats::mauchly.test(lm(Y %*% C ~ 1 | g))` in a fresh Rscript (`p21_mauchly.py` → `p21_mau.R`).
  - A cell-by-cell differential of the pin against b01506e over 60 random designs (`p24_cmp.py`).

## 1. Closure table (AUD15)

| Item | Verdict | Evidence |
|---|---|---|
| AUD15-01 (P1): all within strata singular → uncorrected p under a GG note, status OK | **VERIFIED_FIXED** | See the evidence notes below the table. |
| AUD15-02 (P2): false "could not be computed" for between (≥ 3 groups) × a two-level within factor | **VERIFIED_FIXED** | See the evidence notes below the table. |
| AUD15-03 (P2): 0.6 records of 577908e refused | **VERIFIED_FIXED** | See the evidence notes below the table. |
| AUD15-04 (P3): McNemar b = 0 displayed as "Matched odds ratio 0, ok" | **VERIFIED_FIXED** | See the evidence notes below the table. |
| AUD15-05 (P3): Mauchly p for ≥ 3 contrasts used car's mis-coded second-order term | **VERIFIED_FIXED**, with a residual provenance label → AUD16-02 (P3) | See the evidence notes below the table. |
| AUD13-11 / AUD15 §3: 9 real surviving mutants | **8 of 9 KILLED. M03 still SURVIVES** (report §11 again claims it is killed); it is near-equivalent, see §3 | See §3. New K-series survivors → AUD16-01 (P3). |
| AUD10-06 / AUD10-07 (owner) | OPEN (owner) | Unchanged. |

**Evidence: AUD15-01 (VERIFIED_FIXED).**
- The R code decides availability from finite values. `sx_ok` holds the terms with both a finite GG epsilon and a finite Mauchly W (`builders.py:610-613`).
- I read car 3.1.5's code (`car_src.R`). In `summary.Anova.mlm`, GG, HF and Mauchly are all gated by the same `singular[term]` flag, and table3 is always passed through `na.omit`. A term therefore cannot have a finite GG without a finite W.
- `p20_sph_matrix.out`: **29 designs, 0 failures.** Each design is checked against the oracle for every term: the sphericity rows, ANOVA df1 / p, the message and note term lists, the GG claim, the typed correction and the B-01 status. The worst relative error is 1.3e-14.
  - All within terms singular:
    - n4 k6, n3 k4, n2 k3, n5 k8;
    - rank-1 error k3 at ×1, ×1e-8 and ×1e8;
    - n2 3×3;
    - mixed 2+2 × k4.
  - Result: WARNING, "could not be computed for: <exactly the oracle-singular terms>", and the note "Type III. UNCORRECTED df and p for … (sphericity could not be computed)." with **no Greenhouse-Geisser claim**. ANOVA df1 = q and p = the oracle p_unc. There is no Sphericity or Within table. The typed correction says "could not be computed", and B-01 is `not_assessable` plus one native item.
- `p19_fewsubj.out` (the AUD15 trigger):
  - n 4 × k 6 is now WARNING, with p 0.016109 labelled UNCORRECTED. b01506e gave OK under a GG note.
  - n 3 × k 4 behaves the same way.
- `p13` e1 / e2 are now WARNING.

**Evidence: AUD15-02 (VERIFIED_FIXED).**
- `sx_wcon` multiplies (levels − 1) over the term's within factors only (`builders.py:604-605`, `:635`).
- `p13` b2 (3 groups 5/6/7 × A3 × B2): OK, no message, unchanged note. b01506e gave WARNING "could not be computed for: g:B".
- `p01b` MIX 4/6/9 × 3x2: now OK.
- `p20` (3g × A3 × B2, 3g × A2 × B3, 3g × A2, 3g × 2x2, 3g × A4): pass.
- `p24`: 2 of 60 random designs (D30, D51) lose exactly this false message; there are no other message changes.

**Evidence: AUD15-03 (VERIFIED_FIXED).**
- The developer's fixture is genuine (`p22_reader.out`):
  - SHA-256 `db7d703a…ebf4` equals the pinned value.
  - My regeneration with the developer's generator on my own 577908e export (`E:\sx_tmp\aud16\regen577`) gives the same 20 cases. The typed records have **0 differences**; the results differ only in volatile provenance hashes and plot file names.
- The pin reads as "stored":
  - dev 577908e 20 / 20;
  - my regeneration 20 / 20;
  - dev 41491ee 15 / 15;
  - AUD13's own 41491ee project 18 / 18 (`p05_read41.out`);
  - AUD12's a82cda5 project 9 stored + 2 migrated (`p04_read_a82.out`, the 0.5 / 0.4 path).
- AUD15's independent p16 records from 577908e are now 4 stored. The 3 refusals are the accepted ones: NI (wrong configuration) and the small-units RM (which holds the false "two levels" fact).
- Tampers are refused (`p22` §3):
  - the 41491ee-style changes n → None, package removed and assumption → diagnostic applied to genuine 577908e records;
  - b01506e markers (n_source, within_df, sphericity) added;
  - p_raw edits and status flips;
  - package added to a 41491ee record.
  The "ACCEPTED" lines in `p22` are no-op tampers: the key was already absent or null, which I verified in the raw records.
- **Schema-versioning rule.** It is recorded as a comment at `typed_result.py:392-393`. 686c4a6 does not change the record layout, because the typed-record builders (`typed_adapters.py`, `assessment.py`, `typed_record`) are not in the diff. It writes 0.7 like b01506e.
  - Continuity check: b01506e-written 0.7 records (7 p16 kinds + 20 generator kinds, `E:\sx_tmp\aud16\recb015.json`, `regenb015\`) read 27 / 27 "stored" by the pin.
  - The pin's own 0.7 records survive save / `Project.open` (`p17_roundtrip.out`).
  - The rule is a convention only; no test enforces it (see AUD16-02 for a related consequence).

**Evidence: AUD15-04 (VERIFIED_FIXED).** `p23_mcnemar.out` covers b = 0 / c = 5, b = 0 / c = 1 and b = c = 0, each in both column orders:
- The display shows estimate None with status "unavailable: b = 0 (the matched odds ratio is 0, on its boundary)", "unavailable: c = 0 (infinite)" or "unavailable: no discordant pairs".
- The typed record is `nonestimable` with the same text. p and RD are unchanged (p 0.0625).
- b = 3 / c = 5 still gives 0.6, ok.
- Historical b01506e b = 0 results keep their old display ("0, ok") and their records verify as "stored". The table is not in any ATA inventory.

**Evidence: AUD15-05 (VERIFIED_FIXED).**
- `p21_mauchly.out`: 30 sphericity rows in 13 designs against `stats::mauchly.test(lm(Y %*% C ~ 1 / ~ g))` in a fresh Rscript.
  - The designs include q = 3, 4, 5, 6 and 9 (k4, k5, k6, 3x3, 4x3, 4x4) and mixed 4/7/9 with k4, 3x3, 4x2 and k5 at ×1e-7.
  - W and p agree to <= 3.5e-14.
  - The one 2.5e-8 case is offset 1e9, where the uncentred R oracle loses digits. The centred `rmo` oracle reproduces the app's value exactly (`p21b.py`).
- `sx_nerr = df.residual(sx_fitW$lm)` correctly gives n − G for mixed designs.
- **PF021 is unaffected:** rm.11 app 0.27832663389611323 vs PF 0.2783266338960946 (6.7e-15), and rm.1-rm.13 agree (`p00_shape.out`).
- `p24`: every one of the 63 changed Mauchly p values belongs to a term with q ≥ 3; all 65 q = 2 rows are bit-identical to b01506e.

## 2. New findings

### AUD16-01 (P3, COVERAGE GAP): four real mutants of the corrected code survive the complete 31-file suite
**Requirement:** Fable protocol pass 4 (verifier strength); the W1 red / green rule.

**Observed (`mutants16.out`):**
- **N19** `typed_adapters.py` b = 0 override disabled (`if eid == "ratio.matched_or" and stt == "ok" and est == 0`).
  - With the new builder this rule only matters for **results stored by b01506e or earlier**. With it removed, a genuine b01506e McNemar b = 0 record is refused: "mcnemar: Matched odds ratio: a ratio estimate must be > 0 (got 0.0)".
  - Reproduction: `p23_n19_mutant.out` (cases b0_c5, c0_b5_swap, b0_c1).
  - No fixture contains a b = 0 McNemar from a pre-686c4a6 build, so a backward-compatibility regression of the AUD13-04 class would pass.
- **K05** `builders.py:616`, Mauchly n `df.residual(sx_fitW$lm)` → `nrow(wide) − 1`. This is wrong for every mixed design (n − G is required). `test_aud15_05` covers only one-group RM. The pin's value is correct (`p21`, mixed rows); the guard is missing.
- **K18 / K20** `builders.py:637` / `:639`: the message and note list only the first non-computable term. Every real-run test has exactly one such term (`t`). The pin itself lists all terms correctly (`p20`: "A, B, A:B", "B, g:B, A:B, g:A:B").

**Impact:** no wrong output today. The following paths could regress without a red test:
- the backward-compatibility path for historical b = 0 records;
- mixed-design Mauchly p;
- multi-term disclosure.

**Fix:** add three tests:
- a genuine b01506e (or `git archive`) McNemar b = 0 record verified as stored;
- a mixed (G ≥ 2) Mauchly W / p check against `mauchly.test(lm(Y %*% C ~ g))`;
- a real run with ≥ 2 non-computable terms that asserts the full list in the message and the note (e.g. n 2 × 3x3, or n 3 × A3 × B4).

### AUD16-02 (P3, CONFIRMED): Mauchly provenance still names car in the typed record and B-01, although the p is no longer car's
**Where:**
- `typed_adapters.py:311`: the diagnostic algorithm is "car (via afex summary) Mauchly test".
- `assessment.py:234`: the B-01 algorithm is "Mauchly's test (car, via afex)".
- The display note at `builders.py:620-621` correctly says "Mauchly p as R's stats::mauchly.test".

**Observed:**
- For any 3x3 / k ≥ 4 design, the Sphericity table note and the typed / B-01 algorithm labels disagree about which implementation produced the p (`p21`, `p00_shape` note).
- Because neither the schema (0.7), the configuration ID nor the labels changed, a b01506e 0.7 record (car's p, e.g. 0.016690) and a 686c4a6 0.7 record (0.016599) of the same data carry different Mauchly p under identical provenance (`p24`: 63 rows differ).

**Impact:** a provenance / teaching-label inaccuracy only. The numbers are right, and verification uses each record's own stored result, so nothing is refused.

**Fix:** relabel the two algorithm strings to the actual method: car W, with p by `stats::mauchly.test`'s Anderson approximation. Optionally state in the report / ledger that pre-686c4a6 results carry car's p for terms with ≥ 3 contrasts.

### Observations (no finding)
- **M03 is effectively equivalent at the pin.** `p25_m03_*.out`: afex's generalized eta² from the grand-mean-centred fit differs from the exact-strata value by at most 4.3e-7 relative, even with between-participant SD 1e9, and by about 1e-15 in ordinary data. A rel-1e-6 test cannot kill it. Report §11 nevertheless says "M03: … abs=0" kills it; it does not (`mutants16.out`). This is the second consecutive incorrect kill claim for M03; the claim should be withdrawn.
- **K19** (`sx_e <- rownames(sx_adj)`) is equivalent, because `sx_adj` is already subset to `sx_ok`. **N02** and **W03** remain equivalent, as in AUD15.
- **A near-singular stratum is reported as "could not be computed".** Examples are `p13` e2 (an error direction 1e-6 of the other) and e4 (A stratum error 1e-6 of B's). The oracle's GG is defined (0.50 / 0.987), but car's `singular` flag is set; this behaviour is pre-existing. The app discloses it (WARNING, UNCORRECTED, typed `not_assessable`), so the result is conservative, not false.
- `sx_ssp` is now set but never read (`builders.py:563-566`). It is dead code, harmless.
- The two-level-only note still says "within-subject effects use the Greenhouse-Geisser correction (afex default)". With epsilon ≡ 1 this is true but vacuous. It is pre-existing.

## 3. Mutants (`mutants16.py`; all 31 test files, including `test_alpha3_audit13.py` and `test_alpha3_audit15.py`; `-x`; 4 parallel)

**71 mutants:**
- the 53 AUD15 mutants, with N06 re-targeted to the new `sx_nosph` line;
- 18 new K-series mutants of the AUD15 corrections. K13 and K14 were not built: by car's `na.omit` they are provably equivalent.

**Result: 63 KILLED, 8 SURVIVED.**

**AUD15 real survivors:**

| Mutant | AUD16 | Killing test |
|---|---|---|
| M03 ges not recomputed | **SURVIVED** (near-equivalent, ≤ 4.3e-7 rel) | — |
| W01 sign CI sides | KILLED | `test_aud15_w01_w07_…` |
| W07 TOST decision forced | KILLED | `test_aud15_03_…[tost]` and `test_aud15_w01_w07_…` |
| N04 between MSE not mapped | KILLED | `test_aud15_n04_…` |
| N06 nosph never | KILLED | `test_aud15_01_…[n4_k6]` |
| N07 note not changed | KILLED | `test_aud15_01_…[n4_k6]` |
| N24 Wilcoxon family | KILLED | `test_aud15_n24_…` |
| N25 residual at boundary | KILLED | `test_aud15_n25_n27_…` |
| N27 singular as convergence | KILLED | `test_aud15_n25_n27_…` |

**K-series:**
- KILLED: K01, K02, K03, K04, K06, K07, K08, K09, K10, K11, K12, K15, K16, K17.
- SURVIVED: K05, K18, K19 (equivalent) and K20 → AUD16-01.

**Other survivors:**
- N19 (real) → AUD16-01.
- N02 and W03: equivalent, as in AUD15.

## 4. Regression: RM / mixed ANOVA (nothing else moved)

**Oracle sweep (`p24_oracle.out`):** 60 random designs, all of which pass every `p20` check with max rel ≤ 2.5e-14. The design space covers:
- k 2-5 or two factors up to 4x3;
- 1-3 groups of 2-11 participants;
- scales 1e-6 / 1 / 1e6 and offsets 0 / 50 / 1e4;
- many singular strata.

**Differential pin vs b01506e (`p24_cmp.py`), same 60 designs, every cell:** the only differences are the intended ones.
- Mauchly p for q ≥ 3 changed (63 rows); every q = 2 row is identical.
- The Sphericity note changed.
- 7 designs moved from OK to WARNING because of AUD15-01 (all fewer-participants designs).
- 2 designs lost the false AUD15-02 message.
- The message and note wording changed.

No ANOVA F / df / p / MSE / eta², EMM, pairwise or Within-table value changed.

**AUD15 probes re-run on the pin (output identical to AUD15 unless noted):**
- `p01b_oracle15.out`: 25 designs including EMMs and within pairwise. The only changes are Mauchly p rounding and the 3x3 Mauchly p, now 3.4e-13 where it was 8.4e-3; MIX 4/6/9 × 3x2 is now OK.
- `p02`, `p03`, `p09`, `p11`, `p12`, `p14`: identical.

**ATA-001..005 frozen inventories UNCHANGED:** `inv_pin16.json` is byte-identical to `inv_pin15.json` (SHA-256 `9d452d64…1ab6`). ATA-006..008 sources are not in the diff.

## 5. Test runs
- **Pin suite** (31 files: test_backward_compat, all test_alpha3_* incl. audit13 / audit15, all test_w1_*, test_gui, test_mixed, test_survey): **716 passed, 6 skipped, 0 failed** (`suite16.out`). The 6 skips are the declared W1 design skips.
- The developer's red log was not re-executed. Red behaviour of the AUD15 tests on b01506e is implied by my b01506e probes (`p24` differential, `p23`) and by the kills of K01-K17.

## 6. Verdict
**Closed:**
- AUD15-01 to -05 are VERIFIED_FIXED against independent oracles. These include a fresh-Rscript `mauchly.test` for terms with ≥ 3 contrasts, a rank-based singularity oracle across 89 designs and genuine regenerated 577908e fixtures.
- 8 of the 9 AUD15 mutant survivors are killed.
- PF021, ATA-001..005, the 0.4 / 0.5 / 0.6 (both layouts) / 0.7 readers and every RM / mixed number outside the intended changes are unchanged. The suite is green.

**Open:**
- AUD16-01 (P3, coverage gap: N19, K05, K18 and K20 survive).
- AUD16-02 (P3, Mauchly provenance label).
- The withdrawn M03 claim (observation).
- AUD10-06 / AUD10-07 (owner).

There is no P0-P2 finding.

**Overall: HOLD (minor) for `686c4a6`.** Under the protocol, non-cosmetic P3 items keep a HOLD until fixed. It is expected to become **GO-with-owner-items** once:
- the AUD16-01 tests are added;
- the AUD16-02 labels are corrected (or AUD16-02 is owner-dispositioned as cosmetic);
- AUD10-06 is dispositioned.

The statistical output of the RM / mixed ANOVA at this pin is, as far as tested, correct.

**Limitations:**
- No frozen build, installer, GUI-interactive or ATA candidate-source pilot was run.
- At most two within factors were tested; the app refuses three.
- The near-singular threshold is car's and was characterised only by examples.
- There is no guarantee of zero remaining errors.
