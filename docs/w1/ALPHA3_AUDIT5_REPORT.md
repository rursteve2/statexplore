# StatExplore Alpha.3: independent internal audit 5 (corrective re-audit of AUD4A / AUD4B)

Auditor: independent internal auditor. I did not write the code under review. Date: 2026-12-01.
Target: `f8ea89d` (`dev/alpha3`), pinned read-only at `E:\sx_a3_aud5`. Prior reports: `docs/w1/ALPHA3_AUDIT4A_REPORT.md`
(AUD4A-01..10 and the residuals of AUD2-09, AUD2-12, AUD3-01, AUD3-03) and `docs/w1/ALPHA3_AUDIT4B_REPORT.md`
(AUD4B-01..19). Dispositions: `docs/w1/ALPHA3_LEDGER.md` section 4l.
Nothing in the repository or any worktree was modified. Probes, outputs and the mutant runner are in
`E:\sx_a3_work\audit5\`. Scratch is in `E:\sx_tmp\aud5\`. Every persistence probe used `STATEXPLORE_RECOVERY_DIR` under
`E:\sx_tmp\aud5`, so the user's recovery folder was never touched. The full suite was not run (RAM limit, as instructed).

## 1. Method

* **Read:** every source and test hunk of `f8ea89d`, and ledger section 4l.
* **Targeted tests on f8ea89d** (`targeted_tests.txt`): `test_alpha3_audit2_3`, `test_w1_05_glm`, `test_w1_07_design`,
  `test_w1_08_missing`, `test_w1_09_persistence`, `test_w1_02_anova` and `test_backward_compat`. Result: **148 passed**.
* **Mutation testing of the corrections:** 27 textual mutants (`mutants5.py`). Output in `mutants_part1.out` and
  `mutants_part2.out`; summary in section 5. 17 were killed and 10 survived (1 of them equivalent).
* **Oracles independent of the application:**
  * statsmodels GLM fits, including centred re-parameterisations for the ill-conditioned designs.
  * the AUD4A cancellation-free NB2 log-likelihood-gain oracle (Stirling / `log1p`, profiled over theta).
  * SciPy `mannwhitneyu`, `ks_2samp` and `kruskal`.
  * R called directly: `cor.test` internals (`C_pRho`), plus a full enumeration of 9! and 10! permutations.
  * an exhaustive integer power scan (vectorised).
  * a per-arm cluster oracle, and the generated R scripts run in a fresh `Rscript --vanilla`.
  * SHA-256 hashes and directory listings for the file-system work.
  * real Windows fault injection: open handles, failed / interrupted `os.replace`, `SQLITE_FULL`, failed and partial
    backup copies, UNC shares `\\localhost\E$` and `\\127.0.0.1\E$`.
  * `MainWindow` driven offscreen (`test_aud5_recovery.py`, `test_aud5_gui.py`).

| Probe | Output | Content |
|---|---|---|
| `p5.py`, `p6.py` | `p5.out`, `p6.out` | persistence fault injection, special / UNC paths, stale temps, validation |
| `test_aud5_recovery.py` | `rec.out` | GUI recovery: old format, two sessions, lifecycle, damaged copies |
| `g1.py`, `g2.py` (old vs new) | `g1.out`, `g2_old.out`, `g2_new.out` | zero cells / MLE existence |
| `nb5.py` | `nb5.out` | NB2 boundary grid, 102 datasets, means 1 to 1e6, theta 5 to 1e7 and ∞, underdispersed |
| `g3.py`, `g4.py`, `nb_inject.R` | `g3.out` | aliasing, prediction SE, term tests, NB2 term-test boundary branch |
| `sp_chk.R`, `sp_app.py`, `tp.py` | `sp_chk.out`, `sp_app.out` | Spearman method boundaries |
| `d1.py`, `d1b.py`, `d2.py`, `d3.py`, `d4.py` | `d*.out` | monotonicity / minimality, clusters, R scripts, MDE failure |
| `r1.py`, `r2.py`, `jk.R`, `bt.py`, `m1.py` | `r*.out`, `jk.out`, `bt.out` | rank, jackknife, bootstrap bound, B-04, control characters |
| `test_aud5_gui.py` | `gui.out`, `gui_search.out` | Research Design page, search, highlighter, Save as .R |

## 2. Closure table

| Finding | Verdict | Evidence (and whether the correction introduced a defect) |
|---|---|---|
| AUD4A-01 (P2) zero cells crossed over all factors | **CLOSED for the false refusal; the correction introduced a regression (AUD5-01)** | A(3) × B(2) with an empty a3:b2 cell now runs in main-effects models for all three count families; max\|B\| is 1.24, equal to the statsmodels oracle (1.236). With the A × B term the model is refused. Three factors with a zero only in the 3-way cell: the two-way model runs and the full model is refused. Offsets: correct. An unused level after complete cases is dropped. Factor × numeric: correct (`g1.out`). **However**, only the sums of the model's factor terms are checked. A 2×2×2 table with zeros in two opposite cells has positive margins for every two-way term, but its no-three-way MLE does not exist. That case is now reported as **status OK** with B = ±27.9 and SE 4e4. On ebf977c it was refused (`g2_old.out` vs `g2_new.out`). |
| AUD4A-02 (P2) NB2 theta threshold | **CLOSED** | 102 datasets (`nb5.out`): mean 1, 20, 1e3, 1e4, 1e6; theta 5, 50, 1e3, 1e5, 1e7, ∞; 12 extra Poisson datasets per mean; 12 underdispersed. Against the profile oracle there were **0 false refusals and 0 false acceptances**. Every accepted fit has an oracle gain > 1e-6 (smallest 1.7e-5), and its log-likelihood gain agrees with the accurate gain to ≤ 3e-6. Significant overdispersion at mean 1e6, theta 1e7 (oracle p_b = 7e-4) is accepted. At mean 1e6 the boundary cases are refused through MASS's own failure ("NB2 fit failed (theta did not converge): missing value…"), which is a refusal with a raw condition text. That was already so before. |
| AUD4A-03 / AUD2-12 (P3) BCa jackknife O(n²) | **CLOSED** | n = 200 000, B = 1 000 (the case that timed out at 300 s before) now takes **16.2 s**; 20 000 × 10 000 takes 15.4 s (`bt.out`). The O(n) and old jackknife agree to ≤ 4.4e-16 on realistic data (`jk.out`). Observation: with a huge offset and a tiny spread (1e12 + Exp(1)), `sum(v) − v` loses digits and the acceleration changes from 0.0056 to 0.0076. Centring before the sum would avoid this; it does not matter in practice. |
| AUD4A-04 (P3) text-coded ordinal | **CLOSED** | Typed `AnalysisInputError` with a clear text (`r1.out`). Mutant M27 is killed. |
| AUD4A-05 (P3) Gamma claim | **CLOSED** | The test comment and the ledger now describe 2e-6 as this dataset's bound, not a general accuracy claim. |
| AUD4A-06 (P2) labelled ordinal grouping variable | **CLOSED** | SPSS labelled ordinal g (low / mid / high). Mann–Whitney gives U = 50, p = 0.218921, equal to SciPy exact. KS gives D = 1/3, p = 0.536098, equal to SciPy. Kruskal–Wallis gives H = 6.44294 (y) and 6.21915 (ordinal o), both equal to SciPy. Dunn and pairwise Wilcoxon show the labels. The positions table lists only the analysed variable (`r1.out`, `r2.out`). |
| AUD4A-07 (P3) raw MASS warnings near the boundary | **PARTIAL** | A typed "theta is weakly identified" check appears only when SE(θ) > θ. Accepted near-boundary fits with SE < θ still carry only raw "R warning: alternation / iteration limit reached". Examples: mean 1e3, θ̂ = 1.65e4, SE 1.26e4; mean 1e6, θ̂ = 9.0e6, SE 4.0e6 (`nb5.out`, 25 of 47 accepted near-boundary fits). Estimates remain accurate. |
| AUD4A-08 (P3) failed reduced refit | **CLOSED for refit errors; the correction introduced a latent defect (AUD5-02)** | Gamma n = 50, shape 0.3 (the AUD4A data): the analysis is kept. Term x shows "not computable: the reduced model did not  fit ( NA/NaN/Inf in 'x' )"; z and g are ok (`g3.out`). The cosmetic double spaces come from `paste`'s default separator. The **NB2 branch** for a reduced theta at its boundary builds a 9-column data frame, and the `rbind` then fails (AUD5-02). |
| AUD4A-09 (P3) explicit rank check | **CLOSED (residual AUD5-07)** | Exact aliasing (x, 3x − 2; x3 = 0.1·x + 0.7·x2 at scale 1e6; x4 = x + x2; a factor and its own dummy; one-decimal sums) is refused with the designed message for all four families, 20 of 20 (`g3.out`). Uncentred covariates are fitted: slope within 1.1e-6 SE of the centred oracle. The QR prediction SE agrees with the centred oracle to ≤ 4e-7 and with x′Vx in the well-conditioned case to 1.8e-16. Two of the extreme cases are now labelled "did not converge" (AUD5-07). Observation: near-exact collinearity (x and x + 1e-9 noise) is no longer refused. It is fitted with B = ∓2.05e7 and SE 5.2e7 and no collinearity message. The inference is honest; the absence of a message is a usability gap. |
| AUD4A-10 (P3) impossible gain printed | **CLOSED** | The message prints "does not exceed the Poisson one by more than 1e-6". |
| AUD2-09 residual (P3) registry | **CLOSED** | Gamma `sample_policy` says "Gamma takes no exposure". The C44 limitation states the gain / SE rule. (The C43 limitation "an all-zero count level / cell is refused" is now incomplete: see AUD5-01.) |
| AUD3-01 (regression via AUD4A-04) | **CLOSED** | As AUD4A-04. |
| AUD3-03 residual (P3) | **CLOSED** | U+FFFE, U+FFFF, U+D800, U+DFFF and U+0085 are refused by validation (`m1.py`). |
| AUD4B-01 (P2) clusters per arm | **CLOSED** | two_t m = 10 gives **20** (10 + 10). ANOVA k = 4, attrition 0.15, m = 6 gives **40** in the app, the GUI ("Clusters 40, Participants 240") and the R script. two_prop ratio 3 gives 91 (23 + 68). two_t ratio 0.1 gives 148. two_t ratio 2.5, one-sided negative, gives 91. paired gives 42. The per-arm oracle matches in every case, and every generated script prints the same number (`d3.out`). The GUI shows only the total, not the per-arm split. |
| AUD4B-02 (P3) floor / "previous" row | **CLOSED** | d = 3 shows "Previous feasible n: none (this is the smallest valid n for the design)" and the summary says "(the smallest valid n)". ANOVA shows "previous feasible n = 176" (`gui.out`). |
| AUD4B-03 (P3) GUI freeze | **CLOSED for runtime; the correction introduced AUD5-03** | An unreachable d = 0.005 is refused in 0.00 s (`gui.out`). Across 12 178 random specifications of the nine other designs, no n below the reported minimum reaches the target (`d2.out`). But two-proportion power is **not** monotone in n, so bisection can return a non-minimal n, and the "preceding n" check does not catch it (AUD5-03). |
| AUD4B-04 (P3) MDE failure / planned n | **CLOSED (script residual in AUD5-03)** | Correlation, planned n = 5: the minimal n (333) is kept and the MDE row says "not available". ANOVA planned n = 41 / 42 / 3 / 4 with k = 4 is refused with "multiple of k" (`d4.out`). The generated R script for the unavailable-MDE case halts with `uniroot` "f() values at end points not of opposite sign". |
| AUD4B-05 (P3) MDE sign in the script | **CLOSED** | one_t d = −0.4 one-sided: app −0.4649455, script −0.4649455. two_t ratio 2.5: −0.3810566 in both (`d3.out`). Two-sided: positive in both. |
| AUD4B-06 (P2) `#`, `%`, UNC | **CLOSED** | Save twice (with backups), then open, succeeded for 20 folder names (`p5.out`, `p6.out`): `C# study`, `100% data`, `a%20b`, `%23`, `%2F..%2F`, `x%00y`, `hash#2 #3`, `pct%%`, `semi;co=1&z`, `[b] {c}`, `dollar$E`, `a+b`, `q'uote`, `tab~1`, Unicode, emoji. UNC also works: `\\localhost\E$\…\unc`, `\\127.0.0.1\E$\…\unc 2#x`, `\\localhost\E$\…\Ünï 統`, plus a recovery folder on UNC. No stray files appeared in the parent folders. |
| AUD4B-07 (P2) migration backup after recovery | **CLOSED (residual in AUD5-05)** | GUI path (`rec.out`): v1.0 fixture → autosave → new `MainWindow` → Recover → Save gives `old.v1-backup.sxp`, byte-identical to the original. A sidecar with a non-integer `loaded_version` crashes the dialog (AUD5-05). |
| AUD4B-08 (P2) other session clobbers recovery copy | **CLOSED** | Two windows on one file both autosave and keep 2 entries. Saving or discarding in window 2 keeps window 1's crashed work (`rec.out`). |
| AUD4B-09 (P2) failed saves prune history | **CLOSED; the correction introduced AUD5-04** | Open handle × 3, injected `OSError` in replace and `KeyboardInterrupt` in replace: the backup names, the file hash and the temp files were all unchanged. The next good save adds the previous file as the newest backup (`p5.out`). The new "best effort" copy, however, keeps partial copies and prunes good ones (AUD5-04). |
| AUD4B-10 (P3) validation scope | **PARTIAL** | Caught: truncated parquet, a missing data row and dropped artifacts. **Accepted, and the project then cannot be opened:** corrupt parquet data pages with an intact footer (`OSError: Couldn't deserialize thrift`, `p6.out`), a broken result JSON and a broken variable JSON (`JSONDecodeError`, `p5.out`). Only the parquet metadata row count is read, and the JSON rows are not parsed. No natural trigger was found, so this stays P3, as in AUD4B. |
| AUD4B-11 (P3) damaged recovery entries | **PARTIAL (AUD5-05)** | Skipped or reported, never fatal: `null`, a list, a numeric `saved_at`, non-UTF-8 sidecars, a garbage / empty `.sxp`, a broken parquet, a broken result JSON. **Fatal:** `loaded_version` = "abc" / [1] (`ValueError` / `TypeError`) and `original` = 123 (`TypeError`) are unhandled in `recover_dialog` (`rec.out`). |
| AUD4B-12 (P3) smaller gaps | **CLOSED (a, b, c); (d) unchanged as declared** | (a) The recovery copy survives a second crash before the next autosave and is dropped after it (`rec.out`). (b) `tmp*.sxp.tmp` files older than 24 h are removed after the next save. Fresh temps, `mytmp.sxp.tmp`, `*.tmp.keep`, `data.tmp`, `tmpq.sxp` and sub-folders are left alone. Matching is case-insensitive. A directory named `tmp*.sxp.tmp` ends the loop early (harmless). A read-only stale temp stays. 20 000-file folder: 0.02 s. (c) A file occupying `p.backups` no longer blocks saving, but the save is silent about the missing backup (part of AUD5-04). (d) 4 threads × 5 saves: 2 `PermissionError`, final file and all backups valid (`p6.out`). |
| AUD4B-13 (P2) Spearman method labels | **PARTIAL (AUD5-06)** | n = 9 is "exact" and equals the 9! enumeration (p = 0.0967978395). n = 10 is "Edgeworth"; R 0.0275141 ≠ enumeration 0.0267521. n = 1289 is Edgeworth. **n = 1290 is labelled "asymptotic t", but R uses `C_pRho` (Edgeworth) for n ≤ 1290**: the app p is 0.2049784; the t approximation would give 0.2050077 (`sp_chk.out`, `sp_app.out`). |
| AUD4B-14 (P3) Lecoutre HF note | **CLOSED** | Note text reviewed. |
| AUD4B-15 (P3) compat allow-list | **CLOSED** | `len(new.tables) == len(old.tables)` added. |
| AUD4B-16 (P2) pairwise "Sample:" line | **CLOSED** | `cor_matrix` (per-pair n 44 / 43 / 37) has `applies = False` and no line. `cor_pair` and `cor_partial` keep their line. EDA describe / frequencies (available-case) do not go through `run_analysis` and carry no flow. No other analysis with a per-pair or per-variable sample uses the flow (`missing_data` strings reviewed, `m1.py`). |
| AUD4B-17 (P3) highlighter | **PARTIAL** | `"C# #1"`, `"a\"b"` and `'it\'s'` are now correct. Still wrong: a backticked name containing `#`, which the educational code itself generates for non-syntactic variable names (`` `score #1` <- 3 `` greys from `#1`); and multi-line strings (the second line's `#` is greyed). See `gui.out`. |
| AUD4B-18 (P3) Save as .R / view label | **CLOSED** | A missing folder gives "Not saved: [Errno 2]…". A read-only file gives "Not saved: [Errno 13]…", with the content unchanged. The Research Design dialog has the single view "Research design script (base R)". |
| AUD4B-19 (P3) search | **PARTIAL** | Fixed: "sign" no longer matches "design" (6 hits, all sign / signed-rank / sensitivity); "power" now gives the Research Design tooltip / status hint. Unchanged: "t test" 22/49 (a one-letter word still prefix-matches every word starting with t); "spearman" finds only `cor_pair`, not `cor_matrix` / `cor_partial`, which offer Spearman (`gui_search.out`). |

**Counts (33 prior items):**

| Verdict | Count | Items |
|---|---|---|
| CLOSED | 26 | AUD4A-01 to -06, -08, -09, -10; AUD2-09 / 2-12 / 3-01 / 3-03 residuals; AUD4B-01 to -09, -12, -14, -15, -16, -18 |
| PARTIAL | 7 | AUD4A-07; AUD4B-10, -11, -13, -17, -19; and AUD4A-08 for the NB2 branch, counted as AUD5-02 |
| NOT CLOSED | 0 | |

Five of the closed fixes introduced new defects: AUD4A-01 → AUD5-01, AUD4A-08 → AUD5-02, AUD4B-03 → AUD5-03,
AUD4B-09 / -12c → AUD5-04 and AUD4B-07 → AUD5-05.

## 3. New findings

| ID | Sev | Location | Finding | Reproduction and oracle |
|---|---|---|---|---|
| AUD5-01 | **P2** | `analysis/glm.py:104-112` (term-label zero-sum check); limitation text `core/registry.py` C43 | **False acceptance of a non-existent (infinite) MLE.** This is a regression from the AUD4A-01 fix. The check only tests whether some level or cell of a factor term in the model has a zero sum. That is necessary but not sufficient for MLE existence. With two-way terms among three factors, zeros in cells (a1,b1,c1) and (a2,b2,c2) leave every two-way margin positive, but the MLE does not exist. The app now reports **status OK, no message**, B = −26.2 … 27.9, SE 4.0e4, p ≈ 0.9994 (Poisson and quasi-Poisson; NB2 happens to be refused by its boundary rule). On ebf977c the same data were refused. The same gap, pre-existing, affects a numeric 0/1 indicator with all-zero counts in group 1 (status OK, B = 28.3, SE 5.3e4). | `g1.out` C, `g2_old.out` / `g2_new.out`: 2×2×2, 30 rows per cell, y ~ Poisson(5) except the two zero cells, `interactions = two_way`. Oracle: statsmodels' maximum \|B\| keeps growing (26.0 at 25 iterations, 39.5 at 100), so the MLE does not exist. Fix: a post-fit existence check, e.g. any fitted mean < 1e-8 · mean(y) on a positive-weight row, or \|B\| / SE extremes, or an LP-based check. Alternatively, apply the zero-cell test to the full crossing of the factors **that appear together in any term** and to numeric 0/1 columns. |
| AUD5-02 | P3 | `analysis/glm.py:211-213` | **The NB2 term-test branch for a reduced theta at its boundary is broken.** `data.frame(..., status = "not computable: ", "the reduced NB2 model's theta is at its boundary")` passes the second string as an unnamed **9th column**. `do.call(rbind, …)` then fails with "numbers of columns of arguments do not match", so the whole NB2 analysis is lost with an opaque R error. That is exactly the AUD4A-08 failure mode the correction meant to remove. No test covers the branch. | `nb_inject.R`: the app's own NB2 script (`g4.py`) run with `MASS::glm.nb` wrapped so that the reduced fit for z has a non-finite `SE.theta` gives "SCRIPT ERROR: numbers of columns of arguments do not match". The minimal `rbind` repro gives the same error, with column 9 `X.the.reduced.NB2.model.s.theta.is.at.its.boundary.`. A natural trigger is rare (reduced models usually have a smaller theta). Fix: `paste0(...)` or one string. |
| AUD5-03 | P3 | `design/power.py:247-263` (bisection), `:251` comment "power is non-decreasing in n for every declared model", `:20` module docstring ("exhaustive integer search"); `r_code` `:395` | **Two-proportion power is not monotone in n, so "minimal n" can be non-minimal.** With n2 = ceil(ratio·n) and the n-weighted pooled null SD, power falls at some steps. 808 of 3 840 grid specifications are non-monotone (`d1.out`). In 2 of them the bisection returns a larger n than the first n reaching the target, and the preceding-n check passes, because it only checks the n just below. Example: p1 = 0.01, p2 = 0.10, ratio 0.17, two-sided α = 0.2, target 0.5. Exhaustive scan: n = 10 has power 0.507590 (n = 9: 0.492968). The app reports **n = 13**, and its "previous feasible n = 12" has 0.494164. The generated R script, which still scans from the start, prints **10**, so the app and its "reproducing" script disagree (`d3.out` "two_prop sawtooth"). 5 767 random realistic specifications (α ≤ 0.1, target ≥ 0.8) were unaffected (`d1b.out`); the other nine designs had 0 violations in 12 178 specifications (`d2.out`). Also: when the app says "MDE not available", the generated script stops with a `uniroot` error (`d4.out`). | Fix: scan two_prop linearly (it is cheap), or bisect and then scan down from the result; correct both docstrings; make the script print "MDE not available" when the bracket fails. |
| AUD5-04 | **P2** | `core/persistence.py:92-106` (`copy_backup` swallows `OSError`), `core/project.py:133-141` | **The "best effort" backup copy can silently replace good backups with a corrupt partial copy.** `shutil.copy2` leaves a partially written destination when it fails (for example, the disk fills during the copy). `copy_backup` returns None but leaves that file in `p.backups`. The save proceeds, and `prune_backups` then counts the partial file as the newest backup and deletes the oldest good one. With the disk nearly full, the temp file fits but the copy does not; every save then adds a corrupt "backup" and removes a good one, and after `keep` saves no restorable history is left. The user is never told that the backup failed (also the case for an unusable backup folder, AUD4B-12c). | `p5.out` "backup copy fails": a copy failure is injected after 100 bytes (as `copyfile` would leave it). Result: 1 backup of 100 bytes against a 61 440-byte file, and `Project.open` on it fails with `ProjectError`. A clean copy failure gives 0 backups and no notice. Fix: copy to a `*.partial` name and rename on success, delete it on failure, skip pruning when no copy was made, and report "saved, but no backup could be written" in the status bar. |
| AUD5-05 | P3 | `gui/main_window.py:392-394` | **A malformed recovery sidecar crashes the recovery dialog.** `int(e.get("loaded_version") or …)` (the new AUD4B-07 field) raises `ValueError` / `TypeError` for "abc" / [1], and `Path(e["original"])` raises `TypeError` for 123. These are outside the `try`, so the exception escapes `recover_dialog`. 99 is accepted as `loaded_version` (harmless). This contradicts the ledger's "damaged sidecars … never fatal" (AUD4B-11). | `rec.out` `test_bad_loaded_version_value`, `test_damaged_recovery[bad_original]`. Fix: validate the sidecar fields in `recoverable()` (skip, or treat as unknown). |
| AUD5-06 | P3 | `analysis/builders.py:248`; `tests/test_w1_02_anova.py:238`; ledger 4l row AUD4B-13 | **Spearman n = 1290 is labelled "asymptotic t (n ≥ 1290)", but R uses the AS 89 Edgeworth series there.** `cor.test`'s `pspearman` calls `C_pRho` when `n <= 1290`; t is used only from 1291. The test (n = 7, 25, 1400) and the ledger encode the same off-by-one. Mutant M20 (the R-correct `<= 1290`) is not killed. | `sp_chk.out`: n = 1290: `cor.test` 0.223793398726 = `C_pRho` (the t approximation is 0.223826103269); n = 1291: equal to t. `sp_app.out` / `tp.py`: app p 0.2049784294 ≠ t 0.2050077370, labelled t. Fix: `nrow(sx_d) <= 1290`, and test n = 9, 10, 1290, 1291. |
| AUD5-07 | P3 | `analysis/glm.py` status path (CONTROL epsilon 1e-11) | **Extreme uncentred covariates are fitted correctly but reported as "did not converge".** With the false aliasing refusal removed, x = 1e9 + N(0, 1) and x = 1e6 + N(0, 1e-3) give status WARNING: "glm.fit: algorithm did not converge", "Check: The model did not converge." Yet the slope is within 1.1e-6 SE of the centred oracle and the prediction SE within 4e-7. This is the 1e-11 relative-deviance floor (AUD2-01) reached in an ill-conditioned design. | `g3.out` (c = 1e9, sd = 1 and c = 1e6, sd = 1e-3; Poisson and quasi-Poisson), `m1.py`. Suggest a "centre or rescale x" hint when the design is ill-conditioned and the run is non-converged, or a convergence test on the score. |
| AUD5-08 | P3 | `core/persistence.py:178-192`, `gui/main_window.py:361-398` | **File > Recover (and the start-up notice) list the running session's own recovery copy, and copies of other live sessions, as "unsaved work from an earlier session".** Picking one's own copy and answering Discard deletes it before it is opened, giving "The recovery copy cannot be opened: Project file not found". The in-memory work stays, so nothing is lost. "No: delete this recovery copy" on another live session's copy removes that session's only recovery copy until its next autosave. The sidecars now carry `session`, so they can be filtered. | `rec.out` `test_recover_own_live_copy`; `test_two_sessions`. |

## 4. Verified correct (beyond the closure table)

* **Persistence:**
  * All the AUD4B fault classes are fail-safe; the file is byte-identical after every failed save.
  * `ro_uri` handles `\\?\`-free local, Unicode and UNC paths. For a UNC path it builds `file:////host/share/…`, which SQLite accepts on Windows.
  * Validation accepts legitimate projects: empty results, 200 000 × 20 data (1.0 s), zero rows, one column, 500 artifacts, the v1.0 fixture and all test fixtures.
  * `clean_stale_temps` deletes only `tmp*.sxp.tmp` files older than 24 h in the save folder. It does not recurse and does not touch fresh temp files.
  * The recovered entry is dropped only after a successful autosave or save.
  * Old-format recovery keeps the migration backup.
* **GLMs:**
  * The NB2 boundary rule was checked across the full grid against the oracle.
  * Exact aliasing is refused with the designed message for all four families.
  * The QR-based prediction SE equals x′Vx (well conditioned) and the centred oracle (ill conditioned).
  * Gamma term tests survive a failing refit.
* **Design:** clusters and recruitment are per arm in the app, the GUI and the R script. The planned n must be a multiple of k for ANOVA. A failed MDE keeps the result. One-sided negative MDE signs are correct.
* **Tests:** the 148 targeted tests pass.

## 5. Test strength (mutation, `mutants_part1.out`, `mutants_part2.out`)

**17 of 27 mutants were killed and 10 survived.** One of the survivors is equivalent. The suites ran with `-x`.

Killed:

| Mutant | Change | Test that caught it |
|---|---|---|
| M01 | prune before replace | `aud4b_09` |
| M02 | failed copy not removed | `aud4b_09` |
| M03 | unencoded URI | `aud4b_06[a#b]` |
| M04 | key without session | GUI recovery test |
| M05 | sidecar `loaded_version` ignored | `aud4b_07` |
| M06 | no data-row check | `aud4b_10` |
| M08 | discard on recover | GUI recovery |
| M10 | zero-cell check on main effects only | `aud4a_01` |
| M13 | prediction SE without scale | PF009 prediction |
| M15 | pooled clusters | `aud4b_01` |
| M16 | bisection off by one | PF007 keys |
| M17 | planned-n multiple unchecked | `aud4b_02_04` |
| M18 | MDE sign dropped | `aud4b_05` |
| M21 | group ranked again | `aud4a_06` |
| M23 | `applies` dropped | `aud4b_16` |
| M24 | highlighter without escapes | highlighter test |
| M27 | `ValueError` not caught | `aud4a_04` |

Survived:

| Mutant | Change | Note |
|---|---|---|
| M07 | no stale-temp cleaning | AUD4B-12b has no test |
| M09 | stale age 0 h | Would delete another live session's temp files mid-save; no test |
| M11 | NB2 gain threshold 1e-6 → 1e-2 | No test near the threshold |
| M12 | SE(theta) rule removed | |
| M14 | weak-theta message never shown | AUD4A-07 has no test |
| M19 | Spearman exact for n ≤ 10 | Boundaries untested (AUD5-06) |
| M20 | Spearman `<= 1290` | The R-correct version, not killed (AUD5-06) |
| M22 | jackknife divided by n | **Equivalent:** the acceleration is scale-invariant, so not a gap |
| M25 | substring search restored | The test's `glm_poisson` assertion does not exercise "design" |
| M26 | `recover_dialog` catching only `ProjectError` | No test for a broken-parquet recovery copy |

No test exercises the NB2 reduced-boundary branch (AUD5-02) or MLE existence beyond zero sums (AUD5-01).

## 6. Verdicts

| Area | Verdict | Reason |
|---|---|---|
| Persistence (W1.09) | **GO-with-fixes** | The four NO-GO P2s (AUD4B-06 to -09) are closed and verified with real fault injection, UNC and two-session GUI runs. Fix **AUD5-04** (P2: partial backup copies prune good history, silently). AUD5-05, AUD5-08 and the AUD4B-10 / -11 residuals are P3. |
| GLMs (W1.05) | **GO-with-fixes** | AUD4A-02 is fully closed (0 / 102 misclassifications); aliasing, prediction SE and term tests are correct. Fix **AUD5-01** (P2 regression: infinite MLE reported OK) and AUD5-02 (broken NB2 boundary branch). AUD5-07 and the AUD4A-07 residual are P3. |
| Research Design (W1.07) | **GO-with-fixes** | Clusters per arm and the script are closed. AUD5-03 (P3: non-monotone two-proportion power breaks the bisection minimality claim in rare small-n cases; the script disagrees). |
| Rank (W1.03) | **GO** | AUD4A-04 and -06 are closed against SciPy; the jackknife is O(n) and equal on realistic data. AUD5-06 (P3 Spearman label at n = 1290) belongs to W1.02 labels. |
| B-04 / B-06 / B-09 | **GO-with-fixes (P3 only)** | The B-04 pairwise flow is closed, and the B-06 save errors and single view are closed. P3 residuals: the highlighter (backticks, multi-line strings) and search ("t test", "spearman"). |
| Tests | **GO-with-fixes** | 148 targeted tests pass; 17 of 27 mutants are killed. Gaps: the Spearman boundaries, stale-temp cleaning, the NB2 boundary rules and branch, the weak-theta message, the search test and MLE existence. |

**Overall: GO-with-fixes.** W1.09 moves from NO-GO to GO-with-fixes. Before the next candidate, fix the two P2s, AUD5-01
(a regression introduced by the AUD4A-01 correction) and AUD5-04 (introduced by the AUD4B-09 / -12c correction). AUD5-02
should be fixed with them: it is a one-line defect on a path the ledger claims as corrected. The remaining items are P3
and can be scheduled.
