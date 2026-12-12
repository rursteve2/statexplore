# V15-PF15 — concise educational R routes (provisional fixture id, handoff 09)

Purpose: every concise "Your analysis in R" route, exact and illustrative outputs, run in an ordinary fresh R process,
with non-syntactic and Unicode variable names. Adverse: code injection, wrong project, missing input, incorrect levels.

## Data (synthetic, seeded; generator `tests/v150_rcode_data.py`)
| set | seed | rows | columns (role) |
|---|---|---|---|
| basic | 1501 | 90 | `score (pre)` (continuous, 2 NA), `score_post`, `grp:a` (2 groups: control / therapy é), `Größe` (3 groups), `log(x)` (continuous, 1 NA; a NAME, never the expression), ``back`tick`` (continuous), `event` (binary text), `rating` (1..4, declared ordinal), `travel` (3 unordered), `days` (exposure), `falls` / `nb_count` (counts, declared continuous), `cost` (positive), `b1`..`b3` (matched yes/no), `say "hi"` (continuous) |
| long | 1502 | 160 | `patient id` (40 participants), `time` 0..3, `arm` (between), `pain`, `high_pain` (binary), `comfort` (ordinal), `cond` (A..D within) |
| survey | 1503 | 240 | `stratum` (4), `psu` (24, nested), `wt`, `age`, `sex`, `bmi`, `obese`, `rw1`..`rw8` (JK1 replicate weights) |

## Cases (`cases.json`)
Each case names the production route (builder key / mixed spec / survey analysis), its inputs, and the compared
outputs as `[probe, app table (prefix), column, row, R expression evaluated after the educational script]`.

## Oracles and procedure
1. Oracle A = the application's typed result (production R worker script).
2. Oracle B = the exported educational script `analysis.R` run in a FRESH `Rscript --vanilla` process whose working
   directory is the consented export folder (relative `analysis_data.csv`), with only the pinned package library on
   `.libPaths()`. The script uses standard R / CRAN functions (t.test, lm, glm, afex, emmeans, lme4, survey, ...), not
   the app's builder code, so A and B are two different code paths over the same recorded specification.
3. Pass = exit status 0 and every compared value within the case's relative tolerance.

## Tolerance rule
- closed-form / identical-algorithm outputs: relative 1e-9 (double-precision agreement; observed ~1e-14);
- iterative optimizers (glm IRLS 1e-8, clm / lmer / glmer / nlme 1e-6 .. 1e-5, multinom 1e-5, repeated-measures
  centred refits 1e-7): the optimizer's own convergence criterion, never widened after a failure;
- absolute floor 1e-12.
Tolerances were declared in `cases.json` before comparison; a failing case is fixed in the generator (e.g. C45: the
Pearson dispersion convention) or reported, never widened.
