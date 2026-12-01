# StatExplore Alpha.3: independent internal audit 6 (corrective re-audit of AUD5)

Auditor: independent internal auditor. I did not write the code under review. Date: 2026-12-01.
Target: `aec482a` (`dev/alpha3`), pinned read-only at `E:\sx_a3_aud6`. Prior report: `docs/w1/ALPHA3_AUDIT5_REPORT.md`
(AUD5-01..08 and the partial residuals AUD4A-07, AUD4B-10, -11, -13, -17, -19). Dispositions: `docs/w1/ALPHA3_LEDGER.md`
section 4m. Tests: `tests/test_alpha3_audit2_3.py` (AUD5 section).

Nothing in the repository or any worktree was modified. All probes and outputs are in `E:\sx_a3_work\audit6\`; scratch is
in `E:\sx_tmp\aud6\`. Every persistence and GUI probe used `STATEXPLORE_RECOVERY_DIR` under `E:\sx_tmp\aud6`. The full
suite was not run (RAM limit). Mutants were applied to copies of `src` under `E:\sx_tmp\aud6\mut\`.

## 1. Method and oracles

| Area | Probe (output) | Oracle, independent of the application |
|---|---|---|
| AUD5-01 MLE existence | `lp1.py` (`lp1_s11.out`, `lp1_s21.out`, `lp1_s31.out`; seed 1 run inline), `lp6.py`, `c219.R` (`c219.out`), `lp7.out` | **960 random designs** (490 infinite / 470 finite): 1–4 predictors drawn from sparse-level factors (Dirichlet cell probabilities), text factors, ordinal codes, numeric 0/1 indicators, continuous, continuous with many zeros, integer counts; `none` / `two_way` / `full`; 30 % with an exposure offset; 20 % with missing values; forced zero cells, opposite-cell patterns, continuous thresholds and near-separations. Three oracles: (1) **column space**: patsy treatment-coded design (R's coding, raw unscaled numerics); rank(X_app) = rank(X_patsy) = rank([X_app X_patsy]); (2) **Haberman's existence condition** (a different LP formulation: is there μ > 0 with X′μ = X′y; maximise min μ), solved with `highs-ds`; (3) my own damped Newton Poisson fit (400 iterations; depth of the lowest fitted log-mean). Count oracle: the exact **facial set** (for each zero design point, max μ_j over {μ ≥ 0 : X′μ = X′y}, `highs-ipm`). Disagreements re-checked with R `glm` (maxit up to 2000). |
| AUD5-01 edge cases | `lp2.py` (`lp2.out`), `lp2b.py` (`lp2b.out`), `lp3.py`, `lp5.py` (`lp5.out`), `lp8.py` (`lp8.out`) | Analytic MLE (slope = log(1.5)/δ), the AUD5 2×2×2 case, refusal precedence, one positive count at an extreme / interior x. |
| AUD5-01 runtime | `lp4.py` (`lp4.out`, `lp4b.out`, `lp4c.out`), `rtime.R` (`rtime.out`) | R `glm` time for the same model. |
| Persistence | `p7.py` (`p7.out`), `p8.py` (`p8.out`) | SHA-256, directory listings, fault injection (partial copy + `OSError` / `KeyboardInterrupt`, failed rename), corrupt pages / JSON. |
| Recovery GUI | `test_aud6_recovery.py` (`rec.out`, `rec2.out`) | `MainWindow` offscreen; 14 extra malformed sidecar values; two live windows. |
| Two proportions / monotonicity | `d5.py` (`d5_tp.out`, `d5_mono.out`), `d6.py`, `d7.py` (`d6.out`) | My own vectorised two-proportion power (scipy.special `ndtr`), exhaustive to MAX_N; 450 random specs of the 9 other designs scanned n by n; generated R scripts run in `Rscript --vanilla`. |
| NB2 / labels / messages | `g4.py` + `nb_inject.R` (`nb_inject.out`), `sp_app.py` (`sp_app.out`), `sp_src.R` (`sp_src.out`), `g6.py` (`g6.out`) | R's own `cor.test.default` source; `MASS::glm.nb` injection. |
| Highlighter / search | `test_aud6_gui.py` (`gui.out`) | Expected R tokenisation by hand. |
| Tests | `red.bat` (`red_f8ea89d.out`, `green_aec482a.out`), `mutants6.py` (`mutants6.out`) | 27 textual mutants of the corrections. |

## 2. Closure table

| Finding | Verdict | Evidence (and new defects) |
|---|---|---|
| **AUD5-01** (P2) infinite MLE accepted | **CLOSED** (new P3s AUD6-02, -04, -05) | The LP is mathematically exact: the Poisson / quasi-Poisson / NB2 (fixed θ) log-likelihood has a recession direction iff X_p d = 0, X_z d ≤ 0, X_z d ≠ 0, which is what the LP decides (its optimum is ≥ 1 when a direction exists, so the 1e-7 threshold has a wide margin). **960 random designs: 0 false refusals, 0 false acceptances, 0 column-space mismatches**, and 0 disagreements with Haberman's condition. Two Newton-oracle "accepts" were oracle artefacts: in case 219 R converges in 10 iterations, max\|B\| = 11.9, and min fitted = 5e-12; case 269 is ill-conditioning of my uncentred oracle design. The AUD5 2×2×2 opposite-cell case is now refused for `two_way` and `full` for Poisson, quasi-Poisson and NB2. Gamma is not checked, which is correct. A single zero 3-way cell is accepted for `two_way` and refused for `full`, which is correct (`lp8.out`). Near-coincident positive rows (finite MLE, slope up to 4e7) gave no false refusal down to δ = 1e-8 (`lp2b.out`). A single positive count at the extreme x is refused; at an interior x it runs (OK). Python's design (all-level dummies, standardised numerics, products) spans R's treatment-coded space, including factor × numeric and numeric × numeric. Treatments are applied before `check`, so the same is_categorical drives both sides. |
| **AUD5-02** (P3) NB2 reduced-boundary row | **CLOSED** | The app's own NB2 script was run with `glm.nb` injected (reduced fits get SE.θ = NaN). The script completes, and `sx_nt` has 8 columns with the status "not computable: the reduced NB2 model's theta is at its boundary" (`nb_inject.out`). |
| **AUD5-03** (P3) two-proportion minimal n | **CLOSED** | **4 020 specs** (a 3 840-point grid plus random ones): p from 0.001 to 0.9995, ratio from 0.1 to 10, one- and two-sided, α from 0.001 to 0.45, unreachable targets included. The app matches the independent exhaustive oracle with **0 mismatches**. 25 specs are unreachable and are refused with "not reached". The maximum solve time is 0.88 s (first call; scipy import). The sawtooth case gives 10 in both the app and the R script (`d6.out`). **The other 9 designs:** 450 random specs, including α = 1e-6, target 0.999999, ratio 0.1–10, k up to 19. They show 0 power decreases and 0 minimal-n mismatches (`d5_mono.out`), so the remaining bisection is sound. When the app says "MDE not available", the R script now prints "MDE … not available" (`d6.out`). Docstrings are corrected; the bisection comment ("non-decreasing for every declared model") now applies only to the non-two_prop branch. |
| **AUD5-04** (P2) partial backup prunes history | **CLOSED** (residual: silent; and a sibling path, AUD6-01) | A partial copy followed by `OSError`: backups unchanged and no leftovers. A failing rename of `.partial`: backups unchanged and the save succeeds. Every listed backup opens (`p7.out`). Residuals: (a) a `KeyboardInterrupt` during the copy leaves a hidden `.p.<ts>.sxp.partial` forever. It is never counted or pruned and is harmless, but it is never cleaned up. (b) The user is still not told that no backup was written (AUD5-04 recommended a status line). (c) The **migration** backup on the same code path is still a plain non-atomic copy: **AUD6-01**. |
| **AUD5-05** (P3) malformed sidecar crashes the dialog | **CLOSED** (residual AUD6-06) | 5 + 14 malformed values gave **no exception**: `loaded_version` "abc", [1], 3.7, None, 99, True, 0, −1, 10³⁰, "1"; `original` "", ["x"], {…}, a relative path, an embedded NUL; `results` / `saved_at` / `session` of the wrong type; `file` pointing elsewhere (it is ignored; the `.sxp` next to the sidecar is used). See `rec.out` and `rec2.out`. Cosmetic: the prompt shows "Recovery copy of ['x']". |
| **AUD5-06** (P3) Spearman 1290 | **CLOSED** | R 4.6.2 source: `if (n <= 1290 && exact) .Call(C_pRho…)` (`sp_src.out`). The app labels n = 9 exact, 10 / 1289 / 1290 Edgeworth and 1291 "asymptotic t (n > 1290)" (`sp_app.out`). |
| **AUD5-07** (P3) ill-conditioning shown as non-convergence | **CLOSED** | x = 1e9 + N(0, 1) and 1e6 + N(0, 1e-3), Poisson and quasi-Poisson: the message is "The model did not converge. The design is ill-conditioned (…); centring it usually removes this warning." Well-conditioned controls show no hint (`g6.out`). |
| **AUD5-08** (P3) own / live copies offered | **PARTIAL** | The own session's copies are hidden from both the notice and the dialog (`rec.out`: "There is no unsaved work to recover"). **Another live window's** copy is still offered as "unsaved work from an earlier session". Answering No there deletes that live session's only recovery copy (`rec2.out`: "w1 copies left: 0"). The docstring now calls this intended; the second half of AUD5-08 is unchanged. |
| AUD4A-07 residual (P3) raw theta-limit warnings | **CLOSED for presence; new defect AUD6-03** | All 18 accepted fits with "iteration / alternation limit reached" now carry the typed check (`g6.out`). But the text is emitted as **three separate check lines**, and it claims "close to the Poisson limit" even for θ̂ = 0.07 (strong overdispersion). |
| AUD4B-10 residual (P3) validation scope | **CLOSED** | Corrupt data pages (with an intact footer), a broken result JSON, a broken variable JSON and a broken change JSON are all refused, and the original is unchanged (`p8.out`). Cost: 16 000 × 170 with 300 results saves in 0.47 s, the same as f8ea89d's 0.46 s. The full decode adds 0.012 s and the JSON parse 0.004 s. 200 000 × 40 saves in 1.85 s (was 1.67 s). No false refusals: NaN / ±Inf, empty and NUL-free Unicode text, datetimes, zero rows, 0 / 1 results, and the v1.0 fixture round trip all pass (`p7.out`). Not covered, and with no natural trigger: well-formed JSON of the wrong shape (`[]`, `42`) is accepted, and the file then fails to open. |
| AUD4B-11 residual (P3) | **CLOSED** | See AUD5-05. All damaged-entry cases from AUD5 are reported, never fatal (`rec.out`). |
| AUD4B-13 residual (P3) | **CLOSED** | See AUD5-06. |
| AUD4B-17 residual (P3) highlighter | **CLOSED** | `` `score #1` ``, `` `it's #x` ``, a string containing a backtick, a two-line string with `#` on line 2, an escaped quote carried across lines, and an apostrophe inside a comment are all tokenised as R does (`gui.out`). |
| AUD4B-19 residual (P3) search | **CLOSED (cosmetic regression AUD6-07)** | "t test" now gives 4 results (was 22); "spearman" gives cor_pair, cor_partial and cor_matrix; "kendall" also finds Kendall's W (friedman). But "η²" now shows all 49 analyses (was 0). |

**Counts (14 items):** CLOSED 13 (AUD5-01..07, AUD4A-07, AUD4B-10, -11, -13, -17, -19); PARTIAL 1 (AUD5-08);
NOT CLOSED 0. New defects introduced by the corrections: AUD5-01 → AUD6-02, -04 and -05; AUD4A-07 → AUD6-03; AUD4B-19 → AUD6-07.
AUD6-01 and AUD6-06 are pre-existing.

## 3. New findings

| ID | Sev | Location | Finding | Reproduction and oracle |
|---|---|---|---|---|
| AUD6-01 | **P2** | `core/project.py:108-115` | **The one-time migration backup is not atomic. A failed copy becomes the permanent "backup", and the original old-format file is then overwritten.** `shutil.copy2(path, backup)` writes straight to `old.v1-backup.sxp`. If the copy fails part-way (for example, the disk fills), the save raises, but the truncated file stays. On the next save, `if not backup.exists()` skips the copy, `os.replace` overwrites the v1 original, and `backup_path` is set. The status bar then says "the 1.0 file was kept as old.v1-backup.sxp", but that file is corrupt. This is the same defect class as AUD5-04, on the sibling copy path that the AUD5-04 correction did not touch. It is pre-existing, not introduced by aec482a. | `p7.out` "migration_backup": v1.0 fixture (237 568 bytes). The first save, with the copy failing after 100 bytes, gives `OSError 28`. The second save: original replaced = True, backup still 100 bytes, `Project.open(backup)` → `ProjectError: database disk image is malformed`. Fix: copy to a hidden `.partial` name and rename it (as in `copy_backup`), validate it by reading it back, and treat an existing but unreadable backup as absent. |
| AUD6-02 | P3 | `gui/pages/analysis_builder.py:405`, `analysis/framework.py:226`, `analysis/glm.py:285-333` | **The exact LP runs synchronously in the GUI thread, and then again in the worker.** The old zero-sum check ran in R, in the worker. `validate()` (which now includes a dense HiGHS LP) is called on the GUI thread before `run_r`, and `run_analysis` calls it again. Measured LP-only times at n = 16 000 (admissible: ≤ 10 predictors, two-way): 3 × 5-level factors + x: 0.9 s; 9 × 4-level factors + x: **16 s**; 9 × 6-level + x: **90 s** (R's own fit: 53 s). At 4 000 × (9 × 10-level + x): **> 25 min**, killed (R: 668 s). Dense matrices: X is n × (1 + Σ levels + Σ pairwise products) doubles, and `A_ub` copies the zero rows twice (1.4 GB observed). Any non-`AnalysisInputError` (for example `MemoryError` or a HiGHS `ValueError`) escapes the slot, which catches only `AnalysisInputError` / `TreatmentError`. Small and typical models take ≤ 1 s, and 1 000 000 rows × 2 factors take 6.9 s. | `lp4.out`, `lp4c.out`, `rtime.out`. Fix: run the check in the worker only (or behind a progress dialog), use sparse matrices (`scipy.sparse` for `A_eq` / `A_ub`), deduplicate identical design rows first (for factor-only designs the LP shrinks to the number of distinct cells), and catch generic exceptions as "check not available". |
| AUD6-03 | P3 | `analysis/glm.py:125-127` | **The new theta-limit check message is split into three check lines, and it can state something false.** `c(sx_checks, "…theta is ", "weakly identified (…)…interpret theta with ", "caution.")` appends three elements (it should be one `paste0`). The result shows "Check: theta estimation reached its iteration limit: theta is " / "Check: weakly identified (the data are close to the Poisson limit)…" / "Check: caution.". The text also says "the data are close to the Poisson limit" whenever any "limit reached" warning occurs. With μ = 0.3, θ = 0.05 and n = 60, θ̂ = 0.070 (SE 0.039, strong overdispersion): the alternation limit came from glm.fit non-convergence, not from the Poisson boundary. | `g6.out` (all 18 limit cases; the last block is the θ̂ = 0.07 case). Fix: one `paste0`. State the Poisson-limit interpretation only when θ̂ is large relative to the mean, or SE(θ) > θ; otherwise say "θ estimation did not converge". |
| AUD6-04 | P3 | `analysis/glm.py:329-333`, message at `:349` | **The refusal says "the predictors separate k zero count(s)", but k is not the number of separated zero counts.** The max-sum LP returns a vertex, and a vertex need not have maximal support. Minimal case: A(a1, a2, a3) + B(b1, b2) main effects; positive counts only at (a1, b1) and (a2, b1); 40 zero rows. All 40 have μ → 0 (α3, β2 → −∞), but the app reports **30**. In the random designs, 47 of 490 infinite cases under-report (for example 13 vs 20, 35 vs 48). The decision (k > 0) is unaffected. | `lp5.out`; the count oracle in `lp1_s*.out` (`count_mismatch`; the app value is always ≤ the exact facial-set count). Fix: drop the number, or compute the facial set (solve again after fixing found rows, or use one LP with a strictly interior objective). |
| AUD6-05 | P3 | `analysis/glm.py:346-352` vs the R-side validation `:80-95` | **Wrong refusal reason for invalid inputs.** The Python LP runs before R's designed validation. So negative counts, non-integer counts and a zero exposure get "Not estimable: the predictors separate 20 zero count(s)… Merge or remove the category" instead of "Invalid outcome: counts must be finite whole numbers ≥ 0" or "Invalid exposure". Negative counts are treated as "positive" rows in the LP. | `lp2.out` section E: y with one −1, or y + 0.5, or exposure 0 on the all-zero level. Fix: in `check`, refuse invalid outcome / exposure values first (or skip the LP when they are present, so that R reports them). |
| AUD6-06 | P3 | `gui/main_window.py:395-398` | **A missing or malformed `loaded_version` falls back to the current version, so recovering an old-format project and saving skips its migration backup.** The "safe default" is the unsafe one for AUD4B-07. It is reachable without tampering: sidecars written before f8ea89d have no `loaded_version`. Recover such a copy of a v1.0 file and save, and no `old.v1-backup.sxp` is written; the v1 original is overwritten. | `rec.out` "[sidecar w/o loaded_version] migration backup: False"; `rec2.out` (`loaded_version` "1" / True / 0 → lv = 2). Fix: when the value is absent or invalid, read the format version of `original` on disk. |
| AUD6-07 | P3 (cosmetic) | `gui/pages/analysis_builder.py:184` | **One-character words are now dropped from the search, so a query made only of them shows every analysis.** "η²" gives 49 of 49 (was 0); "F" and "t" likewise. "F test" gives every test. | `gui.out`. Fix: keep one-character words when they are the whole query, or map "f test" like "t test". |
| AUD6-08 | P3 | `tests/test_alpha3_audit2_3.py` (AUD5 section), `tests/test_w1_08_missing.py`, `tests/test_w1_09_persistence.py` | **Test strength.** 10 of 27 mutants were killed (section 5). Notable survivors: **M06** (two-way treated as full, so the AUD4A-01 three-factor model with a single empty 3-way cell is falsely refused) and **M04** (quasi-Poisson check skipped). **M11 / M13**: the own session's copies were listed again. `test_aud5_05_08` recovers the "other" entry first; both sidecars share a one-second `saved_at`. **M14 / M15** (AUD4B-10 reverted), M18, M19 / M20 (AUD5-07 / AUD4A-07 messages), M22 / M23 (highlighter), M24–M26 (search) and M27 (MDE script) also survived. On f8ea89d all 7 AUD5 tests (plus the amended `aud2_02`) fail, as the ledger claims. But `test_aud5_01_lp_check_never_refuses_finite_estimates` fails only by `ImportError`, and `test_aud5_05_08` fails by the new keyword `TypeError`, not by the crash it targets. `test_aud5_02` checks the source text, not the R behaviour. | `mutants6.out`, `red_f8ea89d.out` (8 failed), `green_aec482a.out` (8 passed). Add: a three-factor `two_way` LP test; a quasi-Poisson refusal test; a dialog test with distinct `saved_at` and the own copy newest; corrupt-page / JSON save tests; message tests for AUD5-07 and AUD4A-07; and highlighter and search cases. |

Observations (no finding):
* `check` runs before `internal` options are merged (`framework.py:226` vs `:283`). A program-built `rhs` (AMD / discovery) would therefore be checked as main effects only. This is latent, because no AMD destination is a GLM (`registry.AMD_DESTINATIONS`).
* NB2 results still list "R warning: iteration limit reached" up to 26 times (pre-existing noise).
* A wrong-shape variable JSON makes `Project.open` raise `TypeError` instead of `ProjectError` (injection only).

## 4. Verified correct (beyond the closure table)

* **Infinite estimates:**
  * The check holds for quasi-Poisson and NB2 as well as Poisson, because the recession condition does not depend on the dispersion or on a fixed θ.
  * Exposure offsets do not affect existence, and they are correctly ignored.
  * Missing values: complete cases over the outcome, predictors and exposure match R's `sx_complete`, apart from rows with a missing exposure, which R refuses anyway.
  * Filters and the holdout split are applied by `analysis_frame` exactly as in R's `dat`.
  * Text, datetime-as-character, ordinal and binary factors are coded as in R (unordered `factor()`).
  * Constant and huge (1e308) predictors do not break the LP.
* **Persistence:** the AUD5-04 atomic copy holds under `OSError`, `KeyboardInterrupt` and rename failure. The read-back cost is negligible at 16 000 × 170.
* **Design:** the two-proportion scan is exhaustive and vectorised, and equals a scalar oracle on 4 020 specs. All 9 other designs are monotone in n on 450 adversarial specs.
* **Tests:** the 8 AUD5-section tests (7 AUD5 plus `aud2_02`) pass on aec482a and fail on f8ea89d.

## 5. Test strength (`mutants6.out`; each run with `-x` on the affected suites)

| Mutant | Change | Result |
|---|---|---|
| M01 | LP without interactions | KILLED (`aud4a_01`) |
| M02 | numeric predictors as dummies | KILLED (PF009 keys) |
| M03 | NB2 not checked | KILLED (`aud5_01`) |
| M04 | quasi-Poisson not checked | **SURVIVED** |
| M05 | LP without the equality constraint | KILLED |
| M06 | `two_way` treated as full | **SURVIVED** (false refusals; see `lp8.out`) |
| M07 | LP never refuses | KILLED (`aud2_02`) |
| M08 | exposure not in complete cases | SURVIVED (near-equivalent: R refuses those rows) |
| M09 | `.partial` name dropped | SURVIVED (equivalent under `OSError`, because the failed copy is still unlinked) |
| M10 | failed `.partial` not removed | KILLED (`aud5_04`) |
| M11 | own copies offered in the dialog | **SURVIVED** |
| M12 | `loaded_version` unvalidated | KILLED (`aud5_05_08`) |
| M13 | own copies in the start-up notice | **SURVIVED** |
| M14 | parquet metadata only | **SURVIVED** |
| M15 | JSON rows not parsed | **SURVIVED** |
| M16 | Spearman `< 1290` | KILLED (`aud5_06`) |
| M17 | two_prop by bisection | KILLED (`aud5_03`) |
| M18 | two_prop scan from start + 1 | SURVIVED |
| M19 | ill-conditioning hint never shown | **SURVIVED** |
| M20 | theta-limit message never shown | **SURVIVED** |
| M21 | 9-column NB2 row | KILLED (`aud5_02`) |
| M22 | highlighter without backticks | **SURVIVED** |
| M23 | highlighter without line carry | **SURVIVED** |
| M24 | search keeps one-letter words | **SURVIVED** |
| M25 | no "t test" mapping | **SURVIVED** |
| M26 | no Spearman synonym | **SURVIVED** |
| M27 | MDE script stops on failure | SURVIVED |

**10 killed, 17 survived** (2 of the survivors are equivalent or near-equivalent: M08, M09).

## 6. Verdicts

| Area | Verdict | Reason |
|---|---|---|
| GLMs (W1.05) | **GO-with-fixes (P3 only)** | AUD5-01 is closed exactly: 0 of 960 misclassified against three independent oracles, and the column space was verified. AUD5-02 and AUD5-07 are closed. Fix the P3s AUD6-02 (GUI-thread LP runtime), AUD6-03 (split / false theta message), AUD6-04 (count) and AUD6-05 (refusal precedence). |
| Persistence (W1.09) | **GO-with-fixes** | AUD5-04 and AUD4B-10 are closed under fault injection, at negligible cost. Fix **AUD6-01** (P2: non-atomic migration backup that silently becomes corrupt while the original is replaced) and AUD6-06. AUD5-08 is partial (another live window's copy). |
| Research Design (W1.07) | **GO** | AUD5-03 is closed: 0 / 4 020 two-proportion mismatches, the other designs are monotone, and the script handles an unavailable MDE. |
| Labels / B-09 (Spearman, highlighter, search) | **GO** | All closed. AUD6-07 is cosmetic. |
| Tests | **GO-with-fixes** | The red / green claim was verified. 17 of 27 mutants survive (AUD6-08), including a false-refusal mutant of the new LP (M06). |

**Overall: GO-with-fixes.** All 8 AUD5 findings are closed except the second half of AUD5-08. The two AUD5 P2s
(AUD5-01 and AUD5-04) are closed and verified with independent oracles. One new P2 (AUD6-01) is pre-existing, on the
migration-backup path next to the AUD5-04 fix. It should be fixed with the same atomic-copy pattern before the next
candidate. The remaining items are P3: AUD6-02 to -08.
