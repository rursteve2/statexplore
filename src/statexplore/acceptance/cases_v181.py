"""Acceptance case of SX-ACC-1.8.1-1 (v1.8.1): X181, the corrections of the independent audit of 1.8.0 and three planned checks that had
only been run from source, executed inside the application that runs the kit. Every table is written by the case itself; the expected
states are written by hand.

  X181.arms.refused        one group of participants in two rows or on both sides (A180-01): refused by id before R starts
  X181.arms.allowed        separate groups, blank names, an excluded row and a declared local label run
  X181.decimals.csv        a CSV keeps the written decimals of published limits (A180-02)
  X181.decimals.excel      number cells of a workbook need a confirmation when rounding decides; text cells do not
  X181.stored.flagged      a stored result whose input is held now stays readable, is out of date and is not exported
  X181.limits.grid         MA-036: 126 data sets around the limit of 2,000 SD and 49 around the other limits
  X181.export.private      MA-033: left-out names, identifiers and notes are in no exported file; the R code replays the numbers
  X181.save.interrupted    MA-032: a save that ends in the middle leaves the old file, a readable backup and no remains
"""
from __future__ import annotations

import json
from typing import Any

from .cases_a7 import _guarded
from .cases_v180 import BIN, _Meta, _RStarted, define

CELLS = [(5, 50, 8, 52), (8, 52, 9, 61), (3, 40, 6, 41)]
ARMS = {"arm_t": "arm_t", "arm_c": "arm_c"}
CI = ("study", "yi", "ci_low", "ci_high")


def _file(S, name: str, text: str):
    from ..core.importers import import_file

    p = S.ctx.dir("x181") / name
    p.write_text(text, encoding="utf-8")
    return import_file(p)


def _arms(S, name: str, pairs) -> Any:
    head = "study,event_T,total_T,event_C,total_C,arm_t,arm_c\n"
    return _file(S, f"arms_{name}.csv", head + "".join(
        f"S{i + 1},{','.join(map(str, CELLS[i]))},{t},{c}\n" for i, (t, c) in enumerate(pairs)))


def _limits(**kw):
    from ..analysis.meta.model import Synthesis

    return Synthesis(**{"kind": "generic", "measure": "GEN", "scale": "difference", "uncertainty": "ci", "ci_normal_confirmed": True,
                        "columns": {c: c for c in CI}, "direction_confirmed": True, "leave_one_out": False, **kw})


def _outcome(ds, syn) -> list[Any]:
    """[state, refusal id] with an engine that must not be reached; ["runs", number of studies] when it is."""
    from ..analysis.meta import check, engine

    class NoR:
        def run(self, *_a, **_k):
            raise _RStarted
    try:
        c = engine.fit(NoR(), ds, syn)[0].values["meta"]
    except _RStarted:
        return ["runs", check.run(ds, syn).k]
    return [c["state"], c["refusal"]["id"]]


# ==== checks ============================================================================================================
def _arms_refused(S, check) -> None:
    cases = {"comparison, then intervention": ([("A", "B"), ("B", "D"), ("E", "F")], "meta.dep.arm"),
             "intervention, then comparison": ([("B", "A"), ("D", "B"), ("E", "F")], "meta.dep.arm"),
             "capital letters and spaces": ([("A", "Arm 7"), ("  aRM   7", "D"), ("E", "F")], "meta.dep.arm"),
             "both sides of one row": ([("A", "B"), ("D", "D"), ("E", "F")], "meta.dep.same_arm"),
             "shared comparison": ([("A", "B"), ("C", "B"), ("E", "F")], "meta.dep.control"),
             "shared intervention": ([("A", "B"), ("A", "D"), ("E", "F")], "meta.dep.control")}
    got = {k: _outcome(_arms(S, f"r{i}", p), define("RR", ARMS)) for i, (k, (p, _r)) in enumerate(cases.items())}
    check("X181.arms.refused", NAME["X181.arms.refused"], {k: ["refused", r] for k, (_p, r) in cases.items()}, got)


def _arms_allowed(S, check) -> None:
    from ..analysis.meta.model import Decision, LocalArm

    cross = [("A", "usual care"), ("Usual Care", "D"), ("E", "F")]
    got = {"separate": _outcome(_arms(S, "a0", [("A", "B"), ("C", "D"), ("E", "F")]), define("RR", ARMS)),
           "blank": _outcome(_arms(S, "a1", [("A", ""), ("", "B"), (" ", "")]), define("RR", ARMS)),
           "local label": _outcome(_arms(S, "a2", cross), define("RR", ARMS, local_arms=(LocalArm("usual care", "own patients", ("S1", "S2")),))),
           "row excluded": _outcome(_arms(S, "a3", cross), define("RR", ARMS, decisions=(Decision(2, "exclude", "same patients", label="S2"),)))}
    c = S.run("own", "RR", ARMS, ds=_arms(S, "a4", [("A", "B"), ("C", "D"), ("E", "F")]))
    got["fitted in R"] = [c["state"], c["counts"]["k"]]
    check("X181.arms.allowed", NAME["X181.arms.allowed"], {"separate": ["runs", 3], "blank": ["runs", 3], "local label": ["runs", 3],
                                                           "row excluded": ["runs", 2], "fitted in R": ["fitted", 3]}, got, kind="app+R")


def _csv(S, check) -> None:
    held, runs = ["refused", "meta.row.ci_asymmetric"], ["runs", 2]
    want = {"2.00,1.00,4.00": held, "2.00e0,1.00e0,4.00e0": held, "2,1.00,4": ["refused", "meta.row.ci_precision"], "2.50,1.00,4.00": runs, "2.51,1.00,4.00": runs, "2,1,4": runs}
    got = {k: _outcome(_file(S, f"ci{i}.csv", f"study,yi,ci_low,ci_high\nA,{k}\nB,3.00,2.00,4.00\n"), _limits()) for i, k in enumerate(want)}
    check("X181.decimals.csv", NAME["X181.decimals.csv"], want, got)


def _excel(S, check) -> None:
    import pandas as pd

    from ..core.importers import import_file

    def book(name, rows):
        p = S.ctx.dir("x181") / name
        pd.DataFrame(rows, columns=list(CI)).to_excel(p, index=False)
        return import_file(p)
    n = book("numbers.xlsx", [["A", 2.0, 1.0, 4.0], ["B", 3.0, 2.0, 4.0]])
    t = book("texts.xlsx", [["A", "2.00", "1.00", "4.00"], ["B", "3.00", "2.00", "4.00"]])
    got = {"numbers": _outcome(n, _limits()), "stated 2": _outcome(n, _limits(ci_decimals=2)), "stated 0": _outcome(n, _limits(ci_decimals=0)),
           "confirmed": _outcome(n, _limits(ci_decimals_confirmed=True)), "texts": _outcome(t, _limits())}
    check("X181.decimals.excel", NAME["X181.decimals.excel"], {
        "numbers": ["refused", "meta.row.ci_precision"], "stated 2": ["refused", "meta.row.ci_asymmetric"], "stated 0": ["runs", 2],
        "confirmed": ["runs", 2], "texts": ["refused", "meta.row.ci_asymmetric"]}, got)


def _stored(S, check) -> None:
    """The stored result is made with the arm rule switched off, as 1.8.0 would have made it."""
    from ..analysis.meta import check as CK
    from ..analysis.meta import engine, state
    from ..analysis.meta.refusals import MetaRefused
    from ..core.project import Project

    ds, syn = _arms(S, "stored", [("A", "B"), ("B", "D"), ("E", "F")]), define("RR", ARMS)
    p, path, rule = Project(ds), S.ctx.dir("x181") / "stored.sxp", CK._arms
    try:
        CK._arms = lambda *_a: None
        res, art = engine.fit(S.sess, ds, syn)
        state._HELD.clear()
        p.add_result(res, art)
        recorded = p.meta.add(state.MetaSlot(syn)).record_fit(res, ds)
    finally:
        CK._arms = rule
        state._HELD.clear()
    p.save(path)
    q = Project.open(path)
    r = q.results[0]
    st = state.result_status(r, q.meta, q.dataset)
    try:
        state.export_guard(q, [r])
        export = "exported"
    except MetaRefused as e:
        export = e.rid
    check("X181.stored.flagged", NAME["X181.stored.flagged"],
          {"recorded": True, "readable": "", "same_numbers": True, "state": "stale", "reason": True, "export": "meta.state.stale"},
          {"recorded": recorded, "readable": state.readable(r), "same_numbers": r.values["meta"]["main"] == res.values["meta"]["main"], "state": st.state,
           "reason": any("the input check of this version stops this analysis" in x for x in st.reasons), "export": export}, kind="app+R")


def _grid(S, check) -> None:
    """The planned cases of tools/planning180: whole numbers with a sample SD of exactly 1, so the mean is exactly on the limit."""
    import numpy as np
    import pandas as pd

    from ..analysis.sem import parse
    from ..analysis.sem.engine import prepare
    from ..core.importers import import_file

    base, bad, count, others = parse("m ~ x\ny ~ x + m"), [], 0, 0
    path = S.ctx.dir("x181") / "grid.csv"

    def blocked(df, model) -> bool:
        df.to_csv(path, index=False)
        return bool(prepare(import_file(path), model)[2].blocked)
    for k in range(5, 12):
        n = 1 + sum(j * j for j in range(-k, k + 1))
        d = np.zeros(n)
        d[:2 * k + 1] = np.arange(-k, k + 1)
        m, y = np.random.default_rng(n).normal(size=(2, n))
        for c in (-2001, -2000, -1999, 1999, 2000, 2001):
            df = pd.DataFrame({"x": d + c, "m": m, "y": y})
            miss = df.assign(y=df["y"].mask(df.index % 7 == 3))
            two = pd.concat([df.assign(g="A"), df.assign(g="B")], ignore_index=True)
            for design, frame, model in (("one", df, base), ("fiml", miss, base.with_options(missing="fiml")), ("group", two, base.with_options(group="g"))):
                count += 1
                if blocked(frame, model) != (abs(c) >= 2000):
                    bad.append([n, c, design])
        mm, x = np.random.default_rng(n).normal(size=(2, n))
        whole = np.random.default_rng(n + 1).permutation(d).astype(int)
        for what, vals, inside in (("mean 999,999", whole + 999999, True), ("mean 1,000,000", whole + 1000000, True), ("mean 1,000,001", whole + 1000001, False),
                                   ("SD 1e7", whole * 10**7, True), ("SD 1.0001e7", whole * 10001000, False), ("SD 1e-4", [f"{v}e-4" for v in whole], True),
                                   ("SD 0.9999e-4", [f"{v * 0.9999:.4f}e-4" for v in whole], False)):
            pd.DataFrame({"x": x, "m": mm, "y": vals}).to_csv(path, index=False)
            s = next(t for t in prepare(import_file(path), base)[2].scales if t["variable"] == "y")
            others += 1
            if bool(s["supported"]) != inside:
                bad.append([n, what])
    check("X181.limits.grid", NAME["X181.limits.grid"], {"cases": 126, "cases_on_the_other_limits": 49, "different": []},
          {"cases": count, "cases_on_the_other_limits": others, "different": bad[:8]})


def _export(S, check) -> None:
    import re
    import zipfile

    from ..analysis.meta import engine
    from ..analysis.meta.model import Decision, LocalArm
    from ..analysis.meta.state import MetaSlot
    from ..core.project import Project
    from ..export import meta_export as MX
    from ..export import meta_fields as MF

    marks = ("STUDY", "COHORT", "REPORT", "ARMT", "ARMC", "ROB", "NOTE", "UNUSED")
    rows = "".join(",".join([*(f"MARK{m}{i:02d}" for m in marks), *map(str, CELLS[i % 3])]) + "\n" for i in range(4))
    ds = _file(S, "marked.csv", ",".join([*(f"C{m}" for m in marks), "event_T", "total_T", "event_C", "total_C"]) + "\n" + rows)
    syn = define("RR", {"study": "CSTUDY", "cohort": "CCOHORT", "report": "CREPORT", "arm_t": "CARMT", "arm_c": "CARMC", "risk_of_bias": "CROB",
                        "note": "CNOTE"}, notes="MARKFREE", local_arms=(LocalArm("markarmc00", "MARKLOCAL, as in MARKSTUDY01", ("MARKSTUDY00",)),),
                 decisions=(Decision(4, "exclude", "MARKREASON of MARKSTUDY03", label="MARKSTUDY03"),))
    p = Project(ds)
    res, art = engine.fit(S.sess, ds, syn)
    p.add_result(res, art)
    p.meta.add(MetaSlot(syn)).record_fit(res, ds)

    def words(folder) -> dict[str, str]:
        out = {}
        for f in sorted(x for x in folder.rglob("*") if x.is_file()):
            b = f.read_bytes()
            if zipfile.is_zipfile(f):
                with zipfile.ZipFile(f) as z:
                    b = b"\n".join(z.read(n) for n in z.namelist())
            out[f.relative_to(folder).as_posix()] = b.decode("utf-8", "replace")
        return out
    found = {}
    for name, fields in (("nothing", ()), ("all", tuple(MF.FIELDS))):
        d = S.ctx.dir("x181") / f"export_{name}"
        MF.set_fields(p, fields)
        MX.export_publication(p, res.id, d, include_data=True)
        found[name] = words(d)
    none, every = found["nothing"], "\n".join(found["all"].values())
    code = next(k for k in none if k.endswith("R/complete.R"))
    folder = S.ctx.dir("x181") / "replay"
    folder.mkdir(exist_ok=True)
    from ..rbridge.locate import r_library_extras

    extra = ", ".join(json.dumps(str(x).replace("\\", "/")) for x in r_library_extras())     # source run: the additions are separate folders
    (folder / "complete.R").write_text((f".libPaths(c(.libPaths(), {extra}))\n" if extra else "") + none[code], encoding="utf-8", newline="\n")
    r = S.ctx.run_r(folder, "complete.R", timeout=300)
    line = next((x for x in r.stdout.splitlines() if x.startswith("estimate, lower, upper:")), ":")
    m = res.values["meta"]["main"]
    try:
        same = [float(x) for x in line.split(":", 1)[1].split()] == [m["estimate"], m["low"], m["high"]]
    except ValueError:
        same = False
    check("X181.export.private", NAME["X181.export.private"],
          {"files_with_left_out_text": [], "files_with_a_path": [], "selected_text_present": True, "unused_column_absent": True, "replay_same": True},
          {"files_with_left_out_text": [k for k, t in none.items() if re.search("mark(study|cohort|report|arm|rob|note|free|local|reason|unused)", t, re.I)],
           "files_with_a_path": [k for k, t in none.items() if not k.endswith((".png", ".pdf")) and re.search(r"[A-Za-z]:[\\/](?!/)|/Users/", t)],
           "selected_text_present": all(f"MARK{x}" in every for x in ("STUDY01", "COHORT01", "ARMC01", "NOTE01", "FREE", "REASON", "LOCAL")),
           "unused_column_absent": "MARKUNUSED" not in every, "replay_same": same}, kind="app+R", evidence=f"{len(none)} files searched; replay exit {r.returncode}")


def _interrupted(S, check) -> None:
    """The save stops with an error once before the new file is complete and once before it takes the old one's place (a full disk, a
    closed program). A process that is ended from outside is tested with the portable program by tools/platform180/trial.py."""
    import os

    from ..core import persistence as PS
    from ..core.project import Project
    from .integrity import sha256_file

    folder, got = S.ctx.dir("x181") / "stop", {}
    folder.mkdir(exist_ok=True)
    path = folder / "study.sxp"
    p = Project(S.data("restraints"))
    p.save(path)
    old = sha256_file(path)

    class Stop(BaseException):
        pass

    def stop(*_a, **_k):
        raise Stop
    for name, owner, attr in (("while writing", PS, "fsync_file"), ("before the exchange", PS, "validate_written")):
        q, real = Project.open(path), getattr(owner, attr)
        q.settings["x181"] = name
        try:
            setattr(owner, attr, stop)
            q.save(path)
            ended = False
        except Stop:
            ended = True
        finally:
            setattr(owner, attr, real)
        got[name] = {"ended": ended, "old_file_unchanged": sha256_file(path) == old, "opens": len(Project.open(path).dataset.raw),
                     "remains": sorted(x for x in os.listdir(folder) if x.endswith(".tmp"))}
    q = Project.open(path)
    q.settings["x181"] = "complete"
    q.save(path)
    got["next save"] = Project.open(path).settings.get("x181")
    n = len(p.dataset.raw)
    step = {"ended": True, "old_file_unchanged": True, "opens": n, "remains": []}
    check("X181.save.interrupted", NAME["X181.save.interrupted"], {"while writing": step, "before the exchange": step, "next save": "complete"}, got)


STEPS = [
    ("X181.arms.refused", "one group of participants in two rows or on both sides is refused before R starts", _arms_refused),
    ("X181.arms.allowed", "separate groups, blank names, an excluded row and a declared local label run", _arms_allowed),
    ("X181.decimals.csv", "a CSV keeps the written decimals of published limits", _csv),
    ("X181.decimals.excel", "number cells need a confirmation when rounding decides, text cells do not", _excel),
    ("X181.stored.flagged", "a stored result whose input is held now is readable, out of date and not exported", _stored),
    ("X181.limits.grid", "the published limits decide 126 and 49 data sets on and beside them", _grid),
    ("X181.export.private", "left-out names, identifiers and notes are in no exported file; the code replays", _export),
    ("X181.save.interrupted", "a save that ends in the middle leaves the old file and no remains", _interrupted),
]
NAME = {c: n for c, n, _f in STEPS}
CHECK_IDS = {"X181": [c for c, _n, _f in STEPS]}


def case_x181(ctx) -> None:
    S = _Meta(ctx)
    try:
        for cid, name, fn in STEPS:
            _guarded(ctx, [(cid, name)], lambda check, fn=fn: fn(S, check))
    finally:
        S.stop()


CASES = [("X181", case_x181)]
