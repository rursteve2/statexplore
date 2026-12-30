"""Tables and plain warnings built from the result contract only (never recalculated)."""
from __future__ import annotations

from typing import Any

from ...core.schema import Table
from .check import DIGITS_FROM
from .model import MEASURE_NAMES, MODELS, TESTS, Synthesis


def _syn(c: dict[str, Any]) -> Synthesis:
    return Synthesis.from_dict(c["synthesis"])


def _why(x: dict[str, Any]) -> str:
    w = x["withheld"]
    return "Not shown. " + w["reason"] + (f": {w['detail']}" if w.get("detail") else "")


def warnings_of(c: dict[str, Any]) -> list[str]:
    """What the reader must know before using the result."""
    s, m, out = _syn(c), c.get("main") or {}, []
    k = c["counts"]["k"]
    if c["state"] not in ("fitted", "single"):
        return out
    if s.reversed_text:
        out.append(s.reversed_text)
    if c["state"] == "single":
        return out
    if k == 2:
        out.append("Only two studies: the between-study variance is very uncertain, and the interval can be far too wide "
                   "or misleading.")
    elif k < 5 and s.model == "random":
        out.append(f"Only {k} studies: the between-study variance is uncertain.")
    p = c.get("prediction") or {}
    if "low" in p and m.get("tau2") == 0:
        out.append("The estimated between-study variance is zero. With few studies this does not show that the effects are "
                   "equal, and the prediction interval may be too narrow.")
    elif "low" in p and k < 10:
        out.append(f"The prediction interval rests on {k} studies and is only approximate.")
    n = sum(1 for x in c["studies"] if x["state"] == "included" and x["corrected"])
    if n:
        out.append(f"0.5 was added to all four cells of {n} {'study' if n == 1 else 'studies'}. This is a sensitivity "
                   "choice; compare it with the uncorrected results.")
    zero = [x["label"] for x in c["studies"] if x["reason_id"] == "meta.sparse.zero_variance"]
    if zero:
        text = "Left out because the sampling variance is zero: " + ", ".join(zero[:5]) + "."
        text += (" Leaving out studies with a difference of 0 can move the pooled difference away from zero."
                 if s.measure == "RD" else
                 " Their ratio is exactly 1, so leaving them out can move the pooled ratio away from 1.")
        out.append(text)
    if s.model == "mh":
        every = [x["label"] for x in c["studies"] if x["reason_id"] == "meta.sparse.double_all"]
        if every:
            out.append("Left out because every participant in both arms had the event: " + ", ".join(every[:5]) + ".")
        if m.get("study_notes"):
            out.append("Studies with a zero cell contribute to the Mantel-Haenszel estimate, but have no interval of "
                       "their own.")
    left = c["moderator"]["left_out"]
    if left:
        name = {x["row"]: x["label"] for x in c["studies"]}
        out.append(f"The moderator analysis uses {len(c['moderator']['rows'])} of {k} studies. Without a moderator value: "
                   + ", ".join(name[r] for r in left[:5]) + (" and more." if len(left) > 5 else "."))
    off = [x for x in c["studies"] if x["state"] == "included" and x.get("off_center") and abs(x["off_center"]) > 1e-12]
    if off:
        out.append(f"{len(off)} entered intervals are slightly off center; rounding of the entered digits explains it.")
    wide = [x["label"] for x in c["studies"] if x["state"] == "included" and x.get("se_range")
            and (x["se_range"][1] is None or x["se_range"][1] - x["se_range"][0] > 0.2 * x["se"])]
    if wide:
        out.append("The entered limits have few digits, so the standard error is uncertain by more than 10 percent for: "
                   + ", ".join(wide[:5]) + (" and more" if len(wide) > 5 else "") + ". Use more exact values if the source "
                   "has them.")
    if any("withheld" in x["fit"] for x in c["compare"]):
        out.append("At least one comparison analysis has no result; see the comparison table.")
    loo = c.get("leave_one_out") or {}
    if any("withheld" in x["fit"] for x in loo.get("fits", [])):
        out.append("At least one leave-one-out analysis has no result; see its table.")
    if c.get("regression") and "withheld" not in c["regression"]:
        out.append("Differences between studies are associations of study-level values. They do not show a cause and do "
                   "not apply to individual persons.")
    return out


def _decimals(x: dict[str, Any]) -> str:
    n = list((x.get("digits") or {}).values())
    return "" if not n else str(n[0]) if len(set(n)) == 1 else ", ".join(str(v) for v in n)


def _shown(value: Any, shown: Any) -> Any:
    """A ratio outside the range of numbers is said in words, never left empty, 0 or infinite."""
    return ("too large to show" if value > 0 else "too small to show") if shown is None and value is not None else shown


def _est(f: dict[str, Any]) -> list[Any]:
    return [_shown(f.get(a), f.get(a + "_shown")) for a in ("estimate", "low", "high")]


def _study(x: dict[str, Any]) -> list[Any]:
    return [_shown(x["yi"], x["shown"]), _shown(x["low"], x["low_shown"]), _shown(x["high"], x["high_shown"])]


def tables(c: dict[str, Any]) -> list[Table]:
    s, out = _syn(c), []
    name = MEASURE_NAMES[s.measure]
    pct = f"{100 * s.level:g}% CI"
    main, k = c.get("main") or {}, c["counts"]["k"]
    log = " Ratios are analysed on the log scale and shown as ratios." if c["ratio"] else ""
    if c["state"] == "single":
        x = c["single"]
        out.append(Table("Study result (not pooled)", ["measure", "estimate", "ci_low", "ci_high", "k"],
                         [[name, *_est(x), 1]], notes=f"One study; {pct}, normal limits. Nothing was pooled." + log))
    if c["state"] == "fitted":
        method = MODELS[s.model]
        ci = TESTS[s.test] if s.model == "random" else TESTS["z"]
        out.append(Table("Pooled result", ["measure", "model", "k", "estimate", "ci_low", "ci_high", "statistic", "df", "p"],
                         [[name, method, k, *_est(main), main["stat"][0],
                           main["df"] if s.model == "random" and s.test != "z" else None, main["p"][0]]],
                         notes=f"{pct}: {ci}. No difference = {c['null']:g}." + log))
        p = c.get("prediction") or {}
        if s.model == "random":
            out.append(Table("Prediction interval", ["low", "high", "df"],
                             [[_shown(p["low"], p["low_shown"]), _shown(p["high"], p["high_shown"]), p["df"]]] if "low" in p else [],
                             notes=("Range in which the true effect of a new, similar study is expected; t with k - 2 "
                                    "degrees of freedom, including the uncertainty of the mean." + log) if "low" in p else _why(p)))
        if s.model != "mh":
            rows = [["Q", main["Q"]], ["df", main["Q_df"]], ["p of Q", main["Q_p"]], ["I2 from Q (percent)", main["I2"]]]
            if s.model == "random":
                rows += [["tau2", main["tau2"]], ["tau", main["tau"]], ["SE of tau2", main["se_tau2"]]]
                if s.test != "z":
                    rows.append(["Knapp-Hartung factor", main["factor"]])
            out.append(Table("Heterogeneity", ["quantity", "value"], rows, notes="I2 = 100 max(0, 1 - df/Q). Q, I2 and p "
                             "do not decide which model is right." + (" The factor is below 1, so 1 was used."
                                                                      if s.model == "random" and s.test == "adhoc"
                                                                      and main["floor_used"] else "")))
    out.append(Table("Study effects", ["row", "study", "estimate", "ci_low", "ci_high", "yi", "vi", "weight_percent",
                                      "correction"],
                     [[x["row"], x["label"], *_study(x), x["yi"], x["vi"],
                       100 * x["weight"] if x["weight"] is not None else None, "0.5 added" if x["corrected"] else ""]
                      for x in c["studies"] if x["state"] == "included"],
                     notes=f"{pct} of each study: normal limits. yi and vi: analysis scale." + log
                     + (" " + s.reversed_text if s.reversed_text else "")))
    conv = [[x["row"], x["label"], x["off_center"], x["se"], *x["se_range"], _decimals(x),
             DIGITS_FROM.get(x.get("digits_from"), "not recorded")] for x in c["studies"]
            if x["state"] == "included" and x.get("se_range")]
    if conv:
        out.append(Table("Standard errors from intervals", ["row", "study", "off_center", "se", "se_lowest", "se_highest", "decimals",
                                                              "decimals_from"], conv,
                         notes="Analysis scale. off_center: estimate minus the middle of the entered limits. Lowest and highest: "
                               "what rounding of the entered limits allows. decimals: of the estimate and its limits."))
    rest = [[x["row"], x["label"], x["state"], x["reason"]] for x in c["studies"] if x["state"] != "included"]
    if rest:
        out.append(Table("Rows not in the analysis", ["row", "study", "state", "reason"], rest))
    if c["compare"]:
        out.append(Table("Comparison analyses", ["analysis", "k", "estimate", "ci_low", "ci_high", "tau2", "pi_low", "pi_high",
                                               "reason"],
                         [[x["name"], x["fit"].get("k"), *_est(x["fit"]), x["fit"].get("tau2"),
                           *(_shown(*((x["fit"].get("prediction") or {}).get(q) for q in (e, e + "_shown"))) for e in ("low", "high")),
                           _why(x["fit"]) if "withheld" in x["fit"] else x["reason"]] for x in c["compare"]],
                         notes="Sensitivity analyses. They do not replace the main analysis. pi: prediction interval." + log))
    loo = c.get("leave_one_out")
    if loo:
        out.append(Table("Leave-one-out", ["row", "study left out", "k", "estimate", "ci_low", "ci_high", "tau2", "I2",
                                           "remark"],
                         [[x["row"], x["label"], x["fit"].get("k"), *_est(x["fit"]), x["fit"].get("tau2"),
                           x["fit"].get("I2"), _why(x["fit"]) if "withheld" in x["fit"] else ""]
                          for x in loo.get("fits", [])],
                         notes=_why(loo) if "withheld" in loo else "Every row is a complete new analysis." + log))
    mod = c["moderator"]
    if c["groups"]:
        by = {x["row"]: x for x in c["studies"]}
        rows = []
        for g in c["groups"]:
            f = g["fit"]
            if "single" in f:
                x = by[f["single"]]
                rows.append([g["group"], 1, *_study(x), None, "one study, not pooled"])
            else:
                rows.append([g["group"], g["k"], *_est(f), f.get("tau2"), _why(f) if "withheld" in f else ""])
        out.append(Table("Subgroups", ["group", "k", "estimate", "ci_low", "ci_high", "tau2", "remark"], rows,
                         notes="Separate analyses. Do not read a difference from one group being significant and another "
                               "not." + log))
    r = c.get("regression")
    if mod["kind"] != "none" and c["state"] == "fitted":
        title = "Test of subgroup differences" if mod["kind"] == "subgroup" else "Meta-regression"
        cols = ["term", "coefficient", "se", "ci_low", "ci_high", "statistic", "df", "p"]
        if not r or "withheld" in r:
            why = _why(r) if r else " ".join(_why({"withheld": w}) + "." for w in mod["withheld"])
            out.append(Table(title, cols, [], notes=why))
        else:
            terms = ["Intercept"] + ([f"{g} minus {mod['groups'][0]}" for g in mod["groups"][1:]] if mod["kind"] == "subgroup"
                                     else [s.columns["moderator"]])
            rows = [[t, r["b"][i], r["se"][i], r["lb"][i], r["ub"][i], r["stat"][i], r["df"] if s.test != "z" else None,
                     r["p"][i]] for i, t in enumerate(terms)]
            o = r["omnibus"]
            test = (f"F({o['df1']:g}, {o['df2']:g}) = {o['stat']:.4g}" if o.get("df2") is not None
                    else f"chi-square({o['df1']:g}) = {o['stat']:.4g}")
            out.append(Table(title, cols, rows, notes=f"{r['k']} studies. Joint test: {test}, p = {o['p']:.4g}. One shared between-study "
                             f"variance, tau2 = {r['tau2']:.4g}. Coefficients are on the analysis scale"
                             + (" (log ratio)" if c["ratio"] else "") + "."
                             + (f" Moderator centered at {s.moderator_center:g}." if mod["kind"] == "continuous" else "")))
    e = c.get("egger")
    if e:
        cols = ["term", "estimate", "se", "ci_low", "ci_high", "t", "df", "p"]
        rows = [] if "withheld" in e else [[t, *(e[x][i] for x in ("b", "se", "lb", "ub", "stat")), e["df"], e["p"][i]]
                                           for i, t in enumerate(("Intercept (asymmetry)", "Slope"))]
        out.append(Table("Small-study effects (Egger)", cols, rows, notes=_why(e) if "withheld" in e else
                         "Asymmetry can have many causes, for example real differences between small and large studies. It "
                         "does not prove selective publication, and nothing was corrected."))
    notes = [[i["reason"], i["detail"], ", ".join(map(str, i["rows"][:20])) + (" ..." if len(i["rows"]) > 20 else ""),
              i["alternative"]] for i in c["issues"] if i["level"] == "note"]
    if notes:
        out.append(Table("Notes from the check", ["note", "detail", "rows", "what you can do"], notes))
    n = c["counts"]
    out.append(Table("Study counts", ["quantity", "count"], [[a.replace("_", " "), b] for a, b in n.items()]))
    return out
