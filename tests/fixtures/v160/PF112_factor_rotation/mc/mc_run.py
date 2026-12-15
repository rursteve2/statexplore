"""Export the application's R helpers verbatim and run mc_recovery.R (PROTOCOL.md). Usage: mc_run.py [R]"""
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
        str(HERE / "results.json")] + sys.argv[1:2]
p = subprocess.run(args, capture_output=True, text=True)
print(p.stdout[-2000:], p.stderr[-2000:])
