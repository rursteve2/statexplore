# PF126 - MI / AMD leakage adverse controls (v1.6.0 workstream V / J: V03)

Synthetic data (`generate.py`, seed 126001; LF line endings): `base.csv` (30 subjects x 5 occasions; items q1..q4 of
one factor; x1 ~20 % missing (MAR on x2); x2 complete; grp 3-level categorical ~15 % missing; y). The declared
held-out units are fold 1 of the K = 5 subject partition with seed 126 (PCG64([126, 1]); listed in
`perturb_subjects.txt`): `perturbed_y.csv` adds 50 to their outcomes; `perturbed_x.csv` replaces their observed x1, x2,
q1..q4 by 100 + 10 x and sets their observed grp to 3 (missingness pattern unchanged).

Native adverse control (`reference.R` -> `reference_r.json`, mice 3.20.0): mice with `ignore =` the held-out rows and
the held-out outcomes masked. Training-row imputations are identical under both perturbations for x1 by pmm and by
norm; for grp by polyreg they CHANGE under the covariate perturbation (the categorical `ignore=` leak of V15-PF12,
reproduced here) - the evidence behind `v03.mi.ignore_categorical_leak`.

Application checks (declared before the application runs; EXACT tier): validating the same fixed candidate with the
same partition on base / perturbed_y / perturbed_x data, every training artefact of every part (training-only scaling
means / SDs, factor-score loadings / uniquenesses / weights, training-row imputations, fitted training estimates and
log-likelihoods, as exact hex) is identical; the held-out predictions are unchanged under the outcome perturbation.
Factor-score weights are compared with an independent ML factor analysis (lavaan, oracle library) on the training
rows: PAR tier (abs 1e-4).
