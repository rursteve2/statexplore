"""v1.8.0 E: forest, funnel and bubble plots (MA-027, MA-028, plot part of MA-035). Positions are read from the figure's
data and axis objects and compared with fixtures/v180/reference/forest_funnel.json, which was calculated without a drawing
library. Text boxes are measured by the renderer. No R."""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from statexplore.viz import meta_plots as P
from tests import v180_plot_contracts as C

CASES = ("restraints|RR|REML", "restraints|RR|CE", "restraints|OR|REML", "restraints|RD|REML", "continuous|MD|REML",
         "Z24|RR|REML")
DPI = 100


def artists(fig, gid):
    return [a for a in fig.findobj() if a.get_gid() == gid]


def axes(fig, kind="forest"):
    return artists(fig, f"sx-{kind}-axes")[0]


def texts(fig):
    return [t.get_text() for t in fig.findobj(lambda a: hasattr(a, "get_text")) if t.get_text() and t.get_visible()]


def fx(ax, x):
    """Fraction of the axis width, from the axis transformation of the figure."""
    box = ax.get_window_extent()
    return (ax.transData.transform((x, 0))[0] - box.x0) / box.width


def tol(ax):
    return 0.5 / ax.get_window_extent().width


def points(fig, gid):
    return [tuple(p) for a in artists(fig, gid) for p in a.get_offsets()]


def boxes(fig):
    """(text, box in pixels) of every visible text including the axis labels."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.text import Text

    fig.set_dpi(DPI)
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    r = canvas.get_renderer()
    ticks = [t for ax in fig.axes if ax.axison for axis in (ax.xaxis, ax.yaxis) for t in axis.get_ticklabels()]
    own = [t for t in fig.texts if isinstance(t, Text)]
    return [(t.get_text(), Text.get_window_extent(t, r)) for t in own + ticks if t.get_text()], r


def assert_clean(fig):
    """No text leaves the page, no two texts touch, no text lies on a mark of the forest plot."""
    bs, r = boxes(fig)
    W, H = fig.bbox.width, fig.bbox.height
    for t, b in bs:
        assert b.x0 >= 0 and b.y0 >= 0 and b.x1 <= W and b.y1 <= H, f"outside the page: {t!r}"
    a = np.array([[b.x0, b.y0, b.x1, b.y1] for _t, b in bs])
    hit = (np.minimum(a[:, None, 2], a[None, :, 2]) - np.maximum(a[:, None, 0], a[None, :, 0]) > 0.5) & (
        np.minimum(a[:, None, 3], a[None, :, 3]) - np.maximum(a[:, None, 1], a[None, :, 1]) > 0.5)
    np.fill_diagonal(hit, False)
    assert not hit.any(), [(bs[i][0], bs[j][0]) for i, j in np.argwhere(hit)[:4]]


# ---- MA-027: positions and texts against the independent reference ---------------------------------------------------

@pytest.mark.parametrize("case", CASES)
def test_MA027_forest_positions_and_texts(case):
    c, ref = C.from_reference(case)
    p = P.forest(c, {"xlim": tuple(ref["axis"])})
    assert p.pages == 1
    fig = p.draw()
    ax, t = axes(fig), texts(fig)
    e, k = tol(ax), len(ref["studies"])
    seg = artists(fig, "sx-intervals")[0].get_segments()
    sq = artists(fig, "sx-squares")[0]
    rows = {i.get_text(): i for i in fig.texts}
    assert len(seg) == k and len(sq.get_offsets()) == k
    sizes = np.sqrt(sq.get_sizes())
    for i, r in enumerate(ref["studies"]):
        x, y = sq.get_offsets()[i]
        inside = [min(1, max(0, r[q])) for q in ("x_lower", "x_upper")]
        assert abs(fx(ax, x) - r["x"]) < e
        assert abs(fx(ax, seg[i][0][0]) - inside[0]) < e and abs(fx(ax, seg[i][1][0]) - inside[1]) < e
        assert sizes[i] / max(sizes) == pytest.approx(r["square_side_relative"], abs=1e-6)
        assert r["text"] in t and r["weight_text"] in t
        # square, interval and texts of one study share one line
        row = rows[r["study"]].get_position()[1] * fig.bbox.height
        assert abs(ax.transData.transform((0, y))[1] - row) < 0.5 and seg[i][0][1] == y
    null = artists(fig, "sx-null")[0].get_xdata()
    assert abs(fx(ax, null[0]) - ref["null_x"]) < e and set(null) == {0}
    d, poly = ref["diamond"], artists(fig, "sx-pooled")[0].get_xy()
    assert abs(fx(ax, poly[0][0]) - d["x_lower"]) < e and abs(fx(ax, poly[2][0]) - d["x_upper"]) < e
    assert poly[1][0] == poly[3][0] and abs(fx(ax, poly[1][0]) - d["x"]) < e          # widest at the estimate
    assert poly[1][1] - poly[3][1] > 0 and poly[0][1] == poly[2][1]
    assert d["text"] in t
    bar, s = ref["prediction_bar"], " ".join(p.notes)
    if "text" in bar:
        line, caps = artists(fig, "sx-prediction")[0], points(fig, "sx-prediction-caps")
        assert [round(fx(ax, x), 4) for x in line.get_xdata()] == pytest.approx([bar["x_lower"], bar["x_upper"]], abs=e)
        assert len(caps) == 2 and caps[0][1] < poly[3][1] and bar["text"] in t and "95% prediction interval" in t
    else:
        assert not artists(fig, "sx-prediction") and not any("prediction interval" in x for x in t if x[0] == "9")
        assert p.data["pages"][0][-1]["type"] == "pooled"                              # no empty row
    assert f"= {ref['summary_text']['I2_Q']}" in s and f"{k} studies" in s
    if case.split("|")[2] == "CE":
        assert "\u03c4" not in s and "prediction" not in s and "Common effect" in s
    else:
        assert f"\u03c4\u00b2 = {ref['summary_text']['tau2']}" in s


@pytest.mark.parametrize("case", CASES)
def test_MA027_clipped_ends_get_an_arrow_and_keep_the_numbers(case):
    c, ref = C.from_reference(case)
    full = P.forest(c)
    p = P.forest(c, {"xlim": tuple(ref["studies"][0]["clipped"]["axis"])})
    fig = p.draw()
    ax = axes(fig)
    ys = {r["row"]: r["y"] for r in p.data["pages"][0] if r["row"]}
    want = {side: {round(ys[i + 1], 6) for i, r in enumerate(ref["studies"]) if r["clipped"][side]}
            for side in ("left", "right")}
    others = {round(r["y"], 6) for r in p.data["pages"][0] if not r["row"]}             # pooled and prediction
    for side, at in (("left", 0), ("right", 1)):
        got = points(fig, f"sx-arrow-{side}")
        assert {round(y, 6) for _x, y in got} - others == want[side]
        assert all(abs(fx(ax, x) - at) < tol(ax) for x, _y in got)
    assert any(want.values())
    for r in ref["studies"]:
        assert r["text"] in texts(fig)
    assert [r["text"] for r in full.data["rows"]] == [r["text"] for r in p.data["rows"]]
    assert full.data["pooled"]["text"] == p.data["pooled"]["text"] and "Arrow" in " ".join(p.notes)


@pytest.mark.parametrize("measure, null", [("RR", "1"), ("OR", "1"), ("RD", "0"), ("MD", "0")])
def test_MA027_axis_scale_null_and_back_transformation(measure, null):
    p = P.forest(C.many(12, measure))
    fig = p.draw()
    ax = axes(fig)
    pos, lab = list(ax.get_xticks()), [t.get_text() for t in ax.get_xticklabels()]
    ratio = measure in ("RR", "OR")
    assert len(pos) >= 3 and float(lab[[i for i, x in enumerate(pos) if abs(x) < 1e-12][0]]) == float(null)
    for x, s in zip(pos, lab):
        assert float(s) == pytest.approx(math.exp(x) if ratio else x, rel=1e-9, abs=1e-12)
    # numbers read back from the drawn squares give the printed estimate
    for (x, _y), r in zip(points(fig, "sx-squares"), p.data["rows"]):
        assert f"{math.exp(x) if ratio else x:.2f}".replace("-0.00", "0.00") == r["text"].split(" ")[0]
        assert p.table.rows[p.data["rows"].index(r)][p.table.columns.index("estimate")] == r["shown"]


@pytest.mark.parametrize("lo, hi", [(math.log(a), math.log(b)) for a, b in (
    (0.1, 3), (0.9, 1.1), (0.98, 1.01), (0.5, 40), (1e-3, 1e4), (2, 3), (1e-9, 5), (0.011, 5.5), (3e4, 9e4))] + [(-900, 20), (-5, 1500)])
def test_ratio_ticks_are_correct_and_apart(lo, hi):
    t = P.ticks(lo, hi, True, 3.0)
    assert len(t) >= 2 and len({s for _x, s in t}) == len(t)
    for x, s in t:
        assert lo - 1e-9 <= x <= hi + 1e-9
        if re.fullmatch(r"1e[+-]\d+", s):
            assert x == pytest.approx(int(s[2:]) * math.log(10))
        else:
            assert math.log(float(s)) == pytest.approx(x, abs=1e-9)
    assert not lo < 0 < hi or any(float(s) == 1 for _x, s in t if "e" not in s)


def test_MA027_sorting_moves_rows_with_their_texts_only():
    c = C.from_reference("restraints|RR|REML")[0]
    base = P.forest(c)
    want = {"label": sorted(range(12), key=lambda i: c["studies"][i]["label"]),
            "effect": sorted(range(12), key=lambda i: c["studies"][i]["yi"]),
            "weight": sorted(range(12), key=lambda i: c["studies"][i]["weight"])}
    for how, idx in want.items():
        for desc in (False, True):
            p = P.forest(c, {"sort": how, "descending": desc})
            assert p.order == [i + 1 for i in (idx[::-1] if desc else idx)]
            fig = p.draw()
            at = {t.get_text(): round(t.get_position()[1], 9) for t in fig.texts}
            for (x, _y), r in zip(points(fig, "sx-squares"), p.data["rows"]):
                s = c["studies"][r["row"] - 1]
                assert x == s["yi"] and at[s["label"]] == round(
                    [t for t in fig.texts if t.get_text() == r["text"] and round(t.get_position()[1], 9) == at[s["label"]]
                     ][0].get_position()[1], 9)
            assert p.data["pooled"]["text"] == base.data["pooled"]["text"]
            assert "does not change the analysis" in " ".join(p.notes)
    many = C.many(12)
    assert P.forest(many, {"sort": "label"}).order == list(range(1, 13))                # Study 2 before Study 10


def test_MA027_directions():
    c = C.from_reference("restraints|RR|REML")[0]
    z = C.from_reference("Z24|RR|REML")[0]
    # the question names the analysed arms: swap_arms reverses the effect and the counts, never the names
    assert z["synthesis"]["swap_arms"] and z["synthesis"]["question"] == c["synthesis"]["question"]
    pc, pz = P.forest(c), P.forest(z)
    a = pc.data["directions"]
    assert a == ["Favors training", "Favors usual care"] == pz.data["directions"]
    assert pc.data["arms"] == pz.data["arms"] == ["training", "usual care"] and pc.data["columns"] == pz.data["columns"]
    for r, q in zip(pc.data["rows"], pz.data["rows"]):
        assert r["y"] == pytest.approx(-q["y"], abs=1e-12) and r["arms"] == q["arms"][::-1]
    # an analysis of the other question names the arms the other way round, and the labels change sides
    z["synthesis"]["question"].update(intervention="usual care", comparator="training")
    assert P.forest(z).data["directions"] == a[::-1]
    c["synthesis"]["question"]["better"] = "higher"
    assert P.forest(c).data["directions"] == a[::-1]
    c["synthesis"]["question"]["better"] = ""
    p = P.forest(c)
    assert p.data["directions"] == ["Lower with training", "Lower with usual care"]
    assert not any(w in " ".join(texts(p.draw())).lower() for w in ("better", "favor"))
    left = [t for t in p.draw().texts if "Lower with training" in t.get_text()][0]
    right = [t for t in p.draw().texts if "Lower with usual care" in t.get_text()][0]
    assert left.get_position()[0] < right.get_position()[0]
    assert P.forest(c, {"arms": ["A", "B"]}).data["directions"] == ["Lower with A", "Lower with B"]


def test_MA027_rows_without_contribution():
    c = C.many(12)
    C.no_effect(c["studies"][1], "not contributing", "No events in either arm")
    C.no_effect(c["studies"][2], "excluded", "Wrong population")
    c["studies"][3].update(state="held", reason="Shares a control arm")                # has numbers, but is not used
    p = P.forest(c)
    fig = p.draw()
    assert [r["row"] for r in p.data["rows"]] == [1, 2, *range(5, 13)] and len(points(fig, "sx-squares")) == 9
    assert "Not contributing: No events in either arm" in texts(fig) and "2 excluded or held rows" in " ".join(p.notes)
    q = P.forest(c, {"show_excluded": True})
    fig = q.draw()
    assert len(q.data["rows"]) == 12 and len(points(fig, "sx-squares")) == 9
    for r in q.data["rows"][1:4]:
        assert r["text"] == "" and r["y"] is None and r["reason"] and r["arms"] == ["", ""]
    assert {2, 3, 4}.isdisjoint(x["row"] for x in P.funnel(c).data["points"])


def test_MA027_single_study():
    c = C.contract([C.study(1, -0.4, 0.3)], state="single")
    p = P.forest(c)
    fig = p.draw()
    assert len(points(fig, "sx-squares")) == 1 and [r["type"] for r in p.data["pages"][0]] == ["study"]
    assert not any(artists(fig, g) for g in ("sx-pooled", "sx-prediction")) and "Weight" not in texts(fig)
    assert "Nothing was pooled" in p.notes[0]
    assert not P.funnel(c).ok and "two studies" in P.funnel(c).reason


def test_MA027_mantel_haenszel():
    c = C.many(12, syn={"model": "mh"}, main=C.fit(-0.3, -0.5, -0.1, True, 12, tau2=None, I2=None),
               prediction=C.withheld("meta.pi.unavailable", "No prediction interval"))
    C.no_effect(c["studies"][4])
    p = P.forest(c)
    r, s = p.data["rows"][4], " ".join(p.notes)
    assert r["arms"] == ["15 / 100", "20 / 101"] and "zero cell" in r["reason"] and r["y"] is None and r["weight"]
    assert "Mantel-Haenszel" in p.data["pooled"]["name"] and "Mantel-Haenszel weight" in s
    assert "\u03c4" not in s and "I\u00b2" not in s and "rediction" not in s
    f = P.funnel(c)
    assert len(f.data["points"]) == 11 and "Not shown: 1 included study" in " ".join(f.notes)


def test_MA027_corrected_studies_are_marked():
    c = C.many(12)
    c["studies"][0].update(corrected=True, cells={"event_t": 0.0, "total_t": 50.0, "event_c": 3.0, "total_c": 50.0})
    p = P.forest(c)
    t = texts(p.draw())
    assert "Study 1 \u2020" in t and "0 / 50" in t and any(x.startswith("\u2020 0.5 was added") for x in t)
    assert p.table.rows[0][-1] == "0.5 added"


@pytest.mark.parametrize("case", ["restraints|RR|REML", "restraints|OR|REML", "restraints|RD|REML", "continuous|MD|REML"])
def test_MA027_funnel(case):
    c, ref = C.from_reference(case)
    p = P.funnel(c)
    fig = p.draw()
    ax = axes(fig, "funnel")
    assert ax.get_ylim()[0] > ax.get_ylim()[1] == 0                                     # small SE on top
    for (x, y), r in zip(points(fig, "sx-points"), ref["studies"]):
        assert (x, y) == pytest.approx((r["funnel_x"], r["funnel_y"]), rel=1e-12)
    f = ref["funnel"]
    assert set(np.round(artists(fig, "sx-center")[0].get_xdata(), 9)) == {round(f["center"], 9)}
    q = f["limit_at_largest_se"]
    for side, k in (("low", "left"), ("high", "right")):
        line = artists(fig, f"sx-limit-{side}")[0]
        assert np.interp(q["se"], line.get_ydata(), line.get_xdata()) == pytest.approx(q[k], abs=1e-9)
    s = " ".join(p.notes)
    assert "pooled estimate" in s and "leave out the between-study variance" in s
    assert "log" in p.data["xlabel"].lower() or not c["ratio"]


def test_funnel_options_and_wording():
    c = C.many(30)
    p = P.funnel(c, {"include_tau2": True, "limits": 0.9})
    lim, z = p.data["limits"], 1.6448536269514722
    i = 40
    assert lim["high"][i] - lim["low"][i] == pytest.approx(2 * z * math.sqrt(lim["se"][i] ** 2 + 0.0466), rel=1e-12)
    assert "include the estimated between-study variance" in " ".join(p.notes)
    n = P.funnel(c, {"center": "null", "limits": None})
    assert n.data["center"]["x"] == 0 and n.data["limits"] is None and not artists(n.draw(), "sx-limit-low")
    for q in (p, n):
        words = " ".join([*texts(q.draw()), q.alt, q.table.notes]).lower()
        assert "publication" not in words and "bias" not in words and "symmetric" not in words.replace("asymmetr", "")


def test_MA027_bubble_line_and_band():
    from scipy.stats import t

    c = C.generic()
    p = P.bubble(c)
    fig = p.draw()
    x, y = artists(fig, "sx-line")[0].get_data()
    r = c["regression"]
    assert (min(x), max(x)) == (-5.5, 5.5)
    assert np.allclose(y, r["b"][0] + r["b"][1] * np.asarray(x), atol=1e-12)
    assert sorted(points(fig, "sx-points")) == sorted((s["moderator"], s["yi"]) for s in c["studies"])
    # at the mean of zero of the moderator the band is the interval of the intercept; elsewhere x'Vx
    line, crit = p.data["line"], t.ppf(0.975, 10)
    at0 = np.interp(0.0, line["x"], line["high"])
    assert at0 == pytest.approx(r["ub"][0], abs=2e-5)
    v = np.array(r["vcov"])
    for i in (0, 37, 100):
        h = crit * math.sqrt(np.array([1, line["x"][i]]) @ v @ np.array([1, line["x"][i]]))
        assert line["high"][i] - line["y"][i] == pytest.approx(h, rel=1e-9) == line["y"][i] - line["low"][i]
    # a centered moderator moves the intercept, not the picture
    c2 = C.generic()
    A = np.array([[1.0, 2.0], [0.0, 1.0]])
    v2 = A @ v @ A.T
    c2["synthesis"]["moderator_center"] = 2.0
    c2["regression"].update(b=[r["b"][0] + 2 * r["b"][1], r["b"][1]], vcov=v2.tolist(), se=[math.sqrt(v2[0][0]), r["se"][1]])
    q = P.bubble(c2).data["line"]
    assert np.allclose(q["y"], line["y"]) and np.allclose(q["low"], line["low"])
    c["synthesis"]["test"] = "z"
    z = P.bubble(c).data["line"]
    assert (z["high"][0] - z["y"][0]) / (line["high"][0] - line["y"][0]) == pytest.approx(C.Z / crit)


def test_bubble_without_regression_or_covariance():
    c = C.generic(vcov=False)
    p = P.bubble(c)
    assert "low" not in p.data["line"] and not artists(p.draw(), "sx-band") and "band is not shown" in " ".join(p.notes)
    c["regression"]["vcov"] = [[1.0, 0.0], [0.0, 1.0]]                                 # belongs to other coefficients
    assert "does not match" in P.bubble(c).data["no_band"]
    c["regression"] = None
    c["moderator"]["withheld"] = [C.withheld("meta.mod.few", "Too few studies for this many coefficients")["withheld"]]
    p = P.bubble(c)
    assert p.data["line"] is None and not artists(p.draw(), "sx-line") and len(points(p.draw(), "sx-points")) == 12
    assert any("Too few studies" in n for n in p.notes)
    c["studies"][0]["moderator"] = None
    assert len(P.bubble(c).data["points"]) == 11 and "Not shown: 1" in " ".join(P.bubble(c).notes)
    assert "continuous moderator" in P.bubble(C.many(5)).reason


def test_bubble_area_and_legend_follow_the_weight():
    c = C.generic()
    p = P.bubble(c)
    fig = p.draw()
    w = sorted((s["weight"] for s in c["studies"]), reverse=True)
    a = artists(fig, "sx-points")[0].get_sizes()
    assert np.allclose(a / a[0], np.array(w) / w[0])
    leg = [x.get_sizes()[0] for x in artists(fig, "sx-legend")]
    assert np.allclose(leg, [v / w[0] * a[0] for v in p.data["legend"]]) and leg


# ---- subgroups -------------------------------------------------------------------------------------------------------

def test_subgroups():
    c = C.subgroups(12)
    p = P.forest(c)
    fig = p.draw()
    polys = artists(fig, "sx-summary")
    assert len(polys) == 2 and len(artists(fig, "sx-pooled")) == 1
    for poly, g in zip(polys, c["groups"]):
        assert [poly.get_xy()[i][0] for i in (0, 1, 2)] == [g["fit"][k] for k in ("low", "estimate", "high")]
    kinds = [r["type"] for r in p.data["pages"][0]]
    assert kinds == ["group", *["study"] * 6, "summary"] * 2 + ["pooled", "prediction"]
    assert any(n.startswith("Test of subgroup differences: F(1, 10) = 4, p = ") for n in p.notes)
    assert len(artists(P.forest(c, {"group_prediction": True, "page_height": 14}).draw(), "sx-prediction")) == 3
    flat = P.forest(c, {"group": False})
    assert flat.order == list(range(1, 13)) and not flat.data["groups"]
    c["groups"][0]["fit"] = {"single": 1}
    c["groups"][1]["fit"] = C.withheld()
    c["regression"] = None
    c["moderator"]["withheld"] = [C.withheld("meta.mod.subgroup", "A subgroup has fewer than two studies")["withheld"]]
    p = P.forest(c)
    assert not artists(p.draw(), "sx-summary") and [g["reason"][:9] for g in p.data["groups"]] == ["One study", "Not shown"]
    assert any("No test of subgroup differences: A subgroup" in n for n in p.notes)


def test_MA028_funnel_groups_differ_by_marker():
    p = P.funnel(C.subgroups(30, ("A", "B", "C")))
    m = {x["group"]: x["marker"] for x in p.data["points"]}
    assert len(m) == 3 == len(set(m.values())) and {"A", "B", "C"} <= set(texts(p.draw()))
    many = P.funnel(C.subgroups(30, tuple("ABCDEFGH")))
    assert {x["marker"] for x in many.data["points"]} == {"o"} and "too many" in " ".join(many.notes)


# ---- leave-one-out -----------------------------------------------------------------------------------------------------

def test_leave_one_out_positions_against_the_reference():
    c, ref = C.loo_reference()
    p = P.leave_one_out(c)
    fig = p.draw()
    ax = axes(fig)
    seg, pts = artists(fig, "sx-intervals")[0].get_segments(), points(fig, "sx-estimates")
    assert len(seg) == len(pts) == 12
    for (x, y), g, s in zip(pts, seg, c["studies"]):
        r = ref[s["label"]]
        m = r["modified_kh"]
        assert (x, g[0][0], g[1][0]) == pytest.approx((r["estimate"], m["ci_lower"], m["ci_upper"]), abs=1e-12)
        row = [t for t in fig.texts if t.get_text() == s["label"]][0].get_position()[1] * fig.bbox.height
        assert abs(ax.transData.transform((0, y))[1] - row) < 0.5
        want = "{:.2f} [{:.2f}, {:.2f}]".format(r["ratio_estimate"], m["ratio_ci_lower"], m["ratio_ci_upper"])
        assert want in texts(fig) and want in [q[6] for q in p.table.rows]
    main, line = c["main"], artists(fig, "sx-reference")[0].get_xdata()
    assert set(line) == {main["estimate"]} and set(artists(fig, "sx-null")[0].get_xdata()) == {0}
    band = artists(fig, "sx-reference-band")[0].get_paths()[0].vertices[:, 0]
    assert (band.min(), band.max()) == (main["low"], main["high"])
    assert [artists(fig, "sx-pooled")[0].get_xy()[i][0] for i in (0, 1, 2)] == [main[k] for k in ("low", "estimate", "high")]
    assert "0.71 [0.56, 0.90]" in p.alt and "k = 12" in p.alt and "nothing was removed" in " ".join(p.notes)
    assert "Study left out" in texts(fig) and p.table.rows[0][2] == 11 and p.table.rows[-1][2] == 12


def test_MA027_18_leave_one_out_selects_the_study_and_removes_nothing():
    import copy

    c = C.leave_one_out(40)
    before = copy.deepcopy(c)
    p = P.leave_one_out(c, {"sort": "effect"})
    est = {x["row"]: x["fit"]["estimate"] for x in c["leave_one_out"]["fits"]}
    assert p.order == sorted(est, key=est.get) and set(p.order) == {s["row"] for s in c["studies"] if s["state"] == "included"}
    for row in p.order:
        page, (l, t, r, b) = p.locate(row)
        assert p.pick(page, (l + r) / 2, (t + b) / 2) == row
        assert p.tooltip(row).startswith(f"Without Study {row}\n") and p.tooltip(row).endswith(f"data row {row}")
    assert c == before
    w = P.leave_one_out(c, {"sort": "weight", "descending": True})
    weight = {s["row"]: s["weight"] for s in c["studies"]}
    assert [weight[r] for r in w.order] == sorted((weight[r] for r in w.order), reverse=True)


def test_leave_one_out_withheld_refits_and_states():
    c = C.leave_one_out(12)
    c["leave_one_out"]["fits"][3]["fit"] = C.withheld("meta.fit.warning", "The statistics package gave a warning")
    p = P.leave_one_out(c)
    fig = p.draw()
    assert len(points(fig, "sx-estimates")) == 11 and len(p.data["rows"]) == 12 and p.pick(0, 0.5, 0.5)
    assert "Not shown: The statistics package gave a warning" in texts(fig) and "1 analysis has no result" in p.alt
    assert p.table.rows[3][3:6] == [None] * 3 and "warning" in p.table.rows[3][7]
    assert_clean(fig)
    c["leave_one_out"] = C.withheld("meta.fit.loo_small", "Leave-one-out needs at least three studies")
    assert "at least three studies" in P.leave_one_out(c).reason
    c["leave_one_out"] = None
    assert "not requested" in P.leave_one_out(c).reason
    single = C.contract([C.study(1, -0.4, 0.3)], state="single")
    for q in (P.leave_one_out(c), P.leave_one_out(single), P.leave_one_out(C.too_many(1001)), P.leave_one_out({})):
        assert not q.ok and q.reason
        with pytest.raises(P.PlotUnavailable):
            q.draw()
    assert "only study" in P.leave_one_out(single).reason and "up to 1,000 studies" in P.leave_one_out(C.too_many(1001)).reason


@pytest.mark.parametrize("n, measure", [(3, "GEN"), (12, "MD"), (40, "RR"), (200, "RR")])
def test_leave_one_out_pages_and_overlap(n, measure):
    c = C.leave_one_out(n, measure=measure, long=True)
    p = P.leave_one_out(c)
    kinds = [[r["type"] for r in pg] for pg in p.data["pages"]]
    assert sum(k.count("study") for k in kinds) == len(c["leave_one_out"]["fits"])
    assert [k.count("pooled") for k in kinds] == [0] * (p.pages - 1) + [1]
    for i in range(p.pages) if p.pages <= 8 else (0, p.pages // 2, p.pages - 1):
        fig = p.draw(i)
        assert_clean(fig)
        assert artists(fig, "sx-reference") and artists(fig, "sx-reference-band") and "Study left out" in texts(fig)
    ET.fromstring(p.render("svg"))
    assert p.render("pdf") == p.render("pdf")
    z = P.leave_one_out(c, {"xlim": (0.8, 0.9)})
    assert artists(z.draw(), "sx-arrow-left") and [r["text"] for r in z.data["rows"]] == [r["text"] for r in p.data["rows"]]


def test_filtered_rows_are_counted_not_listed():
    c = C.many(30)
    for s in c["studies"][10:28]:
        C.no_effect(s, "excluded", "Rows are left out by the project's filters")
        s["reason_id"] = "meta.row.filtered"
    C.no_effect(c["studies"][29], "excluded", "Wrong population")
    for o, extra in (({}, 0), ({"show_excluded": True}, 1)):
        p = P.forest(c, o)
        s = " ".join(p.notes)
        assert not {r["row"] for r in p.data["rows"]} & set(range(11, 29)) and "18 rows are left out by the project's filters" in s
        assert len(p.data["rows"]) == 11 + extra and ("1 excluded or held row is" in s) == (not extra)
    for s in c["studies"][10:26]:
        s.update(reason_id="", state="held")
    p = P.forest(c, {"show_excluded": True})                                            # two filtered rows: listed
    assert {27, 28} <= set(p.order) and "filters" not in " ".join(p.notes)


# ---- MA-028: names, overlap, pages, accessibility ---------------------------------------------------------------------

@pytest.mark.parametrize("n, measure", [(1, "RR"), (2, "MD"), (12, "RR"), (12, "GEN"), (40, "MD"), (40, "OR"), (200, "RR")])
def test_MA028_no_text_overlap_with_long_names(n, measure):
    if n == 1:
        c = C.contract([C.study(1, -0.4, 0.3, label=C.LONG)], measure, state="single")
    else:
        c = C.many(n, measure, long=True)
    c["synthesis"]["question"].update(intervention="De-escalation training with weekly supervision",
                                      comparator="Usual care, waiting list or attention control")
    p = P.forest(c)
    for i in range(p.pages) if p.pages <= 8 else (0, 1, p.pages // 2, p.pages - 2, p.pages - 1):
        fig = p.draw(i)
        assert_clean(fig)
        assert min(t.get_fontsize() for t in fig.texts) >= 8
    seen = [r["row"] for pg in p.data["pages"] for r in pg if r["row"]]
    assert seen == list(range(1, n + 1))
    label = c["studies"][-1]["label"].strip()
    assert label in p.tooltip(n) and label in [r[1] for r in p.table.rows]
    if n > 1:
        f = P.funnel(c)
        assert_clean(f.draw())


def test_MA028_names_of_all_kinds():
    names = ["M\u00fcller-L\u00fcdenscheidt, \u00c5str\u00f6m & Nu\u00f1ez " * 2, "X" * 80, "\u738b\u5c0f\u660e\u7b49 2021 " * 8,
             "\u0418\u0432\u0430\u043d\u043e\u0432\u0430 \u0438 \u0441\u043e\u0430\u0432\u0442. 2019 " * 4, "Cost $5 & $x_1^2$ <b>bold</b>",
             "tab\tline\nbreak\x07 bell", "lone \ud800 surrogate", ""]
    c = C.contract([C.study(i + 1, -0.2 + 0.1 * i, 0.2, label=s) for i, s in enumerate(names)])
    p = P.forest(c)
    for i in range(p.pages):
        assert_clean(p.draw(i))
    svg = b"".join(p.render("svg", i) for i in range(p.pages))
    for i in range(p.pages):
        ET.fromstring(p.render("svg", i))
        assert p.render("pdf", i).startswith(b"%PDF")
    assert "$x_1^2$ &lt;b&gt;bold" in svg.decode("utf-8") and "row 8" in svg.decode("utf-8")


def test_MA028_long_titles_and_groups_stay_on_the_page():
    c = C.subgroups(12, tuple(f"{C.LONG}{x}" for x in "AB"))
    c["synthesis"]["question"]["outcome"] = C.LONG * 4
    o = {"stale_reasons": ("the data changed", "the question changed"), "tag": "SYNTHETIC TEACHING EXAMPLE " * 4}
    for p in (P.forest(c, o), P.funnel(c, o)):
        for i in range(p.pages):
            assert_clean(p.draw(i))
        assert any("NOT CURRENT" in t for t in texts(p.draw()))
    g = C.generic()
    g["synthesis"]["columns"]["moderator"] = C.LONG
    g["synthesis"]["question"]["outcome"] = C.LONG * 2
    assert_clean(P.bubble(g, o).draw())


def test_MA028_pages():
    p = P.forest(C.many(200))
    assert 5 < p.pages < 20
    kinds = [[r["type"] for r in pg] for pg in p.data["pages"]]
    assert all("pooled" not in k for k in kinds[:-1]) and kinds[-1][-2:] == ["pooled", "prediction"] and "study" in kinds[-1]
    lims = set()
    for i in range(p.pages):
        fig = p.draw(i)
        t = texts(fig)
        assert {"Study", "RR [95% CI]", "Weight", "Risk ratio", "Training", f"Page {i + 1} of {p.pages}"} <= set(t)
        assert fig.get_size_inches()[1] <= 11.01
        lims.add(tuple(axes(fig).get_xlim()))
        assert bool(artists(fig, "sx-pooled")) == (i == p.pages - 1)
    assert len(lims) == 1                                                              # one axis for all pages
    g = P.forest(C.subgroups(60))
    first = [pg[0] for pg in g.data["pages"]]
    assert all(r["type"] == "group" for r in first) and any("(continued)" in r["name"] for r in first)
    assert all(pg[-1]["type"] != "group" for pg in g.data["pages"])                    # no heading alone at the bottom


def _luminance(color):
    from matplotlib.colors import to_rgb

    v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in to_rgb(color)]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


@pytest.mark.parametrize("grey", [False, True])
def test_MA028_contrast_and_shapes(grey):
    o = {"grayscale": grey}
    figs = [P.forest(C.subgroups(12), o).draw(), P.funnel(C.many(12), o).draw(), P.bubble(C.generic(), o).draw()]
    for fig in figs:
        for t in fig.findobj(lambda a: hasattr(a, "get_text")):
            if t.get_text():
                assert 1.05 / (_luminance(t.get_color()) + 0.05) >= 4.5, t.get_text()
        for gid in ("sx-null", "sx-center", "sx-limit-low", "sx-prediction", "sx-line"):
            for a in artists(fig, gid):
                assert 1.05 / (_luminance(a.get_color()) + 0.05) >= 3
        for gid in ("sx-squares", "sx-intervals", "sx-points"):
            for a in artists(fig, gid):
                own = a.get_edgecolor() if gid != "sx-squares" and fig is not figs[1] else a.get_facecolor()
                assert 1.05 / (_luminance(own[0][:3]) + 0.05) >= 3
    f = figs[0]
    assert artists(f, "sx-null")[0].get_linestyle() == "--" and artists(f, "sx-prediction")[0].get_linestyle() == "-"
    assert _luminance(artists(f, "sx-summary")[0].get_facecolor()[:3]) == pytest.approx(1)      # open diamond
    if grey:
        for a in f.findobj(lambda a: hasattr(a, "get_facecolor")):
            c = np.atleast_2d(a.get_facecolor())
            assert not len(c) or np.ptp(c[:, :3], axis=1).max() < 1e-9


def test_MA028_zoom_and_reset():
    c = C.many(12)
    a, z, b = P.forest(c), P.forest(c, {"xlim": (0.5, 1.5)}), P.forest(c)
    assert [r["text"] for r in a.data["rows"]] == [r["text"] for r in z.data["rows"]]
    assert axes(z.draw()).get_xlim() == pytest.approx((math.log(0.5), math.log(1.5)))
    assert a.data == b.data and a.render("svg") == b.render("svg")
    away = P.forest(c, {"xlim": (5, 9)})
    assert not artists(away.draw(), "sx-squares") and not artists(away.draw(), "sx-null")
    assert len({y for _x, y in points(away.draw(), "sx-arrow-left")}) == 14
    assert_clean(away.draw())
    for bad in ((0, 2), (2, 1), (1, math.inf)):
        with pytest.raises(ValueError):
            P.forest(c, {"xlim": bad})
    with pytest.raises(ValueError):
        P.forest(c, {"sort": "p"})
    with pytest.raises(ValueError):
        P.forest(c, {"colour": "red"})


def test_MA028_export():
    ps = (P.forest(C.many(12)), P.funnel(C.many(12)), P.bubble(C.generic()))
    for p in ps:
        svg = p.render("svg")
        root = ET.fromstring(svg)
        t = ["".join(e.itertext()).strip() for e in root.iter("{http://www.w3.org/2000/svg}text")]
        assert p.title in t and p.alt in svg.decode("utf-8").replace("&lt;", "<")
        assert set(texts(p.draw())) <= set(t)
        pdf = p.render("pdf")
        assert b"/FontFile2" in pdf and b"/ToUnicode" in pdf and b"CreationDate" not in pdf
        png = p.render("png")
        w, h = p.sizes[0]
        px = (int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big"))
        assert abs(px[0] - 300 * w) <= 1 and abs(px[1] - 300 * h) <= 1
        assert svg == p.render("svg") and pdf == p.render("pdf") and p.render("png", dpi=80) == p.render("png", dpi=80)
    p = P.forest(C.many(60))
    pdf = p.render_pdf()
    assert pdf == p.render_pdf() and len(re.findall(rb"/Type /Page\b", pdf)) == p.pages
    with pytest.raises(InterruptedError):
        p.render_pdf(lambda i, n: False)
    with pytest.raises(ValueError):
        p.render("jpg")


def test_MA028_text_equivalent():
    c, _ref = C.from_reference("restraints|RR|REML")
    p = P.forest(c)
    assert "k = 12" in p.alt and "0.71 [0.56, 0.90]" in p.alt and "Risk ratio" in p.alt and "[0.41, 1.22]" in p.alt
    cols = p.table.columns
    for s, r in zip(c["studies"], p.table.rows):
        got = [r[cols.index(k)] for k in ("estimate", "ci_low", "ci_high", "weight_percent")]
        assert got == [s["shown"], s["low_shown"], s["high_shown"], 100 * s["weight"]]
    assert p.table.rows[-2][cols.index("shown")] == "0.71 [0.56, 0.90]"
    f = P.funnel(c)
    assert "k = 12" in f.alt and "0.71 [0.56, 0.90]" in f.alt and len(f.table.rows) == 12
    b = P.bubble(C.generic())
    assert "k = 12" in b.alt and len(b.table.rows) == 12


def test_pointing():
    for p, gid in ((P.forest(C.many(40)), "sx-squares"), (P.funnel(C.many(40)), "sx-points"), (P.bubble(C.generic()), "sx-points")):
        assert sorted(p.order) == sorted(set(p.order))
        for row in p.order:
            page, (l, t, r, b) = p.locate(row)
            assert p.pick(page, (l + r) / 2, (t + b) / 2) == row and p.tooltip(row).endswith(f"data row {row}")
        # the drawn marker lies in the box of its row
        fig = p.draw(0)
        ax = fig.axes[0]
        for a in artists(fig, gid):
            for x, y in a.get_offsets():
                u, v = fig.transFigure.inverted().transform(ax.transData.transform((x, y)))
                assert p.pick(0, u, 1 - v) is not None
        assert p.pick(0, 0.001, 0.001) is None and p.locate(99999) is None
    f = P.funnel(C.many(12))
    fig = f.draw()
    for x in f.data["points"]:
        u, v = fig.transFigure.inverted().transform(fig.axes[0].transData.transform((x["x"], x["se"])))
        assert f.pick(0, u, 1 - v) == x["row"]


# ---- states without a plot, extreme numbers ---------------------------------------------------------------------------

@pytest.mark.parametrize("make", [P.forest, P.funnel, P.bubble])
def test_refused_and_withheld_give_a_reason_only(make):
    why = C.withheld("meta.fit.failed", "The calculation did not succeed; no result is shown", "no convergence")["withheld"]
    for state in ("refused", "withheld"):
        p = make(C.many(12, state=state, refusal=why))
        assert not p.ok and p.pages == 0 and "did not succeed" in p.reason and not p.data and p.table is None
        with pytest.raises(P.PlotUnavailable, match="did not succeed"):
            p.draw()
        with pytest.raises(P.PlotUnavailable):
            p.render("png")
    # a refusal before the rows were read has no studies at all
    assert not make({"schema": P.SCHEMA, "state": "refused", "refusal": why}).ok
    assert not make({}).ok and not make(None).ok


def test_studies_stay_visible_when_only_the_pooling_is_refused():
    c = C.too_many(1001)
    p, f = P.forest(c), P.funnel(c)
    assert p.ok and f.ok and p.data["pooled"] is None and f.data["center"] is None and f.data["limits"] is None
    assert not artists(p.draw(p.pages - 1), "sx-pooled") and "up to 1,000 studies" in " ".join(p.notes)
    assert "up to 1,000 studies" in " ".join(f.notes) and "pooled" not in p.data["columns"]
    c["issues"].append({"id": "meta.dep.cohort", "level": "block"})                    # another finding also blocks
    assert not P.forest(c).ok


def test_ratios_that_cannot_be_written():
    s = [C.study(1, 800.0, 0.3), C.study(2, -900.0, 0.3), C.study(3, -0.2, 0.2), C.study(4, 0.1, 400.0), C.study(5, 0.0, 0.2)]
    p = P.forest(C.contract(s))
    r = [x["text"] for x in p.data["rows"]]
    assert r[0] == "too large [too large, too large]" and r[1].startswith("too small [too small") and r[3] == \
        "1.11 [too small, too large]"
    assert "cannot be written as a number" in " ".join(p.notes)
    assert_clean(p.draw())
    main = C.fit(-800.0, -801.0, 0.4)
    p = P.forest(C.contract([C.study(i, -800.0, 1.0) for i in range(1, 4)], main=main))
    assert p.data["pooled"]["text"] == "too small [too small, 1.49]"
    fig = p.draw()
    assert_clean(fig)
    assert not any(re.search(r"(?<![\d.])0\.00\b|inf|nan", t) for t in texts(fig) if "[" in t)


@pytest.mark.parametrize("y, se", [(1e9, 1e8), (1e-7, 1e-8), (0.0, 0.2), (1e200, 1e199), (0.3, 1e-9)])
def test_extreme_differences_still_draw(y, se):
    c = C.contract([C.study(i, y * (1 + 0.1 * i), se, False) for i in range(1, 5)], "GEN", main=C.fit(y, y - se, y + se, False),
                   prediction=C.withheld("meta.pi.unavailable", "No prediction interval", "4 studies"))
    p = P.forest(c)
    assert_clean(p.draw())
    f = P.funnel(c)
    assert f.ok or "too large" in f.reason
    if f.ok:
        assert_clean(f.draw())


def test_outliers_do_not_squeeze_the_other_studies():
    c = C.many(12)
    c["studies"][0].update(C.study(1, 9.0, 0.3, weight=0.05))
    p = P.forest(c)
    lo, hi = p.data["xlim"]
    assert hi - lo < 4 and [r["row"] for r in p.data["rows"] if not r["inside"]] == [1]
    assert len(points(p.draw(), "sx-arrow-right")) == 1 and p.data["rows"][0]["text"].startswith("8103.08 [")


def test_contract_is_not_changed():
    import copy

    for make, c in ((P.forest, C.subgroups(12)), (P.funnel, C.subgroups(12)), (P.bubble, C.generic())):
        before = copy.deepcopy(c)
        p = make(c)
        p.draw()
        assert c == before


def test_MA035_ten_thousand_rows():
    import tracemalloc

    c = C.too_many(10000)
    tracemalloc.start()
    p = P.forest(c)
    base = tracemalloc.get_traced_memory()[0]
    seen = [r["row"] for pg in p.data["pages"] for r in pg]
    assert seen == list(range(1, 10001)) and p.locate(9999)[0] == p.pages - 1
    for i in (0, p.pages // 2, p.pages - 1):
        assert p.draw(i).get_size_inches()[1] <= 11.01
    grown = tracemalloc.get_traced_memory()[0] - base
    tracemalloc.stop()
    assert grown < 20e6                                                                # pages are not kept
    f = P.funnel(c)
    assert len(f.data["points"]) == sum(1 for s in c["studies"] if s["yi"] is not None)
    assert f.render("png", dpi=80).startswith(b"\x89PNG")
