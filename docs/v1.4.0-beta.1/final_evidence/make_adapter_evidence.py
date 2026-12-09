"""Publish the ATA adapter-suite JUnit evidence at c311f9b and its node table (evidence only).

    python make_adapter_evidence.py <raw adapter folder> <runner .bat with the owner's interpreter path>

Raw folder (E:\\sx_pb_work\\final_evid\\adapter): adapter_noenv.xml / .txt (no ATA_* variables), adapter_env.xml / .txt
(every input that could be identified: env_final.bat), unittest_noenv.txt, the run .bat files and diag/rev_*.txt
(direct strict reviews of the beta.1 frozen pilot archive under four runtimes). The `set` dump of the environment is
NOT published (it lists the whole user environment). Same redaction and checks as make_final_evidence.py.

Writes adapter/<files>, adapter/ADAPTER_MANIFEST.csv and adapter_nodes_c311f9b.csv (outcome of the configured run,
column noenv_outcome for the run without variables).
"""
from __future__ import annotations

import csv
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import make_final_evidence as M

HERE = Path(__file__).resolve().parent
FILES = ["adapter_noenv.xml", "adapter_noenv.txt", "adapter_env.xml", "adapter_env.txt", "unittest_noenv.txt",
         "run_noenv.bat", "run_unittest_noenv.bat", "env_final.bat", "diag/rev.bat", "diag/rev_py311.txt",
         "diag/rev_py313.txt", "diag/rev_venv.txt", "diag/rev_frozen.txt"]


def table(xml: Path) -> dict[str, tuple[str, str]]:
    out = {}
    for tc in ET.parse(xml).getroot().iter("testcase"):
        parts = tc.get("classname", "").split(".")
        mod = next((p for p in parts if p.startswith("test_")), parts[-1])
        klass = "::".join(parts[parts.index(mod) + 1:]) if mod in parts else ""
        nid = f"qa/ata_adapter/tests/{mod}.py::" + (klass + "::" if klass else "") + tc.get("name", "")
        outcome, msg = "passed", ""
        for tag, word in (("failure", "failed"), ("error", "error"), ("skipped", "skipped")):
            e = tc.find(tag)
            if e is not None:
                outcome, msg = word, " ".join((e.get("message", "") or "").split())[:300]
                break
        out[nid] = (outcome, msg)
    return out


def main(raw_dir: str, runner: str) -> None:
    raw = Path(raw_dir)
    m = re.search(r'"[A-Z]:\\Users\\([^\\]+)\\[^"]*python\.exe"', Path(runner).read_text(encoding="utf-8"))
    M.OWNER.append(m.group(1))
    dst = HERE / "adapter"
    (dst / "diag").mkdir(parents=True, exist_ok=True)
    secrets: set[str] = set()
    man = [M.publish(raw / f, dst / f, secrets) for f in FILES]
    for r in man:
        r["file"] = "adapter/" + r["file"].split("junit/")[-1]
    for r, f in zip(man, FILES):
        r["file"] = "adapter/" + f
    with open(dst / "ADAPTER_MANIFEST.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(man[0]))
        w.writeheader()
        w.writerows(man)
    env, noenv = table(raw / "adapter_env.xml"), table(raw / "adapter_noenv.xml")
    with open(HERE / "adapter_nodes_c311f9b.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["group", "file", "node_id", "outcome", "seconds", "message", "noenv_outcome"])
        for nid, (o, msg) in sorted(env.items()):
            w.writerow(["adapter", nid.split("::")[0], nid, o, "", msg, noenv.get(nid, ("absent",))[0]])
    from collections import Counter
    print("configured:", Counter(o for o, _ in env.values()), "no env:", Counter(o for o, _ in noenv.values()))


if __name__ == "__main__":
    main(*sys.argv[1:3])
