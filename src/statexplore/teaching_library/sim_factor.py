"""SIM15 (v1.6.0 workstream D, T02): interactive factor extraction / rotation simulation, pattern vs structure.

Population: two common factors with correlation phi; items 1..k load lambda on factor 1, items k+1..2k load lambda on
factor 2, and item 1 also loads c (a cross-loading) on factor 2; uniquenesses 1 - communality (standardized items).
Each replicate draws n multivariate-normal rows, extracts two factors by iterated principal axis (SMC start, change of
the summed communalities < 1e-6, at most 1000 iterations) and rotates them (oblimin gamma = 0 oblique, or varimax
orthogonal; gradient projection, Kaiser normalization, identity + 4 random starts, minimum criterion). Each rotated
solution is aligned to the true pattern (permutation and signs by Tucker congruence: factor order and signs are
arbitrary). Learners see:
  - pattern (regression weights) vs structure (correlations, P Phi): they coincide only when phi = 0;
  - an orthogonal rotation forces phi = 0, so correlated factors leak into the "cross-loadings";
  - small loadings / small n give improper (Heywood) or unstable solutions (counted, never hidden).
Registered in simulate.CATALOG / _RUNNERS (simulate.py imports this module) and through extensions/ws_efa SIM_IDS.
Illustrative: the data are synthetic and the truths known only in the simulation.
"""
from __future__ import annotations

import itertools
import math

import numpy as np

SIM_ID = "SIM15"
TOL, MAX_ITER, GPA_EPS, GPA_MAXIT = 1e-6, 1000, 1e-5, 1000


# ---- population ---------------------------------------------------------------------------------------------------

def population(k: int, lam: float, c: float, phi: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(Lambda, Phi, Sigma) of the two-factor population; raises ValueError when a uniqueness would be <= 0."""
    L = np.zeros((2 * k, 2))
    L[:k, 0] = lam
    L[k:, 1] = lam
    L[0, 1] = c
    Phi = np.array([[1.0, phi], [phi, 1.0]])
    h2 = np.sum((L @ Phi) * L, axis=1)
    if np.any(h2 >= 1):
        raise ValueError(f"the population communality of item 1 is {h2.max():.3f} >= 1: lower the loading, the "
                         "cross-loading or the factor correlation")
    Sigma = L @ Phi @ L.T
    np.fill_diagonal(Sigma, 1.0)
    return L, Phi, Sigma


# ---- extraction and rotation (numpy) ------------------------------------------------------------------------------

def paf(R: np.ndarray, m: int) -> tuple[np.ndarray, bool, int]:
    """Iterated principal axis: (loadings, converged, iterations). Heywood (communality >= 1) -> converged False."""
    h2 = 1 - 1 / np.diag(np.linalg.inv(R))
    Rr = R.copy()
    comm = h2.sum()
    for it in range(1, MAX_ITER + 1):
        np.fill_diagonal(Rr, h2)
        w, V = np.linalg.eigh(Rr)
        idx = np.argsort(w)[::-1][:m]
        if np.any(w[idx] <= 0):
            return V[:, idx], False, it
        L = V[:, idx] * np.sqrt(w[idx])
        h2 = np.sum(L ** 2, axis=1)
        if np.any(h2 >= 1):
            return L, False, it
        if abs(h2.sum() - comm) < TOL:
            return L, True, it
        comm = h2.sum()
    return L, False, MAX_ITER


def _vgq(L: np.ndarray, method: str) -> tuple[float, np.ndarray]:
    if method == "varimax":
        L2 = L ** 2
        QL = L2 - L2.mean(axis=0)
        return -float(np.sum(QL ** 2)) / 4, -L * QL
    L2 = L ** 2                                         # quartimin (oblimin gamma = 0)
    N = np.ones((L.shape[1], L.shape[1])) - np.eye(L.shape[1])
    return float(np.sum(L2 * (L2 @ N))) / 4, L * (L2 @ N)


def gpa(A: np.ndarray, T: np.ndarray, method: str) -> tuple[np.ndarray, np.ndarray, float, bool]:
    """Gradient projection rotation (Jennrich 2001 / 2002) of Kaiser-normalized A from start T.
    Returns (pattern, Phi, criterion, converged)."""
    h = np.sqrt(np.sum(A ** 2, axis=1))
    An = A / h[:, None]
    oblique = method == "oblimin"
    al = 1.0

    def load(T):
        return An @ np.linalg.inv(T).T if oblique else An @ T

    L = load(T)
    f, Gq = _vgq(L, method)
    if oblique:
        G = -(L.T @ Gq @ np.linalg.inv(T)).T
    else:
        G = An.T @ Gq
    conv = False
    for _ in range(GPA_MAXIT + 1):
        if oblique:
            Gp = G - T @ np.diag(np.sum(T * G, axis=0))
        else:
            M = T.T @ G
            Gp = G - T @ ((M + M.T) / 2)
        s = math.sqrt(float(np.sum(Gp ** 2)))
        if s < GPA_EPS:
            conv = True
            break
        al *= 2
        for _ in range(11):
            X = T - al * Gp
            if oblique:
                Tt = X / np.sqrt(np.sum(X ** 2, axis=0))
            else:
                U, _d, Vt = np.linalg.svd(X)
                Tt = U @ Vt
            Lt = load(Tt)
            ft, Gqt = _vgq(Lt, method)
            if ft < f - 0.5 * s ** 2 * al:
                break
            al /= 2
        T, L, f, Gq = Tt, Lt, ft, Gqt
        G = -(L.T @ Gq @ np.linalg.inv(T)).T if oblique else An.T @ Gq
    P = L * h[:, None]
    Phi = T.T @ T if oblique else np.eye(T.shape[1])
    return P, Phi, f, conv


def rotate(A: np.ndarray, method: str, rng) -> tuple[np.ndarray, np.ndarray, bool]:
    m = A.shape[1]
    starts = [np.eye(m)] + [np.linalg.qr(rng.normal(size=(m, m)))[0] for _ in range(4)]
    best = None
    for T0 in starts:
        P, Phi, f, ok = gpa(A, T0, method)
        if ok and (best is None or f < best[2] - 1e-12):
            best = (P, Phi, f)
    if best is None:
        return A, np.eye(m), False
    return best[0], best[1], True


def align(P: np.ndarray, Phi: np.ndarray, target: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Permute / reflect the columns of P (and Phi) to the target pattern: (P, Phi, congruences)."""
    C = (target.T @ P) / np.sqrt(np.outer(np.sum(target ** 2, 0), np.sum(P ** 2, 0)))
    m = P.shape[1]
    perm = max(itertools.permutations(range(m)), key=lambda pp: sum(abs(C[i, j]) for i, j in enumerate(pp)))
    s = np.array([1.0 if C[i, j] >= 0 else -1.0 for i, j in enumerate(perm)])
    P2 = P[:, perm] * s
    Phi2 = Phi[np.ix_(perm, perm)] * np.outer(s, s)
    return P2, Phi2, np.array([abs(C[i, j]) for i, j in enumerate(perm)])


# ---- catalog -------------------------------------------------------------------------------------------------------

def spec():
    from .simulate import SimSpec, _c

    return SimSpec(
        SIM_ID, "Factor extraction and rotation: pattern vs structure",
        "Principal-axis extraction, oblique (oblimin) vs orthogonal (varimax) rotation, pattern coefficients vs "
        "structure coefficients (P Phi), factor correlation, sign / order indeterminacy, improper solutions; used by the "
        "PCA / EFA lessons (method.F02, method.F07) and the Factor Analysis workspace.",
        (_c("n", "Respondents per sample", "int", 300, 30, 5000),
         _c("k", "Items per factor", "int", 4, 3, 10),
         _c("loading", "Main loading (lambda)", "float", 0.7, 0.1, 0.95),
         _c("cross", "Cross-loading of item 1 on factor 2 (c)", "float", 0.0, -0.6, 0.6),
         _c("phi", "Factor correlation (phi)", "float", 0.4, -0.9, 0.9),
         _c("rotation", "Rotation", "choice", "oblimin", choices=(("oblimin", "Oblimin (oblique, gamma = 0)"),
                                                                 ("varimax", "Varimax (orthogonal)"))),
         _c("reps", "Repeated samples (replications)", "int", 200, 20, 2000)),
        "Two correlated common factors, multivariate-normal standardized items, simple structure plus one optional "
        "cross-loading; principal-axis extraction with two factors (the true number).",
        "Illustrative: synthetic data with a known factor structure. In real data the number of factors, the "
        "extraction and the rotation are your explicit choices; rotations are not unique and no loading cutoff is "
        "universal.")


def check(p) -> None:
    from .simulate import SimError

    try:
        population(p["k"], p["loading"], p["cross"], p["phi"])
    except ValueError as e:
        raise SimError(str(e)) from None


def notes(p) -> list[str]:
    lam, c, phi, k = p["loading"], p["cross"], p["phi"], p["k"]
    out = [f"True pattern: item 1 loads {lam:g} on factor 1 and {c:g} on factor 2; item {k + 1} loads {lam:g} on "
           f"factor 2 and 0 on factor 1.",
           f"True structure (P Phi): item {k + 1} correlates {lam * phi:.3f} with factor 1 (= lambda x phi) although "
           f"its pattern coefficient there is 0; item 1 correlates {lam * phi + c:.3f} with factor 2."]
    if abs(phi) < 1e-12:
        out.append("phi = 0: pattern and structure coincide, and an orthogonal rotation loses nothing.")
    elif p["rotation"] == "varimax":
        out.append(f"Varimax forces phi = 0 while the true phi is {phi:g}: the factor correlation reappears as "
                   "spurious cross-loadings (non-zero pattern coefficients on the other factor).")
    else:
        out.append(f"Oblimin estimates phi (true {phi:g}); report the PATTERN, the STRUCTURE and Phi, labelled.")
    if abs(c) > 1e-12:
        out.append(f"With a true cross-loading ({c:g}) the rotation criterion prefers a simpler solution than the "
                   "population one: compare the mean estimates with the truths (rotation-method bias, not sampling "
                   "error).")
    if phi < 0:
        out.append("A negative phi flips the sign of the structure coefficients on the other factor; factor signs "
                   "themselves are arbitrary (here aligned to the truth).")
    return out


def run(p, rng, ctl):
    from .simulate import _blank, _hist, _mean_q, _payload, _prop_q, _vline

    check(p)
    n, k, lam, c, phi, rot = p["n"], p["k"], p["loading"], p["cross"], p["phi"], p["rotation"]
    Ltrue, Phitrue, Sigma = population(k, lam, c, phi)
    Strue = Ltrue @ Phitrue
    chol = np.linalg.cholesky(Sigma)
    p11, p12, sk1, ph, cong, fails = [], [], [], [], [], 0
    for b in ctl.chunks():
        for _ in range(b):
            X = rng.normal(size=(n, 2 * k)) @ chol.T
            R = np.corrcoef(X, rowvar=False)
            A, ok, _it = paf(R, 2)
            if not ok:
                fails += 1
                continue
            P, Phi, ok = rotate(A, rot, rng)
            if not ok:
                fails += 1
                continue
            P, Phi, cg = align(P, Phi, Ltrue)
            S = P @ Phi
            p11.append(P[0, 0]); p12.append(P[0, 1]); sk1.append(S[k, 0]); ph.append(Phi[0, 1]); cong.append(cg.min())
    res = _blank()
    res.reps_completed = len(p11)
    res.failures = fails
    if fails:
        res.failure_notes.append(f"{fails} replicate(s) gave an improper (Heywood) or unconverged solution and were "
                                 "excluded (counted, never redrawn).")
    if not p11:
        res.notes = notes(p)
        res.payload = _payload("No proper solution", "loading", [], "Every replicate failed.")
        return res
    p11, p12, sk1, ph, cong = (np.asarray(x) for x in (p11, p12, sk1, ph, cong))
    res.one_sample = {"pattern_item1_f1": float(p11[0]), "pattern_item1_f2": float(p12[0]),
                      "structure_item_k1_f1": float(sk1[0]), "phi": float(ph[0])}
    res.empirical = {"mean_pattern_item1_f1": _mean_q(p11), "mean_pattern_item1_f2": _mean_q(p12),
                     "mean_structure_item_k1_f1": _mean_q(sk1), "mean_phi": _mean_q(ph),
                     "share_congruence_095": _prop_q(cong >= 0.95)}
    res.reference = {"true_pattern_item1_f1": {"value": lam, "kind": "known truth (simulation only)"},
                     "true_pattern_item1_f2": {"value": c, "kind": "known truth (simulation only)"},
                     "true_structure_item_k1_f1": {"value": float(Strue[k, 0]), "kind": "known truth (simulation only)"},
                     "true_phi": {"value": phi, "kind": "known truth (simulation only)"}}
    res.labels = {"mean_pattern_item1_f1": "Mean pattern coefficient, item 1 on factor 1",
                  "mean_pattern_item1_f2": "Mean pattern coefficient (cross-loading), item 1 on factor 2",
                  "mean_structure_item_k1_f1": f"Mean STRUCTURE coefficient, item {k + 1} on factor 1",
                  "mean_phi": "Mean estimated factor correlation" + (" (0 by construction: orthogonal)"
                                                                     if rot == "varimax" else ""),
                  "share_congruence_095": "Share of samples with both factors recovered (congruence >= 0.95)"}
    res.notes = notes(p)
    res.payload = _payload(f"Pattern vs structure over {len(p11):,} samples (n = {n}, {rot})", "coefficient",
                           [_hist(p12, label="pattern: item 1 on factor 2"),
                            _hist(sk1, label=f"structure: item {k + 1} on factor 1"),
                            _vline(c, "true pattern (cross-loading)"),
                            _vline(float(Strue[k, 0]), "true structure (lambda x phi)")],
                           f"Histograms of {len(p11):,} estimates; true cross-loading {c:g}, true structure "
                           f"coefficient {Strue[k, 0]:.3f}.")
    return res


def draws(p) -> int:
    return p["reps"] * (p["n"] * 2 * p["k"] + 32)


def register(catalog, runners, checks, draw_fns) -> None:
    catalog[SIM_ID] = spec()
    runners[SIM_ID] = run
    checks[SIM_ID] = check
    draw_fns[SIM_ID] = draws
