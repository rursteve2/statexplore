"""PF112 expected values from the independent numpy / scipy oracle (tests/v160_efa_oracle.py) only.
Datasets: PF111 CSVs (../PF111_factor_matrices). Parallel-analysis draws of tiny5: regenerated natively by
reference.R with the pinned RNG rule (pa_draws_tiny5_*.csv); numpy computes every statistic from those draws.
Run from the repository root after PF111 and reference.R:  python tests/fixtures/v160/PF112_factor_rotation/expected.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SRC = HERE.parent / "PF111_factor_matrices"
sys.path.insert(0, str(HERE.parents[2]))
import v160_efa_oracle as O  # noqa: E402

ROTS = ("varimax", "quartimax", "equamax", "oblimin", "geominQ", "geominT")


def L(a):
    return np.asarray(a, dtype=float).tolist()


def rot_case(name: str, m: int) -> dict:
    cols, X = O.read_csv(SRC / f"{name}.csv")
    mask, Xc = O.listwise(X)
    R = O.cor(Xc)
    ml = O.fit_ml(R, m)
    A = ml["L"]
    out = {"items": cols, "m": m, "n": int(Xc.shape[0]), "L_unrotated": L(A)}
    for r in ROTS:
        res = O.rotate(A, r, starts=100 if r.startswith("geomin") else 50, seed=3)
        out[r] = {"f": res["f"], "pattern": L(res["pattern"]), "Phi": L(res["Phi"]), "structure": L(res["structure"]),
                  "h2": L(np.diag(res["pattern"] @ res["Phi"] @ res["pattern"].T))}
    pm = O.promax(A)
    out["promax"] = {"pattern": L(pm["pattern"]), "Phi": L(pm["Phi"]), "structure": L(pm["structure"])}
    ob = out["oblimin"]
    P, Phi = np.array(ob["pattern"]), np.array(ob["Phi"])
    W = O.score_weights(R, P, Phi)
    Z = (Xc - Xc.mean(axis=0)) / Xc.std(axis=0, ddof=1)
    out["weights_oblimin"] = {k: L(v) for k, v in W.items()}
    out["scores_oblimin_first5"] = {k: L(Z[:5] @ v) for k, v in W.items()}
    out["score_row_ids"] = (np.flatnonzero(mask) + 1)[:5].tolist()
    rep = P @ Phi @ P.T
    out["oblimin_residual_upper"] = L((R - rep)[np.triu_indices_from(R, 1)])
    return out


def pa_tiny5(ref: dict) -> dict:
    _, X = O.read_csv(SRC / "tiny5.csv")
    n, p = X.shape
    R = O.cor(X)
    obs_p, obs_f = O.eig_desc(R)[0], O.reduced_eigen(R)
    out = {"n": n, "B": 30, "seed": 7, "obs_pca": L(obs_p), "obs_fa": L(obs_f)}
    _, D = O.read_csv(HERE / "pa_draws_tiny5_permutation.csv")
    nulls = {"pca": [], "fa": []}
    for b in range(1, 31):
        rows = D[D[:, 0] == b]
        Xb = np.column_stack([X[rows[j, 2:].astype(int) - 1, j] for j in range(p)])
        Rb = O.cor(Xb)
        nulls["pca"].append(O.eig_desc(Rb)[0])
        nulls["fa"].append(O.reduced_eigen(Rb))
    out["permutation"] = summarize(obs_p, obs_f, nulls)
    _, D = O.read_csv(HERE / "pa_draws_tiny5_normal.csv")
    nulls = {"pca": [], "fa": []}
    for b in range(1, 31):
        Zb = D[D[:, 0] == b][:, 2:]
        Rb = O.cor(Zb)
        nulls["pca"].append(O.eig_desc(Rb)[0])
        nulls["fa"].append(O.reduced_eigen(Rb))
    out["normal"] = summarize(obs_p, obs_f, nulls)
    return out


def summarize(obs_p, obs_f, nulls):
    res = {}
    for crit, obs in (("pca", obs_p), ("fa", obs_f)):
        M = np.array(nulls[crit])
        q = O.pa_from_nulls(obs, M, 0.95)
        mn = O.pa_from_nulls(obs, M, use_mean=True)
        res[f"null_{crit}"] = L(M)
        res[f"q95_{crit}"], res[f"suggested_{crit}_q95"] = L(q["reference"]), q["suggested"]
        res[f"mean_{crit}"], res[f"suggested_{crit}_mean"] = L(mn["reference"]), mn["suggested"]
    return res


if __name__ == "__main__":
    ref = json.loads((HERE / "reference_r.json").read_text())
    cases = {"cont12": rot_case("cont12", 3), "cont24": rot_case("cont24", 4), "pa_tiny5": pa_tiny5(ref)}
    doc = {"generator": "../PF111_factor_matrices/generate.py (datasets); reference.R (PA draws, pinned RNG rule)",
           "seeds": {"pa": 7, "oracle_rotation_starts_numpy": 3, "native_rotation_starts": 5, "bootstrap": 11,
                     "rot_seed_full_sample": 1606},
           "oracle": "tests/v160_efa_oracle.py (numpy " + np.__version__ + ")", "cases": cases}
    (HERE / "expected.json").write_bytes((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    print("ok")
