"""Checks of the validation plan that had no test of their own when 1.8.0 was frozen (completion review, CR180-1). Written after the
freeze and run on the frozen source with the R and packages of the frozen program; no program file changed for them."""
from __future__ import annotations

import csv
import itertools
import json
import math
import random
import subprocess

import pandas as pd
import pytest

from statexplore.analysis.meta import check as CK
from statexplore.analysis.meta import engine as E
from statexplore.analysis.meta.model import Decision
from statexplore.analysis.meta.state import MetaSlot, MetaStore, result_status
from statexplore.core.importers import import_file
from tests.test_v180_meta_engine import INP, REF, data, definition, logp, near, ref, session  # noqa: F401

HAND = REF / "handoff"
CASES = [("restraints", "RR"), ("restraints", "OR"), ("restraints", "RD"), ("continuous", "MD"), ("continuous", "SMD")]
ALL = ("DL", "knha", "z", "common")


class NoR:
    def run(self, *a, **k):
        raise AssertionError("R was started")


def fit(session, d, s):
    return E.fit(session, d, s)[0].values["meta"]


def table(tmp_path, df, name="t"):
    df.to_csv(tmp_path / f"{name}.csv", index=False)
    return import_file(tmp_path / f"{name}.csv")


def exact(a, b, tol=1e-10):
    assert a is not None and abs(a - b) <= tol, (a, b)


# ---- A, B -------------------------------------------------------------------------------------------------------------

def test_MA003_a_ratio_and_its_logarithm_are_the_same_study(tmp_path):
    raw = table(tmp_path, pd.DataFrame({"study": ["A", "B"], "yi": [2.0, 0.5], "se": [0.1, 0.2]}), "raw")
    log = table(tmp_path, pd.DataFrame({"study": ["A", "B"], "yi": [math.log(2), -math.log(2)], "se": [0.1, 0.2]}), "log")
    s = definition("x", "GEN")
    a, b = CK.run(raw, s.with_(scale="ratio")).rows, CK.run(log, s.with_(scale="log_ratio")).rows
    for x, y, want in zip(a, b, (math.log(2), -math.log(2))):
        exact(x.yi, want), exact(y.yi, want), exact(x.vi, y.vi)


def test_MA003_logarithms_entered_as_ratios_are_refused(tmp_path):
    """A second logarithm is recognised by a value that no ratio can have."""
    d = table(tmp_path, pd.DataFrame({"study": ["A", "B", "C"], "yi": [math.log(2), -math.log(2), 0.0], "se": [0.1, 0.2, 0.1]}))
    s = definition("x", "GEN").with_(scale="ratio")
    assert [r.reason_id for r in CK.run(d, s).rows][1:] == ["meta.row.ratio"] * 2
    assert E.fit(NoR(), d, s)[0].values["refusal"]["id"] == "meta.row.ratio"


@pytest.mark.parametrize("name,measure", CASES)
def test_MA008_reversed_and_reversed_twice(session, name, measure):
    d, s = data(name), definition(name, measure)
    a, b = fit(session, d, s), fit(session, d, s.with_(swap_arms=True))
    for x, y in zip(a["studies"], b["studies"]):
        exact(x["yi"], -y["yi"]), exact(x["vi"], y["vi"]), exact(x["low"], -y["high"]), exact(x["high"], -y["low"])
    exact(a["main"]["estimate"], -b["main"]["estimate"]), exact(a["main"]["low"], -b["main"]["high"])
    exact(a["main"]["high"], -b["main"]["low"]), exact(a["main"]["se_used"], b["main"]["se_used"])
    twice = fit(session, d, s.with_(swap_arms=True).with_(swap_arms=False))
    assert twice["main"] == a["main"] and twice["studies"] == a["studies"]


# ---- C ----------------------------------------------------------------------------------------------------------------

def history():
    with (HAND / "historical.csv").open(encoding="utf-8") as f:
        return {(r["campaign"], r["key"]): float(r["archived_R"]) for r in csv.DictReader(f)}


def test_MA011_all_61_stored_values_with_their_old_conventions(session, monkeypatch, tmp_path):
    """PF068 to PF072 are historical: inverse-variance common effect, DerSimonian-Laird with NORMAL limits, prediction with k - 2 df
    and Egger's regression on log odds ratios of 9 studies. 1.8.0 does not offer the last one; its unchanged R code is run here
    after the eligibility rule is switched off, to compare the arithmetic only."""
    old, got = history(), {}
    for n in range(68, 73):
        with (INP / f"PF0{n}_archived_R.csv").open(encoding="utf-8") as f:
            assert all(old[r["campaign"], r["key"]] == float(r["actual"]) for r in csv.DictReader(f))
    d = data("SX015_meta")
    s = definition("SX015_meta", "GEN").with_(scale="log_ratio", uncertainty="variance", columns={"study": "study", "yi": "yi", "vi": "vi"},
                                              test="z", sensitivities=("DL",), egger=True)
    assert fit(session, d, s)["egger"]["withheld"]["id"].startswith("meta.egger.")
    run = CK.run

    def allowed(ds, syn):
        ck = run(ds, syn)
        ck.egger_withheld = type(ck.egger_withheld)()
        return ck
    monkeypatch.setattr(E.CK, "run", allowed)
    c = fit(session, d, s)
    ce = fit(session, d, s.with_(model="common", sensitivities=(), egger=False))
    monkeypatch.undo()
    p = lambda f: 10 ** f["log10p"][0]  # noqa: E731
    m, dl = ce["main"], c["compare"][0]["fit"]
    assert "DerSimonian-Laird" in c["compare"][0]["name"] and "normal" in c["compare"][0]["name"]
    got["PF068", "fixed"] = [m["estimate"], m["se_used"], m["low"], m["high"], p(m)]
    got["PF068", "weights"] = [x["weight"] for x in ce["studies"]]
    got["PF069", "random"] = [dl["tau2"], dl["estimate"], dl["se_used"], dl["low"], dl["high"]]
    w = [1 / (x["vi"] + dl["tau2"]) for x in c["studies"]]
    got["PF069", "weights"] = [x / sum(w) for x in w]
    got["PF070", "heterogeneity"] = [m["Q"], m["Q_df"], m["Q_p"], m["I2"], m["H"], dl["prediction"]["low"], dl["prediction"]["high"]]
    table_ = pd.read_csv(INP / "SX015_meta.csv")
    lor = [math.log(a * e / (b * f)) for a, b, f, e in zip(table_.a, table_.b, table_.c, table_.d)]
    x = table(tmp_path, pd.DataFrame({"study": table_.study, "event_T": table_.a, "total_T": table_.a + table_.b, "event_C": table_.c,
                                         "total_C": table_.c + table_.d}))
    rows = CK.run(x, definition("x", "OR")).rows
    for r, y in zip(rows, lor):
        exact(r.yi, y)
    got["PF071", "logor"], got["PF071", "var"] = [r.yi for r in rows], [r.vi for r in rows]
    got["PF071", "pooled_or"] = [m["estimate_shown"], m["low_shown"], m["high_shown"]]
    e = c["egger"]
    got["PF072", "egger"] = [e["b"][0], e["b"][1], e["se"][0], e["se"][1], e["p"][0]]
    flat = {(k, f"{n}.{i + 1}"): v for (k, n), vs in got.items() for i, v in enumerate(vs)}
    assert set(flat) == set(old) and len(flat) == 61
    for k, v in flat.items():
        exact(v, old[k])


@pytest.mark.parametrize("name", ["two_equal", "FX180-same", "FX180-null", "FX180-cancel"])
def test_MA012_MA016_MA017_hand_values_at_the_planned_tolerance(session, name):
    r = ref("pools")[f"{name}|GEN|none|REML"]
    res, _ = E.fit(session, data(name), definition(name, "GEN", sensitivities=("knha",)))
    c = res.values["meta"]
    m = c["main"]
    exact(m["estimate"], r["estimate"]), exact(m["Q"], r["Q"]), exact(m["tau2"], r["tau2"], 1e-10 if name in ("FX180-same", "FX180-null") else 1e-6)
    want = {"two_equal": None, "FX180-same": (None, 0), "FX180-null": (0, 0), "FX180-cancel": (0, 8)}[name]
    if want:
        exact(m["Q"], want[1]), (want[0] is None or exact(m["estimate"], want[0]))
    if name == "FX180-cancel" or name == "two_equal":
        if m["k"] == 2:
            assert c["prediction"]["withheld"]["id"] == "meta.pi.unavailable" and any("Only two studies" in x for x in res.messages)
    if name in ("FX180-same", "FX180-null"):
        exact(m["low"], r["modified_kh"]["ci_lower"]), exact(m["high"], r["modified_kh"]["ci_upper"])
        assert c["compare"][0]["fit"]["withheld"]["id"] == "meta.fit.degenerate" and m["I2"] == 0


@pytest.mark.parametrize("name,measure", CASES)
def test_MA013_MA015_common_effect_weights_and_the_label_of_the_comparison(session, name, measure):
    s = definition(name, measure, sensitivities=ALL)
    res, _ = E.fit(session, data(name), s)
    c, ce = res.values["meta"], fit(session, data(name), s.with_(model="common", sensitivities=()))
    r = ref("pools")[f"{name}|{measure}|none|CE"]
    w = {x["label"]: x["weight"] for x in ce["studies"]}
    for lab, x in zip(r["included"], r["weights"]):
        near(w[lab], x)
    near(ce["main"]["low"], r["normal"]["ci_lower"]), near(ce["main"]["high"], r["normal"]["ci_upper"])
    assert "DerSimonian-Laird" in next(x for x in c["compare"] if x["id"] == "DL")["name"]
    t = next(t for t in res.tables if t.name == "Comparison analyses")
    assert t.notes.startswith("Sensitivity analyses. They do not replace the main analysis.")


def test_MA018_prediction_interval_rules(session):
    def go(name, measure="GEN", **kw):
        res, _ = E.fit(session, data(name), definition(name, measure, **kw))
        return res.values["meta"], " ".join(res.messages)
    no = lambda c: c["prediction"]["withheld"]["id"] == "meta.pi.unavailable"  # noqa: E731
    c, _t = go("FX180-k4", sensitivities=("DL",))
    assert no(c) and c["compare"][0]["fit"]["prediction"] is None
    c, t = go("FX180-k5", sensitivities=("DL", "common"))
    r = ref("pools")["FX180-k5|GEN|none|REML"]["modified_kh"]
    near(c["prediction"]["low"], r["prediction_lower"]), near(c["prediction"]["high"], r["prediction_upper"])
    assert c["prediction"]["df"] == 3 and "rests on 5 studies and is only approximate" in t
    assert c["compare"][0]["fit"]["prediction"] and c["compare"][1]["fit"]["prediction"] is None
    c, _t = go("FX180-k5", model="common")
    assert no(c) and c["prediction"]["withheld"]["detail"] == "no random-effects model"
    c, _t = go("FX180-k5", decisions=(Decision(2, "exclude", "r"),))
    assert no(c) and c["main"]["k"] == 4
    c, t = go("FX180-tau_zero")
    r = ref("pools")["FX180-tau_zero|GEN|none|REML"]["modified_kh"]
    near(c["prediction"]["low"], r["prediction_lower"]), near(c["prediction"]["high"], r["prediction_upper"])
    assert c["main"]["tau2"] == 0 and "between-study variance is zero" in t and "may be too narrow" in t
    c, _t = go("restraints", "RR")
    assert f"{c['prediction']['low_shown']:.2f} {c['prediction']['high_shown']:.2f}" == "0.41 1.22" and c["main"]["high_shown"] < 1
    c, _t = go("generic", extra={"moderator": "moderator"}, moderator_type="continuous")
    assert c["regression"]["prediction"] is None


def test_MA019_extreme_tails_in_the_r_of_the_program(session, tmp_path):
    """The engine's own expressions: sx_l10 over pnorm/pt and pchisq on the log scale; pf has no logarithm in the output, only its
    R function is checked."""
    from statexplore.rbridge import locate as L

    cases = ref("tails")
    lines = [E.R_FUNCTIONS]
    for key in cases:
        kind, *a = key.split("|")
        a = ", ".join(a)
        call = {"normal, two-sided": f"sx_l10(stats::pnorm({a}, lower.tail = FALSE, log.p = TRUE)) * log(10)",
                "t, two-sided": f"sx_l10(stats::pt({a}, lower.tail = FALSE, log.p = TRUE)) * log(10)",
                "chi-square upper": f"stats::pchisq({a}, lower.tail = FALSE, log.p = TRUE)",
                "F upper": f"stats::pf({a}, lower.tail = FALSE, log.p = TRUE)"}[kind]
        lines.append(f'cat(sprintf("%.17g\\n", {call}))')
    p = tmp_path / "t.R"
    p.write_text("\n".join(lines), encoding="utf-8")
    q = subprocess.run([str(L.find_rscript()), "--vanilla", str(p)], capture_output=True, text=True, timeout=60)
    assert q.returncode == 0, q.stderr
    out = [float(x) for x in q.stdout.split()]
    assert len(out) == len(cases) == 18
    for x, (key, r) in zip(out, cases.items()):
        assert abs(x - r["ln_p"]) <= 1e-6 * abs(r["ln_p"]), (key, x, r["ln_p"])


def _same_after_reordering(session, tmp_path, df, s, orders):
    base = fit(session, table(tmp_path, df, "base"), s)
    w = {x["label"]: x["weight"] for x in base["studies"]}
    for n, o in enumerate(orders):
        c = fit(session, table(tmp_path, df.iloc[list(o)], f"o{n}"), s)
        for k in ("estimate", "se_used", "low", "high", "tau2", "Q", "I2"):
            exact(c["main"][k], base["main"][k])
        for x in c["studies"]:
            exact(x["weight"], w[x["label"]])
        for x, y in zip(c["compare"], base["compare"]):
            exact(x["fit"]["estimate"], y["fit"]["estimate"]), exact(x["fit"]["tau2"], y["fit"]["tau2"])


@pytest.mark.parametrize("name", ["FX180-k3", "FX180-k4"])
def test_MA020_all_orders_of_small_sets(session, tmp_path, name):
    df = pd.read_csv(INP / f"{name}.csv")
    _same_after_reordering(session, tmp_path, df, definition(name, "GEN", sensitivities=("DL", "common")), itertools.permutations(range(len(df))))


@pytest.mark.parametrize("name,measure,n", [("restraints", "RR", 5), ("generic", "GEN", 5), ("FX180-scale_1000", "GEN", 2)])
def test_MA020_random_orders_of_larger_sets(session, tmp_path, name, measure, n):
    df, rnd = pd.read_csv(INP / f"{name}.csv"), random.Random(180)
    _same_after_reordering(session, tmp_path, df, definition(name, measure, sensitivities=("DL", "common")),
                           [rnd.sample(range(len(df)), len(df)) for _ in range(n)])


# ---- D ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("case,factor", [("generic, moderator x (-1)", -1), ("generic, moderator x 1000", 1000)])
def test_MA022_reversed_and_rescaled_moderator(session, tmp_path, case, factor):
    df, r = pd.read_csv(INP / "generic.csv"), ref("moderators")[case]
    df["moderator"] *= factor
    g = fit(session, table(tmp_path, df), definition("generic", "GEN", extra={"moderator": "moderator"}, moderator_type="continuous"))["regression"]
    near(g["tau2"], r["tau2"]), near(g["Q"], r["QE"]), near(g["omnibus"]["stat"], r["omnibus"]["F"]), near(g["omnibus"]["p"], r["omnibus"]["p"])
    for i, x in enumerate(r["coefficients"].values()):
        for a, b in (("b", "estimate"), ("se", "se"), ("lb", "ci_lower"), ("ub", "ci_upper"), ("p", "p")):
            near(g[a][i], x[b])


@pytest.mark.parametrize("name,measure,rid", [("restraints", "RR", "measure"), ("restraints", "OR", "measure"), ("restraints", "RD", "measure"),
                                              ("continuous", "SMD", "measure"), ("FX180-md12", "SMD", "measure"), ("Z17", "GEN", "few")])
def test_MA025_no_asymmetry_test_but_the_funnel_plot_stays(session, name, measure, rid):
    from statexplore.viz import meta_plots as P

    s = definition(name, measure, egger=True, generic_mean_difference=measure == "GEN")
    c = fit(session, data(name), s)
    assert c["state"] == "fitted" and c["egger"]["withheld"]["id"] == f"meta.egger.{rid}" and P.funnel(c).ok


@pytest.mark.parametrize("name,left,rids", [("FX180-moderator_missing_3", ["X02", "X05", "X10"], {"meta.mod.few"}),
                                            ("FX180-moderator_constant_after", ["X01"], {"meta.mod.one_level", "meta.mod.similar"})])
def test_MA026_the_threshold_is_checked_again_after_missing_values(session, name, left, rids):
    c = fit(session, data(name), definition(name, "GEN", extra={"moderator": "moderator"}, moderator_type="continuous"))
    lab = {x["row"]: x["label"] for x in c["studies"]}
    assert c["state"] == "fitted" and c["main"]["k"] == 12 and c["regression"] is None
    assert sorted(lab[r] for r in c["moderator"]["left_out"]) == left
    assert {x["id"] for x in c["moderator"]["withheld"]} & rids


# ---- E: state table MA-031 on the stored definition and data -------------------------------------------------------------

def _changed(df, col, row, value):
    df = df.copy().astype({col: object})
    df.loc[row, col] = value
    return df


def test_MA031_state_table(session, tmp_path):
    df = pd.read_csv(INP / "restraints.csv")
    d = data("restraints")
    base = definition("restraints", "RR", extra={"moderator": "setting"}, moderator_type="subgroup", question={"outcome": "falls"})
    slot = MetaSlot(base)
    res, _ = E.fit(session, d, base)
    assert slot.record_fit(res, d) and slot.status(d).current
    cols = dict(base.columns)
    stale = {"row excluded": dict(decisions=(Decision(3, "exclude", "r"),)), "cohort mapped": dict(columns={**cols, "cohort": "cohort"}),
             "column mapping": dict(columns={**cols, "event_t": "event_C", "event_c": "event_T"}), "non-events": dict(totals_are_nonevents=True),
             "arms": dict(swap_arms=True), "measure": dict(measure="OR"), "model": dict(model="common", moderator_type="none"), "interval": dict(test="z"),
             "level": dict(level=0.9), "sparse": dict(sparse="add_half"), "zero variance": dict(zero_variance_excluded=True),
             "reference": dict(moderator_reference="General"), "moderator": dict(moderator_type="none"), "comparison": dict(sensitivities=("DL",)),
             "question": dict(question={"outcome": "other"})}
    for name, kw in stale.items():
        slot.set(base.with_(**kw))
        assert not slot.status(d).current and not result_status(res, MetaStore([slot]), d).current, name
        slot.undo()
        assert slot.status(d).current, name
    slot.set(base.with_(notes="free text"))
    assert slot.status(d).current
    slot.undo()
    for name, x in {"cell": _changed(df, "event_T", 0, 5), "row removed": df.iloc[1:], "row added": pd.concat([df, df.tail(1)]),
                    "study name": _changed(df, "study", 0, "Other")}.items():
        assert not slot.status(table(tmp_path, x, name.replace(" ", "_"))).current, name
    g = definition("generic", "GEN")
    for kw in (dict(uncertainty="variance", columns={"study": "study", "yi": "yi", "vi": "se"}), dict(scale="log_ratio"), dict(moderator_center=1.0)):
        assert g.with_(**kw).model_hash() != g.model_hash()


# ---- Z ----------------------------------------------------------------------------------------------------------------

REFUSED = [("Z04", "RR", {}, "meta.row.count"), ("Z05", "RD", {}, "meta.row.count"), ("Z06", "OR", {}, "meta.row.denominator"),
           ("Z07", "RR", {}, "meta.row.missing"), ("Z08", "RR", {"extra": {"cohort": "cohort"}}, "meta.dep.cohort"),
           ("Z09", "RR", {"extra": {"time": "days"}}, "meta.cmp.time"), ("Z10", "RR", {"extra": {"outcome": "outcome"}}, "meta.cmp.outcome"),
           ("Z11", "RR", {"extra": {"arm_c": "control_arm_id"}}, "meta.dep.control"), ("Z12", "RR", {"extra": {"design": "design"}}, "meta.dep.cluster"),
           ("Z13", "GEN", {}, "meta.row.se"), ("Z14", "GEN", {}, "meta.row.se"), ("Z15", "GEN", {}, "meta.row.not_finite"),
           ("Z19", "MD", {}, "meta.row.sd"), ("Z19", "SMD", {}, "meta.row.sd"), ("Z20", "SMD", {}, "meta.row.sd_zero"), ("Z20", "MD", {}, "meta.row.se"),
           ("Z21", "MD", {}, "meta.row.arm_size"), ("Z21", "SMD", {}, "meta.row.arm_size"), ("Z23", "GEN", {}, "meta.fit.no_study")]


@pytest.mark.parametrize("name,measure,kw,rid", REFUSED, ids=[f"{a}-{b}" for a, b, _c, _d in REFUSED])
def test_MA049_to_MA068_a_refusal_never_leaves_the_earlier_result_as_current(session, name, measure, kw, rid):
    good = {"RR": "restraints", "OR": "restraints", "RD": "restraints", "GEN": "generic"}.get(measure, "continuous")
    s = definition(good, measure)
    slot = MetaSlot(s)
    first, _ = E.fit(session, data(good), s)
    assert slot.record_fit(first, data(good))
    d, before = data(name), data(name).raw.copy(deep=True)
    slot.set(definition(name, measure, **kw))
    res, _ = E.fit(NoR(), d, slot.synthesis)
    store = MetaStore([slot])
    assert res.values["refusal"]["id"] == rid and not res.tables and d.raw.equals(before)
    assert slot.record_fit(res, d) is False and slot.status(d).state == "stale" and not result_status(first, store, d).current


def reml_score(c):
    """Derivative of the restricted log-likelihood at the reported tau^2, in units of its own terms (pure algebra, no R)."""
    x = [(r["yi"], r["vi"]) for r in c["studies"] if r["state"] == "included"]
    w = [1 / (v + c["main"]["tau2"]) for _y, v in x]
    m = sum(a * y for a, (y, _v) in zip(w, x)) / sum(w)
    near(c["main"]["estimate"], m, 1e-10)
    rss, tr = sum(a * a * (y - m) ** 2 for a, (y, _v) in zip(w, x)), sum(w) - sum(a * a for a in w) / sum(w)
    return abs(rss - tr) / tr


def test_MA047_MA061_MA062_MA063_only_the_affected_part_is_withheld(session):
    mod = {"extra": {"moderator": "moderator"}, "moderator_type": "continuous", "generic_mean_difference": True, "egger": True}
    for name, measure, kw, k, mod_id, egger_id in (
            ("Z02", "RR", dict(decisions=()), 11, None, None), ("Z02", "OR", {}, 11, None, None), ("Z02", "RD", dict(zero_variance_excluded=True), 11, None, None),
            ("Z16", "GEN", mod, 12, {"meta.mod.one_level", "meta.mod.similar"}, None), ("Z17", "GEN", mod, 9, {"meta.mod.few"}, "meta.egger.few"),
            ("Z18", "GEN", mod, 12, set(), "meta.egger.precision")):
        d = data(name)
        before = d.raw.copy(deep=True)
        c = fit(session, d, definition(name, measure, **kw))
        assert c["state"] == "fitted" and c["main"]["k"] == k and d.raw.equals(before), (name, measure, c.get("refusal"))
        case = {"Z16": "generic|GEN|none|REML"}.get(name, f"{name}|{measure}|none|REML")       # Z16 = generic with a constant moderator
        if case in ref("pools"):
            near(c["main"]["estimate"], ref("pools")[case]["estimate"]), near(c["main"]["tau2"], ref("pools")[case]["tau2"])
        else:                                    # Z17, Z18: no pooled reference of their own; the REML condition is checked directly
            assert name in ("Z17", "Z18") and reml_score(c) < 1e-6
        if name == "Z02":
            x = c["studies"][0]
            assert x["state"] != "included" and x["reason_id"].startswith("meta.sparse.") and x["label"] == "Ward-01"
        if mod_id:
            assert c["regression"] is None and {x["id"] for x in c["moderator"]["withheld"]} & mod_id, name
        if name == "Z18":
            assert c["regression"]
        if egger_id:
            assert c["egger"]["withheld"]["id"] == egger_id


def test_reference_files_are_the_frozen_ones():
    assert json.loads((REF / "tails.json").read_text(encoding="utf-8"))["cases"] and len(history()) == 61
