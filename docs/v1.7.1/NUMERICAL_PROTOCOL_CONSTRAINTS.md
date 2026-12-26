# Predeclaration: WLSMV models with explicit constraints (round 2; committed before the references are compared)

Reason: the round-2 review found that the optimizer change of NUM-2 lost or misjudged models with explicit constraints.
Input: `num_ordinal.csv` (NUMERICAL_PROTOCOL.md section 1), both groups pooled (N = 1050), delta, marker scaling.
Models `A =~ a1 + l2*a2 + l3*a3; B =~ b1 + m2*b2 + b3` with one of: `l2 == l3*m2`; `l2 == l3 + m2 - 1`; `l2 > 1.2`;
`l2 > l3 + 0.3`; `l3 > l2 - 5`. The third and fourth hold with equality at the solution, the fifth is inactive (checked).

Reference: convention C5; the thresholds are free, so the discrepancy is minimized over the loadings and factor (co)variances
with the equality or the active constraint substituted (NumPy / SciPy only, `tools/oracle171/case_constraints.py`).
Quantities and tolerances: loadings and factor (co)variances 1e-5 absolute (E4); chi-square (N - 1) e'We 1e-6 relative (E5).
Standard errors are not compared; when an inequality is active the application must show none and must not present the solution
as interpretable (v1.7.0 behaviour).

## Addition (round 3, R3-1; committed before it is implemented): when an inequality counts as active
The rule "no SE and not interpretable when an inequality is active" applies to every estimator (ML, MLR, WLSMV; listwise and
FIML), also when other constraints are present. It is judged from the solution, not from the engine's SE output:
slack = the inequality's larger side minus its smaller side at the estimates; unit = sum over the parameters involved of |d slack / d
parameter| times the parameter's own unit (the factor that turns a standardized value into this parameter: SD(y) / SD(x) for loadings and
regressions, SD x SD for (co)variances, SD for intercepts). **Active: slack <= 1e-4 units.** 1e-4 is far above the optimizer's
constraint error (1e-7 to 1e-11 seen) and far below any standard error, so a slack inside it cannot be told from zero; at such a
boundary the usual SE, intervals and tests are not valid. Inequalities with a larger slack are inactive and change nothing.

## Addition 2 (round 3): ML with explicit constraints
Finding while testing the rule above: the application's ML / MLR optimizer setting (BFGS, DEV-170-01, v1.7.0) IGNORES a simple bound
(`l2 > 1.2` returned the unconstrained solution, l2 = 0.895, as interpretable) and does not start with a nonlinear equality or a
general inequality. Predeclared reference for the corrected route: the same five models, `continuous.csv`, one group (N = 1200), ML,
marker scaling; the normal-theory discrepancy N [log|Sigma| + tr(S Sigma^-1) - log|S| - p] minimized with the equality or active
constraint substituted. Tolerances of the ML classes: loadings and factor (co)variances 1e-6 absolute (E1), chi-square 1e-6
relative (E2). Not blind: lavaan's values to six digits under nlminb had been seen in a diagnostic run before this was written.

## Addition 3 (round 4, R4-3; committed before the references are computed): constrained MLR, FIML, two groups
- The five models of the first table on these routes: MLR listwise `continuous`, one group; ML and MLR FIML `num_fiml`, one group; ML and
  MLR FIML `num_fiml`, two groups (350 / 520). With two groups the labels l2, l3, m2 are one parameter each, equal across groups
  (one label for all groups); every other parameter is free per group. Marker scaling, saturated intercepts.
- Reference: the likelihood of NUMERICAL_PROTOCOL.md C1 with l2 substituted by the equality or active constraint; SE with constraints: Z (Z' H Z)^-1 Z'
  with H = minus the Hessian of the unconstrained parameters and Z the null space of the constraint's Jacobian (Aitchison & Silvey 1958; no
  curvature term of the constraint); MLR: M B M with M that matrix, B the cross-product of casewise scores. Scaled test: C2 with M
  in place of (-H)^-1. df: moments minus free parameters, plus one for an equality, none for an inequality.
- Quantities and tolerances (classes of NUMERICAL_PROTOCOL.md section 3, unchanged): all free estimates E1; for the equality and
  inactive models also SE E1; chi-square, and for the equality and inactive models p, scaling factor, scaled chi-square and p,
  E2; df exact. Active models: no SE and not interpretable (already tested), so SE and scaled test are not compared.
- A miss is disclosed as a finding; no tolerance or application setting is changed for it.
