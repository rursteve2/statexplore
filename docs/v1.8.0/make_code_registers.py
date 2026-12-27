"""Builds docs/v1.8.0/capability_register_v1.8.0.csv and ROUTES_v1.8.0.csv from the LIVE code (never hand-edited). Run with the
application's Python from the repository root:

    python docs/v1.8.0/make_code_registers.py [--check]

Both start from the v1.7.1 generators (unchanged): SEM ids that are new since v1.7.1 must be listed in outcomes_v180.json
`new_sem_refusal_ids`. Added here: one row per refusal id of the meta-analysis (analysis/meta/refusals.py) with its reason, the
way out and the v1.8.0 tests that name it. No qualification status is claimed.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V171 = HERE.parent / "v1.7.1"


def _v171(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_for_v180", V171 / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tests_naming(prefix: str) -> dict[str, set]:
    """refusal id -> v1.8.0 tests that name it (in the test, or in the parameters above it)"""
    out: dict[str, set] = {}
    for f in sorted((ROOT / "tests").glob("test_v180_*.py")):
        head, *blocks = re.split(r"(?m)^(?=@pytest\.mark\.parametrize|def test_)", f.read_text(encoding="utf-8"))
        carry = ""
        for b in blocks:
            m = re.match(r"def (test_\w+)", b)
            if not m:
                carry += b
                continue
            for rid in re.findall(rf"\b{prefix}\.[a-z_]+\.[a-z_0-9]+", carry + b):
                out.setdefault(rid, set()).add(f"{f.stem}::{m.group(1)}")
            carry = ""
    return out


def _csv(rows) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_ALL).writerows(rows)
    return buf.getvalue()


def capability() -> str:
    reviewed = json.loads((V171 / "outcomes_v171.json").read_text(encoding="utf-8"))["new_refusal_ids"] + \
        json.loads((HERE / "outcomes_v180.json").read_text(encoding="utf-8"))["new_sem_refusal_ids"]
    rows = list(csv.reader(io.StringIO(_v171("make_capability_register").build(reviewed))))
    with (V171 / "capability_register_v1.7.1.csv").open(encoding="utf-8", newline="") as f:
        old = {tuple(r) for r in csv.reader(f)}
    ids = {r[0] for r in old}
    return _csv([rows[0] + ["v180_note"], *(r + ["unchanged since v1.7.1" if tuple(r) in old else "changed since v1.7.1" if r[0] in ids else "NEW since v1.7.1"] for r in rows[1:])])


def routes() -> str:
    from statexplore.analysis.meta.refusals import definitions

    rows = list(csv.reader(io.StringIO(_v171("make_routes").render())))
    with (V171 / "ROUTES_v1.7.1.csv").open(encoding="utf-8", newline="") as f:
        old = {r[0] for r in csv.reader(f)}
    sem, meta, head = tests_naming("sem"), tests_naming("meta"), rows[0]
    i, t = head.index("refusal_id"), head.index("test_ids")
    out = [head + ["v180_note"]]
    for r in rows[1:]:
        r[t] = "; ".join(x for x in (r[t], *sorted(sem.get(r[i], ()))) if x)
        out.append(r + ["carried from v1.7.1" if r[0] in old else "NEW_V180"])
    for rid, d in sorted(definitions().items()):
        row = dict.fromkeys(head, "-") | {head[0]: "META." + rid, head[1]: "meta-analysis", head[2]: d.reason, head[3]: d.alternative,
                                         head[4]: "analysis/meta/refusals.py", "disposition": "REFUSE_WITH_REASON", "refusal_id": rid, "test_ids": "; ".join(sorted(meta.get(rid, ())))}
        out.append([row[c] for c in head] + ["NEW_V180"])
    return _csv(out)


FILES = {"capability_register_v1.8.0.csv": capability, "ROUTES_v1.8.0.csv": routes}


def main(argv: list[str]) -> int:
    built = {k: fn() for k, fn in FILES.items()}
    if "--check" in argv:
        bad = [k for k, t in built.items() if not (HERE / k).is_file() or (HERE / k).read_bytes() != t.encode("utf-8")]
        print("code registers up to date" if not bad else "differ from the live code: " + ", ".join(bad))
        return 1 if bad else 0
    for k, t in built.items():
        (HERE / k).write_bytes(t.encode("utf-8"))
        print(f"wrote {k}: {t.count(chr(10)) - 1} rows")
    rows = list(csv.DictReader(io.StringIO(built["ROUTES_v1.8.0.csv"])))
    print("refusal ids without a test:", [r["refusal_id"] for r in rows if r["disposition"] == "REFUSE_WITH_REASON" and not r["test_ids"]])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
