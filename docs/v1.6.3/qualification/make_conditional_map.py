"""Route-level map of the conditional routes (v1.6.3, owner decision 9.3 = OWN-163-09.3). Standard library only:

    python docs/v1.6.3/qualification/make_conditional_map.py [--check]

Inputs (read-only): the suite-of-record trace `docs/v1.6.3/qualification/trace_v163/routes.csv` (v1.6.3 freeze; every
IMPLEMENTED_CONDITIONAL* row with its mapped nodes and their outcomes on the v1.6.3 suite of record; the pre-freeze map
was built from the v1.6.2 trace `docs/v1.6.2/qualification/trace_v162/routes.csv`), the route roster
`docs/v1.6.0/binding/ROUTE_ROSTER.csv` (the configuration that states each route's condition) and the test sources under
`tests/` (pytest node ids resolved to their function source with `ast`; fnmatch patterns expanded).

Per route (`CONDITIONAL_ROUTE_MAP_v1.6.3.csv`):
- route tokens = the shortest suffix of the route id segments that no other route of the family shares;
- `ROUTE_NAMED_NODE`: at least one mapped node that PASSED on the suite of record carries every route token in its test
  NAME; the exact node ids are listed;
- `SHARED_INVARIANT_WITH_ROUTE_CONDITION`: no such name, but at least one passing mapped node carries every route token
  in its source (body / parametrization: the route-specific condition inside a shared test), AND refusal coverage
  exists (a typed refusal id of the family asserted in a mapped node, or a refusal route of the family that the trace
  verified);
- `OPEN`: anything else, with the reason. Nothing is inferred beyond this search: the assertion content of a listed
  node is located by name / source search and is for the reviewer to confirm; OPEN rows stay open (no assertion is
  invented), and mapping is not acceptance.
`--check` exits 1 when the written file differs from what the inputs give now.
"""
from __future__ import annotations

import ast
import csv
import fnmatch
import io
import pathlib
import re
import sys
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TRACE = ROOT / "docs" / "v1.6.3" / "qualification" / "trace_v163" / "routes.csv"   # the v1.6.3 suite of record (freeze)
ROSTER = ROOT / "docs" / "v1.6.0" / "binding" / "ROUTE_ROSTER.csv"
OUT = HERE / "CONDITIONAL_ROUTE_MAP_v1.6.3.csv"
TYPED_ID = re.compile(r"\b([a-z]\d\d\.[a-z0-9_]+(?:\.[a-z0-9_]+)+)\b")
FIELDS = ["route_id", "family_id", "configuration", "route_tokens", "mapping_class", "exact_node_ids",
          "condition_node_ids", "refusal_coverage", "nodes_mapped", "nodes_pass_sor", "reason"]


def _csv(p: pathlib.Path) -> list[dict]:
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Sources:
    """pytest node id -> (function name, function source incl. decorators, module constants) from tests/*.py."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[dict, dict]] = {}

    def _load(self, rel: str) -> tuple[dict, dict]:
        if rel not in self.files:
            p = ROOT / rel
            funcs, consts = {}, {}
            if p.is_file():
                text = p.read_text(encoding="utf-8")
                lines = text.splitlines()
                for n in ast.parse(text).body:
                    if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                        for t in n.targets:
                            if isinstance(t, ast.Name):
                                consts[t.id] = n.value.value
                    nodes = [n] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) else (
                        [(n.name, m) for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
                        if isinstance(n, ast.ClassDef) else [])
                    for item in nodes:
                        cls, fn = item if isinstance(item, tuple) else (None, item)
                        first = min([d.lineno for d in fn.decorator_list] + [fn.lineno])
                        key = f"{cls}::{fn.name}" if cls else fn.name
                        funcs[key] = "\n".join(lines[first - 1:fn.end_lineno])
            self.files[rel] = (funcs, consts)
        return self.files[rel]

    def expand(self, node: str) -> list[tuple[str, str, str]]:
        """[(node id, function name, source)] for an exact node id, a parametrized id or an fnmatch pattern."""
        rel, _, name = node.partition("::")
        funcs, consts = self._load(rel)
        name = re.sub(r"\[.*\]$", "", name)
        keys = [k for k in funcs if fnmatch.fnmatchcase(k, name)] if any(c in name for c in "*?") else (
            [name] if name in funcs else [])
        out = []
        for k in keys:
            src = funcs[k]
            for c, v in consts.items():               # a module constant holding a typed id counts as that id
                if re.search(r"\b" + re.escape(c) + r"\b", src):
                    src += f"\n# {c} = {v!r}"
            out.append((f"{rel}::{k}", k.split("::")[-1], src))
        return out


def _has(tok: str, text: str) -> bool:
    t = text.lower()
    if len(tok) >= 4:
        return tok in t
    return re.search(r"(?<![a-z0-9])" + re.escape(tok) + r"(?![a-z0-9])", t) is not None


def route_tokens(rid: str, family: list[str]) -> list[str]:
    segs = rid.split(".")[1:]
    others = [r.split(".")[1:] for r in family if r != rid]
    for k in range(1, len(segs) + 1):
        suf = segs[-k:]
        if not any(o[-k:] == suf for o in others):
            return [s.lower() for s in suf]
    return [s.lower() for s in segs]


def outcomes(row: dict) -> dict[str, str]:
    out = {}
    for part in (row["node_outcomes"] or "").split(" | "):
        if " => " in part:
            n, _, rest = part.partition(" => ")
            out[n.strip()] = rest.split(" ")[0]
    return out


def build() -> list[dict]:
    trace = _csv(TRACE)
    roster = {r["route_id"]: r for r in _csv(ROSTER)}
    by_fam: dict[str, list[dict]] = {}
    for r in trace:
        by_fam.setdefault(r["family_id"], []).append(r)
    src = Sources()
    rows = []
    for r in trace:
        if not r["final_disposition"].startswith("IMPLEMENTED_CONDITIONAL"):
            continue
        fam = by_fam[r["family_id"]]
        toks = route_tokens(r["route_id"], [x["route_id"] for x in fam])
        outc = outcomes(r)
        named, cond, ids_asserted, missing = [], [], set(), []
        passing = 0
        for decl, status in outc.items():
            members = src.expand(decl)
            if not members:
                missing.append(decl)
                continue
            if status not in ("PASS", "PASS_WITH_DECLARED_SKIPS"):
                continue
            for nid, name, text in members:
                passing += 1
                if all(_has(t, name) for t in toks):
                    named.append(nid)
                elif all(_has(t, text) for t in toks):
                    cond.append(nid)
                ids_asserted |= {i for i in TYPED_ID.findall(text) if i.startswith(r["family_id"].lower() + ".")}
        ref_routes = [x for x in fam if x["final_disposition"].startswith("REFUSED")]
        verified = [x["route_id"] for x in ref_routes if x["evidence_status"] == "REFUSAL_VERIFIED"]
        cov = []
        if ids_asserted:
            cov.append("typed ids asserted in mapped nodes: " + ", ".join(sorted(ids_asserted)))
        if verified:
            cov.append("family refusal routes REFUSAL_VERIFIED: " + ", ".join(verified))
        elif ref_routes:
            cov.append(f"family refusal routes not route-verified: {len(ref_routes)}")
        coverage = "; ".join(cov) if cov else "NONE (no typed refusal id asserted; no refusal route in the family)"
        has_cov = bool(ids_asserted or verified)
        if missing:
            cls, why = "OPEN", "mapped node(s) not found in tests/: " + ", ".join(missing)
        elif named:
            cls, why = "ROUTE_NAMED_NODE", "test name carries the route token(s); assertion content to be confirmed by the reviewer"
        elif cond and has_cov:
            cls, why = ("SHARED_INVARIANT_WITH_ROUTE_CONDITION", "route token(s) in the source of shared passing node(s) "
                        "(route-specific condition) + refusal coverage; assertion content to be confirmed by the reviewer")
        elif cond:
            cls, why = "OPEN", "route condition found in shared node(s) but no refusal coverage for the family"
        else:
            cls, why = "OPEN", (f"family-level mapping only: no passing mapped node carries the route token(s) "
                                f"{'/'.join(toks)} in its name or source")
        rows.append({"route_id": r["route_id"], "family_id": r["family_id"],
                     "configuration": roster.get(r["route_id"], {}).get("configuration", "NOT_IN_ROSTER"),
                     "route_tokens": "; ".join(toks), "mapping_class": cls, "exact_node_ids": "; ".join(sorted(named)),
                     "condition_node_ids": "; ".join(sorted(cond)) if not named else "",
                     "refusal_coverage": coverage, "nodes_mapped": len(outc), "nodes_pass_sor": passing, "reason": why})
    return rows


def render(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, FIELDS, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main(argv: list[str]) -> int:
    rows = build()
    text = render(rows)
    if "--check" in argv:
        same = OUT.is_file() and OUT.read_text(encoding="utf-8") == text
        print("conditional map up to date" if same else "conditional map DIFFERS")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.name}: {len(rows)} rows", dict(Counter(r["mapping_class"] for r in rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
