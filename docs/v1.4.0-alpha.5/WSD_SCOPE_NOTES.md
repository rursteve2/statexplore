# Alpha.5 workstream D: scope notes and dispositions

These notes cover teaching, reporting, Research Design, effect sizes and longitudinal time. They give the reasoned
scope decisions that the correction directive (rev1, 2026-12-03) asks for. Code and tests: branch `a5/teach`,
`tests/test_a5_teach.py`.

## 1. Mean TOST / noninferiority power planning (directive section 4, conditional requirement)

**Decision: not implemented in this release. The page does not offer it, and nothing is substituted silently.**

Reasons:

- The B annex (Milestone B draft, B-02) lists "verified mean TOST/noninferiority" as a candidate design.
  "Exact configurations conditional on reference verification". No reference campaign covers TOST or
  noninferiority *power*. PF005, PF027 and PF037 verify the TOST and noninferiority *tests* only (Reference Campaign
  Index rev5). The condition of the approved requirement is therefore not met.
- The exact method exists in the literature: the probability that both one-sided t tests reject, which is Owen's Q /
  the bivariate noncentral t (Phillips 1990). This is the method of PowerTOST. PowerTOST is not in `r/library`, and the
  directive allows no new R package. `mvtnorm` cannot evaluate the joint rejection region directly: the two test
  statistics share one numerator with correlation 1, so their correlation matrix is singular. That leaves no native or
  independent R implementation to anchor a reference to.
- An in-house implementation could be checked only against itself (two orders of numerical integration and a seeded
  Monte Carlo). By the project's standard (PDS: independent oracle, reference verification for new statistical
  features) that would be `implemented_unverified`. The directive says "do not invent an unrestricted method".

What remains available, and how it is labelled:

- **Noninferiority power for a mean difference** is the power of a one-sided t test against the shifted null. Use
  the one-sample, paired or two-group t design with the standardized effect (delta - M) / sigma and a one-sided test.
  This is the same noncentral-t calculation that PF007 / PF015 verify (signed, one-sided). The workaround is described
  here and is not added as a separate design.
- **TOST power** stays unavailable until an owner decision adopts a reference. Options: archive a PowerTOST reference
  run (as for PF007) and implement Owen's Q against it, or accept an internally cross-checked implementation labelled
  `implemented_unverified`.

**Owner decision requested:** adopt one of the two options above, or confirm the deferral.

## 2. AUD10-06: effect-size intervals required by the A annex

The separate effect-size table is built in `analysis/effect_table.py`. It is shown with every result that has typed
effects, before the result tables and without a table heading, so the frozen ATA-003 inventory is unchanged. It is
also exported as its own xlsx sheet and docx section, and in the PDF.

Each row gives:

- the definition, denominator, orientation and hypothesis;
- the interval method, level and sidedness, as recorded;
- or the reason why the interval is unavailable.

The C05 eta-squared row shows the noncentral-F interval. Its level is the level the analysis ran at, it is two-sided,
and the method is "noncentral F inversion (two-sided), lambda / (lambda + N)".

The A annex (Milestone A draft rev1, sections 3 and 7) was checked for the 13 intervals that are typed unavailable:

| Interval | A annex text | Disposition |
|---|---|---|
| omega squared (C05) | "eta²=..., omega²=... no silent truncation" (estimates only) | not required; typed unavailable with reason |
| partial / generalized eta squared (C07-C09) | "partial eta² matching hypothesis" (estimate) | not required |
| R², adjusted R², ΔR², partial R², f² (C11-C12) | estimates and definitions only | not required |
| standardized beta (C11) | "record transformation / fit identity" | not required (refit interval not reported) |
| pseudo-R² (C40-C42) | "pseudo-R² definition labeled" | not required |
| Spearman (C16) | "optional paired-row percentile/BCa CI only under validated contract" | optional; no validated contract, so unavailable |
| Kendall tau-b (C18) | "CI for tied rank correlations/partial Spearman not established" | not required |
| partial Spearman (C17) | same sentence; "no ordinary Pearson CI relabeled" | not required; the Pearson interval is never relabelled |

Section 7 requires an approved effect never to be dropped, and an unestablished optional interval to be "typed
unavailable + reason". Each of these rows meets that. None of the 13 intervals is a mandatory A-annex interval.

## 3. AUD19-04: centred polynomial time is opt-in

The Mixed page offers "Centre time at its mean in the time polynomial" (`MixedSpec.centre_time`). It is available for
numeric linear or quadratic time.

- The default stays raw time. This preserves the results and transferred-model identities of every earlier release
  (Discovery candidates are raw).
- Historical raw-polynomial results load and render unchanged. Their intervals are still withheld above the
  conditioning threshold.
- Turning centring on for a transferred model shows up as a lineage modification ("time centring"). The model is
  never shown as verified.

**Owner decision requested:** should centring become the default for new quadratic fits that are not transferred?

## 4. REQ-12: validated domain of the proportion MDE

The proportion MDE (P04 / P05) inverts the same normal-approximation power function that is used for the sample size.
It searches in the direction entered (the alternative proportion above or below p0):

1. find the first crossing on a fine grid;
2. refine it with Brent's method;
3. refuse the MDE if power falls below the target again beyond the crossing.

The declared domain of the approximation is that every group expects at least 5 events and 5 non-events, at both the
null and the MDE proportion. Outside that domain the MDE is refused with the reason. The power and the minimal n stay
as before. The value 5 is the conventional adequacy rule, not a project-specific validation.

**Owner decision requested:** confirm the threshold of 5 or set another one.
