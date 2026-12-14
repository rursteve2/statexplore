"""Rubin pooling of multiply-imputed analyses (v1.5.0 M08 / M10; contract 03 section 3) -- pure Python, no R.

Scalar pooling (Rubin 1987) with Barnard & Rubin (1999) degrees of freedom, vector pooling with the full pooled
covariance, linear contrasts from the same per-imputation estimates and covariances, the multivariate Wald test D1
(Li, Raghunathan & Rubin 1991; Reiter 2007 small-sample df) and the chi-square pooling test D2 (Li, Meng, Raghunathan
& Rubin 1991). Pinned against V15-PF06 (native mice 3.20.0 / mitml 0.4-5 and an exact-rational oracle).

Definitions (m >= 2 completed-data analyses; Q_i estimate, U_i its complete-data variance):
  qbar = mean Q_i; ubar = mean U_i; b = sum (Q_i - qbar)^2 / (m - 1); t = ubar + (1 + 1/m) b; SE = sqrt(t)
  riv = (1 + 1/m) b / ubar (relative increase in variance); lambda = (1 + 1/m) b / t (proportion of the total
  variance due to missingness); FMI = (riv + 2 / (df + 3)) / (riv + 1) (fraction of missing information, the
  Barnard-Rubin / mice convention). lambda and FMI are different quantities and are reported separately.
  df: the complete-data df nu_com is a property of the ANALYSIS (the route records it: e.g. n - p for OLS t
  inference; infinite for z / Wald inference on asymptotic likelihood theory). Finite nu_com: Barnard-Rubin
  df = (1/nu_old + 1/nu_obs)^-1, nu_old = (m - 1) / lambda^2, nu_obs = (nu_com + 1)/(nu_com + 3) nu_com (1 - lambda),
  evaluated in mice 3.20.0's algebraic form (finite at b = 0, where it equals nu_obs) with 1 - lambda formed as
  ubar / t (no cancellation as lambda -> 1; mice forms it by subtraction, disclosed in PF06 S10). Infinite nu_com:
  df = nu_old (Rubin 1987), infinite when b = 0 (the normal reference distribution, reported as such).
  No small-lambda guard: mice 3.20.0 has none (earlier mice versions floored lambda at 1e-4); PF06 S08 / S09 pin it.
Inference: t (or normal) reference on the PARAMETER scale; p and its natural-log tail computed without 1 - p
cancellation (log tail stays exact when p underflows double precision); intervals are two-sided at `level` and are
transformed by the caller for ratio scales (exp of the bounds, never the mean of exponentiated estimates).

Degenerate / invalid inputs never produce fake finite values: every result carries `status` in
{ok, refused, invalid, nonestimable} and a stable `reason` id; numeric fields of a non-ok result are None.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np
from scipy import special, stats

POOLING_VERSION = "sx-mi-pooling/1.0"
REFERENCE = ("Rubin (1987); Barnard & Rubin (1999) df in mice 3.20.0 form; Li, Raghunathan & Rubin (1991) D1 with "
             "Reiter (2007) df (mitml 0.4-5); Li, Meng, Raghunathan & Rubin (1991) D2 (mice 3.20.0 D2.chisq)")
ALTERNATIVES = ("two.sided", "greater", "less")
EPS = float(np.finfo(float).eps)

# stable reason ids (also used in capability refusals and typed records)
REASONS = {
    "m_lt_2": "Pooling needs at least two completed-data analyses (m >= 2); m = 1 is not multiple imputation.",
    "shape": "The estimates and variances do not have matching shapes.",
    "nonfinite": "An estimate or variance is not finite (NaN or infinite).",
    "negative_variance": "A complete-data variance is negative.",
    "dfcom": "The complete-data degrees of freedom must be a positive number or infinite.",
    "null": "The null value must be finite.",
    "alternative": "Unknown alternative hypothesis.",
    "level": "The confidence level must be strictly between 0 and 1.",
    "zero_within_variance": "The average complete-data variance is 0 while the estimates differ between imputations: "
                            "the complete-data analysis is degenerate, so no pooled variance, df or test is reported.",
    "zero_total_variance": "Total variance is 0 (identical estimates and zero complete-data variance): not estimable.",
    "incompatible_terms": "The imputations do not estimate the same set of parameters.",
    "asymmetric_covariance": "A complete-data covariance matrix is not symmetric.",
    "not_psd": "A complete-data covariance matrix is not positive semi-definite.",
    "singular_ubar": "The average complete-data covariance of the tested parameters is singular: no Wald test.",
    "reiter_t_lt_4": "The small-sample D1 degrees of freedom (Reiter 2007) are undefined for k(m - 1) < 4; "
                     "increase m.",
    "negative_stat": "A chi-square statistic is negative.",
    "k": "The test degrees of freedom must be a positive integer.",
    "nonestimable_component": "At least one pooled parameter is not estimable; the joint result is withheld.",
    "not_representable": "A pooled quantity (mean, variance or statistic) exceeds the double-precision range: no "
                         "pooled variance, df or test is reported.",
    "reiter_domain": "The small-sample D1 degrees of freedom (Reiter 2007) are not defined for this complete-data df "
                     "and between-imputation variability: the approximation is derived only when the adjusted "
                     "complete-data df exceeds 4 (1 + a), with a = r k(m - 1) / (k(m - 1) - 2). Here the complete-data "
                     "df is too small or the between-imputation variability too large, so no reference distribution "
                     "(F df, p value) is reported for this joint test.",
}


class PoolingError(ValueError):
    pass


def _inf(x: float) -> Any:
    """JSON-safe number: infinities are spelled out ("Inf" / "-Inf"); NaN never reaches a record."""
    if x is None:
        return None
    if math.isinf(x):
        return "Inf" if x > 0 else "-Inf"
    return float(x)


# ----------------------------------------------------------------------------------------------- tail functions

_TINY = 1e-280          # t: below this a double tail probability is replaced by the log-scale evaluation
# F: scipy fdtrc is not reliable far into the tail: on a 12,369-point grid (df1 0.3-316, df2 2-1e20, p 1e-300 to
# 1e-150) it returns 0 or a log p off by up to 4e-4 relative at p <= 1e-250, and is accurate to ~1e-11 above
# (SX151-POOL-R2-1; reviewer case df1 79, df2 93947: p 2x too large at 1e-259). The exact log-scale integral is used
# from 1e-230 down (20 decades of margin; checked against an independent 60-digit incomplete-beta oracle).
_TINY_F = 1e-230


def _lgamma_ratio(x: float, b: float) -> float:
    """lgamma(x + b) - lgamma(x) without cancellation: for x >= 20 by the Stirling series difference
    b log x + (x + b - 1/2) log1p(b / x) - b + c(x + b) - c(x), c(y) = 1/(12y) - 1/(360y^3) + 1/(1260y^5) - 1/(1680y^7)
    (truncation error < 1e-17 at y >= 20); below 20 directly (both terms are small)."""
    if x < 20.0:
        return float(special.gammaln(x + b) - special.gammaln(x))

    def c(y: float) -> float:
        y2 = y * y
        return 1.0 / (12.0 * y) - 1.0 / (360.0 * y * y2) + 1.0 / (1260.0 * y * y2 * y2) - 1.0 / (1680.0 * y * y2 * y2 * y2)   # products: inf, never OverflowError

    return b * math.log(x) + (x + b - 0.5) * math.log1p(b / x) - b + (c(x + b) - c(x))


def _log_beta(p: float, q: float) -> float:
    """log B(p, q) = lgamma(min) - [lgamma(max + min) - lgamma(max)]: the ratio is taken on the LARGER argument, so
    that a huge argument never cancels against lgamma of a nearly equal huge sum (SX151-POOL-R2-4)."""
    lo, hi = (p, q) if p <= q else (q, p)
    return float(special.gammaln(lo)) - _lgamma_ratio(hi, lo)


def _log1p_exp(lv: float) -> float:
    """log(1 + e^lv) without overflow (lv may exceed the double exponent range of e^lv)."""
    if lv > 0.0:
        return lv + math.log1p(math.exp(-lv))
    return math.log1p(math.exp(lv))


_U_END = 700.0      # quadrature range in u (t = scale (e^u - 1)); beyond it the closed-form power-law remainder
_T_LOG = 1e150      # ratios are evaluated from log t above this t (t (2 + t), r t would overflow further out)
_LOG_REL_ERR = math.log(1e-14)       # the closed-form remainder is used only where its relative error is below this


def _log_tail_integral(lr_u, log_scale: float, log_rest) -> float:
    """log of int_0^inf exp(log_ratio(t)) dt (log_ratio(0) = 0, decreasing from 0) as the quadrature of
    int_0^T after the substitution t = scale (e^u - 1), u in [0, _U_END] (which turns both the exponential start and
    the polynomial tail of the density ratio into an integrand of width O(1) in u; SX151-POOL-F1: the decay length
    `scale` is passed by the caller), PLUS the exact closed-form power-law remainder int_T^inf (SX151-POOL-R2-2: for a
    df near 0 the ratio decays like t^-(1 + df) and int_T^inf is the dominant part; truncating at T understated the
    tail). `lr_u(u)` is the log ratio at t(u); `log_rest(u_end, log_head)` the log remainder, -inf where negligible, NaN
    where it is neither negligible nor accurately known (the caller then refuses). Relative accuracy ~1e-13."""
    from scipy import integrate

    def g(u: float) -> float:
        return math.exp(lr_u(u) + u)

    total = 0.0
    lo = 0.0
    for hi in (0.5, 2.0, 8.0, 32.0, 128.0, 512.0, _U_END):
        v, _ = integrate.quad(g, lo, hi, epsabs=0.0, epsrel=1e-13, limit=200)
        total += v
        lo = hi
    head = log_scale + math.log(total)
    rest = log_rest(_U_END, head)
    if math.isnan(rest):
        return math.nan
    if rest == -math.inf:
        return head
    return max(head, rest) + math.log1p(math.exp(-abs(head - rest)))


def _log_t_of_u(log_scale: float, u: float) -> float:
    return log_scale + math.log(math.expm1(u))


def _negligible(lr_end: float, log_t_end: float, log_head: float) -> bool:
    """The integrand at the end of the quadrature range, times its abscissa, is e^-40 below the integral so far."""
    return lr_end + log_t_end < log_head - 40.0


def _log_sf_t_deep(z: float, df: float) -> float:
    """log P(T_df > z) for a tail that underflows double precision (or where the double tail function underflows
    falsely: z^2 beyond the double range): log density at z plus the log of the integral of the density ratio
    f(z + s) / f(z) = (1 + s (2z + s) / (df + z^2))^(-(df + 1)/2). With s = z t the ratio is
    (1 + t (2 + t) / c)^(-(df + 1)/2) = (((1 + t)^2 + c - 1) / c)^(-(df + 1)/2), c = 1 + df / z^2, decay length
    c / (df + 1) in t; every quantity stays in the double range for any finite z > 0 (z^2 is never formed)."""
    h = (df + 1.0) / 2.0
    ldf = math.log(df)
    ldfpi = math.log(df * math.pi) if df < 1e307 else ldf + math.log(math.pi)    # df pi overflows beyond 5.7e307
    lf = (_lgamma_ratio(df / 2.0, 0.5) - 0.5 * ldfpi - h * _log1p_exp(2.0 * math.log(z) - math.log(df)))
    delta = df / z / z                                   # c - 1
    c = 1.0 + delta
    lc = math.log1p(delta)
    scale = c / (2.0 * h)
    log_scale = lc - math.log(2.0 * h)

    def lr_u(u: float) -> float:
        t = scale * math.expm1(u)
        if t < _T_LOG:
            return -h * math.log1p(t * (2.0 + t) / c)
        lt = _log_t_of_u(log_scale, u)                   # 1 + t (2 + t) / c = t^2 (1 + 2/t + c/t^2) / c
        return -h * (2.0 * lt + math.log1p(2.0 / t + c / t / t) - lc)

    def log_rest(u_end: float, log_head: float) -> float:
        # int_T^inf (((1 + t)^2 + delta) / c)^-h dt = c^h (1 + T)^(1 - 2h) / (2h - 1) (1 + O(h delta / (1 + T)^2))
        l1t = _log1p_exp(_log_t_of_u(log_scale, u_end))
        if math.log(h) + math.log(delta if delta > 0.0 else _DBL_MIN) - 2.0 * l1t < _LOG_REL_ERR or delta == 0.0:
            return h * lc + (1.0 - 2.0 * h) * l1t - ldf  # 2h - 1 = df
        return -math.inf if _negligible(lr_u(u_end), _log_t_of_u(log_scale, u_end), log_head) else math.nan

    return lf + math.log(z) + _log_tail_integral(lr_u, log_scale, log_rest)


def _log_sf_f_deep(x: float, d1: float, d2: float) -> float:
    """log P(F(d1, d2) > x) for an upper tail beyond the mode that underflows double precision (density at x times the
    integral of the density ratio (1 + s/x)^(d1/2 - 1) (1 + d1 s / (d1 x + d2))^(-(d1 + d2)/2)). With s = x t the ratio
    is (1 + t)^(d1/2 - 1) (1 + r t)^(-(d1 + d2)/2), r = d1 x / (d1 x + d2) = 1 / (1 + q), q = d2 / (d1 x); decay length
    1 / ((d1 + d2) r / 2 - d1/2 + 1). NaN when x is not beyond the mode (no upper tail: the caller does not use this
    path there) or when the log density is not representable to 1e-9 relative (cancellation of terms of size
    ~d1 log x for a huge numerator df; SX151-POOL-R2-4)."""
    lb = _log_beta(d1 / 2.0, d2 / 2.0)
    a = 0.5 * d1 - 1.0
    gg = 0.5 * (d1 + d2)
    lx = math.log(x)
    lq = math.log(d2) - math.log(d1) - lx
    l1q = _log1p_exp(lq)                                   # log(1 + q) = -log r
    q = math.exp(lq) if lq < 700.0 else math.inf
    r = 1.0 / (1.0 + q)
    slope = gg * r - a
    if not (slope > 0.0):
        return math.nan
    ratio = d1 / d2
    t1 = 0.5 * d1 * (math.log(ratio) if 0.0 < ratio < math.inf else math.log(d1) - math.log(d2))
    t3 = gg * _log1p_exp(-lq)                              # gg log(1 + d1 x / d2)
    lf = t1 + a * lx - t3 - lb
    if 8.0 * EPS * (abs(t1) + abs(a * lx) + abs(t3) + abs(lb)) > 1e-9 * max(1.0, abs(lf)):
        return math.nan
    scale = 1.0 / slope
    log_scale = -math.log(slope)
    lr0 = -math.log(r)

    def lr_u(u: float) -> float:
        t = scale * math.expm1(u)
        if t < _T_LOG:
            return a * math.log1p(t) - gg * math.log1p(r * t)
        lt = _log_t_of_u(log_scale, u)
        return a * _log1p_exp(lt) - gg * _log1p_exp(lt - lr0)

    def log_rest(u_end: float, log_head: float) -> float:
        # int_T^inf (1 + t)^a (1 + r t)^-gg dt = r^-gg (1 + T)^(a - gg + 1) / (gg - a - 1) (1 + O(gg q / (1 + T)));
        # gg - a - 1 = d2 / 2
        l1t = _log1p_exp(_log_t_of_u(log_scale, u_end))
        if q == 0.0 or math.log(gg) + lq - l1t < _LOG_REL_ERR:
            return gg * l1q + (a - gg + 1.0) * l1t - math.log(0.5 * d2)
        return -math.inf if _negligible(lr_u(u_end), _log_t_of_u(log_scale, u_end), log_head) else math.nan

    out = lf + lx + _log_tail_integral(lr_u, log_scale, log_rest)
    return out if out <= 0.0 else math.nan


def log_p_t(stat: float, df: float, alternative: str = "two.sided") -> float:
    """Natural log of the p value of a t (df finite) or standard normal (df infinite) statistic. In the body of the
    distribution: double tail functions (scipy stdtr / ndtr, checked against a 60-digit oracle, V15-PF06), p near 1 by
    the complement on the log1p scale; where the tail underflows: the exact log-scale density integral. NaN (never a
    number) for a df that is not positive (the caller refuses with a typed reason)."""
    if alternative == "two.sided":
        if not (df > 0.0) or math.isnan(stat):
            return math.nan
        z = abs(stat)
        if z == 0.0:
            return 0.0
        if math.isinf(z):                                    # limit of the tail: p = 0 exactly
            return -math.inf
        if math.isinf(df):
            if z < 1.0:
                return math.log1p(-math.erf(z / math.sqrt(2.0)))
            return math.log(2.0) + float(special.log_ndtr(-z))
        sf = float(special.stdtr(df, -z))                    # P(T > z) = P(T < -z)
        if sf > _TINY:
            return math.log(2.0 * sf)
        return math.log(2.0) + _log_sf_t_deep(z, df)
    if alternative not in ("greater", "less"):
        raise PoolingError(REASONS["alternative"])
    s = stat if alternative == "greater" else -stat                           # P(T > s)
    lp2 = log_p_t(abs(s), df, "two.sided")
    if math.isnan(lp2):
        return math.nan
    if s >= 0:
        return math.log(0.5) + lp2
    return math.log1p(-0.5 * math.exp(lp2))


def _f_is_chi2(fval: float, df1: float, df2: float) -> bool:
    """F(df1, df2) equals chi-square(df1) / df1 to within double precision at fval: the log-density difference is
    O(df1 max(1, df1) max(1, fval) / df2) relative (absolute in the body)."""
    return df1 * max(1.0, df1) * max(1.0, fval) <= 1e-17 * df2


def log_p_f(fval: float, df1: float, df2: float) -> float:
    """Natural log of P(F(df1, df2) > fval); df2 infinite -> chi-square(df1) / df1. NaN (never a number) where the tail
    is not representable to the documented accuracy (the caller refuses with a typed reason)."""
    if math.isnan(fval):
        return math.nan
    if fval <= 0.0:
        return 0.0
    if math.isinf(fval):                                     # limit of the tail: p = 0 exactly (SX151-POOL-R2-6)
        return -math.inf
    if math.isinf(df2):
        x = df1 * fval / 2.0
        if math.isinf(x):                                    # df1 fval beyond the double range: log p < -DBL_MAX
            return -math.inf
        lower = float(special.gammainc(df1 / 2.0, x))
        if lower < 0.5:
            return math.log1p(-lower)
        v = float(special.gammaincc(df1 / 2.0, x))
        if v > _TINY:
            return math.log(v)
        return _log_gammaincc_cf(df1 / 2.0, x)
    lower = float(special.fdtr(df1, df2, fval))
    if lower < 0.5:
        return math.log1p(-lower)
    v = float(special.fdtrc(df1, df2, fval))
    if v > _TINY_F:
        return math.log(v)
    try:
        out = _log_sf_f_deep(fval, df1, df2)
    except (ValueError, OverflowError, ZeroDivisionError):
        out = math.nan
    if not math.isnan(out):
        return out
    # the double tail functions report a tail below _TINY_F where fval is not beyond the mode (scipy fdtr / fdtrc
    # garbage at df2 ~ 1e300; SX151-POOL-R2-3), or the log density is not representable: the chi-square limit where it
    # is exact to double precision, otherwise not representable (never the double functions' value)
    if _f_is_chi2(fval, df1, df2):
        return log_p_f(fval, df1, math.inf)
    return math.nan


def _log_gammaincc_cf(a: float, x: float) -> float:
    """log Q(a, x) (regularized upper incomplete gamma) by the Lentz continued fraction, x > a + 1."""
    b = x + 1.0 - a
    c = 1.0 / _FPMIN
    d = 1.0 / b
    h = d
    for i in range(1, 1_000_000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = 1.0 / (d if abs(d) >= _FPMIN else _FPMIN)
        c = b + an / c
        c = c if abs(c) >= _FPMIN else _FPMIN
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    return -x + a * math.log(x) - float(special.gammaln(a)) + math.log(h)


_FPMIN = 1e-300


def t_quantile(prob: float, df: float) -> float:
    """Quantile of the t (or, df infinite, normal) distribution; +inf when the df is so small that the quantile
    exceeds the double range (reported as an unbounded interval, never as a finite number)."""
    if math.isinf(df):
        return float(stats.norm.ppf(prob))
    q = float(stats.t.ppf(prob, df))
    target = math.log(1.0 - prob) if prob > 0.5 else math.log(prob)
    # the quantile must reproduce its tail probability: as df -> 0 it exceeds the double range (scipy then returns a
    # meaningless finite number), which is an unbounded interval, never a finite bound
    if math.isnan(q) or math.isinf(q) or abs(log_p_t(abs(q), df, "greater") - target) > 1e-6 * abs(target):
        return math.inf if prob > 0.5 else -math.inf
    return q


# ----------------------------------------------------------------------------------------------- scalar pooling

@dataclass
class ScalarPool:
    status: str
    reason: str = ""
    m: int = 0
    df_com: float | None = None
    qbar: float | None = None
    ubar: float | None = None
    b: float | None = None
    t: float | None = None
    se: float | None = None
    riv: float | None = None
    lambda_: float | None = None
    df: float | None = None
    fmi: float | None = None
    null: float = 0.0
    alternative: str = "two.sided"
    stat: float | None = None
    log_p: float | None = None
    p: float | None = None
    level: float = 0.95
    ci_low: float | None = None
    ci_high: float | None = None
    notes: list[str] = field(default_factory=list)
    estimates: list[float] = field(default_factory=list)      # per-imputation Q_i (kept for display / audit)
    variances: list[float] = field(default_factory=list)      # per-imputation U_i

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    @property
    def message(self) -> str:
        return REASONS.get(self.reason, self.reason)

    def to_dict(self) -> dict[str, Any]:
        d = {"status": self.status, "reason": self.reason, "m": self.m, "df_com": _inf(self.df_com),
             "qbar": self.qbar, "ubar": self.ubar, "b": self.b, "t": self.t, "se": self.se, "riv": _inf(self.riv),
             "lambda": self.lambda_, "df": _inf(self.df), "df_convention": "Barnard-Rubin (1999), mice 3.20.0 form"
             if self.df_com is not None and math.isfinite(self.df_com) else "Rubin (1987) large-sample (complete-data "
             "df infinite)", "fmi": self.fmi, "fmi_convention": "(riv + 2/(df + 3)) / (riv + 1)",
             "null": self.null, "alternative": self.alternative, "stat": self.stat,
             "log_p": self.log_p, "p": self.p, "level": self.level, "ci_low": _inf(self.ci_low),
             "ci_high": _inf(self.ci_high), "notes": list(self.notes),
             "estimates": list(self.estimates), "variances": list(self.variances)}
        return d


def _check_dfcom(df_com: Any) -> float | None:
    try:
        v = float(df_com)
    except (TypeError, ValueError):
        return None
    if math.isnan(v) or v <= 0:
        return None
    return v


_DBL_MIN = float(np.finfo(float).tiny)      # smallest normal double


def barnard_rubin_df(m: int, b: float, t: float, ubar: float, df_com: float) -> float:
    """Barnard-Rubin df (mice 3.20.0 form). Where the mathematical df exceeds the double range (lambda > 0 so tiny that
    (m - 1) / lambda^2 overflows; SX150-AUD-003) the df is +inf: the t reference is then the normal distribution to
    within double precision. lambda^2 below the normal range is never divided by (it would lose precision or be 0)."""
    lam = (1.0 + 1.0 / m) * b / t
    if math.isinf(df_com):
        if lam == 0.0:
            return math.inf
        l2 = lam * lam
        if l2 >= _DBL_MIN:
            return (m - 1) / l2
        inv = 1.0 / lam                                    # inf if lam is subnormal: df beyond the double range
        return (m - 1) * inv * inv
    one_minus = ubar / t                                   # = 1 - lambda without cancellation
    tmp = one_minus * (1.0 + df_com) * df_com
    if math.isfinite(tmp):
        num = (m - 1) * tmp
        if math.isfinite(num):
            return num / ((df_com + 3.0) * (m - 1) + lam * lam * tmp)
    # nu_com so large that nu_obs or (m - 1) nu_obs overflows (v1.5.1, SX151-POOL-R01: the window
    # DBL_MAX / (m - 1) < tmp <= DBL_MAX gave +inf): the same expression divided through by tmp (no inf / inf)
    return (m - 1) / ((df_com + 3.0) / (1.0 + df_com) / df_com / one_minus * (m - 1) + lam * lam)


def pool_scalar(Q: Sequence[float], U: Sequence[float], df_com: float, *, null: float = 0.0,
                alternative: str = "two.sided", level: float = 0.95) -> ScalarPool:
    """Rubin's rules for one scalar estimand. `df_com` may be math.inf (asymptotic complete-data inference)."""
    out = ScalarPool(status="ok", null=null, alternative=alternative, level=level)
    q = list(Q)
    u = list(U)
    if len(q) != len(u):
        return _fail(out, "refused", "shape")
    out.m = m = len(q)
    if m < 2:
        return _fail(out, "refused", "m_lt_2")
    try:
        qf = [float(x) for x in q]
        uf = [float(x) for x in u]
    except (TypeError, ValueError):
        return _fail(out, "invalid", "nonfinite")
    out.estimates, out.variances = qf, uf
    if not all(math.isfinite(x) for x in qf + uf):
        return _fail(out, "invalid", "nonfinite")
    if any(x < 0 for x in uf):
        return _fail(out, "invalid", "negative_variance")
    dfc = _check_dfcom(df_com)
    if dfc is None:
        return _fail(out, "invalid", "dfcom")
    out.df_com = dfc
    if alternative not in ALTERNATIVES:
        return _fail(out, "invalid", "alternative")
    try:
        if not math.isfinite(float(null)):
            return _fail(out, "invalid", "null")
    except (TypeError, ValueError):
        return _fail(out, "invalid", "null")
    if not (0.0 < level < 1.0):
        return _fail(out, "invalid", "level")
    try:                                        # math.fsum / ** raise OverflowError beyond the double range
        qbar = math.fsum(qf) / m
        ubar = math.fsum(uf) / m
        b = math.fsum((x - qbar) * (x - qbar) for x in qf) / (m - 1)
    except OverflowError:
        return _fail(out, "nonestimable", "not_representable")
    differ = any(x != qf[0] for x in qf)       # identity of the estimates, not b == 0 (b can underflow to 0)
    if ubar == 0.0:
        return _fail(out, "nonestimable", "zero_within_variance" if differ else "zero_total_variance",
                     keep=dict(qbar=qbar, ubar=ubar, b=b))
    t = ubar + (1.0 + 1.0 / m) * b
    if not (math.isfinite(b) and math.isfinite(t)):
        return _fail(out, "nonestimable", "not_representable", keep=dict(qbar=qbar, ubar=ubar))
    df = barnard_rubin_df(m, b, t, ubar, dfc)
    if not (df > 0.0):                          # 1 - lambda = ubar / t below the double range: df not representable
        return _fail(out, "nonestimable", "not_representable", keep=dict(qbar=qbar, ubar=ubar, b=b))  # (R2-5)
    riv = (1.0 + 1.0 / m) * b / ubar
    lam = (1.0 + 1.0 / m) * b / t
    if math.isinf(df):
        fmi = lam
    elif math.isfinite(riv):
        fmi = (riv + 2.0 / (df + 3.0)) / (riv + 1.0)
    else:                                       # riv overflows (ubar tiny): same quantity as lambda + 2/(df+3) ubar/t
        fmi = lam + 2.0 / (df + 3.0) * (ubar / t)
    se = math.sqrt(t)
    stat = (qbar - float(null)) / se
    if not math.isfinite(stat):                 # |qbar - null| / se beyond the double range (se subnormal)
        return _fail(out, "nonestimable", "not_representable", keep=dict(qbar=qbar, ubar=ubar, b=b))
    lp = log_p_t(stat, df, alternative)
    if math.isnan(lp) or lp > 0.0:              # never a p value that is not representable (SX151-POOL-R2-4/5)
        return _fail(out, "nonestimable", "not_representable", keep=dict(qbar=qbar, ubar=ubar, b=b))
    crit = t_quantile(1.0 - (1.0 - level) / 2.0, df)
    out.qbar, out.ubar, out.b, out.t, out.se = qbar, ubar, b, t, se
    out.riv, out.lambda_, out.df, out.fmi = riv, lam, df, fmi
    out.stat, out.log_p, out.p = stat, lp, math.exp(lp)
    out.ci_low, out.ci_high = qbar - crit * se, qbar + crit * se
    if not differ:
        out.notes.append("No between-imputation variance (b = 0): the estimates are identical across imputations"
                         + (" (normal reference distribution)." if math.isinf(df) else "."))
    elif b == 0.0:
        out.notes.append("The estimates differ between imputations, but their between-imputation variance is below the "
                         "double-precision range (b = 0 in arithmetic)"
                         + (": normal reference distribution." if math.isinf(df) else "."))
    elif math.isinf(df) and math.isinf(dfc):
        out.notes.append("The Barnard-Rubin / Rubin df exceeds the double-precision range (between-imputation "
                         "variance tiny but positive): normal reference distribution, the limit as df -> infinity.")
    if math.isinf(crit):
        out.notes.append("The pooled df is so small that the interval is unbounded.")
    if out.p == 0.0:
        out.notes.append("p is below the double-precision range; its natural-log tail is exact.")
    return out


def _fail(out: ScalarPool, status: str, reason: str, keep: dict[str, float] | None = None) -> ScalarPool:
    out.status, out.reason = status, reason
    for k, v in (keep or {}).items():   # the averaged components stay visible (descriptive), never a variance or test
        setattr(out, k, v)
    return out


# ----------------------------------------------------------------------------------------------- vector pooling

@dataclass
class VectorPool:
    status: str
    reason: str = ""
    terms: list[str] = field(default_factory=list)
    m: int = 0
    df_com: float | None = None
    qbar: np.ndarray | None = None
    ubar: np.ndarray | None = None
    B: np.ndarray | None = None
    T: np.ndarray | None = None
    scalars: list[ScalarPool] = field(default_factory=list)
    Q: np.ndarray | None = None        # m x k (canonical term order)
    U: np.ndarray | None = None        # m x k x k
    level: float = 0.95
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def index(self, term: str) -> int:
        return self.terms.index(term)

    def to_dict(self) -> dict[str, Any]:
        mat = (lambda a: None if a is None else [[float(x) for x in row] for row in a])
        return {"status": self.status, "reason": self.reason, "terms": list(self.terms), "m": self.m,
                "df_com": _inf(self.df_com), "qbar": None if self.qbar is None else [float(x) for x in self.qbar],
                "ubar": mat(self.ubar), "B": mat(self.B), "T": mat(self.T), "level": self.level,
                "scalars": [s.to_dict() for s in self.scalars], "notes": list(self.notes)}


SYM_CORR_CAP = 1e-6     # asymmetry above this in correlation units is never rounding (see _asymmetric)


def _asymmetric(A: np.ndarray) -> bool:
    """True when A is asymmetric beyond rounding (v1.5.1, SX150-AUD-004). Judged on the correlation scale, so the
    check does not depend on the units of any parameter (A and D A D give the same answer, a zero matrix is
    symmetric): |A_ij - A_ji| / sqrt(A_ii A_jj) <= 64 eps max(1, kappa) (capped at SYM_CORR_CAP), kappa the condition
    number of the correlation-scaled symmetric part. The kappa factor is the backward-error size of the asymmetry that
    a computed inverse / sandwich product carries (R: solve(Hessian) of multinom, B M B of HC covariances); measured
    on 6,600 route-type R covariances it stayed below 2.8 eps kappa (docs/v1.5.1/WS_MCAR_NOTES.md). Asymmetry in a
    row whose variance is 0 is never rounding. Diagonal entries are already known finite and >= 0."""
    D = np.abs(A - A.T)
    if not D.size or float(np.max(D)) == 0.0:
        return False
    d = np.diag(A).astype(float)
    pos = d > 0
    if np.any(D[~pos, :] > 0) or np.any(D[:, ~pos] > 0):
        return True
    s = np.sqrt(d[pos])
    Dc = D[np.ix_(pos, pos)] / np.outer(s, s)
    S = (A + A.T)[np.ix_(pos, pos)] / 2.0 / np.outer(s, s)
    ev = np.linalg.eigvalsh(S)
    kappa = float(ev[-1] / ev[0]) if ev[0] > 0 else math.inf
    tol = min(64.0 * EPS * max(1.0, kappa), SYM_CORR_CAP)
    return float(np.max(Dc)) > tol


def check_covariance(A: np.ndarray) -> str:
    """'' when A is a valid covariance matrix: finite, symmetric to rounding (`_asymmetric`: on the correlation scale,
    relative to the conditioning; R's vcov is symmetric up to the rounding of its products) and positive
    semi-definite to rounding (smallest eigenvalue >= -100 k eps ||A||_2: the backward error of a symmetric
    eigensolver is c k eps ||A||_2)."""
    if not np.all(np.isfinite(A)):
        return "nonfinite"
    if np.any(np.diag(A) < 0):
        return "negative_variance"
    if _asymmetric(A):
        return "asymmetric_covariance"
    ev = np.linalg.eigvalsh((A + A.T) / 2.0)
    if ev.size and ev[0] < -100.0 * A.shape[0] * EPS * max(abs(ev[-1]), abs(ev[0])):
        return "not_psd"
    return ""


def pool_vector(Q: Sequence[Sequence[float]], U: Sequence[Sequence[Sequence[float]]], df_com: float,
                terms: Sequence[str] | Sequence[Sequence[str]], *, level: float = 0.95) -> VectorPool:
    """Vector Rubin pooling with the full covariance T = ubar + (1 + 1/m) B. `terms` is either one list of names (the
    same canonical order in every imputation) or one list per imputation: those are aligned BY NAME to the first
    imputation's order (identical sets required; a different set is refused, never zero-filled)."""
    out = VectorPool(status="ok", level=level)
    q_list = [list(map(float, x)) for x in Q]
    m = len(q_list)
    out.m = m
    per_imp = bool(terms) and not isinstance(terms[0], str)
    names = [list(t) for t in terms] if per_imp else [list(terms)] * m
    if len(names) != m or len(U) != m:
        return _vfail(out, "refused", "shape")
    if m < 2:
        return _vfail(out, "refused", "m_lt_2")
    canon = names[0]
    out.terms = canon
    k = len(canon)
    if len(set(canon)) != k or any(sorted(n) != sorted(canon) for n in names):
        return _vfail(out, "refused", "incompatible_terms")
    Qm = np.empty((m, k))
    Um = np.empty((m, k, k))
    for i in range(m):
        ui = np.asarray(U[i], dtype=float)
        if len(q_list[i]) != k or ui.shape != (k, k):
            return _vfail(out, "refused", "shape")
        order = [names[i].index(t) for t in canon]
        Qm[i] = np.asarray(q_list[i])[order]
        Um[i] = ui[np.ix_(order, order)]
        if not np.all(np.isfinite(Qm[i])):
            return _vfail(out, "invalid", "nonfinite")
        why = check_covariance(Um[i])
        if why:
            out.notes.append(f"imputation {i + 1}: {REASONS[why]}")
            return _vfail(out, "invalid", why)
    dfc = _check_dfcom(df_com)
    if dfc is None:
        return _vfail(out, "invalid", "dfcom")
    out.df_com = dfc
    out.Q, out.U = Qm, Um
    try:
        qbar = np.array([math.fsum(Qm[:, j]) / m for j in range(k)])
    except OverflowError:                       # intermediate overflow of the estimates' sum
        return _vfail(out, "nonestimable", "not_representable")
    ubar = Um.mean(axis=0)
    dev = Qm - qbar
    B = dev.T @ dev / (m - 1)
    out.qbar, out.ubar, out.B = qbar, ubar, B
    out.T = ubar + (1.0 + 1.0 / m) * B
    out.scalars = [pool_scalar(Qm[:, j], Um[:, j, j], dfc, level=level) for j in range(k)]
    bad = [s for s in out.scalars if not s.ok]
    if bad:
        out.status, out.reason = "nonestimable", "nonestimable_component"
        out.notes.extend(f"{canon[j]}: {s.message}" for j, s in enumerate(out.scalars) if not s.ok)
    return out


def _vfail(out: VectorPool, status: str, reason: str) -> VectorPool:
    out.status, out.reason = status, reason
    return out


def contrast(vp: VectorPool, L: Sequence[float], *, null: float = 0.0, alternative: str = "two.sided",
             level: float | None = None) -> ScalarPool:
    """Pooled linear combination L'theta from the SAME per-imputation estimates and covariances (Q_i' L, L' U_i L):
    its pooled variance equals L' T L exactly; df and FMI are those of the combination itself."""
    if not vp.ok and vp.reason != "nonestimable_component":
        return ScalarPool(status=vp.status, reason=vp.reason, m=vp.m)
    Lv = np.asarray(L, dtype=float)
    if Lv.shape != (len(vp.terms),) or not np.all(np.isfinite(Lv)):
        return ScalarPool(status="invalid", reason="shape", m=vp.m)
    q = vp.Q @ Lv
    u = np.einsum("j,ijk,k->i", Lv, vp.U, Lv)
    # L'U_iL >= 0 for a PSD U_i; a negative value within rounding (100 eps |L|'|U_i||L|) is 0, anything below stays
    # negative and is refused by pool_scalar
    scale = np.einsum("j,ijk,k->i", np.abs(Lv), np.abs(vp.U), np.abs(Lv))
    u = np.where((u < 0) & (u >= -100.0 * EPS * scale), 0.0, u)
    return pool_scalar(q, u, vp.df_com, null=null, alternative=alternative, level=vp.level if level is None else level)


# ----------------------------------------------------------------------------------------------- joint tests

@dataclass
class WaldTest:
    status: str
    reason: str = ""
    method: str = ""
    tested: list[str] = field(default_factory=list)
    m: int = 0
    F: float | None = None
    F_untruncated: float | None = None
    df1: float | None = None
    df2: float | None = None
    riv: float | None = None
    log_p: float | None = None
    p: float | None = None
    df_com: float | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "reason": self.reason, "method": self.method, "tested": list(self.tested),
                "m": self.m, "F": self.F, "F_untruncated": self.F_untruncated, "df1": self.df1, "df2": _inf(self.df2),
                "riv": _inf(self.riv), "log_p": self.log_p, "p": self.p, "df_com": _inf(self.df_com),
                "notes": list(self.notes)}


def d1(Q: np.ndarray, U: np.ndarray, df_com: float, *, null: Sequence[float] | None = None,
       tested: Sequence[str] = ()) -> WaldTest:
    """Multivariate Wald test of theta = null (k parameters) pooled by D1 (Li, Raghunathan & Rubin 1991):
    riv = (1 + 1/m) tr(B ubar^-1) / k, D1 = (qbar - null)' [(1 + riv) ubar]^-1 (qbar - null) / k on (k, df2);
    df2 Reiter (2007) when the complete-data df is finite (needs k(m - 1) > 4), Li et al. (1991) when infinite.
    Valid for Wald-type complete-data inference with an (approximately) proportional missing-information structure
    (the equal-FMI assumption of D1); quasi-likelihood families are allowed (it is a Wald test, not a likelihood
    ratio). Q: m x k, U: m x k x k (already validated / canonical order)."""
    Q = np.asarray(Q, dtype=float)
    U = np.asarray(U, dtype=float)
    out = WaldTest(status="ok", method="D1", tested=list(tested))
    if Q.ndim != 2 or U.shape != (Q.shape[0], Q.shape[1], Q.shape[1]):
        return _wfail(out, "refused", "shape")
    m, k = Q.shape
    out.m, out.df1 = m, float(k)
    if m < 2:
        return _wfail(out, "refused", "m_lt_2")
    if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(U))):
        return _wfail(out, "invalid", "nonfinite")
    for i in range(m):
        why = check_covariance(U[i])
        if why:
            return _wfail(out, "invalid", why)
    dfc = _check_dfcom(df_com)
    if dfc is None:
        return _wfail(out, "invalid", "dfcom")
    out.df_com = dfc
    nv = np.zeros(k) if null is None else np.asarray(null, dtype=float)
    if nv.shape != (k,) or not np.all(np.isfinite(nv)):
        return _wfail(out, "invalid", "null")
    qbar = Q.mean(axis=0)
    ubar = U.mean(axis=0)
    ubar = (ubar + ubar.T) / 2.0
    dev = Q - qbar
    B = dev.T @ dev / (m - 1)
    ev = np.linalg.eigvalsh(ubar)
    if ev[0] <= 100.0 * k * EPS * abs(ev[-1]):
        return _wfail(out, "nonestimable", "singular_ubar")
    chol = np.linalg.cholesky(ubar)
    solve = lambda A: np.linalg.solve(chol.T, np.linalg.solve(chol, A))   # noqa: E731
    r = (1.0 + 1.0 / m) * float(np.trace(solve(B))) / k
    d = qbar - nv
    fval = float(d @ solve(d)) / (k * (1.0 + r))
    t = k * (m - 1)
    if math.isfinite(dfc):
        if t < 4:
            return _wfail(out, "nonestimable", "reiter_t_lt_4")
        if t == 4:
            if not reiter_in_domain(r, t, dfc):  # OWN-151-03: the limit is taken inside the derivation domain only
                return _wfail(out, "nonestimable", "reiter_domain")
            v = 4.0   # limit of Reiter's df as k(m - 1) -> 4 from above (the value mitml 0.4-5 returns)
            out.notes.append("df2 = 4: the limit of the Reiter (2007) df at k(m - 1) = 4.")
        else:
            v = reiter_df(r, t, dfc)
            if not (v > 0):                     # outside the derivation domain (c2 <= 0) or undefined: never invented
                return _wfail(out, "nonestimable", "reiter_domain")
        out.notes.append("df2: Reiter (2007) small-sample degrees of freedom (complete-data df finite).")
    elif r == 0.0:
        v = math.inf
        out.notes.append("No between-imputation variance: chi-square reference (df2 infinite).")
    elif t > 4:
        w = 1.0 + (1.0 - 2.0 / t) / r
        v = 4.0 + (t - 4.0) * (w * w)           # w * w is +inf (never OverflowError) when r is tiny: chi-square limit
    else:
        w = 1.0 + 1.0 / r
        v = t * (1.0 + 1.0 / k) * (w * w) / 2.0
    if not (v > 0) or math.isnan(v):
        return _wfail(out, "nonestimable", "reiter_t_lt_4")
    if math.isinf(v) and r > 0.0:
        out.notes.append("df2 exceeds the double-precision range (between-imputation variability tiny but positive): "
                         "chi-square / k reference, the limit as df2 -> infinity.")
    out.F = out.F_untruncated = fval
    out.df2, out.riv = v, r
    lp = log_p_f(fval, float(k), v)
    if math.isnan(lp) or lp > 0.0:              # never a p value that is not representable (SX151-POOL-R2-4)
        return _wfail(out, "nonestimable", "not_representable")
    out.log_p = lp
    out.p = math.exp(out.log_p)
    return out


def reiter_in_domain(r: float, t: float, dfc: float) -> bool:
    """True when the Reiter (2007) df is inside its derivation domain c2 = v* - 4(1 + a) > 0 (OWN-151-03); c2 is
    formed as in reiter_df."""
    vstar = (dfc + 1.0) / (dfc + 3.0) * dfc
    return (vstar - 4.0) - 4.0 * (r * t / (t - 2.0)) > 0.0


def reiter_df(r: float, t: float, dfc: float) -> float:
    """Reiter (2007) small-sample denominator df of D1 (mitml 0.4-5 expression) for t = k(m - 1) > 4, finite
    complete-data df `dfc` and average relative increase in variance r >= 0 (SX150-AUD-006):

      a = r t / (t - 2), v* = (dfc + 1) / (dfc + 3) dfc, c0 = 1 / (t - 4), c1 = v* - 2(1 + a), c2 = v* - 4(1 + a),
      z = 1/c2 + c0 [a^2 c1 / ((1+a)^2 c2) + 8 a^2 c1 / ((1+a) c2^2) + 4 a^2 / ((1+a) c2) + 4 a^2 / (c2 c1)
          + 16 a^2 c1 / c2^3 + 8 a^2 / c2^2],  v = 4 + 1/z.

    c1 and c2 are formed as (v* - 2) - 2a and (v* - 4) - 4a, so that they are exact when v* = 2 or 4 (dfc = 3 gives
    v* = 2 exactly).

    Domain (OWN-151-03, owner decision 2026-12-14, reviewer finding G5-N1): the expression is derived by matching
    moments that exist only when c2 > 0. Outside it (c2 <= 0: complete-data df too small for the between-imputation
    variability, including r = 0 with v* <= 4, i.e. dfc <= 5) the expression is erratic (negative, or far above v*,
    e.g. dfc = 10, r = 5, t = 27: 16117 against v* = 8.46), so NaN is returned and the caller refuses with
    `reiter_domain` (v1.5.0 / mitml returned the expression there). Inside the domain c1 > c2 > 0, every term of z is
    positive and v > 4. Limits instead of a division by zero: a = 0 -> z = 1/c2, v = v* (every other term carries
    a^2); |z| beyond the double range (c2 tiny positive, next to the pole c2 = 0) -> v = 4 (1/z -> 0)."""
    a = r * t / (t - 2.0)
    vstar = (dfc + 1.0) / (dfc + 3.0) * dfc
    c1 = (vstar - 2.0) - 2.0 * a
    c2 = (vstar - 4.0) - 4.0 * a
    if not (c2 > 0.0):                                   # outside the derivation domain (or NaN): refused by caller
        return math.nan
    if a * a == 0.0:                                     # a = 0, or a^2 below the double range: z = 1/c2
        return 4.0 + c2                                  # = v* - 4a (= v* at a = 0)
    c0 = 1.0 / (t - 4.0)
    z = (1.0 / c2 + c0 * (a * a * c1 / ((1.0 + a) * (1.0 + a) * c2)) + c0 * (8.0 * a * a * c1 / ((1.0 + a) * c2 * c2)
         + 4.0 * a * a / ((1.0 + a) * c2)) + c0 * (4.0 * a * a / (c2 * c1) + 16.0 * a * a * c1 / (c2 * c2 * c2))
         + c0 * (8.0 * a * a / (c2 * c2)))
    if math.isinf(z):                                    # |z| beyond the double range next to a pole: v -> 4
        return 4.0
    if z == 0.0 or math.isnan(z):                        # v = +-inf / undefined: refused by the caller
        return math.nan
    return 4.0 + 1.0 / z


def d2(stats_: Sequence[float], k: int) -> WaldTest:
    """Pooled chi-square test D2 (Li, Meng, Raghunathan & Rubin 1991) from m per-imputation chi-square statistics on a
    common k df, exactly as mice 3.20.0 D2.chisq (F truncated at 0; the untruncated value is kept). Only for statistics
    that are chi-square under the complete-data null (Wald or likelihood ratio of a genuine likelihood): never for
    quasi-likelihood families. Known to be less accurate than D1 / D3 (Li et al. 1991): offered only where they are
    not available."""
    out = WaldTest(status="ok", method="D2")
    try:
        d = [float(x) for x in stats_]
    except (TypeError, ValueError):
        return _wfail(out, "invalid", "nonfinite")
    m = len(d)
    out.m = m
    if m < 2:
        return _wfail(out, "refused", "m_lt_2")
    if not all(math.isfinite(x) for x in d):
        return _wfail(out, "invalid", "nonfinite")
    if any(x < 0 for x in d):
        return _wfail(out, "invalid", "negative_stat")
    try:                                        # k = None / text: typed, never a crash (SX151-POOL-R2-6)
        bad_k = not (isinstance(k, (int, np.integer)) or float(k).is_integer()) or k < 1
    except (TypeError, ValueError, OverflowError):
        bad_k = True
    if bad_k:
        return _wfail(out, "invalid", "k")
    k = int(k)
    s = [math.sqrt(x) for x in d]
    try:                                        # math.fsum raises OverflowError beyond the double range
        sbar = math.fsum(s) / m
        r = (1.0 + 1.0 / m) * math.fsum((x - sbar) * (x - sbar) for x in s) / (m - 1)
        raw = (math.fsum(d) / m / k - (m + 1.0) / (m - 1.0) * r) / (1.0 + r)
        if not math.isfinite(raw):              # r near the double maximum: the same quantity divided through first
            raw = math.fsum(d) / m / k / (1.0 + r) - (m + 1.0) / (m - 1.0) / (1.0 + 1.0 / r)
    except OverflowError:
        return _wfail(out, "nonestimable", "not_representable")
    out.F_untruncated = raw
    out.F = max(raw, 0.0)
    out.df1 = float(k)
    w = 1.0 + 1.0 / r if r > 0.0 else math.inf
    # w * w is +inf (never OverflowError) when r is tiny but positive: df2 beyond the double range, whose F(k, df2)
    # reference is chi-square(k) / k to within double precision (SX150-AUD-010)
    out.df2 = math.inf if r == 0.0 else k ** (-3.0 / m) * (m - 1) * (w * w)
    out.riv = r
    if raw < 0:
        out.notes.append("The D2 statistic was negative and is truncated at 0 (mice convention).")
    if r > 0.0 and math.isinf(out.df2):
        out.notes.append("df2 exceeds the double-precision range (between-imputation variability tiny but positive): "
                         "chi-square / k reference, the limit as df2 -> infinity.")
    lp = log_p_f(out.F, float(k), out.df2)
    if math.isnan(lp) or lp > 0.0:              # never a p value that is not representable (SX151-POOL-R2-4)
        return _wfail(out, "nonestimable", "not_representable")
    out.log_p = lp
    out.p = math.exp(out.log_p)
    return out


def _wfail(out: WaldTest, status: str, reason: str) -> WaldTest:
    out.status, out.reason = status, reason
    return out


def joint(vp: VectorPool, rows: Sequence[Sequence[float]] | None = None, *, names: Sequence[str] = (),
          null: Sequence[float] | None = None) -> WaldTest:
    """D1 test of the linear hypothesis L theta = null from the same per-imputation estimates and covariances;
    `rows` None tests all pooled parameters; `names` selects parameters by name instead."""
    if vp.status not in ("ok", "nonestimable"):
        return WaldTest(status=vp.status, reason=vp.reason, method="D1", m=vp.m)
    k = len(vp.terms)
    if names:
        missing = [n for n in names if n not in vp.terms]
        if missing:
            return WaldTest(status="refused", reason="incompatible_terms", method="D1", m=vp.m, tested=list(names))
        L = np.zeros((len(names), k))
        for r, n in enumerate(names):
            L[r, vp.terms.index(n)] = 1.0
        tested = list(names)
    elif rows is None:
        L = np.eye(k)
        tested = list(vp.terms)
    else:
        L = np.asarray(rows, dtype=float)
        tested = [f"L{r + 1}" for r in range(L.shape[0])]
    Q = vp.Q @ L.T
    U = np.einsum("rj,ijk,sk->irs", L, vp.U, L)
    U = (U + np.transpose(U, (0, 2, 1))) / 2.0
    return d1(Q, U, vp.df_com, null=null, tested=tested)
