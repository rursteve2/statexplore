# PF122 survey MI feasibility fixture (v1.6.0, workstream I, I08)

`generate.R` (seed 122301): one stratified two-stage informative sample (4 strata x 5 PSUs), y MAR on x; m = 5 FROZEN
pmm completions with stratum, PSU and log(weight) as predictors (mice logged collinearity events: PSU nested in
stratum). `oracle.R`: svyglm / svymean per completion, Barnard-Rubin with complete-data df = degf(design) written out,
MIcombine cross-check. Tier CF. Test: tests/test_v160_mi_survey.py (route gated by the C5 calibration).
