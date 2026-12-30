"""Shared by tests/test_v171_num_*.py: the predeclared tolerance classes of docs/v1.7.1/NUMERICAL_PROTOCOL.md section 3,
the app's own routes, and one comparison record per test (written to <basetemp>/v171_num_diffs.json)."""
from __future__ import annotations

import json
from pathlib import Path

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import invariance as I
from statexplore.core.importers import import_file

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
EXPECTED = FIX / "v171" / "num" / "expected"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
ITEMS = ("a1", "a2", "a3", "b1", "b2", "b3")
CONTINUOUS = ("configural", "metric", "scalar", "strict")
ORDERED = ("configural", "thresholds", "loadings", "intercepts", "residuals")
EQUAL = {"configural": (), "metric": ("loadings",), "scalar": ("loadings", "intercepts"),
         "strict": ("loadings", "intercepts", "residuals")}
RECORD: dict[str, dict] = {}


def ref(name: str) -> dict:
    return json.loads((EXPECTED / f"{name}.json").read_text(encoding="utf-8"))


def dataset(name: str, ordinal: bool = False):
    ds = import_file(FIX / ("v171/num/inputs" if name.startswith("num_") else "v170/inputs") / f"{name}.csv")
    if ordinal:
        from statexplore.core.variables import Measure

        for n in ITEMS:
            ds.set_variable_field(n, "measure", Measure.ORDINAL)
    return ds


def distance(app, value, cls: str) -> float:
    """Difference in units of the predeclared tolerance (<= 1 passes)."""
    if cls == "exact" or app is None or value is None:
        return 0.0 if app == value else float("inf")
    d = abs(app - value)
    if cls in ("E1", "E4"):
        return d / (1e-6 if cls == "E1" else 1e-5)
    if cls in ("E2", "E5"):
        return d / max(1e-6 * abs(value), 1e-10)          # v1.7.0 rule: 1e-6 relative or 1e-10 absolute (DEV-171-N1)
    if cls in ("E3", "E6"):
        return d / ((1e-6 if cls == "E3" else 1e-5) * max(1.0, abs(value)))
    raise ValueError(cls)


class Compare:
    """Collects every comparison of one test and fails with the complete list of misses."""

    def __init__(self, name: str):
        self.name, self.rows = name, []

    def __call__(self, what, app, value, cls):
        self.rows.append((what, app, value, cls, distance(app, value, cls)))

    def measures(self, prefix, app: dict, values: dict, cls: str, exact=("npar", "df", "df.scaled", "baseline.df"),
                 other=None):
        for k, v in values.items():
            self(f"{prefix}.{k}", app.get(k), v, "exact" if k in exact else (other or {}).get(k, cls))

    def params(self, prefix, app: list, rows: list, se: str, cls: str, groups=("A", "B", "C"), z=1.959963984540054):
        ix = {}
        for p in app:
            g = p["group"] or 1
            for a, b in ((p["lhs"], p["rhs"]), (p["rhs"], p["lhs"]) if p["op"] == "~~" else (p["lhs"], p["rhs"])):
                ix[(a, p["op"], b, g)] = p
        for r in rows:
            g = groups.index(r["group"]) + 1 if r["group"] in groups else 1
            p, lab = ix[(r["lhs"], r["op"], r["rhs"], g)], f"{prefix}.{r['lhs']}{r['op']}{r['rhs']}.g{g}"
            self(lab + ".est", p["est"], r["est"], cls)
            self(lab + ".se", p["se"], r[se], cls)
            self(lab + ".lo", p["ci_lower"], r["est"] - z * r[se], cls)
            self(lab + ".hi", p["ci_upper"], r["est"] + z * r[se], cls)

    def finish(self, accepted: float | None = None):
        """`accepted`: the size of an open deviation, in units of the tolerance. A larger miss is another error than AssertionError, so an
        expected failure cannot hide that a deviation grew (NUM-7 in 1.8.0)."""
        by: dict[str, tuple] = {}
        for w, a, v, c, d in self.rows:
            if c not in by or d > by[c][0]:
                by[c] = (d, w, a, v)
        RECORD[self.name] = {"n": len(self.rows), "worst_in_units_of_tolerance":
                             {c: {"ratio": x[0], "what": x[1], "app": x[2], "reference": x[3]} for c, x in by.items()},
                             "misses": [r for r in self.rows if not r[4] <= 1]}
        assert self.rows
        bad = RECORD[self.name]["misses"]
        if accepted is not None and any(not r[4] <= accepted for r in bad):
            raise RuntimeError(f"{self.name}: a deviation is larger than accepted ({accepted} x tolerance): {bad[:12]}")
        assert not bad, f"{self.name}: {len(bad)} of {len(self.rows)} outside tolerance: {bad[:12]}"


def must_miss(name, app, wrong, cls):
    """Negative control: the same tolerance rejects a wrong convention or value."""
    d = distance(app, wrong, cls)
    RECORD.setdefault("negative_controls", {})[name] = {"app": app, "wrong": wrong, "class": cls, "ratio": d}
    assert d > 1, (name, app, wrong)


class App:
    """The application's routes, each analysis run once per module."""

    def __init__(self, folder):
        from statexplore.analysis.session import RSession
        from statexplore.rbridge.worker import RWorker

        self.worker = RWorker()
        self.worker.start()
        self.sess, self.cache = RSession(self.worker, folder), {}

    def fit(self, data, **opts):
        key = (data, tuple(sorted(opts.items())))
        if key not in self.cache:
            res, _ = E.fit(self.sess, dataset(data, bool(opts.get("ordered"))), parse(CFA, SemOptions(**opts)))
            assert res.values["sem"]["state"] == "fitted", res.messages
            self.cache[key] = res
        return self.cache[key]

    def measures(self, data, **opts):
        return self.fit(data, **opts).values["sem"]["blocks"]["fit_full"]["measures"]

    def invariance(self, data, steps, par="delta", **opts):
        key = ("inv", data, steps, par, tuple(sorted(opts.items())))
        if key not in self.cache:
            res = I.run(self.sess, dataset(data, bool(opts.get("ordered"))), parse(CFA, SemOptions(group="group", **opts)),
                        I.InvarianceSpec(steps=steps, parameterization=par))
            assert res.values[I.KIND]["state"] == "fitted", res.messages
            self.cache[key] = res
        return self.cache[key]


def app_session(tmp_path_factory, name):
    from tests.v170_rlib import need_sem_r

    need_sem_r()
    a = App(tmp_path_factory.mktemp(name))
    try:
        yield a
    finally:
        a.worker.stop()
        out = tmp_path_factory.getbasetemp() / "v171_num_diffs.json"
        old = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
        out.write_text(json.dumps({**old, **RECORD}, indent=1), encoding="utf-8")
