"""PF130 binder: copy the v1.6.1 candidate's gate evidence into this campaign folder (append-only).

Run by the integrator at freeze, after the gates were run on the FROZEN candidate. It never runs a gate, never edits a
gate result and never writes a verdict that is not in an evidence file: per gate it records EVIDENCE_PRESENT (files
copied byte for byte, SHA-256 listed) or ABSENT. The portable ZIP's SHA-256 must equal --expect-portable-sha256 (the
integrator's pinned value), else REFUSED. Text evidence containing a user-profile path is REFUSED (sanitize first).

Writes ONLY a new folder `bound_<label>/` next to this script (refuses if it exists): BINDING.json (label, UTC time,
portable hash, per gate: status + files with SHA-256 + the integrator's note), the copied files under
`bound_<label>/<gate>/`, and SHA256SUMS.txt of the new folder. Existing members (README, STATUS.json, ...) are never
modified; a later PF version appends the bound folder.

Usage:
  python -I bind_pf130.py --label v1.6.1-rc1 --portable <zip> --expect-portable-sha256 <hex>
         [--gate ata=<file or dir>] [--gate timing=<...>] [--gate offline=<...>] [--gate <name>=<...> ...]
         [--note "<text>"] [--dest <folder; default: this folder>]
Gates named in GATES and not given are recorded ABSENT.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATES = ("ata", "timing", "offline")
USER_RX = re.compile(rb"[A-Za-z]:[\\/]+Users[\\/]+(?!<user>)[^\\/\s\"'<>]+", re.I)
LABEL_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class Refused(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def files_of(p: Path) -> list[tuple[Path, str]]:
    if p.is_file():
        return [(p, p.name)]
    if p.is_dir():
        return [(f, f.relative_to(p).as_posix()) for f in sorted(p.rglob("*")) if f.is_file()]
    raise Refused(f"evidence path does not exist: {p}")


def bind(label: str, portable: Path, expect: str, gates: dict[str, Path], note: str, dest: Path) -> dict:
    if not LABEL_RX.match(label):
        raise Refused("label: letters, digits, '.', '_' or '-' only")
    out = dest / f"bound_{label}"
    if out.exists():
        raise Refused(f"{out.name} exists (append-only: choose a new label)")
    h = sha(portable.read_bytes())
    if h != expect.lower():
        raise Refused(f"portable SHA-256 {h} != pinned {expect}")
    plan = {}
    for g, p in gates.items():
        fl = files_of(p)
        for f, rel in fl:
            if USER_RX.search(f.read_bytes()):
                raise Refused(f"gate {g}: {rel} contains a user-profile path (sanitize first)")
        plan[g] = fl
    out.mkdir(parents=True)
    rec = {"campaign": "PF130", "label": label,
           "bound_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "portable": {"name": portable.name, "sha256": h, "pinned": expect.lower()},
           "gates": {}, "note": note,
           "status": "BOUND (evidence files present; gate verdicts are those recorded in the files)"}
    for g in sorted(set(GATES) | set(plan)):
        if g not in plan:
            rec["gates"][g] = {"status": "ABSENT", "files": []}
            continue
        lst = []
        for f, rel in plan[g]:
            t = out / g / rel
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, t)
            lst.append({"file": f"{g}/{rel}", "sha256": sha(t.read_bytes())})
        rec["gates"][g] = {"status": "EVIDENCE_PRESENT", "files": lst}
    (out / "BINDING.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    fl = sorted(p for p in out.rglob("*") if p.is_file())
    (out / "SHA256SUMS.txt").write_text("".join(f"{sha(p.read_bytes())}  {p.relative_to(out).as_posix()}\n" for p in fl),
                                        encoding="utf-8", newline="\n")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--label", required=True)
    ap.add_argument("--portable", required=True, type=Path)
    ap.add_argument("--expect-portable-sha256", required=True)
    ap.add_argument("--gate", action="append", default=[])
    ap.add_argument("--note", default="")
    ap.add_argument("--dest", type=Path, default=HERE)
    a = ap.parse_args(argv)
    try:
        gates = {}
        for g in a.gate:
            k, _, v = g.partition("=")
            if not k or not v or k in gates:
                raise Refused(f"--gate {g!r}: use name=path, each name once")
            gates[k] = Path(v)
        rec = bind(a.label, a.portable, a.expect_portable_sha256, gates, a.note, a.dest)
    except (Refused, OSError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    print(json.dumps({k: v["status"] for k, v in rec["gates"].items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
