"""Independent reference values for four survival extensions (numpy/scipy only). Run: python make_reference.py

Fine-Gray, start-stop Cox, delayed entry and accelerated failure time. Formulas and conventions are in README.md.
Reads cohort.csv and admissions.csv from ../survival, writes the other CSVs and expected.json next to this file.
Set RSCRIPT (path of Rscript) and R_LIBS to refresh the cmprsk block; otherwise the stored block is kept.
"""
import importlib.util
import json
import os
import platform
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy.optimize import brentq, minimize
from scipy.special import log_ndtr
from scipy.stats import chi2, norm

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "survival"
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("base_reference", BASE / "make_reference.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
check, CHECKS, maxabs, clean, crossing = base.check, base.CHECKS, base.maxabs, base.clean, base.crossing
cgrad, num_information, Z = base.cgrad, base.num_information, base.Z
SEED = 19102
TIES = ("efron", "breslow")


# ================================================================ inputs
def make_inputs():
    rng = np.random.default_rng(SEED)
    # --- start-stop: hazard per integer day, predictor "treated" switches 0 -> 1 at most once
    rows, pid = [], 0
    while pid < 150:
        age = round(float(np.clip(rng.normal(65, 10), 35, 92)), 1)
        site = str(rng.choice(["north", "south", "west"], p=[.4, .35, .25]))
        entry = int(rng.integers(1, 9)) if rng.random() < .25 else 0
        switch = int(rng.integers(2, 20)) if rng.random() < .6 else 999
        end = int(min(40, np.ceil(rng.exponential(35))))
        event, t = 0, 0
        while t < end:
            t += 1
            lp = .03 * (age - 65) - .8 * (t > switch) + dict(north=0, south=.4, west=-.3)[site]
            if rng.random() < .045 * np.exp(lp):
                event = 1
                break
        if t <= entry:                       # never under observation: not in the table
            continue
        pid += 1
        cuts = {switch} if entry < switch < t else set()
        room = [c for c in range(entry + 1, t) if c not in cuts]
        extra = min(int(rng.integers(0, 3)), len(room))
        cuts |= {int(c) for c in rng.choice(room, extra, replace=False)} if extra else set()
        edge = [entry] + sorted(cuts) + [t]
        for a, b in zip(edge[:-1], edge[1:]):
            rows.append(dict(id=pid, start=a, stop=b, event=event if b == t else 0,
                             treated=int(a >= switch), age=age, site=site))
    pd.DataFrame(rows).to_csv(HERE / "startstop.csv", index=False, lineterminator="\n")

    # --- delayed entry: only persons whose exit is after their entry are seen
    rows = []
    while len(rows) < 120:
        g = int(rng.random() < .5)
        entry = 0 if rng.random() < .45 else int(rng.integers(1, 21))
        t = int(np.ceil(rng.exponential(1 / (.035 * np.exp(.6 * g)))))
        c = entry + int(np.ceil(min(rng.exponential(45), 40)))
        if min(t, c) <= entry:
            continue
        rows.append(dict(id=len(rows) + 1, entry=entry, exit=min(t, c), event=int(t <= c), group=g))
    pd.DataFrame(rows).to_csv(HERE / "lateentry.csv", index=False, lineterminator="\n")
    tiny = [("early_zero", 0, 2, 1), ("early_zero", 2, 5, 1), ("early_zero", 3, 6, 0), ("early_zero", 3, 7, 1),
            ("early_zero", 4, 8, 1), ("gap", 0, 2, 1), ("gap", 0, 3, 1), ("gap", 0, 4, 0), ("gap", 5, 7, 1),
            ("gap", 5, 9, 0), ("gap", 6, 10, 1)]
    pd.DataFrame([dict(example=e, id=i + 1, entry=a, exit=b, event=d) for i, (e, a, b, d) in enumerate(tiny)]
                 ).to_csv(HERE / "tiny_lateentry.csv", index=False, lineterminator="\n")

    # --- accelerated failure time
    n = 150
    g = rng.permutation(np.repeat([0, 1], n // 2))
    age = np.round(np.clip(rng.normal(60, 12, n), 25, 90), 1)
    t = np.exp(3.2 + .45 * g - .015 * (age - 60) + .7 * np.log(rng.exponential(1, n)))
    c = rng.uniform(5, 85, n)
    pd.DataFrame(dict(id=np.arange(1, n + 1), time=np.maximum(np.round(np.minimum(t, c), 3), .001),
                      event=(t <= c).astype(int), group=g, age=age)).to_csv(HERE / "aft.csv", index=False, lineterminator="\n")
    return [pd.read_csv(p) for p in (BASE / "admissions.csv", BASE / "cohort.csv", HERE / "startstop.csv",
                                     HERE / "lateentry.csv", HERE / "tiny_lateentry.csv", HERE / "aft.csv")]


# ================================================================ weighted start-stop Cox
def cells(start, stop, event, strata, weight=None):
    """One entry per (stratum, event time): event rows and the weight of every row (0 = not at risk)."""
    out = []
    for s in np.unique(strata):
        for t in np.unique(stop[event & (strata == s)]):
            at = (strata == s) & (start < t) & (stop >= t) if weight is None else None
            w = at.astype(float) if weight is None else weight(t)
            out.append(dict(stratum=s, t=t, D=np.flatnonzero(event & (strata == s) & (stop == t)), w=w))
    return out


def pieces(b, X, C, ties):
    """Score, information, step means and denominators for each cell. Event rows carry weight 1."""
    r = np.exp(X @ b)
    out = []
    for c in C:
        D, d, wr = c["D"], len(c["D"]), c["w"] * r
        xd, rd = X[D], r[D]
        info, den, mean = np.zeros((X.shape[1],) * 2), [], []
        for l in range(d):
            f = l / d if ties == "efron" else 0.
            s0 = wr.sum() - f * rd.sum()
            m = (wr @ X - f * rd @ xd) / s0
            info += ((X - m).T * wr @ (X - m) - f * (xd - m).T * rd @ (xd - m)) / s0
            den.append(s0)
            mean.append(m)
        out.append(dict(stratum=c["stratum"], t=c["t"], d=d, D=D, w=c["w"], U=xd.sum(0) - np.sum(mean, 0),
                        I=info, den=np.array(den), mean=np.array(mean)))
    return out


def loglik(b, X, start, stop, event, strata, ties, row_weight=None, case_weight=None, g=None):
    """Second coding, row by row from the definition; complex-safe. row_weight multiplies exp(x'b) in the
    denominators. case_weight v also multiplies the event terms (Efron steps use the mean v of the events).
    g(t): adds X*g(t) terms, b = (beta, theta)."""
    n, p, tot = len(stop), X.shape[1], 0.
    rw = np.ones(n) if row_weight is None else row_weight
    v = np.ones(n) if case_weight is None else case_weight
    for s in np.unique(strata):
        here = strata == s
        for t in np.unique(stop[event & here]):
            eta = X @ (b if g is None else b[:p] + b[p:] * g[t])
            risk, dead = here & (start < t) & (t <= stop), here & event & (stop == t)
            e = v * rw * np.exp(eta)
            a, c, d = e[risk].sum(), e[dead].sum(), int(dead.sum())
            tot = tot + (v[dead] * eta[dead]).sum()
            for l in range(d):
                tot = tot - v[dead].mean() * np.log(a - (l / d * c if ties == "efron" else 0))
    return tot


def newton(UI, f, p):
    b = np.zeros(p)
    ll = f(b)
    for _ in range(60):
        U, I = UI(b)
        step = np.linalg.solve(I, U)
        while f(b + step) < ll - 1e-9:
            step = step / 2
        b = b + step
        ll = f(b)
        if maxabs(step * np.sqrt(np.diag(I))) < 1e-12:
            break
    return b


def coef_table(names, b, se, ratio="hazard_ratio", short="hr"):
    return {k: {"coef": b[j], "se": se[j], "z": b[j] / se[j], "p": chi2.sf((b[j] / se[j]) ** 2, 1),
                "lower": b[j] - Z * se[j], "upper": b[j] + Z * se[j], ratio: np.exp(b[j]),
                f"{short}_lower": np.exp(b[j] - Z * se[j]), f"{short}_upper": np.exp(b[j] + Z * se[j])}
            for j, k in enumerate(names)}


def fit(name, X, C, ties, f):
    """Newton on pieces(); f is the separately coded log likelihood used for all derivative checks."""
    p = X.shape[1]

    def UI(b):
        P = pieces(b, X, C, ties)
        return sum(q["U"] for q in P), sum(q["I"] for q in P)
    b = newton(UI, f, p)
    zero = np.zeros(p)
    (U, I), (U0, I0) = UI(b), UI(zero)
    V = np.linalg.inv(I)
    se = np.sqrt(np.diag(V))
    for where, x, J in (("maximum", b, I), ("zero", zero, I0)):
        s = np.sqrt(np.diag(J))
        check(f"{name}: information vs numerical second derivative at {where} (correlation scale)",
              maxabs((J - num_information(f, x, se)) / np.outer(s, s)), 1e-8)
    check(f"{name}: |gradient*SE| at solution (complex step)", maxabs(cgrad(f, b) * se), 1e-9)
    check(f"{name}: score at zero vs complex step (times SE)", maxabs((cgrad(f, zero) - U0) * se), 1e-10)
    o = minimize(lambda u: -f(u * se), np.where(np.arange(p) % 2, -1., 1.), method="BFGS",
                 jac=lambda u: -cgrad(f, u * se) * se, options=dict(gtol=1e-9))
    check(f"{name}: second optimiser and start, coefficient difference / SE", maxabs(o.x - b / se), 1e-6)
    ll, ll0 = float(f(b)), float(f(zero))
    stat = dict(likelihood_ratio=2 * (ll - ll0), wald=b @ I @ b, score=U0 @ np.linalg.solve(I0, U0))
    return dict(b=b, V=V, I=I, se=se, ll=ll, ll0=ll0, U=U,
                tests={k: dict(chi_square=x, df=p, p=chi2.sf(x, p)) for k, x in stat.items()})


def cox(name, X, names, start, stop, event, strata=None, ties="efron"):
    X, start, stop = np.asarray(X, float), np.asarray(start), np.asarray(stop)
    event = np.asarray(event, bool)
    strata = np.zeros(len(stop), int) if strata is None else np.asarray(strata)
    args = (X, start, stop, event, strata, ties)
    C = cells(start, stop, event, strata)
    r = fit(name, X, C, ties, lambda b: loglik(b, *args))
    return dict(ties=ties, rows=len(stop), events=int(event.sum()), terms=names,
                coefficients=coef_table(names, r["b"], r["se"]), covariance=r["V"], information=r["I"],
                loglik_zero=r["ll0"], loglik_max=r["ll"], tests=r["tests"], _r=r, _args=args, _C=C)


def public(f):
    return {k: v for k, v in f.items() if not k.startswith("_")}


def same(f, g):
    """Largest difference between two fits: coefficients, SE, log likelihoods, tests."""
    v = [np.r_[f["_r"]["b"], f["_r"]["se"], f["loglik_zero"], f["loglik_max"],
               [t["chi_square"] for t in f["tests"].values()]] for f in (f, g)]
    return maxabs(v[0] - v[1])


# ================================================================ Kaplan-Meier, log-rank with entry
def km(entry, exit_, event, since=None):
    """Product-limit estimate, at risk: entry < t <= exit. since: condition on being event-free at that time."""
    entry, exit_, event = np.asarray(entry), np.asarray(exit_), np.asarray(event, bool)
    lo = -np.inf if since is None else since
    S, g, rows, prev = Fraction(1), 0., [], None
    for t in np.unique(exit_[exit_ > lo]):
        R = (entry < t) & (t <= exit_)
        n, d = int(R.sum()), int((event & (exit_ == t)).sum())
        S *= Fraction(n - d, n)
        g = g + d / (n * (n - d)) if n > d else np.inf
        s = float(S)
        l = u = np.nan
        if 0 < s < 1:
            h = Z * np.sqrt(g) / abs(np.log(s))
            l, u = s ** np.exp(h), s ** np.exp(-h)
        new = entry < t if prev is None else (entry >= prev) & (entry < t)
        rows.append(dict(time=t, n_risk=n, entered_since_previous_row=int(new.sum()), events=d,
                         censored=int((exit_ == t).sum()) - d, survival=s,
                         greenwood_variance=s * s * g if S > 0 else np.nan,
                         std_error=s * np.sqrt(g) if S > 0 else np.nan, lower=l, upper=u))
        prev = t
    T = [r["time"] for r in rows]
    (med, a), (ml, b), (mu, c) = (crossing(T, [r[k] for r in rows]) for k in ("survival", "lower", "upper"))
    return dict(n=len(entry), total_events=int(event.sum()), median=med, median_lower=ml, median_upper=mu,
                exact_half_interval=dict(median=a, lower=b, upper=c), table=rows)


def check_km(name, K, entry, exit_, event):
    """Second coding with exact fractions and explicit loops."""
    people = list(zip(map(int, entry), map(int, exit_), map(int, event)))
    err = 0.
    for r in K["table"]:
        S, G = Fraction(1), Fraction(0)
        for t in sorted({x for _, x, d in people if d and x <= r["time"]}):
            n = len([1 for a, x, _ in people if a < t and not x < t])
            d = len([1 for _, x, e in people if x == t and e])
            S *= 1 - Fraction(d, n)
            G += Fraction(d, n * (n - d)) if n > d else 0
        err = max(err, abs(float(S) - r["survival"]))
        if S > 0:
            err = max(err, abs(float(S * S * G) - r["greenwood_variance"]))
    for p, q in zip(K["table"][:-1], K["table"][1:]):
        err = max(err, abs(p["n_risk"] - p["events"] - p["censored"] + q["entered_since_previous_row"] - q["n_risk"]))
    check(f"{name}: estimate and Greenwood vs exact fractions; risk-set balance", err, 1e-12)


def logrank(entry, exit_, event, group):
    entry, exit_, event, group = np.asarray(entry), np.asarray(exit_), np.asarray(event, bool), np.asarray(group)
    lev = np.unique(group)
    k = len(lev)
    O, E, V = np.zeros(k), np.zeros(k), np.zeros((k, k))
    for t in np.unique(exit_[event]):
        R, D = (entry < t) & (t <= exit_), event & (exit_ == t)
        nj = np.array([(R & (group == g)).sum() for g in lev], float)
        n, d = nj.sum(), D.sum()
        O += [(D & (group == g)).sum() for g in lev]
        E += d * nj / n
        if n > 1:
            V += d * (n - d) / (n - 1) * (np.diag(nj / n) - np.outer(nj, nj) / n ** 2)
    U = (O - E)[:-1]
    x = U @ np.linalg.solve(V[:-1, :-1], U)
    return dict(groups=[str(g) for g in lev], n=[int((group == g).sum()) for g in lev], observed=O, expected=E,
                covariance_of_O_minus_E=V, chi_square=x, df=k - 1, p=chi2.sf(x, k - 1))


# ================================================================ proportional hazards, g = 1 - KM(t-)
def ph_test(name, f):
    X, start, stop, event, strata, ties = f["_args"]
    b, V, names = f["_r"]["b"], f["_r"]["V"], f["terms"]
    p = len(names)
    g, S = {}, 1.
    for r in km(start, stop, event)["table"]:           # pooled over strata; rows of one person never overlap
        g[r["time"]] = 1 - S
        S = r["survival"]
    P = pieces(b, X, f["_C"], ties)
    U2 = sum(g[q["t"]] * q["U"] for q in P)
    I12, I22 = (sum(g[q["t"]] ** k * q["I"] for q in P) for k in (1, 2))
    M = I22 - I12 @ V @ I12

    def stat(j):
        x = U2[j] @ np.linalg.solve(M[np.ix_(j, j)], U2[j])
        return dict(chi_square=x, df=len(j), p=chi2.sf(x, len(j)))
    out = dict(per_term={k: stat([j]) for j, k in enumerate(names)}, GLOBAL=stat(list(range(p))))
    F = lambda c: loglik(c, X, start, stop, event, strata, ties, g=g)
    c0, se = np.r_[b, np.zeros(p)], f["_r"]["se"]
    u, J = cgrad(F, c0), num_information(F, c0, np.r_[se, se])
    err = [abs(u @ np.linalg.solve(J, u) - out["GLOBAL"]["chi_square"])]
    for j, k in enumerate(names):
        kk = list(range(p)) + [p + j]
        uu = np.r_[np.zeros(p), u[p + j]]
        err.append(abs(uu @ np.linalg.solve(J[np.ix_(kk, kk)], uu) - out["per_term"][k]["chi_square"]))
    check(f"{name}: PH score tests vs numerical score test of the extended likelihood", max(err), 1e-6)
    ut = np.unique(stop[event])
    return dict(transform="1 - KM(t-), delayed-entry risk sets, pooled over strata", event_times=ut,
                g_at_event_times=[g[t] for t in ut], **out)


# ================================================================ Fine-Gray
def censoring_km(day, status, events_first=True):
    """(u, factor) list: G(t-) = product of the factors with u < t, G(t) with u <= t."""
    out = []
    for u in np.unique(day[status == 0]):
        n = int((day >= u).sum()) - (int(((day == u) & (status != 0)).sum()) if events_first else 0)
        out.append((u, Fraction(n - int(((day == u) & (status == 0)).sum()), n)))
    return out


def left_limit(steps, t):
    v = Fraction(1)
    for u, f in steps:
        if u < t:
            v *= f
    return v


def fg_weights(day, status, by, events_first=True):
    """Matrix person x event-1 time; also returns the event times."""
    T = np.unique(day[status == 1])
    W = (day[:, None] >= T[None, :]).astype(float)
    for h in np.unique(by):
        m = by == h
        steps = censoring_km(day[m], status[m], events_first)
        G = {t: left_limit(steps, t) for t in np.unique(np.r_[T, day[m]])}
        for i in np.flatnonzero(m & (status == 2)):
            for j, t in enumerate(T):
                if day[i] < t:
                    W[i, j] = float(G[t] / G[day[i]])
    return W, T


def fg_rows(day, status, by, T):
    """Second route to the weights, as a start-stop table. Uses S(t-) G(t-) = Y(t)/n, with S the Kaplan-Meier of
    any event: weight = [Y(t)/S(t-)] / [Y(T_i)/S(T_i-)]. Valid while S(t-) > 0 in the person's censoring group."""
    who, a, b, w = [], [], [], []
    for i in range(len(day)):
        who.append(i), a.append(0), b.append(day[i]), w.append(1.)
        if status[i] != 2:
            continue
        m = by == by[i]

        def ratio(t):
            s = 1.
            for u in np.unique(day[m & (status > 0) & (day < t)]):
                s *= 1 - (m & (status > 0) & (day == u)).sum() / (m & (day >= u)).sum()
            return (m & (day >= t)).sum() / s if s > 1e-14 else np.nan
        last = day[i]
        for t in T[T > day[i]]:
            who.append(i), a.append(last), b.append(t), w.append(ratio(t) / ratio(day[i]))
            last = t
    return np.array(who), np.array(a), np.array(b), np.array(w)


def score_residuals(b, X, C, ties):
    """Person contributions; they add up to the score."""
    r, L = np.exp(X @ b), np.zeros(X.shape)
    for q in pieces(b, X, C, ties):
        L[q["D"]] += X[q["D"]] - q["mean"].mean(0)
        for l in range(q["d"]):
            a = q["w"].copy()
            if ties == "efron":
                a[q["D"]] -= l / q["d"]
            L -= (a * r / q["den"][l])[:, None] * (X - q["mean"][l])
    return L


def fine_gray(name, df, X, names, by=None, ties="breslow"):
    X = np.asarray(X, float)
    day, status = df.day.to_numpy(), df.status.to_numpy()
    by = np.zeros(len(df), int) if by is None else np.asarray(by)
    event, one = status == 1, np.zeros(len(df), int)
    W, T = fg_weights(day, status, by)
    col = {t: j for j, t in enumerate(T)}
    C = cells(None, day, event, one, lambda t: W[:, col[t]])
    who, a, e, rw = fg_rows(day, status, by, T)
    err = [abs(rw[k] - W[who[k], col[e[k]]]) for k in range(len(who)) if a[k] > 0 and np.isfinite(rw[k])]
    undefined = int(np.isnan(rw).sum())
    check(f"{name}: weights vs S(t-)G(t-) = Y(t)/n route ({len(err)} weights, {undefined} undefined there)", max(err), 1e-12)
    for k in np.flatnonzero(np.isnan(rw)):
        rw[k] = W[who[k], col[e[k]]]
    first = np.r_[True, who[1:] != who[:-1]]
    rows = (X[who], a, e, event[who] & first, one[who], ties)
    f = lambda b: loglik(b, *rows, row_weight=rw)
    r = fit(name, X, C, ties, f)
    L = score_residuals(r["b"], X, C, ties)
    R = r["V"] @ L.T @ L @ r["V"]
    se = np.sqrt(np.diag(R))
    check(f"{name}: score residuals add to zero (times SE)", maxabs(L.sum(0) * r["se"]), 1e-9)
    err = 0.
    for i in range(0, len(df), max(1, len(df) // 40)):          # derivative of the score in person i's case weight
        h, U = 1e-3, []
        for s in (-2, -1, 1, 2):
            v = np.ones(len(df))
            v[i] += s * h
            U.append(cgrad(lambda b: loglik(b, *rows, row_weight=rw, case_weight=v[who]), r["b"]))
        err = max(err, maxabs(((U[0] - 8 * U[1] + 8 * U[2] - U[3]) / (12 * h) - L[i]) * r["se"]))
    check(f"{name}: score residuals vs case-weight derivative of the score (times SE)", err, 1e-9)
    wald = r["b"] @ np.linalg.solve(R, r["b"])
    return dict(ties=ties, n=len(df), events=int(event.sum()), competing=int((status == 2).sum()),
                censored=int((status == 0).sum()), terms=names,
                coefficients=coef_table(names, r["b"], se, "subdistribution_hazard_ratio", "shr"),
                robust_covariance=R, robust_wald=dict(chi_square=wald, df=len(names), p=chi2.sf(wald, len(names))),
                information=r["I"], se_from_information_not_for_inference=r["se"],
                pseudo_loglik_zero=r["ll0"], pseudo_loglik_max=r["ll"],
                score_residuals_first_ten=L[:10], _r=r, _W=W, _T=T, _X=X, _day=day, _status=status, _by=by)


def crr_like(X, day, status, by):
    """Breslow fit and Fine-Gray (1999) variance with the cmprsk tie rule (c/n factors, events not removed).
    Returns coefficients, the sandwich with weights known, and the one with the estimated-weight term psi.
    Inside psi, event times >= u and competing times < u are used: not derived, but found by trying 16 tie variants
    against crr's output (this one agrees to rounding error when the censoring distribution is pooled)."""
    W, T = fg_weights(day, status, by, events_first=False)
    col = {t: j for j, t in enumerate(T)}
    C = cells(None, day, status == 1, np.zeros(len(day), int), lambda t: W[:, col[t]])

    def UI(b):
        P = pieces(b, X, C, "breslow")
        return sum(q["U"] for q in P), sum(q["I"] for q in P)
    b = np.zeros(X.shape[1])
    for _ in range(40):
        U, I = UI(b)
        b = b + np.linalg.solve(I, U)
    V = np.linalg.inv(UI(b)[1])
    L, P, r = score_residuals(b, X, C, "breslow"), pieces(b, X, C, "breslow"), np.exp(X @ b)
    psi = np.zeros(X.shape)
    for h in np.unique(by):
        m = by == h
        for u in np.unique(day[m & (status == 0)]):
            q = np.zeros(X.shape[1])
            for c in P:
                if c["t"] >= u:
                    k = m & (status == 2) & (day < u)
                    q += (c["w"][k] * r[k] * c["d"] / c["den"][0]) @ (X[k] - c["mean"][0])
            n, d = (m & (day >= u)).sum(), (m & (day == u) & (status == 0)).sum()
            psi[m & (day == u) & (status == 0)] += q / n
            psi[m & (day >= u)] -= q * d / n ** 2
    return b, *(np.sqrt(np.diag(V @ A.T @ A @ V)) for A in (L, L + psi))


R_CODE = r"""
suppressMessages(library(cmprsk))
d <- commandArgs(TRUE)[1]
coh <- read.csv(file.path(d, "cohort.csv")); adm <- read.csv(file.path(d, "admissions.csv"))
X <- cbind(coh$group, coh$age, coh$unit == "B", coh$unit == "C")
num <- function(x) paste0("[", paste(sprintf("%.17g", x), collapse = ","), "]")
show <- function(k, f) cat(sprintf('"%s": {"coef": %s, "se": %s, "converged": %s},\n', k, num(f$coef),
  num(sqrt(diag(f$var))), tolower(f$converged)))
cat("{")
show("admissions_group", crr(adm$day, adm$status, cbind(adm$group), gtol = 1e-10, maxiter = 50))
show("cohort_group", crr(coh$day, coh$status, cbind(coh$group), gtol = 1e-10, maxiter = 50))
show("cohort_group_age_unit", crr(coh$day, coh$status, X, gtol = 1e-10, maxiter = 50))
show("cohort_group_age_unit__censoring_by_group", crr(coh$day, coh$status, X, cengroup = coh$group, gtol = 1e-10, maxiter = 50))
cat(sprintf('"versions": {"R": "%s", "cmprsk": "%s"}}', getRversion(), packageVersion("cmprsk")))
"""


def run_cmprsk():
    exe = os.environ.get("RSCRIPT")
    if exe:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "crr.R"
            p.write_text(R_CODE, encoding="utf-8")
            r = subprocess.run([exe, str(p), BASE.as_posix()], capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise RuntimeError(r.stderr)
        return json.loads(r.stdout)
    old = HERE / "expected.json"
    stored = json.loads(old.read_text(encoding="utf-8")) if old.exists() else {}
    if "fine_gray_cmprsk" not in stored:
        raise SystemExit("Set RSCRIPT and R_LIBS once to create the cmprsk block.")
    return stored["fine_gray_cmprsk"]["raw"]


def fine_gray_part(out, adm, coh):
    XB = np.c_[coh.group, coh.age, coh.unit == "B", coh.unit == "C"].astype(float)
    nb = ["group", "age", "unit[B]", "unit[C]"]
    designs = dict(
        admissions_group=(adm, adm[["group"]].to_numpy(float), ["group"], None),
        cohort_group=(coh, coh[["group"]].to_numpy(float), ["group"], None),
        cohort_group_age_unit=(coh, XB, nb, None),
        cohort_group_age_unit__censoring_by_group=(coh, XB, nb, coh.group))
    F = {f"{k}__{t}": fine_gray(f"FG {k} {t}", d, X, nm, by, t) for k, (d, X, nm, by) in designs.items() for t in TIES}
    out["fine_gray"] = {}

    # weights
    def pick(f, ids):
        T, steps = f["_T"], {}
        for h in np.unique(f["_by"]):
            m = f["_by"] == h
            s = censoring_km(f["_day"][m], f["_status"][m])
            steps[str(h)] = [float(left_limit(s, t)) for t in T]
        return dict(event_times=T, G_left_limit_at_event_times=steps["0"] if len(steps) == 1 else
                    {f"group_{h}": v for h, v in steps.items()},
                    persons=[dict(id=i, day=f["_day"][i - 1], status=f["_status"][i - 1], weights=f["_W"][i - 1])
                             for i in ids])
    comp = coh[coh.status == 2].sort_values(["day", "id"])
    ids = sorted({int(g.id.iloc[k]) for _, g in comp.groupby("group") for k in (0, len(g) // 2, len(g) - 4)})
    ids += [int(coh.id[coh.status == s].iloc[0]) for s in (0, 1)]
    W = dict(admissions=pick(F["admissions_group__breslow"], list(adm.id)),
             cohort_pooled_censoring=pick(F["cohort_group_age_unit__breslow"], ids),
             cohort_censoring_by_group=pick(F["cohort_group_age_unit__censoring_by_group__breslow"], ids))
    st = censoring_km(adm.day.to_numpy(), adm.status.to_numpy())
    W["admissions"]["G_left_limit_as_fractions"] = [str(left_limit(st, t)) for t in W["admissions"]["event_times"]]
    out["fine_gray"]["weights"] = W

    # identity: weighted product limit = 1 - cumulative incidence
    for k, d in dict(admissions=adm, cohort=coh).items():
        f = F[f"{k}_group__breslow"]
        aj = {r["time"]: r["cause_1"]["cif"] for r in base.aalen_johansen(f"(base) AJ {k}", d.day, d.status)}
        for how in (True, False):
            w, T = fg_weights(f["_day"], f["_status"], f["_by"], how)
            s, err = 1., 0.
            for j, t in enumerate(T):
                s *= 1 - ((f["_day"] == t) & (f["_status"] == 1)).sum() / w[:, j].sum()
                err = max(err, abs(1 - s - aj[t]))
            if how:
                check(f"FG {k}: 1 - product(1 - d1/sum of weights) = Aalen-Johansen cumulative incidence", err, 1e-12)
            else:
                out["fine_gray"].setdefault("cif_identity_error_with_c_over_n_factors", {})[k] = err

    # no random censoring: Fine-Gray = Cox with competing persons kept at risk for ever
    full = coh[coh.status > 0].reset_index(drop=True)
    for t in TIES:
        X = np.c_[full.group, full.age].astype(float)
        a = fine_gray(f"FG uncensored subset {t}", full, X, ["group", "age"], ties=t)
        c = base.cox(f"(base) Cox uncensored subset {t}", full.assign(day=np.where(full.status == 2, 10 ** 6, full.day)),
                     X, ["group", "age"], ties=t)
        check(f"FG {t}: without censoring = Cox with competing persons never leaving", maxabs(a["_r"]["b"] - c["_b"]), 1e-10)

    # 12-row case by hand: Breslow score equation with exact weights
    day, status, g = (adm[k].tolist() for k in ("day", "status", "group"))

    def G(t):                                                      # explicit, events first
        v = Fraction(1)
        for u in range(1, t):
            c = sum(x == u and s == 0 for x, s in zip(day, status))
            n = sum(x > u or (x == u and s == 0) for x, s in zip(day, status))
            v *= 1 - Fraction(c, n) if c else 1
        return v

    def score(b):
        tot = 0.
        for x, s, z in zip(day, status, g):
            if s == 1:
                w = [Fraction(1) if d >= x else G(x) / G(d) if q == 2 else Fraction(0) for d, q in zip(day, status)]
                s1 = float(sum(v for v, k in zip(w, g) if k == 1))
                s0 = float(sum(v for v, k in zip(w, g) if k == 0))
                tot += z - s1 * np.exp(b) / (s0 + s1 * np.exp(b))
        return tot
    root = brentq(score, -5, 5, xtol=1e-15, rtol=1e-15)
    check("FG admissions Breslow: root of the explicit score equation with exact fractions",
          abs(root - F["admissions_group__breslow"]["_r"]["b"][0]), 1e-10)

    # cmprsk
    raw = run_cmprsk()
    res = dict(versions=raw["versions"], raw=raw, note=(
        "crr uses censoring factors 1-c/n (n counts events at the same time) where this reference uses 1-c/(n-d); "
        "its standard error adds the psi term for the estimated censoring distribution. same_rules_* are this "
        "script's own values under crr's rules. crr's standard error with censoring by group is NOT reproduced: "
        "see the failed entry in _self_checks."))
    for k, (d, X, nm, by) in designs.items():
        by = np.zeros(len(d), int) if by is None else np.asarray(by)
        b, known, est = crr_like(X, d.day.to_numpy(), d.status.to_numpy(), by)
        f = F[f"{k}__breslow"]["_r"]
        res[k] = dict(terms=nm, coef=raw[k]["coef"], se=raw[k]["se"], converged=raw[k]["converged"],
                      reference_breslow_coef=f["b"], coef_difference_from_reference=np.array(raw[k]["coef"]) - f["b"],
                      same_rules_coef=b, same_rules_se_weights_known=known, same_rules_se_weights_estimated=est)
        check(f"cmprsk {k}: crr coefficient vs this script with crr's tie rule", maxabs(b - raw[k]["coef"]), 1e-7)
        check(f"cmprsk {k}: crr SE vs this script with the psi term (relative)", maxabs(est / raw[k]["se"] - 1), 1e-6)
    out["fine_gray_cmprsk"] = res
    out["fine_gray"]["models"] = {k: public(v) for k, v in F.items()}


# ================================================================ start-stop
def startstop_part(out, ss):
    a = dict(start=ss.start, stop=ss.stop, event=ss.event)
    X, nm = ss[["treated", "age"]].to_numpy(float), ["treated", "age"]
    M, PH = {}, {}
    for t in TIES:
        for k, s in dict(treated_age=None, treated_age_strata_site=ss.site).items():
            M[f"{k}__{t}"] = f = cox(f"start-stop {k} {t}", X, nm, **a, strata=s, ties=t)
            PH[f"{k}__{t}"] = ph_test(f"start-stop {k} {t}", f)
    g = ss.groupby("id")
    ok = (g.start.shift(-1).dropna() == ss.stop[g.start.shift(-1).notna()]).all() and (ss.start < ss.stop).all() \
        and (ss.event[g.cumcount(ascending=False) > 0] == 0).all() and (g.treated.diff().dropna() >= 0).all()
    check("startstop.csv: rows consecutive, event on last row only, treated never falls (0 = yes)", 0 if ok else 1, 0)
    tied = ss[ss.event == 1].groupby("stop").size()
    info = dict(persons=int(ss.id.nunique()), rows=len(ss), events=int(ss.event.sum()),
                rows_per_person={str(k): int(v) for k, v in g.size().value_counts().sort_index().items()},
                late_entries=int((g.start.min() > 0).sum()), persons_who_switch=int((g.treated.nunique() > 1).sum()),
                event_times=len(tied), tied_event_times=int((tied > 1).sum()),
                rows_starting_at_an_event_time=int(ss.start.isin(tied.index).sum()))
    # joining neighbouring rows with equal predictors, and splitting every row, must change nothing
    joined = ss.groupby(["id", "treated", "age", "site"], as_index=False).agg(start=("start", "min"), stop=("stop", "max"), event=("event", "max"))
    split = split_rows(ss, "start", "stop", 5)
    for k, d in dict(joined=joined, split=split).items():
        for t in TIES:
            f = cox(f"start-stop rows {k} {t}", d[nm], nm, d.start, d.stop, d.event, strata=d.site, ties=t)
            q = ph_test(f"start-stop rows {k} {t}", f)
            ref = PH[f"treated_age_strata_site__{t}"]
            check(f"start-stop {t}: {len(d)} {k} rows give the same stratified fit as {len(ss)} rows",
                  same(f, M[f"treated_age_strata_site__{t}"]), 1e-9)
            check(f"start-stop {t}: {k} rows give the same PH tests", max(
                abs(q["GLOBAL"]["chi_square"] - ref["GLOBAL"]["chi_square"]),
                *(abs(q["per_term"][v]["chi_square"] - ref["per_term"][v]["chi_square"]) for v in nm)), 1e-9)
    out["start_stop"] = dict(data=info, models={k: public(v) for k, v in M.items()}, proportional_hazards=PH)


def split_rows(d, start, stop, seed):
    """Cut each row at up to three random integer times; the event stays on the last piece."""
    rng, rows = np.random.default_rng(seed), []
    for r in d.to_dict("records"):
        room = np.arange(r[start] + 1, r[stop])
        cut = sorted(rng.choice(room, min(len(room), int(rng.integers(0, 4))), replace=False)) if len(room) else []
        edge = [r[start], *map(int, cut), r[stop]]
        for a, b in zip(edge[:-1], edge[1:]):
            rows.append({**r, start: a, stop: b, "event": r["event"] if b == r[stop] else 0})
    return pd.DataFrame(rows)


# ================================================================ delayed entry
def late_part(out, late, tiny, coh):
    def block(entry, label):
        K = {}
        for k, m in dict(overall=late.group >= 0, group_0=late.group == 0, group_1=late.group == 1).items():
            d = (entry[m], late.exit[m], late.event[m])
            K[k] = km(*d)
            check_km(f"{label} KM {k}", K[k], *d)
        L = logrank(entry, late.exit, late.event, late.group)
        C = {t: cox(f"{label} Cox {t}", late[["group"]], ["group"], entry, late.exit, late.event, ties=t) for t in TIES}
        # log-rank by a second route: Breslow score at zero, hypergeometric factor on the per-time information
        X, s, e, ev, st, _ = C["breslow"]["_args"]
        P = pieces(np.zeros(1), X, C["breslow"]["_C"], "breslow")
        v = sum(q["I"][0, 0] * (q["w"].sum() - q["d"]) / max(q["w"].sum() - 1, 1) for q in P)
        check(f"{label}: log-rank vs Cox score pieces at zero", abs(sum(q["U"][0] for q in P) ** 2 / v - L["chi_square"]), 1e-10)
        return dict(kaplan_meier=K, logrank=L, cox_group=C)
    right = block(late.entry, "late entry")
    wrong = block(late.entry * 0, "entry ignored")
    cut = split_rows(late, "entry", "exit", 7)
    for t in TIES:
        f = cox(f"late entry rows split {t}", cut[["group"]], ["group"], cut.entry, cut.exit, cut.event, ties=t)
        check(f"late entry {t}: {len(cut)} split rows give the same Cox fit as {len(late)} one-row persons",
              same(f, right["cox_group"][t]), 1e-9)
    a, b = km(cut.entry, cut.exit, cut.event)["table"], right["kaplan_meier"]["overall"]["table"]
    b = {r["time"]: r for r in b}
    check("late entry: split rows give the same Kaplan-Meier values", max(
        max(abs(r["survival"] - b[r["time"]]["survival"]), abs(r["greenwood_variance"] - b[r["time"]]["greenwood_variance"]))
        for r in a if r["time"] in b and r["survival"] > 0), 1e-12)
    # entry 0 for everyone must reproduce the earlier reference on cohort.csv
    old = json.loads((BASE / "expected.json").read_text(encoding="utf-8"))
    k0, e1 = km(coh.day * 0, coh.day, coh.status == 1), (coh.status == 1)
    o = old["kaplan_meier"]["cohort"]["overall"]
    check("entry 0 for all: cohort KM = earlier reference", max(
        abs(r["survival"] - q["survival"]) + abs(r["greenwood_variance"] - q["greenwood_variance"])
        for r, q in zip(k0["table"], o["table"])), 1e-12)
    check("entry 0 for all: cohort log-rank = earlier reference", abs(
        logrank(coh.day * 0, coh.day, e1, coh.group)["chi_square"] - old["logrank"]["cohort_group"]["chi_square"]), 1e-10)
    for t in TIES:
        f = cox(f"entry 0 cohort strata unit {t}", coh[["group", "age"]], ["group", "age"], coh.day * 0, coh.day, e1, coh.unit, t)
        q = old["cox"][f"cohort_group_age_strata_unit__{t}"]
        check(f"entry 0 for all: cohort stratified Cox {t} = earlier reference", max(
            abs(f["loglik_max"] - q["loglik_max"]),
            *(abs(f["coefficients"][v][w] - q["coefficients"][v][w]) for v in ("group", "age") for w in ("coef", "se"))), 1e-9)
        if t == "efron":
            g, h = ph_test("entry 0 cohort strata unit", f), old["proportional_hazards"]["cohort_group_age_strata_unit__efron"]
            check("entry 0 for all: cohort PH test (km) = earlier reference",
                  abs(g["GLOBAL"]["chi_square"] - h["tests"]["km"]["GLOBAL"]["chi_square"]), 1e-8)

    def strip(b):
        return dict(b, cox_group={t: public(f) for t, f in b["cox_group"].items()})
    T = {}
    for k, d in tiny.groupby("example"):
        T[k] = dict(note=dict(early_zero="the only person at risk has the event at 2: estimate 0 from there on",
                              gap="nobody is at risk after 4 until the entries at 5: estimate unchanged")[k],
                    **km(d.entry, d.exit, d.event))
        check_km(f"tiny {k}", T[k], d.entry, d.exit, d.event)
    z = tiny[tiny.example == "early_zero"]
    T["early_zero"]["conditional_on_event_free_at_2"] = km(z.entry, z.exit, z.event, since=2)
    hand = dict(early_zero=[0, 0, 0, 0, 0], gap=[2 / 3, 1 / 3, 1 / 3, 2 / 9, 2 / 9, 0])
    hand_n = dict(early_zero=[1, 4, 3, 2, 1], gap=[3, 2, 1, 3, 2, 1])
    err = max(maxabs(np.array([r["survival"] for r in T[k]["table"]]) - hand[k]) for k in hand)
    err += max(maxabs(np.array([r["n_risk"] for r in T[k]["table"]]) - hand_n[k]) for k in hand)
    c = T["early_zero"]["conditional_on_event_free_at_2"]["table"]
    err += maxabs(np.array([r["survival"] for r in c]) - [3 / 4, 3 / 4, 3 / 8, 0])
    check("tiny_lateentry.csv vs hand calculation", err, 1e-12)
    out["late_entry"] = dict(strip(right), tiny_examples=T)
    out["late_entry_WRONG_entry_ignored"] = dict(
        warning="WRONG on purpose: everybody counted as at risk from time 0. For detecting an ignored entry column only.",
        **strip(wrong))


# ================================================================ accelerated failure time
def w_terms(dist, z, d):
    """log density (events) or log survivor function (censored) of W, with first and second derivative in z."""
    if dist == "lognormal":
        h = np.exp(-z * z / 2 - .5 * np.log(2 * np.pi) - log_ndtr(-z))       # normal hazard
        return (np.where(d, -z * z / 2 - .5 * np.log(2 * np.pi), log_ndtr(-z)),
                np.where(d, -z, -h), np.where(d, -1., -h * (h - z)))
    e = np.exp(z)
    return np.where(d, z - e, -e), np.where(d, 1 - e, -e), -e


def aft_loglik(theta, X, t, d, dist):
    """Second coding: density and survivor function of T itself, no log-time residual derivatives. Complex-safe."""
    fixed = dist == "exponential"
    s = 1. if fixed else np.exp(theta[-1])
    lin = X @ (theta if fixed else theta[:-1])
    if dist == "lognormal":
        z = (np.log(t) - lin) / s
        return (-np.log(t[d]) - np.log(s) - .5 * np.log(2 * np.pi) - z[d] ** 2 / 2).sum() + log_ndtr(-z[~d] + 0j).sum()
    shape, scale = 1 / s, np.exp(lin)
    H = (t / scale) ** shape
    return (np.log(shape) - np.log(scale[d]) + (shape - 1) * (np.log(t[d]) - lin[d])).sum() - H.sum()


def aft_fit(name, X, t, d, dist, checks=True):
    n, q = X.shape
    fixed, y = dist == "exponential", np.log(t)

    def val(th):
        s = 1. if fixed else np.exp(th[-1])
        z = (y - X @ th[:q]) / s
        l, l1, l2 = w_terms(dist, z, d)
        ll = l.sum() - d.sum() * np.log(s) - y[d].sum()
        g, H = -X.T @ l1 / s, X.T * l2 @ X / s ** 2
        if not fixed:
            c = X.T @ (l2 * z + l1) / s
            g = np.r_[g, -(l1 * z).sum() - d.sum()]
            H = np.block([[H, c[:, None]], [c[None, :], np.array([[(l2 * z * z + l1 * z).sum()]])]])
        return ll, g, H
    B = np.linalg.lstsq(X, y, rcond=None)[0]
    th = B if fixed else np.r_[B, np.log(np.std(y - X @ B))]
    ll = val(th)[0]
    for _ in range(100):
        _, g, H = val(th)
        I = -H
        if np.linalg.eigvalsh(I).min() <= 0:
            I = np.diag(np.abs(np.diag(H)))
        step = np.linalg.solve(I, g)
        while not val(th + step)[0] >= ll - 1e-9:
            step = step / 2
        th = th + step
        ll = val(th)[0]
        if maxabs(step * np.sqrt(np.diag(I))) < 1e-12:
            break
    I = -val(th)[2]
    V = np.linalg.inv(I)
    se = np.sqrt(np.diag(V))
    if checks:
        f = lambda c: aft_loglik(c, X, t, d, dist)
        sd = np.sqrt(np.diag(I))
        check(f"{name}: log likelihood vs density of T", abs(np.real(f(th)) - ll), 1e-9)
        check(f"{name}: |gradient*SE| at solution (complex step)", maxabs(cgrad(f, th) * se), 1e-9)
        check(f"{name}: information vs numerical second derivative (correlation scale)",
              maxabs((I - num_information(f, th, se)) / np.outer(sd, sd)), 1e-8)
        # second optimiser: centred predictors, other start, other parameter scale
        m = np.r_[0, X[:, 1:].mean(0)]
        sx = np.r_[1, X[:, 1:].std(0)]
        Xc = np.c_[X[:, :1], (X[:, 1:] - m[1:]) / sx[1:]]
        F = lambda c: aft_loglik(c, Xc, t, d, dist)
        o = minimize(lambda c: -np.real(F(c)) / n, np.r_[np.median(y), np.zeros(q - 1), [] if fixed else .3],
                     jac=lambda c: -cgrad(F, c) / n, method="BFGS", options=dict(gtol=1e-11, maxiter=500))
        b2 = o.x.copy()
        b2[:q] /= sx
        b2[0] -= b2[1:q] @ m[1:]
        check(f"{name}: second optimiser and start, difference / SE", maxabs((b2 - th) / se), 1e-6)
    return dict(th=th, V=V, I=I, se=se, ll=ll)


def aft(name, df, time, event, X, names, profiles, rows_id, kinds):
    t, d = df[time].to_numpy(float), np.asarray(event, bool)
    X = np.c_[np.ones(len(df)), np.asarray(X, float)]
    nm, q, out = ["(Intercept)"] + names, X.shape[1], {}
    for dist in kinds:
        fixed = dist == "exponential"
        r, r0 = aft_fit(f"{name} {dist}", X, t, d, dist), aft_fit(f"{name} {dist} intercept only", X[:, :1], t, d, dist)
        th, V, se = r["th"], r["V"], r["se"]
        s, k = (1. if fixed else np.exp(th[-1])), len(th)
        lr = 2 * (r["ll"] - r0["ll"])
        o = dict(distribution=dist, n=len(df), events=int(d.sum()), parameter_order=nm + ([] if fixed else ["log(scale)"]),
                 coefficients=coef_table(nm, th[:q], se[:q], "time_ratio", "tr"),
                 log_scale=dict(value=0. if fixed else th[-1], se=np.nan if fixed else se[-1], fixed=fixed),
                 scale=s, covariance=V, information=r["I"], loglik=r["ll"], loglik_of_log_time=r["ll"] + np.log(t[d]).sum(),
                 parameters=k, aic=2 * k - 2 * r["ll"],
                 intercept_only=dict(intercept=r0["th"][0], log_scale=0. if fixed else r0["th"][-1], loglik=r0["ll"]),
                 likelihood_ratio_test=dict(chi_square=lr, df=q - 1, p=chi2.sf(lr, q - 1)))
        if dist != "lognormal":
            J = np.zeros((q - 1, k))
            J[:, 1:q] = -np.eye(q - 1) / s
            if not fixed:
                J[:, -1] = th[1:q] / s
                o["shape"] = dict(value=1 / s, se=se[-1] / s, lower=np.exp(-th[-1] - Z * se[-1]), upper=np.exp(-th[-1] + Z * se[-1]))
            gam = -th[1:q] / s
            sg = np.sqrt(np.diag(J @ V @ J.T))
            o["proportional_hazards_form"] = coef_table(names, gam, sg)
            # same likelihood in (gamma0, gamma, log shape): H = exp(x'gamma) t^shape
            def f(c):
                a = 1. if fixed else np.exp(c[-1])
                lin = X @ c[:q]
                return (lin[d] + np.log(a) + (a - 1) * np.log(t[d])).sum() - (np.exp(lin) * t ** a).sum()
            c0 = np.r_[-th[:q] / s, [] if fixed else -th[-1]]
            scale = np.r_[np.sqrt(V[0, 0]) / s, sg, [] if fixed else se[-1]]
            N = np.sqrt(np.diag(np.linalg.inv(num_information(f, c0, scale))))[1:q]
            check(f"{name} {dist}: -B/sigma SE vs refit in hazard form (relative); same maximum",
                  max(maxabs(N / sg - 1), maxabs(cgrad(f, c0) * scale), abs(f(c0) - r["ll"])), 1e-7)
        o["quantiles"] = {}
        for pn, x in profiles.items():
            x, tab = np.r_[1., x], {}
            for p in (.1, .5, .9):
                w = norm.ppf(p) if dist == "lognormal" else np.log(-np.log1p(-p))
                g = x if fixed else np.r_[x, s * w]
                v, e = x @ th[:q] + s * w, np.sqrt(g @ V @ g)
                tab[f"{p:g}"] = dict(time=np.exp(v), log_time=v, se_log_time=e, lower=np.exp(v - Z * e), upper=np.exp(v + Z * e))
                surv = norm.sf((v - x @ th[:q]) / s) if dist == "lognormal" else np.exp(-np.exp(v - x @ th[:q]) ** (1 / s))
                check(f"{name} {dist} {pn}: survivor function at the {p:g} quantile; gradient",
                      max(abs(surv - (1 - p)), maxabs((cgrad(lambda c: x @ c[:q] + (1 if fixed else np.exp(c[-1])) * w, th) - g) * se)), 1e-10)
            o["quantiles"][pn] = tab
        z = (np.log(t) - X @ th[:q]) / s
        cs = -log_ndtr(-z) if dist == "lognormal" else np.exp(z)
        if dist != "lognormal":
            check(f"{name} {dist}: Cox-Snell residuals add to the number of events", abs(cs.sum() - d.sum()), 1e-8)
        else:
            check(f"{name} {dist}: Cox-Snell residuals vs -log(1 - Phi(z))", maxabs(cs + np.log(norm.sf(z))), 1e-10)
        o["cox_snell_first_ten"] = [dict(id=int(df[rows_id].iloc[i]), event=int(d[i]), residual=cs[i]) for i in range(10)]
        out[dist] = o
        if fixed:
            check(f"{name}: exponential intercept-only = log(total time / events)", abs(r0["th"][0] - np.log(t.sum() / d.sum())), 1e-10)
            check(f"{name}: exponential intercept-only log likelihood by hand",
                  abs(r0["ll"] - (d.sum() * np.log(d.sum() / t.sum()) - d.sum())), 1e-9)
        if dist == "weibull":                 # profile equation for the shape, one unknown
            y = np.log(t)
            a = brentq(lambda a: (t ** a * y).sum() / (t ** a).sum() - 1 / a - y[d].mean(), .05, 20, xtol=1e-14)
            check(f"{name}: Weibull intercept-only vs one-equation solution for the shape",
                  max(abs(-np.log(a) - r0["th"][1]), abs(np.log((t ** a).sum() / d.sum()) / a - r0["th"][0])), 1e-9)
    return out


def aft_part(out, data, coh):
    prof = dict(group_0_age_60=[0, 60], group_1_age_60=[1, 60])
    A = aft("AFT aft.csv", data, "time", data.event, data[["group", "age"]], ["group", "age"], prof, "id",
            ("exponential", "weibull", "lognormal"))
    U = np.c_[coh.group, coh.age, coh.unit == "B", coh.unit == "C"]
    B = aft("AFT cohort.csv", coh, "day", coh.status == 1, U, ["group", "age", "unit[B]", "unit[C]"],
            dict(group_0_age_70_unit_A=[0, 70, 0, 0], group_1_age_70_unit_A=[1, 70, 0, 0]), "id", ("weibull",))
    # uncensored log-normal is least squares with the n divisor
    X = np.c_[np.ones(len(data)), data.group, data.age]
    y = np.log(data.time.to_numpy())
    r = aft_fit("AFT log-normal, all rows as events", X, data.time.to_numpy(), np.ones(len(data), bool), "lognormal")
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    check("AFT log-normal without censoring = least squares, variance divisor n",
          max(maxabs(r["th"][:3] - b), abs(r["th"][3] - .5 * np.log(np.mean((y - X @ b) ** 2)))), 1e-9)
    out["aft"] = dict(aft_csv=A, cohort_csv_event_1=B)


# ================================================================ main
def main():
    adm, coh, ss, late, tiny, data = make_inputs()
    out = dict(_about=dict(
        source="make_reference.py; formulas coded from definitions with numpy/scipy only; see README.md", seed=SEED,
        versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        confidence_level=.95, z=Z, null="undefined, infinite or not reached"))
    fine_gray_part(out, adm, coh)
    startstop_part(out, ss)
    late_part(out, late, tiny, coh)
    aft_part(out, data, coh)
    out["_self_checks"] = CHECKS
    (HERE / "expected.json").write_text(json.dumps(clean(out), indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    bad = [k for k, v in CHECKS.items() if not v["passed"]]
    print(len(CHECKS), "checks,", len(bad), "failed")
    for k in bad:
        print("FAIL", CHECKS[k]["max_abs_error"], k)


if __name__ == "__main__":
    main()
