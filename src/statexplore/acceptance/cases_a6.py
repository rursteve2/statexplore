"""Acceptance case A6 (SX-ACC-1.4.0a6-1): the alpha.6 corrections of the consolidated alpha.5 directive.

One check (or more) per correction, on SYNTHETIC data the case generates deterministically (bytes pinned in
`contract.GENERATED_FIXTURES`, check A6.fixtures), real R fits through the application's own code, and pinned reference
data embedded in the application (`a6_data.py`: a genuine alpha.5 typed record, rows of the external A6-MEQ-1 power
campaign). The historical project is the pinned kit fixture StatExplore_Test50S_Reproducibility.sxp (SX-ACC-1.6.0-1; the sanitized 50, OWN-160-14) (a copy is opened).

  EXT-A4-07  binding: valid -> verified; missing / empty / absent script fingerprint -> unverifiable; changed -> mismatch;
             a historical project still loads, its results unverifiable
  EXT-A5-03  typed schema 0.10 round trip through a saved project; a genuine 0.9 record still reads; a stripped one is refused
  EXT-A3-03  tenfold exposure and a non-PSD covariance in stored plot data refused
  EXT-A4-01  an extra incomplete drawn record refused (actual ggplot2 drawing)
  EXT-A5-01  same row ids, different data: multi-model comparison refused (same data accepted)
  EXT-A5-02  overflowing contrast refused before R; an edited native grid output refused (genuine accepted)
  EXT-A4-21  fold roster: valid verified, duplicated id / fit outside the training rows refused
  EXT-A5-04  one-way ANOVA group n / mean / SD from the complete cases (unequal groups, missing values, unused level)
  EXT-A3-07  Research Design: 10**400 and a Boolean refused with DesignError; valid minimal n kept
  REQ-12     proportion MDE refused below 5 expected events
  OD-1       mean TOST / noninferiority power and minimal n vs pinned A6-MEQ-1 rows (PowerTOST / TOSTER)
  OD-3       C56 survey rank supplement for a two-group native svyranktest
  OD-4       Mixed page: a NEW quadratic fit defaults to centred time; the API / stored spec stays raw
  EXT-A5-06  report export to an over-long destination refused before writing (Windows path rule enforced for the check)
  REQ-01     AMD Poisson exposure transferred to the full analysis (offset, identity verified, rate ratios)
  A6-I01     flexplot refused for a fitted payload by the render / export API, nothing written
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import random
import re
from pathlib import Path
from typing import Any

SEED = 20261207
CHECK_IDS = ["A6.fixtures", "A6.binding.valid", "A6.binding.missing_script", "A6.binding.changed_script",
             "A6.binding.historical", "A6.typed.round_trip", "A6.typed.v09_reads", "A6.plot.exposure_tenfold",
             "A6.plot.nonpsd", "A6.drawn.extra_record", "A6.compare.different_data", "A6.grid.overflow_before_r",
             "A6.grid.edited_output", "A6.split.roster", "A6.anova.groups", "A6.design.invalid_numbers",
             "A6.design.prop_mde_domain", "A6.equiv.power", "A6.c56.supplement", "A6.mixed.centred_default",
             "A6.export.long_path", "A6.amd.exposure", "A6.flexplot.fitted_refused"]


# ---- deterministic synthetic data (random.Random with a string seed: stable across Python versions) -----------------------
def _poisson(r: random.Random, lam: float) -> int:
    k, p, lim = 0, 1.0, math.exp(-lam)
    while True:
        p *= r.random()
        if p <= lim:
            return k
        k += 1


def _main(r: random.Random) -> list[str]:
    out = ["id,x,g,t,y,count"]
    for i in range(1, 141):
        x = round(r.gauss(0, 1), 4); g = r.choice("abc"); t = round(r.uniform(1, 6), 3)
        y = round(0.5 + x + 0.8 * (g == "b") + r.gauss(0, 1), 4)
        c = _poisson(r, math.exp(-0.3 + 0.35 * x + 0.4 * (g == "c")) * t)
        out.append(f"{i},{x!r},{g},{t!r},{y!r},{c}")
    return out


def _anova(r: random.Random) -> list[str]:
    out = ["id,g,y"]; i = 0
    for g, n in (("a", 20), ("b", 25), ("c", 18)):
        for _ in range(n):
            i += 1
            y = round(10 + {"a": 0, "b": 1.5, "c": -0.8}[g] + r.gauss(0, 2), 3)
            out.append(f"{i},{g},{'' if i % 9 == 0 else repr(y)}")       # missing outcomes in every group
    out.append(f"{i + 1},,12.5")                                         # missing group
    out += [f"{i + 2},d,", f"{i + 3},d,"]                                # a level without analysed rows
    return out


def _survey(r: random.Random) -> list[str]:
    out = ["stratum,psu,w,y,g"]
    for h in range(1, 5):
        for c in range(1, 6):
            u = r.gauss(0, 0.5)
            for _ in range(r.randint(6, 11)):
                g = r.choice(("ctl", "trt"))
                out.append(f"{h},{h * 10 + c},{round(r.uniform(0.5, 3.0), 4)!r},{round(1 + 0.6 * (g == 'trt') + u + r.gauss(0, 1), 4)!r},{g}")
    return out


def _expo(r: random.Random) -> list[str]:
    out = ["y,x,g,t"]
    for _ in range(300):
        x = round(r.gauss(0, 1), 4); g = r.randint(0, 1); t = round(r.uniform(0.2, 5.0), 4)
        out.append(f"{_poisson(r, t * math.exp(0.1 + 0.4 * x + 0.3 * g + 0.5 * x * g))},{x!r},{g},{t!r}")
    return out


def _calendar(r: random.Random) -> list[str]:
    out = ["id,year,y"]
    for i in range(1, 31):
        u = r.gauss(0, 1)
        for yr in range(2000, 2012, 2):
            out.append(f"{i},{yr},{round(20 + u + 0.5 * (yr - 2006) - 0.08 * (yr - 2006) ** 2 + r.gauss(0, 1), 4)!r}")
    return out


GENERATORS = {"a6_main.csv": _main, "a6_anova.csv": _anova, "a6_survey.csv": _survey, "a6_expo.csv": _expo,
              "a6_calendar.csv": _calendar}


def write_fixtures(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, fn in GENERATORS.items():
        p = folder / name
        p.write_bytes(("\n".join(fn(random.Random(f"{SEED}:{name}"))) + "\n").encode("ascii"))
        out[name] = p
    return out


def _imp(path: Path, measures: dict[str, str]):
    from ..core.importers import CsvOptions, import_file

    ds = import_file(path, csv_options=CsvOptions(delimiter=",", encoding="utf-8"))
    for v, m in measures.items():
        ds.set_variable_field(v, "measure", m)
    return ds


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _err(fn) -> str:
    """'' when fn() returns, else '<ExceptionType>: <message>'."""
    try:
        fn()
    except Exception as e:      # noqa: BLE001 - the type and text are the evidence
        return f"{type(e).__name__}: {e}"
    return ""


class _Spy:
    """A worker stand-in: counts calls and returns a fixed result (proves a refusal happened before R)."""
    def __init__(self, result: Any = None):
        self.calls, self.result = 0, result

    def run(self, code, packages=(), timeout=0):
        self.calls += 1
        return type("Resp", (), {"result": copy.deepcopy(self.result), "warnings": [], "versions": {}})()


def case_a6(ctx) -> None:
    """The alpha.6 corrections (see the module text)."""
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..analysis.session import RSession
    from . import a6_data, contract

    files = write_fixtures(ctx.dir("data"))
    ctx.check("A6.fixtures", "generated synthetic fixtures equal the pinned SHA-256",
              {n: contract.GENERATED_FIXTURES[n] for n in GENERATORS}, {n: _sha(p) for n, p in files.items()})
    ds = _imp(files["a6_main.csv"], {"x": "continuous", "g": "nominal", "t": "continuous", "y": "continuous", "count": "continuous"})
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))

        def fit(key, roles, opts=None, d=None):
            res, art = run_analysis(ses, d or ds, BY_KEY[key], roles, opts or {})
            if res.status.value not in ("ok", "warning"):
                raise RuntimeError(f"{key} fit failed: {res.messages}")
            return res, art

        lm, lm_art = fit("lm", {"dependent": ["y"], "predictors": ["x"]}, {"predict_at": "x = 0, 8"})
        _binding(ctx, lm, ds)
        _typed(ctx, ds, lm, lm_art, a6_data)
        po, _ = fit("glm_poisson", {"dependent": ["count"], "predictors": ["x", "g"], "exposure": ["t"]})
        _plot_identity(ctx, lm, po)
        _drawn(ctx, w, ds)
        _compare(ctx, fit, files, lm)
        _grid(ctx, w, po)
        ds_a = _imp(files["a6_anova.csv"], {"g": "nominal", "y": "continuous"})
        _anova_groups(ctx, fit, ds_a, files["a6_anova.csv"])
        ds_s = _imp(files["a6_survey.csv"], {"stratum": "nominal", "psu": "nominal", "w": "continuous", "y": "continuous", "g": "nominal"})
        _c56(ctx, ses, ds_s, files["a6_survey.csv"])
        _export_long(ctx, ds, lm, lm_art)
        _flexplot(ctx, lm)
    finally:
        w.stop()
    _split(ctx)
    _design(ctx)
    _equiv(ctx, a6_data)
    _mixed(ctx, files["a6_calendar.csv"])
    _amd(ctx, files["a6_expo.csv"])


# ---- EXT-A4-07 ------------------------------------------------------------------------------------------------------------
def _binding(ctx, lm, ds) -> None:
    from ..core import binding as B

    v = B.verify_result(lm, binding=B.result_binding(lm), dataset=ds)
    ctx.check("A6.binding.valid", "EXT-A4-07: a complete lm result with its binding and data is verified (5 checks)",
              ("verified", [], 5), (v.status, v.problems, len(v.checked)), kind="app+R")
    got = {}
    for how in ("None", "empty", "absent"):
        t = copy.deepcopy(lm)
        prov = t.values["analysis_provenance"]
        if how == "absent":
            prov.pop("script_sha256", None)
        else:
            prov["script_sha256"] = None if how == "None" else ""
        a = B.verify_result(t)
        b = B.verify_result(t, binding=B.result_binding(t), dataset=ds)
        got[how] = (a.status, b.status, any("script fingerprint" in p for p in a.problems))
    ctx.check("A6.binding.missing_script", "EXT-A4-07: a missing / empty / absent script fingerprint is unverifiable "
              "(also with a matching binding and the same data), never verified",
              {k: ("unverifiable", "unverifiable", True) for k in got}, got, kind="app+R")
    t1 = copy.deepcopy(lm); t1.values["analysis_provenance"]["script_sha256"] = "0" * 64
    t2 = copy.deepcopy(lm); t2.script = t2.script + "# edited\n"
    ctx.check("A6.binding.changed_script", "EXT-A4-07: another script fingerprint, or a script edited after the fit, is a mismatch",
              ("mismatch", "mismatch"), (B.verify_result(t1).status, B.verify_result(t2).status), kind="app+R")
    import shutil
    from ..core.project import Project

    # a result in the historical layout (identity schema 3, no script fingerprint) saved in a project, and the pinned
    # project of fixture 50 (saved by an earlier version): both load; the result keeps its tables and is unverifiable
    h = copy.deepcopy(lm)
    h.values["analysis_provenance"]["identity_schema"] = 3
    h.values["analysis_provenance"].pop("script_sha256", None)
    f = ctx.dir("historical") / "historical_result.sxp"
    try:
        pr = Project(ds)
        pr.add_result(h, {})
        pr.save(f)
        back = Project.open(f).results
        st = [(r.id == h.id, bool(r.tables), r.tables == h.tables, B.verify_result(r).status) for r in back]
        old = ctx.dir("historical") / "fixture50_copy.sxp"
        shutil.copy2(ctx.fx("StatExplore_Test50S_Reproducibility.sxp"), old)
        Project.open(old)
        ok = st == [(True, True, True, "unverifiable")]
    except Exception as e:      # noqa: BLE001
        st, ok = f"{type(e).__name__}: {e}", False
    ctx.check("A6.binding.historical", "EXT-A4-07: a result in the historical layout (identity schema 3, no script "
              "fingerprint) saves, reloads with its tables unchanged and is unverifiable; the project of fixture 50 "
              "(an earlier version) opens", [(True, True, True, "unverifiable")], st, ok=ok)


# ---- EXT-A5-03 ------------------------------------------------------------------------------------------------------------
def _typed(ctx, ds, lm, art, a6_data) -> None:
    from ..core import typed_result as tr
    from ..core.project import Project
    from ..core.schema import AnalysisResult

    proj = Project(ds)
    proj.add_result(lm, art)
    rec = proj.typed.get(lm.id)
    f = ctx.dir("typed") / "typed.sxp"
    proj.save(f)
    back, how = Project.open(f).typed_record(lm)
    pis = lambda r: [(x["prediction_interval"].get("status"), x["prediction_interval"].get("review") not in (None, ""))  # noqa: E731
                     for x in ((r or {}).get("predictions") or {}).get("rows") or []]
    ctx.check("A6.typed.round_trip", "EXT-A5-03: a new typed record has the current typed schema (0.10 at alpha.6; "
              "0.11 since beta.3, C23) with interval status / review and reads "
              "back as stored after save / reopen (the extrapolated x = 8 needs review)",
              (tr.TYPED_SCHEMA, "stored", True, 2, ("review_recommended", True)),
              ((rec or {}).get("schema"), how, back == rec, len(pis(rec)), (pis(rec) or [None])[-1]), kind="app+R",
              evidence=json.dumps(pis(rec)))
    if hashlib.sha256(a6_data.TYPED_09_JSON.encode()).hexdigest() != a6_data.TYPED_09_SHA256:
        ctx.check("A6.typed.v09_reads", "EXT-A5-03: genuine 0.9 record", a6_data.TYPED_09_SHA256, "embedded record changed")
        return
    d = json.loads(a6_data.TYPED_09_JSON)
    res = AnalysisResult.from_dict(d["result"])
    ok_read = _err(lambda: tr.verify_stored(d["typed"], res))
    stripped = copy.deepcopy(d["typed"])
    for row in stripped["predictions"]["rows"]:
        row["prediction_interval"].pop("status"), row["prediction_interval"].pop("review")
    bad = _err(lambda: tr.verify_stored(stripped, res))
    ctx.check("A6.typed.v09_reads", "EXT-A5-03: the genuine alpha.5 0.9 record (lm with an extrapolated PI) still reads as "
              "stored; the same record without status / review is refused",
              (tr.SCHEMA_09, "", "TypedResultError"), (d["typed"]["schema"], ok_read, bad.split(":")[0]),
              evidence=a6_data.TYPED_09_SOURCE)


# ---- EXT-A3-03 ------------------------------------------------------------------------------------------------------------
def _plot_identity(ctx, lm, po) -> None:
    from ..analysis import plots as std
    from ..viz import payload as P

    base = std.verify(po)
    bad = copy.deepcopy(po)
    pd_ = bad.values["plot_data"]
    pd_["exposure"] = [e * 10 for e in pd_["exposure"]]
    prob = std.verify(bad)
    studio = _err(lambda: P.fitted_payloads(bad))
    ctx.check("A6.plot.exposure_tenfold", "EXT-A3-03: Poisson with exposure: stored plot data verify; tenfold exposure is "
              "refused (verification and Studio)", ([], True, "PayloadError"),
              (base, any("exposure" in g for g in prob), studio.split(":")[0]), kind="app+R")
    b2 = copy.deepcopy(lm)
    p = b2.values["plot_data"]
    p["vcov"][0][1] = p["vcov"][1][0] = 1.5 * math.sqrt(p["vcov"][0][0] * p["vcov"][1][1])
    prob = std.verify(b2)
    ctx.check("A6.plot.nonpsd", "EXT-A3-03: a stored lm covariance that is not positive semi-definite is refused",
              ([], True, "PayloadError"), (std.verify(lm), any("positive semi-definite" in g for g in prob),
                                           _err(lambda: P.fitted_payloads(b2)).split(":")[0]), kind="app+R")


# ---- EXT-A4-01 ------------------------------------------------------------------------------------------------------------
def _drawn(ctx, w, ds) -> None:
    from ..viz import payload as P
    from ..viz import render as R
    from ..viz import style as S

    p = P.raw_payload(ds, P.RawSpec("means", x="g", y="y"))
    s = S.effective(plot={"dpi": 72, "width": 4.0, "height": 3.0})
    out = R.render(w, p, s, "ggplot2", ctx.dir("drawn"))
    good = R.verify_layers(p, s, out["drawn"])
    bad = copy.deepcopy(out["drawn"])
    d = next(g["data"] for g in bad["geoms"] if g["layer"] == "means" and g["part"] == "interval")
    for k in d:
        if isinstance(d[k], list) and d[k]:
            d[k].append(d[k][0])
    d["ymax"][-1] = None
    ctx.check("A6.drawn.extra_record", "EXT-A4-01: the actual ggplot2 drawing verifies; one extra incomplete interval record "
              "is refused", ([], True), (good, bool(R.verify_layers(p, s, bad))), kind="app+R")


# ---- EXT-A5-01 ------------------------------------------------------------------------------------------------------------
def _compare(ctx, fit, files, lm) -> None:
    from ..viz import multi as MU
    from ..viz import payload as P

    lines = files["a6_main.csv"].read_text(encoding="ascii").splitlines()
    f = lines[6].split(","); f[4] = repr(round(float(f[4]) + 3.0, 4)); lines[6] = ",".join(f)
    p2 = ctx.dir("compare") / "a6_main_changed.csv"
    p2.write_text("\n".join(lines) + "\n", encoding="ascii")
    ds2 = _imp(p2, {"x": "continuous", "g": "nominal", "t": "continuous", "y": "continuous", "count": "continuous"})
    other, _ = fit("lm_robust", {"dependent": ["y"], "predictors": ["x"]}, d=ds2)
    same, _ = fit("lm_robust", {"dependent": ["y"], "predictors": ["x"]})
    refused = _err(lambda: MU.compare_payload([lm, other]))
    ok_same = _err(lambda: P.check(MU.compare_payload([lm, same])) or None)
    ctx.check("A6.compare.different_data", "EXT-A5-01: same row ids, one changed value: the comparison is refused "
              "(different data); the same data compare", (True, ""), ("different data" in refused, ok_same), kind="app+R",
              evidence=refused[:200])


# ---- EXT-A5-02 ------------------------------------------------------------------------------------------------------------
def _grid(ctx, w, po) -> None:
    from ..viz import payload as P
    from ..viz import predict as PR

    fa = next(v["alias"] for v in po.inputs["variables"]["predictors"] if v["name"] == "x")   # R alias of the focal x
    spy = _Spy()
    e1 = _err(lambda: PR.build(spy, po, PR.GridSpec(values=[0.0, 1.0], contrast=(1e308, -1e308), focal=fa)))
    e2 = _err(lambda: PR.build(spy, po, PR.GridSpec(values=[0.0, 5000.0], focal=fa)))
    ctx.check("A6.grid.overflow_before_r", "EXT-A5-02: an overflowing contrast / grid is refused (PRED-OVERFLOW) before any "
              "R code runs", (True, True, 0), ("PRED-OVERFLOW" in e1, "PRED-OVERFLOW" in e2, spy.calls), evidence=e1[:200])
    spec = PR.GridSpec(values=[-1.0, 0.0, 1.0], contrast=(0.0, 1.0), focal=fa, exposure=2.0)
    e, gs = PR.validate(po, spec)
    raw = w.run(PR.r_code(po, e, gs), packages=[], timeout=120).result
    genuine = _err(lambda: PR.build(_Spy(raw), po, spec)["payload"])
    mut = copy.deepcopy(raw)
    mut["hi"][0] *= 1.001
    try:
        PR.build(_Spy(mut), po, spec)
        edited, refused = "accepted", False
    except P.PayloadError as ex:            # PredictionError is a PayloadError
        edited, refused = f"{type(ex).__name__}: {ex}", True
    ctx.check("A6.grid.edited_output", "EXT-A5-02: the native grid output is accepted; the same output with one interval "
              "bound edited by 0.1 % is refused", ("", True), (genuine, refused), kind="app+R", evidence=edited[:200])


# ---- EXT-A4-21 ------------------------------------------------------------------------------------------------------------
def _split(ctx) -> None:
    import numpy as np
    import pandas as pd

    from ..discovery import partition as PV
    from ..discovery import validate as V

    u = pd.DataFrame({"row_id": np.arange(1, 41), "participant": [str(i) for i in range(1, 41)], "cluster": ""})
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "cv", "bootstrap"], k=4, repeats=2, B=3)
    splits = V.make_splits(u, cfg)
    units = [{"row_id": int(r), "participant": p, "cluster": c} for r, p, c in zip(u.row_id, u.participant, u.cluster)]
    man = V.manifest_records(u, splits)
    valid = PV.verify_manifest(units, man, cfg.to_dict())
    m = copy.deepcopy(man)
    m.append(dict(next(r for r in man if r["split"] == "cv1")))
    dup = sorted({f.check for f in PV.verify_manifest(units, m, cfg.to_dict())})
    sp = [s for s in splits if s["id"] == "cv1"]
    good = [{"split": s["id"], "fold": f, "train": sorted(pt["train"]), "test": sorted(pt["test"]),
             "fit": sorted(pt["train"])[:-1], "predicted": sorted(pt["test"]), "selection_ok": True}
            for s in sp for f, pt in PV.manifest_parts(man, s["id"], s["mode"]).items()]
    names = [f"cv1:fold{r['fold']}" for r in good]
    ok_roster = PV.verify_roster(man, sp, good, names, units, cfg.to_dict())
    ro = copy.deepcopy(good)
    ro[0]["fit"].append(ro[0]["test"][0])
    leak = sorted({f.check for f in PV.verify_roster(man, sp, ro, names, units, cfg.to_dict())})
    ctx.check("A6.split.roster", "EXT-A4-21: generated split manifest and fold roster verify; a duplicated row id and a fit "
              "that uses a test row are refused", ([], ["id.duplicate"], [], ["roster.fit_outside_train"]),
              ([f.check for f in valid], dup, [f.check for f in ok_roster], leak))


# ---- EXT-A5-04 ------------------------------------------------------------------------------------------------------------
def _anova_groups(ctx, fit, ds_a, path) -> None:
    import statistics

    from ..analysis.effect_table import group_tables

    res, _ = fit("anova_oneway", {"dependent": ["y"], "factors": ["g"]}, d=ds_a)
    rows = [ln.split(",") for ln in path.read_text(encoding="ascii").splitlines()[1:]]
    cc: dict[str, list[float]] = {}
    for _, g, y in rows:
        if g and y:
            cc.setdefault(g, []).append(float(y))
    want = {g: (len(v), statistics.fmean(v), statistics.stdev(v)) for g, v in sorted(cc.items())}
    try:
        (gt,) = group_tables(res)
        ix = {c: gt.columns.index(c) for c in ("group", "n", "mean", "sd")}
        got = {str(r[ix["group"]]): (r[ix["n"]], r[ix["mean"]], r[ix["sd"]]) for r in gt.rows}
        ok = set(got) == set(want) and all(got[g][0] == want[g][0] and abs(got[g][1] - want[g][1]) <= 1e-10 * max(1, abs(want[g][1]))
                                           and abs(got[g][2] - want[g][2]) <= 1e-10 * max(1, abs(want[g][2])) for g in want) \
            and res.n_used == sum(v[0] for v in want.values()) and "Levels without analysed rows" in (gt.notes or "")
    except Exception as e:      # noqa: BLE001
        got, ok = f"{type(e).__name__}: {e}", False
    ctx.check("A6.anova.groups", "EXT-A5-04: one-way ANOVA group table: analysed n, observed mean and SD per group from the "
              "complete cases (unequal groups, missing outcome / group, an unused level disclosed)", want, got, ok=ok,
              tol="rel 1e-10", kind="app+R")


# ---- EXT-A3-07 / REQ-12 ---------------------------------------------------------------------------------------------------
def _design(ctx) -> None:
    from ..design import power as PW

    huge = [_err(lambda c=c: c(PW.DesignSpec("two_t", 10 ** 400))) for c in (lambda s: s.validate(), PW.solve_n, lambda s: PW.mde(s, 50))]
    boolean = [_err(lambda c=c: c(PW.DesignSpec("two_t", True))) for c in (lambda s: s.validate(), PW.solve_n)]
    n_bool = _err(lambda: PW.power(PW.DesignSpec("two_t", 0.5), True))
    ctx.check("A6.design.invalid_numbers", "EXT-A3-07: effect 10**400 ('too large') and Boolean inputs are controlled "
              "DesignError refusals in validate / solve_n / mde / power; a valid design keeps its minimal n (64)",
              (True, True, 64), (all(h.startswith("DesignError") and "too large" in h for h in huge),
                                 all(b.startswith("DesignError") for b in boolean + [n_bool]),
                                 PW.solve_n(PW.DesignSpec("two_t", 0.5)).min_n))
    rep = PW.report(PW.DesignSpec("one_prop", 0.03, p0=0.01), 20)
    m = rep.get("mde") or {}
    ctx.check("A6.design.prop_mde_domain", "REQ-12: proportion MDE refused below 5 expected events (normal-approximation "
              "domain), with the reason", (True, False, 5.0),
              ("outside the validated domain" in str(m.get("unavailable")), "effect" in m, PW.PROP_MIN_EXPECTED))


# ---- owner decision 1 ------------------------------------------------------------------------------------------------------
def _equiv(ctx, a6_data) -> None:
    from ..design import equivalence as EQ

    def spec(r, **extra):
        kw = dict(diff=float(r["theta"]), sd=float(r["sd"]), alpha=float(r["alpha"]), ratio=float(r["ratio"]))
        if r["design"].startswith("equiv"):
            kw.update(lower=float(r["lower"]), upper=float(r["upper"]))
        else:
            kw.update(margin=float(r["margin"]), direction=r["direction"])
        kw.update(extra)
        return EQ.MeanEquivSpec(r["design"], **kw).validate()

    errs = []
    for r in a6_data.MEQ_TOST:
        p = EQ.power(spec(r), int(r["n"]))
        errs.append((r["id"], abs(p - float(r["power_powertost"])) <= 5e-8 and abs(p - float(r["power_toster"])) <= 5e-8))
    for r in a6_data.MEQ_NONINF:
        errs.append((r["id"], abs(EQ.power(spec(r), int(r["n"])) - float(r["power_powertost"])) <= 1e-9))
    for r in a6_data.MEQ_MIN_N:
        sn = EQ.solve_n(spec(r, target=float(r["target"])))
        errs.append((r["id"], sn["min_n"] == int(r["min_n"]) and abs(sn["power_at_min"] - float(r["power_at_min"])) <= 5e-8))
    ctx.check("A6.equiv.power", "Owner decision 1: mean TOST power (PowerTOST and TOSTER, 5e-8), noninferiority power "
              "(PowerTOST, 1e-9) and minimal n (exact) on pinned A6-MEQ-1 rows",
              {i: True for i, _ in errs}, dict(errs), tol="abs 5e-8 / 1e-9; n exact", kind="app")


# ---- owner decision 3 ------------------------------------------------------------------------------------------------------
def _c56(ctx, ses, ds_s, path) -> None:
    from ..analysis import reporting as rep
    from ..analysis import survey as SV
    from ..analysis import teaching_supplement as TS

    rows = [ln.split(",") for ln in path.read_text(encoding="ascii").splitlines()[1:]]
    degf = len({r[1] for r in rows}) - len({r[0] for r in rows})
    sec = f"Survey rank test (teaching supplement {TS.SUPPLEMENT_ID})"
    try:
        res, _ = SV.run(ses, ds_s, SV.SurveyDesign(weight="w", psu="psu", strata="stratum", nest=True), "rank", ["g"],
                        outcome="y", rank_scores="wilcoxon")
        t = next(t for t in res.tables if t.name == "Design-based rank test")
        row = dict(zip(t.columns, t.rows[0]))
        use = TS.survey_rank(res, ds_s)
        txt = rep.render(res, "advanced", "technical", dataset=ds_s).sections.get(sec, "")
        got = (use.card is not None, row["df"], f"comparison ({row['comparison']}) minus reference ({row['reference']})" in txt,
               f"df = degf(design) - 1 = {degf - 1}, two-sided" in txt)
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ctx.check("A6.c56.supplement", "Owner decision 3: native two-group svyranktest; the C56 supplement explains the "
              "comparison minus reference contrast with df = degf(design) - 1", (True, degf - 1, True, True), got, kind="app+R")


# ---- owner decision 4 ------------------------------------------------------------------------------------------------------
def _mixed(ctx, path) -> None:
    from ..analysis import mixed

    api = mixed.MixedSpec(outcome="y", id="id", time="year", time_type="quadratic")
    try:
        if not os.environ.get("QT_QPA_PLATFORM"):
            from PySide6.QtWidgets import QApplication

            if QApplication.instance() is None:
                os.environ["QT_QPA_PLATFORM"] = "offscreen"     # no window flashes during the kit run
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([])
        from ..core.project import Project
        from ..gui.pages.mixed import MixedPage
        from ..gui.state import AppState

        st = AppState()
        page = MixedPage(st)
        ds = _imp(path, {"year": "continuous", "y": "continuous"})
        st.set_project(Project(ds))
        for combo, v in ((page.outcome, "y"), (page.idv, "id"), (page.time, "year")):
            combo.setCurrentIndex(combo.findData(v))
        page.time_type.setCurrentIndex(page.time_type.findData("quadratic"))
        app.processEvents()
        gui = (page.centre_time_chk.isChecked(), page._spec().centre_time)
        page.deleteLater()
    except Exception as e:      # noqa: BLE001
        gui = f"{type(e).__name__}: {e}"
    ctx.check("A6.mixed.centred_default", "Owner decision 4: a NEW quadratic fit on the Mixed page defaults to centred time; "
              "the API / stored specification stays raw", ((True, True), False, False),
              (gui, api.centre_time, mixed.centred(api)))


# ---- EXT-A5-06 ------------------------------------------------------------------------------------------------------------
def _export_long(ctx, ds, lm, art) -> None:
    from ..core.project import Project
    from ..export import bundle
    from ..export.exporters import export

    pr = Project(ds)
    pr.add_result(lm, art)
    d = ctx.dir("long_path").resolve()
    while len(str(d)) < 238:                            # a destination folder of 238 characters (creatable on Windows)
        d = d / ("p" * max(1, min(60, 238 - len(str(d)) - 1)))
    d.mkdir(parents=True, exist_ok=True)
    real = bundle.path_limit()
    orig = bundle.path_limit
    bundle.path_limit = lambda: bundle.WIN_MAX_PATH     # the Windows rule without long-path support, also where enabled
    try:
        msg = _err(lambda: export(pr, [lm.id], d, {"xlsx", "docx", "R", "py"}, include_history=True, include_data=True))
        if not msg:
            msg = "exported: " + ", ".join(sorted(p.name for p in d.iterdir()))
    finally:
        bundle.path_limit = orig
    left = sorted(p.name for p in d.iterdir())
    ctx.check("A6.export.long_path", "EXT-A5-06: a report export to a destination too long for Windows paths is refused "
              "before anything is written (actionable message), nothing left behind",
              ("PathTooLongError", True, []), (msg.split(":")[0], "Nothing was exported" in msg and "at most" in msg, left),
              evidence=f"destination length {len(str(d))}; this machine's path limit {real}")


# ---- REQ-01 ---------------------------------------------------------------------------------------------------------------
def _amd(ctx, path) -> None:
    from ..analysis.session import RSession
    from ..discovery.detail import candidate_from_row, full_analysis
    from ..discovery.engine import create_run, execute, results_frame
    from ..discovery.space import SearchSettings

    ds = _imp(path, {"y": "continuous", "x": "continuous", "g": "nominal", "t": "continuous"})
    try:
        s = SearchSettings(outcome="y", candidates=["x", "g"], workers=1, max_models=None, max_minutes=None,
                           family="poisson", exposure="t")
        run = create_run(ds, s)
        execute(run, ds, workdir=ctx.dir("amd"))
        rf = results_frame(run)
        row = rf[rf["focal"].apply(lambda f: set(f) == {"x", "g"})].iloc[0]
        w = ctx.worker()
        try:
            out, _ = full_analysis(RSession(w, ctx.dir("amd_full")), ds, run, candidate_from_row(run, row.to_dict()))
        finally:
            w.stop()
        co = next(t for t in out.tables if t.name.startswith("Coefficients"))
        got = (run.status, "exposure" in run.coding, "offset(log(" in out.script, out.values.get("identity_check"),
               "rate_ratio" in co.columns)
    except Exception as e:      # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ctx.check("A6.amd.exposure", "REQ-01: AMD Poisson search with exposure t; the chosen model's full analysis keeps the "
              "offset, its identity verifies and it reports rate ratios", ("complete", True, True, "verified", True), got,
              kind="app+R")


# ---- A6-I01 ---------------------------------------------------------------------------------------------------------------
def _flexplot(ctx, lm) -> None:
    from ..viz import export as X
    from ..viz import payload as P
    from ..viz import render as R
    from ..viz import style as S

    p = P.fitted_payloads(lm)[0]
    s = S.effective()
    out = ctx.dir("flexplot_refused")
    errs = [_err(lambda: R.render(None, p, s, "flexplot", out / "r")), _err(lambda: X.export(None, p, s, "flexplot", out, "png"))]
    ctx.check("A6.flexplot.fitted_refused", "A6-I01: flexplot is refused for a fitted payload by the render and export API "
              "(controlled message, nothing written); ggplot2 is not refused",
              (True, [], None), (all("flexplot is not offered for fitted results" in e for e in errs),
                                 sorted(q.name for q in out.iterdir()), R.engine_refusal(p, "ggplot2")))
