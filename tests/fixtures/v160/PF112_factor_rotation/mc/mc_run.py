"""Export the application's R helpers verbatim and run mc_recovery.R (PROTOCOL.md).
Usage: mc_run.py [R [n [out-name]]]   (defaults: the protocol run, R = 500, n = 500, results.json)"""
import subprocess
import sys
from pathlib import Path

from statexplore.analysis.factor_r import FA_R
from statexplore.rbridge.locate import find_rscript

HERE = Path(__file__).resolve().parent
work = Path(r"E:\sx_v160_work\efa\mc")
work.mkdir(parents=True, exist_ok=True)
helpers = work / "fa_helpers.R"
helpers.write_bytes(FA_R.encode("utf-8"))
args = [str(find_rscript()), "--vanilla", str(HERE / "mc_recovery.R"), str(helpers), str(HERE / "truth.json"),
        str(HERE / (sys.argv[3] if len(sys.argv) > 3 else "results.json"))] + sys.argv[1:3]
p = subprocess.run(args, capture_output=True, text=True)
print(p.stdout[-2000:], p.stderr[-2000:])
