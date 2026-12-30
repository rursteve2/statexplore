"""Derives the pins of v1.8.1 again after a merge, in one go (tools/fq180/rederive_v180.py with the files of v1.8.1; the v1.8.0 files stay as published).

    python tools/fq181/rederive_v181.py            dry run: does everything, lists what would change, puts every file back
    python tools/fq181/rederive_v181.py --write    the same, and keeps the changes (review the git diff, then commit)

Run it with the application's Python from the repository root. Steps: TEACHING_LIBRARY_MANIFEST of the acceptance contract; f181_rules.py (groups
whose tests are in the tree leave PENDING_WS181, digest of the ATA controller); runner port, offline contract, timing protocol. The registers
of docs/v1.8.1 have their own generators and are not part of this. A test file without a stage is a problem (exit code 1): add its group to WS181.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "fq180")]
sys.dont_write_bytecode = True
import rederive_v180 as V  # noqa: E402

V.RULES = "tools/fq181/f181_rules.py"
V.GENERATORS = [
    ("tools/fq181/port_f181.py", ["--write"], ["tools/fq181"]),
    ("tools/fq181/mk_offline_f181.py", [], ["tools/fq181/contracts/offline_f181.json"]),
    ("tools/fq181/mk_perf_protocol_f181.py", [], ["tools/perf_protocol_v181_rev1.json", "tools/perf_protocol_v181_rev1_opt_v163.json"]),
]


def runner_rules(problems: list[str]) -> None:
    import f181_rules as R

    stages = {t: R.suite_stage(t) for t in (f"tests/{p.name}" for p in (V.ROOT / "tests").glob("test_v181_*.py"))}
    problems += [f"{t}: no stage for this file name (f181_rules.WS181)" for t, s in stages.items() if s == "v181_other"]
    left = tuple(w for w in R.PENDING_WS181 if f"v181_{w}" not in stages.values())
    V._edit(V.RULES, r"^PENDING_WS181 = \(.*?\)", lambda _m: f"PENDING_WS181 = {left!r}")
    code = "import sys; sys.path.insert(0, sys.argv[1]); from controller import adapter as A; print(A.controller_digest())"
    r = subprocess.run([sys.executable, "-B", "-c", code, str(V.ROOT / "qa/ata_adapter")], capture_output=True, text=True, timeout=120)
    if r.returncode or not re.fullmatch(r"[0-9a-f]{64}", r.stdout.strip()):
        problems.append("ATA controller digest: " + r.stderr[-300:])
    else:
        V._edit(V.RULES, r"'controller_source_digest': '[0-9a-f]{64}'", lambda _m: f"'controller_source_digest': '{r.stdout.strip()}'")


V.runner_rules, V.refusal_ids, V.__doc__ = runner_rules, lambda: None, __doc__      # v1.8.1 has no new SEM refusal id

if __name__ == "__main__":
    sys.exit(V.main(sys.argv[1:]))
