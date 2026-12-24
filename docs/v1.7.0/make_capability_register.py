"""Builds docs/v1.7.0/capability_register_v1.7.0.csv from the LIVE code (never hand-edited). Run from the repository root
with the application's Python:

    python docs/v1.7.0/make_capability_register.py [--check]

Rows, in this order:
1. exactly the rows the v1.6.3 generator (docs/v1.6.3/make_capability_register.py, unchanged; it derives them from the live
   code through the v1.6.2 / v1.6.1 / v1.6.0 generators) gives, every column including v163_note, + `v170_note`:
   "unchanged since v1.6.3" when the row equals the published docs/v1.6.3/capability_register_v1.6.3.csv row, else the
   differing columns, or "NEW since v1.6.3". The ids NEW in that inherited chain must be exactly a subset of
   V170_NEW_IDS (reviewed list): any other growth of the historical families refuses the build.
2. the v1.7.0 CFA/SEM families, which live outside the v1.6.0 hooks (analysis/sem/refusals.py: "the v1.6.0 route roster
   and capability register are historical records and must not grow"):
   - `V170_SEM_REFUSAL`: every typed SEM refusal id declared when every module of statexplore.analysis.sem is imported
     (reason, supported alternative, declaring module);
   - `V170_SEM_ESTIMATOR`: every registered SEM estimator with its indicator types and missing-data treatments;
   - `V170_SEM_TEACHING`: the SEM teaching routes (extensions/ws_sem_res.py TEACHING_ROUTES);
   - `V170_EDU_CODE`: the SEM education-code route edu.sem (hook V170_EDU_CODE_ROUTES since the REC7-01 fix; the
     inherited chain does not list it).
Qualification status is NOT claimed here; `roster_disposition` names the v1.7.0 traceability rows
(requirements_traceability_v1.7.0.csv) whose refusal_or_flag_id lists the id.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import importlib.util
import io
import pathlib
import pkgutil

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "capability_register_v1.7.0.csv"
V163_GEN = ROOT / "docs" / "v1.6.3" / "make_capability_register.py"
V163_CSV = ROOT / "docs" / "v1.6.3" / "capability_register_v1.6.3.csv"
TRACE = HERE / "requirements_traceability_v1.7.0.csv"
# reviewed growth of the historical (v1.6.0-hook) families in v1.7.0: none since REC7-01 was fixed at integration
# (edu.sem is registered through the v1.7.0 hook V170_EDU_CODE_ROUTES and listed below as V170_EDU_CODE)
V170_NEW_IDS: frozenset[str] = frozenset()


def _v163():
    spec = importlib.util.spec_from_file_location("make_capability_register_v163", V163_GEN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _sem_modules() -> list[str]:
    import statexplore.analysis.sem as S

    names = sorted(m.name for m in pkgutil.iter_modules(S.__path__))
    for nm in names:
        importlib.import_module(f"statexplore.analysis.sem.{nm}")
    return names


def _declaring_module(rid: str, names: list[str]) -> str:
    sem = ROOT / "src" / "statexplore" / "analysis" / "sem"
    hits = [nm for nm in names if f'"{rid}"' in (sem / f"{nm}.py").read_text(encoding="utf-8")]
    return "analysis/sem/" + (hits[0] if hits else "refusals") + ".py"


def _trace_routes() -> dict[str, list[str]]:
    routes: dict[str, list[str]] = {}
    with TRACE.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["v170_change"].startswith("NEW_V170"):
                for rid in r["refusal_or_flag_id"].split("; "):
                    if rid:
                        routes.setdefault(rid, []).append(r["route_id"])
    return routes


def build() -> tuple[list[str], list[dict]]:
    fields, rows = _v163().build()
    with V163_CSV.open(encoding="utf-8", newline="") as f:
        old = {r["id"]: r for r in csv.DictReader(f)}
    new = set()
    for r in rows:
        o = old.get(r["id"])
        if o is None:
            note = "NEW since v1.6.3 (v1.7.0 SEM; registered through a v1.6.0 hook, defect REC7-01)"
            new.add(r["id"])
        else:
            diff = [k for k in fields if (r.get(k) or "") != (o.get(k) or "")]
            note = "unchanged since v1.6.3" if not diff else "changed since v1.6.3: " + ", ".join(diff)
        r["v170_note"] = note
    gone = sorted(set(old) - {r["id"] for r in rows})
    if gone:
        raise SystemExit(f"ids of the v1.6.3 register missing from the live code: {gone[:10]}")
    if not new <= V170_NEW_IDS:
        raise SystemExit(f"the historical families grew by unreviewed ids: {sorted(new - V170_NEW_IDS)}")
    fields = fields + ["v170_note"]
    blank = {k: "-" for k in fields}
    routes = _trace_routes()

    def row(**kw) -> dict:
        d = dict(blank)
        d.update(v160_kind="NEW_V170", **kw)
        rr = routes.get(d["id"], [])
        d["roster_disposition"] = "v1.7.0 trace: " + "; ".join(rr) if rr else "v1.7.0 trace: none"
        return d

    names = _sem_modules()
    from statexplore.analysis.sem import refusals
    from statexplore.analysis.sem.estimators import ESTIMATORS
    from statexplore.extensions import ws_sem_res

    extra = []
    for rid, d in sorted(refusals.definitions().items()):
        extra.append(row(id=rid, family="V170_SEM_REFUSAL", capability=d.reason, live_status="REFUSE_WITH_REASON",
                         implementation=f"{_declaring_module(rid, names)} (alternative: {d.alternative})",
                         v170_note="NEW in v1.7.0 (SEM refusal registry, outside the v1.6.0 hooks)"))
    for name, e in sorted(ESTIMATORS.items()):
        ind = ", ".join(k for k, v in (("continuous", e.continuous), ("ordered", e.ordered)) if v)
        extra.append(row(id=f"sem.estimator:{name}", family="V170_SEM_ESTIMATOR", capability=f"{e.title} ({ind}; "
                         f"missing: {', '.join(sorted(e.missing))})", live_status="AVAILABLE",
                         implementation="analysis/sem/estimators.py", v170_note="NEW in v1.7.0"))
    for t in ws_sem_res.TEACHING_ROUTES:
        extra.append(row(id=f"teach:{t}", family="V170_SEM_TEACHING", capability=f"SEM teaching route {t}",
                         live_status="AVAILABLE", implementation="extensions/ws_sem_res.py TEACHING_ROUTES; "
                         "analysis/sem/report.py", v170_note="NEW in v1.7.0"))
    if "edu.sem" not in {r["id"] for r in rows}:
        extra.append(row(id="edu.sem", family="V170_EDU_CODE", capability="educational R code of a SEM result",
                         live_status="AVAILABLE", implementation="export/sem_edu.py", v170_note="NEW in v1.7.0"))
    have = {r["id"] for r in rows}
    clash = sorted(have & {r["id"] for r in extra})
    if clash:
        raise SystemExit(f"v1.7.0 ids clash with inherited ids: {clash}")
    return fields, rows + extra


def render(fields: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = render(*build())
    if a.check:
        same = OUT.is_file() and OUT.read_bytes() == text.encode("utf-8")
        print("capability register up to date" if same else "capability register DIFFERS from the live code")
        return 0 if same else 1
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.name}: {text.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
