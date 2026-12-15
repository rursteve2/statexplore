"""Acceptance case of SX-ACC-1.6.0-1 (v1.6.0 feature release): V16, executed inside the application that runs the kit (the
frozen executable for a kit run). It covers the v1.6.0 route families merged so far (workstreams B reliability, C
agreement, D PCA / EFA, E structured mixed incl. the GLMMadaptive AGHQ route, F longitudinal, H simulation power, A data
lineage / structured editor) through the production code and the real workspaces.

The route-family configurations, checks and independent references are ONE source shared with ATA-CONTRACT-1.10.0
(qa/ata_adapter/reference/x20, generated from the PF107-PF115 campaigns), embedded byte for byte in `v160_data` and
re-verified at use. Nothing expected is taken from the application:

  V16.fixtures              every embedded input / reference equals its pinned SHA-256
  V16.<fam>.result          every number / count / route / engine check row of the family vs its independent reference
                            (numpy / exact-formula oracle and the separate native R script), the declared tolerance tier
  V16.<fam>.typed           the schema 0.12 typed record (capability id, stored-record verification) and the SAME record
                            after a project save / reopen (stored, verified)
  V16.<fam>.refusal         the family's refusal control: typed id, visible reason and supported alternative, no result
  V16.<fam>.report          Word + Excel report export of the family's results (the result table names are in the report)
  V16.<fam>.edu             "Your analysis in R" for every positive result: a route, a status other than NOT_AVAILABLE,
                            non-empty code without execution / install / file-system calls
     (fam = rel, agree, fa, mixed, long)
  V16.gui.workspaces        the seven v1.6.0 workspaces are registered sections of a real MainWindow and open without an
                            unexpected dialog or an unhandled error
  V16.gui.fa_refusal        Factor Analysis page: too many ML factors refused ON THE PAGE before R (id + alternative
                            visible, nothing added to the project)
  V16.lineage.stale         D01: a derived variable whose source changes is STALE, never refreshed silently, refused as
                            an analysis input (d01.derive.stale_source); an explicit re-derivation is version 2 and equals
                            the closed-form z score
  V16.power.cancel          P06 simulation power cancelled after the first batch: PARTIAL, not final, flagged
                            p06.partial_result, whole batches only, no R process left behind
  V16.runtime.glmmadaptive  the bundled runtime loads GLMMadaptive with version 0.9-9 (package_version semantics:
                            packageVersion() prints 0.9.9; OWN-160-05)

Reserved for workstreams not merged yet (declared in contract.PENDING_CASES, never in the inventory until their data and
checks are added): G16 mediation / moderation, I16 multiple imputation extensions, A16 AMD validation extensions.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import time
import zipfile

from .cases_a7 import _guarded

FAMILIES = {"rel": "ATA-220", "agree": "ATA-221", "fa": "ATA-222", "mixed": "ATA-223", "long": "ATA-224"}
WORKSPACES = ["Scale Development", "Reliability", "Agreement", "Factor Analysis", "Structured Mixed Models",
              "Longitudinal Growth & Covariance", "Simulation Power"]
UNSAFE = ("install.packages(", "system(", "system2(", "shell(", "download.file(", "Sys.setenv(", "unlink(",
          "file.remove(", "setwd(")


def checks() -> list[tuple[str, str]]:
    out = [("V16.fixtures", "embedded v1.6.0 inputs and references equal their pinned SHA-256")]
    for f in FAMILIES:
        out += [(f"V16.{f}.result", f"{f}: numbers / counts / route ids vs the independent references"),
                (f"V16.{f}.typed", f"{f}: typed record 0.12 verified, identical after project save / reopen"),
                (f"V16.{f}.refusal", f"{f}: refusal id, reason and supported alternative visible, no result"),
                (f"V16.{f}.report", f"{f}: Word / Excel report contains the result tables"),
                (f"V16.{f}.edu", f"{f}: educational R code available, no unsafe call")]
    out += [("V16.gui.workspaces", "the seven v1.6.0 workspaces open in a real window"),
            ("V16.gui.fa_refusal", "Factor Analysis page refuses too many ML factors before R"),
            ("V16.lineage.stale", "stale derived variable detected, refused, explicitly re-derived"),
            ("V16.power.cancel", "simulation power Cancel -> PARTIAL, not final, no stray R"),
            ("V16.runtime.glmmadaptive", "bundled GLMMadaptive 0.9-9 loads")]
    return out


V16_CHECKS = checks()
_NAME = dict(V16_CHECKS)


# ==== shared data =======================================================================================================
def _load(name):
    from . import v160_data

    return v160_data.load(name)


def _rows(name):
    return list(csv.DictReader(io.StringIO(_load(name).decode("utf-8"))))


_REF: dict = {}


def ref_value(spec):
    """'<file>#a|b|k1,k2' -> the referenced value (same rule as ATA controller/x20.py)."""
    name, path = spec.split("#", 1)
    if name not in _REF:
        b = _load("REF:" + name).decode("utf-8")
        _REF[name] = list(csv.DictReader(b.splitlines())) if name.endswith(".csv") else json.loads(b)
    data = _REF[name]; toks = path.split("|")
    if name.endswith(".csv"):
        return csv_ref(data, toks, spec)
    for t in toks[:-1]:
        data = data[int(t)] if isinstance(data, list) else data[t]
    last = toks[-1].split(",")
    if len(last) > 1:
        return [data[k] for k in last]
    return data[int(last[0])] if isinstance(data, list) else data[last[0]]


def _num_or_text(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    return int(f) if f.is_integer() and "." not in str(v) and "e" not in str(v).lower() else f


def csv_ref(rows, toks, spec):
    """(case, metric, value) -> 'case|metric'; (key, expected) -> 'key'; any table -> 'col=val|...|column' = the list of
    `column` values of the matching rows (same rule as ATA controller/x20.py)."""
    cols = set(rows[0]) if rows else set()
    if {"case", "metric", "value"} <= cols and len(toks) == 2 and "=" not in toks[0]:
        hit = [r for r in rows if (r["case"], r["metric"]) == (toks[0], toks[1])]
        if len(hit) != 1:
            raise ValueError("reference row missing or ambiguous: " + spec)
        return float(hit[0]["value"])
    if {"key", "expected"} <= cols and len(toks) == 1:
        hit = [r for r in rows if r["key"] == toks[0]]
        if len(hit) != 1:
            raise ValueError("reference key missing or ambiguous: " + spec)
        v = hit[0]["expected"]
        return float(v) if v in ("Inf", "-Inf") else _num_or_text(v)
    flt = [t.split("=", 1) for t in toks[:-1]]
    if not all(len(f) == 2 for f in flt) or toks[-1] not in cols:
        raise ValueError("CSV reference path not understood: " + spec)
    return [_num_or_text(r[toks[-1]]) for r in rows if all(r.get(k) == v for k, v in flt)]


def walk(obj, path):
    for t in path.split("|"):
        if isinstance(obj, list):
            if "=" in t:
                k, v = t.split("=", 1)
                hit = [x for x in obj if isinstance(x, dict) and str(x.get(k)) == v]
                if len(hit) != 1:
                    return None
                obj = hit[0]
            elif t.lstrip("-").isdigit() and -len(obj) <= int(t) < len(obj):
                obj = obj[int(t)]
            else:
                return None
        elif isinstance(obj, dict) and t in obj:
            obj = obj[t]
        else:
            return None
    return obj


def rows_of(spec, n):
    if spec == "*":
        return list(range(n))
    if ":" in spec:
        a, b = spec.split(":")
        return list(range(int(a), int(b))) if int(b) <= n else None
    return [int(spec)] if int(spec) < n else None


def _jsonable(x):
    return json.loads(json.dumps(x, default=str))


_STR = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|`(?:[^`\\]|\\.)*`')


def unsafe_lines(code: str) -> list[str]:
    """Executable lines calling an unsafe function: string literals and comments removed first (the accepted ATA-218 rule,
    controller/x19.py _unsafe_lines). A commented "install once if needed" hint is text, not execution."""
    out = []
    for ln in str(code).splitlines():
        t = _STR.sub('""', ln).split("#", 1)[0].strip()
        if t and any(u in t.replace(" ", "") for u in UNSAFE):
            out.append(ln[:120])
    return out


def _finite(v):
    return type(v) in (int, float) and not isinstance(v, bool) and math.isfinite(v)


def close(a, o, tol):
    if tol == "exact":
        return a == o or (_finite(a) and _finite(o) and float(a) == float(o))
    kind, k = tol.split(":"); k = float(k)
    if not (_finite(a) and _finite(o)):
        return False
    if kind == "cf":
        return abs(a - o) <= k * max(1.0, abs(o))
    if kind == "rel":
        return o != 0 and abs(a / o - 1.0) <= k
    raise ValueError("unknown tolerance " + tol)


def _col(t, c):
    return [r[t.columns.index(c)] for r in t.rows] if c in t.columns else None


def eval_row(r, rec) -> tuple[bool, object, object]:
    """(ok, observed, expected) of one check row on one sub-configuration's record."""
    want = r["ref"][6:] if r["ref"].startswith("EXACT:") else None
    if rec is None:
        return False, "sub-configuration not run", r["ref"]
    kind = r["kind"]
    if kind == "value":
        head, _, rest = r["column"].partition("|")
        base = rec.get("values") if head == "values" else rec.get("record") if head == "record" else None
        a = walk(base, rest) if base is not None and rest else None
        if want is not None:
            return a == want, a, want
        o = ref_value(r["ref"])
        if isinstance(o, list) or isinstance(a, list):
            ok = isinstance(a, list) and isinstance(o, list) and len(a) == len(o) and all(
                (x == y) if r["tol"] == "exact" else close(x, y, r["tol"]) for x, y in zip(a, o))
        else:
            ok = close(a, o, r["tol"])
        return bool(ok), a, o
    if kind == "refusal":
        ref = rec.get("refusal") or {}
        text = " ".join([str(ref.get("message") or "")] + [str(m) for m in ref.get("messages") or []])
        ok = bool(ref) and ref.get("id") == want and f"[{want}]" in text and ("lternative" in text or bool(ref.get("alternative")))
        return bool(ok and (rec.get("result") is None or rec.get("status") == "invalid")), ref.get("id"), want
    res = rec.get("result")
    if res is None or rec.get("status") not in ("ok", "warning") or rec.get("refusal"):
        return False, {"status": rec.get("status"), "refusal": rec.get("refusal")}, r["ref"]
    if kind == "typed":
        sc, cap = want.split("|"); ty = rec.get("typed") or {}
        return ty.get("schema") == sc and ty.get("capability_id") == cap and ty.get("verify_stored") is True, ty, want
    if kind == "route":
        return rec.get("route") == want, rec.get("route"), want
    if kind == "n_used":
        o = ref_value(r["ref"]); return close(res.n_used, o, "exact"), res.n_used, o
    ts = [t for t in res.tables if t.name == r["table"]]
    if len(ts) != 1:
        return False, f"table {r['table']!r} missing or ambiguous", r["ref"]
    t = ts[0]; cols = r["column"].split(",")
    if kind == "cell":
        c = _col(t, cols[0]); a = c[int(r["row"])] if c and len(c) > int(r["row"]) else None
        return a == want, a, want
    o = ref_value(r["ref"])
    if r["row"] == "*" or ":" in r["row"]:
        c = _col(t, cols[0]); idx = rows_of(r["row"], len(c or []))
        a = None if c is None or idx is None else [c[i] for i in idx]; o = list(o)
    else:
        i = int(r["row"]); a = []
        for c in cols:
            v = _col(t, c); a.append(v[i] if v and len(v) > i else None)
        o = list(o) if isinstance(o, list) else [o]
    return bool(a is not None and len(a) == len(o) and all(close(x, y, r["tol"]) for x, y in zip(a, o))), a, o


# ==== family runs =======================================================================================================
def _import(path, measures, labels=None):
    from ..core.importers import import_file

    ds = import_file(path)
    for v, m in measures.items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, "measure", m)
    for v, lab in (labels or {}).items():
        ds.var(v).value_labels = {int(k): x for k, x in lab.items()}
    return ds


def _completed(ds, path):
    import pandas as pd

    long = pd.read_csv(path)
    out = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        out.append(f)
    return out


def _run_record(ctx, w, ds, sub, data) -> dict:
    """Entries returning a record (MI pooled record / AMD partitions), not an AnalysisResult."""
    rec = {"ds": ds, "result": None, "refusal": None, "status": None, "route": None, "typed": None, "record": None}
    try:
        if sub["entry"] == "mi_pooled":
            from ..mi import records as MR
            from ..mi import routes as R

            r = R.run(w, ds, R.MIAnalysisSpec(**sub["spec"]), _completed(ds, data / sub["completions"]),
                      R.SetIdentity(set_id="KIT-" + sub["sub"], plan_id="fixture", plan_hash="n/a", m_planned=sub.get("m", 0)),
                      workdir=ctx.dir("mi_" + sub["sub"]))
            r.pop("script", None)
            sealed = MR.seal(r)
            rec.update(record={**_jsonable(r), "reader": {"schema": MR.verify(sealed)["schema"]}}, status=r.get("status"),
                       sealed=sealed)
        else:
            from ..analysis import model_builder as MB
            from ..discovery import amd16_cv as CV

            m = MB.guided(**sub["model"]); v = CV.ValidationSpec(**sub["spec"])
            if sub["entry"] == "amd_check":
                CV.check_config(ds, [(1, m)], v); rec["status"] = "ok"
            else:
                u = CV.unit_frame(ds, [(1, m)], v); parts = CV.partitions(u, v); CV.verify_parts(u, parts, v)
                rec.update(record={"parts": [{"part": p["part"], "train": list(p["train"]), "test": list(p["test"])}
                                             for p in parts]}, status="ok")
    except Exception as e:      # noqa: BLE001
        rec.update(status="RAISED", refusal={"id": getattr(e, "refusal_id", None) or getattr(e, "rid", None), "message": str(e)})
    return rec


def _typed(res):
    from ..core import typed_result as tr

    try:
        rec = tr.typed_record(res, origin="at_fit")
    except Exception as e:      # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}
    try:
        ok = bool(tr.verify_stored(json.loads(json.dumps(rec, default=str)), res))
    except Exception as e:      # noqa: BLE001
        ok = f"{type(e).__name__}: {e}"
    return {"schema": rec.get("schema"), "capability_id": rec.get("capability_id"), "verify_stored": ok}


def run_family(ctx, w, case_id) -> dict[str, dict]:
    """Every sub-configuration of the family through the production entry it declares; returns {sub: record}."""
    from ..analysis.builders import BY_KEY
    from ..analysis.framework import run_analysis
    from ..analysis.session import RSession

    cm = {r["case_id"]: r for r in _rows("X20_CASE_MAP")}[case_id]
    bundle = json.loads(_load("BUNDLE:" + case_id).decode("utf-8"))
    data = ctx.dir("data_" + case_id)
    for name, text in bundle["datasets"].items():
        (data / name).write_bytes(text.encode("utf-8"))
    out = {}
    for sub in json.loads(cm["configuration_json"])["fields"]["subs"]:
        ds = _import(data / sub["dataset"], sub.get("measures") or {}, sub.get("labels"))
        if sub["entry"] in ("mi_pooled", "amd_partitions", "amd_check"):
            out[sub["sub"]] = _run_record(ctx, w, ds, sub, data)
            continue
        sess = RSession(w, ctx.dir(f"s_{case_id}_{sub['sub']}"))
        rec = {"ds": ds, "result": None, "refusal": None, "status": None, "route": None, "typed": None}
        try:
            if sub["entry"] == "framework":
                res, art = run_analysis(sess, ds, BY_KEY[sub["key"]], sub["variables"], sub["options"])
            elif sub["entry"] == "mlmed":
                from ..analysis import mlmed as MED

                res, art = MED.run(sess, ds, sub["key"], sub["variables"], sub["options"])
            elif sub["entry"] == "agreement":
                from ..analysis import agreement as AG

                res, art = AG.run(sess, ds, sub["key"], sub["variables"], sub["options"])
            else:
                raise ValueError("undeclared entry " + sub["entry"])
        except Exception as e:      # noqa: BLE001   refused before a result (RouteRefusal / AnalysisInputError / Refused)
            rec.update(status="RAISED", refusal={"id": getattr(e, "refusal_id", None) or getattr(e, "rid", None),
                                                 "message": str(e)})
            out[sub["sub"]] = rec
            continue
        vals = res.values or {}
        ref = vals.get("refusal") if isinstance(vals.get("refusal"), dict) else None
        rec.update(result=res, artifacts=art, status=getattr(res.status, "value", str(res.status)),
                   refusal=({**ref, "messages": list(res.messages)} if ref else None),
                   route=next((vals[k].get("route") for k in ("agreement", "reliability", "factor", "long")
                               if isinstance(vals.get(k), dict) and vals[k].get("route")), None),
                   values=_jsonable({k: vals[k] for k in ("routes", "mlmed", "refusal") if k in vals}))
        if not ref:
            rec["typed"] = _typed(res)
        out[sub["sub"]] = rec
    return out


def _family_checks(ctx, w, fam, case_id, check, pid=None):
    pid = pid or f"V16.{fam}"
    from ..core.project import Project
    from ..export.edu_code import for_result
    from ..export.exporters import export

    recs = run_family(ctx, w, case_id)
    rows = [r for r in _rows("X20_CHECKS") if r["case_id"] == case_id]
    groups = {"result": [], "typed": [], "refusal": []}
    for r in rows:
        ok, obs, exp = eval_row(r, recs.get(r["sub"]))
        g = "typed" if r["kind"] == "typed" else "refusal" if r["kind"] == "refusal" else "result"
        groups[g].append((r["check_id"], ok, obs, exp))
    pos = [s for s, rec in recs.items() if rec.get("result") is not None and not rec.get("refusal")]
    # typed record across a project save / reopen (stored, verified, equal)
    reopened = {}
    if pos:
        ds0 = recs[pos[0]]["ds"]
        p = Project(ds0)
        for s in pos:
            p.add_result(recs[s]["result"], recs[s].get("artifacts") or {})
        path = ctx.dir("projects") / f"v16_{fam}.sxp"
        p.save(path)
        p2 = Project.open(path)
        for s in pos:
            r2 = next((x for x in p2.results if x.id == recs[s]["result"].id), None)
            rec2, how = p2.typed_record(r2) if r2 is not None else (None, "missing")
            rec1 = p.typed.get(recs[s]["result"].id)
            reopened[s] = (how, rec1 is not None and rec2 == json.loads(json.dumps(rec1, default=str)) or rec2 == rec1)
    bad = [x for x in groups["result"] if not x[1]]
    check(f"{pid}.result", _NAME[f"{pid}.result"], f"{len(groups['result'])} rows pass",
          f"{len(groups['result']) - len(bad)} pass; failing: {[(c, o, e) for c, _ok, o, e in bad][:6]}",
          ok=bool(groups["result"]) and not bad, kind="app+R", tol="per row (X20_Checks.csv)")
    tb = [x for x in groups["typed"] if not x[1]]
    rb = {s: v for s, v in reopened.items() if not (v[0] == "stored" and v[1])}
    check(f"{pid}.typed", _NAME[f"{pid}.typed"], "typed rows pass; reopened records stored and equal",
          {"failing_rows": [(c, o) for c, _ok, o, _e in tb], "reopen": reopened},
          ok=bool(groups["typed"]) and not tb and bool(reopened) and not rb, kind="app")
    fb = [x for x in groups["refusal"] if not x[1]]
    check(f"{pid}.refusal", _NAME[f"{pid}.refusal"], [e for _c, _ok, _o, e in groups["refusal"]],
          [o for _c, _ok, o, _e in groups["refusal"]], ok=bool(groups["refusal"]) and not fb, kind="app")
    # reports
    rep_ok, rep_obs = False, "no positive result"
    if pos:
        files = export(p, [recs[s]["result"].id for s in pos], ctx.dir(f"report_{fam}"), {"docx", "xlsx"},
                       include_history=False, include_data=False)
        docx = [f for f in files if str(f).endswith(".docx")]; xlsx = [f for f in files if str(f).endswith(".xlsx")]
        want = sorted({t.name for s in pos for t in recs[s]["result"].tables})
        got = []
        if docx:
            with zipfile.ZipFile(docx[0]) as z:
                xml = z.read("word/document.xml").decode("utf-8", "replace")
            from xml.sax.saxutils import escape

            got = [n for n in want if escape(n) in xml or n in xml]
        rep_ok = bool(docx) and bool(xlsx) and got == want
        rep_obs = {"docx": len(docx), "xlsx": len(xlsx), "tables_in_docx": got}
    check(f"{pid}.report", _NAME[f"{pid}.report"], "docx + xlsx with every result table", rep_obs, ok=rep_ok)
    # educational code
    edu = {}
    for s in pos:
        e = for_result(recs[s]["result"])
        unsafe = unsafe_lines(e.code)
        edu[s] = (e.route_id, e.status, len(e.code), unsafe)
    check(f"{pid}.edu", _NAME[f"{pid}.edu"], "a route, available, code without unsafe calls", edu,
          ok=bool(edu) and all(rid and st != "NOT_AVAILABLE" and n > 0 and not u for rid, st, n, u in edu.values()))


# ==== GUI / lineage / power / runtime ====================================================================================
def _gui(ctx):
    from ..core.importers import import_file
    from ..core.project import Project
    from .cases_b2 import _with_window

    data = ctx.dir("gui_data")
    bundle = json.loads(_load("BUNDLE:ATA-222").decode("utf-8"))
    (data / "cont12.csv").write_bytes(bundle["datasets"]["cont12.csv"].encode("utf-8"))

    def body(win, check):
        from ..gui.main_window import SECTIONS

        opened = {}
        for name in WORKSPACES:
            opened[name] = name in SECTIONS and win.page(name) is not None
        check("V16.gui.workspaces", _NAME["V16.gui.workspaces"], {n: True for n in WORKSPACES}, opened)
        win.st.set_project(Project(import_file(data / "cont12.csv")))
        win.pump(0.3)
        pg = win.page("Factor Analysis")
        pg.items.set_selected(list(win.st.dataset.variables))
        wdg = pg.route_widgets["fa_efa"]["n_factors"]
        wdg.setValue(10)
        pg._run("fa_efa")
        win.pump(0.5)
        html = pg.output.toHtml()
        ok = ("f02.efa.too_many_factors" in html and "Supported alternative" in html
              and win.st.project.results == [])
        check("V16.gui.fa_refusal", _NAME["V16.gui.fa_refusal"], "id + alternative on the page, no result",
              {"id_shown": "f02.efa.too_many_factors" in html, "alternative": "Supported alternative" in html,
               "results": len(win.st.project.results)}, ok=ok)
    _with_window(ctx, "v16", [(c, _NAME[c]) for c in ("V16.gui.workspaces", "V16.gui.fa_refusal")], body)


def _lineage(check):
    import numpy as np
    import pandas as pd

    from ..core.dataset import Dataset, DerivedRefused, SourceInfo
    from ..core.derive import DerivedSpec
    from ..core.importers import _infer_meta
    from ..core.lineage import CURRENT, STALE

    df = pd.DataFrame({"pid": [str(i) for i in range(1, 21)], "x": [float((7 * i) % 11) + 0.25 * i for i in range(20)]})
    ds = Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo("kit_v16.csv", "csv"))
    ds.add_derived(DerivedSpec("zx", "zscore", ["x"]), confirmed=True)
    frozen = ds.column("zx").to_numpy(float).copy()
    changed = ds.raw.copy(); changed.loc[3, "x"] = changed.loc[3, "x"] + 5.0
    ds.raw = changed
    st, _why = ds.lineage_status("zx")
    same = bool(np.array_equal(ds.column("zx").to_numpy(float), frozen))
    try:
        ds.require_current(["zx"]); rid = None
    except DerivedRefused as e:
        rid = e.rid
    node = ds.rederive("zx", confirmed=True)
    x = changed["x"].to_numpy(float)
    z = (x - x.mean()) / x.std(ddof=1)
    eq = bool(np.all(np.abs(ds.column("zx").to_numpy(float) - z) <= 1e-12 * np.maximum(1, np.abs(z))))
    obs = {"status": st, "not_refreshed": same, "refused": rid, "version": node.version,
           "current": ds.lineage_status("zx")[0] == CURRENT, "zscore_equal": eq}
    check("V16.lineage.stale", _NAME["V16.lineage.stale"],
          {"status": STALE, "not_refreshed": True, "refused": "d01.derive.stale_source", "version": 2, "current": True,
           "zscore_equal": True}, obs)


def _rscripts():
    import subprocess

    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Rscript.exe", "/FO", "CSV", "/NH"], capture_output=True,
                             text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except OSError:
        return set()
    return {line.split('","')[1] for line in out.splitlines() if line.startswith('"Rscript')}


def _power(ctx, check):
    import threading

    from ..design import simulate as S

    g = S.DGP(structure="two_level", arms=(6, 6), sizes=(4,), beta={"trt": 0.5}, G=((0.25,),), sigma=1.0)
    spec = S.SimSpec(g, S.Analysis(fixed=(("trt",),), random=({"group": ["cluster"]},), target=("trt",)))
    before = _rscripts()
    cancel = threading.Event()

    def prog(d):
        if d["done"] >= 4:
            cancel.set()
    r = S.run(spec, ctx.dir("power"), S.MCSettings(mode="fixed", replicates=400, batch=4, seed=7, workers=2),
              progress=prog, cancel=cancel)
    time.sleep(1.0)
    stray = sorted(_rscripts() - before)
    obs = {"status": r.status, "final": r.final, "flag": any(f["id"] == "p06.partial_result" for f in r.flags),
           "whole_batches": len(r.rows) >= 4 and len(r.rows) % 4 == 0 and len(r.rows) < 400, "stray_r": stray}
    check("V16.power.cancel", _NAME["V16.power.cancel"],
          {"status": "partial", "final": False, "flag": True, "whole_batches": True, "stray_r": []}, obs, kind="app+R")


def _runtime(ctx, check):
    import os
    import subprocess

    from ..rbridge.locate import r_library, r_library_extra

    libs = os.pathsep.join(str(p) for p in (r_library(), r_library_extra()) if p and os.path.isdir(str(p)))
    d = ctx.dir("runtime")
    (d / "glmmadaptive.R").write_text('suppressPackageStartupMessages(library(GLMMadaptive)); '
                                      'cat(as.character(packageVersion("GLMMadaptive")), '
                                      'packageVersion("GLMMadaptive") == package_version("0.9-9"))', encoding="utf-8")
    r = subprocess.run([str(ctx.rscript), "--vanilla", "glmmadaptive.R"], cwd=d, capture_output=True, text=True,
                       timeout=600, env=dict(os.environ, R_LIBS=libs, OPENBLAS_NUM_THREADS="1"),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    check("V16.runtime.glmmadaptive", _NAME["V16.runtime.glmmadaptive"], "0.9.9 TRUE (exit 0, no warning)",
          f"{r.stdout.strip()} (exit {r.returncode}; stderr {r.stderr.strip()[:200]!r})",
          ok=r.returncode == 0 and r.stdout.strip() == "0.9.9 TRUE" and not r.stderr.strip(), kind="R")


# ==== the case ==========================================================================================================
def case_v16(ctx) -> None:
    """The v1.6.0 route families, workspaces, lineage, power cancellation and runtime (see the module text)."""
    from . import v160_data

    def fixtures(check):
        bad = []
        for name in v160_data.SHA256:
            try:
                v160_data.load(name)
            except Exception as e:      # noqa: BLE001
                bad.append(f"{name}: {e}")
        check("V16.fixtures", _NAME["V16.fixtures"], [], bad)
    _guarded(ctx, [("V16.fixtures", _NAME["V16.fixtures"])], fixtures)
    w = ctx.worker()
    try:
        for fam, case_id in FAMILIES.items():
            ids = [(c, _NAME[c]) for c in (f"V16.{fam}.result", f"V16.{fam}.typed", f"V16.{fam}.refusal",
                                           f"V16.{fam}.report", f"V16.{fam}.edu")]
            _guarded(ctx, ids, lambda check, fam=fam, case_id=case_id: _family_checks(ctx, w, fam, case_id, check))
    finally:
        w.stop()
    _gui(ctx)
    _guarded(ctx, [("V16.lineage.stale", _NAME["V16.lineage.stale"])], _lineage)
    _guarded(ctx, [("V16.power.cancel", _NAME["V16.power.cancel"])], lambda check: _power(ctx, check))
    _guarded(ctx, [("V16.runtime.glmmadaptive", _NAME["V16.runtime.glmmadaptive"])], lambda check: _runtime(ctx, check))


# ==== round 2: workstreams G / I / V (same data source as ATA-225 / 226 / 227) ===========================================
G16_CHECKS = [("G16.result", "mediation: paths, level-specific indirect effects, routes vs the PF117 oracle"),
              ("G16.typed", "mediation: typed record 0.12 (M01), identical after project save / reopen"),
              ("G16.refusal", "mediation: conflated levels refused with id, reason and alternative"),
              ("G16.report", "mediation: Word / Excel report contains the result tables"),
              ("G16.edu", "mediation: educational R code available, no unsafe call")]
I16_CHECKS = [("I16.result", "MI custom contrasts C1-C4 + Holm vs the PF124 native oracle; record schema 1.1"),
              ("I16.reader", "pooled record 1.1 seals and verifies; the v1.5.1 reader (1.0 only) refuses it"),
              ("I16.display", "pooled record display: custom-contrast table with every declared contrast, no p shown as 0"),
              ("I16.refusal", "contrasts on a route without a coefficient vector refused (i07.contrast.route)")]
A16_CHECKS = [("A16.partitions", "grouped validation partitions = the committed PF125 partition (5 parts)"),
              ("A16.refusal", "row-level split of clustered data refused (v02.cv.leakage) before any split")]
_NAME.update(dict(G16_CHECKS + I16_CHECKS + A16_CHECKS))


def _rows_for(case_id):
    return [r for r in _rows("X20_CHECKS") if r["case_id"] == case_id]


def case_g16(ctx) -> None:
    """Multilevel mediation (workstream G) through the production route, independent PF117 references."""
    w = ctx.worker()
    try:
        _guarded(ctx, G16_CHECKS, lambda check: _family_checks(ctx, w, "med", "ATA-225", check, pid="G16"))
    finally:
        w.stop()


def case_i16(ctx) -> None:
    """MI custom contrasts and the pooled record schema 1.1 (workstream I), independent PF124 native references."""
    def body(check):
        from ..mi import records as MR

        w = ctx.worker()
        try:
            recs = run_family(ctx, w, "ATA-226")
        finally:
            w.stop()
        rows = _rows_for("ATA-226")
        res = [(r["check_id"],) + eval_row(r, recs.get(r["sub"])) for r in rows]
        pos = [x for x in res if not x[0].endswith(".refusal")]
        bad = [x for x in pos if not x[1]]
        check("I16.result", _NAME["I16.result"], f"{len(pos)} rows pass", f"{len(pos) - len(bad)} pass; failing {[(c, o, e) for c, _k, o, e in bad][:5]}",
              ok=bool(pos) and not bad, kind="app+R", tol="per row (X20_Checks.csv)")
        k1 = recs["K1_contrasts"]; sealed = k1.get("sealed")
        try:
            ver = MR.verify(sealed)["schema"]
        except Exception as e:      # noqa: BLE001
            ver = f"{type(e).__name__}: {e}"
        old = MR.READABLE                      # the v1.5.1 reader = this reader with READABLE = (1.0,) (test_I07 emulation)
        try:
            MR.READABLE = ("sx-mi-pooled-result/1.0",)
            MR.verify(sealed); old_says = "accepted"
        except Exception as e:      # noqa: BLE001
            old_says = "preserved, not interpreted" if "preserved, not interpreted" in str(e) else f"{type(e).__name__}: {e}"
        finally:
            MR.READABLE = old
        check("I16.reader", _NAME["I16.reader"], {"verified": "sx-mi-pooled-result/1.1", "v151_reader": "preserved, not interpreted"},
              {"verified": ver, "v151_reader": old_says})
        cm = {r["case_id"]: r for r in _rows("X20_CASE_MAP")}["ATA-226"]
        spec = next(x for x in json.loads(cm["configuration_json"])["fields"]["subs"] if x["sub"] == "K1_contrasts")["spec"]
        labels = [c["label"] for c in spec["contrast_specs"]]                     # the declared labels, in order
        try:
            disp = MR.display(sealed)
            cc = disp.get("custom_contrasts") or {}
            shown = [row[0] for row in cc.get("rows", [])]
            p_zero = [row for row in cc.get("rows", []) if any(str(x).strip() in ("0", "p = 0") for x in row[5:])]
        except Exception as e:      # noqa: BLE001
            shown, p_zero = f"{type(e).__name__}: {e}", None
        check("I16.display", _NAME["I16.display"], {"rows": labels, "p_shown_as_zero": []}, {"rows": shown, "p_shown_as_zero": p_zero})
        ref = [x for x in res if x[0].endswith(".refusal")]
        check("I16.refusal", _NAME["I16.refusal"], "every refusal row passes", [(c, o) for c, _k, o, _e in ref],
              ok=bool(ref) and all(k for _c, k, _o, _e in ref))
    _guarded(ctx, I16_CHECKS, body)


def case_a16(ctx) -> None:
    """Structured model discovery validation partitions (workstream V), committed independent PF125 partition."""
    def body(check):
        w = ctx.worker()
        try:
            recs = run_family(ctx, w, "ATA-227")
        finally:
            w.stop()
        res = [(r["check_id"],) + eval_row(r, recs.get(r["sub"])) for r in _rows_for("ATA-227")]
        part = [x for x in res if x[0].endswith(".partitions")]; ref = [x for x in res if x[0].endswith(".refusal")]
        check("A16.partitions", _NAME["A16.partitions"], "5 parts equal", [(c, k) for c, k, _o, _e in part],
              ok=len(part) == 5 and all(k for _c, k, _o, _e in part))
        check("A16.refusal", _NAME["A16.refusal"], "v02.cv.leakage", [o for _c, _k, o, _e in ref],
              ok=bool(ref) and all(k for _c, k, _o, _e in ref))
    _guarded(ctx, A16_CHECKS, body)


CASES = [("V16", case_v16), ("G16", case_g16), ("I16", case_i16), ("A16", case_a16)]
