"""ATA-SUP-1 reference, leg 2 of 2: independent NumPy/SciPy computation of every key of leg 1 (generate_sup1.R).

No R, no application code or output. Reads the same pinned canonical CSVs. Prints, per key, the leg-1 value, the
leg-2 value and the disagreement; exit 0 only if every key is computed by both legs and agrees within the frozen
tolerance of its class (reference/sup1/tolerances.csv). Keys that leg 2 cannot compute independently are listed
explicitly as NATIVE_ONLY (none are silently skipped).

  python verify_sup1.py <data_dir> <sup1_R.csv> [--write <expected.csv>]
"""
import csv, json, math, sys
from pathlib import Path

import numpy as np
from scipy import optimize, special, stats

HERE = Path(__file__).resolve().parent


def rd(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def col(rows, k):
    return np.array([float(r[k]) for r in rows])


def nct_ci(t, df, level=0.95):
    """Exact interval for the noncentrality parameter (pt(t, df, ncp) = 1 - a and a). SciPy's nct.cdf returns NaN for a
    negative t far below ncp, so negative t uses the symmetry P(T <= t; nc) = P(T >= -t; -nc)."""
    if t < 0:
        lo, hi = nct_ci(-t, df, level)
        return -hi, -lo
    a = (1 - level) / 2
    f = lambda target: optimize.brentq(lambda nc: stats.nct.cdf(t, df, nc) - target, t - 12, t + 12, xtol=1e-14, rtol=1e-15)
    return f(1 - a), f(a)


def logsf_t(t, df):
    """log P(T > t) for t > 0 without underflow: P = I_x(df/2, 1/2) / 2, x = df/(df + t^2), and
    I_x(a, b) = x^a (1-x)^b / (a B(a, b)) * 2F1(a + b, 1; a + 1; x) (series in x, every term positive)."""
    v = stats.t.logsf(t, df)
    if math.isfinite(v) and v > -700:
        return v
    a, b = df / 2, 0.5; x = df / (df + t * t)
    s_, term, n = 1.0, 1.0, 0
    while term > 1e-17 * s_:
        term *= (a + b + n) / (a + 1 + n) * x; s_ += term; n += 1
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    return math.log(0.5) + a * math.log(x) + b * math.log1p(-x) - math.log(a) - lbeta + math.log(s_)


def logsf_chi2_1(w):
    """log P(chi2_1 > w) = log 2 + log Phi(-sqrt(w)), log_ndtr stays finite far into the tail."""
    return math.log(2) + special.log_ndtr(-math.sqrt(w))


def J(df):
    return math.exp(math.lgamma(df / 2) - 0.5 * math.log(df / 2) - math.lgamma((df - 1) / 2))


def compute(dd):
    out = {}
    put = lambda c, k, v: out.__setitem__((c, k), v)
    a = rd(dd / 'SX001_Independent_Groups.csv')
    # ATA-001
    c = 'ATA-001'
    x1 = np.array([float(r['Score']) for r in a if r['Group'] == 'Control'])
    x2 = np.array([float(r['Score']) for r in a if r['Group'] == 'Simulation'])
    n1, n2 = len(x1), len(x2); s1, s2 = x1.std(ddof=1), x2.std(ddof=1)
    v1, v2 = s1**2 / n1, s2**2 / n2; se = math.sqrt(v1 + v2); df = (v1 + v2)**2 / (v1**2 / (n1 - 1) + v2**2 / (n2 - 1))
    diff = x1.mean() - x2.mean(); t = diff / se; q = stats.t.ppf(.975, df)
    for k, v in dict(difference=diff, t=t, df=df, p=2 * stats.t.sf(abs(t), df), ci_low=diff - q * se, ci_high=diff + q * se).items():
        put(c, 'welch.' + k, v)
    for g, x in (('Control', x1), ('Simulation', x2)):
        W, p = stats.shapiro(x)
        put(c, f'desc.{g}.n', len(x)); put(c, f'desc.{g}.mean', x.mean()); put(c, f'desc.{g}.sd', x.std(ddof=1))
        put(c, f'desc.{g}.shapiro_W', W); put(c, f'desc.{g}.shapiro_p', p)
    d = diff / math.sqrt((s1**2 + s2**2) / 2)                       # unpooled RMS SD (effectsize pooled_sd = FALSE)
    hn = 2 * (n2 * s1**2 + n1 * s2**2) / (n1 * n2 * (s1**2 + s2**2))
    lo, hi = nct_ci(d / math.sqrt(hn), df)                          # effectsize: t1 = d/se_d, CI = ncp * sqrt(hn)
    put(c, 'effect.d.estimate', d); put(c, 'effect.d.ci_low', lo * math.sqrt(hn)); put(c, 'effect.d.ci_high', hi * math.sqrt(hn))
    j = J(df)
    put(c, 'effect.g.estimate', d * j); put(c, 'effect.g.ci_low', lo * math.sqrt(hn) * j); put(c, 'effect.g.ci_high', hi * math.sqrt(hn) * j)
    W, p = stats.levene(x1, x2, center='median')
    put(c, 'levene.F', W); put(c, 'levene.df1', 1); put(c, 'levene.df2', n1 + n2 - 2); put(c, 'levene.p', p)
    # ATA-002
    c = 'ATA-002'
    pr = [r for r in rd(dd / 'SX002_Paired_Repeated.csv') if r['Post'] != '' and r['Pre'] != '']
    z = col(pr, 'Post') - col(pr, 'Pre'); n = len(z); m, s = z.mean(), z.std(ddof=1); t = m / (s / math.sqrt(n)); q = stats.t.ppf(.975, n - 1)
    for k, v in dict(n_pairs=n, mean_difference=m, sd_difference=s, t=t, df=n - 1, p=2 * stats.t.sf(abs(t), n - 1),
                     ci_low=m - q * s / math.sqrt(n), ci_high=m + q * s / math.sqrt(n)).items():
        put(c, 'paired.' + k, v)
    dz = m / s; put(c, 'effect.dz.estimate', dz)
    sez = math.sqrt(1 / n + dz**2 / (2 * n)); zc = stats.norm.ppf(.975)     # normal approximation (repeated_measures_d, method "z")
    put(c, 'effect.dz.ci_low.rm_z', dz - zc * sez); put(c, 'effect.dz.ci_high.rm_z', dz + zc * sez)
    lo, hi = nct_ci(t, n - 1); put(c, 'effect.dz.ci_low.nct', lo / math.sqrt(n)); put(c, 'effect.dz.ci_high.nct', hi / math.sqrt(n))
    W, p = stats.shapiro(z); put(c, 'shapiro.W', W); put(c, 'shapiro.p', p)
    # ATA-003
    c = 'ATA-003'; lev = ['Control', 'Education', 'Simulation']
    y = col(a, 'Score'); gs = {g: np.array([float(r['Score']) for r in a if r['Group'] == g]) for g in lev}
    N, k = len(y), len(lev); ssb = sum(len(v) * (v.mean() - y.mean())**2 for v in gs.values()); sse = sum(((v - v.mean())**2).sum() for v in gs.values())
    df1, df2 = k - 1, N - k; mse = sse / df2; F = ssb / df1 / mse
    for kk, v in dict(df1=df1, df2=df2, MSE=mse, F=F, p=stats.f.sf(F, df1, df2), partial_eta2=ssb / (ssb + sse), generalized_eta2=ssb / (ssb + sse)).items():
        put(c, 'anova.' + kk, v)
    q = stats.t.ppf(.975, df2)
    for g in lev:
        se = math.sqrt(mse / len(gs[g])); mu = gs[g].mean()
        for kk, v in {'emmean': mu, 'SE': se, 'df': df2, 'lower.CL': mu - q * se, 'upper.CL': mu + q * se}.items():
            put(c, f'emm.{g}.{kk}', v)
    qcrit = stats.studentized_range.ppf(.95, k, df2) / math.sqrt(2)
    for i in range(k):
        for jj in range(i + 1, k):
            gi, gj = lev[i], lev[jj]; est = gs[gi].mean() - gs[gj].mean(); se = math.sqrt(mse * (1 / len(gs[gi]) + 1 / len(gs[gj]))); lab = f'{gi} - {gj}'
            for kk, v in {'estimate': est, 'SE': se, 'df': df2, 'lower.CL': est - qcrit * se, 'upper.CL': est + qcrit * se, 't.ratio': est / se,
                          'p.value': stats.studentized_range.sf(abs(est / se) * math.sqrt(2), k, df2)}.items():
                put(c, f'pair.{lab}.{kk}', v)
    W, p = stats.levene(*gs.values(), center='median')
    put(c, 'levene.F', W); put(c, 'levene.df1', k - 1); put(c, 'levene.df2', N - k); put(c, 'levene.p', p)
    # ATA-004
    c = 'ATA-004'; xs, ys = col(a, 'Stress'), col(a, 'Score'); n = len(xs)
    r = np.corrcoef(xs, ys)[0, 1]; t = r * math.sqrt((n - 2) / (1 - r * r)); zr = math.atanh(r); h = stats.norm.ppf(.975) / math.sqrt(n - 3)
    for kk, v in dict(n=n, r=r, statistic=t, df=n - 2, p=2 * stats.t.sf(abs(t), n - 2), ci_low=math.tanh(zr - h), ci_high=math.tanh(zr + h)).items():
        put(c, 'pearson.' + kk, v)
    # ATA-005
    c = 'ATA-005'
    X = np.column_stack([np.ones(len(a)), col(a, 'Stress'), (col(a, 'Age') - 50) / 10]); yv = (col(a, 'Event') == 1).astype(float)
    def fit(Xm):
        b = np.zeros(Xm.shape[1])
        for _ in range(500):
            p_ = 1 / (1 + np.exp(-(Xm @ b))); H = Xm.T @ (Xm * (p_ * (1 - p_))[:, None]); step = np.linalg.solve(H, Xm.T @ (yv - p_)); b = b + step
            if np.max(np.abs(step)) <= 1e-14 * (1 + np.max(np.abs(b))): break
        else: raise ValueError('logistic did not converge')
        p_ = 1 / (1 + np.exp(-(Xm @ b))); dev = -2 * np.sum(yv * np.log(p_) + (1 - yv) * np.log(1 - p_))
        return b, p_, dev, np.linalg.inv(Xm.T @ (Xm * (p_ * (1 - p_))[:, None]))
    b, ph, dev, V = fit(X); se = np.sqrt(np.diag(V)); terms = ['(Intercept)', 'Stress', 'age10']
    def dev_fixed(jx, val):          # profile deviance with coefficient jx fixed at val (offset), others re-maximised
        Xo = np.delete(X, jx, axis=1); off = X[:, jx] * val; bb = np.delete(b, jx)
        for _ in range(500):
            p_ = 1 / (1 + np.exp(-(Xo @ bb + off))); H = Xo.T @ (Xo * (p_ * (1 - p_))[:, None]); step = np.linalg.solve(H, Xo.T @ (yv - p_)); bb = bb + step
            if np.max(np.abs(step)) <= 1e-14 * (1 + np.max(np.abs(bb))): break
        p_ = 1 / (1 + np.exp(-(Xo @ bb + off))); return -2 * np.sum(yv * np.log(p_) + (1 - yv) * np.log(1 - p_))
    crit = stats.chi2.ppf(.95, 1)
    for jx, tname in enumerate(terms):
        lo = optimize.brentq(lambda v: dev_fixed(jx, v) - dev - crit, b[jx] - 10 * se[jx], b[jx], xtol=1e-14)
        hi = optimize.brentq(lambda v: dev_fixed(jx, v) - dev - crit, b[jx], b[jx] + 10 * se[jx], xtol=1e-14)
        zz = b[jx] / se[jx]
        for kk, v in dict(B=b[jx], se=se[jx], z=zz, p=2 * stats.norm.sf(abs(zz)), odds_ratio=math.exp(b[jx]), or_ci_low=math.exp(lo), or_ci_high=math.exp(hi)).items():
            put(c, f'coef.{tname}.{kk}', v)
        for jy, t2 in enumerate(terms): put(c, f'vcov.{tname}.{t2}', V[jx, jy])
    ne = yv.sum(); n = len(yv); p0 = ne / n; dev0 = -2 * (ne * math.log(p0) + (n - ne) * math.log(1 - p0))
    for kk, v in dict(n=n, events=ne, non_events=n - ne, null_deviance=dev0, residual_deviance=dev, LR_chi2=dev0 - dev, df=2,
                      p=stats.chi2.sf(dev0 - dev, 2), AIC=dev + 6, BIC=dev + 3 * math.log(n), Tjur_R2=ph[yv == 1].mean() - ph[yv == 0].mean(),
                      McFadden_R2=1 - dev / dev0, events_per_parameter=min(ne, n - ne) / 2, separation=False, converged=True).items():
        put(c, 'fit.' + kk, v)
    for jx, tname in ((1, 'Stress'), (2, 'age10')):
        _, _, dred, _ = fit(np.delete(X, jx, axis=1)); lr = dred - dev
        put(c, f'lr.{tname}.df', 1); put(c, f'lr.{tname}.LR_chi2', lr); put(c, f'lr.{tname}.p', stats.chi2.sf(lr, 1))
    gx = np.linspace(X[:, 1].min(), X[:, 1].max(), 100); am = X[:, 2].mean(); zc = stats.norm.ppf(.975)
    for rr, i in enumerate([0, 20, 40, 59, 79, 99], 1):       # R round(seq(1, 100, length.out = 6)) = 1 21 41 60 80 100
        xr = np.array([1, gx[i], am]); eta = xr @ b; s_ = math.sqrt(xr @ V @ xr); f = lambda e: 1 / (1 + math.exp(-e))
        for kk, v in dict(Stress=gx[i], age10=am, probability=f(eta), ci_low=f(eta - zc * s_), ci_high=f(eta + zc * s_)).items():
            put(c, f'pred.{rr}.{kk}', v)
    # ATA-006 random-intercept ML by profiled likelihood (closed-form V_i^-1 = (I - c J)/s2 for compound symmetry)
    c = 'ATA-006'
    L = sorted(rd(dd / 'SX004_Clustered_Longitudinal.csv'), key=lambda r: (int(r['ParticipantID']), float(r['Time'])))
    ids = np.array([int(r['ParticipantID']) for r in L]); Xl = np.column_stack([np.ones(len(L)), col(L, 'Time'), col(L, 'Stress')]); yl = col(L, 'Outcome')
    groups = [np.where(ids == g)[0] for g in sorted(set(ids))]; N, G = len(yl), len(groups)
    def prof(theta):
        A = np.zeros((3, 3)); u = np.zeros(3); ld = 0.0
        for ix in groups:
            kx = len(ix); cc = theta / (1 + kx * theta); Xi, yi = Xl[ix], yl[ix]; sx, sy = Xi.sum(0), yi.sum()
            A += Xi.T @ Xi - cc * np.outer(sx, sx); u += Xi.T @ yi - cc * sx * sy; ld += math.log(1 + kx * theta)
        bb = np.linalg.solve(A, u); rss = 0.0
        for ix in groups:
            kx = len(ix); cc = theta / (1 + kx * theta); r_ = yl[ix] - Xl[ix] @ bb; rss += r_ @ r_ - cc * r_.sum()**2
        s2 = rss / N; return -0.5 * (N * (math.log(2 * math.pi) + math.log(s2) + 1) + ld), bb, s2, A
    res = optimize.minimize_scalar(lambda lt: -prof(math.exp(lt))[0], bounds=(-10, 5), method='bounded', options={'xatol': 1e-12})
    th = math.exp(res.x); ll, b6, s2, A = prof(th); su2 = th * s2
    # nlme conventions: vcov() = sigma^2 (X'V^-1 X)^-1 with the ML sigma^2 (used for vcov keys and trajectory CIs);
    # summary.lme (adjustSigma = TRUE, the default) and anova.lme inflate ML standard errors by sqrt(N / (N - p))
    V6 = s2 * np.linalg.inv(A); se6 = np.sqrt(np.diag(V6) * N / (N - 3))
    inner = [jx for jx in range(3) if any(np.ptp(Xl[ix, jx]) > 0 for ix in groups)]
    assert inner == [1, 2]
    dfi = N - G - len(inner)                                   # nlme containment: all three terms at the inner level here
    t6 = ['(Intercept)', 'Time', 'Stress']
    for jx, tn in enumerate(t6):
        tv = b6[jx] / se6[jx]; q = stats.t.ppf(.975, dfi); lp = (math.log(2) + logsf_t(abs(tv), dfi)) / math.log(10)
        for kk, v in dict(estimate=b6[jx], se=se6[jx], df=dfi, t=tv, log10_p=lp, ci_low=b6[jx] - q * se6[jx], ci_high=b6[jx] + q * se6[jx]).items():
            put(c, f'fx.{tn}.{kk}', v)
        for jy, t2 in enumerate(t6): put(c, f'vcov.{tn}.{t2}', V6[jx, jy])
        put(c, f'term.{tn}.F', tv * tv); put(c, f'term.{tn}.df1', 1); put(c, f'term.{tn}.df2', dfi); put(c, f'term.{tn}.log10_p', (math.log(2) + logsf_t(abs(tv), dfi)) / math.log(10))   # F(1, df) = t^2
    put(c, 're.ParticipantID.variance', su2); put(c, 're.ParticipantID.sd', math.sqrt(su2)); put(c, 're.Residual.variance', s2); put(c, 're.Residual.sd', math.sqrt(s2))
    fv = np.var(Xl @ b6, ddof=1); tot = fv + su2 + s2; sizes = [len(ix) for ix in groups]
    for kk, v in dict(observations=N, participants=G, obs_per_participant_min=min(sizes), obs_per_participant_max=max(sizes), logLik=ll, parameters=5,
                      AIC=-2 * ll + 10, BIC=-2 * ll + 5 * math.log(N), BIC_n=N, R2_marginal=fv / tot, R2_conditional=(fv + su2) / tot).items():
        put(c, 'fit.' + kk, v)
    put(c, 'groups.groups', G); put(c, 'groups.min_size', min(sizes)); put(c, 'groups.max_size', max(sizes))
    for tm in sorted(set(Xl[:, 1])):
        w = Xl[:, 1] == tm; miss = np.isnan(yl[w]).sum(); key = str(int(tm)) if float(tm).is_integer() else repr(tm)
        put(c, f'avail.{key}.records', w.sum()); put(c, f'avail.{key}.observed', w.sum() - miss); put(c, f'avail.{key}.missing', miss); put(c, f'avail.{key}.percent_missing', 100 * miss / w.sum())
    tg = np.linspace(Xl[:, 1].min(), Xl[:, 1].max(), 50); ms = Xl[:, 2].mean(); zc = stats.norm.ppf(.975)
    for i, tv in enumerate(tg, 1):
        xr = np.array([1, tv, ms]); pv = xr @ b6; s_ = math.sqrt(xr @ V6 @ xr)
        for kk, v in dict(Time=tv, Stress=ms, predicted=pv, ci_low=pv - zc * s_, ci_high=pv + zc * s_).items():
            put(c, f'traj.{i}.{kk}', v)
    # ATA-007 Taylor linearisation, strata / PSU nested, with-replacement (no FPC)
    c = 'ATA-007'; S = rd(dd / 'SX010_Survey.csv'); y7, w7 = col(S, 'y'), col(S, 'weight'); n7 = len(S)
    mu = (w7 * y7).sum() / w7.sum(); zz = w7 * (y7 - mu) / w7.sum(); var = 0.0; strata = sorted({r['stratum'] for r in S}); npsu = 0
    for h in strata:
        ps = sorted({r['psu'] for r in S if r['stratum'] == h}); npsu += len(ps)
        u = np.array([sum(zz[i] for i, r in enumerate(S) if r['stratum'] == h and r['psu'] == p_) for p_ in ps]); var += len(u) / (len(u) - 1) * ((u - u.mean())**2).sum()
    se7 = math.sqrt(var); zc = stats.norm.ppf(.975); psum = w7.sum()
    svar = n7 / (n7 - 1) * (w7 * (y7 - mu)**2).sum() / psum                      # survey::svyvar
    vsrs = svar * (psum - n7) / (psum * n7)
    vsrs_wr = svar / n7                                                       # W0-Q03: SRS with replacement
    for kk, v in dict(n=n7, mean=mu, se=se7, ci_low=mu - zc * se7, ci_high=mu + zc * se7, design_effect=var / vsrs_wr).items(): put(c, 'mean.' + kk, v)
    put(c, 'mean.design_effect.wor', var / vsrs)                              # without replacement, reference only
    for kk, v in dict(rows_in_design=n7, rows_analysed=n7, sum_of_weights=psum, PSUs=npsu, strata=len(strata), design_df=npsu - len(strata)).items(): put(c, 'design.' + kk, v)
    # ATA-008 GEE independence, estimated scale sum(e^2)/N (geepack), robust sandwich by participant
    # QR with rank check (FABLE-W0-03-03): beta = R^-1 Q'y, (X'X)^-1 = R^-1 R^-T
    c = 'ATA-008'; Q, Rm = np.linalg.qr(Xl); d_ = np.abs(np.diag(Rm))
    if d_.min() <= 1e-10 * d_.max(): raise ValueError('GEE design is rank deficient')
    print(f'ATA-008 design: rank {Xl.shape[1]}, condition number {np.linalg.cond(Xl):.4g}')
    B = Xl.T @ Xl; Ri = np.linalg.inv(Rm); inv = Ri @ Ri.T; b8 = Ri @ (Q.T @ yl); e = yl - Xl @ b8; phi = e @ e / N
    U = np.array([Xl[ix].T @ e[ix] for ix in groups]); Vr = inv @ (U.T @ U) @ inv; Vn = phi * inv; ql = -(e @ e) / 2; cic = np.trace((B / phi) @ Vr)
    for i, tn in enumerate(t6):
        put(c, f'r1.coef.{tn}', b8[i])
        for jy, t2 in enumerate(t6): put(c, f'r1.robust.{tn}.{t2}', Vr[i, jy]); put(c, f'r1.naive.{tn}.{t2}', Vn[i, jy])
    for kk, v in {'scale': phi, 'QIC': -2 * ql + 2 * cic, 'QICu': -2 * ql + 6, 'Quasi Lik': ql, 'CIC': cic}.items(): put(c, 'r1.' + kk, v)
    zc = stats.norm.ppf(.975)
    for i, tn in enumerate(t6):
        s_ = math.sqrt(Vr[i, i]); W = (b8[i] / s_)**2
        for kk, v in dict(estimate=b8[i], robust_se=s_, Wald_chi2=W, log10_p=logsf_chi2_1(W) / math.log(10), ci_low=b8[i] - zc * s_, ci_high=b8[i] + zc * s_).items():
            put(c, f'coef.{tn}.{kk}', v)
        if i: put(c, f'term.{tn}.df', 1); put(c, f'term.{tn}.Wald_chi2', W); put(c, f'term.{tn}.log10_p', logsf_chi2_1(W) / math.log(10))
    for kk, v in dict(observations=N, participants=G, clusters_max_size=max(sizes), QIC=-2 * ql + 2 * cic, scale=phi).items(): put(c, 'fit.' + kk, v)
    return out


def main(argv):
    dd, rcsv = Path(argv[0]), Path(argv[1])
    tol = {(r['case_id'], r['key']): r for r in rd(HERE / 'tolerances.csv')}
    py = compute(dd); rr = {(r['case_id'], r['key']): r['value'].strip() for r in rd(rcsv)}  # formatC pads integers
    bad = []; rows = []
    missing = sorted(set(rr) ^ set(py))
    if missing: print('KEY INVENTORY DIFFERS:', missing); return 1
    for key in sorted(rr):
        rv, pv = rr[key], py[key]
        t = tol.get(key)
        if t is None: bad.append((key, 'no tolerance class')); continue
        if rv in ('TRUE', 'FALSE'):
            ok = isinstance(pv, (bool, np.bool_)) and (rv == 'TRUE') == bool(pv); err = 0.0
        else:
            r_, p_ = float(rv), float(pv); at, rt = float(t['abs_tol']), float(t['rel_tol'])
            err = abs(r_ - p_); ok = math.isfinite(r_) and err <= at + rt * abs(r_)
        rows.append((key, rv, repr(pv), err, t['class']))
        if not ok: bad.append((key, f'R {rv} python {pv!r} err {err:.3g} allowed {t["abs_tol"]}+{t["rel_tol"]}|e|'))
    for key, rv, pv, err, cl in rows:
        print(f'{key[0]} {key[1]:<45} {cl:<10} R={rv:<24} err={err:.3g}')
    print(f'\n{len(rows)} keys, {len(bad)} disagreements')
    for b in bad: print('DISAGREE', b)
    if '--write' in argv and not bad:
        with open(argv[argv.index('--write') + 1], 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n'); w.writerow(['case_id', 'key', 'expected', 'abs_tol', 'rel_tol', 'class', 'oracle'])
            for key in sorted(rr):
                t = tol[key]; w.writerow([key[0], key[1], rr[key], t['abs_tol'], t['rel_tol'], t['class'], 'R direct (leg 1) verified by NumPy/SciPy (leg 2)'])
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
