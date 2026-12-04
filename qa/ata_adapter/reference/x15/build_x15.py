"""Frozen references of ATA-CONTRACT-1.5.0 (adapter 0.5.0): two independent legs per numeric key, written only when they
agree within the key's class. Nothing here imports StatExplore.

    python reference/x15/build_x15.py <Rscript.exe> <rlib>      (writes reference/x15/ATA_X15_expected.csv)

Leg R:      the accepted R 4.6.2 runtime (cor.test, t.test, p.adjust, qt, hist, lm, glm with the declared control
            epsilon = 1e-11, maxit = 200), values printed with %.17g.
Leg Python: exact rational arithmetic (fractions.Fraction) on the decimal values of the fixtures where the quantity is
            rational (counts, means, OLS coefficients, p.adjust of the R p-values), SciPy for distribution tails and
            quantiles, statsmodels GLM (tol 1e-13) for the Poisson likelihood-ratio statistics.
Identity keys (hypothesis ids, family ids) follow the documented sx-screening/2 rule (EXT-A4-05): the id is a SHA-256
prefix of the canonical JSON (sorted keys, separators ',' ':') of the DECLARED identity written below, never of what an
application run returned.

Classes (abs_tol, rel_tol; |observed - expected| <= abs_tol + rel_tol * |expected|):
  EXACT       0, 0         counts, sizes, identities
  P_TAIL      0, 1e-10     a p-value from a t tail: R's pt is accurate to ~1e-14 relative; the application derives p as
                           exp(log p) from the log tail (error <= |log p| * 2^-52 per rounding, |log p| < 10 here)
  PADJ        0, 1e-9      p.adjust of P_TAIL p-values: products / minima of P_TAIL quantities (m / j <= 4, H_4 < 2.1)
  MEAN        1e-12, 1e-12 a mean / t interval of 3-decimal data (exact mean; one qt quantile, R vs SciPy agree to 1e-15)
  OLS         1e-10, 1e-10 least-squares coefficients of 2-/3-decimal data (exact solution vs R's QR)
  GLM_LR      1e-7, 1e-9   Poisson deviance difference of two IRLS fits under epsilon = 1e-11: each deviance is within
                           ~1e-11 * (|dev| + 0.1) of its limit (|dev| < 400 here, so < 5e-9); 10 x margin on the sum
"""
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
FX = HERE / 'fixtures'
OUT = HERE / 'ATA_X15_expected.csv'
CLASSES = {'EXACT': (0.0, 0.0), 'P_TAIL': (0.0, 1e-10), 'PADJ': (0.0, 1e-9), 'MEAN': (1e-12, 1e-12), 'OLS': (1e-10, 1e-10),
           'GLM_LR': (1e-7, 1e-9)}
METHODS = ('BH', 'BY', 'holm', 'bonferroni')
SCR_PRED = ('x1', 'x2', 'x3', 'g')
# ATA-206: model key -> (R formula, [(test id, reduced R formula)])
AMD = {'combo|x + z + x:z': ('y ~ x * z', [('0.0', 'y ~ x + z'), ('0.1', 'y ~ 1')]),
       'combo|g + x + g:x': ('y ~ x * g', [('1.0', 'y ~ x + g'), ('1.1', 'y ~ 1')]),
       'combo|g + x + z + g:x + g:z + x:z': ('y ~ x + z + g + x:z + x:g + z:g',
                                             [('9.0', 'y ~ x + z + g'), ('9.1', 'y ~ x + z + g + x:g + z:g'),
                                              ('9.2', 'y ~ x + z + g + x:z + z:g'), ('9.3', 'y ~ x + z + g + x:z + x:g'),
                                              ('9.4', 'y ~ 1')])}

R_CODE = r'''
args <- commandArgs(TRUE); fx <- args[1]
o <- function(k, v) cat(sprintf("%s %.17g\n", k, v))
s <- utils::read.csv(file.path(fx, "x15_screening.csv"), colClasses = c(g = "character"))
p <- c()
for (x in c("x1", "x2", "x3")) { cc <- stats::complete.cases(s$y, s[[x]]); o(paste0("scr.n.", x), sum(cc))
  p[x] <- stats::cor.test(s$y[cc], s[[x]][cc])$p.value }
o("scr.n.g", sum(stats::complete.cases(s$y, s$g)))
p["g"] <- stats::t.test(s$y[s$g == "trt"], s$y[s$g == "ctl"], var.equal = FALSE)$p.value
for (k in names(p)) o(paste0("scr.p.", k), p[[k]])
for (m in c("BH", "BY", "holm", "bonferroni")) { a <- stats::p.adjust(p, m, n = 4)
  for (k in names(p)) o(paste0("scr.padj.", m, ".", k), a[[k]]) }
st <- utils::read.csv(file.path(fx, "x15_studio.csv"))
for (c in 1:3) { y <- st$y[st$code == c]; n <- length(y); m <- mean(y); h <- stats::qt(0.975, n - 1) * stats::sd(y) / sqrt(n)
  o(paste0("studio.n.", c), n); o(paste0("studio.mean.", c), m); o(paste0("studio.lo.", c), m - h); o(paste0("studio.hi.", c), m + h)
  o(paste0("studio.qt.", c), stats::qt(0.975, n - 1)) }
hc <- graphics::hist(st$v, breaks = c(0, 1, 2, 3, 4), right = TRUE, include.lowest = TRUE, plot = FALSE)$counts
for (i in 1:4) o(paste0("studio.bin.", i), hc[i])
l <- utils::read.csv(file.path(fx, "x15_lm.csv")); f <- stats::lm(y ~ x, data = l)
o("lm.n", nrow(l)); o("lm.b0", stats::coef(f)[[1]]); o("lm.b1", stats::coef(f)[[2]]); o("lm.sigma2", summary(f)$sigma^2)
o("lm.qt", stats::qt(0.975, stats::df.residual(f)))
cn <- utils::read.csv(file.path(fx, "x15_counts.csv")); cn$g <- factor(cn$g)
dev <- function(fm) stats::deviance(stats::glm(stats::as.formula(fm), family = stats::poisson(), data = cn,
                                               control = stats::glm.control(epsilon = 1e-11, maxit = 200)))
'''


def _rows(name):
    with open(FX / name, newline='', encoding='ascii') as f:
        return list(csv.DictReader(f))


def _q(v):
    return Fraction(v) if v != '' else None


def leg_r(rscript, rlib):
    code = R_CODE
    for key, (full, tests) in AMD.items():
        for tid, red in tests:
            code += f'o("amd.lr.{tid}", dev("{red}") - dev("{full}"))\n'
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / 'x15.R').write_text(code, encoding='utf-8')
        env = dict(os.environ, R_LIBS=str(rlib), R_LIBS_USER=str(rlib), R_LIBS_SITE=str(rlib))
        r = subprocess.run([str(rscript), '--vanilla', str(Path(td) / 'x15.R'), str(FX)], capture_output=True, text=True, env=env)
    if r.returncode:
        raise SystemExit('R leg failed:\n' + r.stderr)
    return {k: float(v) for k, v in (ln.split() for ln in r.stdout.strip().splitlines())}


def padj_exact(p, m, method):
    """p.adjust in exact rational arithmetic (R's definition), p: {key: Fraction}; ties by key order (values equal)."""
    keys = sorted(p, key=lambda k: (p[k], k)); k = len(keys); out = {}
    if method == 'bonferroni':
        return {x: min(Fraction(1), m * p[x]) for x in p}
    if method == 'holm':
        run = Fraction(0)
        for j, x in enumerate(keys, 1):
            run = max(run, (m - j + 1) * p[x]); out[x] = min(Fraction(1), run)
        return out
    q = sum((Fraction(1, h) for h in range(1, m + 1)), Fraction(0)) if method == 'BY' else Fraction(1)
    run = None
    for j in range(k, 0, -1):
        x = keys[j - 1]; v = q * m * p[x] / j
        run = v if run is None else min(run, v); out[x] = min(Fraction(1), run)
    return out


def _digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':'), default=str).encode()).hexdigest()


def declared_identities():
    """EXT-A4-05 identities of the ATA-201 family as DECLARED by the case (outcome y; x1..x3 Pearson; g Welch with
    reference ctl, comparison trt; const refused as constant: pair type and method empty)."""
    base = {'v': 2, 'outcome': 'y', 'outcome_kind': '', 'event': None, 'alternative': 'two.sided', 'rank_scores': None,
            'design': 'independent'}
    out = {x: {**base, 'predictor': x, 'pair_type': 'cont_cont', 'method': 'pearson', 'reference': None, 'comparison': None}
           for x in ('x1', 'x2', 'x3')}
    out['g'] = {**base, 'predictor': 'g', 'pair_type': 'cont_bin', 'method': 'welch', 'reference': 'ctl', 'comparison': 'trt'}
    out['const'] = {**base, 'predictor': 'const', 'pair_type': '', 'method': '', 'reference': None, 'comparison': None}
    return out


def identity_keys():
    ids = {k: 'h2-' + _digest(v)[:20] for k, v in declared_identities().items()}
    order = ['x1', 'x2', 'x3', 'g', 'const']
    fam = {m: 'fam-v2-' + _digest({'v': 2, 'outcome': 'y', 'hypotheses': [ids[k] for k in order], 'adjust': m,
                                   'denominator': 'valid', 'sample': 'per_test', 'alternative': 'two.sided',
                                   'design': 'independent'})[:20] for m in METHODS}
    return ids, fam


def leg_py(r):
    from scipy import stats
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    import pandas as pd

    out = {}
    s = _rows('x15_screening.csv')
    pv = {}
    for x in ('x1', 'x2', 'x3'):
        pr = [(float(a['y']), float(a[x])) for a in s if a['y'] != '' and a[x] != '']
        out[f'scr.n.{x}'] = len(pr)
        pv[x] = stats.pearsonr([a for a, _ in pr], [b for _, b in pr]).pvalue
    out['scr.n.g'] = sum(1 for a in s if a['y'] != '' and a['g'] != '')
    pv['g'] = stats.ttest_ind([float(a['y']) for a in s if a['g'] == 'trt'], [float(a['y']) for a in s if a['g'] == 'ctl'],
                              equal_var=False).pvalue
    for k, v in pv.items():
        out[f'scr.p.{k}'] = float(v)
    rp = {k: Fraction(r[f'scr.p.{k}']) for k in SCR_PRED}      # exact p.adjust OF THE R p-values (arithmetic leg)
    for m in METHODS:
        for k, v in padj_exact(rp, 4, m).items():
            out[f'scr.padj.{m}.{k}'] = float(v)
    st = _rows('x15_studio.csv')
    for c in (1, 2, 3):
        y = [_q(a['y']) for a in st if a['code'] == str(c)]; n = len(y); m = sum(y, Fraction(0)) / n
        var = sum(((v - m) ** 2 for v in y), Fraction(0)) / (n - 1); q = stats.t.ppf(0.975, n - 1)
        h = q * math.sqrt(var) / math.sqrt(n)
        out.update({f'studio.n.{c}': n, f'studio.mean.{c}': float(m), f'studio.lo.{c}': float(m) - h,
                    f'studio.hi.{c}': float(m) + h, f'studio.qt.{c}': float(q)})
    v = [_q(a['v']) for a in st]
    for i in range(1, 5):   # right-closed (i-1, i], the first bin also [0, 1]
        out[f'studio.bin.{i}'] = sum(1 for x in v if (i - 1 < x <= i) or (i == 1 and x == 0))
    l = _rows('x15_lm.csv'); xs = [_q(a['x']) for a in l]; ys = [_q(a['y']) for a in l]; n = len(xs)
    mx, my = sum(xs, Fraction(0)) / n, sum(ys, Fraction(0)) / n
    sxx = sum(((x - mx) ** 2 for x in xs), Fraction(0)); sxy = sum(((x - mx) * (y - my) for x, y in zip(xs, ys)), Fraction(0))
    b1 = sxy / sxx; b0 = my - b1 * mx; rss = sum(((y - b0 - b1 * x) ** 2 for x, y in zip(xs, ys)), Fraction(0))
    out.update({'lm.n': n, 'lm.b0': float(b0), 'lm.b1': float(b1), 'lm.sigma2': float(rss / (n - 2)),
                'lm.qt': float(stats.t.ppf(0.975, n - 2))})
    cn = pd.DataFrame(_rows('x15_counts.csv')).astype({'y': float, 'x': float, 'z': float})
    cn['g'] = cn['g'].astype(str)
    dev = lambda f: smf.glm(f.replace('g', 'C(g)') if 'g' in f.split('~')[1] else f, data=cn,   # noqa: E731
                            family=sm.families.Poisson()).fit(tol=1e-13, maxiter=500).deviance
    for key, (full, tests) in AMD.items():
        for tid, red in tests:
            out[f'amd.lr.{tid}'] = dev(red) - dev(full)
    return out


def klass(k):
    if k.startswith(('scr.n.', 'studio.n.', 'studio.bin.', 'lm.n')):
        return 'EXACT'
    if k.startswith('scr.p.'):
        return 'P_TAIL'
    if k.startswith('scr.padj.'):
        return 'PADJ'
    if k.startswith('studio.'):
        return 'MEAN'
    if k.startswith('lm.'):
        return 'OLS'
    if k.startswith('amd.lr.'):
        return 'GLM_LR'
    raise KeyError(k)


CASE = {'scr': 'ATA-201', 'studio': 'ATA-203', 'lm': 'ATA-204', 'amd': 'ATA-206'}


def build(rscript, rlib, out=OUT):
    r = leg_r(rscript, rlib); py = {k: float(v) for k, v in leg_py(r).items()}
    if set(r) != set(py):
        raise SystemExit(f'legs computed different keys: {sorted(set(r) ^ set(py))}')
    rows, bad = [], []
    for k in sorted(r):
        c = klass(k); at, rt = CLASSES[c]; diff = abs(r[k] - py[k])
        if diff > at + rt * abs(r[k]):
            bad.append(f'{k}: R {r[k]!r} Python {py[k]!r} (class {c})')
        rows.append({'case_id': CASE[k.split('.')[0]], 'key': k, 'expected': repr(r[k]) if c != 'EXACT' else str(int(r[k])),
                     'abs_tol': repr(at), 'rel_tol': repr(rt), 'class': c, 'leg_r': repr(r[k]), 'leg_python': repr(py[k]),
                     'leg_diff': repr(diff)})
    if bad:
        raise SystemExit('the two legs disagree; nothing written:\n' + '\n'.join(bad))
    ids, fam = identity_keys()
    for k, v in ids.items():
        rows.append({'case_id': 'ATA-201', 'key': f'scr.hid.{k}', 'expected': v, 'abs_tol': '0.0', 'rel_tol': '0.0', 'class': 'EXACT',
                     'leg_r': '', 'leg_python': v, 'leg_diff': ''})
    for m, v in fam.items():
        rows.append({'case_id': 'ATA-201', 'key': f'scr.fid.{m}', 'expected': v, 'abs_tol': '0.0', 'rel_tol': '0.0', 'class': 'EXACT',
                     'leg_r': '', 'leg_python': v, 'leg_diff': ''})
    cols = ['case_id', 'key', 'expected', 'abs_tol', 'rel_tol', 'class', 'leg_r', 'leg_python', 'leg_diff']
    body = ','.join(cols) + '\n' + ''.join(','.join(row[c] for c in cols) + '\n' for row in rows)
    Path(out).write_bytes(body.encode('ascii'))
    return rows


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    rows = build(Path(sys.argv[1]), Path(sys.argv[2]))
    worst = {}
    for row in rows:
        if row['leg_diff']:
            worst[row['class']] = max(worst.get(row['class'], 0.0), float(row['leg_diff']))
    print(f'{len(rows)} keys written to {OUT.name}; largest R-vs-Python difference per class: {worst}')
