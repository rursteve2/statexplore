# StatExplore 1.8.1: internal independent reviews

Each review was made by a reviewer who had not written the change. They do not replace the external review, and none of them is an acceptance.

| Review | Verdict | Result |
|---|---|---|
| 1, corrections before the freeze | HOLD | one P1, two P2 and several P3; all corrected |
| 2, the corrected version | GO | two P4 left: a local label identifies studies by their label only; names that differ in invisible characters look the same on the screen |
| 3, the change for NUM-7 | GO | its points were corrected before the freeze |
| 4, frozen candidate `d0d2b185` and its records | HOLD, for the records only | no finding in the program, no new build or test round needed. One P2 (failed tests of the first Q1 attempt left out) and seven P3; corrected as below |

Check of these corrections: **GO** for the external review. No P0 to P2 is open. Left as P4: the tracker lists test names without their parameters; in round Q2 the free memory of the
computer fell to 552 MB for a moment (3.5 GB could still be reserved), and no stage failed.

**Corrections after review 4**

| Finding | Done |
|---|---|
| F-01 P2: failed tests of Q1 attempt 1 left out | all named in the evidence. The number is 10; the review says 13, because it counted the first letter of "Fatal Python error" in three logs |
| F-02 P3: cause stated as a fact | now "very probably", with the pattern of the crashes |
| F-03 P3: "built program" | says now that the code of the program was used, and that kit case X181 ran the program itself |
| F-04 P3: MA-003 and MA-033 passed without limits | both OPEN for the reviewer |
| F-05 P3: evidence on the wrong rows | assigned per test; no status changed by this |
| F-06 P3: README said "qualified" | corrected |
| F-07 P3: owner checklist | step 8 of part F, step A5 and the folder for Excel corrected |
| F-08 P3: NUM-7 without a decision row | INT-181-06 added |
| F-09 P4 | gate register completed; the figure "9 parts in 10,000" is marked as one constructed model; the branch with the source is visible in the public repository, the built files are not |
