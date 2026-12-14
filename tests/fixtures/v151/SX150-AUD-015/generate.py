"""Independent whole-number expectations for SX150-AUD-015 / SX151-TEACH-A01 (no StatExplore import).
Run: python generate.py > expected.json. Inputs are the audit's counterexamples (README round 3) and exact rounding
boundaries; minimal n values for the audit cases are the audit's native-shaped values (two-group d = 0.5, ratio 2:
n1 = 48; ANOVA f = 0.25, k = 3: N = 159), confirmed by native R in tests/test_v151_teach_design.py."""
import json
import math
from fractions import Fraction as F


def plan(arms, att, m=1, icc="0"):
    rec = [math.ceil(F(a) / (1 - F(att))) for a in arms]
    out = {"analysable": arms, "recruited": rec}
    if m > 1:
        de = 1 + (m - 1) * F(icc)
        out["clusters"] = [math.ceil(r * de / m) for r in rec]
    return out


cases = {
    "audit_two_t_ratio2": {"spec": {"design": "two_t", "effect": 0.5, "ratio": 2.0, "attrition": 0.2,
                                    "cluster_size": 10, "icc": 0.05}, "n": 48,
                           "expected": plan([48, 96], "0.2", 10, "0.05")},
    "audit_anova_k3": {"spec": {"design": "anova", "effect": 0.25, "k": 3, "attrition": 0.2, "cluster_size": 10,
                                "icc": 0.05}, "n": 159, "expected": plan([53, 53, 53], "0.2", 10, "0.05")},
    "boundary_attrition_0.3_n21": {"spec": {"design": "one_t", "effect": 0.5, "attrition": 0.3}, "n": 21,
                                   "expected": plan([21], "0.3")},
    "boundary_ratio_1.1_n50": {"spec": {"design": "two_t", "effect": 0.4, "ratio": 1.1}, "n": 50,
                               "expected": plan([50, math.ceil(F("1.1") * 50)], "0")},
    "boundary_icc_0.1_m2_n100": {"spec": {"design": "one_t", "effect": 0.3, "cluster_size": 2, "icc": 0.1}, "n": 100,
                                 "expected": plan([100], "0", 2, "0.1")},
}
print(json.dumps(cases, indent=1, sort_keys=True))
