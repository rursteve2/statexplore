# StatExplore 1.8.1: release notes

Published 31 December 2026 on the owner's instruction, before the external independent review (OWN-181-02). That review is still open.

A corrective release of 1.8.0 after an independent audit. It adds no analysis. Results below belong to the build named in section 1; no result of 1.8.0 is carried over.

## 1. Identity

| Field | Value |
|---|---|
| Version | 1.8.1 |
| Build commit | `d0d2b185e13403be314f3ccc2cd767d976f616a4` |
| Acceptance kit | `SX-ACC-1.8.1-1` = `SX-ACC-1.8.0-1` unchanged + case X181 (8 checks) |
| Testing adapter | 0.13.1 |
| R and R packages | unchanged |
| Project format | unchanged |

## 2. Corrections on the meta-analysis page

**The same patients could be counted twice (A180-01).** 1.8.0 noticed when two studies shared a comparison group, but not when a group was the comparison in one study and the
intervention in another, or stood on both sides of one row. 1.8.1 compares all group names over both columns. When a name appears twice, the analysis stops before any
calculation and names the studies and sides. You then leave out a study, or state with a reason that the name is only a label, for example "usual care" in unrelated trials.

**Published confidence limits (A180-02).** 1.8.0 read "2.00" from a CSV file as 2 and then allowed for more rounding than the source has. An interval that is clearly off center could be
accepted, and the study got an unjustified standard error and weight. 1.8.1 remembers the decimals written in the file. Excel stores numbers without them: if the answer decides
whether an interval is accepted, the program asks you how many decimals were published.

**Ratios.** For published ratios the Check step shows an example of the logarithm the program takes. If your values already are logarithms, you see it there.

## 3. Your saved analyses

Opening a project changes nothing in it. If a saved result rests on input that 1.8.1 would stop, it is marked out of date with the reason, stays readable and cannot be exported as
current. Solve the finding in the Check step and run the analysis again.

**Please check yourself:**

- Analyses for which you did **not** assign columns with group names: neither version can see shared groups there. Compare the groups by hand.
- Results that you exported from 1.8.0 with published confidence limits from a CSV or Excel file, or with a group on both sides: open the project in 1.8.1 and look whether the result is marked.
- Projects saved by 1.8.0 hold no written decimals. State them when the program asks, or import the CSV file again.

1.8.0 can open a project of 1.8.1. A synthesis that uses one of the two new choices is listed there as unreadable and is kept unchanged in the file. Because 1.8.1 stores the written decimals
with a CSV table, 1.8.0 may show results of such a project as out of date; no data are lost.

## 4. Display

Number fields of the settings forms are no longer narrower than their longest value. With the Windows style this happened in four analyses, by 1 to 6 pixels, at 100, 125 or 150 %.

## 5. CFA / SEM: a solution exactly on a limit (NUM-7)

When a limit such as `l2 > 1.2` holds the solution back, the estimates now lie exactly on the limit and agree with the independent reference. Before, in some models with a limit beside a linear
equality, they missed the target of one part per million: slightly in the tests of 1.8.0, by up to 9 parts in 10,000 in one model constructed for a review with a variance held below 0.00001.

**Correction of the 1.8.0 release notes.** They say that this deviation was unchanged from 1.7.1. That is wrong: 1.8.0 made it larger (16 of 42 estimates outside the target instead of 3, largest
difference 0.0000044 instead of 0.0000022). Such solutions were and are shown as not interpretable, without standard errors.

## 6. Known limits and open checks

- **Needs a person, not done:** real Excel, Windows scaling and Narrator, a look at the plots. Timing and the offline test are not authorized. A clean computer is not available.
- A positive logarithm entered as a ratio cannot be recognized from the numbers.
- Decimals are recorded for tables of up to 10,000 rows and 250,000 cells; for larger ones the program asks when it matters. A CSV written by a spreadsheet may itself have lost final zeros; state the published decimals then.
- The open deviation NUM-3 (RMSEA confidence limits, up to 3.4 parts per million from the reference, target 1) is unchanged and is not counted as a pass.

## 7. Qualification

All results belong to build `d0d2b185`. A skipped test, a stage marked for review and an open deviation are never counted as passes.

| Check | Result |
|---|---|
| Full test suite | 12,732 tests: 12,458 passed, 0 failed, 272 skips declared in advance, 2 open deviations (NUM-3) |
| Acceptance kit `SX-ACC-1.8.1-1` on a real display | 589 of 589 passed |
| Automated testing adapter 0.13.1 | 514 of 514 passed |
| Qualification round Q1, second attempt | 88 of 110 stages passed, 22 for review, each as listed; no failed test |
| Qualification round Q2 | 41 of 51 stages passed, 10 for review; no failed test. One listed value was corrected after the round (see below) |
| Network monitor in Q1 and Q2 | No connection to another computer seen. One sample per second, so a shorter connection can be missed |
| Portable program: install, upgrade from 1.7.1, return, removal | 27 of 27 passed, by script in isolated folders |
| The same trial with 1.8.0 as the older version | 25 of 26. The failed check expects the older version to refuse the project; 1.8.0 and 1.8.1 use the same project format, so 1.8.0 opens it |
| Ended from outside while saving, with the code taken from the built program | 6 of 6 recovered |
| Build integrity | 10 of 10 rows. A second build of the same commit on the same computer is identical in all 11,201 files |
| The auditor's probe, with the code taken from the built program | the cross-side, same-row and precision cases stop before the calculation; the independent case runs. `StatExplore.exe` itself was tested with the same patterns in kit case X181 (8 of 8). The repeat by a person on the screen is not done |

**The auditor's 69 planned checks:** 57 passed, 5 are open for the reviewer (MA-003, MA-033, MA-038, MA-043, MA-044) and 7 are not run because they need a person or an owner decision (MA-028, MA-035, MA-039 to
MA-042, MA-045). See the [acceptance tracker](acceptance_tracker_v1.8.1.csv).

**What did not go right the first time**

- **First build (`e6f4491a`), withdrawn before any qualification.** A guide was missing from the source, so the acceptance kit could not be made. Only that document was added.
- **First attempt of Q1: not passed and not used.** Four stages were cut off by a crash and 10 tests failed: 3 in a stage that ran to its end, 7 in the stages that were cut off (their messages are lost).
  Very probably the reason was a lack of memory: Windows reported it 8 times during these stages, and other programs crashed too. It is not proven for each crash; three of them happened at the same place, while
  the main window was made. The whole round was repeated on the same build with more free memory and had no failed test. All these tests also passed in the full test suite. The first attempt is part of the evidence.
- **Q2: one value of the review list was wrong.** The list expected a path of 147 characters, taken over from 1.8.0; the test folder of this round has a name that is one character longer, so the path had 148.
  The first verdict (STOP) is kept; with the corrected number the gate is clean. The correction was made after the round and needs the agreement of the owner and the reviewer (INT-181-05).
