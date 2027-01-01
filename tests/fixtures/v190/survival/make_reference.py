"""Independent survival reference values (numpy/scipy only). Run: python make_reference.py

Reads admissions.csv and handoff_steps.csv (handoff copies); writes ties.csv, cohort.csv,
monotone.csv and expected.json next to this file. Formulas are in README.md.
"""
import json
import platform
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy.optimize import minimize
from scipy.stats import chi2, norm, rankdata

HERE = Path(__file__).resolve().parent
Z = norm.ppf(0.975)
SEED = 19101
CHECKS = {}


def check(name, error, tol):
    error = float(error)
    CHECKS[name] = dict(max_abs_error=error, tolerance=tol, passed=bool(error <= tol))


def maxabs(a):
    return float(np.max(np.abs(a)))


def clean(o):
    """Plain JSON types; non-finite numbers become null."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [clean(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return float(o) if np.isfinite(o) else None
    return o


# ---------------------------------------------------------------- inputs
def make_inputs():
    adm = pd.read_csv(HERE / "admissions.csv")
    ties = adm.copy()
    ties.loc[ties.id == 6, "group"] = 1
    ties.to_csv(HERE / "ties.csv", index=False, lineterminator="\n")

    rng = np.random.default_rng(SEED)
    n = 200
    group = rng.permutation(np.repeat([0, 1], n // 2))
    age = np.round(np.clip(rng.normal(70, 11, n), 30, 98), 1)
    unit = rng.choice(list("ABC"), n, p=[.4, .35, .25])
    u_b, u_c = unit == "B", unit == "C"
    rate1 = .035 * np.exp(.75 * group + .02 * (age - 70) + .30 * u_b - .25 * u_c)
    rate2 = .035 * np.exp(-.30 * group - .015 * (age - 70) + .20 * u_c)
    t1, t2 = rng.exponential(1 / rate1), rng.exponential(1 / rate2)
    c = np.minimum(rng.exponential(60, n), 30)
    day = np.ceil(np.minimum(np.minimum(t1, t2), c)).astype(int)
    status = np.where((t1 <= t2) & (t1 <= c), 1, np.where((t2 < t1) & (t2 <= c), 2, 0))
    coh = pd.DataFrame(dict(id=np.arange(1, n + 1), day=day, status=status, group=group, age=age, unit=unit))
    coh.to_csv(HERE / "cohort.csv", index=False, lineterminator="\n")

    mono = pd.DataFrame(dict(
        id=range(1, 13), day=[1, 2, 3, 3, 5, 7, 2, 3, 4, 6, 8, 9],
        status=[1, 1, 1, 0, 1, 0, 2, 0, 2, 0, 2, 0], group=[0] * 6 + [1] * 6))
    mono.to_csv(HERE / "monotone.csv", index=False, lineterminator="\n")
    return adm, ties, pd.read_csv(HERE / "cohort.csv"), mono


# ---------------------------------------------------------------- Kaplan-Meier
def crossing(times, curve, tol=1e-12):
    """First time the curve is <= 0.5; midpoint if it sits exactly on 0.5 and later falls."""
    below = [i for i, s in enumerate(curve) if s is not None and np.isfinite(s) and s <= .5 + tol]
    if not below:
        return None, False
    i = below[0]
    if abs(curve[i] - .5) <= tol:
        later = [j for j in below if curve[j] < .5 - tol]
        if later:
            return (times[i] + times[later[0]]) / 2, True
        return times[i], True
    return times[i], False


def km(day, event):
    day, event = np.asarray(day), np.asarray(event, bool)
    s, g, rows = Fraction(1), 0.0, []
    for t in np.unique(day):
        n, d = int((day >= t).sum()), int((event & (day == t)).sum())
        s *= Fraction(n - d, n)
        g = g + d / (n * (n - d)) if n > d else np.inf
        S = float(s)
        if 0 < S < 1:
            half = Z * np.sqrt(g) / abs(np.log(S))
            lo, hi = S ** np.exp(half), S ** np.exp(-half)
        else:
            lo = hi = np.nan
        rows.append(dict(time=t, n_risk=n, events=d, censored=int((day == t).sum()) - d, survival=S,
                         greenwood_variance=S * S * g if S > 0 else np.nan,
                         std_error=S * np.sqrt(g) if S > 0 else np.nan, lower=lo, upper=hi))
    T = [r["time"] for r in rows]
    med, flat = crossing(T, [r["survival"] for r in rows])
    lo, flo = crossing(T, [r["lower"] for r in rows])
    hi, fhi = crossing(T, [r["upper"] for r in rows])
    return dict(n=len(day), total_events=int(event.sum()), total_censored=int((~event).sum()),
                median=med, median_lower=lo, median_upper=hi,
                exact_half_interval=dict(median=flat, lower=flo, upper=fhi), table=rows)


# ---------------------------------------------------------------- log-rank
def logrank(day, event, group):
    day, event, group = map(np.asarray, (day, event, group))
    lev = np.unique(group)
    k = len(lev)
    O, E, V = np.zeros(k), np.zeros(k), np.zeros((k, k))
    for t in np.unique(day[event]):
        r = day >= t
        nj = np.array([(r & (group == g)).sum() for g in lev], float)
        dj = np.array([(event & (day == t) & (group == g)).sum() for g in lev], float)
        n, d = nj.sum(), dj.sum()
        O += dj
        E += d * nj / n
        if n > 1:
            p = nj / n
            V += d * (n - d) / (n - 1) * (np.diag(p) - np.outer(p, p))
    U = (O - E)[:-1]
    x = U @ np.linalg.solve(V[:-1, :-1], U)
    return dict(groups=[str(g) for g in lev], n=[int((group == g).sum()) for g in lev], observed=O,
                expected=E, covariance_of_O_minus_E=V, chi_square=x, df=k - 1, p=chi2.sf(x, k - 1))


# ---------------------------------------------------------------- Cox
def pieces(b, X, day, event, strata, ties):
    """Per (stratum, event time): d, events, score, information, step denominators, step means."""
    w = np.exp(X @ b)
    out = []
    for s in np.unique(strata):
        for t in np.unique(day[event & (strata == s)]):
            R = (strata == s) & (day >= t)
            D = event & (strata == s) & (day == t)
            d = int(D.sum())
            xr, wr, xd, wd = X[R], w[R], X[D], w[D]
            score, info = xd.sum(0), np.zeros((X.shape[1],) * 2)
            den, mean = [], []
            for q in range(d):
                f = q / d if ties == "efron" else 0.
                s0 = wr.sum() - f * wd.sum()
                m = (wr @ xr - f * wd @ xd) / s0
                info += ((xr - m).T * wr @ (xr - m) - f * (xd - m).T * wd @ (xd - m)) / s0
                score = score - m
                den.append(s0)
                mean.append(m)
            out.append(dict(stratum=s, t=t, d=d, idx=np.flatnonzero(D), U=score, I=info,
                            den=np.array(den), mean=np.array(mean)))
    return out


def loglik(b, X, day, event, strata, ties, gtime=None):
    """Plain definition, coded apart from pieces(); complex-safe. gtime(t) adds X*g(t) terms."""
    p, tot = X.shape[1], 0
    for s in np.unique(strata):
        for t in np.unique(day[event & (strata == s)]):
            beta = b if gtime is None else b[:p] + b[p:] * gtime[t]
            eta = X @ beta
            dead = [i for i in range(len(day)) if event[i] and strata[i] == s and day[i] == t]
            risk = [i for i in range(len(day)) if strata[i] == s and day[i] >= t]
            a, c = np.exp(eta[risk]).sum(), np.exp(eta[dead]).sum()
            for q, i in enumerate(dead):
                tot = tot + eta[i] - np.log(a - (q / len(dead) * c if ties == "efron" else 0))
    return tot


def cgrad(f, b):
    """Complex-step gradient: no subtraction error."""
    return np.array([f(b + 1e-30j * e).imag / 1e-30 for e in np.eye(len(b))])


def num_information(f, b, scale):
    """Minus the second derivative: fourth-order central difference of the complex-step gradient."""
    H = []
    for e, h in zip(np.eye(len(b)), 1e-3 * np.asarray(scale)):
        g = [cgrad(f, b + m * h * e) for m in (-2, -1, 1, 2)]
        H.append((g[0] - 8 * g[1] + 8 * g[2] - g[3]) / (12 * h))
    return -np.array(H)


def cox(name, df, X, names, cause=1, ties="efron", strata=None):
    X = np.asarray(X, float)
    day, event = df.day.to_numpy(), (df.status == cause).to_numpy()
    strata = np.zeros(len(df), int) if strata is None else np.asarray(strata)
    args = (X, day, event, strata, ties)
    f = lambda b: loglik(b, *args)
    p = X.shape[1]

    def UI(b):
        P = pieces(b, *args)
        return sum(q["U"] for q in P), sum(q["I"] for q in P)
    b, ll = np.zeros(p), f(np.zeros(p))
    ll0, (U0, I0) = ll, UI(b)
    for it in range(60):
        U, I = UI(b)
        step = np.linalg.solve(I, U)
        while f(b + step) < ll - 1e-9:
            step /= 2
        b = b + step
        ll = f(b)
        if maxabs(step * np.sqrt(np.diag(I))) < 1e-12:
            break
    U, I = UI(b)
    V = np.linalg.inv(I)
    se = np.sqrt(np.diag(V))
    sd = np.sqrt(np.diag(I))
    N, N0 = num_information(f, b, se), num_information(f, np.zeros(p), se)
    sd0 = np.sqrt(np.diag(I0))
    check(f"{name}: |gradient*SE| at solution (complex step)", maxabs(cgrad(f, b) * se), 1e-9)
    check(f"{name}: information vs numerical, at maximum (correlation scale)", maxabs((I - N) / np.outer(sd, sd)), 1e-8)
    check(f"{name}: information vs numerical, at zero (correlation scale)", maxabs((I0 - N0) / np.outer(sd0, sd0)), 1e-8)
    start = np.where(np.arange(p) % 2, -1., 1.) * se
    o = minimize(lambda u: -f(u * se), start / se, jac=lambda u: -UI(u * se)[0] * se, method="BFGS",
                 options=dict(gtol=1e-9))
    check(f"{name}: second optimiser and start, coefficient difference / SE", maxabs(o.x - b / se), 1e-6)
    stat = dict(likelihood_ratio=2 * (ll - ll0), wald=b @ I @ b, score=U0 @ np.linalg.solve(I0, U0))
    return dict(
        event_status=cause, ties=ties, n=len(df), events=int(event.sum()), terms=names,
        coefficients={k: dict(coef=b[j], se=se[j], z=b[j] / se[j], p=chi2.sf((b[j] / se[j]) ** 2, 1),
                              lower=b[j] - Z * se[j], upper=b[j] + Z * se[j], hazard_ratio=np.exp(b[j]),
                              hr_lower=np.exp(b[j] - Z * se[j]), hr_upper=np.exp(b[j] + Z * se[j]))
                      for j, k in enumerate(names)},
        covariance=V, information=I, loglik_zero=ll0, loglik_max=ll,
        tests={k: dict(chi_square=v, df=p, p=chi2.sf(v, p)) for k, v in stat.items()},
        score_at_solution=U, _b=b, _V=V, _args=args)


# ---------------------------------------------------------------- proportional hazards
def ph_test(name, fit, blocks):
    b, V, (X, day, event, strata, ties) = fit["_b"], fit["_V"], fit["_args"]
    P, p = pieces(b, X, day, event, strata, ties), X.shape[1]
    nd = int(event.sum())
    ut = np.unique(day[event])
    K = km(day, event)["table"]
    left = {}                       # left-continuous KM, pooled over strata
    prev = 1.
    for r in K:
        left[r["time"]] = prev
        prev = r["survival"]
    rk = dict(zip(day[event], rankdata(day[event])))
    transforms = dict(identity={t: float(t) for t in ut}, log={t: np.log(t) for t in ut},
                      km={t: 1 - left[t] for t in ut}, rank={t: rk[t] for t in ut})
    out = {}
    for tr, g in transforms.items():
        U2 = sum(g[q["t"]] * q["U"] for q in P)
        I11 = sum(q["I"] for q in P)
        I12 = sum(g[q["t"]] * q["I"] for q in P)
        I22 = sum(g[q["t"]] ** 2 * q["I"] for q in P)
        M = I22 - I12 @ np.linalg.solve(I11, I12)

        def stat(j):
            x = U2[j] @ np.linalg.solve(M[np.ix_(j, j)], U2[j])
            return dict(chi_square=x, df=len(j), p=chi2.sf(x, len(j)))
        out[tr] = dict(per_term={k: stat(j) for k, j in blocks.items()}, GLOBAL=stat(list(range(p))),
                       g_at_event_times=[g[t] for t in ut])
        # direct check: score test of the extended model b + theta*g(t), derivatives by brute force
        gm = np.mean([g[q["t"]] for q in P])
        gs = np.std([g[q["t"]] for q in P])
        gc = {t: (v - gm) / gs for t, v in g.items()}
        F = lambda c: loglik(c, X, day, event, strata, ties, gc)
        c0 = np.r_[b, np.zeros(p)]
        se = np.sqrt(np.diag(V))
        u, J = cgrad(F, c0), num_information(F, c0, np.r_[se, se])
        err = [abs(u @ np.linalg.solve(J, u) - out[tr]["GLOBAL"]["chi_square"])]
        for k, j in blocks.items():
            kk = list(range(p)) + [p + a for a in j]
            uu = np.r_[np.zeros(p), u[[p + a for a in j]]]
            err.append(abs(uu @ np.linalg.solve(J[np.ix_(kk, kk)], uu) - out[tr]["per_term"][k]["chi_square"]))
        check(f"{name}: PH test {tr} vs numerical score test of extended likelihood", max(err), 1e-6)
    res = []
    for q in P:
        m = q["mean"].mean(0)
        for i in q["idx"]:
            r = X[i] - m
            res.append(dict(row=int(i) + 1, time=q["t"], stratum=str(q["stratum"]), schoenfeld=r,
                            scaled=b + nd * V @ r))
    res.sort(key=lambda r: (r["time"], r["row"]))
    check(f"{name}: Schoenfeld residuals sum to zero (times SE)",
          maxabs(sum(r["schoenfeld"] for r in res) * np.sqrt(np.diag(V))), 1e-9)
    return dict(event_times=ut, tests=out, residual_columns=fit["terms"], residuals=res)


# ---------------------------------------------------------------- Aalen-Johansen
def aalen_johansen(name, day, status):
    day, status = np.asarray(day), np.asarray(status)
    N = len(day)
    pi, C = np.array([1., 0, 0]), np.zeros((3, 3))    # event-free, cause 1, cause 2
    IF = np.zeros((N, 3))                             # d pi / d case weight
    rows, hist = [], []
    for t in np.unique(day):
        R = day >= t
        n = R.sum()
        d = np.array([((day == t) & (status == j)).sum() for j in (1, 2)], float)
        q = d / n
        A = np.array([[1 - q.sum(), q[0], q[1]], [0, 1, 0], [0, 0, 1]])
        full = np.r_[1 - q.sum(), q]
        M = (np.diag(full) - np.outer(full, full)) / n
        C = A.T @ C @ A + pi[0] ** 2 * M
        dq = np.stack([((day == t) & (status == j)).astype(float) - R * q[j - 1] for j in (1, 2)], 1) / n
        IF = IF @ A + pi[0] * np.c_[-dq.sum(1), dq]
        hist.append((t, n, d, pi[0]))
        pi = pi @ A
        row = dict(time=t, n_risk=n, events_1=int(d[0]), events_2=int(d[1]),
                   censored=int(((day == t) & (status == 0)).sum()), event_free=pi[0])
        for j in (1, 2):
            F, v = pi[j], C[j, j]
            s = np.sqrt(max(v, 0))
            lim = dict.fromkeys(("lower_loglog", "upper_loglog", "lower_log", "upper_log"), np.nan)
            if 0 < F < 1 and v > 0:
                h = Z * s / (F * abs(np.log(F)))
                lim = dict(lower_loglog=F ** np.exp(h), upper_loglog=F ** np.exp(-h),
                           lower_log=F * np.exp(-Z * s / F), upper_log=min(1., F * np.exp(Z * s / F)))
            row[f"cause_{j}"] = dict(cif=F, variance=v, std_error=s, **lim)
        rows.append(row)
        # closed form (Marubini-Valsecchi) as a second route, valid while n > d
        if all(h[1] > h[2].sum() for h in hist):
            for j in (0, 1):
                Fk = np.cumsum([h[3] * h[2][j] / h[1] for h in hist])
                mv = sum((Fk[-1] - Fk[k]) ** 2 * h[2].sum() / (h[1] * (h[1] - h[2].sum()))
                         + h[3] ** 2 * h[2][j] * (h[1] - h[2][j]) / h[1] ** 3
                         - 2 * (Fk[-1] - Fk[k]) * h[3] * h[2][j] / h[1] ** 2 for k, h in enumerate(hist))
                row.setdefault("_mv", []).append(abs(mv - C[j + 1, j + 1]))
        row["_ij"] = maxabs((IF ** 2).sum(0) - np.diag(C))
    naive = {j: km(day, status == j)["table"] for j in (1, 2)}
    for i, r in enumerate(rows):
        for j in (1, 2):
            r[f"cause_{j}"]["one_minus_km"] = 1 - naive[j][i]["survival"]
    check(f"{name}: event-free + CIFs = 1",
          max(abs(r["event_free"] + r["cause_1"]["cif"] + r["cause_2"]["cif"] - 1) for r in rows), 1e-12)
    check(f"{name}: CIF variance recursion vs Marubini-Valsecchi closed form",
          max(max(r.pop("_mv", [0.])) for r in rows), 1e-12)
    check(f"{name}: CIF variance vs infinitesimal jackknife", max(r.pop("_ij") for r in rows), 1e-12)
    return rows


# ---------------------------------------------------------------- adjusted curves
def adjusted(name, fit, z):
    b, V, a = fit["_b"], fit["_V"], fit["_args"]
    z = np.asarray(z, float)
    P = pieces(b, *a)
    mult = np.exp(z @ b)
    H = v1 = 0.
    q = np.zeros(len(b))
    rows = []
    for s in P:
        H += mult * (1 / s["den"]).sum()
        v1 += mult ** 2 * (1 / s["den"] ** 2).sum()
        q = q + mult * ((z - s["mean"]) / s["den"][:, None]).sum(0)
        se = np.sqrt(v1 + q @ V @ q)
        rows.append(dict(time=s["t"], n_risk=int((a[1] >= s["t"]).sum()), events=s["d"], cumulative_hazard=H,
                         se_cumulative_hazard=se, survival=np.exp(-H),
                         lower_loglog=np.exp(-H * np.exp(Z * se / H)), upper_loglog=np.exp(-H * np.exp(-Z * se / H)),
                         lower_log=np.exp(-H - Z * se), upper_log=min(1., np.exp(-H + Z * se))))

    def Hlast(bb):
        w, tot = np.exp(a[0] @ bb), 0
        for s in P:
            D = np.zeros(len(a[1]), bool)
            D[s["idx"]] = True
            for l in range(s["d"]):
                tot = tot + 1 / (w[a[1] >= s["t"]].sum() - l / s["d"] * w[D].sum())
        return np.exp(z @ bb) * tot
    check(f"{name}: dH/dbeta at last event time vs complex step (times SE)",
          maxabs((cgrad(Hlast, b) - q) * np.sqrt(np.diag(V))), 1e-10)
    return rows


# ---------------------------------------------------------------- main
def main():
    adm, ties, coh, mono = make_inputs()
    out = dict(_about=dict(
        source="make_reference.py; formulas coded from definitions with numpy/scipy only; see README.md",
        seed=SEED, versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        confidence_level=0.95, z=Z, null="undefined, infinite or not reached"))

    data = dict(admissions=adm, cohort=coh)
    out["kaplan_meier"], out["aalen_johansen"] = {}, {}
    for k, d in data.items():
        sets = dict(overall=d, group_0=d[d.group == 0], group_1=d[d.group == 1])
        out["kaplan_meier"][k] = {s: km(e.day, e.status == 1) for s, e in sets.items()}
        out["aalen_johansen"][k] = {s: aalen_johansen(f"AJ {k} {s}", e.day, e.status) for s, e in sets.items()}
        for s, e in sets.items():
            one = aalen_johansen(f"AJ {k} {s}, cause 1 only", e.day, (e.status == 1).astype(int))
            check(f"KM {k} {s}: Greenwood vs infinitesimal jackknife (single-cause recursion)",
                  max(abs(r["cause_1"]["variance"] - q["greenwood_variance"]) for r, q in
                      zip(one, out["kaplan_meier"][k][s]["table"]) if q["survival"] > 0), 1e-12)
    toy = dict(day=[1, 2, 3, 4], status=[1, 1, 1, 1])
    out["kaplan_meier"]["exact_half_example"] = dict(input=toy, **km(toy["day"], np.array(toy["status"]) == 1))

    out["logrank"] = dict(
        admissions_group=logrank(adm.day, adm.status == 1, adm.group),
        ties_group=logrank(ties.day, ties.status == 1, ties.group),
        cohort_group=logrank(coh.day, coh.status == 1, coh.group),
        cohort_unit=logrank(coh.day, coh.status == 1, coh.unit),
        monotone_group=logrank(mono.day, mono.status == 1, mono.group))

    B, Cc = (coh.unit == "B").astype(float), (coh.unit == "C").astype(float)
    designs = dict(
        cohort_group=(coh[["group"]], ["group"], None, dict(group=[0])),
        cohort_group_age_unit=(np.c_[coh.group, coh.age, B, Cc], ["group", "age", "unit[B]", "unit[C]"], None,
                               dict(group=[0], age=[1], unit=[2, 3])),
        cohort_group_age_strata_unit=(coh[["group", "age"]], ["group", "age"], coh.unit, dict(group=[0], age=[1])),
        cohort_group_by_age=(np.c_[coh.group, coh.age, coh.group * coh.age], ["group", "age", "group:age"], None,
                             {"group": [0], "age": [1], "group:age": [2]}))
    C, PH = {}, {}
    for tie in ("efron", "breslow"):
        for k, d in dict(admissions_group=adm, ties_group=ties).items():
            C[f"{k}__{tie}"] = cox(f"Cox {k} {tie}", d, d[["group"]], ["group"], ties=tie)
        for k, (X, nm, st, bl) in designs.items():
            key = f"{k}__{tie}"
            C[key] = cox(f"Cox {k} {tie}", coh, X, nm, ties=tie, strata=st)
            if tie == "efron":
                PH[key] = ph_test(f"PH {k}", C[key], bl)
    X, nm = designs["cohort_group_age_unit"][:2]
    C["cause2_cohort_group_age_unit__efron"] = cox("Cox cause 2 cohort", coh, X, nm, cause=2)
    U0 = cgrad(lambda b: loglik(b, *C["cohort_group__breslow"]["_args"]), np.zeros(1))[0]
    lr = out["logrank"]["cohort_group"]
    check("log-rank O-E (cohort, group 1) = Breslow Cox score at zero", abs(U0 - (lr["observed"] - lr["expected"])[1]), 1e-10)

    main_fit = C["cohort_group_age_unit__efron"]
    out["adjusted_survival"] = dict(model="cohort_group_age_unit__efron", profiles={
        f"group_{g}_age_70_unit_A": dict(covariates=dict(group=g, age=70, unit="A"),
                                         table=adjusted(f"adjusted curve group {g}", main_fit, [g, 70, 0, 0]))
        for g in (0, 1)})
    out["proportional_hazards"] = PH

    # monotone likelihood
    ma = (mono[["group"]].to_numpy(float), mono.day.to_numpy(), (mono.status == 1).to_numpy(), np.zeros(len(mono), int))
    g0 = mono[mono.group == 0]
    out["monotone"] = {}
    for tie in ("efron", "breslow"):
        sup = loglik(np.zeros(1), g0[["group"]].to_numpy(float), g0.day.to_numpy(), (g0.status == 1).to_numpy(),
                     np.zeros(len(g0), int), tie)
        path = []
        for b in [5, 2, 1, 0, -1, -2, -5, -10, -15, -20, -25, -30]:
            P = pieces(np.array([float(b)]), *ma, tie)
            path.append(dict(coef=b, loglik=loglik(np.array([float(b)]), *ma, tie),
                             gradient=sum(q["U"] for q in P)[0], information=sum(q["I"] for q in P)[0, 0]))
        ll0 = path[3]["loglik"]
        inc = np.diff([r["loglik"] for r in path])
        out["monotone"][tie] = dict(
            finite_estimate_exists=False, direction="coefficient -> -infinity", path=path, loglik_zero=ll0,
            loglik_supremum=sup, likelihood_ratio_at_supremum=2 * (sup - ll0),
            strictly_increasing_as_coef_falls=bool((inc > 0).all()),
            gradient_negative_everywhere_on_path=bool(all(r["gradient"] < 0 for r in path)))
        check(f"monotone {tie}: path strictly increasing and gradient negative (0 = yes)",
              0 if (inc > 0).all() and all(r["gradient"] < 0 for r in path) else 1, 0)
        check(f"monotone {tie}: loglik at -30 vs analytic supremum", abs(path[-1]["loglik"] - sup), 1e-10)
    for v in C.values():
        for k in ("_b", "_V", "_args"):
            del v[k]
    out["cox"] = C

    # handoff
    steps = pd.read_csv(HERE / "handoff_steps.csv").set_index("day")
    K = {r["time"]: r for r in out["kaplan_meier"]["admissions"]["overall"]["table"]}
    A = {r["time"]: r for r in out["aalen_johansen"]["admissions"]["overall"]}
    e = 0.
    assert set(K) == set(steps.index)
    for t, r in steps.iterrows():
        a = A[t]
        e = max(e, maxabs(np.array([a["n_risk"], a["events_1"], a["events_2"], a["censored"], K[t]["survival"],
                                    a["cause_1"]["cif"], a["cause_2"]["cif"], a["event_free"]]) - r.to_numpy()))
    check("handoff steps.csv, all columns", e, 1e-10)
    last = max(K)
    check("handoff net_KM", abs(K[last]["survival"] - 0.234375), 1e-10)
    check("handoff CIF", abs(A[last]["cause_1"]["cif"] - 0.5833333333333333), 1e-10)
    check("handoff logrank", abs(out["logrank"]["admissions_group"]["chi_square"] - 0.0014483757500517252), 1e-10)
    check("handoff cox_logHR", abs(C["admissions_group__efron"]["coefficients"]["group"]["coef"] + 0.030340220683372995), 1e-6)
    out["_self_checks"] = CHECKS
    (HERE / "expected.json").write_text(json.dumps(clean(out), indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    for k, v in CHECKS.items():
        print("ok  " if v["passed"] else "FAIL", f"{v['max_abs_error']:.2e}", k)
    for k in C:
        print(k, {t: (round(c["coef"], 5), round(c["se"], 5)) for t, c in C[k]["coefficients"].items()},
              {t: round(float(c["chi_square"]), 4) for t, c in C[k]["tests"].items()})
    for k, v in out["logrank"].items():
        print(k, v["chi_square"], v["p"])
    for k, v in out["kaplan_meier"].items():
        for s, r in (v.items() if k != "exact_half_example" else [("toy", v)]):
            print(k, s, r["median"], r["median_lower"], r["median_upper"], r["exact_half_interval"])
    for k, v in PH.items():
        print(k, {t: round(float(x["GLOBAL"]["p"]), 4) for t, x in v["tests"].items()})
    print(out["monotone"]["efron"]["loglik_zero"], out["monotone"]["efron"]["loglik_supremum"])


if __name__ == "__main__":
    main()
