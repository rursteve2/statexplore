# ALPHA3-AUD4B — Independent internal audit of `ebf977c` (dev/alpha3)

Auditor: independent internal auditor (did not write the code). Date: 2026-12-01.
Target: commit `ebf977c`, pinned read-only checkout `E:\sx_a3_aud4` (git status clean before and after; only git-ignored
`__pycache__` bytecode may have been written by imports). Nothing in the checkout or the repository was edited.
Probes, oracles and logs: `E:\sx_a3_work\audit4b\`; scratch: `E:\sx_tmp\aud4b\` (all persistence probes used
`STATEXPLORE_RECOVERY_DIR` under `E:\sx_tmp\aud4b`; the user's recovery folder was never touched).

## 1. Scope and method

| Area | Ledger | Code audited |
|---|---|---|
| W1.07 Research Design (B-02) | 4c | `design/power.py`, `gui/pages/research_design.py` |
| W1.09 persistence (B-08) | 4d | `core/persistence.py`, `core/project.py` `save/open`, `gui/main_window.py` autosave/recovery/save, `gui/pages/simple.py` settings |
| W1.02 enhancements (C04, C05, C06, C09, C10, C12, C15–C17) | 4f, 4h (C04) | `analysis/builders.py`, `tests/test_backward_compat.py`, ATA contract |
| W1.08 B-04 / B-06, W1.09 B-09 | 4g, 4i | `core/missing.py`, `analysis/framework.py`, `gui/result_view.py`, `gui/pages/eda.py`, `gui/pages/analysis_builder.py` |

Oracles were independent of the application:

- **Design**: an R oracle written from the declared models (`d2_oracle.R`): noncentral t via `pt` (|ncp| ≤ 37) or its own
  quadrature of E[Φ(x√(V/df) − ncp)], `pf`/`pchisq` with ncp, the normal-approximation proportion formulas, an own
  exhaustive integer search (including from the *truly* smallest valid n), own recruitment/cluster arithmetic and an own
  `uniroot` MDE — run on 259 random specifications (all 10 designs, one/two-sided, signed effects, allocation 0.1–10,
  α down to 1e-4, target up to 0.999, attrition, clusters). A separate log-scale R quadrature oracle checked `_nct_tail` on
  a 672-point grid (df 1…99 999, ncp −600…1000, x −50…50, both tails, incl. all 22 points where SciPy returns NaN).
  The generated base-R scripts of 12 designs were run with `Rscript --vanilla` in a fresh directory. A 4-minute fuzz
  (2 284 random GUI-domain inputs) looked for non-`DesignError` exceptions, NaN or out-of-range power.
- **Persistence**: real fault injection on Windows (open handle on the target, SQLite `max_page_count` = SQLITE_FULL,
  a file occupying the backup-folder name, concurrent threads, a child process killed between rotate and replace,
  special-character / Unicode / long / UNC paths, corrupt recovery sidecars and copies, the v1.0 fixture), with SHA-256
  of files and directory listings as oracles; the GUI recovery path driven through `MainWindow` offscreen.
- **W1.02**: own numpy/SciPy implementations (one-way SS, eta²/omega²; SciPy Welch t + own Holm; an own multivariate
  univariate-RM implementation for a 4-level within × 3-group unbalanced between design and a 3×3 two-within design with
  GG, original HF and Lecoutre-HF; CI multipliers from `t`/Bonferroni/studentized range; lstsq RSS for partial R² and
  `f.logsf` for log10 p; a full 10! permutation enumeration for the exact Spearman null; residual-based partial r).
- **B-04**: a SAV file with user-missing codes, a derived `log` variable with a filter on it, a `mean_items` derived
  variable, a second filter, a holdout by group (site, with missing sites), compared with masks built from the raw frame;
  a real `lm` run through R; timing on 16 000 rows × up to 80 variables with an id variable.

The developer's own `tests/test_w1_07_design.py` and `tests/test_w1_09_persistence.py` were also run: 42 passed.
The full suite was not run (RAM limit, as instructed).

## 2. Findings

Severity scale: P0 crash/data loss everywhere; P1 wrong result in a common case; P2 wrong result / lost data / ungated
surface in a specific case; P3 cosmetic / docs / test gap.

### Research Design (W1.07)

**AUD4B-01 — P2 — Cluster design: whole clusters are computed on the pooled total, not per arm (multi-arm designs under-recruit).**
`design/power.py:210-219` (`cluster(spec, counts["recruited"])`, `clusters = ceil(total_recruited · DE / m)`).
For two-group and ANOVA designs the cluster count is not divisible into the arms, and the arms are short.
Repro: `DesignSpec("two_t", 0.5, cluster_size=10, icc=0.05)` → recruited 64 + 64, DE 1.45, app **19 clusters**; per arm
`ceil(64·1.45/10) = 10` → oracle **20 clusters** (an arm with 9 clusters has 90 participants, effective 62 < 64 needed).
`DesignSpec("anova", 0.25, k=4, attrition=0.15, cluster_size=6, icc=0.02)` → app **39 clusters** for 4 groups (GUI shows
"Clusters 39, Participants 234"); per group `ceil(53·1.1/6) = 10` → **40**. B-02 / W1.07 require "per-arm … whole
clusters" and "round to feasible whole clusters". The generated R script prints no cluster line at all for these designs
(`power.py:356-357`, "# cluster inflation is applied to the recruited total"), so the script does not reproduce the
displayed rounding (B-06 "design scripts reproduce calculations and integer rounding"). PF015's three cluster cases are
single-sample and do not exercise this. (One-sample/paired/correlation/regression/chi-square cluster counts are correct.)

**AUD4B-02 — P3 — "Minimal" n is floored at 4 and the "previous" row can be NaN or not "one less".**
`power.py:186-194` (`_start` returns 4 for t designs; docstring line 20 says "from the smallest valid n"),
`research_design.py:262`, `:245`. For large effects n = 2 or 3 already reaches the target, e.g. one-sample d = 2.225,
α = 0.2, target 0.5 (oracle minimal n = 2; app 4) and d = 2.474, α = 0.1 (oracle 3; app 4); 4 of 259 random specs. The page
then shows "Power at n = 3 (one less): **nan**" and the copied summary says "n = 3 gives nan." (d = 3, two-sided). For
ANOVA the row reads "Power at n = 176 **(one less)**" while the preceding feasible n is n − k. The floor matches PF007's
reference convention (`max(4, k + 3)`), so this is a labelling/documentation defect: state the floor, and print
"preceding feasible n" / "not applicable" instead of NaN.

**AUD4B-03 — P3 — The exhaustive search runs synchronously on the GUI thread (≈20 s freeze, no cancel).**
`power.py:232-241`, `research_design.py:217-220`. Unreachable or very small effects evaluate up to 100 000 sizes:
measured 15.6–22.8 s for two_t, two_prop, regression, chi-square, correlation; the page itself froze 22.5 s
(`d = 0.005`). B-09 asks for responsive cancellation. Results are correct (the search is exact); a bracketing search
followed by a local linear check, or a worker thread, would remove the freeze.

**AUD4B-04 — P3 — A planned n that is too small for the MDE discards the whole calculation; planned ANOVA n not a multiple of k under-recruits.**
`power.py:287-291` (MDE raises `DesignError` inside `report`), `research_design.py:220-227`. ANOVA k = 20, f = 0.25, planned
n = 30 → "Not calculated: n must be at least 40" — the valid minimal sample size (360) is suppressed; likewise an
unreachable MDE at a planned n (random case 1: regression_overall). `power.py:204` uses `n // k`: planned n = 101, k = 2,
attrition 0 → recruited **100 < analysable 101** (stored in `power_at_n.counts`; not displayed today).

**AUD4B-05 — P3 — R script details.** `power.py:358-360`: for one-sided negative effects the script prints a positive MDE
(app −0.3247, script 0.3247 for `one_t`, d = −0.4; `two_t` −0.4063 vs 0.4063). Combined with AUD4B-01's missing cluster
line. All other printed numbers matched the app exactly (12 designs, fresh `Rscript --vanilla`).

### Persistence (W1.09, B-08)

**AUD4B-06 — P2 — Saving fails for folders containing `#` or a `%xx` sequence and for UNC paths; a stray empty file is created.**
`core/persistence.py:47` builds `file:{posix path}?mode=ro` without percent-encoding (same pattern, pre-existing, in
`core/project.py:190` for open). Repro (real Windows paths): save into `…\C# study\p.sxp` →
`SaveValidationError: could not be read back (no such table: meta)`; the `#` starts a URI fragment, so SQLite opens
`…\C` **read-write** (the `?mode=ro` is lost in the fragment) and creates an empty file `E:\sx_tmp\aud4b\p1\C`. `…\a%20b\`
→ "unable to open database file". `\\localhost\E$\…` → "unable to open database file" (URI `file://localhost/E$/…`);
`file://server/share/…` → `invalid uri authority: server`. In v1.3.6 such saves succeeded (only reopening failed); now no
save is possible there at all, with a misleading "integrity" message. The original file is untouched (fail-safe), so P2
not P1. Fix: `Path.as_uri()` (or `urllib.parse.quote`) for both URIs. Unicode, `[]{}`, `;&=`, spaces, `100% data`
(no valid escape) and 255-character paths worked.

**AUD4B-07 — P2 — A recovered old-format project loses its reversible migration backup when saved.**
`gui/main_window.py:376-381` reopens the recovery copy (written in the current format, `loaded_version = 2`) and only
sets `proj.path`; `core/project.py:108` creates the `.v1-backup` only when `loaded_version < PROJECT_VERSION`.
Repro (v1.0 fixture): open `old.sxp` (loaded_version 1) → autosave → recover exactly as `recover_dialog` does → save with
backups = 5 → **no `old.v1-backup.sxp`**; the 1.0 original survives only as a rolling backup (prunable, and absent with
backups = 0). B-08: "do not prune sole migration backup"; W1.09: "migrate copy, retain sole backup". Fix: carry the
original's format version into the recovery sidecar and restore `loaded_version` on recovery.

**AUD4B-08 — P2 — Another session silently overwrites or deletes a crashed session's recovery copy of the same file.**
`core/persistence.py:101-103` keys recovery copies by the resolved path only (the session id is used only for untitled
projects); `main_window.py:396-397` and `:413` clear that key on save / discard. Repro through `MainWindow` (offscreen):
crashed session autosaves unsaved work for `p.sxp`; the next session opens `p.sxp` directly (the start-up notice is a
20-second status-bar message) and its autosave timer fires → the only recovery copy is replaced ("still contains crashed
work: None"); variant: the next session saves or discards → `recoverable()` returns `[]`. Two concurrent instances on the
same file clobber each other in the same way. This defeats the purpose of recovery in a realistic sequence. Fix: include
the session in the key for every project (keep the path in the sidecar), and clear only the current session's copy.

**AUD4B-09 — P2 — Failed saves still rotate and prune backups: the history is replaced by copies of the current file.**
`core/project.py:132-134` calls `rotate_backups` before `os.replace`; `persistence.py:76-88` prunes immediately.
Repro: 4 saves with backups = 3 (three distinct older versions kept) → open a read handle on the project (as a sync
client, antivirus, viewer or second instance can) → 3 save attempts, each `PermissionError [WinError 5]` → backups are now
`[af470c97, af470c97, af470c97]`, i.e. three copies of the current file; the three earlier versions are gone. The
project file itself is intact. Fix: rotate after a successful replace (copy the old file to a pending name first, promote
only on success), or skip pruning when the save fails.

**AUD4B-10 — P3 — Read-back validation does not cover the data blob, artifacts or change log.**
`persistence.py:44-59` checks `quick_check`, format/version and the counts of results, variables, typed records and
searches only. Injected writer fault: data parquet truncated to half, artifacts and changes deleted → save **accepted**,
the project then fails to open (`ArrowInvalid: Parquet magic bytes not found`); with backups = 0 the previous good file is
gone. No natural trigger was found (SQLite page-level truncation is caught; disk-full is handled correctly), hence P3;
validating the data row exists and decodes (or a SHA-256 of the blob) and the artifacts/changes counts would close it.

**AUD4B-11 — P3 — Corrupt recovery entries raise unhandled exceptions.**
`persistence.py:136-144`: a sidecar containing valid non-object JSON (`null`) → `TypeError: 'NoneType' object is not a
mapping`; mixed `saved_at` types → `TypeError` in `sorted`; both abort `recoverable()`, so the start-up notice and
File > Recover silently fail. `main_window.py:375-378` catches only `ProjectError`, but `Project.open` converts only
SQLite errors (`project.py:228`): a recovery copy with a broken parquet blob → **unhandled `ArrowInvalid`** from
`recover_dialog` (reproduced in the GUI); a broken result JSON → unhandled `JSONDecodeError`.

**AUD4B-12 — P3 — Smaller persistence gaps.** (a) `main_window.py:382` deletes the recovery copy as soon as it is opened,
so a second crash before the next autosave/save (≤ 5 min) loses the recovered work. (b) A crash between rotate and
replace (child process killed in `os.replace`) leaves the user's file intact but an orphan `tmp*.sxp.tmp` that no later
save removes. (c) If the backup folder cannot be created (e.g. a file named `p.backups`), every save fails
(`FileExistsError [WinError 183]`), with backups enabled by default. (d) Concurrent saves to one file from 4 threads:
2/20 failed with `PermissionError` (backups folder copy / replace race), final file and backups valid — fail-safe.

### W1.02 enhancements

**AUD4B-13 — P2 — Spearman `p_method` labels are wrong for n ≥ 10.** `analysis/builders.py:237-239`.
R's AS 89 (`prho`) is exact only for n ≤ 9 and an Edgeworth series above; for n > 1290 `cor.test` uses the asymptotic t
(`pspearman`: `if (n <= 1290 && exact) C_pRho else pt(...)`). The app labels every tie-free n ≤ 1290 "exact (AS 89
algorithm, no ties)" and n > 1290 "Edgeworth series approximation". Oracle: n = 10, app p = 0.83800409, exact
enumeration of all 10! permutations p = **0.83822641** (not exact); n = 7, 8 R equals enumeration (exact). n = 1300: app
p = 0.0166785879 equals the t approximation 0.0166785879 exactly, labelled "Edgeworth". The p-values are R's; the
reported method (a provenance/teaching fact) is false for the common range 10–1290. Correct labels: "exact (n ≤ 9)",
"Edgeworth series, AS 89 (10 ≤ n ≤ 1290, no ties)", "asymptotic t (n > 1290 or ties)".

**AUD4B-14 — P3 — Mixed designs: the "Huynh-Feldt" ε is the Lecoutre-corrected HF, not named.** `builders.py:427-433`.
Own implementation, 4-level within × 3 unbalanced groups (5/7/9): app HF ε 0.567510 = Lecoutre
((N − g + 1)(k − 1)ε̂ − 2)/((k − 1)(N − g − (k − 1)ε̂)); original Huynh-Feldt (as in SPSS) 0.631521; p_HF 0.02948 vs
0.02487. Values are correct for car's estimator; the note should say "Huynh-Feldt (Lecoutre correction, car)". The
developer's oracle only covers g = 1, where both coincide.

**AUD4B-15 — P3 — Backward-compat allow-list broader than its evidence; added tables are invisible to the test.**
`tests/test_backward_compat.py:42-60`. The v1.0 fixture holds lm, logistic, anova_oneway and mixed_model results, so only
the "ANOVA table" entry is exercised; "Pearson/Spearman correlation", "Hierarchical steps" and "Effect size" entries are
never checked. The entry is keyed by table name for every analysis (a factorial/RM ANOVA table gaining eta²/omega² would
pass). `zip(old.tables, new.tables)` ignores extra tables, so new tables (e.g. "Pairwise Welch t-tests",
"Within-subject tests: …") cannot be detected. The ATA contract file is unchanged since W0 (`2833a23`); its table
inventories (ATA-001…008) still match (anova_oneway output keeps exactly the 4 frozen tables), so the frozen adapter
evidence is not affected.

### B-04 / B-06 / B-09

**AUD4B-16 — P2 — The "Sample:" line is shown for the pairwise correlation matrix and states complete cases.**
`gui/result_view.py:80-91` hides the line only when `analysed_rows != n_used`; `cor_matrix` sets `n_used` to the
complete-case count, so they coincide. Repro (R, 50 rows, a missing 6, b missing 7): table per-pair n = 37 / **44 / 43**,
line: "50 rows imported → missing a: −6 → missing b: −7 → **37 analysed (complete cases; …)**". The ledger (4g) states
pairwise analyses are left out; B-04 requires pairwise correlation to report per-cell N and sample identity. The stored
`values.sample_flow` (`framework.py:296-299`) carries no flag saying whether it describes the result's sample, for any
analysis (participant-level and pairwise results store a listwise flow with its SHA-256).

**AUD4B-17 — P3 — R highlighter: `#` inside strings starts a "comment"; escaped quotes are not handled.**
`gui/pages/eda.py:61-64`. `x <- "C# #1"` → characters from the `#` to end of line greyed as comment (formats
`(5,2,green),(7,33,grey)`). The string pattern's `\\\\.` alternative requires two backslashes, so `"a\"b"` and `"\n"`
are not recognised as strings.

**AUD4B-18 — P3 — "Save as .R…" write errors are unhandled; Research Design view labelled "exact; self-checking".**
`eda.py:168-180` writes without try/except: a missing folder → unhandled `FileNotFoundError` from the slot (permission /
locked file likewise). The Research Design Code dialog reuses the mode combo "Complete reproducible script (exact;
self-checking)" for a design script that has no self-checks.

**AUD4B-19 — P3 — Analysis Builder search is plain substring matching.** `gui/pages/analysis_builder.py:170-190`.
"power" (synonym "research design") lists anova_mixed, equivalence_tost, noninferiority — not the Research Design
workspace; "sign" matches "design"/"significance" (9 hits incl. anova_mixed); "t test" matches 25/49 ("t" is in every
description); "spearman" finds only cor_pair (not cor_partial / cor_matrix, which offer Spearman). Functional otherwise.

## 3. Verified correct

- **Power engine**: all 10 designs match the independent R oracle to ≤ 1.4e-7 (259 random specs: power at minimal n,
  power at the preceding n, power at planned n, MDE, curve points, n2 = ceil(ratio·n), recruitment ceil per arm, cluster
  counts for single-sample designs). Minimal n equals the oracle's exhaustive search from the app's floor in 259/259;
  preceding feasible n is always below target. One-sided negative effects (t, correlation, proportions) give the "less"
  power; two-proportion allocation (n1 = n with p1, n2 = ceil(ratio·n) with p2) and pooled/separate SDs are as declared;
  α = 1e-4 / target 0.9999; k = 50, u = 50, k = 1, u = k; attrition 0.99 and 0.999999 (exact ceilings); m = 1 (no
  cluster block); ICC 0 and 0.99; correlation 0.999/0.9999; unreachable targets refused, no truncation. Fuzz: 2 284 GUI-domain
  inputs, no exception other than `DesignError`, no NaN/out-of-range power.
- **`_nct_tail`**: 672-point grid incl. all 22 SciPy-NaN points, max abs error 5.4e-14 vs an own log-scale quadrature.
- **Generated R scripts**: 12 designs in fresh `Rscript --vanilla` reproduce minimal n, power, previous power,
  recruitment, single-sample clusters and |MDE| exactly.
- **GUI after errors**: reason shown, stale results cleared, R code / Copy disabled, curve emptied; a later valid
  calculation restores everything.
- **Persistence**: SQLITE_FULL mid-write, failure at validation and at replace, permission-denied replace, a killed
  process between rotate and replace: the user's file stayed byte-identical and no temp file remained (except AUD4B-12b);
  `as_copy` never moves the project or touches its file/backup folder; autosave never writes the user's file; rolling
  backups keep the newest N in order; the v1.0 migration copy is outside the rotation and never pruned (direct save path);
  Unicode / long (255 chars) paths; settings ranges 0–240 min / 0–100 backups apply immediately.
- **C04**: paired t with a constant first or second measurement runs and matches SciPy; constant differences stay refused.
- **C05**: eta² and untruncated omega² match own SS for unbalanced, null (negative omega²) and n = 2 per group designs;
  table inventory unchanged.
- **C06**: pairwise Welch t, p, log10 p, difference orientation and Holm adjustment match SciPy + own Holm; a constant
  group is handled.
- **C09**: F, df, uncorrected p, GG ε, GG p for mixed (within × unbalanced between, both the within effect and the
  interaction) and two-within 3×3 (both mains and interaction) designs match the own implementation (≤ 1e-8); HF ε/p
  match original HF for pure within designs and Lecoutre HF for mixed (AUD4B-14).
- **C10**: interval labels match the actual CI multipliers: holm → "simultaneous, bonferroni … 6 estimates" (2.8247),
  tukey → studentized range (2.7191), bonferroni (2.8247), none → "unadjusted" (2.0423).
- **C12**: partial R² and log10 p of every step match lstsq RSS and `f.logsf`.
- **C15/C17**: |r| = 1 → warning and no interval; partial correlation interval withheld at n − 3 − k = 0 and equal to the
  own Fisher-z value at n − 3 − k = 1.
- **ATA contract**: unchanged since W0 (`2833a23`); one-way ANOVA keeps the 4 frozen tables.
- **B-04 `sample_flow`**: SAV user-missing codes, a derived log variable with a filter on it, a second filter, holdout by
  group (with missing groups kept in training), `mean_items` — steps, analysed rows (65) and the row-position SHA-256 equal
  the raw-frame oracle; R's `n_used` agrees; the "Sample:" line is correct for lm; mutually exclusive steps reconcile.
  Performance: 16 000 rows × 80 variables + id in 0.18 s.
- **B-06**: Ctrl+F, Copy and Save as .R of the shown view work (developer test plus probe).

## 4. Verdicts

| Area | Verdict | Reason |
|---|---|---|
| W1.07 Research Design | **GO-with-fixes** | Numerics verified exactly; fix AUD4B-01 (P2 per-arm clusters, script rounding); P3s 02–05 |
| W1.09 persistence (B-08) | **NO-GO** | Four P2s in the safety mechanism itself (AUD4B-06, -07, -08, -09: no save in `#`/UNC folders, migration backup lost after recovery, recovery copy clobbered by the next session, backup history destroyed by failed saves); re-audit after correction |
| W1.02 enhancements | **GO-with-fixes** | Numbers verified; fix AUD4B-13 (P2 Spearman method labels); P3s 14–15 |
| B-04 / B-06 / B-09 | **GO-with-fixes** | Flow verified; fix AUD4B-16 (P2 pairwise "Sample:" line); P3s 17–19 |

## 5. Artifacts

`E:\sx_a3_work\audit4b\`: `d1.py` (design edge probes), `d2_gen.py` + `d2_app.csv` + `d2_oracle.R` (random-spec R
oracle), `d3.py` + `rscripts\*.R` (generated scripts run fresh), `d4.py` (search runtime), `d5.py` (fuzz), `n1.py` +
`n1.R` (`_nct_tail` oracle), `p1.py`, `p2.py`, `p3.py` (persistence fault injection), `w102.py` + `w102.out` (W1.02),
`r_chk.R` (R Spearman/Welch behaviour), `b04.py`, `b04b.py` (B-04), `test_aud4b_gui.py` (GUI probes, offscreen).
