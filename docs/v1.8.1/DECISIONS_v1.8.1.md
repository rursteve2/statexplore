# StatExplore 1.8.1: decisions

## Given

| Id | Decision |
|---|---|
| OWN-181-01 | 30 December 2026: v1.8.1 is a dedicated corrective patch for the findings of the independent audit of 1.8.0, its open qualification requirements and its evidence differences. Corrective only. The candidate and its complete evidence go to the independent reviewer **before publication**. 1.9.0 is separate and starts after the corrected baseline is verified. |
| OWN-181-02 | 31 December 2026: the owner instructed the release of the finished build `d0d2b185` ("If it's finished you can release"). This replaces the order in OWN-181-01: the external independent review was not done before publication and stays open. The instruction decides none of the questions below and passes no gate. |
| MA-045 | 1 January 2027: the owner formally accepts 1.8.1, build `d0d2b185`. MA-044 (memory repeat on an idle computer, offline round) and the attended checks stay open; the acceptance does not turn them into passes. MA-003, 033, 038 and 043 were accepted within their stated scope on 31 December 2026. |
| NUM-3 | 1 January 2027: accepted for 1.8.1 (RMSEA confidence limits, at most 3.4 parts per million from the reference). The two tests stay open deviations and are never counted as passes. |

## Decision sheet for the owner

INT-181-01 to -04 and -06 are already built in, so that you can judge them in the program; they wait for your decision. Technical completion is not approval: none of these is decided by a passed test. "Now" is what the program does in 1.8.0 and in the 1.8.1 candidate.

| Id | Question | Now | If you decide otherwise | Your decision |
|---|---|---|---|---|
| INT-180-01 | Stored 1.7.x results with the slightly wrong chi-square (CR-1, at most 0.0005): show a notice with the right value and leave the record unchanged? | yes | hide the notice, or mark the results out of date | |
| INT-180-02 | FIX180-1 (correct results of 1.7.x withheld; shown results at most 0.0004 standard errors off): is the description in the release notes enough, without a 1.7.2 and without a notice at the published 1.7.1? | yes | add a notice to the 1.7.1 release page | |
| INT-180-03 | Light colors under a dark Windows theme; the Tab key leaves the editor of the R Console? | yes | - | |
| INT-180-04 | Export for a publication: study names, moderator, question and reasons selected at first; identifiers and notes not; no R code file without consent to export the entered numbers? | yes | other first choices | |
| INT-180-05 | Studies without events in both arms: listed with a note for risk and odds ratios, no separate confirmation; a changed moderator makes the whole result out of date? | yes | ask for a confirmation; keep the pooled result current | |
| INT-180-06 | Withhold a result when the engine warns about a second peak of the likelihood, also when the value is right? | yes | show it with a warning | |
| INT-180-07 | Installer stays private; timing and offline test not authorized? | yes | authorize one of them for the 1.8.1 candidate | |
| INT-180-08 | Direction labels of a plot follow the analysed arms, so they change sides only when the question itself is turned around (differs from row 10 of the rule for MA-027)? | yes | follow row 10 | |
| INT-180-09 | Accept that one skipped test, declared before round Q1 of 1.8.0, was added to the review list after the round? The first verdict is kept. | recorded | the round counts as not clean | |
| INT-181-01 | One shared arm name holds the rows until the user leaves one out or states, per name, for the named studies and with a reason, that it is a local label? | yes | no local labels: only leaving out a row helps | |
| INT-181-02 | Number cells without written decimals: ask only when the answer decides whether the interval is accepted? The same question is asked when one row has entries with different numbers of decimals. | yes | ask for every table with confidence limits | |
| INT-181-03 | A saved 1.8.0 result whose input is held now is marked out of date instead of only getting a notice? | yes | notice only; export stays possible | |
| INT-181-04 | Written decimals are recorded for tables up to 10,000 rows and 250,000 cells; larger tables count as "not known"? | yes | - | |
| INT-181-05 | Accept that one number in the review list of round Q2 (path length 147, now 148, because the folder of the test runner has a longer name) was corrected after the round? The first verdict STOP is kept. | recorded | the round counts as not clean; repeat Q2 (about 2.5 hours) | |
| INT-181-06 | The audit did not ask for a change of the CFA / SEM calculation. Keep the correction of NUM-7 (solutions exactly on a limit) in this corrective release? It repairs what 1.8.0 made worse. | yes | take it out: new build and new test rounds, and two more open deviations | |
| MA-035 | Time and memory limits of `tests/fixtures/v180/rules/MA-035_scale.md` | proposals | agree or change them before a run | |
| - | Matched timing and real Excel of **1.7.1** | open, separate | - | |
| NUM-3 | RMSEA confidence limits up to 3.4e-6 relative from the reference (target 1e-6); accepted for 1.7.1 only (OWN-171-11) | open deviation, two tests, never a pass | correct it in a later version | |

The audit names four NUM-7 deviations. They are two of NUM-7 and two of NUM-3. NUM-7 is corrected in 1.8.1 (see INT-181-06); 1.8.0 had made it larger than what the owner accepted
(`qualification_reconciliation_v1.8.0.md`).
