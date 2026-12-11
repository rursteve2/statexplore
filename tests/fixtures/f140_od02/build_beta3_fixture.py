"""F140-OD-02 fixture: a GENUINE beta.3 project (run with PYTHONPATH = E:\\sx_b3_fin\\src, exact beta.3 tree 0eaad5b)
holding stored interpretations written by beta.3: additive spline lm on b1_d10 (false interaction + per-unit basis
wording), additive lm / logistic / lme4 mixed with ':' factor levels (false interaction), and controls (two-way lm with a
genuine interaction, plain additive lm). Synthetic data only."""
import random, sys, json
from pathlib import Path
import statexplore
assert "sx_b3_fin" in statexplore.__file__, statexplore.__file__
from statexplore.rbridge.worker import RWorker
from statexplore.analysis.session import RSession
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.analysis import mixed
from statexplore.acceptance.cases_b1 import write_fixtures as w1
from statexplore.core.importers import import_file
from statexplore.core.project import Project

out = Path(r"E:\sx_v140f_work\od02\hist")
data = out / "data"
data.mkdir(parents=True, exist_ok=True)

def slot_csv(p):
    r = random.Random("f140-od02-slot")
    lines = ["pid,t,x,z,slot,y,b"]
    for pid in range(1, 31):
        u = r.gauss(0, 1)
        for t in range(4):
            x, z = round(r.gauss(0, 1), 4), round(r.gauss(0, 1), 4)
            slot = r.choice(["09:00", "10:00", "11:30"])
            y = x + 0.8 * (slot == "10:00") + 0.6 * x * (slot == "11:30") + 0.3 * t + u + r.gauss(0, 1)
            b = int(r.random() < 1 / (1 + 2.718281828 ** (-x)))
            lines.append(f"{pid},{t},{x:.4f},{z:.4f},{slot},{y:.4f},{b}")
    p.write_text("\n".join(lines) + "\n", encoding="ascii")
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

w = RWorker(); w.start()
s = RSession(w, out / "session")
d10 = w1(data)["b1_d10.csv"]
P = Project(imp(d10, continuous=("x", "y")))
made = {}
r, a = fit(s, P.dataset, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"], nonlinear=["x"])
P.add_result(r, a); made["d10_spline_lm"] = r
Q = Project(imp(slot_csv(data / "od02_slot.csv"), continuous=("x", "z", "y", "t"), nominal=("slot",)))
for name, key, opts, v in [("slot_additive_lm", "lm", {}, dict(dependent="y", predictors=["slot", "x"])),
                           ("slot_additive_logistic", "logistic", {}, dict(dependent="b", predictors=["slot", "x"])),
                           ("slot_two_way_lm", "lm", {"interactions": "two_way"}, dict(dependent="y", predictors=["slot", "x"])),
                           ("plain_additive_lm", "lm", {}, dict(dependent="y", predictors=["x", "z"]))]:
    r, a = fit(s, Q.dataset, key, opts, **v)
    Q.add_result(r, a); made[name] = r
r, a = mixed.run(s, Q.dataset, mixed.MixedSpec(outcome="y", id="pid", time="t", predictors=["slot"], estimator="mixed",
                                                interactions="none"))
assert r.status.value in ("ok", "warning"), r.messages
Q.add_result(r, a); made["slot_mixed_lme4"] = r
w.stop()
P.save(out / "beta3_od02_spline.sxp")
Q.save(out / "beta3_od02_slot.sxp")
print(json.dumps({k: {"id": v.id, "kind": v.kind, "interpretation": v.values.get("interpretation")} for k, v in made.items()},
                 indent=1))
