# V15-PF12 — AMD + MI: refusal fixtures and feasibility evidence (provisional id)

Status: PROPOSED. MI-R18 (selection) and MI-R19 (validation) are REFUSED in v1.5.0 (statexplore.mi.amd_mi); this case
pins the refusals and the evidence behind MI-R19.

`ignore_experiment.R` (mice 3.20.0, seed 15012): 120 rows, 30 held-out rows marked by `ignore =`, missing values only in
training rows; every held-out outcome / predictor is adversarially perturbed and the imputation rerun with the same
seed. Training imputations must be bitwise identical if the method fits on training rows only. Result
(`ignore_experiment.csv`): isolated — pmm, norm, norm.nob, midastouch, cart, sample, mean (continuous target, the only
incomplete variable) and logreg (binary); LEAKS — polr (ordinal) and polyreg (nominal); rf not run (ranger absent).
A first run with all targets in one chain showed every continuous method "leaking" through the chained polr / polyreg
imputations: leakage propagates through the chain, so a pipeline is only as isolated as its worst method.

Expected application behaviour (tests): `amd_mi.refusal("selection")` → `mi.route.r18.refused`;
`amd_mi.refusal("validation")` → `mi.route.r19.refused`; each with alternatives; `amd_mi.IGNORE_EVIDENCE` equals the
pinned CSV; the v1.4 AMD validation deferrals (GLMM / CLMM / MMRM / survey) unchanged.
