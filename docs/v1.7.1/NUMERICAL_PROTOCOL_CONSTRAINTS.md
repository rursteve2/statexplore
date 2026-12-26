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
