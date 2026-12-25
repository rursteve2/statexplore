"""v1.7.0 qualification register + verification tracker: generator and validator.

register_v1.7.0.csv
  * the 36 inherited rows of the v1.6.3 register (history/register.csv of the owner handoff == docs/v1.6.3/qualification/
    Qualification_Register_v1.6.3.csv plus one stray trailing LF) are kept BYTE-IDENTICAL: each line is the original
    line followed by the nine new columns; the header keeps its BOM and its 16 columns in order;
  * new columns: Requirement, Test IDs, Exact inputs, Expected, Actual, Build, Evidence, Reviewer, Status;
  * inherited rows: Status INHERITED_HISTORICAL (a historical record, never a v1.7.0 runtime result); Actual, Build,
    Evidence, Reviewer and Expected/Exact inputs stay empty; only Requirement / Test IDs may later be mapped (";"-separated,
    no commas or quotes, so the original bytes stay recoverable);
  * fresh runs are APPENDED below (Origin "Fresh v1.7.0", Register row F001...), each on the exact new build with its own
    evidence; statuses PASS / FAIL / SKIP / PENDING / NOT_RUN / BLOCKED / OWNER_DEFERRED are kept distinct.
verification_tracker_v1.7.0.csv
  * the owner's 03_Verification_tracker.csv kept byte-identical line by line plus one column "Test ID mapping" (filled by
    later workstreams; ";"-separated, no commas or quotes).

  python docs/v1.7.0/make_register.py            # (re)write both files, keeping appended fresh rows / filled mappings
  python docs/v1.7.0/make_register.py --check    # validate only (exit 1 on any problem)
  python docs/v1.7.0/make_register.py --tracker-source PATH   # first build of the tracker from the owner handoff
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V163_REGISTER = ROOT / "docs" / "v1.6.3" / "qualification" / "Qualification_Register_v1.6.3.csv"
REGISTER = HERE / "register_v1.7.0.csv"
TRACKER = HERE / "verification_tracker_v1.7.0.csv"

# owner handoff in/history/register.csv (36 rows; ends CRLF + one extra LF) and the committed v1.6.3 file (no extra LF)
HANDOFF_REGISTER_SHA256 = "065815f6590ed449a58b786b1d2ba06022e128d96d2f115bb7187ff7d0f90d2d"
V163_REGISTER_SHA256 = "0f4a12e474e61644a60d6564822c7478ce5954b02f75f55869ec1172f7ab6282"
TRACKER_SHA256 = "ad719efdb7be85bdaf0b2536cddb5f5c20c88031b688b53db21e4083bb1a426f"   # in/03_Verification_tracker.csv
INHERITED_ROWS = 36
TRACKER_ROWS = 33

NEW_COLS = ["Requirement", "Test IDs", "Exact inputs", "Expected", "Actual", "Build", "Evidence", "Reviewer", "Status"]
INHERITED_STATUS = "INHERITED_HISTORICAL"
FRESH_STATUSES = {"PASS", "FAIL", "SKIP", "PENDING", "NOT_RUN", "BLOCKED", "OWNER_DEFERRED"}
FRESH_ORIGIN = "Fresh v1.7.0"
FROZEN = "3d2316f9"                              # build commit of the frozen v1.7.0 candidate (set by the freeze records commit)
V163_BUILDS = ("45b4b87",)                      # the published v1.6.3 build: never the build of a fresh row
MAP_FIELDS = ("Requirement", "Test IDs")        # the only new fields an inherited row may carry
TRACKER_COL = "Test ID mapping"
CRLF = "\r\n"
_SAFE = re.compile(r'^[^,"\r\n]*$')


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _lines(data: bytes) -> list[str]:
    text = data.decode("utf-8")
    assert text.endswith(CRLF)
    return text[: -len(CRLF)].split(CRLF)


def _csvline(fields) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="").writerow(fields)
    return buf.getvalue()


def _row(line: str) -> list[str]:
    return next(csv.reader([line.lstrip("﻿")]))


# ---------------------------------------------------------------- register
def inherited_lines() -> list[str]:
    data = V163_REGISTER.read_bytes()
    if sha(data) != V163_REGISTER_SHA256:
        raise SystemExit(f"{V163_REGISTER} changed (sha {sha(data)})")
    lines = _lines(data)
    assert len(lines) == 1 + INHERITED_ROWS
    return lines


def _strip(line: str, n: int) -> str:
    return line.rsplit(",", n)[0]


def build_register(existing: bytes | None) -> bytes:
    orig = inherited_lines()
    mapped: dict[int, list[str]] = {}
    fresh: list[str] = []
    if existing:
        cur = _lines(existing)
        for k in range(1, 1 + INHERITED_ROWS):
            mapped[k] = cur[k].rsplit(",", len(NEW_COLS))[1:]
        fresh = cur[1 + INHERITED_ROWS:]
    out = [orig[0] + "," + ",".join(NEW_COLS)]
    for k in range(1, 1 + INHERITED_ROWS):
        vals = dict.fromkeys(NEW_COLS, "")
        vals["Status"] = INHERITED_STATUS
        if k in mapped:
            for f in MAP_FIELDS:
                vals[f] = mapped[k][NEW_COLS.index(f)]
        out.append(orig[k] + "," + ",".join(vals[c] for c in NEW_COLS))
    out.extend(fresh)
    return (CRLF.join(out) + CRLF).encode("utf-8")


def check_register(data: bytes) -> list[str]:
    errs: list[str] = []
    orig = inherited_lines()
    lines = _lines(data)
    if not lines[0].startswith("﻿"):
        errs.append("header lost its BOM")
    if _strip(lines[0], len(NEW_COLS)) != orig[0] or _row(lines[0])[16:] != NEW_COLS:
        errs.append("header: inherited 16 columns or new columns changed")
    header = _row(lines[0])
    if len(lines) < 1 + INHERITED_ROWS:
        return errs + ["inherited rows missing"]
    rebuilt = [_strip(l, len(NEW_COLS)) for l in lines[: 1 + INHERITED_ROWS]]
    if sha((CRLF.join(rebuilt) + CRLF).encode("utf-8")) != V163_REGISTER_SHA256:
        errs.append("inherited bytes differ from the v1.6.3 register")
    if sha((CRLF.join(rebuilt) + CRLF + "\n").encode("utf-8")) != HANDOFF_REGISTER_SHA256:
        errs.append("inherited bytes differ from the owner handoff register")
    inherited_ev = set()
    ids = set()
    for k in range(1, 1 + INHERITED_ROWS):
        tail = lines[k].rsplit(",", len(NEW_COLS))[1:]
        r = dict(zip(header, _row(lines[k])))
        ids.add(r["Register row"])
        inherited_ev.update(re.findall(r"[0-9a-f]{64}", r["Evidence path and hash"]))
        v = dict(zip(NEW_COLS, tail))
        if v["Status"] != INHERITED_STATUS:
            errs.append(f"{r['Register row']}: inherited row status {v['Status']!r} (a pass cannot be transferred)")
        for c in NEW_COLS:
            if c not in MAP_FIELDS and c != "Status" and v[c]:
                errs.append(f"{r['Register row']}: inherited row carries {c}={v[c]!r}")
            if not _SAFE.match(v[c]):
                errs.append(f"{r['Register row']}: {c} has a comma/quote")
    for line in lines[1 + INHERITED_ROWS:]:
        f = _row(line)
        if len(f) != len(header):
            errs.append(f"fresh row has {len(f)} fields: {line[:60]!r}")
            continue
        r = dict(zip(header, f))
        rid, st = r["Register row"], r["Status"]
        if not re.fullmatch(r"F\d{3}", rid) or rid in ids:
            errs.append(f"fresh row id {rid!r} not F### or duplicated")
        ids.add(rid)
        if r["Origin"] != FRESH_ORIGIN:
            errs.append(f"{rid}: Origin must be {FRESH_ORIGIN!r}")
        if st not in FRESH_STATUSES:
            errs.append(f"{rid}: status {st!r} not in {sorted(FRESH_STATUSES)}")
        if not r["Requirement"] or not r["Build"]:
            errs.append(f"{rid}: Requirement and Build are required")
        if any(r["Build"].startswith(b) for b in V163_BUILDS):
            errs.append(f"{rid}: build {r['Build']!r} is the v1.6.3 build (no transferred pass)")
        if inherited_ev & set(re.findall(r"[0-9a-f]{64}", r["Evidence"])):
            errs.append(f"{rid}: evidence reuses an inherited v1.6.3 archive")
        if st in {"PASS", "FAIL"}:
            for c in ("Test IDs", "Exact inputs", "Expected", "Actual", "Evidence"):
                if not r[c]:
                    errs.append(f"{rid}: {st} needs {c}")
        if st in {"PENDING", "NOT_RUN"} and r["Actual"]:
            errs.append(f"{rid}: {st} row must not carry an Actual value")
        if st == "OWNER_DEFERRED" and not re.search(r"OWN-\d{3}-\d+", r["Evidence"] + " " + r["Actual"]):
            errs.append(f"{rid}: OWNER_DEFERRED needs the owner decision id (OWN-...)")
        if st == "SKIP" and not r["Actual"]:
            errs.append(f"{rid}: SKIP needs its reason in Actual")
    return errs


# ---------------------------------------------------------------- tracker
def build_tracker(source: bytes | None, existing: bytes | None) -> bytes:
    if existing:
        cur = _lines(existing)
        base = [_strip(l, 1) for l in cur]
        maps = [l.rsplit(",", 1)[1] for l in cur]
    else:
        if source is None:
            raise SystemExit("first tracker build needs --tracker-source (owner 03_Verification_tracker.csv)")
        base = _lines(source)
        maps = [TRACKER_COL] + [""] * (len(base) - 1)
    if sha((CRLF.join(base) + CRLF).encode("utf-8")) != TRACKER_SHA256:
        raise SystemExit("tracker base bytes differ from the owner tracker")
    maps[0] = TRACKER_COL
    return (CRLF.join(b + "," + m for b, m in zip(base, maps)) + CRLF).encode("utf-8")


def check_tracker(data: bytes) -> list[str]:
    errs = []
    lines = _lines(data)
    base = [_strip(l, 1) for l in lines]
    if sha((CRLF.join(base) + CRLF).encode("utf-8")) != TRACKER_SHA256:
        errs.append("tracker: owner rows not byte-identical")
    if len(lines) != 1 + TRACKER_ROWS or _row(lines[0])[-1] != TRACKER_COL:
        errs.append("tracker: row count or mapping column wrong")
    for l in lines[1:]:
        m = l.rsplit(",", 1)[1]
        if not _SAFE.match(m):
            errs.append(f"tracker: mapping {m!r} has a comma/quote")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--tracker-source")
    a = ap.parse_args(argv)
    if not a.check:
        REGISTER.write_bytes(build_register(REGISTER.read_bytes() if REGISTER.exists() else None))
        src = Path(a.tracker_source).read_bytes() if a.tracker_source else None
        TRACKER.write_bytes(build_tracker(src, TRACKER.read_bytes() if TRACKER.exists() else None))
    errs = check_register(REGISTER.read_bytes()) + check_tracker(TRACKER.read_bytes())
    for e in errs:
        print("ERROR", e)
    print("register", REGISTER.name, "tracker", TRACKER.name, "errors", len(errs))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
