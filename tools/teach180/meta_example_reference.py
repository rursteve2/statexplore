"""Reference values of the worked example ex.META01 without StatExplore and without R.

Reads the pinned table of invented studies, solves the REML score equation, applies the modified Knapp-Hartung interval
and the prediction interval with k - 2 degrees of freedom. Run from the repository root (needs scipy):
    python tools/teach180/meta_example_reference.py
Writes tests/fixtures/v180/teach/examples_expected_v180.json."""
import csv
import json
import math
from pathlib import Path

from scipy import optimize, stats

base = Path("tests/fixtures/v180/teach")
rows = list(csv.DictReader((base / "ds.meta_training_restraint.csv").open(encoding="utf-8")))
y, v = [], []
for r in rows:
    a, n1, c, n2 = (float(r[k]) for k in ("event_T", "total_T", "event_C", "total_C"))
    y.append(math.log(a / n1) - math.log(c / n2))
    v.append(1 / a - 1 / n1 + 1 / c - 1 / n2)
k = len(y)


def mean(t):
    w = [1 / (x + t) for x in v]
    return w, math.fsum(a * b for a, b in zip(w, y)) / math.fsum(w)


def score(t):
    w, m = mean(t)
    s = math.fsum(w)
    return math.fsum(a * a * (b - m) ** 2 for a, b in zip(w, y)) - s + math.fsum(a * a for a in w) / s


tau2 = optimize.brentq(score, 0, 10, xtol=1e-16, rtol=1e-15) if score(0) > 0 else 0.0
w, m = mean(tau2)
factor = math.fsum(a * (b - m) ** 2 for a, b in zip(w, y)) / (k - 1)
se = math.sqrt(max(1.0, factor) / math.fsum(w))
h = stats.t.ppf(0.975, k - 1) * se
p = stats.t.ppf(0.975, k - 2) * math.sqrt(tau2 + se * se)
w0, m0 = mean(0.0)
q = math.fsum(a * (b - m0) ** 2 for a, b in zip(w0, y))
out = {"ex.META01": {"k": k, "estimate": math.exp(m), "ci_low": math.exp(m - h), "ci_high": math.exp(m + h),
                     "p": 2 * stats.t.sf(abs(m / se), k - 1), "pi_low": math.exp(m - p), "pi_high": math.exp(m + p),
                     "Q": q, "I2": 100 * max(0.0, 1 - (k - 1) / q), "tau2": tau2}}
(base / "examples_expected_v180.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
print(json.dumps(out, indent=1))
