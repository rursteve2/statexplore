"""A07 (F140-OD-01) fixture: a GENUINE v1.4.0 project (run with PYTHONPATH = E:\\sx_v15_base\\src, the exact v1.4.0 build
tree fa919a9) holding typed records (schema 0.11) whose coefficient effects carry the generic coef.ols / ratio text
("per unit / vs the reference level") on every row: additive spline lm (b1_d10 kit file), raw-polynomial lm, two-way lm
and two-way logistic with ':' factor levels (interaction + conditional main effects), and a plain additive lm control.
Synthetic data only."""
import json
import random
import sys
from pathlib import Path

import statexplore

assert "sx_v15_base" in statexplore.__file__, statexplore.__file__
from statexplore.acceptance.cases_b1 import write_fixtures as w1
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.rbridge.worker import RWorker

out = Path(sys.argv[1])
data = out / "data"
data.mkdir(parents=True, exist_ok=True)


def slot_csv(p):
    r = random.Random("v150-a07-slot")
    lines = ["x,z,slot,y,b"]
    for _ in range(150):
        x, z = round(r.gauss(0, 1), 4), round(r.gauss(0, 1), 4)
        slot = r.choice(["09:00", "10:00", "11:30"])
        y = x + 0.8 * (slot == "10:00") + 0.6 * x * (slot == "11:30") + r.gauss(0, 1)
        b = int(r.random() < 1 / (1 + 2.718281828 ** (-x)))
        lines.append(f"{x:.4f},{z:.4f},{slot},{y:.4f},{b}")
    p.write_bytes(("\n".join(lines) + "\n").encode("ascii"))
    return p


def imp(path, continuous=(), nominal=()):
    ds = import_file(path)
    for v in continuous:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    for v in nominal:
        if ds.var(v).measure.value != "nominal":
            ds.set_variable_field(v, "measure", "nominal")
    return ds


def fit(s, ds, key, opts=None, **v):
    res, art = run_analysis(s, ds, BY_KEY[key], {k: x if isinstance(x, list) else [x] for k, x in v.items()}, opts or {})
    assert res.status.value in ("ok", "warning"), (key, res.messages)
    return res, art


w = RWorker()
w.start()
s = RSession(w, out / "session")
made = {}
P = Project(imp(w1(data)["b1_d10.csv"], continuous=("x", "y")))
for name, key, opts, v in [("d10_spline_lm", "lm", {"nl_type": "spline"}, dict(dependent="y", predictors=["g"], nonlinear=["x"])),
                           ("d10_poly_lm", "lm", {"nl_type": "poly"}, dict(dependent="y", predictors=["g"], nonlinear=["x"]))]:
    r, a = fit(s, P.dataset, key, opts, **v)
    P.add_result(r, a)
    made[name] = r
Q = Project(imp(slot_csv(data / "a07_slot.csv"), continuous=("x", "z", "y"), nominal=("slot",)))
for name, key, opts, v in [("slot_two_way_lm", "lm", {"interactions": "two_way"}, dict(dependent="y", predictors=["slot", "x"])),
                           ("slot_two_way_logistic", "logistic", {"interactions": "two_way"}, dict(dependent="b", predictors=["slot", "x"])),
                           ("plain_additive_lm", "lm", {}, dict(dependent="y", predictors=["x", "z"]))]:
    r, a = fit(s, Q.dataset, key, opts, **v)
    Q.add_result(r, a)
    made[name] = r
w.stop()
P.save(out / "v140_a07_d10.sxp")
Q.save(out / "v140_a07_slot.sxp")
print(json.dumps({k: {"id": v.id, "kind": v.kind, "version": statexplore.__version__} for k, v in made.items()}, indent=1))
