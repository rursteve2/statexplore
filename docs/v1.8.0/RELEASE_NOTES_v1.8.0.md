# StatExplore 1.8.0: release notes

> **DRAFT.** Fields marked `PENDING` are filled from the frozen build. No result of 1.7.1 is carried over.

v1.8.0 adds **meta-analysis**: combining the results of several studies that ask the same question. It also corrects the known limits of 1.7.1
and makes the whole program easier to use on scaled screens and with the keyboard.

## 1. Identity

| Field | Value |
|---|---|
| Version | 1.8.0 |
| Build commit | `PENDING` |
| `StatExplore-1.8.0-portable.zip` SHA-256 | `PENDING` |
| `StatExplore.exe` SHA-256 | `PENDING` |
| `statexplore-1.8.0-source.zip` SHA-256 | `PENDING` |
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
- An entered confidence interval is accepted when rounding of its digits can explain that it is not symmetric. With few digits the standard error is uncertain;
  the range is shown.

**Projects.** A project with a meta-analysis is saved in format 6, which 1.7.1 and older versions refuse to open. The first save over an older file keeps a backup. All other
projects keep their format.

**Privacy.** Everything runs on your computer. In the export for a publication, identifiers and your notes are left out unless you select them. R code contains the entered numbers, so it
is written only if you agree to export them.

## 3. Corrections on the CFA / SEM page

The five known limits of 1.7.1 are gone. Ordinary models give the same results as before: in 460 random models the estimates were identical.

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

- At 125 % and 150 % Windows scaling no page is wider than the screen, buttons and dialogs are no longer cut off, and plots are sharp.
- Every control can be reached and named by a screen reader, the focus is always visible, and the Tab key no longer gets stuck in tables and text fields.
- Under a dark Windows 11 theme the program asks Windows for light colors, because its titles would be unreadable. This was not tested on Windows 11.
- In the R Console, the Tab key now leaves the editor instead of writing a tab.
- Memory is now cleaned up only on the main window's thread. Before, a cleanup at the wrong moment could end the program while it was drawing or calculating.

## 5. Known limits and open checks

- **Not yet done, needs a person:** real Excel, real Windows scaling and Narrator, timing. No computer without StatExplore was available for a first-start test;
  that stays an open gap.
- The open checks of 1.7.1 (real Excel, timing, offline test) are separate and stay open.
- Accepted deviations NUM-3 and NUM-7 and the withheld indices of NUM-1 are unchanged from 1.7.1.
