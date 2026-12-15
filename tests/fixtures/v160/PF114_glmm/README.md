# PF114 - GLMM expansion and diagnostics (v1.6.0, workstream E)

Synthetic data (`generate.py`, seed 114001): Poisson / NB2 random intercept with exposure offset, Gamma random
intercept, Poisson / NB2 random intercept + slope, binary probit / cloglog, events/trials, binary logit RI + RS,
ordinal (4 categories), a completely separated binary set and Poisson data for the NB2 theta -> infinity boundary.

| File | Produced by | Role |
|---|---|---|
| `expected.json` | expected.py + glmm_oracle.py | independent numpy/scipy optimisation of (a) the integrated likelihood by adaptive Gauss-Hermite (Q = 30 per dimension; Q = 60 node check) and (b) the lme4/PIRLS Laplace approximation (expected-information Hessian) |
| `reference_r.json` | reference.R | native lme4 / glmer.nb / GLMMadaptive / ordinal fits, and glmmTMB (oracle library only; exact-Hessian Laplace) |

Pre-app findings (oracle vs native, recorded before any app run):
- Poisson / binomial (logit, probit, cloglog, trials) Laplace and AGHQ: oracle = lme4 within 2e-8 log-lik.
- NB2 RI: Laplace oracle = glmer.nb within 4e-6; AGHQ oracle = GLMMadaptive within 1.5e-6.
- Gamma RI Laplace: lme4's logLik (-490.562) is NOT the Laplace likelihood (independent -492.723, glmmTMB -492.668)
  although its fixed effects equal the Laplace optimum -> route L05.glmm.gamma.log.laplace refused
  (l05.gamma.laplace_unverified, OWN-160-09). GLMMadaptive Gamma failed with its default start on this set
  ("no valid set of coefficients") -> the app supplies a deterministic recorded glm start.
- 2-D AGHQ (GLMMadaptive, 15 nodes): Poisson RS native -477.2573 vs oracle optimum -477.2408; NB2 RS native
  -592.2015 vs oracle -592.2011 (oracle node check Q60 vs Q30 < 1e-10). Investigated in the app tests at the app's
  estimates (QUAD tier) before any disposition.
- glmmTMB Laplace differs from lme4 for non-canonical links (probit, cloglog, NB2) as expected: different Laplace
  Hessian convention, never compared as one estimator.

Tiers (CONTRACTS.md 0.1): QUAD (oracle integrated log-lik at the app estimates: abs 1e-5; Laplace vs independent
Laplace abs 1e-6), PAR vs the independent optimum, EXACT for ids/refusals.
