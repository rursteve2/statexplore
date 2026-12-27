"""Independent references for the gaps named in 05_Reference_guide.md (numpy / scipy only; formulas from first principles).
Run after gaps.R: python gaps.py <handoff folder>"""
import csv, sys, json, math
import numpy as np
from scipy import stats, optimize
F = sys.argv[1] + "/fixtures/"; rd = lambda n: list(csv.DictReader(open(F + n + ".csv", encoding="utf-8-sig")))
ref = {}; z = stats.norm.ppf(.975)
def mh(rows, meas, drop):
    A = np.array([[float(r[k]) for k in ("event_T", "total_T", "event_C", "total_C")] for r in rows]); a, n1, c, n0 = A.T
    if drop: A = A[~(((a == 0) & (c == 0)) | ((a == n1) & (c == n0)))]; a, n1, c, n0 = A.T
    b, d, N = n1-a, n0-c, n1+n0
    if meas == "RR":      # Greenland & Robins (1985)
        R, S = (a*n0/N).sum(), (c*n1/N).sum(); var = ((n1*n0*(a+c)-a*c*N)/N**2).sum()/(R*S)
    else:                 # Robins, Breslow & Greenland (1986)
        r, s, P, Q = a*d/N, b*c/N, (a+d)/N, (b+c)/N; R, S = r.sum(), s.sum()
        var = (P*r).sum()/(2*R*R) + (P*s+Q*r).sum()/(2*R*S) + (Q*s).sum()/(2*S*S)
    e, se = math.log(R/S), math.sqrt(var); return e, se, e-z*se, e+z*se
for n in ("restraints", "Z01", "Z02", "Z03", "Z24"):
    for m in ("RR", "OR"):
        for dr in (True, False):
            for k, v in zip(("b", "se", "lo", "hi"), mh(rd(n), m, dr)): ref["|".join(("MH", n, m, "drop" if dr else "keep", k))] = v
d = rd("restraints"); a, n1, c, n0 = np.array([[float(r[k]) for k in ("event_T", "total_T", "event_C", "total_C")] for r in d]).T
y, v = np.log(a/n1/(c/n0)), 1/a-1/n1+1/c-1/n0
def reml(y, v, X):
    def parts(t):
        w = 1/(v+t); V = np.linalg.inv(X.T@(X*w[:, None])); b = V@(X.T@(w*y)); return w, V, b, y-X@b
    def score(t):
        w, V, b, e = parts(t); h = np.einsum("ij,jk,ik->i", X, V, X); return (w - w*w*h).sum() - ((w*e)**2).sum()
    t = 0. if score(0) >= 0 else optimize.brentq(score, 0, 10, xtol=1e-15); w, V, b, e = parts(t); df = len(y)-X.shape[1]
    q = (w*e*e).sum()/df; return t, b, V*max(1, q), df, q
for g, lab in (("two", [r["setting"] for r in d]), ("three", [("a", "b", "c")[i % 3] for i in range(12)])):
    L = sorted(set(lab)); X = np.column_stack([np.ones(12)] + [[float(x == l) for x in lab] for l in L[1:]])
    t, b, V, df, q = reml(y, v, X); C = V[1:, 1:]; f = b[1:]@np.linalg.solve(C, b[1:])/len(b[1:])
    for k, x in (("tau2", t), ("F", f), ("df1", len(L)-1), ("df2", df), ("p", stats.f.sf(f, len(L)-1, df))): ref[f"SUB|{g}|{k}"] = x
    for i in range(len(b)): ref[f"SUB|{g}|b{i+1}"] = b[i]; ref[f"SUB|{g}|se{i+1}"] = math.sqrt(V[i, i])
    if g == "two": print("two groups: F", f, "= t squared", (b[1]**2/V[1, 1]), "q", q)
eng = {r["key"]: float(r["value"]) if r["value"] not in ("NA", "NaN") else math.nan for r in csv.DictReader(open("gaps_R.csv"))}
bad = 0; worst = {}
for k, x in ref.items():
    e = abs(eng[k]-x)/max(1, abs(x)); c = k.split("|")[0] + (" " + k.split("|")[1] if "Z03" in k else ""); worst[c] = max(worst.get(c, 0), e); bad += not e <= 1e-6
    if not e <= 1e-6: print("DIFFERS", k, "metafor", eng[k], "independent", x)
loo = list(csv.DictReader(open(sys.argv[1] + "/results/leave_one_out.csv")))
le = max(max(abs(eng[f"LOO|{i+1}|b"]-float(r["logRR"])), abs(eng[f"LOO|{i+1}|tau2"]-float(r["tau2"])), abs(eng[f"LOO|{i+1}|lo"]-float(r["lower"]))) for i, r in enumerate(loo))
print(len(ref), "values,", bad, "outside 1e-6; largest relative differences", worst, "; leave-one-out largest difference", le)
for k in eng:
    if k.startswith(("I2", "EDGE")) or (k.startswith("MH|Z0") and k.endswith(("|k", "|k.yi", "RR|drop|b", "RR|keep|b", "RR|drop|se", "RR|keep|se"))): print(k, eng[k])
json.dump(ref, open("gaps_reference.json", "w"), indent=1)
