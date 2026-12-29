# StatExplore 1.8.0: release notes

> All results below belong to the build named in section 1. No result of 1.7.1 or of an earlier build is carried over. The `README.md` and the notes inside the ZIP files were
> written before the publication; this page is the current one.

v1.8.0 adds **meta-analysis**: combining the results of several studies that ask the same question. It also corrects the known limits of 1.7.1
and makes the whole program easier to use on scaled screens and with the keyboard.

## 1. Identity

| Field | Value |
|---|---|
| Version | 1.8.0 |
| Build commit | `e94dbf2e511112e0f571900303e607ea3c8c30d4` |
| `StatExplore-1.8.0-portable.zip` SHA-256 | `74d5e809c9957295e4c57957624126f8611c721132ede6fde44fc33c0c67b5f4` |
| `StatExplore.exe` SHA-256 | `fa87218befd774ce419acdbf26d71677f7c6fde577c44e622f9591ee0c41f0ca` |
| `statexplore-1.8.0-source.zip` SHA-256 | `14956ee741179a2c8f5c1315366fa5f031ff61b1a1c27323aeb8d0ceabfb359e` |
| Acceptance kit | `SX-ACC-1.8.0-1` = `SX-ACC-1.7.1-1` unchanged (551 checks) + cases X180 and P180 |
| Testing adapter | 0.13.0, contract `ATA-CONTRACT-1.11.0` unchanged |
| Qualification runner | F180 |
| R | 4.6.2, unchanged |
| New R packages | metafor 5.2-1, metadat 1.6-0, mathjaxr 2.0-0, pbapply 1.7-5, digest 0.6.39 (all GPL). No earlier package changed |

## 2. Meta-analysis

A new page leads through six steps: define the question, assign the columns, check the studies, choose the analysis, run it, read the result.
All settings can also be shown at once. Start with a table that has **one row per study**.

| Topic | What it does |
|---|---|
| Data | Event counts (risk ratio, odds ratio, risk difference), means and SDs (mean difference, Hedges g), or published effects with a standard error, a variance or a normal confidence interval |
| Models | Random effects (REML) with modified Knapp-Hartung intervals, common effect, and Mantel-Haenszel for risk and odds ratios |
| Results | Pooled result, prediction interval from five studies, Q, I² and τ², leave-one-out, comparisons with other methods, your own sets of left-out studies |
| Differences between studies | Subgroups with a joint test, or one moderator. Ten studies are needed for each coefficient |
| Small-study effects | Funnel plot; Egger's test for mean differences from ten studies |
| Output | Forest, leave-one-out, funnel and bubble plots (SVG, PDF, PNG), tables, a text for a manuscript, a methods text, and R code that repeats the analysis |

**What the program will not do silently**

- It never adds 0.5 to zero cells, leaves out a study or changes the method by itself. You choose, and the page shows the consequence first.
- It stops when the same participants or the same control group appear twice, when designs with clusters or pairs are entered as if they were simple, or when
  outcomes or time points differ.
- Every row of your table is listed as included or not included, with the reason.
- When R reports a problem, or another solution fits better, no result is shown. The study effects are calculated a second time, separately from R.
- A result is marked as out of date as soon as the data, the question or a setting changes.

**Limits**

- A model is fitted for up to 1,000 studies. Tables and plots work up to 10,000.
- With fewer than five studies the variance between studies is very uncertain. With two studies the interval can be misleading. The page says so.
- Not included: network, multilevel and multivariate meta-analysis, individual participant data, screening of articles and ratings of evidence (GRADE).
- A logarithm entered as if it were a ratio is recognized only when a value is zero or negative. If all your logarithms are positive, the program cannot tell; check the chosen scale.
- An entered confidence interval is accepted when rounding of its digits can explain that it is not symmetric. With few digits the standard error is uncertain;
  the range is shown.

**Projects.** A project with a meta-analysis is saved in format 6, which 1.7.1 and older versions refuse to open. The first save over an older file keeps a backup. All other
projects keep their format.

**Privacy.** Everything runs on your computer. In the export for a publication, identifiers and your notes are left out unless you select them. R code contains the entered numbers, so it
is written only if you agree to export them.

## 3. Corrections on the CFA / SEM page

The five known limits of 1.7.1 are gone. Ordinary models give the same results as before: in 350 random models no result differed by more than 0.000001, and 48 random
models with constraints all converged as before.

| Item | 1.7.1 | 1.8.0 |
|---|---|---|
| CR-1 | With a factor on a predictor and group means far apart, the chi-square could be too high, by at most 0.0005 in the measurements. Estimates and standard errors were right. | The chi-square belongs to the reported solution. Such a model that took 194 seconds now takes 2 to 3. |
| PRE-R4-1 | A correct result was withheld with a predictor about 1,300 or more standard deviations from zero and equal loadings and intercepts. | Fitted up to the published limit of 2,000. |
| PRE-R4-2 | Comparing two models was refused when the units of their variables differed very much. | Compared. |
| PRE-R4-3 | A limit such as `l2 > 0.2` beside an equality between very different units was slightly inaccurate. | Accurate. |
| PRE-R3-5 | `l2 == 0.8` was reported as not interpretable. | Gives the same result as writing `0.8*a2`. |
| AUD171-001 | A predictor mean of exactly 2,000 standard deviations was refused for some sample sizes and accepted for others. | Always refused. An outcome mean of 1,000,000 and a standard deviation of 0.0001 or 10,000,000, exactly on the limit, are always accepted. |
| FIX180-1 (new) | Correct results could be withheld as not interpretable. This needs all of: missing data handled with full information (FIML), groups of unequal size, shared parameters, and a factor on a predictor more than about 10 standard deviations from zero. Estimates that were shown were at most 0.0004 standard errors off in the tests. The check of 1.7.1 refuses anything above about 0.001. | Corrected; agrees with an independent calculation in 53 difficult cases. |
| FIX180-2 (new) | - | When the check of a solution itself fails, the result is not interpretable and says so. |

**Saved results.** A saved result whose chi-square is slightly too high (CR-1) shows a notice with the right value. The saved record is not changed. Saved invariance steps and model
comparisons do not hold the numbers needed for this, so nothing is said about them; run them again if the last digits matter.

## 4. Screens, keyboard and stability

- Pages, buttons and dialogs are laid out to fit the screen at 125 % and 150 % Windows scaling, and plots are drawn with the pixels of the scaled screen.
- Every control has a name for a screen reader and a visible focus, and the Tab key no longer gets stuck in tables and text fields.
- These two points were tested automatically with simulated scaling and by reading the names the program gives to Windows. Nobody has yet checked them by eye with
  real Windows scaling or listened to them with Narrator.
- Under a dark Windows 11 theme the program asks Windows for light colors, because its titles would be unreadable. This was not tested on Windows 11.
- In the R Console, the Tab key now leaves the editor instead of writing a tab.
- Memory is now cleaned up only on the main window's thread. Before, a cleanup at the wrong moment could end the program while it was drawing or calculating.

## 5. Known limits and open checks

- **Not yet done, needs a person:** real Excel, real Windows scaling and Narrator, timing. No computer without StatExplore was available for a first-start test;
  that stays an open gap.
- **No offline round for 1.8.0.** Connections were only sampled once per second during the tests; none to another computer was seen.
- **The size limits have no timing behind them:** 1,000 studies for a fit and 10,000 for tables and plots work in the tests, but no time or memory limit was agreed or measured.
- **The installer is not published and was not tested by a person.**
- Some planned checks were run after the build was finished, on the same unchanged build, because an independent review found them missing. The
  [acceptance tracker](acceptance_tracker_v1.8.0.csv) lists every planned check with its result; what was not run says so.
- The open checks of 1.7.1 (real Excel, timing, offline test) are separate and stay open.
- The open deviations NUM-3 and NUM-7 (four tests differ from the reference by up to 3.4 parts per million, where the target is 1) and the withheld indices of NUM-1 are unchanged from
  1.7.1. They are not counted as passes.

## 6. Qualification

All results belong to build `e94dbf2e`. A skipped test, a stage marked for review and an open deviation are never counted as passes.

| Check | Result |
|---|---|
| Full test suite | 12,553 tests: 12,277 passed, 0 failed, 272 skips declared in advance, 4 open deviations (NUM-3, NUM-7) |
| Acceptance kit `SX-ACC-1.8.0-1` on a real display | 581 of 581 passed |
| Automated testing adapter 0.13.0 | 508 of 508 passed |
| Qualification round Q1 | 81 of 103 stages passed, 22 for review, each as listed (see below) |
| Qualification round Q2 | 40 of 50 stages passed, 10 for review, each as listed |
| Network monitor in Q1 and Q2 | No connection to another computer seen. One sample per second, so a shorter connection can be missed |
| Portable program: install, upgrade from 1.7.1, return, removal | 27 of 27 passed, by script in isolated folders |
| Build integrity | 10 of 10 rows. In a second build from the same commit two files had other bytes (`StatExplore.exe`, `base_library.zip`); the cause was not examined |
| Checks added after the build, on the same build | 56 of 56 passed; plot and accessibility tests on the real display 45 of 45 |
| Independent completion review | GO on 29 December 2026 with conditions, after a first verdict HOLD because planned checks were missing. No P0, P1 or P2 finding is open |

In both rounds one check of the stage `matched_power` reports FAIL (`Q2-POWER-ENV`): it compares version names with an older reference computer. This was listed in advance, as in 1.6.3 to 1.7.1.

**Attempts before these results**

- **First build (`a9be27f6`), withdrawn.** The suite stopped in the meta-analysis page tests: these tests and one acceptance case ran without the protection for memory cleanup that the
  normal program has. Both were corrected, and a new build went through every step again.
- **One stage of Q1 was repeated.** Its process crashed in the second in which Windows reported that it had run out of memory. That the shortage caused the crash is probable, not proven. The stage passed
  completely when it was repeated; the first attempt is kept in the evidence.
- **One entry was added to the list of accepted review stages after Q1** (INT-180-09). It concerns a skipped test that had been declared before the run.

**Planned checks that were not run, or not completely (17 of 69).** The others passed; none failed.

| Check | What is missing |
|---|---|
| MA-003 | Logarithms entered as ratios are refused only when a value is zero or negative |
| MA-016, MA-020 | Equal effects and changed study order: the numbers agree, but one comparison allowed more difference than planned |
| MA-028, MA-039, MA-040 | A person at the display: keyboard use of the plots, real Windows scaling, Narrator |
| MA-031 | Out-of-date marking: filter, unused columns, a value changed back, and actions that must not mark a result |
| MA-032 | Recovery after a stop while saving, in the portable program (tested in the source) |
| MA-033, MA-036 | Privacy of exports and the corrected limits, in the portable program (tested in the source) |
| MA-035 | Time and memory limits for large analyses |
| MA-038 | Original tests of older versions: some check version names and cannot pass; 10 could not start because of a long folder name; 29 changed older files were not examined |
| MA-041, MA-042 | The installer (not published) in a separate Windows account; a clean computer |
| MA-043, MA-044 | Follow from the points above: installer content, the two files, no offline round, computer not idle in Q1 |
| MA-045 | The owner's decision; not recorded in this table |

This is a developer-side qualification with automated tests and an independent review, not a certification.
