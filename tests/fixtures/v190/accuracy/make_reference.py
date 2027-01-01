"""Independent reference values for diagnostic accuracy. numpy/scipy only; see README.md.

python make_reference.py               use the stored CSVs, write expected.json
python make_reference.py --regenerate  also rebuild the synthetic CSVs (boot_indices.csv too) from the seed
Environment variable RSCRIPT (path of Rscript) switches the pROC comparison on; without it the block
second_opinion_pROC of the existing expected.json is kept.
"""
import csv, json, os, subprocess, sys, tempfile
from fractions import Fraction
from pathlib import Path
import numpy as np
from scipy import optimize, special, stats

HERE = Path(__file__).resolve().parent
Z = float(stats.norm.ppf(0.975))
SEED = 19103
PREV = [0.01, 0.10, 0.35]
CHECKS = {}


def check(name, error, tol):
    error = float(error)
    CHECKS[name] = {"error": error, "tolerance": tol, "pass": bool(error <= tol)}


def write_csv(name, header, rows):
    with open(HERE / name, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def read_csv(name):
    with open(HERE / name, newline="") as fh: rows = list(csv.DictReader(fh))
    def num(s):
        try: return float(s) if s != "" else np.nan
        except ValueError: return s
    return {k: np.array([num(r[k]) for r in rows]) for k in rows[0]}


def pvalue(z): return float(special.erfc(abs(z) / np.sqrt(2)))


# ---------------------------------------------------------------- data
def generate():
    rng = np.random.default_rng(SEED)
    n = 200
    ref = (rng.random(n) < 0.35).astype(int)
    e = rng.multivariate_normal([0, 0], [[1, .6], [.6, 1]], n)
    a = np.clip(np.round(10 + 3.0 * ref + 3 * e[:, 0]), 0, 20).astype(int)
    b = np.round(50 + 6.0 * ref + 10 * e[:, 1]).astype(int)
    idx = rng.permutation(n)
    mr, ma, mb = set(idx[:5]), set(idx[5:12]), set(idx[10:18])       # two people miss both scores
    write_csv("roc200.csv", ["id", "reference", "scoreA", "scoreB"],
              [(i + 1, "" if i in mr else ref[i], "" if i in ma else a[i], "" if i in mb else b[i]) for i in range(n)])
    rows, i = [], 0
    for sample, m0, m1, shift in (("S1", 52, 38, 1.5), ("S2", 70, 40, 0.8)):
        for c, m in ((1, m1), (0, m0)):
            for v in np.round(5 + 2 * (shift * c + rng.normal(size=m)), 1):
                i += 1; rows.append((i, sample, c, v))
    write_csv("unpaired.csv", ["id", "sample", "reference", "score"], rows)
    small = lambda name, cases, controls: write_csv(name, ["id", "reference", "score"],
        [(i + 1, c, s) for i, (c, s) in enumerate([(1, s) for s in cases] + [(0, s) for s in controls])])
    small("youden_tie.csv", [2, 3, 4, 5, 5, 5, 5, 8, 8, 9], [1, 1, 2, 3, 4, 4, 5, 6, 6, 7])
    small("edge_no_cases.csv", [], [1, 2, 3, 4, 5])
    small("edge_one_case.csv", [4], [1, 2, 3, 4, 5])
    small("edge_perfect.csv", [6, 7, 8, 9], [1, 2, 3, 4, 5])
    small("edge_constant.csv", [3, 3, 3, 3], [3, 3, 3, 3, 3])
    d = read_csv("roc200.csv")
    ok = ~(np.isnan(d["reference"]) | np.isnan(d["scoreA"]) | np.isnan(d["scoreB"]))
    c1, c0 = np.flatnonzero(ok & (d["reference"] == 1)) + 1, np.flatnonzero(ok & (d["reference"] == 0)) + 1
    R = [[k + 1, *rng.choice(c1, len(c1)), *rng.choice(c0, len(c0))] for k in range(20)]
    write_csv("boot_indices.csv", ["resample"] + [f"case{j+1}" for j in range(len(c1))] + [f"control{j+1}" for j in range(len(c0))], R)


# ---------------------------------------------------------------- 2x2 quantities
def wilson(x, n):
    if n == 0: return dict(numerator=int(x), denominator=0, estimate=None, lower=None, upper=None)
    p = x / n; d = 1 + Z * Z / n
    c, h = (p + Z * Z / (2 * n)) / d, Z / d * np.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return dict(numerator=int(x), denominator=int(n), estimate=p, lower=0.0 if x == 0 else float(c - h), upper=1.0 if x == n else float(c + h))


def ratio(num, den, terms):
    """num/den as exact integers; terms are the signed reciprocals of the log-scale variance."""
    if num == 0 and den == 0: return dict(estimate=None, state="undefined 0/0", var_log=None, lower=None, upper=None)
    if den == 0: return dict(estimate="inf", state="infinite", var_log=None, lower=None, upper=None)
    if num == 0: return dict(estimate=0.0, state="zero", var_log=None, lower=None, upper=None)
    v = float(sum(Fraction(s, c) for s, c in terms)); e = num / den
    if v == 0: return dict(estimate=e, state="finite, degenerate (every person on one side of the cutoff)", var_log=0.0, lower=None, upper=None)
    return dict(estimate=e, state="finite", var_log=v, se_log=float(np.sqrt(v)), lower=float(e * np.exp(-Z * np.sqrt(v))), upper=float(e * np.exp(Z * np.sqrt(v))))


def table(TP, FN, FP, TN):
    TP, FN, FP, TN = map(int, (TP, FN, FP, TN)); n1, n0 = TP + FN, FP + TN
    r = dict(TP=TP, FN=FN, FP=FP, TN=TN, n=n1 + n0, sample_prevalence=n1 / (n1 + n0),
             sensitivity=wilson(TP, n1), specificity=wilson(TN, n0), ppv=wilson(TP, TP + FP), npv=wilson(TN, TN + FN), accuracy=wilson(TP + TN, n1 + n0))
    und = dict(estimate=None, state="undefined (a reference class is empty)", var_log=None, lower=None, upper=None)
    if n1 and n0:
        r["lr_positive"] = ratio(TP * n0, FP * n1, [(1, TP or 1), (-1, n1), (1, FP or 1), (-1, n0)])
        r["lr_negative"] = ratio(FN * n0, TN * n1, [(1, FN or 1), (-1, n1), (1, TN or 1), (-1, n0)])
        r["diagnostic_odds_ratio"] = ratio(TP * TN, FP * FN, [(1, c or 1) for c in (TP, FN, FP, TN)])
    else:
        r["lr_positive"] = r["lr_negative"] = r["diagnostic_odds_ratio"] = und
    r["at_prevalence"] = {}
    for pi in PREV:
        out = {}
        for key, lr, odds, sign in (("ppv", r["lr_positive"], pi / (1 - pi), 1), ("npv", r["lr_negative"], (1 - pi) / pi, -1)):
            e = lr["estimate"]
            if e is None: out[key] = dict(estimate=None, lower=None, upper=None); continue
            if e == "inf" or e == 0.0:
                out[key] = dict(estimate=1.0 if (e == "inf") == (sign == 1) else 0.0, lower=None, upper=None); continue
            o = odds * e ** sign; L = np.log(o); v = lr["var_log"]
            s = np.sqrt(v)
            out[key] = dict(estimate=o / (1 + o), se_logit=float(s) if v else None,
                            lower=float(special.expit(L - Z * s)) if v else None, upper=float(special.expit(L + Z * s)) if v else None)
        r["at_prevalence"][str(pi)] = out
    return r


def check_table(tag, r):
    """Second derivations: Wilson limits as roots, variances by numerical delta method, Bayes by counting."""
    err = 0                            # q = p is a spurious root when p is 0 or 1, so the bracket stops short of p
    for k in ("sensitivity", "specificity", "ppv", "npv", "accuracy"):
        w = r[k]
        if not w["denominator"]: continue
        x, n, p = w["numerator"], w["denominator"], w["estimate"]
        f = lambda q: n * (p - q) ** 2 - Z * Z * q * (1 - q)
        if x > 0: err = max(err, abs(optimize.brentq(f, 1e-12, p - 1e-9, xtol=1e-15) - w["lower"]))
        if x < n: err = max(err, abs(optimize.brentq(f, p + 1e-9, 1 - 1e-12, xtol=1e-15) - w["upper"]))
    check(f"{tag}: Wilson limits solve |p-q| = z sqrt(q(1-q)/n)", err, 1e-12)
    n1, n0 = r["TP"] + r["FN"], r["FP"] + r["TN"]
    if min(r["TP"], r["FN"], r["FP"], r["TN"]) == 0: return
    se, sp = r["TP"] / n1, r["TN"] / n0
    def delta(f):
        h = 1e-6
        a, b = (f(se + h, sp) - f(se - h, sp)) / (2 * h), (f(se, sp + h) - f(se, sp - h)) / (2 * h)
        return a * a * se * (1 - se) / n1 + b * b * sp * (1 - sp) / n0
    lg = special.logit
    E = [abs(delta(lambda s, c: np.log(s / (1 - c))) / r["lr_positive"]["var_log"] - 1),
         abs(delta(lambda s, c: np.log((1 - s) / c)) / r["lr_negative"]["var_log"] - 1),
         abs(delta(lambda s, c: lg(s) + lg(c)) / r["diagnostic_odds_ratio"]["var_log"] - 1)]
    for pi in PREV:
        P = lambda s, c: pi * s / (pi * s + (1 - pi) * (1 - c)); N = lambda s, c: (1 - pi) * c / ((1 - pi) * c + pi * (1 - s))
        a = r["at_prevalence"][str(pi)]
        E += [abs(P(se, sp) - a["ppv"]["estimate"]), abs(N(se, sp) - a["npv"]["estimate"]),
              abs(delta(lambda s, c: lg(P(s, c))) / a["ppv"]["se_logit"] ** 2 - 1), abs(delta(lambda s, c: lg(N(s, c))) / a["npv"]["se_logit"] ** 2 - 1)]
    check(f"{tag}: ratio and predictive-value variances vs numerical delta method (relative)", max(E), 1e-7)


def cut(ref, s, c, direction="ge"):
    pos = s >= c if direction == "ge" else s <= c
    return int((pos & (ref == 1)).sum()), int((~pos & (ref == 1)).sum()), int((pos & (ref == 0)).sum()), int((~pos & (ref == 0)).sum())


# ---------------------------------------------------------------- ROC and DeLong
def placements(x, y):
    """psi(x, y) = 1 if case > control, 1/2 if equal; row means V10, column means V01 via midranks."""
    m, n = len(x), len(y)
    rx, ry, ra = stats.rankdata(x), stats.rankdata(y), stats.rankdata(np.r_[x, y])
    return (ra[:m] - rx) / n, 1 - (ra[m:] - ry) / m


def brute_auc(x, y):
    return float(Fraction(sum((2 if a > b else 1 if a == b else 0) for a in x for b in y), 2 * len(x) * len(y)))


def roc(ref, s, direction):
    """All points, from 'nobody positive' (threshold null) to 'everybody positive'."""
    t = np.unique(s); t = t[::-1] if direction == "ge" else t
    n1, n0 = int((ref == 1).sum()), int((ref == 0).sum())
    pts = [dict(threshold=None, TP=0, FN=n1, FP=0, TN=n0)] + [dict(zip(("threshold", "TP", "FN", "FP", "TN"), (float(c), *cut(ref, s, c, direction)))) for c in t]
    for p in pts:
        p["sensitivity"] = p["TP"] / n1 if n1 else None; p["specificity"] = p["TN"] / n0 if n0 else None
        p["youden"] = float(Fraction(p["TP"], n1) - Fraction(p["FP"], n0)) if n1 and n0 else None
    return pts, n1, n0


def youden(pts, n1, n0):
    c = [p for p in pts if p["threshold"] is not None]
    J = [Fraction(p["TP"], n1) - Fraction(p["FP"], n0) for p in c]
    return dict(maximum=float(max(J)), cutoffs=[c[i]["threshold"] for i in range(len(c)) if J[i] == max(J)],
                points=[dict(threshold=c[i]["threshold"], sensitivity=c[i]["sensitivity"], specificity=c[i]["specificity"]) for i in range(len(c)) if J[i] == max(J)])


def auc_block(tag, ref, s, higher=True):
    """DeLong for one score. higher=False: low scores indicate a case."""
    x, y = s[ref == 1], s[ref == 0]
    if not higher: x, y = -x, -y
    m, n = len(x), len(y)
    r = dict(n_cases=m, n_controls=n)
    if m == 0 or n == 0: return dict(r, auc=None, state="AUC undefined: a reference class is empty")
    V10, V01 = placements(x, y); A = float(V10.mean())
    wins = sum(int((a > y).sum()) for a in x); ties = sum(int((a == y).sum()) for a in x)
    r.update(auc=A, pairs=m * n, case_higher=wins, tied=ties, auc_ties_count_0=wins / (m * n), auc_ties_count_1=(wins + ties) / (m * n))
    check(f"{tag}: AUC equals brute-force pair counting", abs(A - brute_auc(x, y)), 1e-14)
    pts, *_ = roc(ref, s, "ge" if higher else "le")
    tp, fp = np.array([p["TP"] for p in pts]) / m, np.array([p["FP"] for p in pts]) / n
    check(f"{tag}: AUC equals the trapezoid area", abs(np.sum(np.diff(fp) * (tp[1:] + tp[:-1]) / 2) - A), 1e-13)
    none = dict(variance=None, se=None, wald=None, wald_clipped=None, logit_se=None, logit=None)
    if m < 2 or n < 2: return dict(r, **none, state="variance undefined: a class has one person (divisor m-1 = 0)")
    S10, S01 = float(V10.var(ddof=1)), float(V01.var(ddof=1)); v = S10 / m + S01 / n
    # second derivation: two-sample delete-one jackknife with recounted AUCs
    jx = np.array([brute_auc(np.delete(x, i), y) for i in range(m)]) if m * n < 2000 else np.array([(np.delete(x, i)[:, None] > y).mean() + .5 * (np.delete(x, i)[:, None] == y).mean() for i in range(m)])
    jy = np.array([(x[:, None] > np.delete(y, j)).mean() + .5 * (x[:, None] == np.delete(y, j)).mean() for j in range(n)])
    vj = (m - 1) / m * ((jx - jx.mean())**2).sum() + (n - 1) / n * ((jy - jy.mean())**2).sum()
    check(f"{tag}: DeLong variance equals the two-sample delete-one jackknife", abs(v - vj), 1e-14)
    r.update(S10=S10, S01=S01, variance=v)
    if v == 0:
        return dict(r, **{**none, "variance": 0.0, "se": 0.0}, state="degenerate: DeLong variance is 0; withhold interval and test")
    se = float(np.sqrt(v)); L = float(special.logit(A)); sl = se / (A * (1 - A)); lo, hi = A - Z * se, A + Z * se
    return dict(r, se=se, wald=[lo, hi], wald_clipped=[max(lo, 0.0), min(hi, 1.0)], logit_se=sl,
                logit=[float(special.expit(L - Z * sl)), float(special.expit(L + Z * sl))], state="regular")


def paired(tag, ref, a, b):
    c = ref == 1
    xa, ya, xb, yb = a[c], a[~c], b[c], b[~c]; m, n = len(xa), len(ya)
    A10, A01 = placements(xa, ya); B10, B01 = placements(xb, yb)
    cov = float(np.cov(A10, B10)[0, 1] / m + np.cov(A01, B01)[0, 1] / n)
    va, vb = float(A10.var(ddof=1) / m + A01.var(ddof=1) / n), float(B10.var(ddof=1) / m + B01.var(ddof=1) / n)
    d = float(A10.mean() - B10.mean()); D10, D01 = A10 - B10, A01 - B01
    vd = float(D10.var(ddof=1) / m + D01.var(ddof=1) / n)           # variance of the difference directly
    check(f"{tag}: var(A)+var(B)-2cov equals the variance of differenced placements", abs(va + vb - 2 * cov - vd), 1e-15)
    psi = lambda x, y: (x[:, None] > y) + .5 * (x[:, None] == y)
    D = psi(xa, ya) - psi(xb, yb)
    jx = np.array([np.delete(D, i, 0).mean() for i in range(m)]); jy = np.array([np.delete(D, j, 1).mean() for j in range(n)])
    check(f"{tag}: variance of the difference equals the jackknife", abs((m - 1) / m * ((jx - jx.mean())**2).sum() + (n - 1) / n * ((jy - jy.mean())**2).sum() - vd), 1e-14)
    r = dict(n_cases=m, n_controls=n, auc_A=float(A10.mean()), auc_B=float(B10.mean()), variance_A=va, variance_B=vb, covariance=cov,
             correlation=cov / np.sqrt(va * vb) if va * vb > 0 else None, difference=d, variance_difference=vd)
    if vd == 0: return dict(r, se=0.0, z=None, p=None, lower=None, upper=None, state="degenerate: the difference has variance 0; no test")
    se = np.sqrt(vd)
    return dict(r, se=float(se), z=float(d / se), p=pvalue(d / se), lower=float(d - Z * se), upper=float(d + Z * se), state="regular")


# ---------------------------------------------------------------- pROC
RCODE = r'''
suppressPackageStartupMessages(library(pROC))
a <- commandArgs(TRUE); setwd(a[1]); out <- a[2]; L <- character()
put <- function(k, v) L <<- c(L, paste(k, sprintf("%.17g", as.numeric(v)), sep=","))
R <- function(r, s, dir="<") roc(r, s, levels=c(0,1), direction=dir, quiet=TRUE)
one <- function(tag, o) { put(paste0(tag, "|auc"), auc(o)); put(paste0(tag, "|variance"), var(o, method="delong"))
  ci <- ci.auc(o, method="delong"); put(paste0(tag, "|clipped_lower"), ci[1]); put(paste0(tag, "|clipped_upper"), ci[3])
  put(paste0(tag, "|youden_max"), max(o$sensitivities + o$specificities - 1)) }
pr <- function(tag, x, y) { t <- roc.test(x, y, method="delong", paired=TRUE)
  put(paste0(tag, "|z"), t$statistic); put(paste0(tag, "|p"), t$p.value); put(paste0(tag, "|lower"), t$conf.int[1]); put(paste0(tag, "|upper"), t$conf.int[2])
  put(paste0(tag, "|covariance"), cov(x, y, method="delong")) }
d <- read.csv("screen.csv"); x <- R(d$reference, d$scoreA); y <- R(d$reference, d$scoreB)
one("screen.A", x); one("screen.B", y); one("screen.A_low", R(d$reference, d$scoreA, ">")); pr("screen.paired", x, y)
d <- read.csv("roc200.csv")
k <- !is.na(d$reference) & !is.na(d$scoreA); one("roc200.A_own", R(d$reference[k], d$scoreA[k]))
k <- !is.na(d$reference) & !is.na(d$scoreB); one("roc200.B_own", R(d$reference[k], d$scoreB[k]))
k <- !is.na(d$reference) & !is.na(d$scoreA) & !is.na(d$scoreB); e <- d[k,]
x <- R(e$reference, e$scoreA); y <- R(e$reference, e$scoreB); one("roc200.A_common", x); one("roc200.B_common", y); pr("roc200.paired", x, y)
B <- as.matrix(read.csv("boot_indices.csv"))[,-1]
for (i in 1:nrow(B)) { q <- d[B[i,],]; put(paste0("boot|", i), auc(R(q$reference, q$scoreA)) - auc(R(q$reference, q$scoreB))) }
u <- read.csv("unpaired.csv"); g <- lapply(c("S1","S2"), function(s) with(u[u$sample==s,], R(reference, score)))
one("unpaired.S1", g[[1]]); one("unpaired.S2", g[[2]])
t <- roc.test(g[[1]], g[[2]], method="delong", paired=FALSE)
put("unpaired.test|z", t$statistic); put("unpaired.test|p_t_distribution", t$p.value); put("unpaired.test|df", t$parameter)
writeLines(c(paste0("version,", packageVersion("pROC")), L), out)
'''


def proc_block(ours, old):
    rs = os.environ.get("RSCRIPT")
    if not rs: return old
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "a.R").write_text(RCODE); o = Path(t) / "o.csv"
        subprocess.run([rs, str(Path(t) / "a.R"), str(HERE), str(o)], check=True)
        lines = [l.split(",") for l in o.read_text().splitlines()]
    vals, worst, only = {}, 0.0, {}
    for k, v in lines[1:]:
        v = float(v)
        if k in ours: vals[k] = {"pROC": v, "ours_minus_pROC": ours[k] - v}; worst = max(worst, abs(ours[k] - v))
        else: only[k] = v
    assert set(ours) <= {k for k, _ in lines[1:]}
    return dict(package="pROC", version=lines[0][1], largest_absolute_difference=worst, values=vals, pROC_only=only,
                note="For two independent curves pROC refers the same statistic to a t distribution with Satterthwaite-type df; the reference p value uses the normal distribution.")


def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)): return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        o = float(o)
        assert np.isfinite(o)
        return o
    return int(o) if isinstance(o, np.integer) else o


def main():
    if "--regenerate" in sys.argv: generate()
    old = None
    if (HERE / "expected.json").exists(): old = json.loads((HERE / "expected.json").read_text()).get("second_opinion_pROC")
    X, ours = {}, {}
    def note(tag, r, y=None):
        ours.update({f"{tag}|auc": r["auc"], f"{tag}|variance": r["variance"], f"{tag}|clipped_lower": r["wald_clipped"][0], f"{tag}|clipped_upper": r["wald_clipped"][1]})
        if y: ours[f"{tag}|youden_max"] = y["maximum"]
    def notep(tag, r): ours.update({f"{tag}|{k}": r[k] for k in ("z", "p", "lower", "upper", "covariance")})
    def score(tag, ref, s, higher=True):
        d = "ge" if higher else "le"; pts, n1, n0 = roc(ref, s, d); y = youden(pts, n1, n0)
        a = auc_block(tag, ref, s, higher); note(tag, a, y)
        return dict(positive_if="score >= threshold" if higher else "score <= threshold", auc=a, youden=y, roc=pts)

    # screen
    d = read_csv("screen.csv"); ref, A, B = d["reference"], d["scoreA"], d["scoreB"]; S = {}
    S["cutoffs"] = {}
    for nm, s in (("scoreA", A), ("scoreB", B)):
        for dr, sym in (("ge", ">="), ("le", "<=")):
            r = table(*cut(ref, s, 6, dr)); S["cutoffs"][f"{nm} {sym} 6"] = r; check_table(f"screen {nm} {sym} 6", r)
    S["scoreA"], S["scoreB"] = score("screen.A", ref, A), score("screen.B", ref, B)
    S["scoreA_low_is_positive"] = score("screen.A_low", ref, A, False)
    check("screen: reversed direction gives 1 - AUC and the same variance", abs(S["scoreA"]["auc"]["auc"] + S["scoreA_low_is_positive"]["auc"]["auc"] - 1)
          + abs(S["scoreA"]["auc"]["variance"] - S["scoreA_low_is_positive"]["auc"]["variance"]), 1e-15)
    S["paired"] = paired("screen.paired", ref, A, B); notep("screen.paired", S["paired"]); X["screen"] = S

    # roc200
    d = read_csv("roc200.csv"); ref, A, B = d["reference"], d["scoreA"], d["scoreB"]
    mr, ma, mb = np.isnan(ref), np.isnan(A), np.isnan(B); ids = d["id"].astype(int); W = {}
    common = ~(mr | ma | mb)
    W["exclusions"] = dict(rows=len(ids), missing_reference_ids=ids[mr], missing_scoreA_ids=ids[ma], missing_scoreB_ids=ids[mb],
                           n_used_scoreA=int((~mr & ~ma).sum()), n_used_scoreB=int((~mr & ~mb).sum()), n_used_paired=int(common.sum()), excluded_from_paired_ids=ids[~common])
    k = ~mr & ~ma; W["scoreA_own_rows"] = score("roc200.A_own", ref[k], A[k])
    W["cutoffs_own_rows"] = {}
    for c, dr, sym in ((12, "ge", ">="), (12, "le", "<=")):
        r = table(*cut(ref[k], A[k], c, dr)); W["cutoffs_own_rows"][f"scoreA {sym} {c}"] = r; check_table(f"roc200 scoreA {sym} {c}", r)
    k = ~mr & ~mb; W["scoreB_own_rows"] = score("roc200.B_own", ref[k], B[k])
    r = table(*cut(ref[k], B[k], 55)); W["cutoffs_own_rows"]["scoreB >= 55"] = r; check_table("roc200 scoreB >= 55", r)
    rc, Ac, Bc = ref[common], A[common], B[common]
    W["scoreA_common_rows"], W["scoreB_common_rows"] = score("roc200.A_common", rc, Ac), score("roc200.B_common", rc, Bc)
    W["paired"] = paired("roc200.paired", rc, Ac, Bc); notep("roc200.paired", W["paired"])
    # stored bootstrap
    with open(HERE / "boot_indices.csv", newline="") as fh: M = np.array([[int(v) for v in r] for r in list(csv.reader(fh))[1:]])[:, 1:] - 1
    n1 = int((rc == 1).sum())
    assert common[M].all() and (ref[M[:, :n1]] == 1).all() and (ref[M[:, n1:]] == 0).all()
    dif, bf = [], []
    for row in M:
        r_, a_, b_ = ref[row], A[row], B[row]; c = r_ == 1
        dif.append(float(placements(a_[c], a_[~c])[0].mean() - placements(b_[c], b_[~c])[0].mean())); bf.append(brute_auc(a_[c], a_[~c]) - brute_auc(b_[c], b_[~c]))
    check("bootstrap: AUC differences equal brute-force pair counting", np.abs(np.array(dif) - bf).max(), 1e-14)
    for i, v in enumerate(dif): ours[f"boot|{i+1}"] = v
    W["bootstrap"] = dict(index_base=1, resamples=len(dif), n_cases=n1, n_controls=M.shape[1] - n1, failures=0, auc_differences=dif, mean=float(np.mean(dif)), sd_ddof1=float(np.std(dif, ddof=1)))
    X["roc200"] = W

    # independent
    d = read_csv("unpaired.csv"); U = {}
    for s in ("S1", "S2"):
        k = d["sample"] == s; U[s] = score(f"unpaired.{s}", d["reference"][k], d["score"][k])
    a, b = U["S1"]["auc"], U["S2"]["auc"]; dd = a["auc"] - b["auc"]; se = float(np.sqrt(a["variance"] + b["variance"]))
    U["comparison"] = dict(difference=dd, se=se, z=dd / se, p=pvalue(dd / se), lower=dd - Z * se, upper=dd + Z * se, covariance=0.0, distribution="normal")
    ours["unpaired.test|z"] = dd / se; X["unpaired"] = U

    # Youden ties
    d = read_csv("youden_tie.csv"); pts, n1, n0 = roc(d["reference"], d["score"], "ge"); y = youden(pts, n1, n0)
    fl = [p["sensitivity"] + p["specificity"] - 1 for p in pts[1:]]
    X["youden_tie"] = dict(positive_if="score >= threshold", youden=y, roc=pts, cutoffs_found_by_naive_floating_point=[p["threshold"] for p, v in zip(pts[1:], fl) if v == max(fl)])
    check("youden_tie: at least two maximising cutoffs (2 - count)", 2 - len(y["cutoffs"]), 0)

    # edges
    E = {}
    verdict = {"no_cases": "No case: sensitivity, LR, DOR, ROC and AUC undefined; specificity still exists.",
               "one_case": "AUC exists; the DeLong variance does not (divisor m-1 = 0). No interval or test.",
               "perfect": "AUC 1 with DeLong variance 0. Interval [1, 1] must not be shown as certainty; logit interval undefined. Any comparison with it is flagged.",
               "constant": "AUC 0.5 because every pair is tied; variance 0. The score carries no information; no interval or test."}
    for nm, v in verdict.items():
        d = read_csv(f"edge_{nm}.csv"); r, s = d["reference"], d["score"]
        pts, n1, n0 = roc(r, s, "ge"); c = {"no_cases": 3, "one_case": 4, "perfect": 6, "constant": 3}[nm]
        t = table(*cut(r, s, c)); check_table(f"edge {nm}", t)
        E[nm] = dict(verdict=v, auc=auc_block(f"edge {nm}", r, s), roc=pts if n1 and n0 else None, youden=youden(pts, n1, n0) if n1 and n0 else None, **{f"table_score_ge_{c}": t})
    d = read_csv("screen.csv"); E["identical_scores"] = dict(verdict="Same ranking twice: difference 0, variance 0, z undefined (not p = 1).", paired=paired("edge identical", d["reference"], d["scoreA"], d["scoreA"] * 2))
    d = read_csv("edge_perfect.csv"); E["perfect_vs_reversed"] = dict(verdict="Two perfect curves in opposite order: difference 1, variance 0, no test.", paired=paired("edge perfect vs reversed", d["reference"], d["score"], -d["score"]))
    E["zero_cells"] = {}
    for nm, c in {"FP=0": (5, 3, 0, 8), "TP=0": (0, 8, 2, 6), "FN=0": (8, 0, 2, 6), "TN=0": (5, 3, 8, 0), "TP=0 and FP=0 (nobody positive)": (0, 8, 0, 8),
                  "FN=0 and TN=0 (everybody positive)": (8, 0, 8, 0), "FP=0 and FN=0 (perfect)": (8, 0, 0, 8), "TP=0 and TN=0 (always wrong)": (0, 8, 8, 0)}.items():
        E["zero_cells"][nm] = table(*c); check_table(f"zero cells {nm}", E["zero_cells"][nm])
    X["edges"] = E

    # handoff targets
    with open(HERE / "targets.csv", newline="") as fh: T = {r["key"]: (float(r["expected"]), float(r["absolute_tolerance"])) for r in csv.DictReader(fh)}
    t = S["cutoffs"]["scoreA >= 6"]
    for k, v in dict(aucA=S["scoreA"]["auc"]["auc"], aucB=S["scoreB"]["auc"]["auc"], paired_z=S["paired"]["z"], TP=t["TP"], FN=t["FN"], FP=t["FP"], TN=t["TN"],
                     sens=t["sensitivity"]["estimate"], spec=t["specificity"]["estimate"], LRpos=t["lr_positive"]["estimate"], LRneg=t["lr_negative"]["estimate"],
                     PPV10=t["at_prevalence"]["0.1"]["ppv"]["estimate"], NPV10=t["at_prevalence"]["0.1"]["npv"]["estimate"]).items():
        check(f"target {k}", abs(v - T[k][0]), T[k][1])
    # hand arithmetic for score A >= 6: 5/8, 6/8, 5/7, 6/9, 11/16, LR+ 2.5, LR- 0.5, DOR 5; var log LR+ = 1/5-1/8+1/2-1/8
    hand = [(t["ppv"]["estimate"], 5 / 7), (t["npv"]["estimate"], 2 / 3), (t["accuracy"]["estimate"], 11 / 16), (t["diagnostic_odds_ratio"]["estimate"], 5),
            (t["lr_positive"]["var_log"], 0.45), (t["lr_negative"]["var_log"], 1/3 - 1/8 + 1/6 - 1/8), (t["diagnostic_odds_ratio"]["var_log"], 1.2),
            (S["scoreA"]["auc"]["auc"], 46.5 / 64), (S["scoreB"]["auc"]["auc"], 36.5 / 64)]
    check("screen: hand arithmetic", max(abs(a - b) for a, b in hand), 1e-15)
    out = {"_about": dict(seed=SEED, z975=Z, positive_class=1, prevalences=PREV, null="undefined or withheld", infinite='"inf"'), **X,
           "second_opinion_pROC": proc_block(ours, old), "_self_checks": dict(all_pass=all(v["pass"] for v in CHECKS.values()), checks=CHECKS)}
    (HERE / "expected.json").write_text(json.dumps(clean(out), indent=1, allow_nan=False) + "\n", newline="\n")
    print("checks", len(CHECKS), "failed", [(k, v) for k, v in CHECKS.items() if not v["pass"]])


if __name__ == "__main__":
    main()
