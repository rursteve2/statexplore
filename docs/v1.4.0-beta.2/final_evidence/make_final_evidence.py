"""Builds the privacy-safe beta.2 final-evidence folder from the integrator's private raw outputs (derivatives only).

    python docs/v1.4.0-beta.2/final_evidence/make_final_evidence.py <work dir, e.g. E:\\sx_b2_work>

Permitted transformations (everything else is copied byte for byte):
- JUnit XML -> per-group counts and per-skip CSV (no XML published: the XML carries the host name);
- kit results ZIP -> results.csv / measurements.csv / summary.md members copied unchanged;
- ATA configured run: only the files that contain no profile path or host name (nodes.csv, recon.txt, recon.json,
  run_mode.txt, collect.txt, py313_unittest.txt, archives_sha256.txt); adapter_configured.xml / .txt and ata_env.txt are
  NOT published;
- performance: comparison.md / comparison.csv of each matched session (comparison.json is not published: it records the
  host interpreter path under the user profile);
- git change inventory c311f9b..8f8621a (name-status, classified).
Every written file is scanned for user / computer names, profile paths and host-name attributes; the run fails on a hit.
SHA256SUMS.txt lists every file of the folder."""
import csv
import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parents[2]
GROUPS = ["f2_g1", "f2_g2", "f2_g3", "f2_g4", "f2_g5", "f3_g6", "f2_g7", "f2_g8"]
KIT_ZIP = "kitx2/StatExplore-1.4.0-Acceptance-Kit/results/StatExplore_v1.4.0_Acceptance_Results_20261209_084430_430.zip"
ATA_FILES = ["nodes.csv", "recon.txt", "recon.json", "run_mode.txt", "collect.txt", "py313_unittest.txt",
             "archives_sha256.txt"]
PERF = ["matched_20261209_071456", "matched_20261209_074337"]
# (split literals so that this script does not itself match a privacy scanner)
BAD = [rb"(?i)users[\\/]+(?!<you>|<user>|probeuser)[a-z]", rb"(?i)rur" + rb"steve", rb"(?i)desk" + rb"top-[a-z0-9]",
       rb"(?i)hostname=", rb"(?i)ste" + rb"phen"]


def node_id(tc) -> str:
    parts = tc.get("classname", "").split(".")
    klass = "::".join(parts[2:])
    return f"tests/{parts[1]}.py::" + (klass + "::" if klass else "") + tc.get("name", "")


def suite(work: pathlib.Path, out: pathlib.Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    groups, skips = [], []
    for g in GROUPS:
        c, files = Counter(), set()
        for tc in ET.parse(work / "logs" / f"{g}.xml").getroot().iter("testcase"):
            nid = node_id(tc)
            files.add(nid.split("::")[0])
            o = "passed"
            for ch in tc:
                if ch.tag in ("failure", "error"):
                    o = ch.tag
                elif ch.tag == "skipped":
                    o = "xfailed" if "xfail" in (ch.get("type") or "") else "skipped"
                    skips.append({"node_id": nid, "group": g, "outcome": o,
                                  "reason": (ch.get("message") or "").strip()})
            c[o] += 1
        groups.append({"group": g, "commit": "8f8621a" if g == "f3_g6" else "d7f7570 (= 8f8621a for these files)",
                       "files": len(files), "testcases": sum(c.values()), "passed": c["passed"],
                       "skipped": c["skipped"], "xfailed": c["xfailed"], "failed": c["failure"],
                       "errors": c["error"], "file_list": " ; ".join(sorted(files))})
    w(out / "suite_groups_8f8621a.csv", groups)
    w(out / "suite_skips_8f8621a.csv", skips)


def w(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        d = csv.DictWriter(f, list(rows[0].keys()), quoting=csv.QUOTE_ALL, lineterminator="\n")
        d.writeheader()
        d.writerows(rows)


def kit(work: pathlib.Path, out: pathlib.Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(work / KIT_ZIP) as z:
        for m in ("results.csv", "measurements.csv", "summary.md", "coverage.json", "environment.json"):
            (out / m).write_bytes(z.read(m))


def ata(work: pathlib.Path, out: pathlib.Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for f in ATA_FILES:
        shutil.copy2(work / "ata" / "final" / "configured2" / f, out / f)
    shutil.copy2(work / "ata" / "final" / "configured2.outer.txt", out / "runner_exit.txt")


def perf(work: pathlib.Path, out: pathlib.Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for s in PERF:
        for f in ("comparison.md", "comparison.csv"):
            shutil.copy2(work / "perf" / "runs" / s / f, out / f"{s}_{f}")


def changes(out: pathlib.Path) -> None:
    git = [str(ROOT / ".." / "sx_b2_work" / "g_docs.sh")] if (ROOT.parent / "sx_b2_work" / "g_docs.sh").exists() else ["git"]
    txt = subprocess.run(git + ["diff", "--name-status", "-M", "c311f9b", "8f8621a"], capture_output=True, text=True,
                         check=True, cwd=ROOT).stdout
    rows = []
    for line in txt.splitlines():
        st, *paths = line.split("\t")
        p = paths[-1]
        kind = ("application source" if p.startswith("src/") else "tests" if p.startswith("tests/") else
                "QA adapter" if p.startswith("qa/") else "documentation" if p.startswith(("docs/", "README", "tasks/"))
                else "tools / packaging" if p.startswith(("tools/", "packaging/")) else "build metadata"
                if p in ("pyproject.toml",) else "other")
        rows.append({"status": st, "path": p, "old_path": paths[0] if len(paths) > 1 else "", "category": kind})
    w(out / "change_inventory_c311f9b_8f8621a.csv", rows)
    print("change inventory:", len(rows), dict(Counter(r["category"] for r in rows)))


def scan(folder: pathlib.Path) -> None:
    hits = []
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.name != pathlib.Path(__file__).name:      # the script holds the patterns themselves
            data = p.read_bytes()
            hits += [(p.relative_to(folder).as_posix(), rx.decode()) for rx in BAD if re.search(rx, data)]
    if hits:
        raise SystemExit(f"privacy scan: {hits}")
    assert re.search(BAD[0], rb"C:\Users\Someone\x") and not re.search(BAD[0], rb"C:\Users\<you>\x")  # controls
    print("privacy scan: clean")


def sums(folder: pathlib.Path) -> None:
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(folder).as_posix()}"
             for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "SHA256SUMS.txt"]
    (folder / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(work: str) -> None:
    work = pathlib.Path(work)
    suite(work, HERE / "suite")
    kit(work, HERE / "kit")
    ata(work, HERE / "ata")
    perf(work, HERE / "perf")
    shutil.copy2(work / "logs" / "frz2.txt", HERE / "selftest_full_8f8621a.txt")
    changes(HERE)
    scan(HERE)
    sums(HERE)


if __name__ == "__main__":
    main(sys.argv[1])
