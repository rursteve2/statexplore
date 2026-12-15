"""PF111 expected values, computed ONLY by the independent numpy / scipy oracle tests/v160_efa_oracle.py (never by the
application). Run after generate.py from the repository root:
    python tests/fixtures/v160/PF111_factor_matrices/expected.py
Writes expected.json = {"generator", "seeds", "oracle", "cases": {...}} (matrices as nested lists, row-major, items in
file order; vectors in item / rank order; 1-based row ids)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[2]))
import v160_efa_oracle as O  # noqa: E402


def L(a):
    return np.asarray(a, dtype=float).tolist()


def full_case(name: str, m: int) -> dict:
    cols, X = O.read_csv(HERE / f"{name}.csv")
    mask, Xc = O.listwise(X)
    n = Xc.shape[0]
    ids = (np.flatnonzero(mask) + 1).tolist()
    pr, pc = O.pca(Xc, "cor"), O.pca(Xc, "cov")
    bp = O.biplot(pr["Z"], pr["V"])
    R = pr["M"]
    out = {"items": cols, "n_rows": int(X.shape[0]), "n_listwise": n,
           "excluded_rows": (np.flatnonzero(~mask) + 1).tolist(), "R": L(R), "S": L(pc["M"]),
           "means": L(pr["means"]), "sds": L(pr["sds"]),
           "eig_R": L(pr["eig"]), "eig_S": L(pc["eig"]), "V_R": L(pr["V"]), "V_S": L(pc["V"]),
           "load_corr_R": L(pr["load_corr"]), "load_corr_S": L(pc["load_corr"]),
           "pct_R": L(pr["pct"]), "cum_pct_R": L(pr["cum_pct"]), "pct_S": L(pc["pct"]),
           "score_row_ids": ids[:5], "scores_R": L(pr["scores"][:5]), "scores_std_R": L(pr["scores_std"][:5]),
           "scores_S": L(pc["scores"][:5]),
           "biplot_alpha1_rows": L(bp["alpha1_rows"][:5]), "biplot_alpha1_cols": L(bp["alpha1_cols"]),
           "biplot_alpha0_rows": L(bp["alpha0_rows"][:5]), "biplot_alpha0_cols": L(bp["alpha0_cols"])}
    k = O.kmo(R)
    out["kmo"], out["msa"] = k["kmo"], k["msa"]
    out["bartlett"] = O.bartlett(R, n)
    out["smc"] = L(O.smc(R))
    out["eig_reduced"] = L(O.reduced_eigen(R))
    msq, m4 = O.map_values(R, 2), O.map_values(R, 4)
    out["map_sq"], out["map_4"] = msq, m4
    out["map_sq_argmin"], out["map_4_argmin"] = O.argmin_first(msq), O.argmin_first(m4)
    p = R.shape[0]
    ml = O.fit_ml(R, m)
    mr = O.fit_minres(R, m)
    pa = O.fit_paf(R, m)
    iu = np.triu_indices(p, 1)
    out["m"] = m
    out["ml"] = {"F": ml["F"], "psi": L(ml["psi"]), "h2": L(ml["h2"]), "reproduced_upper": L(ml["LLt"][iu]),
                 "L_unrotated": L(ml["L"]), "at_bound": ml["at_bound"],
                 "fit": O.ml_fit_stats(ml["F"], n, p, m, R)}
    out["minres"] = {"F": mr["F"], "psi": L(mr["psi"]), "h2": L(mr["h2"]), "reproduced_upper": L(mr["LLt"][iu])}
    out["paf"] = {"h2": L(pa["h2"]), "psi": L(pa["psi"]), "iterations": pa["iterations"],
                  "converged": pa["converged"], "rss": pa["rss"], "reproduced_upper": L(pa["LLt"][iu])}
    if m > 2:      # an underfactored ML solution: nonzero RMSEA with both CI bounds (fit-statistics oracle)
        m2 = O.fit_ml(R, m - 1)
        out["ml_underfactored"] = {"m": m - 1, "F": m2["F"], "psi": L(m2["psi"]), "h2": L(m2["h2"]),
                                   "fit": O.ml_fit_stats(m2["F"], n, p, m - 1, R)}
    return out


def special() -> dict:
    c = {}
    _, X = O.read_csv(HERE / "rankdef.csv")
    ri = O.rank_info(O.cor(X))
    c["rankdef"] = {"n": int(X.shape[0]), "eig_R": ri["eigenvalues"], "rank": ri["rank"], "zero": ri["zero"],
                    "pd": ri["pd"]}
    cols, X = O.read_csv(HERE / "const.csv")
    c["const"] = {"constant_items": [cols[j] for j in range(X.shape[1]) if np.nanstd(X[:, j]) == 0]}
    for name in ("ord8", "bin6"):
        cols, X = O.read_csv(HERE / f"{name}.csv")
        pc = O.polychoric(X)
        c[name] = {"items": cols, "n": int(X.shape[0]), "tau": [L(t) for t in pc["tau"]], "rho": L(pc["rho"]),
                   "empty_cells": len(O.empty_cells(X)), "pd": O.rank_info(pc["rho"])["pd"],
                   "eig_rho": O.rank_info(pc["rho"])["eigenvalues"]}
    cols, X = O.read_csv(HERE / "mixed.csv")
    p = X.shape[1]
    Rm = np.eye(p)
    Rm[:3, :3] = O.cor(X[:, :3])
    pc = O.polychoric(X[:, 3:])
    Rm[3:, 3:] = pc["rho"]
    adhoc = np.array(Rm)
    for i in range(3):
        for j in range(3, 6):
            Rm[i, j] = Rm[j, i] = O.polyserial_ml(X[:, i], X[:, j])
            adhoc[i, j] = adhoc[j, i] = O.polyserial_adhoc(X[:, i], X[:, j])
    c["mixed"] = {"items": cols, "continuous": cols[:3], "ordinal": cols[3:], "R_ml_two_step": L(Rm),
                  "R_adhoc_polyserial": L(adhoc), "tau": [L(t) for t in pc["tau"]],
                  "note": "polyserial block: two-step ML (Olsson et al. 1982) and the ad hoc estimator; the polychoric "
                          "and Pearson blocks are identical in both"}
    cols, X = O.read_csv(HERE / "sparse.csv")
    ec = O.empty_cells(X)
    c["sparse"] = {"n": int(X.shape[0]), "n_empty_cells": len(ec),
                   "first_empty": {"item_a": cols[ec[0][0]], "item_b": cols[ec[0][1]], "cat_a": ec[0][2],
                                   "cat_b": ec[0][3]},
                   "pairs_with_empty_cells": sorted({f"{cols[a]}-{cols[b]}" for a, b, _, _ in ec})}
    cols, X = O.read_csv(HERE / "pairwise_npd.csv")
    R, N = O.pairwise_cor(X)
    c["pairwise_npd"] = {"R": L(R), "pair_n": N.tolist(), "min_eigen": float(np.linalg.eigvalsh(R)[0]),
                         "pd": False, "n_listwise": int(O.listwise(X)[1].shape[0])}
    cols, X = O.read_csv(HERE / "heywood.csv")
    R = O.cor(X)
    ml = O.fit_ml(R, 2)
    c["heywood"] = {"m": 2, "psi": L(ml["psi"]), "at_bound": ml["at_bound"],
                    "items_at_bound": [cols[j] for j, b in enumerate(ml["at_bound"]) if b], "F": ml["F"]}
    _, X = O.read_csv(HERE / "null8.csv")
    R = O.cor(X)
    c["null8"] = {"map_sq": O.map_values(R, 2), "map_4": O.map_values(R, 4),
                  "map_sq_argmin": O.argmin_first(O.map_values(R, 2)),
                  "map_4_argmin": O.argmin_first(O.map_values(R, 4)), "eig_R": L(O.eig_desc(R)[0])}
    _, X = O.read_csv(HERE / "tiny5.csv")
    R = O.cor(X)
    c["tiny5"] = {"n": int(X.shape[0]), "R": L(R), "eig_R": L(O.eig_desc(R)[0]), "eig_reduced": L(O.reduced_eigen(R))}
    _, M = O.read_csv(HERE / "corr12_matrix.csv")
    n12 = json.loads((HERE / "generating_truth.json").read_text())["truth"]["corr12_matrix"]["n_obs"]
    c["corr12_matrix"] = {"n_obs": n12, "eig": L(O.eig_desc(M)[0]), "kmo": O.kmo(M)["kmo"],
                          "bartlett": O.bartlett(M, n12), "ml_F_m3": O.fit_ml(M, 3)["F"]}
    return c


if __name__ == "__main__":
    gen = json.loads((HERE / "generating_truth.json").read_text())
    cases = {"cont12": full_case("cont12", 3), "cont24": full_case("cont24", 4)}
    cases.update(special())
    doc = {"generator": "generate.py (numpy default_rng, seeds below)", "seeds": gen["seeds"],
           "oracle": "tests/v160_efa_oracle.py (numpy " + np.__version__ + ", scipy " + __import__("scipy").__version__
                     + ")", "cases": cases}
    (HERE / "expected.json").write_bytes((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    print("ok", list(cases))
