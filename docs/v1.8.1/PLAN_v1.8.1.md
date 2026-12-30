# StatExplore 1.8.1: correction plan

30 December 2026. Input: independent audit of 1.8.0 (29 December 2026, A180-01 to A180-03 and one display follow-up). Baseline: published 1.8.0,
build `e94dbf2e511112e0f571900303e607ea3c8c30d4`. **Corrections only.** No new analysis, no new R package, project format 6 unchanged. 1.9.0 is separate work.
The candidate goes back to the independent reviewer before any publication (OWN-181-01).

## 1. Findings: reproduced, cause, correction

| Id | Reproduced on | Cause | Correction |
|---|---|---|---|
| A180-01 (P1) | frozen source and the code inside the published `StatExplore.exe` | the two arm columns were searched one after the other, never together and never inside one row | one index of all arm names over both columns, with row, study and side. Reuse on the same side, on opposite sides or inside one row holds the rows before R starts and names them |
| A180-02 (P2) | the same | a number read from a CSV keeps its value, not its written form; the check guessed the decimals from the value | the importer records the decimals written in the file. Where a file has none (Excel number cells, SPSS, projects saved by 1.8.0) the check asks, but only when the answer decides whether the interval is accepted |
| A180-03 | public evidence | the public copies are redacted, no table linked them to the originals | `evidence_crosswalk_v1.8.0.csv`, made and checked by `tools/release/evidence_crosswalk.py` |
| LAY-181-01 (P3, audit follow-up to MA-039/-040) | Windows style of the owner's PC: `equivalence_tost` at 100 %, `fa_retention` at 125 %, `fa_pca` and `mlmed_mediation` at 150 % | a form row may squeeze a number field below the width of its longest value; the automated runs use another style, which was wide enough by chance | number fields keep the width that style, font and scaling need. Every page and all analysis forms were measured again at the three scale factors: no finding |
| NUM-7 (found while reconciling the 1.8.0 evidence) | frozen 1.8.0 source, all rounds | 1.8.0 worsened an accepted deviation; lavaan lists a limit that is missed by 2e-7 as inactive, so the last steps were skipped | the solution is put on the limit and refined along it; the deviation is closed. An expected failure now fails when it grows |
| MA-043 | two builds of 1.8.0 | link time and the order of a Python set | fixed hash seed and commit time for PyInstaller |

**How names of arms are read.** Capital letters and spaces do not matter; empty names are ignored. A name such as "usual care" can be the same patients or only
a label that every study uses. The program never presumes the second: it holds the rows, and the user can state, per name and with a reason, that it is
a local label. That choice is part of the saved definition, can be undone and is written into the methods text. Inside one row a name is always one group.

**Order in which decimals are known:** stated by the user; the text in the file; confirmed by the user as complete; assumed. The basis is shown beside
the calculation, saved with the result and written into the result table and the methods text.

## 2. Saved analyses

- Old results are not changed and stay readable. Definitions of 1.8.0 keep their text and their hash.
- When a project is opened, the present input check looks at every saved result that would otherwise count as current. If it holds the analysis now, the result is
  marked out of date with the reason and cannot be exported as current.
- **What to do:** open the Check step, solve the finding (leave out a row, state the decimals, or state that a name is only local), run again.
- **Which results can be affected:** (a) analyses in which columns with arm names were assigned and one name appears on both sides; (b) published effects with
  confidence limits that were read as numbers and are not exactly in the middle. Analyses **without** assigned arm columns were never checked for shared arms and are not now:
  the reviewer's advice stands to compare the groups by hand. Files exported earlier cannot be marked.
- A project in which one of the two new choices was used opens in 1.8.0 without that synthesis: 1.8.0 lists it as unreadable and writes it back unchanged.

## 3. Planned checks of 1.8.0 that were still open

| Check | Who | What 1.8.1 does |
|---|---|---|
| MA-003 | developer | the Check step shows for published ratios what the program does with the first value ("0.693 becomes -0.3667"). A positive logarithm entered as a ratio still cannot be recognized from the numbers |
| MA-016, MA-020 | developer | tested at 1e-10 absolute, as planned, including Q and I² |
| MA-028 | developer, then owner | keyboard row tested on the real plots; a person still has to look at the plots |
| MA-031 | developer | filter, unused column, value changed and changed back, two syntheses |
| MA-032, MA-033, MA-036 | developer | run with the frozen program: kit case X181 and `tools/platform181/save_kill.py` (process ended while saving) |
| MA-035 | owner | time and memory limits are still proposals; no timing before they are agreed |
| MA-038 | developer | the older test files that changed are reviewed one by one, the ten blocked cases run from a short folder |
| MA-039, MA-040 | owner | attended Windows scaling, keyboard and Narrator |
| MA-041, MA-042 | owner | private installer; portable path covered by script; clean computer deferred |
| MA-043 | developer | cause of the two differing files of a second build |
| MA-044 | developer, reviewer | reconciliation of the 1.8.0 rounds; new rounds for the candidate |
| MA-045 | owner | acceptance |

## 4. Order of work

1. Corrections with tests that fail on 1.8.0 and pass afterwards; the reviewer's own six tests unchanged in what they demand.
2. Complete older test suite on the corrected source. Independent review of the change; corrections; review of the corrections.
3. Freeze: build, kit on the built program, testing adapter, suite of record, qualification rounds, native R controls, portable trials.
4. Independent review of the frozen candidate; records; return to the reviewer. Every failed attempt is kept.
