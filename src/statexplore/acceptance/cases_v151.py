"""Acceptance case of SX-ACC-1.5.1-1 (v1.5.1 corrective release): X151, executed inside the application that runs the
kit (the frozen executable for a kit run). It replays the v1.5.1 corrections of the post-release audit of v1.5.0
(SX150-AUD-001 ... -023, V150-REV-06 / SIM11, docs/v1.5.1/WS_*_NOTES.md) on synthetic data built here or on the pinned
V15-PF02 reference input embedded in the application (`v150_data`, SHA-256 verified at use). No R is needed: every
check is a pure application route, and every expected value is independent of the code under test:

  X151.mcar.shift_invariance   Little's MCAR on V15-PF02 + 1e8 (every column) and with x1 x 2^20 (exact binary64
                               transforms): d2 / df / p equal the native V15-PF02 tight reference (norm::em.norm +
                               Little d2) within the predeclared tolerance, EM converges well inside its limit (AUD-001).
  X151.mcar.constant_refused   an observed column made constant: typed refusal mi.mcar.singular_covariance naming the
                               variable, no statistic (AUD-002).
  X151.category.identity       text levels "01" and "1" stay distinct: observed-vs-missing proportions = closed-form
                               counts; declaring "01" missing keeps level "1" in the frozen metadata (AUD-005).
  X151.route.one_sided         pooled one-sample t, alternative greater / less / two-sided: p and the one-sided bound
                               = native mice::pool.scalar + pt / qt (pinned below, rel 1e-9); labelled columns (AUD-007).
  X151.route.group_imputed     t-test / TOST / noninferiority with an imputed group variable: refused before R with
                               mi.option.group_imputed (AUD-008).
  X151.route.tost_display      pooled TOST record: the equivalence table is on the standard display with both one-sided
                               p values = native pt on the pool.scalar values (pinned) and the matching conclusion
                               (AUD-013).
  X151.route.tukey_refused     MI ANOVA post-hoc Tukey refused with mi.option.posthoc_tukey and not offered; Holm /
                               Bonferroni / none accepted (AUD-014).
  X151.store.reserved_names    a set whose data have user columns row_id, .imp, .id round-trips byte-exactly
                               (archive bytes -> set) and the long export keeps every user value with collision-free
                               metadata names (AUD-020 / -021).
  X151.store.damaged_status    a set archive with one member changed: replay unavailable (mi.store.integrity, not
                               verified, recorded status kept); the intact copy is available and verified (AUD-022 /
                               -023).
  X151.teach.sim11_level       SIM11 at alpha 0.1: the interval is the 80% pooled-t interval of the first simulated
                               sample = native t.test(conf.level = 0.8) (pinned, rel 1e-10), labelled 80% (AUD-016).
  X151.design.edu_recruitment  research-design counts at exact whole-number boundaries = independent integer arithmetic
                               (fractions on the entered decimals); educational code recruits every arm (AUD-015 /
                               SX151-TEACH-A01).
  X151.p_phrase                p text never reads "= <" (underflow, adjusted p, APA); ordinary p unchanged (AUD-018).

The pinned native values below were produced by docs/v1.5.1/KIT_X151_ORACLE.md (R 4.6.2, mice 3.20.0).
"""
from __future__ import annotations

import io
import json
import math
import zipfile
from fractions import Fraction

from .cases_a7 import _guarded

X151_CHECKS = [
    ("X151.mcar.shift_invariance", "Little's MCAR on V15-PF02 shifted by 1e8 / x1 scaled by 2^20 = the native tight "
                                   "reference (predeclared tolerance); EM converges in < 1000 iterations"),
    ("X151.mcar.constant_refused", "a constant observed column: typed refusal mi.mcar.singular_covariance, no statistic"),
    ("X151.category.identity", "text levels '01' / '1' distinct in observed-vs-missing comparisons (closed-form "
                               "proportions); declaring '01' missing keeps level '1'"),
    ("X151.route.one_sided", "pooled one-sample t greater / less / two-sided: p and bound = native pool.scalar + pt / qt; "
                             "one-sided columns labelled"),
    ("X151.route.group_imputed", "imputed group membership refused before R with mi.option.group_imputed"),
    ("X151.route.tost_display", "pooled TOST: equivalence table displayed, one-sided p = native, conclusion matches"),
    ("X151.route.tukey_refused", "MI ANOVA Tukey refused (mi.option.posthoc_tukey) and not offered; Holm / Bonferroni / "
                                 "none accepted"),
    ("X151.store.reserved_names", "user columns row_id / .imp / .id: set round trip exact, long export keeps every user "
                                  "value with collision-free metadata names"),
    ("X151.store.damaged_status", "damaged set archive: replay unavailable (mi.store.integrity, not verified); intact "
                                  "copy available and verified"),
    ("X151.teach.sim11_level", "SIM11 alpha 0.1: 80% interval = native t.test(conf.level = 0.8), labelled 80%"),
    ("X151.design.edu_recruitment", "design counts at exact boundaries = independent integer arithmetic; educational "
                                    "code recruits every arm"),
    ("X151.p_phrase", "p text never '= <' (underflow, adjusted, APA); ordinary p unchanged"),
]
CHECK_IDS = {"X151": [c for c, _ in X151_CHECKS]}
_NAME = dict(X151_CHECKS)

# native references (R 4.6.2, mice 3.20.0; docs/v1.5.1/KIT_X151_ORACLE.md): one-sample t on y = 1..9 + one missing
# value completed as 4 / 6 (Q = 4.9 / 5.1, U = var / 10, df.complete 9), mu = 3.3
NATIVE_T1 = {"qbar": 5.0, "se": 0.84063468086123272, "df": 7.089840019383618,
             "p": {"greater": 0.04116841347301356, "less": 0.95883158652698641, "two.sided": 0.08233682694602712},
             "lower_greater": 3.4103825726850059, "upper_less": 6.5896174273149946}
# pooled TOST (Q = 0.05 / 0.07, U = 0.01 / 0.01, df.complete 6): one-sided p (lower, upper) for margins +-1 and +-0.1
NATIVE_TOST = {1.0: (0.00012431000130630327, 0.00020945307236541996), 0.1: (0.090972824599854896, 0.35570395947732031)}
# SIM11 (n 12, delta 0.2, alpha 0.1, reps 100, seed 7): t.test(y1, x1, var.equal = TRUE, conf.level = 0.8)$conf.int
NATIVE_SIM11_CI80 = (-0.43111924384064082, 0.37209501142502177)


def case_x151(ctx) -> None:
    """The v1.5.1 corrections (see the module text)."""
    for cid, fn in ((X151_CHECKS[0][0], _mcar_shift), (X151_CHECKS[1][0], _mcar_constant),
                    (X151_CHECKS[2][0], _category), (X151_CHECKS[3][0], _one_sided),
                    (X151_CHECKS[4][0], _group_imputed), (X151_CHECKS[5][0], _tost),
                    (X151_CHECKS[6][0], _tukey), (X151_CHECKS[7][0], lambda check: _store_names(ctx, check)),
                    (X151_CHECKS[8][0], _store_damaged), (X151_CHECKS[9][0], _sim11),
                    (X151_CHECKS[10][0], _design), (X151_CHECKS[11][0], _p_phrase)):
        _guarded(ctx, [(cid, _NAME[cid])], fn)


# ==== helpers ===========================================================================================================
def _ds(raw, text=(), nominal=()):
    from ..core.dataset import Dataset, SourceInfo
    from ..core.variables import Measure, Storage, VariableMeta, make_alias

    metas = [VariableMeta(c, make_alias(i), Storage.STRING if c in text else Storage.NUMERIC,
                          Measure.NOMINAL if (c in text or c in nominal) else Measure.CONTINUOUS)
             for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path="kit_x151.csv", format="csv"))


def _close(a, e, rel) -> bool:
    return a is not None and abs(float(a) - e) <= rel * abs(e)


class _NoR:
    """A worker that must never be reached: the route refuses before R."""

    def run(self, *a, **k):
        raise AssertionError("R reached although the route must refuse first")


# ==== MCAR ==============================================================================================================
def _mcar(raw):
    from ..mi.mcar import little_mcar
    from ..mi.missingness import freeze_view

    return little_mcar(freeze_view(_ds(raw), list(raw.columns)))


def _mcar_shift(check) -> None:
    import pandas as pd

    from . import v150_data

    raw = pd.read_csv(io.BytesIO(v150_data.load("PF02_MCAR_CSV")))
    exp = json.loads(v150_data.load("PF02_EXPECTED_JSON"))["pf02_mcar"]["tight"]
    tol = json.loads(v150_data.load("MI_DEFAULTS_JSON"))["mcar_little"]["tolerance_vs_tight_native"]
    shifted = raw + 1e8
    scaled = raw.assign(x1=raw["x1"] * 2.0 ** 20)
    assert (shifted - 1e8).equals(raw) and scaled.assign(x1=scaled["x1"] / 2.0 ** 20).equals(raw)   # exact transforms
    got = []
    for name, frame in (("shift_all_1e8", shifted), ("scale_x1_2^20", scaled)):
        r = _mcar(frame)
        ok = (r.status == "ok" and r.df == exp["df"] and r.n_patterns == exp["n_patterns"]
              and abs(r.statistic - exp["statistic"]) <= tol["statistic_abs"] + tol["statistic_rel"] * abs(exp["statistic"])
              and abs(r.p_value - exp["p_value"]) <= tol["p_rel"] * exp["p_value"] and r.em_iterations < 1000)
        got.append((name, ok, r.status, r.statistic, r.df, r.em_iterations))
    check("X151.mcar.shift_invariance", _NAME["X151.mcar.shift_invariance"], [True, True], [g[1] for g in got],
          tol=json.dumps(tol), evidence=f"native d2 {exp['statistic']!r} df {exp['df']}; app {got}")


def _mcar_constant(check) -> None:
    import pandas as pd

    from . import v150_data

    raw = pd.read_csv(io.BytesIO(v150_data.load("PF02_MCAR_CSV")))
    raw = raw.assign(x1=raw["x1"].where(raw["x1"].isna(), 1.0))
    r = _mcar(raw)
    check("X151.mcar.constant_refused", _NAME["X151.mcar.constant_refused"],
          ("refused", "mi.mcar.singular_covariance", True, None, None),
          (r.status, r.capability_id, "x1" in (r.reason or ""), r.statistic, r.p_value), evidence=r.reason or "")


# ==== category identity =================================================================================================
def _category(check) -> None:
    import numpy as np
    import pandas as pd

    from ..mi.missingness import MissingSpec, freeze_view, group_comparisons

    x = [None, None, 1.0, 2.0, 3.0, None]
    cat = ["01", "1", "01", "1", "1", "01"]
    raw = pd.DataFrame({"x": [np.nan if v is None else v for v in x], "category": cat})
    view = freeze_view(_ds(raw, ("category",)), list(raw))
    cmp = group_comparisons(view, indicators=["x"], compared=["category"])
    miss = [v is None for v in x]
    want, got = {}, {}
    for lev in ("01", "1"):
        gm = [c for m, c in zip(miss, cat) if m]
        go = [c for m, c in zip(miss, cat) if not m]
        want[lev] = (Fraction(sum(c == lev for c in gm), len(gm)), Fraction(sum(c == lev for c in go), len(go)))
        row = cmp[cmp.level == lev].iloc[0]
        got[lev] = (row.estimate_missing_group, row.estimate_observed_group)
    props_ok = all(abs(got[k][i] - float(want[k][i])) <= 1e-15 for k in want for i in (0, 1))
    v2 = freeze_view(_ds(raw, ("category",)), list(raw), MissingSpec.make(declared={"category": ["01"]}))
    check("X151.category.identity", _NAME["X151.category.identity"],
          (True, {"01", "1"}, ("1",), [None, "1", None, "1", "1", None]),
          (props_ok, set(view.var("category").levels), tuple(v2.var("category").levels),
           v2.values["category"].tolist()), tol="abs 1e-15",
          evidence=f"expected {[(k, str(a), str(b)) for k, (a, b) in want.items()]}, app {got}")


# ==== pooled routes =====================================================================================================
def _one_sided(check) -> None:
    import numpy as np
    import pandas as pd

    from ..mi import records
    from ..mi import routes as R

    d = _ds(pd.DataFrame({"y": [1., 2., 3., 4., 5., 6., 7., 8., 9., np.nan]}))
    frames = [d.raw.fillna({"y": v}) for v in (4., 6.)]
    bad = []
    for alt in ("greater", "less", "two.sided"):
        fits = [{"status": "ok", "rows": [str(i) for i in f.index], "n": len(f), "est": [float(np.mean(f.y))],
                 "V": [[float(np.var(f.y, ddof=1) / len(f))]], "df_com": len(f) - 1, "levels": {}} for f in frames]
        spec = R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": 3.3, "alternative": alt, "conf": .95},
                                level=.95)
        rec = R.assemble(d, spec, R.prepare(d, spec, frames)["route"], {"fits": fits}, R.SetIdentity(), 2)
        t = rec["terms"][0]
        ok = (rec["status"] == "ok" and t["alternative"] == alt and _close(t["qbar"], NATIVE_T1["qbar"], 1e-12)
              and _close(t["se"], NATIVE_T1["se"], 1e-9) and _close(t["df"], NATIVE_T1["df"], 1e-9)
              and _close(t["p"], NATIVE_T1["p"][alt], 1e-9))
        cols = records.display(records.seal(rec))["pooled"]["columns"]
        if alt == "greater":
            ok = ok and _close(t["ci_low"], NATIVE_T1["lower_greater"], 1e-9) and t["ci_high"] == "Inf" \
                and cols[6] == "p (one-sided, greater)"
        elif alt == "less":
            ok = ok and t["ci_low"] == "-Inf" and _close(t["ci_high"], NATIVE_T1["upper_less"], 1e-9) \
                and cols[6] == "p (one-sided, less)"
        else:
            ok = ok and cols[6] == "p"
        if not ok:
            bad.append((alt, t.get("p"), t.get("ci_low"), t.get("ci_high"), cols))
    check("X151.route.one_sided", _NAME["X151.route.one_sided"], [], bad, tol="rel 1e-9",
          evidence=f"native {NATIVE_T1}")


def _group_imputed(check) -> None:
    import pandas as pd

    from ..mi import routes as R

    g = _ds(pd.DataFrame({"y": [1., 2., 3., 4., 5., 6., 7., 8.], "g": ["A", "A", "A", "B", "B", "B", "A", None]}),
            ("g",))
    frames = [g.raw.fillna({"g": v}) for v in ("A", "B")]
    got = []
    for key, opts in (("t_independent", {}), ("t_welch", {}),
                      ("equivalence_tost", {"design": "welch", "lower": -1.0, "upper": 1.0}),
                      ("noninferiority", {"design": "welch", "margin": -1.0})):
        spec = R.MIAnalysisSpec(key, {"dependent": ["y"], "group": ["g"]}, opts)
        try:
            R.prepare(g, spec, frames)
            pre = "accepted"
        except R.RouteRefusal as e:
            pre = e.capability_id
        rec = R.run(_NoR(), g, spec, frames, R.SetIdentity())
        got.append((key, pre, rec.get("status"), rec.get("capability_id")))
    want = [(k, "mi.option.group_imputed", "refused", "mi.option.group_imputed") for k, *_ in got]
    check("X151.route.group_imputed", _NAME["X151.route.group_imputed"], want, got)


def _tost(check) -> None:
    import pandas as pd

    from ..core import numfmt
    from ..mi import records
    from ..mi import results as RS
    from ..mi import routes as R

    g = _ds(pd.DataFrame({"y": [1., 2., 3., 4., 5., 6., 7., 8.], "g": ["A"] * 4 + ["B"] * 4}), ("g",))
    got, want = [], []
    for b, (pl, pu) in NATIVE_TOST.items():
        sp = R.MIAnalysisSpec("equivalence_tost", {"dependent": ["y"], "group": ["g"]},
                              {"design": "welch", "alpha": .05, "lower": -b, "upper": b})
        f = {"status": "ok", "rows": [str(i) for i in range(8)], "n": 8, "est": [0.05], "V": [[0.01]], "df_com": 6,
             "levels": {}}
        rec = R.assemble(g, sp, R.route_for("equivalence_tost"), {"fits": [f, {**f, "est": [0.07]}]},
                         R.SetIdentity(), 2, df_rule="min")
        disp = records.display(records.seal(rec))
        row = disp["margin_test"]["rows"][0]
        names = [t.name for t in RS._tables(disp)]
        mx = max(pl, pu)
        want.append((True, numfmt.fmt_p(pl, log10_p=math.log10(pl)), numfmt.fmt_p(pu, log10_p=math.log10(pu)),
                     numfmt.fmt_p(mx, log10_p=math.log10(mx)), True,
                     "equivalence demonstrated (both one-sided pooled tests reject)" if mx < .05
                     else "equivalence not demonstrated"))
        got.append(("Equivalence / noninferiority test (pooled)" in names, row[4], row[5], row[6],
                    "90% CI" in disp["margin_test"]["columns"][7], row[-1]))
    check("X151.route.tost_display", _NAME["X151.route.tost_display"], want, got,
          tol="shown p = numfmt of the native value", evidence=f"native {NATIVE_TOST}")


def _tukey(check) -> None:
    import pandas as pd

    from ..analysis.builders import BY_KEY
    from ..mi import routes as R

    d = _ds(pd.DataFrame({"y": [float(i) for i in range(1, 13)], "g": ["A", "A", "B", "B", "C", "C"] * 2,
                          "h": ["u"] * 6 + ["v"] * 6}), ("g", "h"))
    frames = [d.raw.copy(), d.raw.copy()]
    got = []
    for key, variables in (("anova_oneway", {"dependent": ["y"], "factors": ["g"]}),
                           ("anova_factorial", {"dependent": ["y"], "factors": ["g", "h"]})):
        try:
            R.prepare(d, R.MIAnalysisSpec(key, variables, {"adjust": "tukey"}), frames)
            tk = "accepted"
        except R.RouteRefusal as e:
            tk = e.capability_id
        others = []
        for adj in ("holm", "bonferroni", "none"):
            try:
                R.prepare(d, R.MIAnalysisSpec(key, variables, {"adjust": adj}), frames)
                others.append(adj)
            except R.RouteRefusal as e:
                others.append(e.capability_id)
        adjust = next(o for o in BY_KEY[key].options if o.key == "adjust")
        offered = [c[0] for c in R.mi_option_choices(key, "adjust", adjust.choices)]
        got.append((key, tk, others, offered))
    want = [(k, "mi.option.posthoc_tukey", ["holm", "bonferroni", "none"], ["holm", "bonferroni", "none"])
            for k, *_ in got]
    check("X151.route.tukey_refused", _NAME["X151.route.tukey_refused"], want, got)


# ==== imputation-set storage ============================================================================================
def _reserved_set(row_id: bool = True):
    import numpy as np
    import pandas as pd

    from ..mi import missingness, store
    from ..mi import plan as PL

    names = ["row_id", ".imp", ".id", "x", "y"]
    df = pd.DataFrame({"row_id": [1001.1, 1002.2, 1003.3, 1004.1, 1005.2, 1006.3, 1007.1, 1008.2],
                       ".imp": [50.5, 41.25, 60.0, 55.75, 47.5, 52.0, 39.5, 58.25],
                       ".id": [1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0],
                       "x": [0.5, -1.25, 0.75, 2.0, -0.5, 1.5, -2.0, 0.25],
                       "y": [1.0, np.nan, 2.5, 3.0, np.nan, 2.0, 0.5, 1.75]})
    if not row_id:                   # the layout a v1.5.0 set could store (the damaged-status check is independent of it)
        df, names = df.drop(columns="row_id"), names[1:]
    ds = _ds(df)
    view = missingness.freeze_view(ds, names)
    plan = PL.recommend(view, ["y"], auxiliaries=names[:-1]).plan.with_m(2)
    chains = [{"status": "ok", "stream": i + 1, "imputed": {"y": np.array([0.5 + i, -0.25 - i])}} for i in range(2)]
    s = store.build(plan=plan, view=view, chains=chains, status="complete", status_reason="", engine_info={},
                    inputs={}, estimate={}, elapsed_s=0.0)
    return df, names, s


def _store_names(ctx, check) -> None:
    import pandas as pd

    from ..mi import store

    df, names, s = _reserved_set()
    back = store.from_bytes(s.to_bytes(), s.manifest_sha256)
    values_ok = list(back.original.columns) == names and back.row_ids().tolist() == list(range(len(df)))
    for k in (1, 2):
        c = back.completed(k)
        values_ok = values_ok and all(c[n].tolist() == df[n].tolist() for n in names[:-1]) \
            and c["y"].iloc[[1, 4]].tolist() == [0.5 + k - 1, -0.25 - (k - 1)]
    out = ctx.dir("store") / "long.csv"
    rec = back.export_long(out, store.ExportConsent(row_level=True))
    long = pd.read_csv(out, encoding="utf-8")
    user_ok = all(long[n].tolist() == df[n].tolist() * 2 for n in names[:-1])
    check("X151.store.reserved_names", _NAME["X151.store.reserved_names"],
          (True, [".sx_imp", ".sx_id"] + names, {"imputation": ".sx_imp", "row_id": ".sx_id"}, True,
           [1] * len(df) + [2] * len(df)),
          (values_ok, list(long.columns), rec.get("metadata_columns"), user_ok, long[".sx_imp"].tolist()),
          evidence=f"manifest {s.manifest_sha256[:16]}..., schema {s.manifest.get('schema')}")


def _store_damaged(check) -> None:
    import sqlite3

    from ..mi import store

    _df, _names, s = _reserved_set(row_id=False)
    blob = s.to_bytes()
    zin = zipfile.ZipFile(io.BytesIO(blob))
    member = next(n for n in zin.namelist() if n.startswith("imp_"))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:      # a valid ZIP with one member's bytes changed
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == member:
                data = bytes([data[0] ^ 0x01]) + data[1:]
            zout.writestr(info, data)
    bad = buf.getvalue()
    con = sqlite3.connect(":memory:")
    con.execute(store.PROJECT_TABLE_DDL)
    con.executemany("INSERT INTO imputation_sets VALUES (?,?,?,?,?,?)",
                    [(0, "intact", s.manifest_sha256, "complete", blob, None),
                     (1, "damaged", s.manifest_sha256, "complete", bad, None)])
    ps = store.ProjectSets.read(con)
    ok_rs, bad_rs = ps.replay_status("intact"), ps.replay_status("damaged")
    check("X151.store.damaged_status", _NAME["X151.store.damaged_status"],
          ((True, True), (False, False, "mi.store.integrity", "complete")),
          ((ok_rs.get("available"), ok_rs.get("verified")),
           (bad_rs.get("available"), bad_rs.get("verified"), bad_rs.get("capability_id"), bad_rs.get("recorded_status"))),
          evidence=f"changed member {member}; reason {bad_rs.get('reason')}")


# ==== teaching / design / p text ========================================================================================
def _sim11(check) -> None:
    from ..teaching_library import simulate as sim

    r = sim.run("SIM11", {"n": 12, "delta": 0.2, "alpha": 0.1, "reps": 100}, seed=7)
    o = r.one_sample
    lo, hi = NATIVE_SIM11_CI80
    ok = (abs(o.get("ci_low", math.nan) - lo) <= 1e-10 * abs(lo) + 1e-12
          and abs(o.get("ci_high", math.nan) - hi) <= 1e-10 * abs(hi) + 1e-12)
    labels = (r.labels.get("ci_low", ""), r.labels.get("ci_high", ""))
    check("X151.teach.sim11_level", _NAME["X151.teach.sim11_level"],
          (True, 0.8, False, True, False, True),
          (ok, round(o.get("ci_level", 0.0), 12), "ci90_low" in o, all("80%" in x for x in labels),
           any("90%" in v for v in r.labels.values()), "not simulated here" in sim.CATALOG["SIM11"].assumptions),
          tol="rel 1e-10", evidence=f"app ({o.get('ci_low')!r}, {o.get('ci_high')!r}) vs native {NATIVE_SIM11_CI80}")


def _plan_counts(design, n, ratio=1.0, k=1, attrition=0.0, cluster_size=1, icc=0.0) -> dict:
    """Independent whole-number plan for analysable size n (exact rationals on the ENTERED decimals)."""
    F = lambda v: Fraction(repr(float(v)))     # noqa: E731
    arms = [n, math.ceil(F(ratio) * n)] if design in ("two_t", "two_prop") else [n // k] * k if design == "anova" else [n]
    rec = [math.ceil(Fraction(a) / (1 - F(attrition))) for a in arms]
    out = {"n2": arms[1] if design in ("two_t", "two_prop") else 0, "recruited": sum(rec)}
    if cluster_size > 1:
        de = 1 + (cluster_size - 1) * F(icc)
        out["clusters_per_arm"] = [math.ceil(r * de / cluster_size) for r in rec]
    return out


def _design(check) -> None:
    from ..design.power import DesignSpec, report
    from ..export.edu_code import EXACT_EQUIVALENT, for_result

    cases = [(dict(design="one_t", effect=0.5, attrition=0.3), 21),                  # 21 / 0.7 = 30 exactly
             (dict(design="one_t", effect=0.5, attrition=0.07), 465),               # 465 / 0.93 = 500
             (dict(design="two_t", effect=0.4, ratio=1.1), 50),                     # 1.1 x 50 = 55
             (dict(design="two_t", effect=0.4, ratio=2.2), 25),                     # 2.2 x 25 = 55
             (dict(design="one_t", effect=0.3, cluster_size=2, icc=0.1), 100),      # 100 x 1.1 / 2 = 55
             (dict(design="two_t", effect=0.5, ratio=2.0, attrition=0.2, cluster_size=10, icc=0.05), 60)]
    want, got = [], []
    for kw, n in cases:
        rep = report(DesignSpec(**kw), n)["power_at_n"]
        o = _plan_counts(kw["design"], n, **{k: v for k, v in kw.items() if k not in ("design", "effect")})
        want.append(o)
        g = {"n2": rep["counts"]["n2"], "recruited": rep["counts"]["recruited"]}
        if "clusters_per_arm" in o:
            g["clusters_per_arm"] = list(rep["cluster"]["clusters_per_arm"])
        got.append(g)
    edu = for_result(None, design=report(DesignSpec("two_t", 0.5, ratio=2.0, attrition=0.2, cluster_size=10,
                                                    icc=0.05)))
    code_ok = "recruit <- function(x) ceiling(x * 5 / 4)" in edu.code and "plan_at(n)" in edu.code
    check("X151.design.edu_recruitment", _NAME["X151.design.edu_recruitment"], (want, EXACT_EQUIVALENT, True),
          (got, edu.status, code_ok), tol="exact integers")


def _p_phrase(check) -> None:
    from ..analysis.reporting import Fact
    from ..core import numfmt
    from ..teaching_library import render

    phrases = (numfmt.p_phrase(0.0, log10_p=-412.345), numfmt.p_phrase(1e-301), numfmt.p_phrase(0.5),
               numfmt.p_phrase(1.2e-7))
    lines = [render.fact_line(Fact("t", "effect", p=0.0, log10_p=-400.0), s, 0.95) for s in ("apa7", "clinical", "general")]
    lines += [render.fact_line(Fact("t", "effect", p=0.2, p_adj=("holm", 0.0)), s, 0.95)
              for s in ("apa7", "clinical", "general")]
    ordinary = [render.fact_line(Fact("t", "effect", p=0.0123), s, 0.95) for s in ("apa7", "general")]
    check("X151.p_phrase", _NAME["X151.p_phrase"],
          (("p < 1e-300 (log10 p = -412.35)", "p < 1e-300", "p = 0.5000", "p = 1.20e-07"), [],
           "effect: p < .001", ["effect: p = .012", "effect: p = 0.0123"]),
          (phrases, [x for x in lines if "= <" in x or "= >" in x], lines[0], ordinary))


CASES = [("X151", case_x151)]
