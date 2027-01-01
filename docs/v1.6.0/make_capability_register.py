"""Builds docs/v1.6.0/capability_register_v1.6.0.csv from the LIVE code and the binding route roster (never hand-edited).
Run from the repository root with the application's Python:

    python docs/v1.6.0/make_capability_register.py [--check]

(--check: compare with the committed file and exit 1 on any difference; tests/test_v160_ifix_round3.py does the same.)

Rows (one per id; sorted v1.5.1 order first, then the new ids by family and id):
- every row of the published docs/v1.5.1/capability_register_v1.5.1.csv, carried (id, capability, status,
  implementation, v1.5.1 kind / status as history); `v160_note` states when the live code changed the id's text or
  status (e.g. an education-code route that was NOT_AVAILABLE in v1.5.1 and is available now) or no longer has it;
- every live id of the v1.5.1 families (UI refusals, MI capabilities / routes / route refusals / metric refusals,
  mi_pool:<analysis> for every registry analysis, education-code routes that are NOT_AVAILABLE) added since v1.5.1;
- the v1.6.0 families: `V160_CAPABILITY` (every extension capability: Analysis Builder analyses of the new workspaces
  and the workspace typed kinds, id `cap:<production key>`), `V160_REFUSAL` (every refusal / flag id declared by an
  extensions/ws_*.py REFUSALS hook), `V160_EDU_CODE` (every education-code route registered by an extension).

Status columns: `live_status` is what the code says now (refusal / flag / feature status / route status);
`roster_disposition` is the planned disposition of the binding route roster (docs/v1.6.0/binding/ROUTE_ROSTER.csv) for
the id (refusal / flag ids: the rows whose refusal_or_flag_id is the id; capabilities: the rows of the capability's
family, counted per disposition). Qualification status is NOT claimed here (G0-G6 belong to the final record).
"""
from __future__ import annotations

import argparse
import csv
import json
import io
import pathlib
import sys
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "capability_register_v1.6.0.csv"
V151 = ROOT / "docs" / "v1.5.1" / "capability_register_v1.5.1.csv"
ROSTER = HERE / "binding" / "ROUTE_ROSTER.csv"
FIELDS = ["id", "family", "capability", "live_status", "roster_disposition", "roster_routes", "implementation",
          "v160_kind", "v151_status", "v151_capability", "v151_status_text", "v160_note"]


def _app():
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)


def _roster() -> list[dict]:
    with ROSTER.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def v151_family_ids() -> list[tuple[str, str, str, str, str]]:
    """(id, family, text, status, implementation) of the live ids of the v1.5.1 families (same rules as
    docs/v1.5.1/make_registers.live_capabilities)."""
    _app()
    from statexplore.core import registry as R
    from statexplore.export import edu_code_routes as E
    from statexplore.mi import routes as MR
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    out = []
    for i, txt in R.UI_REFUSALS.items():
        out.append((i, "UI_REFUSAL_MI" if i.startswith("UI-MI-") else "UI_REFUSAL", txt, "REFUSAL_ID",
                    "core/registry.py UI_REFUSALS"))
    for i, c in MI_CAPABILITIES.items():
        out.append((i, "MI_CAPABILITY", c.reason, c.kind.upper(), "mi/capabilities.py (registry.mi_capability)"))
    status = {r.route_id: r.status for r in MR.ROUTES.values()}
    for rid, i in ROUTE_IDS.items():
        out.append((i, "MI_ROUTE", f"MI route {rid} (handoff matrix 08)", status.get(rid, "unknown").upper(),
                    "mi/route_capabilities.py ROUTE_IDS; mi/routes.py"))
    for rid, i in ROUTE_REFUSAL_IDS.items():
        out.append((i, "MI_ROUTE_REFUSAL", f"MI route {rid} refused", "REFUSAL", "mi/route_capabilities.py ROUTE_REFUSAL_IDS"))
    for i, txt in METRIC_REFUSALS.items():
        out.append((i, "MI_METRIC_REFUSAL", txt, "REFUSAL", "mi/route_capabilities.py METRIC_REFUSALS"))
    for key in sorted(R.registry()):
        cid, why = R.mi_pool_refusal(key)
        out.append((f"mi_pool:{key}", "MI_POOL", why or f"pooled multiple-imputation analysis of {key} is available",
                    f"REFUSAL ({cid})" if cid else "AVAILABLE", "core/registry.py operation mi_pool (mi/routes.py)"))
    for r in sorted(E.routes().values(), key=lambda r: r.route_id):
        if r.status == "NOT_AVAILABLE":
            out.append((r.route_id, "EDU_CODE_NOT_AVAILABLE", f"{', '.join(r.method_ids)}: {r.reason}", "NOT_AVAILABLE",
                        "export/edu_code_routes (decision INT-150-11)"))
    return out


def v160_family_ids() -> list[tuple[str, str, str, str, str]]:
    """(id, family, text, status, implementation) of the v1.6.0 families (extension hooks)."""
    _app()
    from statexplore import extensions as ext
    from statexplore.core import typed_result as TR
    from statexplore.core.refusals import definitions
    from statexplore.export import edu_code_routes as E

    out = []
    caps = {}
    for mod, d in ext._values("CAPABILITIES"):
        for k, c in d.items():
            caps[k] = (c, f"extensions/{mod}.py CAPABILITIES")
    for k, tk in TR.ext_kinds().items():
        if tk.capability is not None:
            caps[k] = (tk.capability, "core/typed_result.py TypedKind(capability=...) (workspace kind)")
    for k in sorted(caps):
        c, impl = caps[k]
        out.append((f"cap:{k}", "V160_CAPABILITY", f"{c.capability_id} {c.family}: {c.estimand}",
                    c.feature_status.value.upper(), impl))
    owner = {rid: mod for mod, d in ext._values("REFUSALS") for rid in d}
    for rid, d in sorted(definitions().items()):
        out.append((rid, "V160_REFUSAL", f"{d.reason} | alternative: {d.alternative}", "REFUSAL_OR_FLAG_ID",
                    f"extensions/{owner.get(rid, '?')}.py REFUSALS"))
    ext_keys = {r.key for r in ext.extension_routes(E.Route)}
    for r in sorted(E.routes().values(), key=lambda r: r.route_id):
        if r.key in ext_keys and r.status != "NOT_AVAILABLE":
            out.append((r.route_id, "V160_EDU_CODE", f"{', '.join(r.method_ids)}: {r.configurations or r.reason}",
                        r.status, "export/edu_code_routes (extension route)"))
    return out


def _roster_status(i: str, fam: str, roster: list[dict]) -> tuple[str, str]:
    if fam == "V160_CAPABILITY":
        return "", ""
    rows = [r for r in roster if i in r["refusal_or_flag_id"].replace(";", " ").split()]
    disp = sorted({r["planned_disposition"].split(" ")[0] for r in rows})
    return "; ".join(disp), "; ".join(r["route_id"] for r in rows)


def _family_status(capability_id: str, roster: list[dict]) -> tuple[str, str]:
    """Roster rows of the capability's matrix family (a sub-capability such as A09S counts under its family A09)."""
    fam = capability_id if any(r["family_id"] == capability_id for r in roster) else capability_id[:3]
    rows = [r for r in roster if r["family_id"] == fam]
    c = Counter(r["planned_disposition"].split(" ")[0] for r in rows)
    return "; ".join(f"{k} {c[k]}" for k in sorted(c)), f"{fam}.* ({len(rows)} routes)"


def later_ids() -> set:
    """Reviewed ids that v1.9.0 added through the v1.6.0 hooks: listed in docs/v1.9.0/capability_register_v1.9.0.csv, not in this historical one."""
    p = ROOT / "docs" / "v1.9.0" / "outcomes_v190.json"
    return set(json.loads(p.read_text(encoding="utf-8"))["new_ids"]) if p.is_file() else set()


def build() -> list[dict]:
    roster, later = _roster(), later_ids()
    with V151.open(encoding="utf-8", newline="") as f:
        old = list(csv.DictReader(f))
    live, also = {}, {}
    for i, fam, txt, st, impl in v151_family_ids() + v160_family_ids():
        if i in later:
            continue
        if i in live:       # an inherited id that a v1.6.0 module also declares (to raise it as a typed refusal)
            if live[i][0] == fam:
                raise SystemExit(f"id {i} listed twice in family {fam}")
            also.setdefault(i, []).append(f"also declared by {impl} ({fam})")
            continue
        live[i] = (fam, txt, st, impl)
    rows = []
    blank = {k: "" for k in FIELDS}
    for r in old:
        row = {**blank, "id": r["id"], "family": "", "capability": r["capability"], "implementation": r["implementation"],
               "v160_kind": "CARRIED_V151", "v151_status": r["v151_status"], "v151_capability": r["capability"],
               "v151_status_text": r["status"]}
        if r["id"] in live:
            fam, txt, st, impl = live[r["id"]]
            row.update(family=fam, capability=txt, live_status=st, implementation=impl)
            row["roster_disposition"], row["roster_routes"] = _roster_status(r["id"], fam, roster)
            if (txt, st) != (r["capability"], r["status"]):
                row["v160_note"] = "live text / status changed since v1.5.1"
            if r["id"] in also:
                row["v160_note"] = "; ".join([x for x in (row["v160_note"],) if x] + also[r["id"]])
                row["roster_disposition"], row["roster_routes"] = _roster_status(r["id"], "V160_REFUSAL", roster)
        elif r["id"].startswith("edu."):
            from statexplore.export import edu_code_routes as E

            now = {x.route_id: x for x in E.routes().values()}.get(r["id"])
            row.update(family="EDU_CODE", live_status=now.status if now else "NOT_IN_LIVE_CODE")
            row["v160_note"] = (f"v1.5.1 NOT_AVAILABLE; v1.6.0 {now.status} (OWN-160-10)" if now
                                else "not in the live code any more")
        else:
            row.update(live_status=r["status"],
                       v160_note="carried capability row of v1.5.1 (not a live registry id; unchanged)")
        rows.append(row)
    have = {r["id"] for r in old}
    order = {"V160_CAPABILITY": 0, "V160_REFUSAL": 1, "V160_EDU_CODE": 2}
    for i in sorted(set(live) - have, key=lambda i: (order.get(live[i][0], -1), live[i][0], i)):
        fam, txt, st, impl = live[i]
        row = {**blank, "id": i, "family": fam, "capability": txt, "live_status": st, "implementation": impl,
               "v160_kind": f"NEW_V160 ({fam})", "v160_note": "; ".join(also.get(i, []))}
        if fam == "V160_CAPABILITY":
            cid = txt.split(" ", 1)[0]
            row["roster_disposition"], row["roster_routes"] = _family_status(cid, roster)
        else:
            row["roster_disposition"], row["roster_routes"] = _roster_status(i, fam, roster)
        rows.append(row)
    return rows


def render(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, FIELDS, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = render(build())
    if a.check:
        same = OUT.is_file() and OUT.read_bytes() == text.encode("utf-8")
        print("capability register up to date" if same else "capability register DIFFERS from the live code")
        return 0 if same else 1
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.name}: {text.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
