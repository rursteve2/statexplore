"""Compare references with the metafor values: python compare.py <tests/fixtures/v180> <metafor tsv>. Writes nothing."""
import csv
import json
import math
import sys
from pathlib import Path

REF = Path(sys.argv[1]) / "reference"
DOC = {n: json.loads((REF / f"{n}.json").read_text())["cases"] for n in ("pools", "leave_one_out", "mantel_haenszel", "moderators", "egger", "tails", "effects")}


def ref(key):
    name, rest = key.split("/", 1)
    parts = rest.split("/")
    x = DOC[name]
    for i, p in enumerate(parts):
        if name == "effects" and i == 1:
            x = next(r for r in x if r["study"] == p)
        elif p.startswith("coef") and p[4:].isdigit():
            x = list(x["coefficients"].values())[int(p[4:]) - 1]
        elif p == "loglik":
            return max(q["restricted_loglik"] for q in x["likelihood_peaks"])
        elif isinstance(x, list):
            x = x[int(p) - 1]
        else:
            x = x.get(p) if isinstance(x, dict) else None
        if x is None:
            return None
    return float(x)


n, groups, bad, noref = 0, {}, [], []
for r in csv.DictReader(open(sys.argv[2]), delimiter="\t"):
    k, v = r["key"], float(r["value"]) if r["value"] not in ("NA", "NaN", "Inf", "-Inf") else math.nan
    x = ref(k)
    if x is None:
        noref.append((k, v))
        continue
    leaf = k.rsplit("/", 1)[1]
    # small probabilities relative (log scale); direct algebra 1e-10 absolute; fitted values 1e-6 x max(1, |reference|)
    if leaf in ("p", "p_Q") and 0 < x < 1e-6:
        e, tol, g = abs(math.log(v) - math.log(x)) if v > 0 else math.inf, 1e-6, "small p, log scale"
    elif k.startswith(("mantel", "effects")):
        e, tol, g = abs(v - x), 1e-10, k.split("/")[0]
    else:
        e, tol, g = abs(v - x) / max(1, abs(x)), 1e-6, k.split("/")[0]
    n += 1
    c, w, wk = groups.get(g, (0, 0, ""))
    groups[g] = (c + 1, *((e, k) if e >= w else (w, wk)))
    if not e <= tol:
        bad.append((k, x, v, e))
print(n, "values compared,", len(bad), "outside tolerance")
for g, (c, w, k) in groups.items():
    print(f"  {g}: {c} values, largest difference {w:.2e} at {k}")
for b in bad:
    print("OUTSIDE", b[0], "reference", b[1], "metafor", b[2], "difference", f"{b[3]:.2e}")
print(len(noref), "engine values without a numeric reference (withheld or not estimable):")
for k, v in noref:
    print("  ", k, v)
