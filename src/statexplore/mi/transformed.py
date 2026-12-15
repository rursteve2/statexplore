"""Pooled bounded coefficients on a transformed scale after MI (v1.6.0 I05; MI-R16 / mi_pool:alpha superseded
conditionally). Never Rubin's rules on the raw bounded scale (`i05.pool.bounded_naive`).

Routes and within-imputation variances (pinned in tests/fixtures/v160/PF123_mi_calibration/PREDECLARED.md C3 before
any calibration replicate; docs/v1.6.0/WS_MI_NOTES.md section I05):

* alpha (Cronbach, raw, sample covariance with n - 1): theta = ln(1 - alpha), U = Var(alpha) / (1 - alpha)^2 with
  the normal-theory asymptotic variance of van Zyl, Neudecker & Nel (2000):
  Var = 2 k^2 / ((k - 1)^2 (1'S1)^3) [ (1'S1)(tr S^2 + (tr S)^2) - 2 tr S (1'S^2 1) ] / n.
  (CONTRACTS.md named a bootstrap within-variance; the closed-form normal-theory variance is used instead - same
  estimand, deterministic, independently checkable; deviation recorded in the WS notes.)
* ICC(1), balanced one-way random-effects design (k rows per cluster, J clusters): z = 0.5 ln((1 + (k - 1) ICC) /
  (1 - ICC)), U = k / (2 (k - 1) (J - 2)) (Fisher 1925).
* Variance components of the same design: sigma_w^2 = MSW, U(log) = 2 / (N - J); sigma_b^2 = (MSB - MSW) / k,
  U(log) = [2 MSB^2 / (J - 1) + 2 MSW^2 / (N - J)] / (k^2 sigma_b^4).
Pooling: Rubin with complete-data df = Inf (Rubin 1987 df); interval back-transformed. Refusals: a coefficient
outside the transform's domain or a boundary variance (sigma_b^2 <= 0) in ANY imputation (`i05.pool.singular`), a
missing / nonfinite within variance (`i05.pool.missing_within_var`), unbalanced clusters for ICC / variance
components (`i05.pool.singular` with detail), raw-scale pooling (`i05.pool.bounded_naive`).
Release gate (OWN-160-09): each route ships only if its predeclared calibration (C3) passed - CALIBRATION below; a
FAILED route is a typed refusal (`i05.pool.calibration_failed`) with the evidence id.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
import pandas as pd

from . import pooling as P
from . import routes as RT

ROUTE_VERSION = "v1.6.0-transformed-1"
# predeclared calibration verdicts (PF123 C3): "PASS" | "FAIL" | "NOT_RUN"; set from the evidence, never by hand-tuning
CALIBRATION = {"alpha": "FAIL", "icc1": "FAIL", "vc_oneway": "FAIL"}   # PF123 C3 (RESULTS.md): bias bands failed
CALIBRATION_EVIDENCE = "tests/fixtures/v160/PF123_mi_calibration (C3)"
KINDS = ("alpha", "icc1", "vc_oneway")


def _refuse(rid: str, detail: str, **extra: Any) -> dict[str, Any]:
    from ..core.refusals import lookup

    d = lookup(rid)
    rec = {"schema": RT.RESULT_SCHEMA_V11, "status": "refused", "reason": rid, "capability_id": rid,
           "message": d.reason + (f": {detail}" if detail else "") + f" [{rid}]. Supported alternative: {d.alternative}",
           "pooling_version": P.POOLING_VERSION, "routes_version": ROUTE_VERSION}
    rec.update(extra)
    return rec


# ---------------------------------------------------------------------------------------------- per-imputation stats

def alpha_stats(X: np.ndarray) -> tuple[float, float]:
    """(alpha, normal-theory asymptotic variance) of an n x k complete item matrix."""
    n, k = X.shape
    S = np.cov(X, rowvar=False, ddof=1)
    one = np.ones(k)
    tot = float(one @ S @ one)
    tr = float(np.trace(S))
    alpha = k / (k - 1) * (1.0 - tr / tot)
    S2 = S @ S
    var = (2 * k * k / ((k - 1) ** 2 * tot ** 3)) * (tot * (float(np.trace(S2)) + tr * tr) - 2 * tr * float(one @ S2 @ one)) / n
    return alpha, var


def oneway(y: np.ndarray, g: np.ndarray) -> dict[str, float]:
    """Balanced one-way ANOVA mean squares (raises ValueError when unbalanced)."""
    labels, inv, counts = np.unique(g, return_inverse=True, return_counts=True)
    if len(set(counts.tolist())) != 1:
        raise ValueError(f"unbalanced clusters (sizes {sorted(set(counts.tolist()))})")
    J, k = len(labels), int(counts[0])
    N = J * k
    means = np.bincount(inv, weights=y) / k
    grand = y.mean()
    msb = k * float(((means - grand) ** 2).sum()) / (J - 1)
    msw = float(((y - means[inv]) ** 2).sum()) / (N - J)
    return {"J": J, "k": k, "N": N, "msb": msb, "msw": msw}


def icc_stats(a: dict[str, float]) -> dict[str, float]:
    k, J = a["k"], a["J"]
    icc = (a["msb"] - a["msw"]) / (a["msb"] + (k - 1) * a["msw"])
    return {"icc": icc, "u_z": k / (2.0 * (k - 1) * (J - 2))}


# ---------------------------------------------------------------------------------------------- transforms

def _z(icc: float, k: int) -> float:
    return 0.5 * math.log((1 + (k - 1) * icc) / (1 - icc))


def _inv_z(z: float, k: int) -> float:
    if z == math.inf:
        return 1.0
    if z == -math.inf:
        return -1.0 / (k - 1)
    e = math.exp(2 * z)
    return (e - 1) / (e + k - 1)


def _back(kind: str, x: float, k: int = 0) -> float:
    if kind == "alpha":
        return 1.0 - math.exp(x) if x != -math.inf else 1.0
    if kind == "icc1":
        return _inv_z(x, k)
    return math.exp(x) if x != -math.inf else 0.0


# ---------------------------------------------------------------------------------------------- route

def run(ds: Any, kind: str, completed: Sequence[pd.DataFrame], identity: Any = None, *, items: Sequence[str] = (),
        outcome: str = "", cluster: str = "", level: float = 0.95, scale: str = "transformed") -> dict[str, Any]:
    """The pooled record (schema 1.1) of a bounded coefficient. Pure numpy (no R)."""
    identity = identity or RT.SetIdentity()
    spec = {"production_key": f"mi_{kind}", "variables": {"items": list(items)} if kind == "alpha" else
            {"outcome": [outcome], "group": [cluster]}, "options": {"scale": scale}, "level": level}
    base = dict(spec=spec, identity=identity.to_dict(), m=len(completed), production_key=f"mi_{kind}", level=level)
    if kind not in KINDS:
        return _refuse("i05.pool.bounded_naive", f"unknown coefficient {kind!r}", **base)
    if scale != "transformed":
        return _refuse("i05.pool.bounded_naive", f"requested scale {scale!r}", **base)
    if CALIBRATION.get(kind) == "FAIL":
        return _refuse("i05.pool.calibration_failed", f"{kind}: see {CALIBRATION_EVIDENCE}", **base)
    if not identity.is_complete:
        return _refuse("i05.pool.missing_within_var", "the imputation set is not complete", **base)
    names = list(items) if kind == "alpha" else [outcome, cluster]
    try:
        frames = RT.check_completed(ds, names, completed, design_vars=[] if kind == "alpha" else [cluster])
    except RT.RouteRefusal as r:
        return _refuse("i05.pool.missing_within_var", r.message, **base)
    if kind == "alpha" and len(items) < 2:
        return _refuse("i05.pool.singular", "alpha needs at least 2 items", **base)
    per, Q, U = [], [], []
    k_size = 0
    for i, f in enumerate(frames, start=1):
        rec: dict[str, Any] = {"imputation": i}
        try:
            if kind == "alpha":
                X = np.column_stack([pd.to_numeric(f[c]).to_numpy(dtype=float) for c in items])
                a, v = alpha_stats(X)
                rec.update(coefficient=a, variance=v, n=int(X.shape[0]))
                if not (a < 1.0) or not math.isfinite(a):
                    raise ArithmeticError(f"alpha = {a!r} outside the domain of ln(1 - alpha)")
                q, u = math.log(1.0 - a), v / (1.0 - a) ** 2
            else:
                y = pd.to_numeric(f[outcome]).to_numpy(dtype=float)
                g = f[cluster].to_numpy()
                a_ = oneway(y, g)
                k_size = a_["k"]
                rec.update({kk: a_[kk] for kk in ("J", "k", "N", "msb", "msw")})
                if kind == "icc1":
                    st = icc_stats(a_)
                    rec.update(coefficient=st["icc"])
                    if not (-1.0 / (a_["k"] - 1) < st["icc"] < 1.0) or a_["J"] <= 2:
                        raise ArithmeticError(f"ICC = {st['icc']!r} outside the z-transform domain")
                    q, u = _z(st["icc"], a_["k"]), st["u_z"]
                else:
                    sb = (a_["msb"] - a_["msw"]) / a_["k"]
                    rec.update(sigma_b2=sb, sigma_w2=a_["msw"])
                    if not sb > 0 or not a_["msw"] > 0:
                        raise ArithmeticError(f"boundary variance component (sigma_b^2 = {sb!r})")
                    ub = (2 * a_["msb"] ** 2 / (a_["J"] - 1) + 2 * a_["msw"] ** 2 / (a_["N"] - a_["J"])) / \
                        (a_["k"] ** 2 * sb * sb)
                    q, u = [math.log(sb), math.log(a_["msw"])], [ub, 2.0 / (a_["N"] - a_["J"])]
        except ValueError as e:
            return _refuse("i05.pool.singular", f"imputation {i}: {e}", per_imputation=per, **base)
        except ArithmeticError as e:
            per.append(rec | {"status": "boundary", "error": str(e)})
            return _refuse("i05.pool.singular", f"imputation {i}: {e}", per_imputation=per, **base)
        uu = u if isinstance(u, list) else [u]
        if not all(math.isfinite(x) and x > 0 for x in uu):
            return _refuse("i05.pool.missing_within_var", f"imputation {i}", per_imputation=per, **base)
        rec["status"] = "ok"
        per.append(rec)
        Q.append(q if isinstance(q, list) else [q])
        U.append(uu)
    labels = {"alpha": ["ln(1 - alpha)"], "icc1": ["z(ICC)"], "vc_oneway": ["log sigma_b^2", "log sigma_w^2"]}[kind]
    coef = {"alpha": ["alpha"], "icc1": ["ICC(1)"], "vc_oneway": ["sigma_b^2 (between)", "sigma_w^2 (within)"]}[kind]
    terms = []
    for j, lab in enumerate(labels):
        s = P.pool_scalar([q[j] for q in Q], [u[j] for u in U], math.inf, level=level)
        e = {"term": coef[j], "term_r": lab, **s.to_dict()}
        if s.ok:
            lo, hi = _back(kind, s.ci_low, k_size), _back(kind, s.ci_high, k_size)
            est = _back(kind, s.qbar, k_size)
            if kind == "alpha":           # ln(1 - alpha) decreases in alpha: the bounds swap
                lo, hi = hi, lo
            e["coefficient"] = {"name": coef[j], "estimate": est, "ci_low": lo, "ci_high": hi,
                                "method": f"inverse of the {lab} transform applied to the pooled estimate and bounds"}
            e["ratio"] = e["coefficient"]           # the standard display column of back-transformed values
            if kind == "vc_oneway":                 # 'log variance = 0' (variance = 1) is not a hypothesis of interest
                e["p"] = e["log_p"] = None
            else:
                e["null_meaning"] = "alpha = 0" if kind == "alpha" else "ICC = 0"
        terms.append(e)
    route = {"alpha": "I05.pool.alpha.transformed", "icc1": "I05.pool.icc.fisher_z",
             "vc_oneway": "I05.pool.variance_components.log"}[kind]
    out = {"schema": RT.RESULT_SCHEMA_V11, "route_id": route, "capability_id": route, "production_key": f"mi_{kind}",
           "spec": spec, "identity": identity.to_dict(), "m": len(frames), "level": level, "terms": terms,
           "per_imputation": [p | {"estimates": {coef[0]: p.get("coefficient", p.get("sigma_b2"))}} for p in per],
           "ratio_name": "coefficient", "scale": labels[0], "df_com": "Inf", "df_convention": "Rubin (1987) df on the transformed scale (complete-data df infinite)",
           "estimand": {"alpha": "Cronbach's alpha of the items (raw covariance)",
                        "icc1": "ICC(1) of a balanced one-way random-effects design",
                        "vc_oneway": "between- and within-cluster variance components (balanced one-way design)"}[kind],
           "pooling_version": P.POOLING_VERSION, "pooling_reference": P.REFERENCE, "routes_version": ROUTE_VERSION,
           "calibration": {"status": CALIBRATION.get(kind), "evidence": CALIBRATION_EVIDENCE},
           "notes": ["Pooled on the transformed scale (never Rubin on the bounded coefficient); the interval is the "
                     "back-transformed pooled interval, not an average of per-imputation intervals."],
           "sample_flow": RT.sample_flow(ds, names, frames), "data_hashes": [RT.frame_hash(f) for f in frames]}
    if CALIBRATION.get(kind) != "PASS":
        out["notes"].append(f"Calibration status of this route: {CALIBRATION.get(kind)} ({CALIBRATION_EVIDENCE}).")
    out["status"] = "ok" if all(t["status"] == "ok" for t in terms) else "nonestimable"
    return out
