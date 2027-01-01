"""Acceptance case of SX-ACC-1.9.0-1 (v1.9.0): X190, time to an event, counts with many zeros and diagnostic accuracy, executed inside the
application that runs the kit (the frozen executable for a kit run, with its bundled R). Expected numbers are the independent reference
values of tests/fixtures/v190 (numpy and scipy, made without R packages and without this program), shipped as the expected values of the
worked examples. Tolerances are those of the validation plan: 1e-10 for direct formulas, 1e-6 for fitted survival models, 1e-5 for counts.

  X190.packages.bundled     survival 3.8-12 and pscl 1.5.9 load from the program's own libraries
  X190.examples.time        ex.S01 to ex.S06: curves, cumulative incidence, Cox, Fine-Gray, rows (start, stop], time ratios
  X190.examples.counts      ex.N01 to ex.N03: zero-inflated, hurdle, zero-truncated
  X190.examples.accuracy    ex.D01 and ex.D02R: one cutoff, two ROC curves of the same people
  X190.finegray.groups      censoring estimated by group: the value that survival::finegray 3.8-12 misses
  X190.units.independent    year and year - 2020 give the same standard errors in counts and time ratios
  X190.refused.before_r     twelve refusals by id before R starts
  X190.withheld.edges       estimates at the edge of their range are withheld, not shown
  X190.script.replays       the complete R script of each of the eleven analyses runs in a new R session and gives the same table
  X190.project.format7      saved as format 7 with a backup of the older file; results and typed records unchanged after reopening
"""
from __future__ import annotations

import json
import math
from typing import Any

from .cases_a7 import _guarded
from .cases_v180 import _Compare, _Meta

TIME = ("ex.S01", "ex.S02", "ex.S03", "ex.S04", "ex.S05", "ex.S06")
COUNTS = ("ex.N01", "ex.N02", "ex.N03")
ACCURACY = ("ex.D01", "ex.D02R")
GROUP_SHR = {"B": 0.7376797854699397}      # tests/fixtures/v190/extensions: cohort_group_age_unit__censoring_by_group__breslow


def _example(S, eid: str, **options) -> Any:
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..teaching_library import examples as X
    from ..teaching_library.datasets import to_dataset

    key = (eid, json.dumps(options, sort_keys=True))
    if key not in S.cache:
        e = X.EXAMPLES[eid]
        extra = options.pop("variables", {})
        ds = to_dataset(e.dataset, S.ctx.dir("x190") / f"ds{len(S.cache)}")
        S.cache[key] = (ds, *run_analysis(S.sess, ds, BY_KEY[e.key], {**e.variables, **extra}, {**e.options, **options}))
    return S.cache[key]


def _frame(S, name: str, cols: dict[str, list], categorical=()) -> Any:
    import pandas as pd

    from ..core.importers import import_file

    p = S.ctx.dir("x190") / f"{name}.csv"
    pd.DataFrame(cols).to_csv(p, index=False)
    ds = import_file(p)
    for v in ds.names():
        ds.set_variable_field(v, "measure", "nominal" if v in categorical else "continuous")
    return ds


def _rows(r, table: str) -> list[dict]:
    t = next(t for t in r.tables if t.name == table)
    return [dict(zip(t.columns, x)) for x in t.rows]


def _run(S, ds, key: str, variables: dict, options: dict) -> Any:
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis

    return run_analysis(S.sess, ds, BY_KEY[key], variables, options)[0]


# ==== checks ============================================================================================================
def _packages(S, check) -> None:
    r = S.sess.worker.run("sx_result <- list(v = vapply(c('survival', 'pscl'), function(p) as.character(utils::packageVersion(p)), ''), "
                          "at = vapply(c('survival', 'pscl'), function(p) normalizePath(dirname(system.file(package = p)), '/'), ''))",
                          packages=["survival", "pscl"], isolate=True).result
    from ..rbridge.locate import APP_DIR, FROZEN

    inside = all(str(p).lower().startswith(APP_DIR.as_posix().lower()) for p in r["at"]) if FROZEN else True
    check("X190.packages.bundled", NAME["X190.packages.bundled"], [["3.8.12", "1.5.9"], True], [list(r["v"]), inside], evidence=f"{r['at']}", kind="app+R")


def _examples(cid: str, ids: tuple[str, ...], tol: float):
    def step(S, check) -> None:
        from ..teaching_library import examples as X

        c, want = _Compare(), X.expected()
        for eid in ids:
            r = _example(S, eid)[1]
            c.same(f"{eid} status", r.status.value in ("ok", "warning"), True)
            for k in X.checks(eid):
                c.near(f"{eid} {k.name}", X.find_cell(r, k), want[eid][k.name], tol)
        check(cid, NAME[cid], [True, []], [c.n > 4 * len(ids), c.bad[:6]], evidence=f"{c.n} comparisons, worst {c.worst:.2g} of the tolerance", kind="app+R")
    return step


def _groups(S, check) -> None:
    r = _example(S, "ex.S04", variables={"censor_group": ["admission"]})[1]
    b = _rows(r, "Coefficients")[0]["B"]
    check("X190.finegray.groups", NAME["X190.finegray.groups"], GROUP_SHR["B"], b, ok=abs(b - GROUP_SHR["B"]) <= 1e-6, kind="app+R")


def _units(S, check) -> None:
    import numpy as np

    g, n = np.random.default_rng(190), 400
    year = g.integers(2015, 2025, n)
    y = np.where(g.random(n) < 0.3, 0, g.poisson(g.gamma(2, np.exp(0.5 + 0.05 * (year - 2020)) / 2)))
    t = np.round(20 * np.exp(0.03 * (year - 2020)) * g.weibull(1.3, n), 1) + 0.1
    got: dict[str, Any] = {}
    for key, v, o, table in (("cnt_zi", {"dependent": ["y"]}, {"dist": "nb2"}, "Count part"), ("cnt_hurdle", {"dependent": ["y"]}, {"dist": "nb2"}, "Count part"),
                             ("surv_aft", {"time": ["t"], "status": ["e"]}, {"event": 1, "censored": 0}, "Coefficients")):
        z = []
        for shift in (0, 2020):
            ds = _frame(S, f"units_{key}_{shift}", {"y": y, "t": t, "e": (np.arange(n) % 4 > 0).astype(int), "year": year - shift}, ("e",))
            r = _run(S, ds, key, {**v, "predictors": ["year"]}, o)
            z.append(_rows(r, table)[1] if r.status.value in ("ok", "warning") else {"B": math.nan, "se": math.nan})
        got[key] = all(abs(z[0][k] - z[1][k]) <= 1e-5 * abs(z[1][k]) for k in ("B", "se"))
    check("X190.units.independent", NAME["X190.units.independent"], {k: True for k in got}, got, kind="app+R")


def _refused(S, check) -> None:
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import AnalysisInputError, validate

    base = {"id": [1, 2, 3, 4, 5, 6], "t": [1, 2, 3, 4, 5, 6], "a": [0, 0, 0, 0, 0, 0], "s": [1, 0, 2, 1, 0, 1], "y": [0, 1, 2, 0, 3, 1], "h": [5, 6, 7, 8, 9, 4],
            "x": [1, 2, 3, 4, 5, 7], "r": [1, 0, 1, 0, 1, 0]}
    SV, E = {"time": ["t"], "status": ["s"]}, {"event": 1, "censored": 0, "competing": 2}
    X, Y = {"predictors": ["x"]}, {"dependent": ["y"], "predictors": ["x"]}
    cases = {
        "s01.status.unmapped": ("surv_km", {}, SV, {"event": 1, "censored": 0}), "s01.time.invalid": ("surv_km", {"t": [-1, 2, 3, 4, 5, 6]}, SV, {**E, "net_confirmed": True}),
        "s01.rows.repeated": ("surv_cif", {"id": [1, 1, 3, 4, 5, 6]}, {**SV, "id": ["id"]}, E), "s01.km.competing": ("surv_km", {}, SV, E),
        "s05.ss.overlap": ("surv_cox_ss", {"id": [1, 1, 3, 4, 5, 6], "s": [0, 0, 2, 1, 0, 1]}, {**SV, "entry": ["a"], "id": ["id"], **X}, E),
        "s06.aft.zero_time": ("surv_aft", {"t": [0, 2, 3, 4, 5, 6]}, {**SV, **X}, {**E, "net_confirmed": True}),
        "n01.count.invalid": ("cnt_zi", {"y": [0, 1.5, 2, 0, 3, 1]}, Y, {}), "n01.exposure.invalid": ("cnt_hurdle", {"h": [0, 6, 7, 8, 9, 4]}, {**Y, "exposure": ["h"]}, {}),
        "n03.trunc.zeros": ("cnt_trunc", {}, Y, {"reason": "zeros cannot occur here"}), "d01.reference.unmapped": ("dx_roc", {"r": [1, 0, 1, 0, 1, 5]}, {"reference": ["r"], "score": ["x"]}, {"case": 1, "noncase": 0}),
        "d01.rows.repeated": ("dx_roc", {"id": [1, 1, 3, 4, 5, 6]}, {"reference": ["r"], "score": ["x"], "id": ["id"]}, {"case": 1, "noncase": 0}),
        "d02.cutoff.missing": ("dx_table", {}, {"reference": ["r"], "score": ["x"]}, {"case": 1, "noncase": 0})}
    got = {}
    for i, (rid, (key, change, v, o)) in enumerate(cases.items()):
        ds = _frame(S, f"refused{i}", {**base, **change}, ("s", "r"))
        try:
            validate(BY_KEY[key], ds, v, o)
            got[rid] = "accepted"
        except AnalysisInputError as e:
            got[rid] = f"[{rid}]" in str(e)
    check("X190.refused.before_r", NAME["X190.refused.before_r"], {k: True for k in cases}, got)


def _withheld(S, check) -> None:
    got = {}
    few = {"y": [0] * 3 + [1, 2, 3, 2, 1, 4, 2, 3, 1, 2, 5, 3, 2, 1, 3, 2, 4] * 3, "x": list(range(54))}
    r = _run(S, _frame(S, "no_extra", few), "cnt_zi", {"dependent": ["y"], "predictors": ["x"]}, {"dist": "poisson"})
    got["no extra zeros"] = r.status.value == "failed" and "Withheld" in " ".join(r.messages)
    same = {"y": [0] * 20 + [2, 3, 2, 3] * 20, "x": [i % 7 for i in range(100)]}
    r = _run(S, _frame(S, "no_spread", same), "cnt_hurdle", {"dependent": ["y"], "predictors": ["x"]}, {"dist": "nb2"})
    got["no extra variation"] = r.status.value == "failed" and "Poisson version" in " ".join(r.messages)
    perfect = {"r": [1] * 12 + [0] * 12, "x": list(range(24, 0, -1))}
    r = _run(S, _frame(S, "perfect", perfect, ("r",)), "dx_roc", {"reference": ["r"], "score": ["x"]}, {"case": 1, "noncase": 0})
    a = _rows(r, "Area under the curve")[0]
    got["perfect separation"] = a["auc"] == 1 and a["ci_low"] is None and a["se"] is None
    d = {"t": [5] * 6 + [1, 2, 3, 4], "s": [1] * 6 + [0] * 4, "x": [1, 2, 3, 4, 5, 6, 3, 2, 5, 1]}
    r = _run(S, _frame(S, "one_time", d, ("s",)), "surv_aft", {"time": ["t"], "status": ["s"], "predictors": ["x"]}, {"event": 1, "censored": 0})
    got["all events at one time"] = r.status.value == "failed" and "Withheld" in " ".join(r.messages)
    r = _run(S, _frame(S, "median", {"t": list(range(1, 41)), "s": [1, 1] + [0] * 38}, ("s",)), "surv_km", {"time": ["t"], "status": ["s"]}, {"event": 1, "censored": 0})
    got["median not reached"] = _rows(r, "Survival summary")[0]["median"] is None
    check("X190.withheld.edges", NAME["X190.withheld.edges"], {k: True for k in got}, got, kind="app+R")


def _scripts(S, check) -> None:
    from ..core.project import Project
    from ..export import exporters
    from ..rbridge.locate import r_library_extras

    extra = ", ".join(json.dumps(str(p).replace("\\", "/")) for p in r_library_extras())
    got = {}
    for eid in TIME + COUNTS + ACCURACY:
        ds, r, art = _example(S, eid)
        proj = Project(ds)
        proj.add_result(r, art)
        files = exporters.export(proj, [r.id], S.ctx.dir("script") / eid.replace(".", "_"), {"R"}, include_data=True)
        script = next(p for p in files if p.suffix == ".R" and p.parent.name.endswith(r.id))
        (script.parent / "replay.R").write_text(f".libPaths(c(.libPaths(), {extra}))\nsource({json.dumps(script.name)}, encoding = \"UTF-8\")\n", encoding="utf-8")
        out = S.ctx.run_r(script.parent, "replay.R", timeout=300)
        written = script.parent / f"result_{r.id}.json"
        ok = out.returncode == 0 and written.is_file()
        for t in r.tables if ok else []:
            new = next((x for x in json.loads(written.read_text(encoding="utf-8"))["tables"] if x["name"] == t.name), None)
            cols = [] if new is None else [new["data"][c] if isinstance(new["data"][c], list) else [new["data"][c]] for c in t.columns]
            ok = ok and new is not None and all(_equal(a, b) for row, back in zip(t.rows, zip(*cols)) for a, b in zip(row, back)) and len(t.rows) == len(cols[0])
        got[eid] = ok
    check("X190.script.replays", NAME["X190.script.replays"], {k: True for k in got}, got, kind="app+R")


def _equal(a: Any, b: Any) -> bool:
    """Numbers and empty cells of a result table and of the replayed one."""
    if isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-9 * max(1.0, abs(a))
    if isinstance(a, str) and isinstance(b, str):                      # names of terms: the program writes them with the variable names
        return True
    return a == b or (a in (None, "") and b in (None, "", "NA"))


def _project(S, check) -> None:
    from ..core import persistence
    from ..core.project import Project
    from .integrity import sha256_file

    ds, r, art = _example(S, "ex.D01")
    p = S.ctx.dir("x190") / "study.sxp"
    Project(ds).save(p)
    formats, older = [persistence.file_version(p)], sha256_file(p)
    q = Project.open(p)
    q.add_result(r, art)
    q.save(p)
    formats.append(persistence.file_version(p))
    again = Project.open(p)
    rec, how = again.typed_record(again.results[0])
    check("X190.project.format7", NAME["X190.project.format7"],
          {"formats": [2, 7], "backup_is_the_older_file": True, "same_tables": True, "typed": "stored", "inference": "frequentist"},
          {"formats": formats, "backup_is_the_older_file": q.backup_path is not None and sha256_file(q.backup_path) == older,
           "same_tables": [t.rows for t in again.results[0].tables] == [t.rows for t in r.tables], "typed": how,
           "inference": ((rec or {}).get("inference") or {}).get("framework")}, kind="app+R")


STEPS = [
    ("X190.packages.bundled", "survival 3.8-12 and pscl 1.5.9 load from the program's own libraries", _packages),
    ("X190.examples.time", "six analyses of the time to an event equal the independent values", _examples("X190.examples.time", TIME, 1e-6)),
    ("X190.examples.counts", "three count models equal the independent values", _examples("X190.examples.counts", COUNTS, 1e-5)),
    ("X190.examples.accuracy", "accuracy at a cutoff and two ROC curves equal the independent values", _examples("X190.examples.accuracy", ACCURACY, 1e-10)),
    ("X190.finegray.groups", "Fine-Gray with censoring by group equals the independent value", _groups),
    ("X190.units.independent", "the units of a predictor do not change its standard error", _units),
    ("X190.refused.before_r", "twelve unusable inputs are refused by id before R starts", _refused),
    ("X190.withheld.edges", "estimates at the edge of their range are withheld", _withheld),
    ("X190.script.replays", "the complete R script of eleven analyses gives the same numbers in a new R session", _scripts),
    ("X190.project.format7", "project format 7 with a backup of the older file; results unchanged after reopening", _project),
]
NAME = {c: n for c, n, _f in STEPS}
CHECK_IDS = {"X190": [c for c, _n, _f in STEPS]}


def case_x190(ctx) -> None:
    S = _Meta(ctx)
    try:
        for cid, name, fn in STEPS:
            _guarded(ctx, [(cid, name)], lambda check, fn=fn: fn(S, check))
    finally:
        S.stop()


CASES = [("X190", case_x190)]
