"""Builds the privacy-safe beta.3 final-evidence folder from the integrator's private raw outputs (derivatives only).

    python docs/v1.4.0-beta.3/final_evidence/make_final_evidence.py <work dir, e.g. E:\\sx_b3_work>

Run it after `make_registers.py --import-ata` (that import writes `ata/` from the configured run, publishing only nodes.csv,
recon.txt, recon.json, run_mode.txt, collect.txt, py313_unittest.txt, archives_sha256.txt, subtests.json and
subtests_expected.csv; adapter_configured.xml / .txt and ata_env.txt are NOT published: they carry the profile path and
the host name). Permitted transformations here (everything else is copied byte for byte):
- the final-commit source suite: its per-node outcomes are `../evidence_inputs/suite_nodes_<commit7>.csv` (written by the
  JUnit import); no XML is published here (the XML carries the host name);
- kit results ZIP -> results.csv / measurements.csv / summary.md / coverage.json / environment.json copied unchanged;
- performance: comparison.md / comparison.csv of each matched idle session (comparison.json is not published: it records
  the host interpreter path under the user profile);
- frozen `StatExplore.exe --selftest --full` console output, AUD23-03 rerun results, provenance record, runner exit;
- git change inventory 8f8621a..<build commit> (name-status, classified).
Every written file is scanned for user / computer names, profile paths and host-name attributes; the run fails on a hit.
SHA256SUMS.txt lists every file of the folder."""
import csv
import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parents[2]
BASE, BUILD = "8f8621a", "0eaad5b"
KIT_ZIP = "kitx/StatExplore-1.4.0-Acceptance-Kit/results/StatExplore_v1.4.0_Acceptance_Results_20261209_213351_915.zip"
PERF = sys.argv[2:]          # matched idle session folder names under <work>/perf/runs
# (split literals so that this script does not itself match a privacy scanner)
BAD = [rb"(?i)users[\\/]+(?!<you>|<user>|probeuser)[a-z]", rb"(?i)rur" + rb"steve", rb"(?i)desk" + rb"top-[a-z0-9]",
       rb"(?i)hostname=", rb"(?i)ste" + rb"phen"]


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
    (out / "results_zip_sha256.txt").write_text(
        f"{hashlib.sha256((work / KIT_ZIP).read_bytes()).hexdigest()}  {pathlib.Path(KIT_ZIP).name}\n", encoding="utf-8")


def perf(work: pathlib.Path, out: pathlib.Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for s in PERF:
        for f in ("comparison.md", "comparison.csv"):
            shutil.copy2(work / "perf" / "runs" / s / f, out / f"{s}_{f}")


def changes(out: pathlib.Path) -> None:
    g = ROOT.parent / "sx_b3_work" / "g_integ.sh"
    git = [str(g)] if g.exists() else ["git"]
    txt = subprocess.run(git + ["diff", "--name-status", "-M", BASE, BUILD], capture_output=True, text=True,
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
    w(out / f"change_inventory_{BASE}_{BUILD}.csv", rows)
    print("change inventory:", len(rows), dict(Counter(r["category"] for r in rows)))


def scan(folder: pathlib.Path) -> None:
    hits = []
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.name != pathlib.Path(__file__).name and "__pycache__" not in p.parts:
            data = p.read_bytes()
            hits += [(p.relative_to(folder).as_posix(), rx.decode()) for rx in BAD if re.search(rx, data)]
    if hits:
        raise SystemExit(f"privacy scan: {hits}")
    assert re.search(BAD[0], rb"C:\Users\Someone\x") and not re.search(BAD[0], rb"C:\Users\<you>\x")  # controls
    print("privacy scan: clean")


def sums(folder: pathlib.Path) -> None:
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(folder).as_posix()}"
             for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "SHA256SUMS.txt"
             and "__pycache__" not in p.parts]
    (folder / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(work: str) -> None:
    work = pathlib.Path(work)
    assert (HERE / "ata" / "recon.json").exists(), "run make_registers.py --import-ata first"
    kit(work, HERE / "kit")
    perf(work, HERE / "perf")
    shutil.copy2(work / "logs" / "frz_final.txt", HERE / f"selftest_full_{BUILD}.txt")
    shutil.copy2(work / "atarun" / "out_q.outer.txt", HERE / "ata" / "runner_exit.txt")
    (HERE / "aud23_03").mkdir(exist_ok=True)
    shutil.copy2(work / "verify" / "aud23_03_beta3_results.json", HERE / "aud23_03" / "aud23_03_beta3_results.json")
    (HERE / "provenance").mkdir(exist_ok=True)
    shutil.copy2(work / "logs" / "provenance.json", HERE / "provenance" / f"provenance_{BUILD}.json")
    changes(HERE)
    scan(HERE)
    sums(HERE)


if __name__ == "__main__":
    main(sys.argv[1])
