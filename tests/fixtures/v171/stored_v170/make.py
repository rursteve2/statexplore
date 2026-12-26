"""Makes stored_v170_wlsmv_bound.sxp with the UNMODIFIED source of v1.7.0 (build 3d2316f9; it refuses any other version):

    python make.py <tests/fixtures/v171/num/inputs/num_ordinal.csv> <output folder>      (PYTHONPATH = src of v1.7.0)

Synthetic data. A WLSMV model with a nonlinear equality and an inequality on its limit: v1.7.0 stored it as interpretable, with a
standard error for the parameter on the limit (tests/test_v171_num_bound.py, R4-1 and R4-2). The file holds dates and random ids, so a
second run gives other bytes."""
import sys, statexplore
from pathlib import Path
assert statexplore.__version__ == "1.7.0"
from statexplore.analysis.sem import SemOptions, parse, engine as E
from statexplore.analysis.sem.state import SemSlot
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.core.variables import Measure
from statexplore.rbridge.worker import RWorker
inp, work = Path(sys.argv[1]), Path(sys.argv[2]); work.mkdir(exist_ok=True)
ITEMS = ("a1", "a2", "a3", "b1", "b2", "b3")
MODEL = "A =~ a1 + l2*a2 + l3*a3\nB =~ b1 + m2*b2 + b3\n"
w = RWorker(); s = RSession(w, work / "r")
try:
    ds = import_file(inp)
    for v in ITEMS: ds.set_variable_field(v, "measure", Measure.ORDINAL)
    m = parse(MODEL + "l2 == l3*m2\nl3 > 0.95\n", SemOptions(estimator="WLSMV", ordered=ITEMS))
    r = E.fit(s, ds, m)[0]; c = r.values["sem"]
    print(r.status, c["state"], c["admissibility"], c["fit"]["chisq"], [(p["rhs"], p["est"], p["se"]) for p in c["parameters"] if p["op"] == "=~"])
    p = Project(ds); slot = p.sem.add(SemSlot(m)); assert slot.record_fit(r, ds); p.add_result(r, {}); p.save(work / "stored_v170_wlsmv_bound.sxp")
finally:
    w.stop()
