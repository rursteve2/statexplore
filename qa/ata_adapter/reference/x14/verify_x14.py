"""ATA-CONTRACT-1.4 (ATA-X14) reference, leg 2 of 2: independent NumPy / SciPy / statsmodels computation of every key of
leg 1 (generate_x14.R), of the analysed-row rosters and of the ATA-109 bootstrap draws.

No R, no application code or output. Reads the same pinned canonical CSVs. Every key must be computed by both legs and
agree within the frozen tolerance of its class (classes_x14.py) before build_x14.py writes the expected file.

The ATA-109 draws are reproduced from the declared protocol with an independent implementation of R's
Mersenne-Twister seeding (set.seed scrambling, MT19937) and of R_unif_index's rejection sampling (sample.kind =
"Rejection"), so the draw-by-draw comparison has two legs as well.

  python verify_x14.py <data_dir>   ->  returns {(case, key): value}, rosters, draws  (used by build_x14.py)
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats
import statsmodels.api as sm
import statsmodels.formula.api as smf

LN10 = math.log(10)


def rd(dd, member):
    """R read.csv(na.strings = ""): only empty fields are missing."""
    d = pd.read_csv(Path(dd) / member, keep_default_na=False, na_values=[''], dtype=str)
    for c in d.columns:
        try:
            d[c] = pd.to_numeric(d[c])
        except (ValueError, TypeError):
            pass
    d['row'] = np.arange(1, len(d) + 1)
    return d


def complete(d, cols):
    return d[d[cols].notna().all(axis=1)]


def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); m = len(p); out = np.empty(m); run = 0.0
    for i, j in enumerate(o):
        run = max(run, min(1.0, (m - i) * p[j])); out[j] = run
    return out


def log10_p_t(t, df):
    return (stats.t.logsf(abs(t), df) + math.log(2)) / LN10


def log10_p_z(z):
    return (stats.norm.logsf(abs(z)) + math.log(2)) / LN10


def welch(x, y, level=0.95):
    n1, n2 = len(x), len(y); v1, v2 = x.var(ddof=1) / n1, y.var(ddof=1) / n2; se = math.sqrt(v1 + v2)
    df = (v1 + v2) ** 2 / (v1 ** 2 / (n1 - 1) + v2 ** 2 / (n2 - 1)); diff = x.mean() - y.mean(); t = diff / se
    q = stats.t.ppf(1 - (1 - level) / 2, df)
    return dict(difference=diff, t=t, df=df, p=2 * stats.t.sf(abs(t), df), log10_p=log10_p_t(t, df), ci_low=diff - q * se, ci_high=diff + q * se, se=se)


def nct_ci(t, df, level=0.95):
    """Exact interval for the noncentrality parameter: P(T <= t; nc) = 1 - a and a (symmetry for negative t)."""
    if t < 0:
        lo, hi = nct_ci(-t, df, level)
        return -hi, -lo
    a = (1 - level) / 2
    f = lambda target: optimize.brentq(lambda nc: stats.nct.cdf(t, df, nc) - target, t - 15, t + 15, xtol=1e-14, rtol=1e-15)
    return f(1 - a), f(a)


# ---- R's RNG: set.seed(seed, "Mersenne-Twister", "Inversion", "Rejection") and sample.int(n, n, replace = TRUE) -------
class RMersenneTwister:
    N, M = 624, 397

    def __init__(self, seed):
        s = seed & 0xFFFFFFFF
        for _ in range(50):                       # RNG_Init: initial scrambling
            s = (69069 * s + 1) & 0xFFFFFFFF
        state = []
        for _ in range(625):                      # n_seed = 1 + 624 (mti slot + state)
            s = (69069 * s + 1) & 0xFFFFFFFF
            state.append(s)
        self.mt = state[1:]; self.mti = 624       # FixupSeeds: dummy[0] = mti = N

    def _int32(self):
        N, M, mt = self.N, self.M, self.mt
        if self.mti >= N:
            for kk in range(N):
                y = (mt[kk] & 0x80000000) | (mt[(kk + 1) % N] & 0x7FFFFFFF)
                mt[kk] = mt[(kk + M) % N] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)
            self.mti = 0
        y = mt[self.mti]; self.mti += 1
        y ^= y >> 11; y ^= (y << 7) & 0x9D2C5680; y ^= (y << 15) & 0xEFC60000; y ^= y >> 18
        return y & 0xFFFFFFFF

    def unif_rand(self):
        v = self._int32() * 2.3283064365386963e-10
        if v <= 0.0:
            return 0.5 * 2.328306437080797e-10
        if 1.0 - v <= 0.0:
            return 1.0 - 0.5 * 2.328306437080797e-10
        return v

    def unif_index(self, dn):
        """R_unif_index, sample.kind = "Rejection": rejection sampling from the next power of two (16-bit chunks)."""
        if dn <= 0:
            return 0
        bits = math.ceil(math.log2(dn))
        while True:
            v = 0; n = 0
            while n <= bits:
                v = 65536 * v + int(math.floor(self.unif_rand() * 65536)); n += 16
            dv = v & ((1 << bits) - 1)
            if dv < dn:
                return dv


def compute(dd):
    out, rosters = {}, {}

    def put(case, key, v):
        out[case, key] = v

    S1 = rd(dd, 'datasets/SX001_Independent_Groups.csv')

    # ATA-101 Welch one-way ANOVA (Welch 1951 formula) + pairwise Welch t, Holm
    c = 'ATA-101'; d = complete(S1, ['Score', 'Group']); rosters[c] = list(d.row); lv = sorted(d.Group.unique()); k = len(lv)
    xs = [d.Score[d.Group == g].to_numpy(float) for g in lv]; n = np.array([len(x) for x in xs]); m = np.array([x.mean() for x in xs])
    w = n / np.array([x.var(ddof=1) for x in xs]); mw = (w * m).sum() / w.sum(); tmp = (((1 - w / w.sum()) ** 2) / (n - 1)).sum()
    Fw = ((w * (m - mw) ** 2).sum() / (k - 1)) / (1 + 2 * (k - 2) / (k * k - 1) * tmp); d2 = (k * k - 1) / (3 * tmp)
    put(c, 'welch.F', Fw); put(c, 'welch.df1', k - 1); put(c, 'welch.df2', d2); put(c, 'welch.p', stats.f.sf(Fw, k - 1, d2))
    put(c, 'effect.eta2.estimate', Fw * (k - 1) / (Fw * (k - 1) + d2))
    for g, x in zip(lv, xs):
        put(c, f'desc.{g}.n', len(x)); put(c, f'desc.{g}.mean', x.mean()); put(c, f'desc.{g}.sd', x.std(ddof=1))
    prs = [(0, 1), (0, 2), (1, 2)]; ps = []
    for i, j in prs:
        r = welch(xs[i], xs[j]); ps.append(r['p'])
        for kk in ('difference', 't', 'df', 'p', 'log10_p', 'ci_low', 'ci_high'):
            put(c, f'pair.{lv[i]}|{lv[j]}.{kk}', r[kk])
    for (i, j), pa in zip(prs, holm(ps)):
        put(c, f'pair.{lv[i]}|{lv[j]}.p_adjusted', pa)

    # ATA-102 Type II factorial (statsmodels anova_lm typ=2), residual Shapiro-Wilk
    c = 'ATA-102'; F22 = rd(dd, 'PF004_007/datasets/SX022_Factorial.csv'); d = complete(F22[F22.scenario == 'unbalanced'], ['y', 'A', 'B'])
    rosters[c] = list(d.row); fit = smf.ols('y ~ C(A) * C(B)', data=d).fit(); tab = sm.stats.anova_lm(fit, typ=2)
    sse = fit.ssr; dfe = fit.df_resid; mse = sse / dfe
    for term, lab in (('C(A)', 'A'), ('C(B)', 'B'), ('C(A):C(B)', 'A:B')):
        s = tab.loc[term, 'sum_sq']; df1 = tab.loc[term, 'df']; Fv = (s / df1) / mse
        for kk, v in dict(df1=df1, df2=dfe, MSE=mse, F=Fv, p=stats.f.sf(Fv, df1, dfe), partial_eta2=s / (s + sse), generalized_eta2=s / (s + sse)).items():
            put(c, f'anova.{lab}.{kk}', v)
    W, p = stats.shapiro(fit.resid.to_numpy()); put(c, 'assess.normality.statistic', W); put(c, 'assess.normality.p', p); put(c, 'assess.normality.n', len(d))

    # ATA-103 hierarchical regression (statsmodels OLS, nested F by residual sums of squares)
    c = 'ATA-103'; d = complete(S1, ['Score', 'Age', 'Stress']); rosters[c] = list(d.row)
    fits = [smf.ols(f, data=d).fit() for f in ('Score ~ 1', 'Score ~ Age', 'Score ~ Age + Stress')]; prev = 0.0
    for s in (1, 2):
        a, b = fits[s - 1], fits[s]; df1 = a.df_resid - b.df_resid; Fv = ((a.ssr - b.ssr) / df1) / (b.ssr / b.df_resid); dR = b.rsquared - prev
        for kk, v in dict(R2=b.rsquared, adj_R2=b.rsquared_adj, delta_R2=dR, F_change=Fv, df1=df1, df2=b.df_resid, p_change=stats.f.sf(Fv, df1, b.df_resid),
                          log10_p_change=stats.f.logsf(Fv, df1, b.df_resid) / LN10, f2=dR / (1 - b.rsquared), partial_R2=dR / (1 - prev)).items():
            put(c, f'step.{s}.{kk}', v)
        prev = b.rsquared
    f2 = fits[2]; ci = f2.conf_int()
    for tn, nm in (('Intercept', '(Intercept)'), ('Age', 'Age'), ('Stress', 'Stress')):
        for kk, v in dict(estimate=f2.params[tn], se=f2.bse[tn], t=f2.tvalues[tn], p=f2.pvalues[tn], ci_low=ci.loc[tn, 0], ci_high=ci.loc[tn, 1]).items():
            put(c, f'coef.{nm}.{kk}', v)

    # ATA-104 exact binomial (SciPy binomtest, Clopper-Pearson)
    c = 'ATA-104'; d = complete(S1, ['Event']); rosters[c] = list(d.row); x = int((d.Event == 1).sum()); n = len(d)
    bt = stats.binomtest(x, n, 0.5); cp = bt.proportion_ci(0.95, method='exact')
    for kk, v in dict(n=n, events=x, proportion=x / n, p0=0.5, p=bt.pvalue, log10_p=math.log10(bt.pvalue), ci_low=cp.low, ci_high=cp.high).items():
        put(c, 'binom.' + kk, v)

    # ATA-105 Mann-Whitney exact (SciPy), probability of superiority and rank-biserial
    c = 'ATA-105'; S6 = rd(dd, 'SX006_PF002/datasets/SX006_Independent.csv'); d = complete(S6, ['Untied', 'Group']); rosters[c] = list(d.row)
    xa, xb = d.Untied[d.Group == 'A'].to_numpy(float), d.Untied[d.Group == 'B'].to_numpy(float); mw = stats.mannwhitneyu(xa, xb, method='exact', alternative='two-sided')
    U = mw.statistic; n1, n2 = len(xa), len(xb)
    for kk, v in dict(n1=n1, n2=n2, U=U, p=mw.pvalue, log10_p=math.log10(mw.pvalue)).items():
        put(c, 'mw.' + kk, v)
    put(c, 'effect.ps.estimate', U / (n1 * n2)); put(c, 'effect.rb.estimate', 2 * U / (n1 * n2) - 1)

    # ATA-106 Kruskal-Wallis (tie-corrected), epsilon^2 = (H - k + 1) / (n - k)
    c = 'ATA-106'; d = complete(S1, ['Score', 'Group']); rosters[c] = list(d.row); lv = sorted(d.Group.unique())
    H, p = stats.kruskal(*[d.Score[d.Group == g].to_numpy(float) for g in lv]); k = len(lv); n = len(d); rk = stats.rankdata(d.Score.to_numpy(float))
    for kk, v in dict(H=H, df=k - 1, p=p, log10_p=stats.chi2.logsf(H, k - 1) / LN10, n=n, epsilon_squared=(H - k + 1) / (n - k)).items():
        put(c, 'kw.' + kk, v)
    for g in lv:
        s = (d.Group == g).to_numpy()
        put(c, f'grp.{g}.n', int(s.sum())); put(c, f'grp.{g}.mean_rank', rk[s].mean()); put(c, f'grp.{g}.median', float(np.median(d.Score[s])))

    # ATA-107 TOST Welch, margins (-2, 2), alpha 0.05
    c = 'ATA-107'; E = rd(dd, 'PF004_007/datasets/SX021_Equivalence.csv'); d = complete(E[E.group.isin(['treatment', 'control'])], ['y', 'group'])
    rosters[c] = list(d.row); x, y = d.y[d.group == 'treatment'].to_numpy(float), d.y[d.group == 'control'].to_numpy(float)
    r = welch(x, y); est, se, df = r['difference'], r['se'], r['df']; tl, tu = (est + 2) / se, (est - 2) / se
    pl, pu = stats.t.sf(tl, df), stats.t.cdf(tu, df); cr = stats.t.ppf(0.95, df)
    for kk, v in dict(estimate=est, se=se, df=df, t_lower=tl, t_upper=tu, p_lower=pl, p_upper=pu, p_tost=max(pl, pu), log10_p_lower=stats.t.logsf(tl, df) / LN10,
                      log10_p_upper=stats.t.logcdf(tu, df) / LN10, ci_low=est - cr * se, ci_high=est + cr * se, equivalent=bool(max(pl, pu) < 0.05)).items():
        put(c, 'tost.' + kk, v)
    for g, z in (('treatment', x), ('control', y)):
        put(c, f'desc.{g}.n', len(z)); put(c, f'desc.{g}.mean', z.mean()); put(c, f'desc.{g}.sd', z.std(ddof=1))

    # ATA-108 OLS + HC3 (statsmodels), leverage, fitted-line band on the 60-point grid
    c = 'ATA-108'; d = complete(S1, ['Score', 'Stress']); rosters[c] = list(d.row); X = sm.add_constant(d.Stress.to_numpy(float)); y = d.Score.to_numpy(float)
    ols = sm.OLS(y, X).fit(); hc = sm.OLS(y, X).fit(cov_type='HC3', use_t=True); V = hc.cov_params(); dfr = ols.df_resid; q = stats.t.ppf(0.975, dfr)
    tn = ['(Intercept)', 'Stress']
    for j in range(2):
        se = math.sqrt(V[j, j]); tv = ols.params[j] / se
        for kk, v in dict(estimate=ols.params[j], robust_se=se, t=tv, df=dfr, p=2 * stats.t.sf(abs(tv), dfr), log10_p=log10_p_t(tv, dfr),
                          ci_low=ols.params[j] - q * se, ci_high=ols.params[j] + q * se, classical_se=ols.bse[j]).items():
            put(c, f'coef.{tn[j]}.{kk}', v)
        for l in range(2):
            put(c, f'vcov.{tn[j]}.{tn[l]}', V[j, l])
    h = ols.get_influence().hat_matrix_diag
    for kk, v in dict(n=len(y), rank=2, df_residual=dfr, R2=ols.rsquared, adj_R2=ols.rsquared_adj, sigma=math.sqrt(ols.mse_resid), rss=ols.ssr, max_leverage=h.max()).items():
        put(c, 'fit.' + kk, v)
    gx = np.linspace(d.Stress.min(), d.Stress.max(), 60); put(c, 'band.quantile', q)
    for i in (1, 30, 60):
        xr = np.array([1.0, gx[i - 1]]); f = xr @ ols.params; s = math.sqrt(xr @ V @ xr)
        put(c, f'band.{i}.x', gx[i - 1]); put(c, f'band.{i}.fit', f); put(c, f'band.{i}.lo', f - q * s); put(c, f'band.{i}.hi', f + q * s)

    # ATA-109 bootstrap of the paired mean difference (independent R-RNG reimplementation; NumPy interval code)
    c = 'ATA-109'; P = rd(dd, 'datasets/SX002_Paired_Repeated.csv'); d = complete(P, ['Post', 'Pre']); rosters[c] = list(d.row)
    v = (d.Post - d.Pre).to_numpy(float); n = len(v); B = 2000; est = v.mean(); rng = RMersenneTwister(20261202)
    star = np.array([v[[rng.unif_index(n) for _ in range(n)]].mean() for _ in range(B)])
    a = 0.05; ql, qh = np.quantile(star, [a / 2, 1 - a / 2], method='linear')
    put(c, 'boot.estimate', est); put(c, 'sample.n', n); put(c, 'sample.mean', est); put(c, 'sample.sd', v.std(ddof=1))
    put(c, 'ci.percentile.ci_low', ql); put(c, 'ci.percentile.ci_high', qh); put(c, 'ci.basic.ci_low', 2 * est - qh); put(c, 'ci.basic.ci_high', 2 * est - ql)
    z0 = stats.norm.ppf((star < est).mean()); jk = (v.sum() - v) / (n - 1); dj = jk.mean() - jk; acc = (dj ** 3).sum() / (6 * (dj ** 2).sum() ** 1.5)
    za = stats.norm.ppf([a / 2, 1 - a / 2]); lev = stats.norm.cdf(z0 + (z0 + za) / (1 - acc * (z0 + za))); qb = np.quantile(star, lev, method='linear')
    put(c, 'ci.BCa.ci_low', qb[0]); put(c, 'ci.BCa.ci_high', qb[1]); put(c, 'bca.z0', z0); put(c, 'bca.acceleration', acc)
    put(c, 'bca.adjusted_level_low', lev[0]); put(c, 'bca.adjusted_level_high', lev[1])
    for kk, v_ in dict(draws_requested=B, draws_successful=B, draws_failed=0, seed=20261202, bootstrap_mean=star.mean(), bootstrap_se=star.std(ddof=1), bias=star.mean() - est).items():
        put(c, 'settings.' + kk, v_)
    draws = list(star)

    # ATA-110 / ATA-111 GLMs (statsmodels IRLS to the score root)
    S3 = rd(dd, 'PF009/datasets/SX003_Count_Regression.csv')

    def design(d, full=True):
        cols = [np.ones(len(d)), d.Intervention.to_numpy(float), d.Workload.to_numpy(float)]
        if full:
            cols.append(cols[1] * cols[2])
        return np.column_stack(cols)
    names = ['(Intercept)', 'Intervention', 'Workload', 'Intervention:Workload']

    def glm_keys(c, res, y, dist, V):
        dfr = res.df_resid
        q = stats.norm.ppf(0.975) if dist == 'z' else stats.t.ppf(0.975, dfr)
        for j, tn_ in enumerate(names):
            b = res.params[j]; se = math.sqrt(V[j, j]); st = b / se
            p = 2 * stats.norm.sf(abs(st)) if dist == 'z' else 2 * stats.t.sf(abs(st), dfr)
            lp = log10_p_z(st) if dist == 'z' else log10_p_t(st, dfr)
            for kk, v_ in {'B': b, 'se': se, dist: st, 'p': p, 'log10_p': lp, 'ci_low': b - q * se, 'ci_high': b + q * se, 'ratio': math.exp(b),
                           'ratio_ci_low': math.exp(b - q * se), 'ratio_ci_high': math.exp(b + q * se)}.items():
                put(c, f'coef.{tn_}.{kk}', v_)
            for l, t2 in enumerate(names):
                put(c, f'vcov.{tn_}.{t2}', V[j, l])
        X2 = res.pearson_chi2
        for kk, v_ in dict(n=int(res.nobs), rank=len(names), df_residual=dfr, deviance=res.deviance, pearson_chisq=X2, pearson_over_df=X2 / dfr,
                           sum_fitted=res.fittedvalues.sum(), converged=bool(res.mle_retvals['converged'])).items():
            put(c, 'fit.' + kk, v_)
        return X2

    c = 'ATA-110'; d = complete(S3, ['Count_Poisson', 'Intervention', 'Workload', 'ExposureDays']); rosters[c] = list(d.row)
    y = d.Count_Poisson.to_numpy(float); off = np.log(d.ExposureDays.to_numpy(float))
    fam = sm.families.Poisson(); kw = dict(method='newton', tol=1e-14, maxiter=200)
    fp = sm.GLM(y, design(d), family=fam, offset=off).fit(**kw); fr = sm.GLM(y, design(d, False), family=fam, offset=off).fit(**kw)
    f0 = sm.GLM(y, np.ones((len(d), 1)), family=fam, offset=off).fit(**kw)
    Xd = design(d); W = fp.fittedvalues.to_numpy() if hasattr(fp.fittedvalues, 'to_numpy') else fp.fittedvalues
    X2 = glm_keys(c, fp, y, 'z', np.linalg.inv(Xd.T @ (Xd * W[:, None])))   # expected information (canonical link: = observed)
    put(c, 'fit.null_deviance', f0.deviance); put(c, 'fit.inference_dispersion', 1.0)
    ll = fp.llf; kpar = 4; put(c, 'fit.log_likelihood', ll); put(c, 'fit.likelihood_df', kpar)
    put(c, 'fit.AIC', -2 * ll + 2 * kpar); put(c, 'fit.BIC', -2 * ll + kpar * math.log(len(y)))
    lr = 2 * (ll - fr.llf); k_ = 'term.Intervention:Workload.'
    put(c, k_ + 'df', 1); put(c, k_ + 'LR_chi2', lr); put(c, k_ + 'p', stats.chi2.sf(lr, 1)); put(c, k_ + 'log10_p', stats.chi2.logsf(lr, 1) / LN10)
    put(c, k_ + 'reduced_log_likelihood', fr.llf); dfr = fp.df_resid
    put(c, 'assess.overdispersion.statistic', X2); put(c, 'assess.overdispersion.df', dfr); put(c, 'assess.overdispersion.p', stats.chi2.sf(X2, dfr))
    put(c, 'assess.overdispersion.value', X2 / dfr)
    mu = fp.fittedvalues; p0 = np.exp(-mu); O = (y == 0).sum(); Ez = p0.sum(); z = (O - Ez) / math.sqrt((p0 * (1 - p0)).sum())
    put(c, 'assess.zeros.statistic', z); put(c, 'assess.zeros.p', 2 * stats.norm.sf(abs(z))); put(c, 'assess.zeros.value', O / Ez)

    c = 'ATA-111'; d = complete(S3, ['Positive_Gamma', 'Intervention', 'Workload']); rosters[c] = list(d.row); y = d.Positive_Gamma.to_numpy(float)
    fam = sm.families.Gamma(link=sm.families.links.Log())
    fg = sm.GLM(y, design(d), family=fam).fit(scale='X2', **kw); fr = sm.GLM(y, design(d, False), family=fam).fit(scale='X2', **kw)
    f0 = sm.GLM(y, np.ones((len(d), 1)), family=fam).fit(scale='X2', **kw)
    Xd = design(d); phi = fg.pearson_chi2 / fg.df_resid
    X2 = glm_keys(c, fg, y, 't', phi * np.linalg.inv(Xd.T @ Xd))   # expected information: Gamma / log has working weight 1
    put(c, 'fit.null_deviance', f0.deviance); put(c, 'fit.inference_dispersion', phi)
    Fd = (fr.deviance - fg.deviance) / phi; k_ = 'term.Intervention:Workload.'; df2 = fg.df_resid
    put(c, k_ + 'df1', 1); put(c, k_ + 'df2', df2); put(c, k_ + 'F', Fd); put(c, k_ + 'p', stats.f.sf(Fd, 1, df2)); put(c, k_ + 'log10_p', stats.f.logsf(Fd, 1, df2) / LN10)
    put(c, k_ + 'reduced_deviance', fr.deviance)

    # ATA-112 Student t, pooled d / g with exact noncentral-t intervals (SciPy nct), Levene (median)
    c = 'ATA-112'; d = complete(S1[S1.Group.isin(['Control', 'Education'])], ['Score', 'Group']); rosters[c] = list(d.row)
    x, y = d.Score[d.Group == 'Control'].to_numpy(float), d.Score[d.Group == 'Education'].to_numpy(float); n1, n2 = len(x), len(y)
    tt = stats.ttest_ind(x, y, equal_var=True); df = n1 + n2 - 2; sp = math.sqrt(((n1 - 1) * x.var(ddof=1) + (n2 - 1) * y.var(ddof=1)) / df)
    se = sp * math.sqrt(1 / n1 + 1 / n2); diff = x.mean() - y.mean(); q = stats.t.ppf(0.975, df)
    for kk, v_ in dict(difference=diff, t=tt.statistic, df=df, p=tt.pvalue, ci_low=diff - q * se, ci_high=diff + q * se).items():
        put(c, 't.' + kk, v_)
    for g, z_ in (('Control', x), ('Education', y)):
        W, p = stats.shapiro(z_)
        for kk, v_ in dict(n=len(z_), mean=z_.mean(), sd=z_.std(ddof=1), shapiro_W=W, shapiro_p=p).items():
            put(c, f'desc.{g}.{kk}', v_)
    hs = math.sqrt(1 / n1 + 1 / n2); dd_ = diff / sp; J = math.exp(math.lgamma(df / 2) - 0.5 * math.log(df / 2) - math.lgamma((df - 1) / 2))
    lo, hi = nct_ci(tt.statistic, df)
    for kk, v_ in dict(estimate=dd_, ci_low=lo * hs, ci_high=hi * hs).items():
        put(c, 'effect.d.' + kk, v_); put(c, 'effect.g.' + kk, v_ * J)
    lv_ = stats.levene(x, y, center='median'); put(c, 'levene.F', lv_.statistic); put(c, 'levene.df1', 1); put(c, 'levene.df2', df); put(c, 'levene.p', lv_.pvalue)

    # ATA-113 one-way ANOVA effects from sums of squares; Holm EMM contrasts, Bonferroni-simultaneous CIs
    c = 'ATA-113'; d = complete(S1, ['Score', 'Group']); rosters[c] = list(d.row); lv = sorted(d.Group.unique()); y = d.Score.to_numpy(float)
    xs = [d.Score[d.Group == g].to_numpy(float) for g in lv]; sst = ((y - y.mean()) ** 2).sum(); sse = sum(((x - x.mean()) ** 2).sum() for x in xs)
    ssb = sst - sse; df1 = len(lv) - 1; df2 = len(y) - len(lv); mse = sse / df2; Fv = (ssb / df1) / mse
    for kk, v_ in dict(df1=df1, df2=df2, MSE=mse, F=Fv, p=stats.f.sf(Fv, df1, df2), SS_effect=ssb, SS_total=sst, eta2=ssb / sst, partial_eta2=ssb / (ssb + sse),
                       generalized_eta2=ssb / (ssb + sse), omega2=(ssb - df1 * mse) / (sst + mse)).items():
        put(c, 'anova.Group.' + kk, v_)
    prs = [(0, 1), (0, 2), (1, 2)]; ests = [xs[i].mean() - xs[j].mean() for i, j in prs]; ses = [math.sqrt(mse * (1 / len(xs[i]) + 1 / len(xs[j]))) for i, j in prs]
    ps = [2 * stats.t.sf(abs(e / s), df2) for e, s in zip(ests, ses)]; qb = stats.t.ppf(1 - 0.05 / 6, df2)
    for (i, j), e, s, pa in zip(prs, ests, ses, holm(ps)):
        k_ = f'pair.{lv[i]} - {lv[j]}.'
        for kk, v_ in {'estimate': e, 'SE': s, 'df': df2, 't.ratio': e / s, 'p.value': pa, 'lower.CL': e - qb * s, 'upper.CL': e + qb * s}.items():
            put(c, k_ + kk, v_)

    # ATA-114 power of the two-sided two-sample t test (exact noncentral t, both tails)
    c = 'ATA-114'; PC = rd(dd, 'PF004_007/datasets/PF007_Power_Cases.csv'); r = PC[PC.case == 'two_t'].iloc[0]

    def pw(n, delta=float(r.effect)):
        df = 2 * n - 2; nc = delta * math.sqrt(n / 2); tc = stats.t.ppf(1 - float(r.alpha) / 2, df)
        return stats.nct.sf(tc, df, nc) + stats.nct.cdf(-tc, df, nc)
    put(c, 'design.power_at_n', pw(int(r.n))); nn = 2
    while pw(nn) < float(r.target):
        nn += 1
    put(c, 'design.min_n', nn); put(c, 'design.power_at_min', pw(nn)); put(c, 'design.power_previous', pw(nn - 1)); put(c, 'design.min_n2', nn)
    put(c, 'design.total_analyzable', 2 * nn); put(c, 'design.recruited', 2 * math.ceil(nn / (1 - float(r.attrition))))
    md = optimize.brentq(lambda e: pw(int(r.n), e) - float(r.target), 1e-6, 10, xtol=1e-15, rtol=1e-15)
    put(c, 'design.mde', md); put(c, 'design.power_at_mde', pw(int(r.n), md))
    return out, rosters, draws
