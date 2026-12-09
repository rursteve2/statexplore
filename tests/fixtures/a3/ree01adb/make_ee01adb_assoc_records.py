"""Generate GENUINE schema-0.10 typed records made at fit time by ee01adb (B2-INT-01): the Beta.2 typed kinds of the
retained legacy association analyses (C23 / C24 / C27: core.typed_adapters 'assoc_table' and 'assoc_2x2'), which the
0.10 corpus rfde7ec8 predates. assoc_table in each request variant (chisq r x c, chisq_yates 2 x 2, fisher 2 x 2, fisher_mc
r x c) and assoc_2x2. The typed-record schema is unchanged (0.10): these kinds are additions, no existing layout changed.
Run with PYTHONPATH pointing at the ee01adb source (its own r\\library). Writes ee01adb_assoc_records.json next to this
file: {case: {"kind", "result", "typed"}}. Synthetic data only."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.core.typed_result import TYPED_SCHEMA
from statexplore.rbridge.worker import RWorker

assert TYPED_SCHEMA == "sx-typed-result/0.10-provisional", TYPED_SCHEMA
import statexplore
print("statexplore imported from", statexplore.__file__)
tmp = Path(tempfile.mkdtemp(dir=sys.argv[1] if len(sys.argv) > 1 else None))
w = RWorker()
w.start()
s = RSession(w, tmp / "rs")
rng = np.random.default_rng(2611)
n = 90
d = pd.DataFrame({"r3": rng.choice(["a", "b", "c"], n), "c3": rng.choice(["u", "v", "w"], n),
                  "y": rng.choice(["yes", "no"], n), "g": rng.choice(["A", "B"], n)})
p = tmp / "assoc.csv"
d.to_csv(p, index=False)
ds = import_file(p)
for v in ("r3", "c3", "y", "g"):
    if ds.var(v).measure.value != "nominal":
        ds.set_variable_field(v, "measure", "nominal")
jobs = {
    "assoc_table_chisq_rxc": ("assoc_table", {"row": ["r3"], "col": ["c3"]}, {"test": "chisq"}),
    "assoc_table_chisq_yates_2x2": ("assoc_table", {"row": ["g"], "col": ["y"]}, {"test": "chisq_yates"}),
    "assoc_table_fisher_2x2": ("assoc_table", {"row": ["g"], "col": ["y"]}, {"test": "fisher"}),
    "assoc_table_fisher_mc_rxc": ("assoc_table", {"row": ["r3"], "col": ["c3"]}, {"test": "fisher_mc", "seed": 5}),
    "assoc_2x2": ("assoc_2x2", {"outcome": ["y"], "group": ["g"]},
                  {"event": "yes", "outcome_ref": "no", "exposed": "A", "comparison": "B"}),
}
out = {}
for name, (key, v, o) in jobs.items():
    proj = Project(ds)
    r, _ = run_analysis(s, ds, BY_KEY[key], v, o)
    proj.add_result(r)
    print(name, r.status, r.id in proj.typed)
    assert r.id in proj.typed, name
    out[name] = {"kind": key, "result": r.to_dict(), "typed": proj.typed[r.id]}
w.stop()
Path(__file__).with_name("ee01adb_assoc_records.json").write_text(json.dumps(out, indent=1, sort_keys=True),
                                                                 encoding="utf-8")
