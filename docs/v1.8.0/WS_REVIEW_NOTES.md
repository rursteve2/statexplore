# Independent reviews before the build

Reviewers had not written the part they reviewed. They ran their own calculations and reproductions. Raw reports and scripts: private work folder.

| Review | State reviewed | Verdict | Outcome |
|---|---|---|---|
| Statistical core | `d8702c5c` | 1 finding P2 (P1 in part), 11 P3, 3 P4 | all corrected (`39327133`, `1cc76960`, `416c5969`); a new test repeats four data sets in five other units |
| Page, plots, texts, exports | `f32293c6` | no P1; 2 P2, 5 P3, 4 P4 | all corrected (`6c951dd6`, `50ee889e`) |
| Corrections on the CFA / SEM page, round 1 | `9e1a2096` | not mergeable: models with a nonlinear equality no longer converged | corrected before any merge |
| Same, round 2 | `9a9e7bf0` | mergeable; no P1 or P2 left | merged |

**Not reviewed a second time:** the corrections after the review of the page (`6c951dd6`, `50ee889e`), the export dialog, and the kit and runner tools. They have tests.

Accepted differences from the inspection rules in `tests/fixtures/v180/rules`: studies without events in both arms are listed with a note, without a separate confirmation (MA-009); a changed moderator makes
the whole result out of date, not only the moderator part (MA-031); the names in the question always mean the analysed arms, so the direction labels change sides only when the question itself is
turned around (MA-027, row 10).
