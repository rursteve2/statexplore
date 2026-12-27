"""Makes stored_v171_limit.sxp with the UNMODIFIED source of v1.7.1 (build ce067660; it refuses any other version):

    python make.py <output folder>      (PYTHONPATH = src of v1.7.1)

Synthetic data: 111 rows, predictor x with a mean of exactly 2,000 sample standard deviations. v1.7.1 fitted them, because its
comparison with the limit depended on rounding (AUD171-001); this version refuses a new fit, but the stored result stays as it is. The
file holds dates and random ids, so a second run gives other bytes."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statexplore

assert statexplore.__version__ == "1.7.1"
from statexplore.analysis.sem import engine as E  # noqa: E402
from statexplore.analysis.sem import parse  # noqa: E402
from statexplore.analysis.sem.state import SemSlot  # noqa: E402
from statexplore.analysis.session import RSession  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.rbridge.worker import RWorker  # noqa: E402

work = Path(sys.argv[1])
work.mkdir(exist_ok=True)
os.chdir(work)                                  # relative paths only: the recorded script holds no folder of this computer
d = np.zeros(111)
d[:11] = np.arange(-5, 6)                       # sum 0, sum of squares 110: sample SD exactly 1
r = np.random.default_rng(111)
m = 0.4 * d + r.normal(size=111)
pd.DataFrame({"x": d + 2000, "m": m, "y": 0.3 * m + r.normal(size=111)}).to_csv("limit.csv", index=False)
w = RWorker()
try:
    ds = import_file("limit.csv")
    model = parse("m ~ x\ny ~ m")
    res = E.fit(RSession(w, "r"), ds, model)[0]
    c = res.values["sem"]
    assert c["state"] == "fitted" and c["admissibility"]["interpretable"], res.messages
    print(c["fit"]["chisq"], [(p["lhs"], p["op"], p["rhs"], p["est"], p["se"]) for p in c["parameters"]])
    p = Project(ds)
    slot = p.sem.add(SemSlot(model))
    assert slot.record_fit(res, ds)
    p.add_result(res, {})
    p.save(Path("stored_v171_limit.sxp"))
finally:
    w.stop()
