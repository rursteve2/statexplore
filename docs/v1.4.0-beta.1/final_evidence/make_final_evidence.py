"""Beta.1 final evidence: publish the final-commit full-suite JUnit XML and derive the node, skip and warning tables.

Evidence only. Nothing here builds, changes or re-runs the product. Input is the raw output of the full-suite run on
the pinned build commit c311f9b5bd32128470344320356ce0e248466e3b (runner `junit/full2.bat`, eight groups, one pytest
process per group, raw folder `E:\\sx_pb_work\\logs`).

    python make_final_evidence.py <raw logs folder> <pinned c311f9b tree> [<kit results zip of the frozen build>]

Writes, next to this script:
  junit/full2_g<N>.xml / .txt, junit/full2.bat  published copies. The only change is the identity redaction below.
  JUNIT_MANIFEST.csv     per file: SHA-256 of the raw file and of the published copy, what was redacted, and the
                         semantic check (every element and attribute other than the redacted ones is identical).
  test_nodes_c311f9b.csv one row per executed node (group, file, node id, outcome, seconds, skip / failure message).
  collection_c311f9b.csv per test file of tests/ at c311f9b: its group and node counts by outcome.
  skips_c311f9b.csv      skips grouped by reason (file:line of the skip, count, node ids).
  warnings_c311f9b.csv   warnings grouped by category and source location (count, first node ids).
  kit_results_c311f9b.csv the 276 acceptance-kit checks of the frozen c311f9b portable (case, check id, check, kind,
                         tolerance, status, evidence) from the kit results ZIP already published in the beta.1 Evidence asset.

Redaction (owner privacy decision, 2026-12-02: redact going forward, no history rewrite): the JUnit `hostname`
attribute holds the build machine's computer name, replaced by `REDACTED-HOST`; the logs and runner hold the Windows
profile path `C:\\Users\\<name>`, replaced by `C:\\Users\\<user>` (inside XML: `C:\\Users\\user`). The script refuses to write a copy that still contains
the name, that is not valid XML, or whose parsed content differs anywhere except in the redacted attribute (AUD23-01:
an earlier text redaction broke 23 JUnit files).
"""
from __future__ import annotations

import csv
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "c311f9b5bd32128470344320356ce0e248466e3b"
GROUPS = range(1, 9)
HOST_RE = re.compile(r'hostname="([^"]*)"')
PROFILE_RE = re.compile(r"(?i)([A-Z]:\\Users\\)([^\\<>\"\s]+)")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


OWNER: list[str] = []      # the real profile name, read from the runner's interpreter path (never from test data)


def redact_text(t: str, ph: str = "<user>") -> tuple[str, set[str]]:
    """C:\\Users\\<owner> -> C:\\Users\\<ph> for the build machine's real profile name only. Synthetic names in test
    ids (e.g. the privacy probes' `Probeuser`) are data and stay unchanged. In XML the placeholder is `user`."""
    hit: set[str] = set()

    def sub(m: re.Match) -> str:
        if OWNER and m.group(2).lower() == OWNER[0].lower():
            hit.add(m.group(2))
            return m.group(1) + ph
        return m.group(0)
    return PROFILE_RE.sub(sub, t), hit


def canon(el: ET.Element, drop: set[str], f=lambda s: s) -> list:
    return [el.tag, sorted((k, f(v)) for k, v in el.attrib.items() if k not in drop), f((el.text or "").strip()),
            [canon(c, drop, f) for c in el], f((el.tail or "").strip())]


def publish(raw: Path, out: Path, secrets: set[str]) -> dict:
    b = raw.read_bytes()
    t = b.decode("utf-8")
    note = []
    if raw.suffix == ".xml":
        hosts = set(HOST_RE.findall(t))
        secrets |= {h for h in hosts if h and h != "REDACTED-HOST"}
        new = HOST_RE.sub('hostname="REDACTED-HOST"', t)
        new, names = redact_text(new, "user")
        secrets |= names
        a, z = ET.fromstring(b), ET.fromstring(new.encode("utf-8"))       # both must parse
        if canon(a, {"hostname"}, lambda s: redact_text(s, "user")[0]) != canon(z, {"hostname"}):
            raise SystemExit(f"{raw.name}: redaction changed content other than the hostname attribute / profile path")
        note.append(f"hostname attribute x{len(HOST_RE.findall(t))}")
        if names:
            note.append("profile path")
    else:
        new, names = redact_text(t)
        secrets |= names
        if names:
            note.append(f"profile path x{len(PROFILE_RE.findall(t))}")
    nb = new.encode("utf-8")
    low = nb.lower()
    for s in secrets:
        if s and s.lower().encode() in low:
            raise SystemExit(f"{raw.name}: identity still present after redaction")
    out.write_bytes(nb)
    return {"file": f"junit/{out.name}", "raw_sha256": sha(b), "published_sha256": sha(nb), "raw_bytes": len(b),
            "published_bytes": len(nb), "redacted": "; ".join(note) or "nothing",
            "semantic_check": "XML valid; identical except hostname and profile name" if raw.suffix == ".xml" else "text; only the redaction"}


def nodes(xml: Path, group: int) -> list[dict]:
    out = []
    for tc in ET.parse(xml).getroot().iter("testcase"):
        cls, name = tc.get("classname", ""), tc.get("name", "")
        parts = cls.split(".")
        # pytest junit classname: tests.<module> or tests.<module>.<Class>
        mod = parts[1] if len(parts) > 1 else parts[0]
        klass = "::".join(parts[2:])
        f = f"tests/{mod}.py"
        nid = f + "::" + (klass + "::" if klass else "") + name
        outcome, msg = "passed", ""
        for tag in ("failure", "error", "skipped"):
            e = tc.find(tag)
            if e is not None:
                outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                msg = e.get("message", "") or (e.text or "")[:300]
                break
        out.append({"group": group, "file": f, "node_id": nid, "outcome": outcome, "seconds": tc.get("time", ""),
                    "message": " ".join(msg.split())})
    return out


WARN_HEAD = re.compile(r"^(?P<loc>\S.*?):(?P<line>\d+): (?P<cat>\w+(?:Warning|Error)): (?P<msg>.*)$")


def warnings(txt: Path, group: int) -> list[dict]:
    lines = txt.read_text(encoding="utf-8").splitlines()
    try:
        i = next(k for k, l in enumerate(lines) if "warnings summary" in l)
    except StopIteration:
        return []
    out, pending = [], []
    for l in lines[i + 1:]:
        if l.startswith("-- Docs:") or l.startswith("====="):
            break
        s = l.strip()
        if not s:
            pending = [] if not out or out[-1].get("_closed") else pending
            continue
        if l.startswith("tests/") or l.startswith("tests\\"):
            pending.append(s)
            continue
        m = WARN_HEAD.match(s)
        if m and pending:
            loc, _ = redact_text(m.group("loc"))
            loc = re.sub(r"(?i)^E:\\sx_pb_full2\\", "", loc).replace("\\", "/")
            loc = re.sub(r"(?i)^C:/Users/<user>/Desktop/My stuff/statexplore/\.venv/Lib/site-packages/", "site-packages/", loc)
            out.append({"group": group, "category": m.group("cat"), "location": f"{loc}:{m.group('line')}",
                        "message": m.group("msg").strip(), "nodes": list(pending)})
            pending = []
    return out


def main(raw_dir: str, tree: str) -> None:
    raw, tree_p = Path(raw_dir), Path(tree)
    m = re.search(r'"[A-Z]:\\Users\\([^\\]+)\\[^"]*python\.exe"', (raw.parent / "full2.bat").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("runner interpreter path not found")
    OWNER.append(m.group(1))
    (HERE / "junit").mkdir(exist_ok=True)
    secrets: set[str] = set()
    man, allnodes, allwarn = [], [], []
    for g in GROUPS:
        for ext in (".xml", ".txt"):
            man.append(publish(raw / f"full2_g{g}{ext}", HERE / "junit" / f"full2_g{g}{ext}", secrets))
        allnodes += nodes(raw / f"full2_g{g}.xml", g)
        allwarn += warnings(raw / f"full2_g{g}.txt", g)
    runner = raw.parent / "full2.bat"
    man.append(publish(runner, HERE / "junit" / "full2.bat", secrets))
    with open(HERE / "JUNIT_MANIFEST.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(man[0]))
        w.writeheader()
        w.writerows(man)

    with open(HERE / "test_nodes_c311f9b.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["group", "file", "node_id", "outcome", "seconds", "message"])
        w.writeheader()
        w.writerows(allnodes)

    # collection: every test file of tests/ at the pinned commit, its group in the runner, node counts
    bat = runner.read_text(encoding="utf-8")
    group_of = {}
    for g, line in enumerate((l for l in bat.splitlines() if "--junitxml" in l), start=1):
        for f in re.findall(r"tests\\(test_[A-Za-z0-9_]+\.py)", line):
            group_of.setdefault(f, []).append(g)
    files = sorted(p.name for p in (tree_p / "tests").glob("test_*.py"))
    count = defaultdict(lambda: defaultdict(int))
    for n in allnodes:
        count[Path(n["file"]).name][n["outcome"]] += 1
    rows = []
    for f in files:
        c = count.get(f, {})
        rows.append({"file": f"tests/{f}", "groups": ";".join(map(str, group_of.get(f, []))) or "NOT IN RUNNER",
                     "nodes": sum(c.values()), "passed": c.get("passed", 0), "skipped": c.get("skipped", 0),
                     "failed": c.get("failed", 0), "error": c.get("error", 0)})
    extra = sorted(set(count) - set(files))
    with open(HERE / "collection_c311f9b.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    sk = defaultdict(list)
    for n in allnodes:
        if n["outcome"] == "skipped":
            sk[n["message"]].append(n["node_id"])
    with open(HERE / "skips_c311f9b.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["reason", "count", "files", "node_ids"])
        for msg, ids in sorted(sk.items(), key=lambda kv: -len(kv[1])):
            w.writerow([msg, len(ids), ";".join(sorted({i.split('::')[0] for i in ids})), ";".join(ids)])

    wg = defaultdict(lambda: {"count": 0, "nodes": [], "message": ""})
    for x in allwarn:
        k = (x["category"], x["location"])
        wg[k]["count"] += len(x["nodes"])
        wg[k]["nodes"] += x["nodes"]
        wg[k]["message"] = x["message"]
    with open(HERE / "warnings_c311f9b.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["category", "location", "occurrences", "message", "distinct_nodes", "node_ids"])
        for (cat, loc), v in sorted(wg.items()):
            ids = sorted(set(v["nodes"]))
            w.writerow([cat, loc, v["count"], v["message"], len(ids), ";".join(ids)])

    tot = defaultdict(int)
    for n in allnodes:
        tot[n["outcome"]] += 1
    print(f"commit {COMMIT}: {len(allnodes)} nodes {dict(tot)}; files in tests/: {len(files)}; "
          f"not in runner: {[r['file'] for r in rows if r['groups'] == 'NOT IN RUNNER']}; "
          f"files with 0 nodes: {[r['file'] for r in rows if not r['nodes']]}; nodes outside tests/ list: {extra}; "
          f"skip reasons: {len(sk)}; warning groups: {len(wg)} ({sum(v['count'] for v in wg.values())} occurrences)")


def kit_table(zip_path: str) -> None:
    import io
    import zipfile
    z = zipfile.ZipFile(zip_path)
    name = next(n for n in z.namelist() if n == "results.csv")
    rows = list(csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8")))
    head, body = rows[0], rows[1:]
    keep = [c for c in ("case", "check_id", "check", "kind", "tolerance", "status", "evidence") if c in head]
    out = [{c: redact_text(r[head.index(c)])[0] for c in keep} for r in body]
    with open(HERE / "kit_results_c311f9b.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, keep)
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    print("kit:", len(out), dict(Counter(r["status"] for r in out)), "zip sha256", sha(Path(zip_path).read_bytes()))


if __name__ == "__main__":
    main(*sys.argv[1:3])
    if len(sys.argv) > 3:
        kit_table(sys.argv[3])
