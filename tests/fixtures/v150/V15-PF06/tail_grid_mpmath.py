"""V15-PF06 tail grid: natural-log upper tail probabilities at 100 digits (mpmath 1.4.1) for the t distribution
(two-sided p, df 2.1e-11 ... 1.8e36, |t| 0.01 ... 5000; incomplete beta for df <= 1e5, density quadrature above) and
the F distribution (df1 1, 2, 5; df2 3.5 ... 1e9; incomplete beta, density quadrature for df2 >= 1e6).
Reference for statexplore.mi.pooling.log_p_t / log_p_f; tolerance |delta log p| <= max(1e-10 |log p|, 1e-14)."""
import mpmath as mp, json
mp.mp.dps = 100
def log_sf_quad(t, nu):
    h = (nu + 1) / 2
    lf = mp.loggamma(h) - mp.loggamma(nu / 2) - mp.log(nu * mp.pi) / 2 - h * mp.log1p(t * t / nu)
    base = mp.log1p(t * t / nu); sc = 1 / max(t, mp.mpf(1))
    return lf + mp.log(mp.quad(lambda s: mp.exp(-h * (mp.log1p((t + s) ** 2 / nu) - base)), [0, sc, 10*sc, 100*sc, 1000*sc, mp.inf]))
out = []
for df in ["2.1e-11", "0.5", "2.28", "30", "1000", "1e6", "4.44e11", "1e15", "1.8e36"]:
    for z in ["0.01", "0.5", "1.96", "5", "12", "40", "300", "5000"]:
        nu = mp.mpf(df); t = mp.mpf(z)
        if nu > 1e5: lp = mp.log(2) + log_sf_quad(t, nu)
        else: lp = mp.log(mp.betainc(nu/2, mp.mpf(1)/2, 0, nu/(nu+t*t), regularized=True))
        out.append(["t", df, z, mp.nstr(lp, 25)])
for d1 in ["1", "2", "5"]:
    for d2 in ["3.5", "40", "1e5", "1e9"]:
        for f in ["0.3", "2", "20", "500", "1e5"]:
            a, b, x = mp.mpf(d1), mp.mpf(d2), mp.mpf(f)
            p = mp.betainc(b/2, a/2, 0, b/(b+a*x), regularized=True) if b < 1e6 else None
            if p is None:
                # quadrature of the F density
                lb = mp.log(mp.beta(a/2, b/2))
                lf = lambda y: (a/2)*mp.log(a/b) + (a/2-1)*mp.log(y) - (a+b)/2*mp.log1p(a*y/b) - lb
                l0 = lf(x); sc = x / max(1, a*x/2)
                p = mp.exp(l0) * mp.quad(lambda s: mp.exp(lf(x+s)-l0), [0, sc, 10*sc, 100*sc, 1e4*sc, mp.inf])
            out.append(["F", d1 + "," + d2, f, mp.nstr(mp.log(p), 25)])
import csv
from pathlib import Path
with (Path(__file__).parent / "tail_grid.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n"); w.writerow(["dist", "df", "x", "log_upper_p"]); w.writerows(out)
print(len(out))
