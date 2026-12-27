"""High-precision special functions for the v1.8.0 references: decimal arithmetic only, 60 digits.

Every tail is calculated directly, never as 1 - p, so small probabilities keep their relative accuracy.
"""
from decimal import Decimal as D, getcontext, localcontext
from functools import lru_cache

getcontext().prec = 60
getcontext().Emin, getcontext().Emax = -10**15, 10**15
ZERO, ONE, TWO, HALF = D(0), D(1), D(2), D("0.5")
EPS = D(10) ** -56


def _pi():
    a, b, t, p = ONE, ONE / TWO.sqrt(), D("0.25"), ONE      # Gauss-Legendre
    for _ in range(8):
        n = (a + b) / 2
        b, t, a, p = (a * b).sqrt(), t - p * (a - n) ** 2, n, 2 * p
    return (a + b) ** 2 / (4 * t)


PI = _pi()


@lru_cache(None)
def gamma_half(n):
    """Gamma(n/2), n a positive integer, by the exact recursion."""
    g, i = (PI.sqrt(), 1) if n % 2 else (ONE, 2)
    while i < n:
        g *= D(i) / 2
        i += 2
    return g


def hedges_j(f):
    """J = Gamma(f/2) / [sqrt(f/2) Gamma((f-1)/2)] for integer f >= 2, exact recursion r(f+2) = r(f) f/(f-1)."""
    r, i = (PI.sqrt() / 2, 3) if f % 2 else (ONE / PI.sqrt(), 2)
    while i < f:
        r = r * i / (i - 1)
        i += 2
    return r / (D(f) / 2).sqrt()


def erfc(x):
    """Complementary error function, x >= 0."""
    if x < 5:
        with localcontext() as c:
            c.prec = 100
            s = t = x
            n = 0
            while abs(t) > D(10) ** -95:
                n += 1
                t = -t * x * x / n
                s += t / (2 * n + 1)
            r = 1 - 2 * s / PI100
        return +r
    f, c, d, i = x, x, ZERO, 0                              # continued fraction, modified Lentz
    while True:
        i += 1
        a = D(i) / 2
        d = 1 / (x + a * d)
        c = x + a / c
        f *= c * d
        if abs(c * d - 1) < EPS:
            return (-x * x).exp() / (f * PI.sqrt())


with localcontext() as _c:
    _c.prec = 100
    PI100 = _pi().sqrt()


def norm_two_sided(z):
    return erfc(abs(z) / TWO.sqrt())


def chi2_sf(x, df):
    if x <= 0:
        return ONE
    h = x / 2
    q, a = (erfc(h.sqrt()), 1) if df % 2 else ((-h).exp(), 2)
    while a < df:                                           # Q(a+1, h) = Q(a, h) + h^a e^-h / Gamma(a+1)
        q += (D(a) / 2 * h.ln() - h).exp() / gamma_half(a + 2)
        a += 2
    return q


def betainc(a2, b2, x, y=None):
    """Regularized incomplete beta I_x(a2/2, b2/2); a2, b2 integers; y = 1 - x given separately to keep accuracy."""
    y = 1 - x if y is None else y
    if x <= 0:
        return ZERO
    if y <= 0:
        return ONE
    a, b = D(a2) / 2, D(b2) / 2
    if x > (a + 1) / (a + b + 2):
        return 1 - betainc(b2, a2, y, x)
    front = (a * x.ln() + b * y.ln()).exp() * gamma_half(a2 + b2) / (gamma_half(a2) * gamma_half(b2)) / a
    tiny = D(10) ** -200
    c, d = ONE, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if d else tiny)
    f, m = d, 0
    while True:
        m += 1
        for num in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 + num * d
            d = 1 / (d if d else tiny)
            c = 1 + num / c
            c = c if c else tiny
            f *= c * d
        if abs(c * d - 1) < EPS:
            return front * f


def t_two_sided(t, df):
    s = D(df) + t * t
    return betainc(df, 1, df / s, t * t / s)


def f_sf(f, d1, d2):
    s = d2 + d1 * f
    return betainc(d2, d1, d2 / s, d1 * f / s)


def _quantile(two_sided, p2):
    """x > 0 with two_sided(x) = p2, by bisection."""
    lo, hi = ZERO, ONE
    while two_sided(hi) > p2:
        hi *= 2
    while hi - lo > D(10) ** -45 * hi:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if two_sided(mid) > p2 else (lo, mid)
    return (lo + hi) / 2


@lru_cache(None)
def z_crit(level):
    return _quantile(norm_two_sided, 1 - D(level) / 100)


@lru_cache(None)
def t_crit(df, level):
    return _quantile(lambda t: t_two_sided(t, df), 1 - D(level) / 100)
