"""v1.8.0 meta-analysis engine against the independent reference set (tests/fixtures/v180/reference, made by
tools/ref180 without metafor and without the application). Tolerances of the validation plan: 1e-10 for direct algebra,
1e-6 x max(1, |reference|) for fitted values, 1e-6 relative on the log scale for tails.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

import pytest

from statexplore.analysis.meta import check as CK
from statexplore.analysis.meta import effects as FX
from statexplore.analysis.meta import engine as E
from statexplore.analysis.meta.model import Decision, ExclusionSet, Synthesis
from statexplore.analysis.meta.refusals import MetaRefused
from statexplore.analysis.meta.state import MetaSlot, MetaStore, result_status
from statexplore.core.importers import import_file
from tests.v180_rlib import need_meta_r

FIX = Path(os.environ.get("SX180_FIX") or Path(__file__).resolve().parent / "fixtures" / "v180")
REF, INP = FIX / "reference", FIX / "inputs"
BIN = {"study": "study", "event_t": "event_T", "total_t": "total_T", "event_c": "event_C", "total_c": "total_C"}
CON = {"study": "study", "mean_t": "mean_T", "sd_t": "sd_T", "n_t": "n_T", "mean_c": "mean_C", "sd_c": "sd_C", "n_c": "n_C"}


def ref(name):
    return json.loads((REF / f"{name}.json").read_text(encoding="utf-8"))["cases"]


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    need_meta_r()
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker

    w = RWorker()
    w.start()
    yield RSession(w, tmp_path_factory.mktemp("r"))
    w.stop()


def data(name):
    return import_file(INP / f"{name}.csv")


def definition(name, measure, **kw):
    kw = {"direction_confirmed": True, "leave_one_out": False, **kw}
    extra = kw.pop("extra", {})
    if measure in ("RR", "OR", "RD"):
        return Synthesis(columns={**BIN, **extra}, measure=measure, **kw)
    if measure in ("MD", "SMD"):
        return Synthesis(kind="continuous", columns={**CON, **extra}, measure=measure, **kw)
    unc = "variance" if name == "FX180-score_zero" else "se"
    return Synthesis(kind="generic", measure="GEN", scale="log_ratio" if measure == "GENLOG" else "difference",
                     uncertainty=unc, columns={"study": "study", "yi": "yi", "vi" if unc == "variance" else "se":
                                               "vi" if unc == "variance" else "se", **extra}, **kw)


def near(a, b, tol=1e-6):
    assert a is not None and abs(a - b) <= tol * max(1.0, abs(b)), (a, b)


def logp(log10p, ln_p):
    assert abs(log10p * math.log(10) - ln_p) <= 1e-6 * max(1.0, abs(ln_p)), (log10p * math.log(10), ln_p)


METHODS = {"modified_kh": ("REML", "random"), "plain_kh": ("REML", "knha"), "normal": ("REML", "z")}


def same_interval(f, r, ratio):
    if isinstance(r.get("se"), str) or not r.get("se") or r["se"] < 1e-12:
        assert f["withheld"]["id"] == "meta.fit.degenerate"
        return
    assert "withheld" not in f, f
    near(f["se_used"], r["se"]), near(f["low"], r["ci_lower"]), near(f["high"], r["ci_upper"])
    logp(f["log10p"][0], r["ln_p"])
    if "prediction_lower" in r:
        near(f["prediction"]["low"], r["prediction_lower"]), near(f["prediction"]["high"], r["prediction_upper"])
    else:
        assert f["prediction"] is None
    if ratio:
        for a, b in (("low_shown", "ci_lower"), ("high_shown", "ci_upper")):
            if abs(r[b]) < 700:
                near(f[a], math.exp(r[b]))
            else:
                assert f[a] is None


def pool_groups():
    g = defaultdict(dict)
    with (REF / "cases.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            g[(r["file"], r["measure"], r["policy"], r["level"])][r["method"]] = r["case"]
    return dict(g)


@pytest.mark.parametrize("key", list(pool_groups()), ids="|".join)
def test_pooled_results(session, key):
    name, measure, policy, level = key
    cases, pools = pool_groups()[key], ref("pools")
    s = definition(name, measure, level=int(level) / 100, sensitivities=("DL", "knha", "z", "common"),
                   zero_variance_excluded=True, sparse="add_half" if policy == "half" else "pause")
    d = data(name)
    main = pools[cases["REML"]]
    if policy == "none":                     # the reference leaves studies without a usable estimate out: the user's choice
        out = [r for r in CK.run(d, s).rows if r.state == "held"]
        assert {r.reason_id for r in out} <= {"meta.sparse.pause"}
        s = s.with_(decisions=tuple(Decision(r.row, "exclude", "no estimate") for r in out))
    ck = CK.run(d, s)
    assert [r.label for r in ck.included] == main["included"]
    assert [r.label for r in ck.included if r.corrected] == main["corrected"]
    res, _ = E.fit(session, d, s)
    c = res.values["meta"]
    if name == "FX180-peaks_zero_over_interior":
        assert c["state"] == "withheld" and "local maximum" in c["refusal"]["detail"]
        return
    m = c["main"]
    assert c["state"] == "fitted", c.get("refusal")
    near(m["estimate"], main["estimate"]), near(m["tau2"], main["tau2"]), near(m["Q"], main["Q"]), near(m["I2"], main["I2_Q"])
    assert m["floor_used"] is main["kh_floor_applied"] or abs(m["factor"] - 1) < 1e-6
    if main["Q"] > 1e-9:
        logp(m["Q_log10p"], main["ln_p_Q"]), near(m["factor"], main["kh_factor"])
    w = {x["label"]: x["weight"] for x in c["studies"] if x["weight"] is not None}
    for lab, x in zip(main["included"], main["weights"]):
        near(w[lab], x)
    same_interval(m, main["modified_kh"], c["ratio"])
    other = {x["id"]: x["fit"] for x in c["compare"]}
    same_interval(other["knha"], main["plain_kh"], c["ratio"]), same_interval(other["z"], main["normal"], c["ratio"])
    dl, ce = pools[cases["DL"]], pools[cases["CE"]]
    near(other["DL"]["tau2"], dl["tau2"]), near(other["DL"]["estimate"], dl["estimate"])
    same_interval(other["DL"], dl["modified_kh"], c["ratio"])
    near(other["common"]["estimate"], ce["estimate"], 1e-10 if abs(ce["estimate"]) < 100 else 1e-6)
    near(other["common"]["se_used"], ce["normal"]["se"], 1e-10), near(other["common"]["low"], ce["normal"]["ci_lower"], 1e-10)
    logp(other["common"]["log10p"][0], ce["normal"]["ln_p"])


@pytest.mark.parametrize("case", list(ref("effects")))
def test_study_effects(case):
    name, measure, policy = case.split("|")
    s = definition(name, measure, zero_variance_excluded=True, sparse="add_half" if policy == "half" else "pause")
    rows = {r.label: r for r in CK.run(data(name), s).rows}
    n = 0
    for x in ref("effects")[case]:
        r = rows[x["study"]]
        if x.get("yi") is None or not x.get("vi"):
            assert r.state != "included"
            continue
        near(r.yi, x["yi"], 1e-10), near(r.vi, x["vi"], 1e-10)
        n += 1
    assert n or all(x.get("yi") is None or not x.get("vi") for x in ref("effects")[case])


@pytest.mark.parametrize("case", list(ref("mantel_haenszel")))
def test_mantel_haenszel(session, case):
    name, measure, which = case.split("|")
    r, d = ref("mantel_haenszel")[case], data(name)
    s = definition(name, measure, model="mh")
    res, _ = E.fit(session, d, s)
    c = res.values["meta"]
    if r["state"] != "estimated":
        assert c["state"] == "refused" and c["refusal"]["id"] in ("meta.mh.not_estimable", "meta.fit.no_study")
        assert res.engine.version == "not run"
        return
    f = c["main"] if which == "primary" else next(x["fit"] for x in c["compare"] if x["id"] == "mh_double_all")
    assert f["k"] == r["k"]
    for a, b in (("estimate", "estimate"), ("se_used", "se"), ("low", "ci_lower"), ("high", "ci_upper")):
        near(f[a], r[b], 1e-10)
    logp(f["log10p"][0], r["ln_p"])
    if which == "primary":
        assert [x["label"] for x in c["studies"] if x["state"] == "included"] == r["included"]
        for x, w in zip([x for x in c["studies"] if x["state"] == "included"], r["weights"]):
            near(x["weight"], w, 1e-10)
        assert f["tau2"] is None if "tau2" in f else True


def test_interval_conversion():
    rows = list(csv.DictReader((INP / "FX180-ci_conversion.csv").open(encoding="utf-8")))
    reference = ref("ci_conversion")
    for r in rows:
        x = reference[r["id"]]
        lv = float(r["level"]) / 100
        if not 0.5 <= lv < 1 or not r["estimate"]:
            assert x["state"] == "refused"
            continue
        args = ([float(r[k]) for k in ("estimate", "lower", "upper")], lv, r["scale"] == "ratio",
                tuple(FX.decimals(r[k]) for k in ("estimate", "lower", "upper")))
        if x["state"] == "refused":
            with pytest.raises(MetaRefused):
                FX.from_interval(*args[0], *args[1:])
            continue
        got = FX.from_interval(*args[0], *args[1:])
        near(got.se, x["se"], 1e-10), near(got.yi, x["analysis_estimate"], 1e-10)
        for a, b in zip(got.se_range, x["se_range_from_rounding"]):
            if a is not None and isinstance(b, (int, float)):
                near(a, b, 1e-10)


def test_hedges_factor():
    for df, j in ref("hedges_j").items():
        assert abs(FX.j_factor(float(df)) - float(j)) < 1e-12, df


# leave-one-out follows the main model; DerSimonian-Laird is a comparison method only, so its case has no counterpart
@pytest.mark.parametrize("case", [c for c in ref("leave_one_out") if not c.endswith("|DL")])
def test_leave_one_out(session, case):
    name, measure, method = case.split("|")
    s = definition(name, measure, leave_one_out=True, model="common" if method == "CE" else "random")
    c = E.fit(session, data(name), s)[0].values["meta"]
    r = ref("leave_one_out")[case]
    fits = c["leave_one_out"]["fits"]
    assert [x["label"] for x in fits] == list(r)
    for x in fits:
        q, f = r[x["label"]], x["fit"]
        near(f["estimate"], q["estimate"]), near(f["tau2"], q["tau2"]), near(f["I2"], q["I2_Q"])
        i = q["normal" if method == "CE" else "modified_kh"]
        near(f["low"], i["ci_lower"]), near(f["high"], i["ci_upper"])


MODS = {"generic": ("generic", "GEN", "moderator", {}), "generic, moderator + 10": ("generic", "GEN", "moderator", {"moderator_center": -10.0}),
        "one moderator value missing": ("FX180-moderator_missing_1", "GEN", "moderator", {}),
        "restraints RR by setting": ("restraints", "RR", "setting", {}),
        "restraints RR by setting, reference General": ("restraints", "RR", "setting", {"moderator_reference": "General"}),
        "restraints OR by setting": ("restraints", "OR", "setting", {}), "three groups": ("FX180-three_groups", "GEN", "group", {}),
        "three groups, reference Hospital": ("FX180-three_groups", "GEN", "group", {"moderator_reference": "Hospital"}),
        "two groups, two labels missing": ("FX180-two_groups_missing", "GEN", "group", {}),
        "one group with one study (test refused)": ("FX180-group_of_one", "GEN", "group", {})}


@pytest.mark.parametrize("case", list(MODS))
def test_moderators(session, case):
    name, measure, col, kw = MODS[case]
    r = ref("moderators")[case]
    kind = "continuous" if col == "moderator" else "subgroup"
    s = definition(name, measure, extra={"moderator": col}, moderator_type=kind, **kw)
    c = E.fit(session, data(name), s)[0].values["meta"]
    g = c["regression"]
    if r.get("formal_test_offered") is False:
        assert g is None and [x["id"] for x in c["moderator"]["withheld"]]
    else:
        assert len(c["moderator"]["rows"]) == r["k"]
        near(g["tau2"], r["tau2"]), near(g["Q"], r["QE"]), near(g["factor"], r["kh_factor"])
        by = {"intercept" if i == 0 else ("slope" if kind == "continuous" else c["moderator"]["groups"][i]): i
              for i in range(len(g["b"]))}
        for n, x in r["coefficients"].items():
            i = by[n]
            for a, b in (("b", "estimate"), ("se", "se"), ("lb", "ci_lower"), ("ub", "ci_upper"), ("p", "p")):
                near(g[a][i], x[b])
        near(g["omnibus"]["stat"], r["omnibus"]["F"]), near(g["omnibus"]["p"], r["omnibus"]["p"])
        assert (g["omnibus"]["df1"], g["omnibus"]["df2"]) == (r["omnibus"]["df1"], r["omnibus"]["df2"])
    for x in c["groups"]:
        q = (r.get("separate_fits") or {}).get(x["group"], {}).get("REML")
        if q and "estimate" in q and "single" not in x["fit"]:
            near(x["fit"]["estimate"], q["estimate"]), near(x["fit"]["tau2"], q["tau2"])


def test_egger(session):
    r = ref("egger")
    gen = {"generic_mean_difference": True, "egger": True}
    for case, (name, measure, kw) in {
            "generic": ("generic", "GEN", gen), "raw mean differences, 12 studies": ("FX180-md12", "MD", {"egger": True}),
            "generic, first 10 studies": ("generic", "GEN", {**gen, "decisions": tuple(
                Decision(i, "exclude", "first ten only") for i in (11, 12))})}.items():
        c = E.fit(session, data(name), definition(name, measure, **kw))[0].values["meta"]["egger"]
        x = r[case]
        for a, b in ((c["b"][0], "intercept"), (c["b"][1], "slope"), (c["se"][0], "intercept_se"), (c["se"][1], "slope_se"),
                     (c["p"][0], "p"), (c["lb"][0], "ci_lower"), (c["ub"][0], "ci_upper")):
            near(a, x[b])
    for name, measure, kw, rid in (("Z17", "GEN", gen, "meta.egger.few"), ("Z18", "GEN", gen, "meta.egger.precision"),
                                   ("FX180-md12", "SMD", {"egger": True}, "meta.egger.measure"),
                                   ("generic", "GEN", {"egger": True}, "meta.egger.measure")):
        c = E.fit(session, data(name), definition(name, measure, **kw))[0].values["meta"]
        assert c["state"] == "fitted" and c["egger"]["withheld"]["id"] == rid


def test_exclusion_set_beside_the_original(session):
    s = definition("restraints", "RR", exclusion_sets=(ExclusionSet("Without two wards", (5, 12), "protocol", False),))
    c = E.fit(session, data("restraints"), s)[0].values["meta"]
    x, r = c["compare"][0], ref("exclusion_set")["restraints|RR|without Ward-05 and Ward-12"]
    near(x["fit"]["estimate"], r["estimate"]), near(x["fit"]["low"], r["modified_kh"]["ci_lower"])
    near(c["main"]["estimate"], ref("pools")["restraints|RR|none|REML"]["estimate"])


def test_single_study_has_no_pooled_output(session):
    c = E.fit(session, data("Z22"), definition("Z22", "GEN"))[0].values["meta"]
    x = ref("effects")["Z22|GEN|none"][0]
    assert c["state"] == "single" and c["main"] is None and c["prediction"] is None and not c["compare"]
    near(c["single"]["low"], x["ci_lower"], 1e-10), near(c["single"]["high"], x["ci_upper"], 1e-10)


@pytest.mark.parametrize("name,measure,kw,rid", [
    ("Z01", "RR", {}, "meta.sparse.pause"), ("Z03", "RR", {}, "meta.sparse.zero_variance"), ("Z04", "RR", {}, "meta.row.count"),
    ("Z05", "RD", {}, "meta.row.count"), ("Z06", "OR", {}, "meta.row.denominator"), ("Z07", "RR", {}, "meta.row.missing"),
    ("Z08", "RR", {"extra": {"cohort": "cohort"}}, "meta.dep.cohort"), ("Z09", "RR", {"extra": {"time": "days"}}, "meta.cmp.time"),
    ("Z10", "RR", {"extra": {"outcome": "outcome"}}, "meta.cmp.outcome"),
    ("Z11", "RR", {"extra": {"arm_c": "control_arm_id"}}, "meta.dep.control"),
    ("Z12", "RR", {"extra": {"design": "design"}}, "meta.dep.cluster"), ("Z13", "GEN", {}, "meta.row.se"),
    ("Z14", "GEN", {}, "meta.row.se"), ("Z15", "GEN", {}, "meta.row.not_finite"), ("Z19", "SMD", {}, "meta.row.sd"),
    ("Z20", "SMD", {}, "meta.row.sd_zero"), ("Z20", "MD", {}, "meta.row.se"), ("Z21", "MD", {}, "meta.row.arm_size"),
    ("Z23", "GEN", {}, "meta.fit.no_study"), ("FX180-se_square_underflow", "GEN", {}, "meta.row.overflow"),
    ("FX180-se_square_overflow", "GEN", {}, "meta.row.overflow"),
    ("FX180-paired", "RR", {"extra": {"design": "design"}}, "meta.dep.paired")])
def test_refused_before_r_starts(name, measure, kw, rid):
    class NoR:
        def run(self, *a, **k):
            raise AssertionError("R was started")
    d = data(name)
    before = d.raw.copy(deep=True)
    res, _ = E.fit(NoR(), d, definition(name, measure, **kw))
    assert res.values["meta"]["state"] == "refused" and res.values["refusal"]["id"] == rid and not res.tables
    assert d.raw.equals(before)


@pytest.mark.parametrize("change,rid", [(("maxiter = 2000", "maxiter = 1"), "meta.fit.failed"),
                                        (('  m <- do.call(metafor::rma.uni, a)', '  warning("test"); m <- do.call(metafor::rma.uni, a)'),
                                         "meta.fit.warning")])
def test_failed_or_warned_fit_is_withheld_and_the_next_one_works(session, monkeypatch, change, rid):
    good = E.R_FUNCTIONS
    assert change[0] in good
    monkeypatch.setattr(E, "R_FUNCTIONS", good.replace(*change))
    d, s = data("restraints"), definition("restraints", "RR")
    res, _ = E.fit(session, d, s)
    c = res.values["meta"]
    assert c["state"] == "withheld" and c["refusal"]["id"] == rid and "estimate" not in c["main"]
    assert not any(t.name == "Pooled result" for t in res.tables) and not MetaSlot(s).record_fit(res, d)
    monkeypatch.setattr(E, "R_FUNCTIONS", good)
    assert E.fit(session, d, s)[0].values["meta"]["state"] == "fitted"


@pytest.mark.parametrize("factor", [1e-8, 1e-4, 1e-3, 1e5, 1e8])
@pytest.mark.parametrize("name", ["generic", "FX180-k3", "FX180-peaks_right_higher", "FX180-tau_zero"])
def test_units_of_the_data_do_not_change_the_result(session, tmp_path, factor, name):
    """Review finding: the engine's stopping rule is absolute, so tiny or huge units gave a wrong tau^2 or a refusal."""
    import pandas as pd

    df = pd.read_csv(INP / f"{name}.csv")
    df[["yi", "se"]] *= factor
    df.to_csv(tmp_path / "s.csv", index=False)
    kw = {"extra": {"moderator": "moderator"}, "moderator_type": "continuous"} if name == "generic" else {}
    s = definition(name, "GEN", sensitivities=("DL", "knha", "z", "common"), **kw)
    a, b = (E.fit(session, d, s)[0].values["meta"] for d in (data(name), import_file(tmp_path / "s.csv")))
    assert b["state"] == "fitted", b.get("refusal")
    pairs = [(a["main"], b["main"])] + [(x["fit"], y["fit"]) for x, y in zip(a["compare"], b["compare"])]
    pairs += [(a["regression"], b["regression"])] if kw else []
    for x, y in pairs:
        t = max(x["tau2"], 1e-4)
        assert abs(y["tau2"] / factor ** 2 - x["tau2"]) <= 1e-6 * t
        for p, q, se in zip(x["b"] + x["lb"], y["b"] + y["lb"], x["se"] * 2):
            assert abs(q / factor - p) <= 1e-6 * se


def test_moderator_text_and_left_out_studies_are_visible(session, tmp_path):
    import pandas as pd

    df = pd.read_csv(INP / "generic.csv").astype({"moderator": object})
    df.loc[3, "moderator"] = "unclear"
    df.to_csv(tmp_path / "m.csv", index=False)
    s = definition("generic", "GEN", extra={"moderator": "moderator"}, moderator_type="continuous")
    res, _ = E.fit(session, import_file(tmp_path / "m.csv"), s)
    c = res.values["meta"]
    assert c["state"] == "fitted" and c["main"]["k"] == 12 and c["regression"]["k"] == 11
    assert any("11 of 12 studies" in m and "X04" in m for m in res.messages)


def test_comparisons_say_what_they_are(session):
    s = definition("restraints", "RR", sensitivities=("DL",), decisions=(Decision(1, "exclude", "r"),),
                   exclusion_sets=(ExclusionSet("Already out", (1,), "r"), ExclusionSet("One more", (1, 2), "r")))
    c = E.fit(session, data("restraints"), s)[0].values["meta"]
    dl, a, b = c["compare"]
    assert "modified Knapp-Hartung" in dl["name"] and a["fit"]["withheld"]["id"] == "meta.set.no_change"
    assert b["fit"]["k"] == 10 and "1 of these studies" in b["reason"]
    c = E.fit(session, data("restraints"), definition("restraints", "RR", model="mh", sensitivities=("DL",)))[0].values["meta"]
    assert "meta.mh.no_comparison" in [i["id"] for i in c["issues"]]


@pytest.mark.parametrize("name,text", [("FX180-overflow_ratio", "too large to show"), ("FX180-underflow_ratio", "too small to show")])
def test_ratio_outside_the_number_range_is_said_in_words(session, name, text):
    res, _ = E.fit(session, data(name), definition(name, "GENLOG", sensitivities=("DL",)))
    by = {t.name: t for t in res.tables}
    assert by["Pooled result"].rows[0][3] == text and by["Study effects"].rows[0][2] == text
    assert by["Comparison analyses"].rows[0][2] == text


@pytest.mark.parametrize("scale,word", [("ratio", "divided by"), ("difference", "opposite sign")])
@pytest.mark.parametrize("k", [12, 1])
def test_turned_around_published_effects_are_named_everywhere(session, tmp_path, scale, word, k):
    """Review finding: every place with numbers says so, and nothing says so when nothing was turned."""
    import pandas as pd
    from statexplore.analysis.meta import teaching as T
    from statexplore.export import meta_export as X
    from statexplore.gui.meta import wording as W
    from statexplore.viz import meta_plots as P

    df = pd.read_csv(INP / "generic.csv").head(k)
    if scale == "ratio":
        df["yi"] = [math.exp(x) for x in df["yi"]]
    df.to_csv(tmp_path / "g.csv", index=False)
    d = import_file(tmp_path / "g.csv")
    for swap in (True, False):
        s = definition("generic", "GEN", swap_arms=swap, leave_one_out=k > 1).with_(scale=scale)
        res, _ = E.fit(session, d, s)
        c = res.values["meta"]
        study = next(t for t in res.tables if t.name == "Study effects")
        texts = {"messages": " ".join(res.messages), "table": study.notes, "manuscript": " ".join(x.text for x in X.manuscript(c)),
                 "methods": X.methods(c, res), "page": W.estimand(s),
                 **{lv: " ".join(T.explain(c, lv)) for lv in T.LEVELS}}
        for f in (P.forest, P.funnel) + ((P.leave_one_out,) if k > 1 else ()):
            p = f(c)
            if p.ok:
                texts[f.__name__] = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", p.render("svg", 0).decode("utf-8")))
        assert "forest" in texts
        for where, t in texts.items():
            assert ("turned around" in t) is swap, where
            if swap and where != "page":
                assert word in t, where


def test_damaged_stored_results_have_a_reason(session):
    import copy

    from statexplore.analysis.meta.state import readable

    res, _ = E.fit(session, data("restraints"), definition("restraints", "RR", extra={"moderator": "setting"},
                                                           moderator_type="subgroup", leave_one_out=True))
    assert readable(res) == ""
    whole = res.values["meta"]
    changes = {"main": lambda c: c.pop("main"), "studies": lambda c: c.update(studies="text"),
               "measure": lambda c: c["synthesis"].update(measure="XX"), "nan": lambda c: c["main"].update(estimate=float("nan")),
               "inf": lambda c: c["studies"][3].update(yi=float("inf")), "state": lambda c: c.update(state="fine"),
               "estimate": lambda c: c["main"].update(estimate=None), "groups": lambda c: c.update(groups=[{"group": "A"}]),
               "counts": lambda c: c.pop("counts"), "all": lambda c: c.clear()}
    for name, change in changes.items():
        res.values["meta"] = copy.deepcopy(whole)
        change(res.values["meta"])
        assert readable(res), name


def test_equal_effects_withhold_only_the_plain_interval(session):
    c = E.fit(session, data("FX180-same"), definition("FX180-same", "GEN", sensitivities=("knha",)))[0].values["meta"]
    assert c["state"] == "fitted" and c["compare"][0]["fit"]["withheld"]["id"] == "meta.fit.degenerate"


def test_row_order_does_not_change_anything(session, tmp_path):
    import pandas as pd

    df = pd.read_csv(INP / "restraints.csv")
    df.iloc[::-1].to_csv(tmp_path / "rev.csv", index=False)
    s = definition("restraints", "RR")
    a, b = (E.fit(session, d, s)[0].values["meta"] for d in (data("restraints"), import_file(tmp_path / "rev.csv")))
    for k in ("estimate", "se_used", "tau2", "Q"):
        near(a["main"][k], b["main"][k], 1e-10)
    w = {x["label"]: x["weight"] for x in b["studies"]}
    for x in a["studies"]:
        near(x["weight"], w[x["label"]], 1e-10)


def test_script_replays_and_state_follows_changes(session, tmp_path):
    from statexplore.rbridge import locate as L

    d, s = data("restraints"), definition("restraints", "RR")
    res, _ = E.fit(session, d, s)
    p = tmp_path / "replay.R"
    p.write_text(res.script + '\ncat(sprintf("%.17g", c(sx_result$main$b, sx_result$main$se, sx_result$main$tau2)))\n', encoding="utf-8")
    env = {**os.environ, "R_LIBS": os.pathsep.join([str(L.r_library()), L.r_libs_env()])}
    q = subprocess.run([str(L.find_rscript()), "--vanilla", str(p)], capture_output=True, text=True, env=env, timeout=100)
    m = res.values["meta"]["main"]
    assert q.returncode == 0, q.stderr
    assert [float(x) for x in q.stdout.split()[-3:]] == [m["estimate"], m["se_used"], m["tau2"]]
    slot = MetaSlot(s)
    store = MetaStore([slot])
    assert slot.record_fit(res, d) and result_status(res, store, d).current
    slot.set(s.with_(level=0.9))
    assert not slot.status(d).current and not result_status(res, store, d).current
    slot.undo()
    assert slot.status(d).current
    slot.fitted["engine_pin"] = "metafor 5.0-0"
    assert "5.0-0" in slot.status(d).reasons[0]
