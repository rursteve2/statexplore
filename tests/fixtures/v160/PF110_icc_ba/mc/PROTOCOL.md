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

## Amendment 2 — MC-A08-MOVER (OWN-160-16; predeclared 2026-12-15 by the integration workstream, committed BEFORE the production MOVER code and before any run)

Owner decision OWN-160-16: MC-A08-FULL failed (cluster-bootstrap percentile, upper limit coverage 0.8900, z = -12.3);
implement a MOVER interval (Zou 2013) with a new predeclared calibration; ship it if it passes, otherwise ship the A08
point estimates with the interval withheld behind a typed flag.

**Interval pinned (route A08.ba.repeated.true_varies, production option `interval = "mover"`).** Reference: G. Y. Zou
(2013), "Confidence interval estimation for the Bland-Altman limits of agreement with multiple observations per
individual", Statistical Methods in Medical Research 22(6), 630-642 (MOVER: method of variance estimates recovery,
Zou & Donner 2008, Statistics in Medicine 27, 1693-1702; variance sum as Graybill & Wang 1980). The MOVER is applied to
the UNCHANGED Bland & Altman (2007) point estimates of the route (no change of estimand or point estimator):
- data: paired differences d_ij = B - A, subjects i = 1..n with m_i >= 1 pairs, N = sum m_i; MSB, MSW of the one-way
  ANOVA of d on subject; lambda = (N^2 - sum m_i^2) / ((n - 1) N); s2_b = (MSB - MSW) / lambda;
  bias = mean of all N differences; sigma2 = max(s2_b, 0) + MSW; z = qnorm((1 + loa_level) / 2); alpha = 1 - conf.
- bias interval: bias -/+ qt(1 - alpha/2, n - 1) * SE, SE^2 = max(s2_b, 0) * sum m_i^2 / N^2 + MSW / N
  (variance of the overall mean under the one-way random model; = s2_subject-means / n when balanced).
- sigma2 interval, s2_b >= 0: sigma2 = theta1 + theta2, theta1 = MSB / lambda (df n - 1), theta2 = (1 - 1/lambda) MSW
  (df N - n); l = sigma2 - sqrt([theta1 (1 - (n-1)/qchisq(1 - alpha/2, n-1))]^2 + [theta2 (1 - (N-n)/qchisq(1 - alpha/2, N-n))]^2),
  u = sigma2 + sqrt([theta1 ((n-1)/qchisq(alpha/2, n-1) - 1)]^2 + [theta2 ((N-n)/qchisq(alpha/2, N-n) - 1)]^2).
  s2_b < 0 (boundary, flagged a08.ba.negative_component): sigma2 = MSW, exact chi-square interval
  [(N-n) MSW / qchisq(1 - alpha/2, N-n), (N-n) MSW / qchisq(alpha/2, N-n)].
  l_s = sqrt(max(l, 0)), u_s = sqrt(u), s = sqrt(sigma2).
- upper limit U = bias + z s: [U - sqrt((bias - l_b)^2 + z^2 (s - l_s)^2), U + sqrt((u_b - bias)^2 + z^2 (u_s - s)^2)];
  lower limit L = bias - z s: [L - sqrt((bias - l_b)^2 + z^2 (u_s - s)^2), L + sqrt((u_b - bias)^2 + z^2 (s - l_s)^2)];
  (l_b, u_b) the bias interval. This is Zou's (2013) MOVER construction; in balanced designs the components are exactly
  Zou's (s2 of subject means with df n - 1, (1 - 1/m) MSW with df N - n). With unequal m_i, MSB is treated as
  approximately (n - 1)-df chi-square (Satterthwaite-type approximation); declared as such in the output.
- undefined (withheld with a typed flag, never a fallback): N - n < 1 (no replicate) or lambda < 1.

**Calibration MC-A08-MOVER (binding).** Design IDENTICAL to MC-A08-FULL: 24 subjects, m_i ~ integers(1, 5) paired
replicates, a_ij ~ N(50, 5^2), d_ij = 1 + b_i + w_ij, b ~ N(0, 0.64), w ~ N(0, 0.98); numpy default_rng(1608001 +
replicate) with the same draw order (driver `mc_mover.py`, data generation copied verbatim from `mc_pilot.py`);
R = 2000; the application route `agree_ba_repeated` through the R worker with method true_varies, paired, future target
single, loa_level 0.95, conf 0.95, interval mover. Truth: upper = 1 + z sqrt(1.62), lower = 1 - z sqrt(1.62), bias 1.
- Gated checks (2): coverage of the UPPER limit interval (the MC-A08-FULL check) and of the LOWER limit interval.
  Criterion as for A06: |c_hat - 0.95| <= 3 sqrt(0.95 * 0.05 / R') with R' = replicates with a reported interval
  (R' = 2000: 0.0146). PASS = both checks within 3 MCSE and at most 5 % of the intervals withheld. Anything else
  (including an isolated check in (3, 4] MCSE) is NOT a pass for the shipping decision of OWN-160-16.
- Informational (not gated): bias-interval coverage, mean interval widths, non-coverage below / above.
- No rerun with a new seed, no change of the interval after the run. Resumable: the driver appends one row per
  replicate (flushed) and skips replicates already in the output; at most one R worker. Raw output
  `full_a08_mover.csv` and log `mc_full_a08_mover.log` are committed next to this file.
- Decision: PASS -> `interval = "mover"` is the default A08 interval; the cluster-bootstrap percentile interval stays
  selectable only with a visible "not calibrated (MC-A08-FULL 0.890)" flag. FAIL -> A08 ships the point estimates with
  the interval withheld behind a typed flag (stable id, reason, alternative); lesson / education code / status updated.
- The MOVER is calibrated only for true_varies (the route of MC-A08-FULL): true_constant and lmm do not get it.
