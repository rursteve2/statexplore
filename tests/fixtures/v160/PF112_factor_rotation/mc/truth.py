"""Population oblimin solution of the cont12 DGP with the independent numpy oracle (tests/v160_efa_oracle.py)."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
import v160_efa_oracle as O  # noqa: E402

t = json.loads((HERE.parents[1] / "PF111_factor_matrices" / "generating_truth.json").read_text())["truth"]["cont12"]
L, Phi = np.array(t["Lambda"]), np.array(t["Phi"])
Sigma = L @ Phi @ L.T
np.fill_diagonal(Sigma, 1.0)
fit = O.fit_ml(Sigma, 3)
rot = O.rotate(fit["L"], "oblimin", starts=50, seed=1)
P, Ph = O.postprocess(rot["pattern"], rot["Phi"])
La, Pha, cong, _ = O.align(P, L, Ph)
out = {"Sigma": Sigma.tolist(), "P_star": La.tolist(), "Phi_star": Pha.tolist(), "F_ml_population": fit["F"],
       "congruence_P_star_vs_generating": cong.tolist(), "criterion": rot["f"]}
(HERE / "truth.json").write_bytes(json.dumps(out, indent=1).encode())
print(json.dumps({k: out[k] for k in ("F_ml_population", "congruence_P_star_vs_generating", "criterion")}))
print(np.round(Pha, 4))
