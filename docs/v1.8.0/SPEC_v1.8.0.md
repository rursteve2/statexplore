# StatExplore v1.8.0: meta-analysis and evidence synthesis. Implementation specification

27 December 2026. **Planning document. No feature is implemented; implementation needs a separate authorization.**

The owner approved eight design decisions (D1 to D8) on 27 December 2026. The approved handoff (private; ZIP SHA-256 `7aa71a47…336d44`) governs the design: methods, workflow, qualification and 69 acceptance checks.
This page translates it into work for this code base. It **replaces the draft of the same day** in commit `74b273e1`; section 5 lists what changed. If this page and the handoff differ, the handoff applies.
Effort and schedule: [PLAN_v1.8.0.md](PLAN_v1.8.0.md). Checks: [validation_plan_v1.8.0.csv](validation_plan_v1.8.0.csv).

## 1. Routes

| Route | Accepted | Refused or withheld, with a reason |
|---|---|---|
| Unit of analysis | one independent estimate per study and synthesis | duplicate cohorts, shared controls, several time points or reports: blocked until the user selects one or supplies a valid independent summary; unadjusted cluster designs; paired designs treated as independent; incompatible denominators or time windows; unconfirmed direction; adjusted mixed with unadjusted estimates without a recorded rationale |
| Measures | risk ratio, odds ratio, risk difference, mean difference, Hedges g | raw event rates. A published log hazard ratio or log rate ratio enters as a generic estimate |
| Generic estimates | estimate or declared positive ratio, with exactly one of SE or variance; SE from a symmetric normal interval | asymmetric, profile, bootstrap or t-based intervals; SE ≤ 0; non-finite values |
| Models | common effect (inverse variance); random effects REML with modified Knapp-Hartung; the user chooses from the research question | choice by Q, I² or p value; switching from REML to DerSimonian-Laird on failure |
| Sensitivity | DerSimonian-Laird; plain Knapp-Hartung and normal limits if prespecified; leave-one-out from 3 studies; user-defined exclusions with a reason | search for a significant subset |
| Sparse data | user must decide; 0.5 added to all four cells of an affected eligible study as a labelled sensitivity; Mantel-Haenszel common RR and OR | automatic correction; correction of studies without events, or with events only, in both arms |
| Heterogeneity | Q, df, p, I² from Q, τ², τ | the package's own I² without a separate label |
| Prediction interval | random effects without moderators, from 5 studies, t with k−2 df | common effect, fewer than 5 studies, failed convergence, moderator models |
| Subgroups | estimate per subgroup; joint modified Knapp-Hartung F test with one shared τ² | the test, with fewer than 2 studies in a subgroup or below 10 studies per coefficient; subgroup estimates that can be calculated stay, as description |
| Meta-regression | one moderator, continuous or categorical | several moderators; below 10 studies per coefficient; constant or collinear moderators. The descriptive table and plot stay |
| Small-study effects | funnel plot; Egger regression for raw or generic mean differences from 10 studies | the test for OR, RR, RD, g, sparse data, fewer than 10 studies or constant precision; automatic bias correction |
| k = 1, k = 0 | the study's own interval; refusal | pooling |
| Not in this release | – | multilevel, multivariate, network, individual participant data, screening, GRADE, automatic extraction |

## 2. Engine: what was found out by running it

The pinned engine was installed in a private test library and run offline with the bundled R 4.6.2. **These are planning checks. The 69 application checks stay NOT RUN.** Scripts: `tools/planning180/gaps.R`, `gaps.py`, `scale.R`.

| Check | Result |
|---|---|
| The handoff's own `verify_in_R.R`, which had never been run in R | **complete without a failure**: effects and variances to 1e-10; 15 pooled models (common, DL, REML for five measures), prediction limits, moderator model, Egger regression and four Mantel-Haenszel pairs to 1e-6. Limits of the script: Egger by base R `lm`; prediction limits by formula from the engine's output; Mantel-Haenszel point estimates only; weights not compared |
| Mantel-Haenszel SE and limits for RR and OR (missing reference of MA-010) | Greenland-Robins and Robins-Breslow-Greenland formulas, programmed separately in Python, agree to 1e-15 |
| Joint subgroup F test with shared τ², two and three groups (missing reference of MA-023) | separate matrix calculation in Python agrees to 4e-12. Restraint example: F 0.5361 on 1 and 10 df, equal to t² |
| Twelve leave-one-out refits | agree with the handoff to 5e-12 |
| REML search, 1,500 random sets of 3 to 8 studies | 4 sets gave an error or warning; in the 1,496 others it never stopped on a lower peak of the likelihood; 8 sets had more than one peak |

**Consequences for the program:**

1. metafor drops rows with missing values, drops redundant moderators and accepts a variance of zero, each with only a warning, and it fits a single study without one. The program must check all of this before it calls the engine. **Any engine warning withholds the result, except a fixed list of `rma.mh` messages about single studies without a finite estimate; those appear as study notes,
   after the program has checked the rows itself.**
2. metafor reports I² = 32.82 % for the restraint example, the approved definition gives 31.77 %. The program calculates I² from Q.
3. The default stopping rule of metafor leaves τ² about 1e-6 away from the solution in some cases. Fixed settings: threshold 1e-10, at most 2,000 iterations.
4. The modified Knapp-Hartung method is `test="adhoc"`. The plain method gives an interval of width zero when all effects are equal; it is then withheld.
5. **Large syntheses are slow**, because metafor builds matrices of k × k: see decision T2 (section 6). The run with 4,000 studies was stopped at its limit of 100 seconds.

   | Studies | One REML fit | Extra memory | Leave-one-out |
   |---:|---:|---:|---:|
   | 200 | 0.05 s | 28 MB | 13 s |
   | 500 | 0.4 s | 44 MB | not measured |
   | 1,000 | 2–3.5 s | 131 MB | about 1 h (estimate) |
   | 2,000 | 16 s | 337 MB | – |
   | 10,000 | about 30–50 min (estimate) | about 8 GB (estimate) | not feasible |

## 3. Dependencies and licenses

| Package | Pin | License | Windows binary, SHA-256 | Size installed | State |
|---|---|---|---|---:|---|
| metafor | 5.2-1 | GPL (>= 2) | `a245333e4fa3c548625b40cf759e7f62416b837130a02855b2ba8e32fb26cda3` | 5.9 MB | new, direct |
| metadat | 1.6-0 | GPL (>= 2) | `328cf00f640b0e789e70814b62acccff244f0bd9c04264804705dde1f4225710` | 1.1 MB | new, needed by metafor |
| mathjaxr | 2.0-0 | GPL-3 | `77da8c606e16300aa88c88b7ff037036b68f403a1e6805efcf4ec27b5427f935` | 7.8 MB | new, needed by metafor |
| pbapply | 1.7-5 | GPL (>= 2) | `80d68b04bf3327bf9bd5e7b9598813a29912ccf6493ad5216037b6e5b4ce1ada` | 0.1 MB | new, needed by metafor |
| digest | 0.6.39 | GPL (>= 2) | `f5f20228e3e75ab39b62018e9d8acfa2075c49fbbd346e9c5eb1ac3f82be4ef6` | 0.4 MB | new, compiled code |
| Matrix | 1.7-6 | GPL (>= 2), file LICENCE | – | – | present in the bundled R, unchanged |
| nlme | 3.1-171 | GPL (>= 2) | – | – | present in the bundled R, unchanged |
| lattice | 0.23-1 | GPL (>= 2) | – | – | present in the bundled R, unchanged |
| numDeriv | 2016.8-1.1 | GPL-2 | – | – | present in the bundled library, unchanged |

- Beyond these and base R nothing was loaded, and no existing pin has to change. `mathjaxr` contains a copy of MathJax with its own license file; it goes into the notices. R stays 4.6.2.
- Binaries and source packages are archived privately. CRAN rebuilt four of the five binaries on 24 December 2026, so a later download may have other bytes under the same version: **the build must use the archived files.**
- A new lock file `r/packages_v180_additions.lock.json` is added; the older lock files stay unchanged. `THIRD-PARTY-NOTICES.md` gets a row like the one for lavaan. R runs as a separate process, as today; GPL-3 parts are already present in the bundled R.
- To be done after authorization: privacy and secrets scan of the five packages, runtime inventory, replay on a computer without network.

## 4. Fit into the program

| Part | Place |
|---|---|
| Analysis | new package `src/statexplore/analysis/meta/`: schema and checks, effect derivation, engine call, moderators and sensitivity, report. Contracts through `core/registry.py` and `core/typed_result.py` |
| Page | new `extensions/ws_meta.py` with a `GUI_PAGES` entry "Meta-analysis"; one definition behind the guided and the advanced view |
| R | the existing worker, Stop and recovery; no `install.packages`, no network |
| Projects | format 6, written only when a synthesis exists; other projects keep their bytes. 1.7.x refuses a format-6 file instead of dropping content. Backup before overwriting, as today |
| Code views | the five existing views; "design" gives its reason |
| Teaching | three levels as approved. The lesson `unsupported.meta_analysis`, the glossary, the exercises of group H, the manifest, help and assistant routing change together. The refusal text stays for the routes that remain unsupported |
| Fixtures | new inputs are named `FX180-*`, as `FX170-*` before. PF130 is the last permanent id found in the records; PF131 onward is **not reserved** until PF v0.19.2 (four pending entries PF192-P01 to -P04) is built and reconciled. PF068 to PF072 stay unchanged as history |

## 5. What changed against the earlier draft

| Topic | Earlier draft | Approved |
|---|---|---|
| Default interval | plain Knapp-Hartung from 3 studies | modified Knapp-Hartung from 2, with a strong warning at 2 |
| Prediction interval | from 3 studies, k−1 df | from 5 studies, k−2 df |
| Zero cells | 0.5 added automatically | never automatic; the user decides |
| Mantel-Haenszel | also for risk difference | RR and OR |
| Rate ratio | own data type | generic input only |
| Paule-Mandel, separate τ² per subgroup, Peters' test, contours | offered | not in this release |
| Asymmetry test | several measures | mean differences only |
| Meta-regression below 10 studies per coefficient | warning | refused |
| Installer work | separate 1.8.1 proposed | in 1.8.0 as its own work package (D8) |

The teaching example changes as well: the approved example has twelve invented studies of patients restrained at least once in 30 days.

## 6. Technical choices T1 to T5 (decided)

The owner accepted all five recommendations on 27 December 2026 (OWN-180-06 to OWN-180-10). None departs from D1 to D8; T2 narrows one acceptance check.

| # | Question | Background | Decision |
|---|---|---|---|
| T1 | Mantel-Haenszel **risk ratio** and a study in which every patient of both arms has the event: keep or leave out? | The result depends on it. Fixture Z03: RR 0.730 without the study, 0.805 with it, and the SE falls from 0.091 to 0.062. The odds ratio is not affected. The handoff asks to document structural exclusions. Its R script drops such studies, but no fixture gives a target | **Leave out**, name the study and the reason, and show the result with it as a labelled comparison. Its risk ratio is exactly 1 with a variance of zero, so it pulls the ratio toward 1 and shrinks the SE |
| T2 | How many studies must be fitted? The checks name 10,000 | metafor needs an estimated 30–50 minutes and 8 GB for one fit. A faster own calculation is possible, but it would be a second engine and so a departure from D7 | **Fit up to 1,000 studies.** Import, check, table and plots work up to 10,000; above 1,000 the fit is refused with the reason. Leave-one-out asks for confirmation above 100 studies. **This limit narrows the check MA-035; approved with OWN-180-07** |
| T3 | **Risk difference or inverse-variance risk ratio** with a sampling variance of zero. RD: each arm has no events or only events, also all against none. RR: only events in both arms | Inverse variance cannot weight such a study. Correction is ruled out when both arms have no events or both have only events, and Mantel-Haenszel is approved for RR and OR only | **Pause, then exclude after the user confirms**, and say that leaving out studies with a difference of 0 can move the pooled difference away from zero. For all against none, the labelled 0.5 sensitivity stays available |
| T4 | Subgroup test when the user chose the common-effect model | The approved test has a shared τ², that is, a random-effects model | **Offer it only with random effects.** With a common effect: subgroup estimates, no test |
| T5 | How far may a rounded confidence interval be off center? | The handoff asks to disclose and review, without a limit | **Accept if rounding of the entered digits can explain it**, and show the difference; otherwise refuse |

For information, not questions: "ten studies per coefficient" is read literally, so three subgroups need 20 studies and four need 30; the message states the number. The handoff names AUD171-001 and CR-1 for group F. The other minor corrections that the owner sent to v1.8.0 earlier (PRE-R4-1 to -3, PRE-R3-5 and two test corrections) stay in the plan.
