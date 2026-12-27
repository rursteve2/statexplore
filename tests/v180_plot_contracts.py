"""Hand-made contracts `sx-meta-result/1` for the plot tests (no R). Numbers are plain arithmetic of the test itself, or
come from the stored references."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

FX = Path(__file__).parent / "fixtures" / "v180"
Z = 1.959963984540054
LONG = ("A multicentre cluster-adjusted evaluation of de-escalation training in acute psychiatric wards of the northern "
        "region, second cohort ")


def shown(y, ratio):
    if y is None or not ratio:
        return y
    return math.exp(y) if -700 < y < 700 else None


def study(i, y, se, ratio=True, **kw):
    lo, hi = (y - Z * se, y + Z * se) if y is not None and se else (None, None)
    cells = {"event_t": 10.0 + i, "total_t": 100.0, "event_c": 20.0, "total_c": 101.0}
    d = {"row": i, "label": f"Study {i}", "ids": {}, "raw": {}, "cells": cells, "state": "included", "reason": "",
         "reason_id": "", "yi": y, "vi": se * se if se else None, "se": se, "low": lo, "high": hi,
         "shown": shown(y, ratio), "low_shown": shown(lo, ratio), "high_shown": shown(hi, ratio), "corrected": False,
         "off_center": None, "se_range": None, "moderator": None, "weight": None, "weight_raw": None}
    d.update(kw)
    return d


def no_effect(s, state="included", reason=""):
    s.update({k: None for k in ("yi", "vi", "se", "low", "high", "shown", "low_shown", "high_shown")}, state=state,
             reason=reason)
    return s


def fit(b, lo, hi, ratio=True, k=5, **kw):
    return {"estimate": b, "low": lo, "high": hi, "estimate_shown": shown(b, ratio), "low_shown": shown(lo, ratio),
            "high_shown": shown(hi, ratio), "k": k, "tau2": 0.0466, "I2": 31.8, "prediction": None, **kw}


def interval(lo, hi, ratio=True, df=10):
    return {"low": lo, "high": hi, "df": df, "low_shown": shown(lo, ratio), "high_shown": shown(hi, ratio)}


def withheld(rid="meta.fit.failed", reason="The calculation did not succeed; no result is shown", detail="", alt="read "
             "the table"):
    return {"withheld": {"id": rid, "reason": reason, "detail": detail, "alternative": alt}}


def contract(studies, measure="RR", state="fitted", main=None, prediction=None, better="lower", **kw):
    ratio = kw.pop("ratio", measure in ("RR", "OR"))
    kind = {"RR": "binary", "OR": "binary", "RD": "binary", "MD": "continuous", "SMD": "continuous"}.get(measure, "generic")
    inc = [s for s in studies if s["state"] == "included"]
    if state == "fitted":
        raw = [1 / (s["vi"] + 0.0466) if s["vi"] else 5.0 for s in inc]
        for s, w in zip(inc, raw):
            s["weight"] = w / (math.fsum(raw) or 1.0) if s["weight"] is None else s["weight"]
        main = main or fit(-0.34, -0.58, -0.10, ratio, len(inc))
        prediction = prediction or interval(-0.89, 0.2, ratio)
    syn = {"schema": "sx-meta-model/1", "kind": kind, "measure": measure, "model": "random", "test": "adhoc",
           "level": 0.95, "swap_arms": False, "moderator_center": 0.0, "columns": {"study": "study"},
           "question": {"intervention": "training", "comparator": "usual care", "better": better,
                        "outcome": "Patients restrained within 30 days"}}
    syn.update(kw.pop("syn", {}))
    c = {"schema": "sx-meta-result/1", "state": state, "synthesis": syn, "ratio": ratio, "null": 1.0 if ratio else 0.0,
         "level": 0.95, "studies": studies, "counts": {"k": len(inc)}, "issues": [], "main": main, "single": None,
         "prediction": prediction, "compare": [], "leave_one_out": None, "groups": [], "regression": None, "egger": None,
         "moderator": {"kind": "none", "rows": [], "groups": [], "withheld": []}}
    c.update(kw)
    return c


def many(n, measure="RR", long=False, **kw):
    """n studies with a fixed, varied pattern; every ninth row does not contribute when n is above 12."""
    ratio, out = measure in ("RR", "OR"), []
    for i in range(1, n + 1):
        s = study(i, -0.35 + 0.5 * math.sin(2.3 * i), 0.15 + 0.3 * ((i * 7) % 11) / 11, ratio)
        if long:
            s["label"] = (LONG if i % 3 else "Unbreakable" * 9) + str(i)
        if measure in ("MD", "SMD"):
            s["cells"] = {"mean_t": 123.45 + i, "sd_t": 12.34, "n_t": 40.0 + i, "mean_c": 129.5, "sd_c": 13.1, "n_c": 1041.0}
        elif measure == "GEN":
            s["cells"] = {}
        if n > 12 and i % 9 == 0:
            no_effect(s, "not contributing", "No events in either arm: the study has no information on a relative effect")
        out.append(s)
    return contract(out, measure, **kw)


def too_many(n=1001):
    c = many(n, state="refused", refusal=withheld("meta.fit.too_many", "Models are fitted for up to 1,000 studies",
                                                 f"{n} studies")["withheld"])
    c["issues"] = [{"id": "meta.fit.too_many", "level": "block"}]
    return c


def subgroups(n=12, names=("Acute wards", "General wards"), **kw):
    c = many(n, **kw)
    for s in c["studies"]:
        s["moderator"] = names[s["row"] % len(names)]
    own = {g: [s["row"] for s in c["studies"] if s["moderator"] == g and s["state"] == "included"] for g in names}
    c["moderator"] = {"kind": "subgroup", "rows": [s["row"] for s in c["studies"]], "groups": list(names),
                      "group_k": {g: len(r) for g, r in own.items()}, "left_out": [], "withheld": []}
    c["groups"] = [{"group": g, "k": len(r), "rows": r,
                    "fit": fit(-0.5 + 0.4 * i, -0.8 + 0.4 * i, -0.2 + 0.4 * i, c["ratio"], len(r),
                               prediction=interval(-1.1 + 0.4 * i, 0.1 + 0.4 * i, c["ratio"]))}
                   for i, (g, r) in enumerate(own.items())]
    c["regression"] = {"b": [-0.5, 0.4], "se": [0.15, 0.2], "lb": [-0.8, 0.0], "ub": [-0.2, 0.8], "stat": [-3.3, 2.0],
                       "p": [0.01, 0.07], "df": 10, "tau2": 0.04, "omnibus": {"stat": 4.0, "df1": 1, "df2": 10, "p": 0.07}}
    return c


def generic(vcov=True):
    """fixtures generic.csv with the coefficients of moderators.json, case generic. The covariance is worked out here from
    the shared tau2: inverse of X'WX (the interval factor is 1, the floor of the modified method)."""
    m = json.loads((FX / "reference/moderators.json").read_text(encoding="utf-8"))["cases"]["generic"]
    rows = [r for r in csv.DictReader((FX / "inputs/generic.csv").open(encoding="utf-8"))]
    c = contract([study(i + 1, float(r["yi"]), float(r["se"]), False, label=r["study"], cells={},
                        moderator=float(r["moderator"])) for i, r in enumerate(rows)], "GEN")
    c["synthesis"]["columns"]["moderator"] = "dose"
    c["moderator"] = {"kind": "continuous", "rows": [s["row"] for s in c["studies"]], "groups": [], "withheld": []}
    a, b = m["coefficients"]["intercept"], m["coefficients"]["slope"]
    c["regression"] = {"b": [a["estimate"], b["estimate"]], "se": [a["se"], b["se"]], "lb": [a["ci_lower"], b["ci_lower"]],
                       "ub": [a["ci_upper"], b["ci_upper"]], "df": a["df"], "tau2": m["tau2"], "omnibus": None}
    if vcov:
        w = [1 / (s["vi"] + m["tau2"]) for s in c["studies"]]
        x = [s["moderator"] for s in c["studies"]]
        s0, s1, s2 = sum(w), sum(u * v for u, v in zip(w, x)), sum(u * v * v for u, v in zip(w, x))
        det = s0 * s2 - s1 * s1
        c["regression"]["vcov"] = [[s2 / det, -s1 / det], [-s1 / det, s0 / det]]
    return c


def plot_reference():
    return json.loads((FX / "reference/forest_funnel.json").read_text(encoding="utf-8"))["cases"]


def from_reference(case):
    """A contract that carries the reference numbers of one case; counts come from the input file."""
    ref = plot_reference()[case]
    file, measure, method = case.split("|")
    ratio = measure in ("RR", "OR")
    f = math.log if ratio else float
    lo, hi = (f(v) for v in ref["axis"])
    at = lambda x: lo + x * (hi - lo)                                                               # noqa: E731
    swap = file == "Z24"                                  # restraints with the comparison reversed (swap_arms)
    raw = {r["study"]: r for r in csv.DictReader((FX / f"inputs/{'restraints' if swap else file}.csv").open(
        encoding="utf-8"))}
    out = []
    for i, r in enumerate(ref["studies"]):
        cells = {f"{k}_{a}": float(raw[r["study"]][f"{k}_{b}"]) for k in
                 (("mean", "sd", "n") if measure == "MD" else ("event", "total"))
                 for a, b in (("t", "C" if swap else "T"), ("c", "T" if swap else "C"))}
        s = study(i + 1, r["funnel_x"], r["funnel_y"], ratio, label=r["study"], cells=cells,
                  weight=r["weight_percent"] / 100)
        if measure == "RR":                               # the counts belong to the estimate, also when reversed
            risk = [cells[f"event_{a}"] / cells[f"total_{a}"] for a in "tc"]
            assert abs(risk[0] / risk[1] - r["estimate"]) < 1e-9
        assert abs(s["low_shown"] - r["lower"]) < 1e-9 and abs(s["high_shown"] - r["upper"]) < 1e-9
        out.append(s)
    d, p = ref["diamond"], ref["prediction_bar"]
    main = fit(at(d["x"]), at(d["x_lower"]), at(d["x_upper"]), ratio, len(out),
               tau2=float(ref["summary_text"]["tau2"]), I2=float(ref["summary_text"]["I2_Q"].rstrip("%")))
    pred = interval(at(p["x_lower"]), at(p["x_upper"]), ratio) if "text" in p else withheld(
        "meta.pi.unavailable", "No prediction interval", "4 studies", "it needs a random-effects model without moderators "
        "and at least five studies")
    return contract(out, measure, main=main, prediction=pred,
                    syn={"model": "common" if method == "CE" else "random", "swap_arms": swap}), ref


def leave_one_out(n=12, **kw):
    """Refits with invented but fixed numbers; `many` has rows without contribution above 12 studies."""
    c = many(n, **kw)
    c["leave_one_out"] = {"fits": [
        {"row": s["row"], "label": s["label"], "fit": fit(-0.34 + 0.05 * math.sin(s["row"]), -0.60 + 0.05 * math.sin(s["row"]),
                                                          -0.08 + 0.05 * math.sin(s["row"]), c["ratio"], c["counts"]["k"] - 1)}
        for s in c["studies"] if s["state"] == "included"]}
    return c


def loo_reference(case="restraints|RR|REML"):
    """The reference contract with the stored leave-one-out results of that case."""
    c, _ref = from_reference(case)
    ref = json.loads((FX / "reference/leave_one_out.json").read_text(encoding="utf-8"))["cases"][case]
    out = []
    for s in c["studies"]:
        r = ref[s["label"]]
        q = r["modified_kh"]
        out.append({"row": s["row"], "label": s["label"], "fit": fit(r["estimate"], q["ci_lower"], q["ci_upper"], c["ratio"],
                                                                     r["k"])})
    c["leave_one_out"] = {"fits": out}
    return c, ref
