"""V15-PF06 case generator (scalar / vector Rubin pooling, D1 / D2). Deterministic: no random numbers.

Writes cases.json next to this file. Every case is an explicit input (Q, U, dfcom, ...) plus the predeclared expected
STATUS; the numeric expected values come from the two oracles (oracle_mice.R: native mice 3.20.0 / mitml 0.4-5;
oracle_exact.py: exact rational arithmetic). PF043-based cases take their Q / U from the native lm fits of the
inherited PF043 fixed completions (computed by oracle_mice.R; their numbers are also checked against PF043's accepted
expected values).

Run: python gen_cases.py   (plain CPython 3.11, standard library only)
"""
from __future__ import annotations

import json
from pathlib import Path

INF = "Inf"   # JSON has no infinity: the complete-data df "Inf" (asymptotic / normal reference) is spelled out

scalar = [
    # --- regular, hand-solvable -------------------------------------------------------------------------------
    dict(id="S01", what="hand: Q=1,2,3 U=1 dfcom=10", Q=[1, 2, 3], U=[1, 1, 1], dfcom=10, status="ok"),
    dict(id="S02", what="hand: same, asymptotic dfcom", Q=[1, 2, 3], U=[1, 1, 1], dfcom=INF, status="ok"),
    dict(id="S03", what="hand: m=5 unequal U, dfcom=40, null 0.5 two-sided", Q=[0.8, 1.1, 0.95, 1.3, 0.7],
         U=[0.04, 0.05, 0.045, 0.06, 0.035], dfcom=40, null=0.5, status="ok"),
    dict(id="S04", what="one-sided greater, null 1", Q=[0.8, 1.1, 0.95, 1.3, 0.7],
         U=[0.04, 0.05, 0.045, 0.06, 0.035], dfcom=40, null=1, alternative="greater", status="ok"),
    dict(id="S05", what="one-sided less, null 1", Q=[0.8, 1.1, 0.95, 1.3, 0.7],
         U=[0.04, 0.05, 0.045, 0.06, 0.035], dfcom=40, null=1, alternative="less", status="ok"),
    # --- near-degenerate --------------------------------------------------------------------------------------
    dict(id="S06", what="B = 0 exactly, finite dfcom: df = nu_obs, lambda = FMI-part 0", Q=[2, 2, 2, 2],
         U=[0.5, 0.5, 0.6, 0.4], dfcom=20, status="ok"),
    dict(id="S07", what="B = 0 exactly, asymptotic dfcom: df infinite (normal reference)", Q=[2, 2, 2, 2],
         U=[0.5, 0.5, 0.6, 0.4], dfcom=INF, status="ok"),
    dict(id="S08", what="near-zero lambda (B ~ 1e-18), asymptotic", Q=[1, 1 + 1e-9, 1 - 1e-9], U=[1, 1, 1],
         dfcom=INF, status="ok"),
    dict(id="S09", what="near-zero lambda (B ~ 1e-18), dfcom = 50", Q=[1, 1 + 1e-9, 1 - 1e-9], U=[1, 1, 1],
         dfcom=50, status="ok"),
    dict(id="S10", what="lambda near 1 (U tiny): small df", Q=[0, 1, 2], U=[1e-12, 1e-12, 1e-12], dfcom=30,
         status="ok"),
    dict(id="S11", what="large t, moderate df: tiny p (log-p required for precision)",
         Q=[50, 50.001, 49.999, 50.0005, 49.9995], U=[1e-6] * 5, dfcom=100, status="ok"),
    dict(id="S12", what="p underflows double precision: log-p only", Q=[50, 50 + 2e-5, 50 - 2e-5, 50 + 1e-5,
                                                                         50 - 1e-5],
         U=[1e-4] * 5, dfcom=INF, status="ok"),
    dict(id="S13", what="p underflow with finite (large) dfcom", Q=[50, 50 + 2e-5, 50 - 2e-5, 50 + 1e-5, 50 - 1e-5],
         U=[1e-4] * 5, dfcom=1e6, status="ok"),
    dict(id="S14", what="negative estimates, m=2 (minimum)", Q=[-3.25, -2.75], U=[0.25, 0.3], dfcom=12, status="ok"),
    # --- adverse ----------------------------------------------------------------------------------------------
    dict(id="A01", what="m = 1 refused as pooled MI", Q=[1.0], U=[1.0], dfcom=10, status="refused",
         reason="m_lt_2"),
    dict(id="A02", what="Q / U length mismatch", Q=[1, 2, 3], U=[1, 1], dfcom=10, status="refused",
         reason="shape"),
    dict(id="A03", what="negative within variance", Q=[1, 2, 3], U=[1, -0.5, 1], dfcom=10, status="invalid",
         reason="negative_variance"),
    dict(id="A04", what="NaN estimate", Q=[1, "NaN", 3], U=[1, 1, 1], dfcom=10, status="invalid",
         reason="nonfinite"),
    dict(id="A05", what="infinite variance", Q=[1, 2, 3], U=[1, "Inf", 1], dfcom=10, status="invalid",
         reason="nonfinite"),
    dict(id="A06", what="zero within variance, B > 0 (Ubar = 0)", Q=[1, 2, 3], U=[0, 0, 0], dfcom=10,
         status="nonestimable", reason="zero_within_variance"),
    dict(id="A07", what="zero total variance (all equal Q, U = 0)", Q=[2, 2, 2], U=[0, 0, 0], dfcom=10,
         status="nonestimable", reason="zero_total_variance"),
    dict(id="A08", what="invalid dfcom (0)", Q=[1, 2, 3], U=[1, 1, 1], dfcom=0, status="invalid",
         reason="dfcom"),
    dict(id="A09", what="invalid dfcom (NaN)", Q=[1, 2, 3], U=[1, 1, 1], dfcom="NaN", status="invalid",
         reason="dfcom"),
    dict(id="A10", what="nonfinite null value", Q=[1, 2, 3], U=[1, 1, 1], dfcom=10, null="Inf", status="invalid",
         reason="null"),
]

vector = [
    dict(id="V01", what="hand 2-vector m=3, D1 of both = 0, dfcom=30", terms=["a", "b"],
         Q=[[1, 0], [2, 1], [3, -1]],
         U=[[[1, 0.2], [0.2, 2]], [[1.2, 0.1], [0.1, 1.8]], [[0.8, 0.3], [0.3, 2.2]]], dfcom=30, status="ok",
         contrasts=[dict(id="a_minus_b", L=[1, -1])]),
    dict(id="V02", what="hand 2-vector, asymptotic dfcom", terms=["a", "b"],
         Q=[[1, 0], [2, 1], [3, -1]],
         U=[[[1, 0.2], [0.2, 2]], [[1.2, 0.1], [0.1, 1.8]], [[0.8, 0.3], [0.3, 2.2]]], dfcom=INF, status="ok",
         contrasts=[dict(id="a_minus_b", L=[1, -1])]),
    dict(id="V03", what="hand 3-vector m=6 (t = k(m-1) = 10 > 4), dfcom=25", terms=["b0", "b1", "b2"],
         Q=[[1.0, 0.5, -0.2], [1.2, 0.4, -0.1], [0.9, 0.7, -0.3], [1.1, 0.5, 0.0], [1.3, 0.6, -0.25],
            [1.05, 0.45, -0.15]],
         U=[[[0.04, 0.01, 0.0], [0.01, 0.02, 0.005], [0.0, 0.005, 0.03]]] * 6, dfcom=25, status="ok",
         contrasts=[dict(id="b1_minus_b2", L=[0, 1, -1]), dict(id="b0_plus_2b1", L=[1, 2, 0])],
         d1_subsets=[["b1", "b2"]]),
    dict(id="V04", what="PF043 lm fits (y ~ x + group), full covariance, dfcom = 237", source="PF043",
         dfcom=237, status="ok", contrasts=[dict(id="x_minus_group", L=[0, 1, -1])],
         d1_subsets=[["x", "group"]]),
    dict(id="V05", what="PF043 fits, asymptotic dfcom", source="PF043", dfcom=INF, status="ok",
         d1_subsets=[["x", "group"]]),
    dict(id="V06", what="B = 0 (identical Q): D1 riv 0, df2 infinite (Li et al.)", terms=["a", "b"],
         Q=[[1, 2], [1, 2], [1, 2]], U=[[[1, 0], [0, 1]]] * 3, dfcom=INF, status="ok"),
    # --- adverse ----------------------------------------------------------------------------------------------
    dict(id="VA1", what="imputations with different coefficient sets", terms_per_imp=[["a", "b"], ["a", "b"],
                                                                                      ["a", "c"]],
         Q=[[1, 0], [2, 1], [3, -1]], U=[[[1, 0], [0, 1]]] * 3, dfcom=30, status="refused",
         reason="incompatible_terms"),
    dict(id="VA2", what="non-symmetric covariance", terms=["a", "b"], Q=[[1, 0], [2, 1], [3, -1]],
         U=[[[1, 0.2], [0.3, 1]], [[1, 0], [0, 1]], [[1, 0], [0, 1]]], dfcom=30, status="invalid",
         reason="asymmetric_covariance"),
    dict(id="VA3", what="covariance with a negative eigenvalue (not PSD)", terms=["a", "b"],
         Q=[[1, 0], [2, 1], [3, -1]], U=[[[1, 2], [2, 1]], [[1, 0], [0, 1]], [[1, 0], [0, 1]]], dfcom=30,
         status="invalid", reason="not_psd"),
    dict(id="VA4", what="m = 1", terms=["a", "b"], Q=[[1, 0]], U=[[[1, 0], [0, 1]]], dfcom=30, status="refused",
         reason="m_lt_2"),
    dict(id="VA5", what="U shape does not match Q", terms=["a", "b"], Q=[[1, 0], [2, 1], [3, -1]],
         U=[[[1]], [[1]], [[1]]], dfcom=30, status="refused", reason="shape"),
    # revision 2: k(m-1) = 4 exactly is the limit of Reiter's df (-> 4 as t -> 4+, the value mitml returns); only
    # k(m-1) < 4 is undefined (VA8)
    dict(id="VA6", what="D1 with finite dfcom and k(m-1) = 4: Reiter df at its limit 4", terms=["a", "b"],
         Q=[[1, 0], [2, 1], [3, -1]], U=[[[1, 0.2], [0.2, 2]]] * 3, dfcom=30, status="ok", d1_only=True),
    dict(id="VA8", what="D1 with finite dfcom and k(m-1) = 2 < 4: Reiter df undefined", terms=["a"],
         Q=[[1], [2], [3.5]], U=[[[1]], [[1.2]], [[0.9]]], dfcom=30, status="ok",
         d1_status="nonestimable", d1_reason="reiter_t_lt_4", d1_only=True),
    dict(id="VA7", what="singular Ubar for D1 (collinear covariance)", terms=["a", "b"],
         Q=[[1, 0], [2, 1], [3, -1], [2, 0]], U=[[[1, 1], [1, 1]]] * 4, dfcom=INF, status="ok",
         d1_status="nonestimable", d1_reason="singular_ubar", d1_only=True),
]

d2 = [
    dict(id="D201", what="D2 from chi-square statistics k=2, m=5", d=[3.2, 4.1, 2.7, 5.0, 3.9], k=2, status="ok"),
    dict(id="D202", what="D2 k=1 m=3", d=[6.25, 4.0, 9.0], k=1, status="ok"),
    dict(id="D203", what="D2 truncation at 0 (mice 3.20.0 convention)", d=[0.01, 9.0, 0.04, 16.0, 0.0001], k=3,
         status="ok"),
    dict(id="D2A1", what="D2 negative statistic", d=[3.0, -1.0, 2.0], k=1, status="invalid", reason="negative_stat"),
    dict(id="D2A2", what="D2 m = 1", d=[3.0], k=1, status="refused", reason="m_lt_2"),
    dict(id="D2A3", what="D2 all statistics equal: RIV 0, df2 infinite", d=[4.0, 4.0, 4.0], k=2, status="ok"),
]

out = {"fixture": "V15-PF06", "version": 1, "inf_token": INF, "scalar": scalar, "vector": vector, "d2": d2}
Path(__file__).with_name("cases.json").write_bytes((json.dumps(out, indent=1) + "\n").encode("utf-8"))
print(f"cases.json: {len(scalar)} scalar, {len(vector)} vector, {len(d2)} D2 cases")
