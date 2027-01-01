"""Developer verification harness for the educational R code (V15-PF15; not a shipped feature).

For a case: build the synthetic data, run the PRODUCTION analysis in the app's R worker, generate 'Your analysis in R'
with export.edu_code.for_result, export the consented prepared data with export.edu_data.export (the same function
the GUI uses), then run the exported analysis.R in a FRESH ordinary Rscript process (not the app worker; only the
pinned package library on .libPaths) followed by a probe block that writes the requested R values as JSON, and compare
them with the app's typed result tables."""
from __future__ import annotations

import json
import math
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]


def _pinned_lib() -> str:
    """The pinned package library for the fresh R process: STATEXPLORE_R_LIB (the application's own convention; the
    qualification runner points it at the frozen portable's rlib) when set, else the repo's r/library. The fresh process
    strips every R_* variable, so the library must be named explicitly here (a clean source checkout has no r/library)."""
    env = os.environ.get("STATEXPLORE_R_LIB", "").strip()
    if env and Path(env).is_dir():
        return Path(env).as_posix()
    return (REPO / "r" / "library").as_posix()


LIB = _pinned_lib()
CASES_FILE = REPO / "tests" / "fixtures" / "v150" / "V15-PF15" / "cases.json"


def load_cases() -> list[dict[str, Any]]:
    return json.loads(CASES_FILE.read_text(encoding="utf-8"))["cases"]


def rscript() -> str:
    from statexplore.rbridge.locate import find_rscript

    p = find_rscript()
    if p is None:
        raise RuntimeError("R is not installed")
    p = Path(p)
    x64 = p.parent / "x64" / "Rscript.exe"
    return str(x64 if x64.is_file() else p)


def dataset(tmp: Path, data: str, measures: dict[str, str] | None = None):
    import tests.v150_rcode_data as D
    from statexplore.core.importers import import_file
    from statexplore.core.variables import Measure

    df = getattr(D, data)()
    p = tmp / f"{data}.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for n, m in (measures or {}).items():
        ds.set_variable_field(n, "measure", Measure(m))
    return ds


def run_case_app(session, ds, case: dict[str, Any]):
    """The production analysis of a case: builder specs, mixed models or survey analyses."""
    kind = case.get("kind", "builder")
    if kind == "builder":
        from statexplore.analysis.builders import BY_KEY
        from statexplore.analysis.framework import run_analysis

        res, _ = run_analysis(session, ds, BY_KEY[case["key"]], case["vars"], case.get("opts") or {})
    elif kind == "mixed":
        from statexplore.analysis import mixed as MX

        res, _ = MX.run(session, ds, MX.MixedSpec(**case["spec"]))
    elif kind == "survey":
        from statexplore.analysis import survey as SV

        a = case["survey"]
        res, _ = SV.run(session, ds, SV.SurveyDesign(**a["design"]), a["analysis"], a["variables"], a.get("outcome"),
                        a.get("conf", 0.95), a.get("rank_scores", "wilcoxon"))
    elif kind == "eda":
        from statexplore.analysis import eda as E

        a = case["eda"]
        if a["fn"] == "describe":
            res = E.describe(session, ds, a["variables"], a.get("group"))
        elif a["fn"] == "frequencies":
            res = E.frequencies(session, ds, a["variables"])
        else:
            res = E.crosstab(session, ds, a["row"], a["col"])
    else:
        raise ValueError(kind)
    return res


@dataclass
class RRun:
    returncode: int
    stdout: str
    stderr: str
    values: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


PROBE_HEAD = "\n# ---- developer probe (test harness only) ----\n"


def run_fresh(folder: Path, probes: dict[str, str] | None = None, timeout: float = 300, script: str = "analysis.R",
              lib: str | None = LIB) -> RRun:
    """Run `script` in a fresh Rscript (ordinary R, working directory = the export folder), then evaluate `probes`
    (name -> R expression) and write them to probe.json with 17 significant digits."""
    runner = folder / "_run_probe.R"
    pr = probes or {}
    libs = ", ".join(json.dumps(x) for x in ([lib] if isinstance(lib, str) else lib or []))     # v1.9.0: also several libraries
    lines = [f".libPaths(c({libs}, .libPaths()))" if lib else "",
             "sx_probe_w <- character()",
             "withCallingHandlers(source(" + json.dumps(script) + ", local = globalenv(), encoding = \"UTF-8\"),",
             "  warning = function(w) { sx_probe_w <<- c(sx_probe_w, conditionMessage(w)); invokeRestart(\"muffleWarning\") })",
             "sx_probe <- list()"]
    for k, expr in pr.items():
        lines.append(f"sx_probe[[{json.dumps(k)}]] <- tryCatch(I(as.numeric(unname(unlist({expr})))), "
                     "error = function(e) paste('ERROR', conditionMessage(e)))")
    lines.append("writeLines(jsonlite::toJSON(list(values = sx_probe, warnings = I(sx_probe_w)), digits = I(17), "
                 "auto_unbox = TRUE, na = 'null'), 'probe.json', useBytes = TRUE)")
    runner.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("R_")}
    env["R_LIBS_USER"] = "NULL_NOT_USED"
    p = subprocess.run([rscript(), "--vanilla", runner.name], cwd=folder, capture_output=True, timeout=timeout,
                       env=env)
    out = RRun(p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace"))
    pj = folder / "probe.json"
    if pj.is_file():
        d = json.loads(pj.read_text(encoding="utf-8"))
        out.values = d.get("values") or {}
        out.warnings = list(d.get("warnings") or [])
    runner.unlink(missing_ok=True)
    return out


def table_value(res, table: str, column: str, row: Any = 0):
    for t in res.tables:
        if t.name == table or t.name.startswith(table):
            if isinstance(row, str):
                idx = None
                if t.row_names and row in t.row_names:
                    idx = t.row_names.index(row)
                else:
                    for i, r in enumerate(t.rows):
                        if any(isinstance(c, str) and c == row for c in r):
                            idx = i
                            break
                if idx is None:
                    raise KeyError(f"row {row!r} not in {t.name}: {t.row_names or [r[0] for r in t.rows]}")
            else:
                idx = int(row)
            return t.rows[idx][t.columns.index(column)]
    raise KeyError(f"no table {table!r} in {[t.name for t in res.tables]}")


def close(a: float, b: float, rel: float, abs_: float = 1e-12) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


def compare(res, run: RRun, compare_spec: list[list[Any]], rel: float) -> list[str]:
    """[] when every compared output agrees; otherwise one line per disagreement."""
    bad = []
    for item in compare_spec:
        name, table, column, row = item[:4]
        got = run.values.get(name)
        if isinstance(got, str) or got is None:
            bad.append(f"{name}: probe failed ({got})")
            continue
        got = got[0] if isinstance(got, list) else got
        want = table_value(res, table, column, row)
        if not isinstance(want, (int, float)):
            bad.append(f"{name}: app value {want!r} is not numeric")
            continue
        if not close(float(got), float(want), rel):
            bad.append(f"{name}: R {got!r} vs app {want!r} ({table}/{column}/{row})")
    return bad
