"""Builds docs/v1.9.0/capability_register_v1.9.0.csv from the LIVE code (never hand-edited). Run with the application's Python from the
repository root:

    python docs/v1.9.0/make_code_registers.py [--check]

The published registers up to 1.8.1 stay as they are: the v1.6.0 generator at the start of the chain leaves out the ids of
outcomes_v190.json (`new_ids`, the reviewed list), and every older generator must still give its published file. This register lists exactly
those ids from the live code. An id that is new and not reviewed, or reviewed and absent, is an error. No qualification status is claimed.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "capability_register_v1.9.0.csv"
HEAD = ["id", "family", "capability", "live_status", "implementation", "v190_note"]


def reviewed() -> set:
    return set(json.loads((HERE / "outcomes_v190.json").read_text(encoding="utf-8"))["new_ids"])


def build() -> str:
    spec = importlib.util.spec_from_file_location("make_capability_register_v160", HERE.parent / "v1.6.0" / "make_capability_register.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    live = {r[0]: r for r in g.v151_family_ids() + g.v160_family_ids()}
    from statexplore.export import edu_code_routes as E

    for r in E.routes().values():
        if r.key.startswith(("surv_", "cnt_", "dx_")):
            live.setdefault(r.route_id, (r.route_id, "V190_EDU_CODE", f"{', '.join(r.method_ids)}: {r.configurations or r.reason}", r.status, "export/edu_code_routes"))
    with (HERE.parent / "v1.8.0" / "capability_register_v1.8.0.csv").open(encoding="utf-8", newline="") as f:
        old = {r["id"] for r in csv.DictReader(f)}
    new, want = set(live) - old, reviewed()
    if new != want:
        raise SystemExit(f"new and not reviewed {sorted(new - want)}; reviewed but absent {sorted(want - new)}")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_ALL)
    w.writerows([HEAD, *([*live[i], "NEW since v1.8.1"] for i in sorted(new))])
    return buf.getvalue()


def main(argv: list[str]) -> int:
    t = build().encode("utf-8")
    if "--check" not in argv:
        OUT.write_bytes(t)
        print(f"wrote {OUT.name}: {t.count(b'NEW since')} rows")
        return 0
    if not OUT.is_file() or OUT.read_bytes() != t:
        print(f"{OUT.name} differs from the live code")
        return 1
    return subprocess.run([sys.executable, str(HERE.parent / "v1.8.1" / "make_code_registers.py"), "--check"]).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
