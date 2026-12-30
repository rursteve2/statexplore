"""Builds docs/v1.8.1/ROUTES_v1.8.1.csv from the LIVE code and checks that the published capability register of 1.8.0 still describes it.

    python docs/v1.8.1/make_code_registers.py [--check]

The rows of the published ROUTES_v1.8.0.csv are carried unchanged; a refusal id that is gone or has another text is an error. Added: one row per
refusal id of the meta-analysis that is new in 1.8.1, with the tests that name it."""
from __future__ import annotations

import csv
import importlib.util
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, V180, OUT = HERE.parents[1], HERE.parent / "v1.8.0", HERE / "ROUTES_v1.8.1.csv"


def _v180():
    spec = importlib.util.spec_from_file_location("make_code_registers_v180", V180 / "make_code_registers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def routes(g) -> str:
    from statexplore.analysis.meta.refusals import definitions

    with (V180 / "ROUTES_v1.8.0.csv").open(encoding="utf-8", newline="") as f:
        head, *rows = csv.reader(f)
    i, live = head.index("refusal_id"), definitions()
    old = {r[i]: r for r in rows if r[i].startswith("meta.")}
    for rid, r in old.items():
        if rid not in live or (r[2], r[3]) != (live[rid].reason, live[rid].alternative):
            raise SystemExit(f"{rid}: gone or changed since 1.8.0")
    text = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests").glob("test_v181_*.py")))
    out = [head + ["v181_note"], *(r + ["carried from v1.8.0"] for r in rows)]
    for rid in sorted(set(live) - set(old)):
        d = live[rid]
        names = []
        for b in re.split(r"(?m)^(?=def test_|@pytest\.mark\.parametrize)", text):
            m = re.search(r"def (test_\w+)", b)
            if rid in b and m:
                names.append(m.group(1))
        row = dict.fromkeys(head, "-") | {head[0]: "META." + rid, head[1]: "meta-analysis", head[2]: d.reason, head[3]: d.alternative,
                                         head[4]: "analysis/meta/refusals.py", "disposition": "REFUSE_WITH_REASON", "refusal_id": rid, "test_ids": "; ".join(sorted(set(names)))}
        if not names:
            raise SystemExit(f"{rid}: no test names it")
        out.append([row[c] for c in head] + ["NEW_V181"])
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_ALL).writerows(out)
    return buf.getvalue()


def main(argv: list[str]) -> int:
    g = _v180()
    if g.capability().encode("utf-8") != (V180 / "capability_register_v1.8.0.csv").read_bytes():
        print("the published capability register of 1.8.0 does not describe the live code")
        return 1
    t = routes(g).encode("utf-8")
    if "--check" in argv:
        ok = OUT.is_file() and OUT.read_bytes() == t
        print("code registers up to date" if ok else "ROUTES_v1.8.1.csv differs from the live code")
        return 0 if ok else 1
    OUT.write_bytes(t)
    print("written", OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
