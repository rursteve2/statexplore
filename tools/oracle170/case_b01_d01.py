"""B01 / D01 (population_cov.csv): implied covariance, AVE, composite reliability (omega) and HTMT.

Population model: standardized factors A, B with corr .40; loadings A: .80 .70 .60, B: .85 .75 .65; residual
variances 1 - lambda^2; independent residuals.  The CSV is a covariance (here correlation) matrix, NOT raw rows.
Every quantity is computed twice: exact rational hand calculation (fractions) and float matrix algebra
(Lambda Phi Lambda' + Theta); a CFA fitted to the matrix itself (any N) recovers the parameters with chisq = 0.
"""
import math
import sys
from fractions import Fraction as F
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semcore as sc  # noqa: E402
from common import fixture_dir, provenance, read_csv, write_json  # noqa: E402

LAB = ["a1", "a2", "a3", "b1", "b2", "b3"]
LA = [F("0.8"), F("0.7"), F("0.6")]
LB = [F("0.85"), F("0.75"), F("0.65")]
PHI = F("0.4")


def main():
    path = fixture_dir() / "population_cov.csv"
    hdr, rows = read_csv(path)
    assert hdr == ["item"] + LAB and [r[0] for r in rows] == LAB
    csv_exact = [[F(c) for c in r[1:]] for r in rows]
    lam = LA + LB
    fac = [0, 0, 0, 1, 1, 1]
    hand = [[F(1) if i == j else lam[i] * lam[j] * (1 if fac[i] == fac[j] else PHI) for j in range(6)]
            for i in range(6)]
    entries = []
    for i in range(6):
        for j in range(i + 1):
            entries.append({"row": LAB[i], "col": LAB[j], "csv": rows[i][j + 1], "hand_exact": str(hand[i][j]),
                            "equal_exact": csv_exact[i][j] == hand[i][j]})
    L = np.zeros((6, 2))
    for i in range(6):
        L[i, fac[i]] = float(lam[i])
    Phi = np.array([[1, 0.4], [0.4, 1]])
    Th = np.diag([1 - float(l) ** 2 for l in lam])
    Sig = L @ Phi @ L.T + Th
    C = np.array([[float(c) for c in r[1:]] for r in rows])
    # reliability / AVE
    def facq(ls):
        th = [1 - l * l for l in ls]
        s = sum(ls)
        return {"sum_lambda": str(s), "sum_theta": str(sum(th)),
                "ave_exact": str(sum(l * l for l in ls) / len(ls)),
                "ave": float(sum(l * l for l in ls) / len(ls)),
                "omega_composite_reliability_exact": str(s * s / (s * s + sum(th))),
                "omega_composite_reliability": float(s * s / (s * s + sum(th))),
                "omega_formula": "(sum lambda)^2 / ((sum lambda)^2 + sum theta), standardized simple structure, "
                                 "uncorrelated residuals"}
    qa, qb = facq(LA), facq(LB)
    assert F(qa["ave_exact"]) == (F("0.64") + F("0.49") + F("0.36")) / 3
    # HTMT
    het = [hand[i][j] for i in range(3) for j in range(3, 6)]
    monoA = [hand[i][j] for i in range(3) for j in range(i)]
    monoB = [hand[i][j] for i in range(3, 6) for j in range(3, i)]
    mh, ma, mb = sum(het) / 9, sum(monoA) / 3, sum(monoB) / 3
    htmt = float(mh) / math.sqrt(float(ma) * float(mb))
    gm = lambda v: math.exp(sum(math.log(float(x)) for x in v) / len(v))
    htmt2 = gm(het) / math.sqrt(gm(monoA) * gm(monoB))
    # matrix-route HTMT
    Cm = Sig
    het_m = Cm[:3, 3:].mean()
    ma_m = Cm[np.tril_indices(3, -1)].mean()
    mb_m = Cm[3:, 3:][np.tril_indices(3, -1)].mean()
    htmt_matrix = het_m / math.sqrt(ma_m * mb_m)
    # CFA fitted to the matrix (std.lv) -- N arbitrary (1000), means zero
    N = 1000
    blk = [sc.Block(0, np.arange(6), N, np.zeros(6), C, None)]
    g = sc.cfa_group(LAB, {"A": LAB[:3], "B": LAB[3:]}, marker=False)
    m = sc.Model([g])
    res = sc.fit(m, blk)
    res.pop("H")
    est = {lab: float(v) for lab, v in zip(m.labels, res["theta"])}
    out = {"case": "B01_D01", "provenance": provenance(__file__, {"population_cov": path}),
           "model": __doc__,
           "entries_lower_triangle": entries, "all_entries_exact": all(e["equal_exact"] for e in entries),
           "a1_a2": str(hand[1][0]), "a1_b1": str(hand[3][0]),
           "max_abs_matrix_vs_csv": float(np.max(np.abs(Sig - C))),
           "implied_matrix_float": Sig,
           "factor_A": qa, "factor_B": qb,
           "ave_A_hand": "(.64 + .49 + .36)/3 = 1.49/3",
           "htmt": {"definition": "Henseler, Ringle & Sarstedt (2015): mean heterotrait-heteromethod correlation / "
                                  "sqrt(mean monotrait A correlation * mean monotrait B correlation), arithmetic "
                                  "means of off-diagonal correlations; HTMT2 (Roemer et al. 2021) uses geometric "
                                  "means (for a congeneric population model HTMT2 equals the factor correlation exactly, .4); "
                                  "correlations here are the population matrix",
                    "mean_heterotrait_exact": str(mh), "mean_monotrait_A_exact": str(ma),
                    "mean_monotrait_B_exact": str(mb), "htmt_squared_exact": str(mh * mh / (ma * mb)),
                    "htmt": htmt, "htmt_matrix_route": htmt_matrix, "htmt2_geometric": htmt2},
           "fornell_larcker_note": "AVE^(1/2) > |phi| (Fornell-Larcker) A: %.6f B: %.6f vs .4 -- descriptive only"
                            % (math.sqrt(qa["ave"]), math.sqrt(qb["ave"])),
           "cfa_on_matrix_stdlv": {"N_assumed": N, "estimates": est, "chisq": 2 * (sc.saturated_loglik_complete(blk)
                                                                                 - res["loglik"]),
                                   "grad_max_abs": res["grad_max_abs"]}}
    write_json("b01_d01_population.json", out)


if __name__ == "__main__":
    main()
