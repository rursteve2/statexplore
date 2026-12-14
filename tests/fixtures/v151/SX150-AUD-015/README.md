# SX150-AUD-015 / SX151-TEACH-A01 fixture (v1.5.1, workstream teach)

`expected.json` is produced by `python generate.py > expected.json` (standard library only, no StatExplore import, no
randomness / seed): per-arm analysable, recruited (ceil(n_arm / (1 - attrition))) and cluster (ceil(recruited_arm x DE /
m), DE = 1 + (m - 1) ICC) counts in exact rational arithmetic on the entered decimals. Cases: the audit's two
counterexamples (two groups d = 0.5 ratio 2, attrition 0.2, m = 10, ICC 0.05: 60/120 recruited, 9/18 clusters; ANOVA
f = 0.25 k = 3: 67 per arm, 10 clusters per arm) and exact rounding boundaries (21 / 0.7 = 30; 1.1 x 50 = 55;
100 x 1.1 / 2 = 55). Consumed by `tests/test_v151_teach_design.py::test_SX150_AUD_015_fixture_expectations`.
