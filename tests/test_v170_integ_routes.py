"""v1.7.0 integration: the CFA / SEM route roster docs/v1.7.0/binding/ROUTES_v1.7.0.csv (the v1.6.0 binding pattern;
the v1.6.0 roster / capability register stay unchanged) and direct tests of the refusal ids no group test asserted.

* the CSV is the generator output (live refusal registry) in order; every declared SEM refusal id is a row; every
  route row names tests that exist; every IMPLEMENT / CONDITIONAL row names a tracker row; CONDITIONAL rows name a
  declared refusal id;
* direct refusals (no R): bootstrap count / interval, parameterization, excluded variable, empty group / too few rows
  (preflight blockers), invalid modification (operator / already in the model)."""
from __future__ import annotations

import csv
import importlib.util
import re
from pathlib import Path

import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import engine as E
from statexplore.core.importers import import_file

ROOT = Path(__file__).resolve().parents[1]
BIND = ROOT / "docs" / "v1.7.0" / "binding"
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"


def _gen():
    spec = importlib.util.spec_from_file_location("make_routes_v170", BIND / "make_routes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rows():
    with open(BIND / "ROUTES_v1.7.0.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _v171_ids() -> set:
    """v1.7.1 successor: the published v1.7.0 roster stays as it is; the reviewed new ids of v1.7.1 are in ROUTES_v1.7.1.csv
    (tests/test_v171_rec_registers.py)."""
    import json

    return set(json.loads((ROOT / "docs/v1.7.1/outcomes_v171.json").read_text(encoding="utf-8"))["new_refusal_ids"]) | set(
        json.loads((ROOT / "docs/v1.8.0/outcomes_v180.json").read_text(encoding="utf-8"))["new_sem_refusal_ids"])          # v1.8.0 successor


def test_INTEG_R_roster_is_the_generator_output():
    g = _gen()
    live, new = g.rows(), _v171_ids()
    g.rows = lambda: [r for r in live if r[7] not in new or r[6] != "REFUSE_WITH_REASON"]
    assert (BIND / "ROUTES_v1.7.0.csv").read_bytes() == g.render().encode("utf-8")


def test_INTEG_R_every_declared_refusal_id_is_a_row_and_conditionals_name_one():
    from statexplore.analysis.sem import refusals as SR

    rows = _rows()
    refused = {r["refusal_id"] for r in rows if r["disposition"] == "REFUSE_WITH_REASON"}
    assert refused == set(SR.definitions()) - _v171_ids() and _v171_ids() <= set(SR.definitions())
    for r in rows:
        assert r["disposition"] in ("IMPLEMENT", "CONDITIONAL", "REFUSE_WITH_REASON")
        if r["disposition"] != "REFUSE_WITH_REASON":
            assert r["tracker_rows"] and r["test_ids"], r["route_id"]
        if r["disposition"] == "CONDITIONAL":
            assert r["refusal_id"] in SR.definitions(), r["route_id"]
    assert len({r["route_id"] for r in rows}) == len(rows)


def test_INTEG_R_every_named_test_exists():
    names = {}
    for f in (ROOT / "tests").glob("test_v170_*.py"):
        names[f.stem] = set(re.findall(r"(?m)^def (test_\w+)", f.read_text(encoding="utf-8")))
    missing = []
    for r in _rows():
        for t in filter(None, (x.strip() for x in r["test_ids"].split(";"))):
            mod, fn = t.split("::")
            if fn not in names.get(mod, set()):
                missing.append(t)
    assert missing == []


def test_INTEG_R_every_refusal_row_has_a_test():
    assert [r["refusal_id"] for r in _rows() if r["disposition"] == "REFUSE_WITH_REASON" and not r["test_ids"]] == []


def test_INTEG_R_v160_roster_unchanged_by_sem():
    text = (ROOT / "docs" / "v1.6.0" / "binding" / "ROUTE_ROSTER.csv").read_text(encoding="utf-8")
    assert not re.search(r"(?m)^[^,]*,[^,]*,.*\bsem\.(model|cfa|bootstrap|invariance|nested|syntax)\.", text)
    assert text.count("\n") == 704


# ---- direct refusals (no R) ----------------------------------------------------------------------------------------

def test_INTEG_R_bootstrap_count_and_interval_refusals():
    for opts, rid in ((dict(bootstrap=5, seed=1), "sem.bootstrap.bad_count"),
                      (dict(bootstrap=100, seed=1, boot_ci="bca"), "sem.bootstrap.bad_interval")):
        with pytest.raises(SemRefused) as e:
            parse("m ~ x\ny ~ m", SemOptions(**opts))
        assert e.value.rid == rid


def test_INTEG_R_parameterization_refusals():
    for par in ("gamma", "theta"):
        with pytest.raises(SemRefused) as e:
            parse(CFA, SemOptions(parameterization=par))
        assert e.value.rid == "sem.cfa.bad_parameterization"


def test_INTEG_R_excluded_variable_refused_at_binding():
    from statexplore.analysis.sem.binding import bind

    ds = import_file(INPUTS / "continuous.csv")
    ds.set_variable_field("a1", "role", "excluded")
    with pytest.raises(SemRefused) as e:
        bind(parse(CFA), ds)
    assert e.value.rid == "sem.model.excluded_variable"


def test_INTEG_R_too_few_rows_and_empty_group_block_the_preflight(tmp_path):
    from statexplore.core.derive import FilterSpec

    ds = import_file(INPUTS / "continuous.csv")
    ds.add_filter(FilterSpec("id", "<=", 1))
    _b, _v, pre = E.prepare(ds, parse(CFA))
    assert "sem.data.too_few_rows" in {i.rid for i in pre.blockers()}
    p = tmp_path / "g.csv"
    src = (INPUTS / "continuous.csv").read_text(encoding="utf-8").split("\n")
    head = src[0].split(",")
    gi, ai = head.index("group"), head.index("a1")
    out = [src[0]]
    for line in src[1:]:
        if not line:
            continue
        c = line.split(",")
        if c[gi] == "B":
            c[ai] = ""                                   # every row of group B lacks a1 -> no usable row (listwise)
        out.append(",".join(c))
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    _b, _v, pre = E.prepare(import_file(p), parse(CFA, SemOptions(group="group")))
    assert "sem.data.empty_group" in {i.rid for i in pre.blockers()}


def test_INTEG_R_invalid_modification_rows_are_refused():
    from statexplore.analysis.sem import modindex as MI
    from statexplore.analysis.sem import state as S
    from statexplore.analysis.sem.binding import data_identity
    from statexplore.core.schema import AnalysisResult, EngineInfo, Status

    ds = import_file(INPUTS / "continuous.csv")
    m = parse(CFA)
    slot = S.SemSlot(m)
    r = AnalysisResult(kind="sem", title="stand-in", engine=EngineInfo("R", "x"), script="", inputs={},
                       status=Status.OK)
    rows = [{"lhs": "A", "op": "=~", "rhs": "a1", "group": 1, "mi": 1.0, "epc": 0.1, "sepc_all": 0.1},
            {"lhs": "a1", "op": "|", "rhs": "t1", "group": 1, "mi": 1.0, "epc": 0.1, "sepc_all": 0.1}]
    r.values["sem"] = {"state": "fitted", "model_hash": m.model_hash(), "data_identity": data_identity(ds),
                       "blocks": {"modindices": {"rows": rows}},
                       # v170/fix2 (review F-8): modifications need a converged, interpretable fit (fail closed)
                       "convergence": {"converged": True}, "admissibility": {"interpretable": True}}
    assert slot.record_fit(r, ds)
    for row in rows:
        with pytest.raises(SemRefused) as e:
            MI.apply_modification(slot, r, ds, row, confirmed=True)
        assert e.value.rid == "sem.cfa.modification_invalid"
