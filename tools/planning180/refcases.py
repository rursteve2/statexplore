"""Planning reference values for the v1.8.0 specification: stdlib + scipy only, no StatExplore, no R. NOT an executed product test."""
import math
from scipy import stats, optimize
def pool(y, se, t2=0.0):
    w = [1/(s*s+t2) for s in se]; W = sum(w); m = sum(a*b for a, b in zip(w, y))/W
    return m, 1/math.sqrt(W), sum(a*(b-m)**2 for a, b in zip(w, y)), w
def dl(y, se):
    m, s, Q, w = pool(y, se); C = sum(w)-sum(a*a for a in w)/sum(w); return max(0, (Q-(len(y)-1))/C)
def reml(y, se):
    def score(t2):                                  # REML estimating equation, solved as a root (a minimizer is too coarse)
        m, s, Q, w = pool(y, se, t2); W = sum(w)
        return sum(a*a*(b-m)**2 for a, b in zip(w, y)) - W + sum(a*a for a in w)/W
    return 0.0 if score(0) <= 0 else optimize.brentq(score, 0, 100, xtol=1e-15)
def pm(y, se):
    f = lambda t: pool(y, se, t)[2]-(len(y)-1)
    return 0.0 if f(0) <= 0 else optimize.brentq(f, 0, 100, xtol=1e-15)
def show(name, y, se):
    k = len(y); m, s, Q, w = pool(y, se); z = stats.norm.ppf(.975)
    print(f"{name}: k={k} CE {m:.10g} SE {s:.10g} CI [{m-z*s:.8g}, {m+z*s:.8g}] Q {Q:.10g} df {k-1}", end="")
    if k == 1: print("; Q, tau2, I2 undefined"); return
    print(f" p {stats.chi2.sf(Q, k-1):.8g} I2 {max(0,(Q-k+1)/Q) if Q else 0:.6g}")
    for nm, f in (("DL", dl), ("REML", reml), ("PM", pm)):
        t2 = f(y, se); vt = (k-1)*sum(w)/(sum(w)**2-sum(a*a for a in w)); mu, sr, q, _ = pool(y, se, t2); hk = math.sqrt(q/(k-1))*sr; t = stats.t.ppf(.975, k-1)
        print(f"   {nm} tau2 {t2:.10g} I2(tau2) {t2/(t2+vt):.6g} mu {mu:.10g} SE {sr:.10g} z-CI [{mu-z*sr:.6g}, {mu+z*sr:.6g}] HK-SE {hk:.8g} HK-CI [{mu-t*hk:.6g}, {mu+t*hk:.6g}]", end="")
        if k >= 3:
            tp = stats.t.ppf(.975, k-1); h = tp*math.sqrt(t2+hk*hk); print(f" PI(t,k-1,HK) [{mu-h:.6g}, {mu+h:.6g}]")
        else: print(" PI withheld (k<3)")
show("R1 equal precision", [.2, .6], [.1, .1])
show("R2 null", [-.1, 0, .1], [.1, .1, .1])
show("R3 one study", [.3], [.1])
show("R4 reversed R1", [-.2, -.6], [.1, .1])
show("R5 unequal", [.1, .3, .35, .65, .8], [.1, .15, .2, .12, .25])
print("R6 2x2 a=12/100 b=20/100:", end=" ")
a, n1, c, n2 = 12, 100, 20, 100; b, d = n1-a, n2-c
print("lnRR %.10g SE %.10g; lnOR %.10g SE %.10g; RD %.10g SE %.10g" % (math.log(a/n1/(c/n2)), math.sqrt(1/a-1/n1+1/c-1/n2), math.log(a*d/b/c), math.sqrt(1/a+1/b+1/c+1/d), a/n1-c/n2, math.sqrt(a*b/n1**3+c*d/n2**3)))
T = [(0, 50, 3, 50), (2, 60, 5, 58), (1, 40, 0, 40), (0, 30, 0, 30)]
num = sum(a*(m-c)/(n+m) for a, n, c, m in T); den = sum((n-a)*c/(n+m) for a, n, c, m in T); print("R7 sparse MH OR (no correction) %.10g; study 4 (0/0) contributes %g and %g" % (num/den, 0, 0))
nu = sum(a*m/(n+m) for a, n, c, m in T); de = sum(c*n/(n+m) for a, n, c, m in T); print("   MH RR %.10g" % (nu/de))
m1, s1, n1, m2, s2, n2 = 10.0, 4.0, 25, 12.0, 5.0, 30
df = n1+n2-2; sp = math.sqrt(((n1-1)*s1**2+(n2-1)*s2**2)/df); dd = (m1-m2)/sp
J = math.exp(math.lgamma(df/2)-math.lgamma((df-1)/2))*math.sqrt(2/df); g = J*dd
print("R8 MD %.10g SE(unpooled) %.10g; d %.10g J exact %.10g J approx %.10g g %.10g var LS %.10g" % (m1-m2, math.sqrt(s1**2/n1+s2**2/n2), dd, J, 1-3/(4*df-1), g, 1/n1+1/n2+g*g/(2*(n1+n2))))
print("R9 rate ratio: events 30 / 1500 patient-days vs 60 / 1450: ln IRR %.10g SE %.10g" % (math.log((30/1500)/(60/1450)), math.sqrt(1/30+1/60)))
