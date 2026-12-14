# PF110 MC calibration protocol (predeclared 2026-12-14, before any run)

Tier MC of CONTRACTS.md 0.1 with the predeclared multiplicity rule; delta = 0.01 (A family). Coverage criterion
|c_hat - 0.95| <= 3 sqrt(0.95 * 0.05 / R) (R = 2000: 0.0146); an isolated check in (3, 4] MCSE is REVIEW_REQUIRED, beyond
4 MCSE or two failing checks in one route FAIL. No rerun with a new seed.

| Id | Route | DGP | R | Seeds | Production code exercised |
|---|---|---|---|---|---|
| MC-A07-EX20 / EX50 | A07.ba.ci_loa.exact | d ~ N(0.5, 1), n = 20 / 50; truth lower = 0.5 - z, upper = 0.5 + z (z = qnorm(0.975)) | 2000 | set.seed(160701 / 160702, "L'Ecuyer-CMRG") | `sx_ag_ba(d, 0.95, 0.95, "exact")` from analysis/agreement_r.py AGREE_R (sourced verbatim) |
| MC-A07-AP20 / AP50 | A07.ba.ci_loa.approx | same draws | 2000 | same | `sx_ag_ba(..., "approximate")` (informational: the approximate interval is known to under-cover at small n; not a gate) |
| MC-A05-A1 | A05 ICC(A,1) approximate CI | n = 30 subjects, k = 4 raters; y = mu + s_i + r_j + e_ij, s ~ N(0, 4), r ~ N(0, 0.25) redrawn per replicate, e ~ N(0, 1); truth 4 / 5.25 | 2000 | 160501 | `sx_ag_ms` + `sx_ag_icc_form(.., "twoway", "agreement", "single", 0.95)` |
| MC-A05-C1 | A05 ICC(C,1) exact CI | same draws; truth 4 / 5 | 2000 | 160501 | idem, consistency |
| MC-A06-PILOT | A06 crossed ICC_vc(A,1) parametric bootstrap | 40 subjects, 5 raters, each subject rated by a random 2-5 of the raters; s ~ N(0, 2.25), r ~ N(0, 0.49), e ~ N(0, 1); truth 2.25 / 3.74 | 200 (PILOT) | 160601 + replicate | the application route `agree_icc_vc` through the R worker, B = 200 |
| MC-A08-PILOT | A08 true_varies cluster bootstrap (upper limit) | 24 subjects, 1-4 paired replicates; d_ij = 1 + b_i + w_ij, b ~ N(0, 0.64), w ~ N(0, 0.98); truth upper = 1 + z sqrt(1.62) | 200 (PILOT) | 160801 + replicate | the application route `agree_ba_repeated`, B = 300 |

The two PILOT campaigns (R = 200) are below the binding R = 2000 because each replicate refits lme4 B times; their
coverage is reported with its own MCSE (sqrt(0.95 * 0.05 / 200) = 0.0154) and is NOT a gate. The binding A06 / A08
campaigns (R = 2000) are handed to the PF campaign run (workstream K); per OWN-160-09 A06 unbalanced ships only after
its calibration passes, otherwise as the typed refusal with the failed evidence.

## Amendment 1 (predeclared 2026-12-14, after the closed-form campaigns and before any pilot / full A06-A08 run)

A three-replicate timing check showed about 1-3 s per replicate, so the binding campaigns are run as well:

| Id | Same DGP / route / B as | R | Seeds (numpy default_rng) |
|---|---|---|---|
| MC-A06-FULL | MC-A06-PILOT | 2000 | 1606001 + replicate |
| MC-A08-FULL | MC-A08-PILOT | 2000 | 1608001 + replicate |

Criterion: the coverage rule above with R = number of replicates whose interval was reported; withheld intervals are
counted and listed (more than 5 % withheld is itself a FAIL of the route's interval). Gate per OWN-160-09.
