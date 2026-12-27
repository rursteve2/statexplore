"""Numbers and positions of forest and funnel plots, calculated without a drawing library (check MA-027).

Usage: python make_plot_reference.py <tests/fixtures/v180>
"""
from decimal import ROUND_HALF_EVEN

import core
import make_reference as m
from hp import D, ZERO, z_crit

m.FILES = ("hp.py", "core.py", "make_reference.py", "make_plot_reference.py")


def show(x, places=2):
    q = D(1).scaleb(-places)
    r = x.quantize(q, ROUND_HALF_EVEN)
    if abs(abs(x - r) - q / 2) < D("1e-9"):
        raise SystemExit(f"{x} is a rounding tie, choose another example")
    return str(r) if r else str(abs(r))


def plot(file, measure, method, lo, hi, clip):
    ratio = m.MEASURES[measure]
    info, y, v, _ = m.dataset(file, measure)
    p = core.pool(y, v, method, "95", ratio)
    inf = p["normal" if method == "CE" else "modified_kh"]
    back = (lambda x: x.exp()) if ratio else (lambda x: x)
    g = (lambda x: D(x).ln()) if ratio else D

    def pos(x, a, b):                                       # x on the analysis scale
        return (x - g(a)) / (g(b) - g(a))
    top = max(p["weights"])
    rows = []
    for s, yi, vi, w in zip(info["included"], y, v, p["weights"]):
        se = vi.sqrt()
        l, u = yi - z_crit("95") * se, yi + z_crit("95") * se
        rows.append({"study": s, "estimate": back(yi), "lower": back(l), "upper": back(u), "weight_percent": 100 * w,
                     "text": f"{show(back(yi))} [{show(back(l))}, {show(back(u))}]", "weight_text": show(100 * w, 1) + "%",
                     "x": pos(yi, lo, hi), "x_lower": pos(l, lo, hi), "x_upper": pos(u, lo, hi), "square_side_relative": (w / top).sqrt(),
                     "funnel_x": yi, "funnel_y": se,
                     "clipped": {"axis": [float(clip[0]), float(clip[1])], "left": l < g(clip[0]), "right": u > g(clip[1])}})
    a, b, c = p["estimate"], inf["ci_lower"], inf["ci_upper"]
    out = {"axis": [float(lo), float(hi)], "axis_scale": "log" if ratio else "linear", "null_x": pos(ZERO, lo, hi), "studies": rows,
           "diamond": {"text": f"{show(back(a))} [{show(back(b))}, {show(back(c))}]", "x_lower": pos(b, lo, hi), "x": pos(a, lo, hi), "x_upper": pos(c, lo, hi)},
           "funnel": {"center": a, "limits": "center +/- z x se, without tau2", "limit_at_largest_se": {"se": max(r["funnel_y"] for r in rows),
                      "left": a - z_crit("95") * max(r["funnel_y"] for r in rows), "right": a + z_crit("95") * max(r["funnel_y"] for r in rows)}}}
    if "prediction_lower" in inf:
        l, u = inf["prediction_lower"], inf["prediction_upper"]
        out["prediction_bar"] = {"text": f"[{show(back(l))}, {show(back(u))}]", "x_lower": pos(l, lo, hi), "x_upper": pos(u, lo, hi)}
    else:
        out["prediction_bar"] = {"absent": inf["prediction"]}
    out["summary_text"] = {"I2_Q": show(p["I2_Q"], 1) + "%", "tau2": show(p["tau2"], 4), "k": p["k"]}
    return out


m.write("forest_funnel", "Positions are fractions of the axis width, 0 = left end, 1 = right end, for the axis given in 'axis'. For a ratio the fraction is "
        "calculated on the log scale. Square area is proportional to the weight. clipped = which interval ends lie outside a second, narrower axis.", {
            "restraints|RR|REML": plot("restraints", "RR", "REML", "0.1", "3", ("0.25", "1.7")),
            "restraints|RR|CE": plot("restraints", "RR", "CE", "0.1", "3", ("0.25", "1.7")),
            "restraints|OR|REML": plot("restraints", "OR", "REML", "0.1", "4", ("0.25", "2")),
            "restraints|RD|REML": plot("restraints", "RD", "REML", "-0.4", "0.2", ("-0.2", "0.1")),
            "continuous|MD|REML": plot("continuous", "MD", "REML", "-8", "5", ("-4", "1")),
            "Z24|RR|REML": plot("Z24", "RR", "REML", "0.33333333333333333333", "10", ("0.6", "4"))})
