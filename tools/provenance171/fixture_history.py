"""Fixture history of the v1.7.1 candidate (standard library only).

    git log --reverse --no-renames --name-status --format=%x00%H%x09%cs%x09%s <v1.7.0 build>..<build> -- tests/fixtures tools/pf017 tools/pf018 tools/pf019 > log.txt
    python fixture_history.py log.txt <repository folder at the build> <out.json> [--csv <out.csv>]

One row per fixture file that the range touched: when it came, every later change and its SHA-256 at the build. Rule: a fixture of
v1.7.0 or older is history and is neither changed nor removed. `verdict` is PASS when no such file was touched. A fixture that is new in
the range may change inside it; every change stays listed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

NEW_ROOTS = ("tests/fixtures/v171/",)          # where v1.7.1 puts its fixtures


def parse(log: str) -> list[dict]:
    """Commits oldest first: {commit, date, subject, changes: [(status, path)]}."""
    out = []
    for block in log.split("\0")[1:]:
        head, *rest = block.splitlines()
        commit, date, subject = head.split("\t", 2)
        out.append({"commit": commit, "date": date, "subject": subject,
                    "changes": [(ln.split("\t")[0][:1], ln.split("\t")[-1]) for ln in rest if "\t" in ln]})
    return out


def history(commits: list[dict], root: Path, new_roots: tuple[str, ...] = NEW_ROOTS) -> dict:
    files: dict[str, dict] = {}
    for c in commits:
        for status, path in c["changes"]:
            files.setdefault(path, {"path": path, "events": []})["events"].append(
                {"status": status, "commit": c["commit"][:12], "date": c["date"], "subject": c["subject"]})
    problems = []
    for p, f in sorted(files.items()):
        q = Path(root) / p
        f["new_in_range"] = f["events"][0]["status"] == "A"
        f["sha256"] = hashlib.sha256(q.read_bytes()).hexdigest() if q.is_file() else None
        last = f["events"][-1]["status"]
        if not f["new_in_range"]:
            problems.append(f"{p}: an older fixture was touched ({', '.join(e['status'] for e in f['events'])})")
        elif not p.startswith(new_roots):
            problems.append(f"{p}: new fixture outside {new_roots[0]}")
        if (last == "D") != (f["sha256"] is None):
            problems.append(f"{p}: the folder does not match the log (last change {last})")
    return {"verdict": "PASS" if commits and not problems else "REVIEW", "problems": problems, "commits": len(commits),
            "files": [files[p] for p in sorted(files)]}


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("log", type=Path); a.add_argument("root", type=Path); a.add_argument("out", type=Path); a.add_argument("--csv", type=Path)
    a.add_argument("--new-root", default=NEW_ROOTS[0], help="folder of the new fixtures (v1.8.0: tests/fixtures/v180/)")
    a = a.parse_args(argv)
    r = history(parse(a.log.read_text(encoding="utf-8")), a.root, (a.new_root,))
    a.out.write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")
    if a.csv:
        with a.csv.open("w", encoding="utf-8", newline="\n") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["path", "sha256_at_build", "status", "commit", "date", "subject"])
            w.writerows([x["path"], x["sha256"] or "-", e["status"], e["commit"], e["date"], e["subject"]] for x in r["files"] for e in x["events"])
    print(f"fixture history: {r['verdict']}, {len(r['files'])} file(s) in {r['commits']} commit(s)", *r["problems"][:10], sep="\n  ")
    return 0 if r["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
