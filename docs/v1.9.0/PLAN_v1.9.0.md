# StatExplore 1.9.0: survival, advanced counts, diagnostic accuracy. Plan and estimates

31 December 2026. **Implementation authorized by the owner on the same day** (section 7). State of the work: `tasks/todo.md`.
The approved handoff (private), decisions D1 to D8, governs the design. Base: 1.8.1, build `d0d2b185`. The 67 application checks are NOT RUN until they are exercised on a frozen build; tests during development do not count as such.

## 1. Comparison in R

| | |
|---|---|
| `verify_in_R.R` as supplied | **did not run**: stops at `library(pscl)`. Missing: **pscl 1.5.9** and **pROC 1.19.1** (current CRAN versions for R 4.6). Nothing was installed, as instructed |
| Replacement with base R 4.6.2 and survival 3.8-12 | **41 of 41 targets within tolerance**; all 10 rows of `steps.csv` too. [Values](R_comparison_base_v1.9.0.csv), script `tools/planning190/verify_base_R.R` |
| Supplied script with pscl 1.5.9 and pROC 1.19.1 (separate folder, after OWN-190-02) | **39 of 41**. Outside 1e-5: `zinb_zero0` (1.6e-5) and `zinb_zero1` (2.4e-5). Cause: pscl stops too early with the script's setting `reltol = 1e-13`; its likelihood is lower than that of the two other calculations. With `1e-16` all five values agree within 1.5e-8. The targets are right, no tolerance was changed, and the program will use the stricter setting |
| Largest differences | 2.2e-8 for count coefficients (limit 1e-5); 1.1e-16 for direct values (limit 1e-10) |
| How independent | survival values from the `survival` package; the four count models from likelihoods written again in R; paired AUC from the DeLong formula written again. pscl and pROC: next row |

**Finding: three of the supplied controls are too weak to detect a mistake.**

| Control | Problem | Proposal |
|---|---|---|
| S04 and S05, Cox ties | Efron and Breslow give the **same** coefficient (−0.030340220683) in this table, because on the only day with ties the two groups are balanced. A program with the wrong tie method would pass | second table with person 6 in group 1: Efron 0.418697654, Breslow 0.382491391 (confirmed by a separate score equation); also compare the log-likelihood, which differs already now (−10.98691 and −11.12044) |
| S03, log-rank | the statistic is almost zero (0.00145, p = 0.97); errors in the variance are hardly visible | add a table with a clear difference |
| E01, Fine-Gray | 12 persons, no separate reference | larger table, and a comparison with cmprsk |

## 2. Engines

| Part | Proposed engine | New in the package | License | Independent reference for tests only |
|---|---|---|---|---|
| Kaplan-Meier, log-rank, Cox, cumulative incidence | survival 3.8-12 | nothing, already included | LGPL (>= 2) | own Python calculations |
| Fine-Gray | survival (`finegray` + weighted Cox, robust errors) | nothing | – | cmprsk 2.2-12, GPL (>= 2), 0.1 MB |
| Start-stop, delayed entry | survival | nothing | – | own partial likelihood |
| Accelerated failure time | survival (`survreg`) | nothing | – | own likelihoods |
| ZIP, ZINB, hurdle | **pscl 1.5.9** | 3.3 MB (Windows file), about 1 % of the 358 MB portable | GPL-2 | the likelihoods of section 1 |
| Zero-truncated, without hurdle | own likelihood in R; no package in the bundle does it | a script | own | pscl hurdle, count part on the same positive values; VGAM 1.1-15 (GPL-3, 7.8 MB) |
| ROC, AUC, DeLong, bootstrap | own code; the formulas are short | a script | own | **pROC 1.19.1**, GPL (>= 3), 1.3 MB |

- pscl needs only MASS and parts of R, all included. Its last release is from January 2024; it is pinned with its hash like metafor. pROC stays out of the program. Licenses: GPL-2 and GPL-3 packages are already shipped, unmodified and in a separate R process; the notice file gets one line.
- **Packing:** new folder `r/library_v190` and `packages_v190_additions.lock.json` with SHA-256, as in 1.6 to 1.8. **Going back:** remove the folder; the older libraries stay untouched.
- CRAN now has survival 3.8-13. Stay on 3.8-12, which belongs to the bundled R.

## 3. Checks that still need a reference before the code

| Group | Missing |
|---|---|
| Survival | S02 interval and median limits; S03 second table; S05 tie table; S11 proportional hazards test, several terms; S12 strata and interaction; S13 adjusted curves with uncertainty; S14 monotone likelihood |
| Extensions | E01 weights and robust errors; E02 and E03 start-stop and delayed entry; E04 time ratios |
| Counts | C04 to C07 standard errors and intervals; C08 truncated fit; C11 and C12 refusal rules; C13 predicted distribution; C15 which comparisons are allowed |
| Accuracy | D02 and D03 intervals from a second source; AUC standard errors; D08 independent samples; D14 bootstrap |

They are written first, by an agent that does not write the code they test. Values from `survival` for the first rows are in the log of the script, but they are the product's own engine and not enough alone.

## 4. Estimates

Hours are elapsed working time of the development agents, not of people. Basis: 1.8.0 took **41 hours** from the release of 1.7.1 to its own release, qualification included; the two qualification rounds of 1.8.1 took about 7 hours. Accuracy is rough, about ± 30 %.

| Step | Content | Hours |
|---|---|---:|
| 0 | references and refusal rules, beside step 1 | 3–5 |
| 1 | **Survival**: event mapping, curves, log-rank, Cox, diagnostics, adjusted curves, cumulative incidence, cause-specific Cox | 8–12 |
| 2 | D3a Fine-Gray | 2–3 |
| 2 | D3b start-stop and delayed entry | 3–4 |
| 2 | D3c accelerated failure time | 2–3 |
| 3 | **Counts**: ZIP, ZINB, hurdle, truncated, offsets, fit checks | 5–8 |
| 4 | **Accuracy**: 2 × 2 measures, ROC / AUC, comparisons, cutoffs, prevalence, bootstrap | 5–8 |
| 5 | Shared: Assistant, teaching, five R views, exports, project format, future Bayesian fields (D7) | 4–6 |
| 6 | independent review and corrections after each group, and final review | 4–6 |
| 7 | build, kits, suite, Q1, Q2, records; computer idle | 12–16 |
| | **Longest path (step 0 runs beside)** | **45–66** |

- **No deferral of D3 is proposed.** If time becomes short, D3b is the first candidate: it changes the import check (several rows per person) and has the most ways to go wrong. That would be asked, not decided.
- Order as in D1: a group starts when the previous review has no open P0 to P2. A failed qualification with a new build adds about 8 to 15 hours.
- **Bayesian (D7):** optional fields for the kind of interval, prior and engine in the stored record; no engine, no Bayes factors, nothing recalculated. Unknown records are kept and explained, as 1.8.0 does today with newer syntheses.
- **Project format:** a new version number is needed, so that 1.8.x refuses survival results by name instead of misreading them. Backup and migration tests come before the change.

## 5. Proposed limits for time and memory (agree before the first run)

None has been measured. Median of 5 after one warm-up, idle computer; one value above 1.5 × the limit is a failure.

| Work | 1,000 rows | 10,000 | 100,000 | Extra memory at 100,000 |
|---|---:|---:|---:|---:|
| Survival curve and log-rank | 2 s | 3 s | 10 s | 500 MB |
| Cox, 5 predictors, with diagnostics | 3 s | 8 s | 60 s | 1 GB |
| Fine-Gray | 5 s | 30 s | refused above an agreed size | – |
| ZINB or NB2 hurdle, 3 predictors | 5 s | 20 s | 180 s | 1 GB |
| ROC with DeLong | 2 s | 3 s | 10 s | 500 MB |
| Bootstrap, 2,000 samples | 20 s | 120 s | asks first | 500 MB |
| Stop, until the job has ended | 3 s | 3 s | 3 s | back to the start + 50 MB |

One million rows: import and selection as today; fits refused with a reason unless measured otherwise.

## 6. Windows schedule

| When | What | Owner |
|---|---|---|
| now | 1.8.1: attended checks (2 h) and the idle memory repeat (1.5 h) | yes; idle |
| after each group | tests, offscreen | no |
| before the freeze | scaling at 100, 125, 150 %, keyboard, Narrator on the new pages | about 1.5 h |
| frozen build | suite, kit, Q1, Q2: overnight, **at least 13 GB free commit** (emulator and browsers closed) | start only |
| after it | real Excel, timing with the agreed limits | 1 h + one night |

Windows 10, one display. Clean computer and private installer stay deferred and are never a pass.

## 7. Decisions needed

**Decided on 31 December 2026:** the owner accepted the recommendations for OWN-190-01 to -06. Work runs in parallel with the open points of 1.8.1. OWN-190-07 had no recommendation and is not decided here.
**Decided on 1 January 2027:** OWN-190-07: 1.9.0 may be published without another question when every check is green. The owner also accepted 1.8.1 (MA-045), NUM-3 for
1.8.1, and the two known limits of the time-ratio models for 1.9.0 (`reviews_v1.9.0.md`, round 4). On the same day the owner accepted NUM-3 for 1.9.0 too: the two tests stay open deviations and are never counted as passes.
For 1.8.1 the owner accepted the recommendations too: MA-003, 033, 038 and 043 accepted within scope, MA-044 stays open. NUM-3 and the formal acceptance (MA-045) had no recommendation and stay open.

| Id | Question | Recommendation |
|---|---|---|
| OWN-190-01 | Start the implementation of 1.9.0? | yes, after the decision on 1.8.1 (MA-045), or in parallel if you accept that a late finding in 1.8.1 is corrected in 1.9.0 |
| OWN-190-02 | May pscl, pROC and cmprsk be installed in a **separate folder on E:** (not in R, not in StatExplore)? Without it the supplied script cannot run | yes |
| OWN-190-03 | Engines of section 2: pscl in the program, pROC and cmprsk for tests only | yes |
| OWN-190-04 | Second table for ties, stronger log-rank table | yes |
| OWN-190-05 | All three D3 extensions in this release | yes, in the order of section 4 |
| OWN-190-06 | Limits of section 5 | agree or change |
| OWN-190-07 | May 1.9.0 be published when all checks are green, as for earlier releases? | your decision; the handoff reserves it |

Not reviewed independently yet.
