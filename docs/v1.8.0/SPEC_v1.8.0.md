# StatExplore v1.8.0: meta-analysis. Draft specification

27 December 2026. **Status: DRAFT FOR OWNER APPROVAL. Nothing in this document is implemented.** OWN-171-04 holds the feature work until the
owner releases it. The open choices are in section 12; the effort is in [PLAN_v1.8.0.md](PLAN_v1.8.0.md). A default marked (C*n*) depends on choice *n*.

## 1. What the user can do

Enter or import one row per study result, check it, pool it, see how much the studies differ, test how much the answer depends on single choices, and
export a report that can be reproduced offline.

**In scope:** independent two-arm studies, and ready-made effect estimates with standard errors.
**Not in scope, refused by name, never fitted in a reduced form:** network meta-analysis; dependent effects (multilevel, multivariate, robust variance);
individual participant data; diagnostic accuracy (v1.9.0); survival curves reconstructed from figures; Bayesian models; selection models. A published hazard ratio
can be entered as a generic estimate on the log scale.

## 2. Workflow

| Step | The user | The program |
|---|---|---|
| 1 Question | names the outcome, group 1 (intervention), group 2 (comparator), and whether a higher value is better or worse | writes the direction in words: "below 1 favors the intervention" |
| 2 Data | imports a table, or types it, and assigns columns | keeps the source unchanged; checks every row (section 4) |
| 3 Independence | gives a study id and, if known, a cohort id and a control-group id | flags repeated cohorts, shared controls and several rows of one study (section 5) |
| 4 Measure | picks a measure that fits the data type | shows effect and standard error per study before pooling |
| 5 Model | picks common effect or random effects, with the reason in plain words | runs the generated R script |
| 6 Results | reads the pooled effect, heterogeneity, prediction interval and forest plot | adds the limits that apply to this analysis |
| 7 Sensitivity | leave-one-out, other methods, subgroups, meta-regression, small-study effects | labels each as planned or exploratory, as the user states |
| 8 Export | report, plots, R code, data | includes exclusions, corrections and version labels |

## 3. Data types, measures, direction and units

Group 1 is always the intervention; every effect is group 1 relative to, or minus, group 2.

| Data per arm | Measures | Analysis scale | Shown as |
|---|---|---|---|
| events, patients | risk ratio, odds ratio, risk difference | log, log, natural | ratio, ratio, difference (also per 100 patients) |
| events, person-time | incidence rate ratio (C1) | log | ratio |
| mean, SD, n | mean difference; Hedges g | natural | outcome unit; SD units |
| effect and standard error | generic | stated by the user: natural or log | back-transformed only when the user says the values are logs |

- **Hedges g** uses the pooled SD and the exact correction J = Γ(df/2) / (√(df/2) Γ((df−1)/2)). The variance formula is metafor's `vtype="LS"`, printed with the result.
- **Mean difference:** variance SD₁²/n₁ + SD₂²/n₂ (not pooled). It needs one unit for all studies. A unit column is required as soon as the data contain more than one unit; different units block pooling. The program
  does not convert units. It offers Hedges g and says that g measures something else.
- **Generic estimates:** the standard error may be calculated from a confidence interval with a stated level. The interval must be symmetric on the analysis scale
  (tolerance: the rounding of the entered digits); otherwise the row is refused with the reason. SE = width / (2 × quantile), with the normal quantile by default; for intervals based on t the user enters the df,
  because the normal quantile would then overstate the SE. If the user states that the values are ratios on the natural scale, a standard error alone is refused with the instruction to enter logs, or the ratio with its
  interval. The program cannot detect ratios wrongly declared as logs: it shows the back-transformed values and asks the user to confirm them.
- **Reversed direction:** the user can mark a study whose scale runs the other way. The program multiplies a mean-based effect by −1 and shows that it did. It never
  detects or corrects a direction silently. For events it asks for the complementary event instead, because the risk ratio of an event is not the inverse of the risk ratio of its complement.
- SE and SD are easily confused: a warning appears when the SD of one study is less than a fifth of the median SD in the same unit.

## 4. Row checks

| Condition | Result |
|---|---|
| events > patients, negative count, n < 1 (n < 2 for means), SD < 0, person-time ≤ 0, SE ≤ 0, non-integer count | the row blocks the analysis and is named |
| SD = 0 in both arms | block: no standard error |
| missing value in a needed field | the row is "not estimable" and stays visible; it is excluded only after the user confirms. No imputation of SDs or counts (C9) |
| one arm with zero events, or with events in all patients | allowed; handling in section 6 |
| zero events in both arms | shown as "no information for a ratio" and kept in the forest plot table; not pooled for RR, OR and rate ratio. Pooled for the risk difference |
| events in all patients of both arms | no information for the odds ratio; not pooled for OR and RR; pooled for the risk difference |
| the same study id in more than one row | block until resolved (section 5) |
| fewer than 2 usable studies | the effect of the single study is shown; no pooling, Q, τ², I² or prediction interval |

The report states how many rows were entered, not estimable, excluded by the user, and pooled.

## 5. Independence

The pooling models of this release assume independent estimates. Before pooling, the program looks for:

| Signal | Rule |
|---|---|
| the same cohort id in several studies | block |
| the same control-group id in several rows | block |
| several rows with the same study id | block |
| no ids, but identical arm data in two rows (same counts, or same mean, SD and n) | flag; the user must confirm that the studies are different |

To resolve a block, the user can keep one row (with a reason), or combine arms into one comparison (counts are added; means and SDs are combined by the exact
two-group formula). Splitting a shared control group is not offered in this release: it leaves the estimates correlated (C8). The program cannot find an overlap that the ids
and data do not show, and says so.

## 6. Methods and decision table

Engine: `metafor`. Every argument that decides a result is passed explicitly and recorded, so a change of a package default cannot change results.

| Topic | Default | Alternatives | Minimum data | Uncertainty | Refused |
|---|---|---|---|---|---|
| Common effect | inverse variance (`rma.uni`, `method="EE"`) | Mantel-Haenszel for counts (`rma.mh`), without a correction in the pooling | 2 studies | normal, 95 % (level selectable) | Mantel-Haenszel for means and generic data, and with meta-regression |
| Random effects | REML | Paule-Mandel, DerSimonian-Laird | 2 studies, with a warning below 5 | Hartung-Knapp with t on k−1 df from 3 studies; Wald interval always shown beside it (C2) | an automatic switch between common and random effects on the basis of Q or I² |
| Two studies, random effects | Wald interval, marked "not reliable" | Hartung-Knapp on request (1 df, very wide) | 2 | – | – |
| Hartung-Knapp narrower than Wald | shown, with a flag naming both intervals | the "never narrower" version (`test="adhoc"`) on request | 3 | – | silent switching |
| Heterogeneity | Q with df and p; τ² and τ; I², with its formula named | Q-profile interval for τ² | 2; interval from 3 | Q-profile | verdict labels such as "low" or "high" |
| Prediction interval | shown with random effects: μ ± t(k−1) √(τ² + SE²), with the SE of the main interval. The t distribution with k−1 df is set explicitly, also with a Wald interval; other programs may use k−2 | – | 3 studies; warning below 10 (C3) | assumes normally distributed true effects, and says so | with common effect; with fewer than 3 studies |
| Subgroups | one model with the subgroup as moderator and one common τ² | separate τ² per subgroup, from 3 studies each. With Mantel-Haenszel: separate pooling per subgroup, no moderator model | 2 subgroups with 2 studies each; warning below 5 each | test of the difference between subgroups | comparing two subgroup p values as a test |
| Meta-regression | mixed effects, REML, Hartung-Knapp | – | k − p ≥ 2; warning below 10 studies per coefficient (C4) | t on k−p df; residual τ²; R² with a warning that it is unstable | moderators with missing values unless the user confirms the reduced set; collinear moderators |
| Leave-one-out | the main model refitted k times | – | 4 studies with random effects (each refit needs 3), 3 with a common effect | same method as the main model | an automatic label "outlier" |
| Small-study effects | contour-enhanced funnel plot; regression test (Egger, `regtest(model="lm")`) | for OR: Peters' test (1/n as predictor, weights 1/(1/events + 1/non-events), fitted explicitly); for g: a predictor based on sample size only | plot from 3; **test from 10** (C5) | – | the test for fewer than 10 studies, and for the risk difference; for RR and rate ratio it carries a warning that effect and SE are correlated; the phrase "publication bias is present" as a conclusion |
| Trim and fill | not offered in this release (C6) | – | – | – | – |

**I².** metafor reports I² from τ² and a typical sampling variance. For REML this differs from (Q − df)/Q; the two agree for DerSimonian-Laird. For a common-effect model metafor uses (Q − df)/Q. The result names the
formula, because other programs may show the other value.

**Zero cells.** With inverse variance, 0.5 is added to all four cells of a study that has a zero cell, and of no other study (`add=1/2, to="only0"`). For the rate ratio, 0.5 is added to both event counts of such a study. With Mantel-Haenszel
no correction enters the pooling; the corrected value is used only to draw that study. When any study has a zero cell, or the event risk in either pooled arm is below 1 %, the program recommends
Mantel-Haenszel and shows both. Mantel-Haenszel is a common-effect analysis: when random effects are chosen, it is shown as a sensitivity analysis and does not replace the chosen model.
If the numerator or the denominator of a Mantel-Haenszel ratio is zero (for example, no events in one arm across all studies), the ratio is not estimable and the program says so.
Peto's method and the exact logistic model are not offered in this release (C7).

**Risk difference.** Studies without events in both arms carry information and are kept. For such data Mantel-Haenszel is the main common-effect result, and the inverse-variance result
carries a warning: adding 0.5 gives a study without events and with unequal arms a false difference (0/30 against 0/300: +0.0145). The arguments of `rma.mh` that decide this
(`drop00`, pairs of `add` and `to`) are set per measure. They must be confirmed against the pinned metafor version before the first comparison; the online manual already describes a newer version.

**Percent weights** are shown for every study, and the model they belong to is named.

## 7. Results that are withheld

A value that cannot be calculated or trusted is left empty with its reason, never replaced: τ² that does not converge (the program names Paule-Mandel as the alternative and does not switch);
fits with a singular moderator matrix; a Hartung-Knapp interval when the residual variation is zero, for example with identical effects (it would have no width; the Wald interval is shown); any result after a changed row (marked stale until refitted, as elsewhere in StatExplore).

## 8. Displays, teaching, exports, storage

- **Forest plot:** study, group data, effect with interval, weight, pooled diamond, prediction interval as a separate bar, subgroup blocks. Ratio measures on a log axis with ticks at
  ratios. The direction is written under the axis. Studies without information stay in the table with the text "no events". Intervals cut by the axis end in an arrow. Long lists (over 40 studies) go over several pages;
  nothing is shrunk below 7 pt. Colors are never the only signal.
- **Funnel plot:** effect against standard error (reversed axis), contours at p = 0.10, 0.05, 0.01 around no effect, with a note that asymmetry has several causes.
- **Teaching at the three existing levels.** Basic: a pooled result is a weighted average, and more weight means more precision. Intermediate: common against random effects, why I² is not
  the size of the differences, prediction against confidence interval. Advanced: estimators of τ², Hartung-Knapp, sparse events, limits of asymmetry tests. One simulation (the next free SIM id): drag τ² and the number of studies,
  and watch how often each interval contains the true mean.
- **Five R views** (the existing ones): complete, educational (short metafor code, equivalent within the stated tolerance), visualization (forest and funnel), sensitivity (leave-one-out and the other estimators),
  design (states that this is not a design calculation).
- **Exports:** Word, HTML, Excel and CSV tables; PNG, SVG and PDF plots; the exact R script with data. Each names the version, the model, the number of rows in each category, corrections and exclusions.
- **Project files:** meta-analyses are stored in the project. A project without a meta-analysis keeps its present format, so older versions still open it. A project with one gets the next format number, and
  older versions refuse it instead of dropping the content (the rule used for CFA/SEM in 1.7.0). The study table is stored with its source hash.

## 9. Teaching example (synthetic): restraint reduction

Six invented studies of a staff training program on hospital wards. Two outcomes that are easily confused:

| | Patients restrained at least once | Restraint events per 1,000 patient-days |
|---|---|---|
| Data | patients restrained / patients | events / patient-days |
| Measure | risk ratio | rate ratio |
| Question | "Does a patient have a lower risk of being restrained at all?" | "Are there fewer restraints on the ward?" |

One patient can be restrained ten times. That is one patient and ten events. Training that prevents repeated restraints can lower the rate and leave the risk unchanged; the
example is built so that this happens. When events exceed patients the row is refused with this explanation. Smaller event counts cannot be recognized, so the user must
confirm that the column counts patients, not events.
The standard error of a rate ratio, √(1/e₁ + 1/e₂), assumes independent events. Repeated restraints of the same patient break this, and the interval is then too narrow. The program
says so, and recommends the generic route with the standard error reported by the study when it allowed for repeated events. All data carry the label "synthetic".

## 10. Independent reference cases and refusal tests

Planned values, calculated from first principles by `tools/planning180/refcases.py` (standard library and scipy; no StatExplore, no R). **They are planning examples. No product test has been run.**
Tolerances, fixed now: closed-form values 1e-10 relative, or 1e-12 absolute where the target is zero (full-precision values will be in the reference file; the table is rounded); REML and Paule-Mandel τ² 1e-6 absolute, and values derived from them 1e-6.

| Case | Input | Expected |
|---|---|---|
| R1 equal precision | 0.2 and 0.6, SE 0.1 each | common effect 0.4, SE 0.0707106781, Q 8 on 1 df, p 0.0046777, (Q−df)/Q 0.875; τ² 0.07 (all three estimators), random effects 0.4, SE 0.2, Wald interval 0.0080 to 0.7920; Hartung-Knapp interval −2.141 to 2.941; no prediction interval |
| R2 no effect | −0.1, 0, 0.1, SE 0.1 | common effect 0, SE 0.0577350269, Q 2 on 2 df, τ² 0; Hartung-Knapp and prediction interval both ±0.248414 |
| R3 one study | 0.3, SE 0.1 | the study's own interval 0.104004 to 0.495996; no pooling, Q, τ², I², prediction interval |
| R4 reversed | R1 with the sign changed | exact mirror image of R1: same SE, Q and τ² |
| R5 unequal precision | 0.10, 0.30, 0.35, 0.65, 0.80; SE 0.10, 0.15, 0.20, 0.12, 0.25 | common effect 0.3531822145, SE 0.0626360768, Q 15.84852998; τ² DL 0.0638631884, REML 0.0538798119, PM 0.0510027991; REML mean 0.4089446372, I² 71.421 % (REML) and 74.761 % (DL), Hartung-Knapp interval 0.064702 to 0.753187, prediction interval −0.321701 to 1.13959 |
| R6 one 2×2 table | 12/100 and 20/100 | log RR −0.5108256238 (SE 0.3366501646); log OR −0.6061358036 (0.3964807305); RD −0.08 (0.0515363949) |
| R7 sparse events | 0/50 v 3/50; 2/60 v 5/58; 1/40 v 0/40; 0/30 v 0/30 | Mantel-Haenszel OR 0.3533190578, RR 0.3668763103, no correction; fourth study contributes nothing to either ratio |
| R8 means | 10.0 (SD 4.0, n 25) and 12.0 (SD 5.0, n 30) | MD −2, SE 1.21380943; d −0.4372221519; J 0.9857707134; g −0.4310007926; variance 0.0750220759 |
| R9 rates | 30 events in 1,500 days, 60 in 1,450 | log rate ratio −0.7270487322 (SE 0.2236067977) |

To be added before the first comparison: subgroups, meta-regression, Q-profile interval, regression test, funnel contours, and a check against a published worked example. These references are written before
the application code, by someone who does not write that code, as for v1.7.0.

**Refusal tests (each must give its named reason and start no R fit):** one study; duplicated cohort; shared control group; two rows of one study; different units with mean difference; unit
missing; events above patients; SE of zero; effect declared as a natural-scale ratio with a standard error only; identical effects with Hartung-Knapp; asymmetric interval; fewer than 10 studies for the asymmetry test; fewer than 3 for the prediction
interval; no events in a whole arm (ratios); meta-regression with fewer than 2 residual df; Mantel-Haenszel with moderators; asymmetry test for the risk difference; network, multilevel, multivariate and diagnostic data.
**Identity tests:** row order does not matter; swapping the groups inverts ratios and changes signs exactly (OR, RR, rate ratio, RD, MD, g and the Mantel-Haenszel estimates); with the complementary event OR inverts and RD changes sign, but RR does not invert; changing the unit scales MD and leaves g unchanged.

## 11. Offline dependencies

`metafor` 5.2-1 is current on CRAN for R 4.6, the bundled R series (4.6.2). It needs four packages that StatExplore does not bundle: `metadat` 1.6-0, `mathjaxr` 2.0-0, `pbapply` 1.7-5, `digest` 0.6.39 (compiled).
`Matrix` and `nlme` ship with R, `numDeriv` is bundled. All five are GPL-family licenses (`mathjaxr`: GPL-3), listed in the third-party notices as for the present packages.
The `meta` package is not needed; it would add many more. Pinned Windows binaries are archived with SHA-256, and nothing is downloaded at run time. **Not yet done:** no package was downloaded or loaded for this draft.

## 12. Choices for the owner

| # | Choice | Recommendation |
|---|---|---|
| C1 | Add the incidence rate ratio to the five proposed measures? | **Yes.** The requested restraint example needs events per patient-day; without it that half of the example would be only a generic estimate |
| C2 | Default interval for random effects | **Hartung-Knapp from 3 studies, with the Wald interval beside it.** The alternative, Wald only, is usually too narrow with few studies |
| C3 | Prediction interval from 3 studies with a warning below 10, or only from 10? | **From 3, with the warning** |
| C4 | Meta-regression with fewer than 10 studies per coefficient: warn or refuse? | **Warn**; refuse only below 2 residual df |
| C5 | Asymmetry test with fewer than 10 studies: refuse? | **Refuse**, and show the plot |
| C6 | Trim and fill | **Leave out**: its adjusted estimate is easily read as a corrected result |
| C7 | Peto's method and exact models for very rare events | **Leave out of 1.8.0**; decide after use |
| C8 | Splitting a shared control group | **Leave out**; combining arms is offered |
| C9 | Calculating missing SDs from other studies | **Leave out**; calculating an SE from a reported interval is in |
| C10 | Network and dependent-effects models | **Separate decision after 1.8.0**, as the approved plan says. If one is taken up, dependent effects first: that need appears as soon as studies report several outcomes |
| C11 | Mediation with latent cluster means, noted in the 1.6.0 records as "deferred to v1.8" | **Move out of 1.8.0**; it has nothing to do with meta-analysis |
| C12 | Platform checks and installer in the same release, or a separate 1.8.x step? | See [PLAN_v1.8.0.md](PLAN_v1.8.0.md), section 4 |
