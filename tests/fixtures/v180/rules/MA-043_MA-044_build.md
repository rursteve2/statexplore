# MA-043, MA-044: build and qualification

## MA-043 Build integrity

| # | Check | Expected |
|---|---|---|
| 1 | Commit | source tree clean; the commit in the program, its build record, installer and portable file is the same |
| 2 | Hashes | SHA-256 of installer, portable archive and program file listed; recalculated from the delivered files: equal |
| 3 | R packages | the five additions have version and SHA-256 of the specification, section 3, built from the archived files, not from a new download |
| 4 | Lock files | new lock file present; the older lock files unchanged by bytes |
| 5 | R runtime and existing libraries | every file equal to the 1.7.1 inventory; differences only in the new library. R 4.6.2 |
| 6 | Engine worker script | unchanged by bytes against 1.7.1 |
| 7 | Loaded packages after a meta-analysis | only base R, the five additions, and Matrix, nlme, lattice, numDeriv from the bundled places. No path outside the program |
| 8 | Notices | the five packages, their licenses, and MathJax inside mathjaxr are named; license texts present; source packages archived |
| 9 | Content scan | no secrets, user names, computer names, private paths, development fixtures or test tools |
| 10 | Rebuild from the same commit | same file list; differing files listed and explained |

## MA-044 Qualification

| # | Check | Expected |
|---|---|---|
| 1 | All reports | name the same commit and program hash as MA-043. A result from another build is not counted |
| 2 | Suites | source tests, bundled R, real display, ATA, Q1, Q2, offline and privacy: raw report for each with counts of passed, failed, skipped |
| 3 | Skips | each named with a reason that existed before the run; none for a meta-analysis check |
| 4 | Failures and repeated runs | all kept, with cause. A repeated run without a found cause does not replace the failure |
| 5 | Tolerances | equal to the validation plan of the commit before the first run |
| 6 | Reviews | one per work package and one of the frozen build, by a reviewer who did not write the part; each finding has a response |
| 7 | End state | no open P0, P1 or P2; each open P3 has a written approval of the owner |
| 8 | 69 checks | each PASS, FAIL or NOT RUN with test ids, value, build and evidence hash. NOT RUN is listed in the summary |
| 9 | Computer | idle; no other build or test during timing; start and end time recorded |
| 10 | Afterwards | no tag, release or publication (MA-045) |
