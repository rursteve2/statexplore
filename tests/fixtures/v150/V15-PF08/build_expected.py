"""V15-PF08: cross-check the native (R) and independent (numpy) per-imputation oracles and write expected.csv.

Oracle agreement rule (per-imputation values; covariances normalized by sqrt(V_aa V_bb), estimates by their SE):
  t tests, OLS / ANCOVA (exact closed forms / QR): 1e-12
  Poisson (production control epsilon 1e-11): estimates 1e-9 SE, covariances 1e-5 (R's vcov uses the working weights
     of the last IRLS iteration, i.e. at the previous estimate: error ~ sqrt(epsilon) = 3e-6)
  logistic (production control = glm default, epsilon 1e-8): estimates 1e-6 SE, covariances 1e-3 (same mechanism,
     sqrt(1e-8) = 1e-4; measured 1.7e-4). This is a property of the inherited production logistic analysis (stats::glm
     defaults), disclosed; the application must reproduce R's values (tolerance class 'fit', 1e-9), not the fully
     converged ones.
expected.csv = the NATIVE values (what the production R route must reproduce), with tolerance classes:
  fit  : per-imputation est / cov / df / n: |delta| <= 1e-9 x scale (SE for est, sqrt(V_aa V_bb) for cov, |value| else)
  N1 (multinomial, production rule 2 = Newton to the MLE vs nnet in the native oracle): fit and pool 1e-5 x scale
  pool : pooled quantities: |delta| <= 1e-9 x scale (SE for qbar / CI bounds / ratio bounds on the log scale,
         |value| otherwise); log p: max(1e-9 |log p|, 1e-12)
"""
from __future__ import annotations

import csv
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
nat = {(r["config"], r["key"]): r["value"] for r in csv.DictReader((HERE / "expected_native.csv").open(encoding="utf-8"))}
py = {(r["config"], r["key"]): float(r["value"]) for r in csv.DictReader((HERE / "expected_python.csv").open(encoding="utf-8"))}
# (estimate tolerance in SE units, covariance tolerance in sqrt(V_aa V_bb) units) per configuration:
#  G1 NB2: MASS::glm.nb default alternation (maxit 25) vs direct joint likelihood maximisation: 1e-5 / 1e-5
#  G2 quasi-Poisson: production control epsilon 1e-11 (covariance at the previous IRLS iterate): 1e-9 / 1e-5
#  G3 Gamma (log link, not canonical: Fisher scoring converges linearly; epsilon 1e-11): 1e-5 / 1e-6
#  N1 multinomial: nnet BFGS (reltol 1e-15) vs Newton to the MLE: 1e-5 / 1e-6
AGREE = {"G1": (1e-5, 1e-5), "G2": (1e-9, 1e-5), "G3": (1e-5, 1e-6), "N1": (1e-5, 1e-6)}
log, bad, worst = [], 0, {}
for (cfg, key), v in py.items():
    a = float(nat[(cfg, key)])
    est_tol, cov_tol = AGREE.get(cfg, (1e-12, 1e-12))
    m = re.match(r"imp(\d)\.cov\[(.+),(.+)\]", key)
    if m:
        i, x, y = m.groups()
        sc = math.sqrt(float(nat[(cfg, f"imp{i}.cov[{x},{x}]")]) * float(nat[(cfg, f"imp{i}.cov[{y},{y}]")]))
        err, tol, typ = abs(a - v) / sc, cov_tol, "cov"
    elif key.endswith(".est"):
        i, term = key[3], key[5:-4]
        err, tol, typ = abs(a - v) / math.sqrt(float(nat[(cfg, f"imp{i}.cov[{term},{term}]")])), est_tol, "est"
    else:
        err, tol, typ = (0.0 if a == v else abs(a - v) / max(abs(a), 1e-300)), (
            1e-5 if cfg == "G1" else 1e-12), key.split(".")[-1]
    worst[(cfg, typ)] = max(worst.get((cfg, typ), 0.0), err)
    if err > tol:
        bad += 1
        log.append(f"DISAGREE {cfg} {key}: native {a!r} python {v!r} (normalized {err:.3g} > {tol})")
# native internal cross-route: mice::pool (via as.mira) == pool.scalar per term
for (cfg, key), v in nat.items():
    if key.startswith("mice_pool."):
        term, k = key[len("mice_pool."):].rsplit(".", 1)
        ref = nat.get((cfg, f"pooled.{term}.{'qbar' if k == 'estimate' else k}"))
        if ref is None or abs(float(ref) - float(v)) > 1e-12 * max(1.0, abs(float(ref))):
            bad += 1
            log.append(f"CROSS-ROUTE DISAGREE {cfg} {key}: {v} vs {ref}")
# second ordinal fit: MASS::polr vs ordinal::clm (same parameterization P(Y <= j) = F(theta_j - x'b))
for (cfg, key), v in nat.items():
    if key.startswith("polr."):
        ref = nat[(cfg, key[len("polr."):])]
        i, term = key.split(".")[1][3], key.split(".", 2)[2][:-4]
        se = math.sqrt(float(nat[(cfg, f"imp{i}.cov[{term},{term}]")]))
        err = abs(float(v) - float(ref)) / se
        worst[(cfg, "polr-vs-clm est")] = max(worst.get((cfg, "polr-vs-clm est"), 0.0), err)
        if err > 1e-6:   # polr: optim BFGS with reltol 1e-15 (its default 1.5e-8 is off by ~2e-4 SE)
            bad += 1
            log.append(f"DISAGREE {cfg} {key}: polr {v} clm {ref}")
rows = []
for (cfg, key), v in sorted(nat.items()):
    if key.startswith("mice_pool.") or key.startswith("polr."):
        continue
    cls = "fit" if key.startswith("imp") else "pool"
    rows.append([cfg, key, v, cls + ("_opt" if cfg == "N1" else "")])
with (HERE / "expected.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["config", "key", "expected", "tolerance_class"])
    w.writerows(rows)
log += [f"worst normalized native-vs-python disagreement: {cfg} {typ}: {e:.3g}" for (cfg, typ), e in sorted(worst.items())]
log.append(f"expected.csv rows: {len(rows)}; disagreements: {bad}")
(HERE / "logs" / "oracle_agreement.log").write_bytes(("\n".join(log) + "\n").encode("utf-8"))
print(log[-1])
sys.exit(1 if bad else 0)
