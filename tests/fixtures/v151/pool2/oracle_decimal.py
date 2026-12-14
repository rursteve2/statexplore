"""Independent high-precision oracle (written for the fresh-context review of SX151-POOL-F1, no application code):
regularized incomplete beta by its power series in Decimal arithmetic (60+ digits), log Gamma by Stirling with exact
Bernoulli numbers. log_sf_t(z, df) = log P(T_df > z); log_sf_f(x, d1, d2) = log P(F(d1, d2) > x). Returns None when the
series would need more than `maxn` terms."""
from decimal import Decimal as D, getcontext, localcontext
from fractions import Fraction as Fr
import math
_B = [Fr(1,6), Fr(-1,30), Fr(1,42), Fr(-1,30), Fr(5,66), Fr(-691,2730), Fr(7,6), Fr(-3617,510), Fr(43867,798), Fr(-174611,330),
      Fr(854513,138), Fr(-236364091,2730), Fr(8553103,6), Fr(-23749461029,870), Fr(8615841276005,14322)]
def dfr(fr):
    return D(fr.numerator) / D(fr.denominator)
def lgam(x):               # x: Decimal > 0
    s = D(0)
    while x < 80:
        s += x.ln(); x += 1
    r = (x - D("0.5")) * x.ln() - x + (2 * D(1).exp().ln() * 0 + (D(2) * PI()).ln()) / 2
    xp = x
    for k, bk in enumerate(_B, start=1):
        r += dfr(bk) / (2*k*(2*k-1)) / xp
        xp *= x * x
    return r - s
_pi = {}
def PI():
    p = getcontext().prec
    if p not in _pi:
        with localcontext() as c:
            c.prec = p + 10
            # Machin
            def atan_inv(n):
                x = D(1) / n; x2 = x * x; t = x; s = x; k = 1
                while True:
                    t *= -x2; k += 2
                    u = t / k
                    if abs(u) < D(10) ** (-(p + 8)): break
                    s += u
                return s
            _pi[p] = 16 * atan_inv(5) - 4 * atan_inv(239)
    return +_pi[p]
def log_ibeta(a, b, w, omw, maxn=40000):
    """log I_w(a,b); a,b,w,omw exact Fractions (omw = 1-w). None if the series is too long."""
    mag = max(a, b, 1)
    getcontext().prec = 60 + 2 * len(str(int(mag)))
    getcontext().Emax = 10**17; getcontext().Emin = -10**17
    A, B_, W, OM = dfr(a), dfr(b), dfr(w), dfr(omw)
    term = D(1); S = D(1); n = 0
    eps = D(10) ** (-30)
    while True:
        term *= (A + B_ + n) / (A + 1 + n) * W
        n += 1
        S += term
        if term < eps * S and (A + B_ + n) * W < (A + 1 + n): break
        if n > maxn: return None
    lB = lgam(A) + lgam(B_) - lgam(A + B_)
    return A * W.ln() + B_ * OM.ln() - A.ln() - lB + S.ln()
def log_sf_t(z, df):
    z, df = Fr(z), Fr(df)
    den = df + z * z
    v = log_ibeta(df / 2, Fr(1, 2), df / den, z * z / den)
    return None if v is None else v - D(2).ln()
def log_sf_f(x, d1, d2):
    x, d1, d2 = Fr(x), Fr(d1), Fr(d2)
    den = d2 + d1 * x
    return log_ibeta(d2 / 2, d1 / 2, d2 / den, d1 * x / den)
if __name__ == "__main__":
    # self-test against known values
    print(float(log_sf_t(2.0, 5.0)), math.log(0.05096973941492914))      # pt(2,5,lower=F)
    print(float(log_sf_f(3.0, 4.0, 7.0)), math.log(0.0990130))
    print(float(log_sf_t(1.0, 1.0)), math.log(0.25))
    print(float(log_sf_t(1e10, 1.0)), math.log(math.atan(1e-10)/math.pi))
    print(float(log_sf_f(2.0, 2.0, 1e300)), -2.0)
    print(float(log_sf_t(1e300, 3.0)))
