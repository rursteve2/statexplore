"""PF106 independent oracle (pure Python; never imports statexplore or pandas).

Contract pinned in WS_INFRA_NOTES.md (D03 / D04):
- long -> wide by declared person key `pid`, time key `visit` (ordered visit 1..5), value `y`: one row per person in
  order of first appearance; a cell is MISSING when the row exists with y empty, ABSENT when no row exists.
- inspector on long.csv: persons global (pid) vs local ids reused across sites; singletons; persons whose day gaps
  are not all equal; missing visits; structurally absent (person, visit) cells; duplicate cells in long_dups.csv.
- crossed.csv: connected components of the rater-target bipartite graph (union-find).
- centring of x by pid: person mean over the eligible rows with x present; within = x - mean; grand obs-weighted =
  mean over eligible rows with x present; person-weighted = mean of the person means; between = mean - grand.
  Values are defined on eligible rows only (else empty). Eligibility variants: all rows; visit <= 3.
"""
import csv
import json
import sys
from pathlib import Path


def _read(p):
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _mean(xs):
    s = 0.0
    for v in xs:
        s += v
    return s / len(xs)


def components(edges):
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b in edges:
        ra, rb = find(("r", a)), find(("t", b))
        if ra != rb:
            parent[ra] = rb
    groups = {}
    for node in list(parent):
        groups.setdefault(find(node), []).append(node)
    return sorted(len(g) for g in groups.values())


def main(base):
    base = Path(base)
    rows = _read(base / "long.csv")
    persons, by = [], {}
    for r in rows:
        if r["pid"] not in by:
            persons.append(r["pid"])
            by[r["pid"]] = []
        by[r["pid"]].append(r)
    visits = ["1", "2", "3", "4", "5"]
    wide = ["pid," + ",".join(f"y_{v}" for v in visits)]
    absent = []
    n_missing = 0
    for p in persons:
        cells = {r["visit"]: r["y"] for r in by[p]}
        wide.append(p + "," + ",".join(cells.get(v, "") for v in visits))
        absent += [[p, int(v)] for v in visits if v not in cells]
        n_missing += sum(1 for v in cells.values() if v == "")
    (base / "expected_wide.csv").write_bytes(("\n".join(wide) + "\n").encode("utf-8"))
    sites_of_local = {}
    for r in rows:
        sites_of_local.setdefault(r["local_id"], set()).add(r["site"])
    irregular = 0
    for p in persons:
        days = sorted(int(r["day"]) for r in by[p])
        gaps = [b - a for a, b in zip(days, days[1:])]
        if len(set(gaps)) > 1:
            irregular += 1
    dups = _read(base / "long_dups.csv")
    cnt = {}
    for r in dups:
        cnt[(r["pid"], r["visit"])] = cnt.get((r["pid"], r["visit"]), 0) + 1
    cross = _read(base / "crossed.csv")
    inspect = {
        "n_rows": len(rows), "n_persons_global": len(persons), "n_local_ids": len(sites_of_local),
        "local_ids_reused_across_sites": sum(1 for s in sites_of_local.values() if len(s) > 1),
        "singletons": [p for p in persons if len(by[p]) == 1], "persons_irregular_gaps": irregular,
        "missing_visits": n_missing, "absent_cells": len(absent),
        "duplicate_cells_long_dups": sorted([p, int(v), n] for (p, v), n in cnt.items() if n > 1),
        "crossed_component_sizes": components([(r["rater"], r["target"]) for r in cross]),
    }
    (base / "expected_inspect.json").write_bytes(json.dumps(inspect, indent=1, sort_keys=True).encode("utf-8") + b"\n")
    (base / "expected_absent.json").write_bytes(json.dumps(absent).encode("utf-8") + b"\n")
    out = ["row,elig,pm,within,grand_obs,grand_person,between_obs,between_person"]
    for label, elig in (("all", lambda r: True), ("visit_le_3", lambda r: int(r["visit"]) <= 3)):
        ok = [r for r in rows if elig(r) and r["x"] != ""]
        pm = {}
        for p in persons:
            xs = [float(r["x"]) for r in by[p] if elig(r) and r["x"] != ""]
            if xs:
                pm[p] = _mean(xs)
        g_obs = _mean([float(r["x"]) for r in ok])
        g_per = _mean([pm[p] for p in persons if p in pm])
        for i, r in enumerate(rows):
            if not elig(r) or r["pid"] not in pm:
                out.append(f"{i},{label},,,{g_obs!r},{g_per!r},,")
                continue
            m = pm[r["pid"]]
            w = "" if r["x"] == "" else repr(float(r["x"]) - m)
            out.append(f"{i},{label},{m!r},{w},{g_obs!r},{g_per!r},{m - g_obs!r},{m - g_per!r}")
    (base / "expected_center.csv").write_bytes(("\n".join(out) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
