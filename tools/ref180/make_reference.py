"""Numeric references for v1.8.0 checks A to D and Z. Stand-alone: Python, numpy (peak search only), no metafor, no application code.

Usage: python make_reference.py <tests/fixtures/v180>
Input values are read as decimal text, so nothing is rounded before the calculation. Output numbers are the doubles
nearest to the 60-digit result; a value outside the range of a double is written as text.
"""
import csv
import hashlib
import json
import sys
from fractions import Fraction as Fr
from pathlib import Path

import hp
from hp import D, ZERO, ONE, z_crit
import core

OUT = Path(sys.argv[1])
INP, REF = OUT / "inputs", OUT / "reference"
MEASURES = {"RR": True, "OR": True, "RD": False, "MD": False, "SMD": False, "GEN": False, "GENLOG": True}


def read(name):
    with (INP / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def num(x):
    if isinstance(x, D):
        f = float(x)
        if (f == 0 and x != 0) or abs(f) == float("inf") or 0 < abs(f) < 2.3e-308:
            return f"{x:.20E}"
        return f + 0.0
    if isinstance(x, dict):
        return {k: num(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [num(v) for v in x]
    return x


FILES = ("hp.py", "core.py", "make_reference.py")


def write(name, about, cases):
    here = Path(__file__).resolve().parent
    doc = {"about": about, "generator": {f: hashlib.sha256((here / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in FILES},
           "cases": num(cases)}
    (REF / f"{name}.json").write_bytes((json.dumps(doc, indent=1, allow_nan=False) + "\n").encode())
    print(name, len(cases))


def ident(r):
    return r.get("study") or r.get("id")


def effect(measure, r, policy="none"):
    """(yi, vi, note). yi None = not available. policy half: 0.5 on all four cells of an affected eligible study."""
    if measure in ("GEN", "GENLOG"):
        return D(r["yi"]), (D(r["vi"]) if "vi" in r else D(r["se"]) ** 2), ""
    if measure in ("MD", "SMD"):
        return (*core.continuous(measure, *(r[k] for k in ("mean_T", "sd_T", "n_T", "mean_C", "sd_C", "n_C"))), "")
    a, nt, c, nc = (D(r[k]) for k in ("event_T", "total_T", "event_C", "total_C"))
    y, v = core.binary(measure, a, nt, c, nc)
    if y is not None and v > 0:
        return y, v, ""
    why = v if y is None else "sampling variance is zero"
    eligible = not (a == 0 and c == 0) and not (a == nt and c == nc)
    if policy == "half" and eligible:
        h = D("0.5")
        return (*core.binary(measure, a + h, nt + 1, c + h, nc + 1), "0.5 added to all four cells")
    return None, None, why + ("; 0.5 sensitivity possible" if eligible else "; no 0.5 sensitivity")


def study_table(file, measure, policy="none"):
    rows = []
    for r in read(file):
        y, v, note = effect(measure, r, policy)
        e = {"study": ident(r), "yi": y, "vi": v, "note": note}
        if y is not None:
            s = v.sqrt()
            e.update({"se": s, **core.limits(y, s, None, "95", MEASURES[measure])})
            if MEASURES[measure]:
                e["ratio"] = y.exp()
        rows.append(e)
    return rows


def dataset(file, measure, policy="none", keep=None):
    rows = [(r, *effect(measure, r, policy)) for i, r in enumerate(read(file)) if keep is None or keep(i, r)]
    used = [x for x in rows if x[1] is not None]
    return {"included": [ident(x[0]) for x in used], "excluded": {ident(x[0]): x[3] for x in rows if x[1] is None},
            "corrected": [ident(x[0]) for x in used if x[3]]}, [x[1] for x in used], [x[2] for x in used], [x[0] for x in used]


# (file, measure, policy, methods). The R cross-check reads the same list from cases.csv.
ALL = ("CE", "DL", "REML")
POOLS = [(f, m, "none", ALL) for f, ms in (("restraints", ("RR", "OR", "RD")), ("Z24", ("RR", "OR", "RD")), ("continuous", ("MD", "SMD")),
         ("md12", ("MD", "SMD")), ("generic", ("GEN",)), ("two_equal", ("GEN",)), ("FX180-k3", ("GEN",))) for m in ms for f in ([f] if f != "md12" else ["FX180-md12"])]
POOLS += [(f"FX180-{f}", "GEN", "none", ALL) for f in ("same", "null", "cancel", "k4", "k5", "tau_zero", "score_zero", "tail_q", "tail_common", "peaks_interior_over_zero",
          "peaks_zero_over_interior", "peaks_right_higher", "peaks_left_higher", "cluster_adjusted", "paired_adjusted", "scale_1000")]
POOLS += [(f"FX180-{f}", "GENLOG", "none", ALL) for f in ("overflow_ratio", "underflow_ratio")]
POOLS += [("Z01", m, p, ALL) for m in ("RR", "OR") for p in ("none", "half")] + [("Z01", "RD", "none", ALL)]
POOLS += [(f, m, "none", ALL) for f in ("Z02", "Z03") for m in ("RR", "OR", "RD")]
POOLS += [(f"FX180-{f}", m, p, ALL) for f in ("all_event_arm", "all_vs_none", "zero_comparator", "sparse_mixed") for m in ("RR", "OR", "RD") for p in ("none", "half")]
POOLS += [("FX180-large_counts", m, "none", ALL) for m in ("RR", "OR", "RD")]


def pools():
    out, man = {}, []
    for f, m, p, methods in POOLS:
        info, y, v, _ = dataset(f, m, p)
        if p == "half" and not info["corrected"]:
            continue                                            # nothing affected and eligible: same as policy none
        for meth in methods:
            for lev in (("95", "90", "99") if (f, m) == ("restraints", "RR") else ("95",)):
                key = "|".join((f, m, p, meth) + ((lev,) if lev != "95" else ()))
                out[key] = {**info, **core.pool(y, v, meth, lev, MEASURES[m])}
                man.append([key, f, m, p, meth, lev, ";".join(info["included"])])
    s = "\n".join(",".join(r) for r in [["case", "file", "measure", "policy", "method", "level", "included"]] + man) + "\n"
    (REF / "cases.csv").write_bytes(s.encode())
    write("pools", "Pooled results on the analysis scale (log scale for RR, OR and GENLOG; ratio_* = exponentiated). Key: file|measure|policy|method[|level]. "
          "policy none: studies without an estimate or with zero variance are left out, as after the user's confirmation. policy half: 0.5 on all four cells of an "
          "affected eligible study only. weights are fractions in the order of 'included'. REML tau2 is the highest of all likelihood peaks on tau2 >= 0.", out)


def effects():
    out = {}
    for f, ms in [("restraints", "RR OR RD"), ("SX015", ""), ("continuous", "MD SMD"), ("FX180-md12", "MD SMD"), ("FX180-smd_df", "MD SMD"), ("Z01", "RR OR RD"), ("Z02", "RR OR RD"),
                  ("Z03", "RR OR RD"), ("Z24", "RR OR RD"), ("FX180-all_event_arm", "RR OR RD"), ("FX180-all_vs_none", "RR OR RD"), ("FX180-zero_comparator", "RR OR RD"),
                  ("FX180-sparse_mixed", "RR OR RD"), ("FX180-large_counts", "RR OR RD"), ("Z22", "GEN"), ("two_equal", "GEN")]:
        for m in ms.split():
            out[f"{f}|{m}|none"] = study_table(f, m)
            half = study_table(f, m, "half") if m in ("RR", "OR", "RD") else []
            if any(r["note"].startswith("0.5 added") for r in half):
                out[f"{f}|{m}|half"] = half
    write("effects", "Study estimates, sampling variances and normal 95 % limits on the analysis scale. yi null = no estimate or zero variance, with the reason.", out)
    j = {str(f): hp.hedges_j(f) for f in (2, 3, 4, 5, 6, 10, 20, 58, 80, 100, 998, 9998, 99998, 999998)}
    write("hedges_j", "Exact small-sample factor J by degrees of freedom. The common approximation 1 - 3/(4 df - 1) must not be used (it gives 0.571428... at df 2). "
          "Differences of two log-gamma values lose digits at large df: about 1e-10 at df 100,000 and 1e-9 at df 1,000,000.", j)


def mantel_haenszel():
    out = {}
    z = z_crit("95")
    for f in ("restraints", "Z01", "Z02", "Z03", "Z24", "FX180-all_event_arm", "FX180-all_vs_none", "FX180-zero_comparator", "FX180-sparse_mixed", "FX180-large_counts",
              "FX180-mh_no_comparator_events", "FX180-mh_no_treated_events", "FX180-mh_or_only_refused", "FX180-all_double_zero"):
        rows = [(ident(r), *(int(r[k]) for k in ("event_T", "total_T", "event_C", "total_C"))) for r in read(f)]
        for m in ("RR", "OR"):
            for rule in ("primary", "with_all_event_studies"):
                excl = {}
                use = []
                for i, a, n1, c, n0 in rows:
                    if a == 0 and c == 0:
                        excl[i] = "no events in either arm"
                    elif a == n1 and c == n0 and not (m == "RR" and rule != "primary"):
                        excl[i] = "events only in both arms"
                    else:
                        use.append((i, a, n1, c, n0))
                if rule != "primary" and (m == "OR" or not any(a == n1 and c == n0 for _, a, n1, c, n0 in rows)):
                    continue
                r = {"k": len(use), "included": [u[0] for u in use], "excluded": excl}
                if m == "RR":                                                           # Greenland and Robins 1985
                    t = [(Fr(a * n0, n1 + n0), Fr(c * n1, n1 + n0)) for _, a, n1, c, n0 in use]
                    R, S = sum(x for x, _ in t), sum(x for _, x in t)
                    V = sum(Fr(n1 * n0 * (a + c) - a * c * (n1 + n0), (n1 + n0) ** 2) for _, a, n1, c, n0 in use)
                    var = V / (R * S) if R and S else None
                else:                                                                   # Robins, Breslow and Greenland 1986
                    t = [(Fr(a * (n0 - c), n1 + n0), Fr((n1 - a) * c, n1 + n0)) for _, a, n1, c, n0 in use]
                    P = [(Fr(a + n0 - c, n1 + n0), Fr(n1 - a + c, n1 + n0)) for _, a, n1, c, n0 in use]
                    R, S = sum(x for x, _ in t), sum(x for _, x in t)
                    var = (sum(p * x for (p, _), (x, _) in zip(P, t)) / (2 * R * R) + sum(p * s + q * x for (p, q), (x, s) in zip(P, t)) / (2 * R * S)
                           + sum(q * s for (_, q), (_, s) in zip(P, t)) / (2 * S * S)) if R and S else None
                r.update({"sum_R": str(R), "sum_S": str(S)})
                if var is None:
                    r.update({"state": "not estimable", "why": "no contributing study" if not use else ("numerator and denominator are zero" if not R and not S else "numerator is zero" if not R else "denominator is zero")})
                else:
                    d = lambda x: D(x.numerator) / D(x.denominator)
                    b, se = d(R / S).ln(), d(var).sqrt()
                    r.update({"state": "estimated", "estimate": b, "se": se, "statistic": b / se, **core.tail(b / se), "ci_lower": b - z * se, "ci_upper": b + z * se,
                              "ratio_estimate": d(R / S), "ratio_ci_lower": (b - z * se).exp(), "ratio_ci_upper": (b + z * se).exp(), "weights": [d(s / S) for _, s in t]})
                out[f"{f}|{m}|{rule}"] = r
    write("mantel_haenszel", "Common RR and OR from the original counts, exact fractions; SE by Greenland-Robins (RR) and Robins-Breslow-Greenland (OR); normal 95 % limits. "
          "Rule T1: studies in which all patients of both arms have the event are left out of the primary RR; 'with_all_event_studies' is the labelled comparison. "
          "weights = share of sum_S, for information.", out)


def ci_conversion():
    out = {}
    for r in read("FX180-ci_conversion"):
        out[r["id"]] = convert(r["scale"], r["level"], r["estimate"], r["lower"], r["upper"])
    write("ci_conversion", "SE from a normal interval, with decision T5. The rule is defined in rules/MA-004.md; all accept decisions use exact fractions.", out)


def convert(scale, level, e, l, u):
    lev = Fr(level)
    if not 0 < lev < 100:
        return {"state": "refused", "why": "confidence level must be above 0 and below 100 percent"}
    if not e:
        return {"state": "refused", "why": "no estimate: centering cannot be checked"}
    E, L, U = Fr(e), Fr(l), Fr(u)
    ratio = scale == "ratio"
    if ratio and min(E, L, U) <= 0:
        return {"state": "refused", "why": "ratio and limits must be positive"}
    if not L < U:
        return {"state": "refused", "why": "lower limit must be below upper limit"}
    if not L <= E <= U:
        return {"state": "refused", "why": "estimate outside its interval"}
    big = max(abs(E), abs(L), abs(U))

    def half(text, x):
        places = -D(text).as_tuple().exponent
        return max(Fr(1, 2) / Fr(10) ** places, Fr(1, 10**14) * (abs(x) if ratio else big))
    hE, hL, hU = half(e, E), half(l, L), half(u, U)
    if ratio:
        ok = max(L - hL, 0) * (U - hU) <= (E + hE) ** 2 and (L + hL) * (U + hU) >= max(E - hE, 0) ** 2
    else:
        ok = (L - hL) + (U - hU) <= 2 * (E + hE) and (L + hL) + (U + hU) >= 2 * (E - hE)
    dec = lambda x: D(x.numerator) / D(x.denominator)
    g = (lambda x: dec(x).ln()) if ratio else dec
    mid = (g(L) + g(U)) / 2
    z2 = 2 * z_crit(level)
    lowest = (g(U - hU) - g(L + hL)) / z2 if U - hU > L + hL else ZERO
    highest = (g(U + hU) - g(L - hL)) / z2 if not ratio or L > hL else None
    r = {"state": "accepted" if ok else "refused", "analysis_estimate": g(E), "interval_center": mid, "off_center": g(E) - mid, "half_unit_estimate": dec(hE), "half_unit_lower": dec(hL), "half_unit_upper": dec(hU)}
    if ok:
        se = (g(U) - g(L)) / z2
        r.update({"se": se, "variance": se * se, "se_range_from_rounding": [lowest, highest]})
    else:
        r["why"] = "not symmetric on the analysis scale, and rounding of the entered digits cannot explain it"
    return r


def sensitivity():
    out = {}
    for f, m, meths in (("restraints", "RR", ALL), ("restraints", "OR", ("REML",)), ("FX180-k5", "GEN", ("REML", "CE")), ("FX180-k3", "GEN", ("REML",)), ("continuous", "MD", ("REML",)), ("FX180-peaks_right_higher", "GEN", ("REML",))):
        info, y, v, _ = dataset(f, m)
        for meth in meths:
            out[f"{f}|{m}|{meth}"] = {s: core.pool(y[:i] + y[i + 1:], v[:i] + v[i + 1:], meth, "95", MEASURES[m]) for i, s in enumerate(info["included"])}
    write("leave_one_out", "Refit without each study; tau2 estimated again every time. Key: file|measure|method, then the omitted study. "
          "Refits with two studies are possible only for k = 3.", out)
    out = {}
    drop = {"Ward-05", "Ward-12"}
    info, y, v, _ = dataset("restraints", "RR", keep=lambda i, r: r["study"] not in drop)
    out["restraints|RR|without Ward-05 and Ward-12"] = {**info, **core.pool(y, v, "REML", "95", True)}
    sel = {"R1", "R3", "R5", "R6", "R7"}
    info, y, v, rows = dataset("FX180-repeat_reports", "RR", keep=lambda i, r: r["report"] in sel)
    out["FX180-repeat_reports|RR|reports R1 R3 R5 R6 R7"] = {**info, **core.pool(y, v, "REML", "95", True)}
    write("exclusion_set", "User-defined exclusion set, and the selection of one report per cohort.", out)


def moderators():
    out = {}

    def continuous(key, f, tr=lambda x: x):
        info, y, v, rows = dataset(f, "GEN")
        keep = [i for i, r in enumerate(rows) if r["moderator"] != ""]
        y, v, x = [y[i] for i in keep], [v[i] for i in keep], [tr(D(rows[i]["moderator"])) for i in keep]
        out[key] = {"included": [ident(rows[i]) for i in keep], "excluded_missing": [ident(r) for i, r in enumerate(rows) if i not in keep],
                    **core.regression(y, v, [[ONE, a] for a in x], ["intercept", "slope"])}

    continuous("generic", "generic")
    continuous("generic, moderator + 10", "generic", lambda x: x + 10)
    continuous("generic, moderator x (-1)", "generic", lambda x: -x)
    continuous("generic, moderator x 1000", "generic", lambda x: x * 1000)
    continuous("one moderator value missing", "FX180-moderator_missing_1")

    def groups(key, f, m, lab, first=None, formal=True):
        info, y, v, rows = dataset(f, m)
        g = [lab(i, r) for i, r in enumerate(rows)]
        keep = [i for i, a in enumerate(g) if a]
        y, v, g = [y[i] for i in keep], [v[i] for i in keep], [g[i] for i in keep]
        lv = sorted(set(g), key=lambda a: (a != first, a))
        r = {"formal_test_offered": formal, "reference_level": lv[0], "k_by_group": {a: g.count(a) for a in lv},
             **core.regression(y, v, [[ONE] + [ONE if a == b else ZERO for b in lv[1:]] for a in g], ["intercept"] + lv[1:])}
        r["separate_fits"] = {}
        for a in lv:
            ys, vs = [q for q, b in zip(y, g) if a == b], [q for q, b in zip(v, g) if a == b]
            r["separate_fits"][a] = {t: core.pool(ys, vs, t, "95", MEASURES[m]) for t in ("CE", "REML")} if len(ys) > 1 else {"state": "one study", "estimate": ys[0], "se": vs[0].sqrt(), **core.limits(ys[0], vs[0].sqrt(), None, "95", MEASURES[m])}
        out[key] = r
    setting = lambda i, r: r["setting"]
    groups("restraints RR by setting", "restraints", "RR", setting)
    groups("restraints RR by setting, reference General", "restraints", "RR", setting, "General")
    groups("restraints OR by setting", "restraints", "OR", setting)
    groups("restraints RR, rows a b c a b c ... (arithmetic only: 12 studies, 20 needed)", "restraints", "RR", lambda i, r: "abc"[i % 3], formal=False)
    grp = lambda i, r: r["group"]
    groups("three groups", "FX180-three_groups", "GEN", grp)
    groups("three groups, reference Hospital", "FX180-three_groups", "GEN", grp, "Hospital")
    groups("two groups, two labels missing", "FX180-two_groups_missing", "GEN", grp)
    groups("one group with one study (test refused)", "FX180-group_of_one", "GEN", grp, formal=False)
    write("moderators", "REML with one shared residual tau2, modified Knapp-Hartung. omnibus = joint F test of all coefficients after the intercept. "
          "separate_fits = each subgroup on its own (own tau2); they are not the test. formal_test_offered false: arithmetic only, the program must refuse the test.", out)


def asymmetry():
    out = {}
    for key, f, m, n in (("generic", "generic", "GEN", None), ("generic, first 10 studies", "generic", "GEN", 10), ("raw mean differences, 12 studies", "FX180-md12", "MD", None)):
        info, y, v, _ = dataset(f, m, keep=lambda i, r: n is None or i < n)
        out[key] = core.egger(y, v)
    write("egger", "Regression of yi/se on 1/se, intercept with t(k-2). Offered from 10 studies for raw or generic mean differences only.", out)


def tails():
    out = {}
    for z in ("1.959963984540054", "10", "38", "40", "100", "1000"):
        out[f"normal, two-sided|{z}"] = core.tail(D(z))
    for q, df in ((800, 1), (1500, 3), (3000, 11), (50000, 999)):
        p = hp.chi2_sf(D(q), df)
        out[f"chi-square upper|{q}|{df}"] = {"p": p, "ln_p": p.ln()}
    for t, df in (("50", 10), ("1000000", 10), ("100", 200), ("1e80", 5), ("12.706204736174698", 1)):
        out[f"t, two-sided|{t}|{df}"] = core.tail(D(t), df)
    for f, a, b in (("5000", 2, 21), ("1e40", 2, 21), ("400", 3, 996)):
        p = hp.f_sf(D(f), a, b)
        out[f"F upper|{f}|{a}|{b}"] = {"p": p, "ln_p": p.ln()}
    write("tails", "Tail probabilities at 60 digits, with natural logarithm. A value below the range of a double is given as text; the program must not show it as 0.", out)


def check_handoff():
    """Agreement with the independent handoff results (same inputs, other code)."""
    pr = json.loads((REF / "pools.json").read_text())["cases"]
    fm = {"RR": "restraints", "OR": "restraints", "RD": "restraints", "MD": "continuous", "SMD": "continuous"}
    worst = 0
    n = 0
    for r in csv.DictReader((REF / "handoff" / "pools.csv").open()):
        a, m = r["case"].split("_") if "_" in r["case"] else (r["case"], "")
        if a not in fm:
            continue
        p = pr[f"{fm[a]}|{a}|none|{m}"]
        i = p["normal" if m == "CE" else "modified_kh"]
        pairs = [(p["estimate"], "mean"), (p["tau2"], "tau2"), (p["se_classic"], "se_classic"), (i["se"], "se_used"), (i["ci_lower"], "lower"), (i["ci_upper"], "upper"), (p["Q"], "Q"), (p["I2_Q"], "I2_Q"), (p["p_Q"], "pQ")]
        if r["pi_low"]:
            pairs += [(i["prediction_lower"], "pi_low"), (i["prediction_upper"], "pi_high")]
        for x, c in pairs:
            worst, n = max(worst, abs(x - float(r[c])) / max(1, abs(x))), n + 1
    print("handoff pools:", n, "values, largest relative difference", worst)
    ef = json.loads((REF / "effects.json").read_text())["cases"]
    d = [abs(s[c] - float(r[c])) for r in csv.DictReader((REF / "handoff" / "effects.csv").open()) for s in ef[f"{fm[r['metric']]}|{r['metric']}|none"] if s["study"] == r["study"] for c in ("yi", "vi")]
    print("handoff effects:", len(d), "values, largest difference", max(d))
    lo = json.loads((REF / "leave_one_out.json").read_text())["cases"]["restraints|RR|REML"]
    d = [abs(x - float(r[c])) for r in csv.DictReader((REF / "handoff" / "leave_one_out.csv").open()) for x, c in ((lo[r["omitted"]]["estimate"], "logRR"), (lo[r["omitted"]]["tau2"], "tau2"), (lo[r["omitted"]]["modified_kh"]["ci_lower"], "lower"), (lo[r["omitted"]]["modified_kh"]["ci_upper"], "upper"))]
    print("handoff leave-one-out:", len(d), "values, largest difference", max(d))
    mh = json.loads((REF / "mantel_haenszel.json").read_text())["cases"]
    d = [abs(mh[f"{r['case']}|{m}|primary"]["ratio_estimate"] - float(r[f"{m}_MH"])) for r in csv.DictReader((REF / "handoff" / "mh.csv").open()) for m in ("RR", "OR")]
    print("handoff Mantel-Haenszel:", len(d), "values, largest difference", max(d))
    eg = json.loads((REF / "egger.json").read_text())["cases"]["generic"]
    d = [abs(eg["p" if r["field"] == "p_intercept" else r["field"]] - float(r["value"])) for r in csv.DictReader((REF / "handoff" / "egger.csv").open())]
    print("handoff Egger:", len(d), "values, largest difference", max(d))
    mo = json.loads((REF / "moderators.json").read_text())["cases"]["generic"]
    h = json.loads((REF / "handoff" / "reference.json").read_text())["moderator"]
    c = mo["coefficients"]
    print("handoff moderator: largest difference", max(abs(x - y) for x, y in ((mo["tau2"], h["tau2"]), (c["intercept"]["estimate"], h["coefs"][0]), (c["slope"]["estimate"], h["coefs"][1]), (c["intercept"]["se"], h["se"][0]), (c["slope"]["se"], h["se"][1]), (c["slope"]["p"], h["p_slope"]))))


if __name__ == "__main__":
    for step in (effects, ci_conversion, mantel_haenszel, pools, sensitivity, moderators, asymmetry, tails, check_handoff):
        step()
