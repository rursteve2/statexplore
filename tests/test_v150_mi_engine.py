"""v1.5.0 M04 / M05 / M07 engine: real mice 3.20.0 runs through the app's R worker (never mocks).

Oracles: tests/fixtures/v150/mi_mice_reference.json, written by the hand-written native script ref_mice_cases.R (mice
called directly; V15-PF03 PMM = PF044 data/model, V15-PF04 logreg/polyreg/polr/pmm, V15-PF05 passive + structural,
V15-PF13 streams / extension). Replay equality is replay evidence only (not statistical validity).
"""
from __future__ import annotations

import json
import subprocess
import threading
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import engine, store
from statexplore.mi.capabilities import MIRefusal
from statexplore.mi.missingness import CellState, MissingSpec, StructuralRule, freeze_view
from statexplore.mi.plan import Expr, ImputationPlan, TargetSpec, assess, recommend

FIX = Path(__file__).parent / "fixtures" / "v150"
REF = json.loads((FIX / "mi_mice_reference.json").read_text(encoding="utf-8"))


def _ds(path: Path, measures: dict[str, Measure], rename: dict[str, str] | None = None,
        drop: tuple[str, ...] = ()) -> Dataset:
    raw = pd.read_csv(path)
    raw = raw.drop(columns=list(drop)).rename(columns=rename or {})
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, measures.get(c, Measure.CONTINUOUS))
             for i, c in enumerate(raw.columns)]
    return Dataset(raw, metas, SourceInfo(path=path.name, format="csv"))


def _hex(a) -> list[str]:
    return [float(x).hex() for x in a]


def _ref_hex(xs) -> list[str]:
    return [float.fromhex(x).hex() for x in xs]


def _run(plan, view, tmp_path, **kw):
    return engine.run(plan, view, tmp_path / "work", **kw)


# ---- V15-PF03: PMM -------------------------------------------------------------------------------------------------

def pf03():
    ds = _ds(FIX / "V15-PF03" / "SX009_Missingness.csv", {})
    view = freeze_view(ds, ["x", "group", "y_mar"])
    rec = recommend(view, ["y_mar"], auxiliaries=["x", "group"], seed=44004, maxit=3)
    plan = rec.plan.with_m(3, recommended=rec.plan.m)
    return ds, view, rec, plan


def test_M04_pf03_pmm_plan_and_native_replay_bit_identical(tmp_path):
    ds, view, rec, plan = pf03()
    assert plan.targets == (TargetSpec("y_mar", "pmm", ("x", "group"), 5),)
    s = _run(plan, view, tmp_path, ds=ds)
    assert s.is_complete and s.eligible_for_pooling and s.m == 3
    ref = REF["pf03"]["chains"]
    pos = np.flatnonzero(view.missing_mask("y_mar"))
    for i in range(3):
        assert _hex(s.imputed[i]["y_mar"]) == _ref_hex(ref[i]["values"]["y"])
        assert (pos + 1).tolist() == ref[i]["values"]["y.rows"]
        assert ref[i]["method"]["y"] == "pmm"
    assert s.manifest["streams"] == [1, 2, 3]


def test_M04_pf03_invariants_observed_preserved_donors_distinct_chains_same_seed_replay(tmp_path):
    ds, view, rec, plan = pf03()
    s1 = _run(plan, view, tmp_path / "a")
    s2 = _run(plan, view, tmp_path / "b")
    obs = view.state("y_mar") == CellState.OBSERVED
    y = view.values["y_mar"].to_numpy()
    donors = set(y[obs].tolist())
    comp = s1.completed_all()
    for i, df in enumerate(comp):
        assert np.array_equal(df["y_mar"].to_numpy()[obs], y[obs])                 # observed cells unchanged
        assert np.array_equal(df["x"].to_numpy(), view.values["x"].to_numpy())
        assert not df["y_mar"].isna().any()
        assert set(df["y_mar"].to_numpy()[~obs].tolist()) <= donors                 # donor membership
        assert list(df.index) == list(view.row_ids)                                 # row identities and order
        assert df.equals(s2.completed(i + 1))                                       # exact replay
    assert not np.array_equal(comp[0]["y_mar"], comp[1]["y_mar"])                   # distinct chains
    trace = s1.chains[0]["trace"]["y_mar"]
    assert len(trace["mean"]) == 3 and trace["n"] == [int((~obs).sum())] * 3
    assert np.isclose(trace["mean"][-1], s1.imputed[0]["y_mar"].mean(), rtol=1e-12)


# ---- V15-PF04: categorical ---------------------------------------------------------------------------------------------

PF04_MEASURES = {"grp": Measure.NOMINAL, "b": Measure.BINARY, "c": Measure.NOMINAL, "o": Measure.ORDINAL}


def pf04(reverse: bool = False):
    ds = _ds(FIX / "V15-PF04" / "pf04_categorical.csv", PF04_MEASURES)
    if reverse:
        ds.set_variable_field("o", "category_order", [4.0, 3.0, 2.0, 1.0])
    view = freeze_view(ds, ["x", "grp", "b", "c", "o", "z"])
    rec = recommend(view, ["b", "c", "o", "z"], auxiliaries=["x", "grp"], seed=4404, maxit=3)
    return ds, view, rec, rec.plan.with_m(2, recommended=rec.plan.m)


def test_M04_pf04_logreg_polyreg_polr_pmm_native_replay_and_level_membership(tmp_path):
    ds, view, rec, plan = pf04()
    assert [(t.name, t.method) for t in plan.targets] == [("b", "logreg"), ("c", "polyreg"), ("o", "polr"),
                                                          ("z", "pmm")]
    assert set(plan.target("b").predictors) == {"x", "grp", "c", "o", "z"}
    s = _run(plan, view, tmp_path)
    assert s.is_complete
    for i, ch in enumerate(REF["pf04"]["chains"]):
        for n in ("b", "c", "o"):
            assert (s.imputed[i][n] + 1).tolist() == ch["values"][n], (i, n)
        assert _hex(s.imputed[i]["z"]) == _ref_hex(ch["values"]["z"])
        df = s.completed(i + 1)
        for n in ("b", "c", "o"):
            assert set(df[n].dropna().tolist()) <= set(view.var(n).levels)            # level membership
        cat = s.completed(i + 1, categorical=True)
        assert cat["o"].cat.ordered and list(cat["o"].cat.categories) == list(view.var("o").levels)


def test_M04_pf04_changed_level_order_reproduces_native_and_old_plan_is_stale(tmp_path):
    ds0, view0, _, plan0 = pf04()
    ds, view, rec, plan = pf04(reverse=True)
    assert view.view_hash != view0.view_hash and list(view.var("o").levels) == [4.0, 3.0, 2.0, 1.0]
    with pytest.raises(MIRefusal) as e:
        assess(plan0, view)
    assert e.value.capability_id == "mi.plan.view_mismatch"
    with pytest.raises(MIRefusal) as e:
        view0.verify_current(ds)
    assert e.value.capability_id == "mi.view.stale"
    s = _run(plan, view, tmp_path)
    ch = REF["pf04_reversed"]["chains"][0]
    assert (s.imputed[0]["o"] + 1).tolist() == ch["values"]["o"]
    assert _hex(s.imputed[0]["z"]) == _ref_hex(ch["values"]["z"])


def test_M04_pf04_adverse_separation_and_sparse_flags():
    ds = _ds(FIX / "V15-PF04" / "pf04_adverse.csv", {"b": Measure.BINARY, "c": Measure.NOMINAL})
    view = freeze_view(ds, ["x", "b", "c"])
    rec = recommend(view, ["b", "c"], auxiliaries=["x"])
    ids = {(f.capability_id, f.variable) for f in rec.flags}
    assert ("mi.plan.separation", "b") in ids
    assert ("mi.plan.sparse_category", "c") in ids
    sev = {f.capability_id: f.severity for f in rec.flags}
    assert sev["mi.plan.separation"] == "warning" and sev["mi.plan.sparse_category"] == "warning"


# ---- V15-PF05: passive, structural -------------------------------------------------------------------------------------

def pf05(path: str = "pf05_passive.csv"):
    ds = _ds(FIX / "V15-PF05" / path, {"sex": Measure.BINARY}, drop=("id", "site", "wt"))
    spec = MissingSpec.make(rules=[StructuralRule("preg", "sex", "==", 1)])
    view = freeze_view(ds, ["sex", "w", "h", "bmi", "x", "z", "xz", "y", "preg"], spec)
    passives = {"bmi": Expr.var("w") / Expr.var("h") ** 2, "xz": Expr.var("x") * Expr.var("z")}
    rec = recommend(view, ["w", "h", "z", "preg"], auxiliaries=["sex", "x", "y"], passives=passives, seed=5505,
                    maxit=4)
    return ds, view, rec, rec.plan.with_m(2, recommended=rec.plan.m)


def test_M04_pf05_passive_and_structural_native_replay(tmp_path):
    ds, view, rec, plan = pf05()
    assert set(plan.target("w").predictors) == {"sex", "h", "x", "z", "xz", "y"}
    assert set(plan.target("z").predictors) == {"sex", "w", "h", "bmi", "x", "y"}
    assert set(plan.target("preg").predictors) == {"w", "h", "bmi", "x", "z", "xz", "y"}    # sex constant: left out
    assert any(k == "predictor:preg:sex" for k, _ in plan.rationale)                       # ...with a rationale
    assert plan.visit_sequence() == ["w", "h", "bmi", "z", "xz", "preg"]
    s = _run(plan, view, tmp_path)
    assert s.is_complete, s.manifest["status_reason"]
    for i, ch in enumerate(REF["pf05"]["chains"]):
        for n in ("w", "h", "bmi", "z", "xz", "preg"):
            assert _hex(s.imputed[i][n]) == _ref_hex(ch["values"][n]), (i, n)
        df = s.completed(i + 1)
        rel = df["w"] / df["h"] ** 2
        assert np.allclose(df["bmi"], rel, rtol=1e-12, atol=1e-12)
        assert np.allclose(df["xz"], df["x"] * df["z"], rtol=1e-12, atol=1e-12)
        struct = view.state("preg") == CellState.STRUCTURAL
        assert df["preg"].isna().to_numpy()[struct].all()                                   # never imputed
        assert not df["preg"].isna().to_numpy()[~struct].any()


def test_M04_pf05_adverse_cycle_inconsistent_keys_and_predictor_source():
    ds, view, rec, plan = pf05()
    cyc = plan.with_changes(passives=plan.passives + ())
    from statexplore.mi.plan import PassiveSpec

    bad = plan.with_changes(passives=(PassiveSpec("bmi", (Expr.var("xz") * 2).node),
                                      PassiveSpec("xz", (Expr.var("bmi") + Expr.var("x")).node)))
    with pytest.raises(MIRefusal) as e:
        assess(bad, view)
    assert e.value.capability_id == "mi.plan.passive_cycle"
    w = plan.target("w")
    circ = plan.with_changes(targets=tuple(TargetSpec(t.name, t.method, t.predictors + ("bmi",), t.donors)
                                           if t.name == "w" else t for t in plan.targets))
    with pytest.raises(MIRefusal) as e:
        assess(circ, view)
    assert e.value.capability_id == "mi.plan.passive_predicts_source"
    assert w.predictors and cyc.plan_id == plan.plan_id
    ds2, view2, _, _ = (None, None, None, None)
    ds2 = _ds(FIX / "V15-PF05" / "pf05_adverse.csv", {"sex": Measure.BINARY})
    ds2.var("id").role = ds2.var("id").role.__class__("id")
    ds2.var("site").role = ds2.var("site").role.__class__("cluster")
    spec = MissingSpec.make(rules=[StructuralRule("preg", "sex", "==", 1)])
    v2 = freeze_view(ds2, ["id", "site", "wt", "sex", "w", "h", "bmi", "x", "z", "xz", "y", "preg"], spec,
                     design_keys={"wt": "weight"})
    passives = {"bmi": Expr.var("w") / Expr.var("h") ** 2, "xz": Expr.var("x") * Expr.var("z")}
    with pytest.raises(MIRefusal) as e:
        recommend(v2, ["w", "h", "z"], auxiliaries=["sex", "x", "y"], passives=passives)
    assert e.value.capability_id == "mi.plan.passive_inconsistent"
    for key in ("id", "site", "wt"):
        with pytest.raises(MIRefusal) as e:
            recommend(v2, [key, "w"], auxiliaries=["x"])
        assert e.value.capability_id == "mi.plan.role_key_target"
    rec2 = recommend(v2, ["w", "h"], auxiliaries=["id", "site", "x"])
    ids = {(f.capability_id, f.variable) for f in rec2.flags}
    assert ("mi.plan.missing_key", "site") in ids and ("mi.plan.missing_key", "id") in ids
    assert ("mi.plan.single_level_fcs", "site") in ids                        # clustered data: single-level FCS
    assert all("id" not in t.predictors and "site" not in t.predictors for t in rec2.plan.targets)


# ---- V15-PF13: streams, extension, cancel, journal ---------------------------------------------------------------------

def pf13(m: int = 5):
    ds = _ds(FIX / "V15-PF13" / "pf13_mc.csv", {})
    view = freeze_view(ds, ["x", "y"])
    rec = recommend(view, ["y"], auxiliaries=["x"], seed=1313, maxit=5)
    return ds, view, rec.plan.with_m(m, recommended=rec.plan.m)


def test_M05_pf13_extension_uses_new_independent_streams_and_keeps_parent(tmp_path):
    ds, view, plan = pf13()
    base = _run(plan, view, tmp_path / "a")
    ref = REF["pf13"]["chains"]
    for i in range(5):
        assert _hex(base.imputed[i]["y"]) == _ref_hex(ref[i]["values"]["y"])
    ext = engine.extend(base, view, 3, tmp_path / "b")
    assert ext.m == 8 and ext.is_complete and ext.manifest["streams"] == [1, 2, 3, 4, 5, 6, 7, 8]
    for i in range(8):
        assert _hex(ext.imputed[i]["y"]) == _ref_hex(ref[i]["values"]["y"])
    for i in range(1, 6):
        assert ext.completed(i).equals(base.completed(i))
    lin = ext.manifest["lineage"]
    assert lin["parent_set_id"] == base.set_id and lin["parent_manifest_sha256"] == base.manifest_sha256
    assert lin["new_streams"] == [6, 7, 8] and lin["parent_streams"] == [1, 2, 3, 4, 5]
    assert ext.set_id != base.set_id
    with pytest.raises(MIRefusal):                                           # never reuse a stream
        engine.run(engine.plan_from_manifest(base.manifest), view, tmp_path / "c", streams=[5, 9], base=base)


def test_M07_cancel_yields_explicitly_incomplete_set_not_poolable(tmp_path):
    ds, view, plan = pf13()
    cancel = threading.Event()

    def progress(info):
        if info["done"] == 2:
            cancel.set()

    s = _run(plan, view, tmp_path, cancel=cancel, progress=progress)
    assert s.status == "incomplete" and not s.is_complete and not s.eligible_for_pooling
    assert s.m == 2 and s.manifest["m_planned"] == 5 and s.manifest["engine"]["cancelled"]
    with pytest.raises(MIRefusal) as e:
        s.require_poolable()
    assert e.value.capability_id == "mi.store.incomplete"
    back = store.from_bytes(s.to_bytes(), s.manifest_sha256)
    assert back.status == "incomplete" and not back.eligible_for_pooling


def test_M07_crash_journal_recovers_as_incomplete(tmp_path):
    ds, view, plan = pf13(4)
    journal = tmp_path / "run.journal"

    def progress(info):
        if info["done"] == 2:
            raise KeyboardInterrupt("simulated crash")

    with pytest.raises(KeyboardInterrupt):
        _run(plan, view, tmp_path, progress=progress, journal=journal)
    # the journal is written after the progress call of a chain: it holds the chains committed before the crash
    rec = engine.recover_journal(journal)
    assert rec.status == "incomplete" and not rec.eligible_for_pooling and rec.m in (1, 2)
    assert rec.manifest["m_planned"] == 4


def test_M04_generated_r_code_parses(tmp_path):
    for maker in (pf03, pf04, pf05):
        ds, view, rec, plan = maker()
        code = engine.setup_script(plan, view, (tmp_path / "d").as_posix()) + engine.CHAIN_FUNCTION + \
            engine.chain_call(plan, 1) + engine.reproduction_script(plan, view, "x", [1, 2])
        f = tmp_path / "s.R"
        f.write_text(code, encoding="utf-8")
        from statexplore.rbridge.locate import find_rscript

        r = subprocess.run([str(find_rscript()), "--vanilla", "-e", f"invisible(parse(file = {json.dumps(f.as_posix())}))"],
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr


def test_M07_mice_predictor_removal_is_surfaced_and_needs_explicit_review(tmp_path):
    raw = pd.read_csv(FIX / "V15-PF13" / "pf13_mc.csv")
    raw["x2"] = raw["x"] * 0.5 + 1.0                                      # exactly collinear with x
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.CONTINUOUS) for i, c in enumerate(raw.columns)]
    ds = Dataset(raw, metas, SourceInfo(path="c.csv", format="csv"))
    view = freeze_view(ds, ["x", "x2", "y"])
    rec = recommend(view, ["y"], auxiliaries=["x", "x2"], seed=3, maxit=2)
    assert any(f.capability_id == "mi.plan.collinearity" for f in rec.flags)       # flagged before the run
    s = engine.run(rec.plan.with_m(2), view, tmp_path)
    assert s.status == "needs_review" and not s.eligible_for_pooling and s.manifest["review"]["required"]
    assert s.chains[0]["predictors_removed"] == {"y": ["x2"]} and s.chains[0]["logged_events"]
    with pytest.raises(MIRefusal) as e:
        s.require_poolable()
    assert e.value.capability_id == "mi.store.incomplete"
    ok = store.acknowledge_review(s, "x2 is a linear transform of x; removal reviewed")
    assert ok.status == "complete" and ok.eligible_for_pooling and ok.manifest_sha256 != s.manifest_sha256
    assert ok.manifest["review"]["events"] == s.manifest["review"]["events"]
    assert store.from_bytes(ok.to_bytes(), ok.manifest_sha256).eligible_for_pooling


def test_M06_reproduction_script_replays_the_set_in_plain_rscript(tmp_path):
    ds, view, rec, plan = pf03()
    s = _run(plan, view, tmp_path)
    d = tmp_path / "repro"
    d.mkdir()
    data, where = engine.data_files(plan, view)
    (d / "data.csv").write_bytes(data)
    (d / "where.csv").write_bytes(where)
    assert s.manifest["inputs"]["data.csv"] == __import__("hashlib").sha256(data).hexdigest()
    assert str(tmp_path.as_posix()) not in json.dumps(s.manifest)                   # no local path in the manifest
    assert s.manifest["inputs"]["setup_script"] == engine.setup_script(plan, view, engine.DATA_DIR_PLACEHOLDER)
    out = (d / "out.json").as_posix()
    code = engine.reproduction_script(plan, view, d.as_posix(), s.manifest["streams"]) + \
        f"jsonlite::write_json(lapply(sx_chains, function(c) c$values), {json.dumps(out)})\n"
    (d / "repro.R").write_text(code, encoding="utf-8")
    from statexplore.rbridge.locate import find_rscript, r_library

    lib = str(r_library()).replace("\\", "/")
    r = subprocess.run([str(find_rscript()), "--vanilla", "-e",
                        f".libPaths({json.dumps(lib)}); source({json.dumps((d / 'repro.R').as_posix())})"],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    got = json.loads(Path(out).read_text())
    alias = view.var("y_mar").alias
    for i, g in enumerate(got):
        assert [float.fromhex(x) for x in g[alias]] == s.imputed[i]["y_mar"].tolist()


def test_M07_run_discarded_when_project_context_or_view_changed(tmp_path):
    from statexplore.core.derive import FilterSpec

    ds, view, plan = pf13(2)
    with pytest.raises(MIRefusal) as e:
        _run(plan, view, tmp_path / "a", is_current=lambda: False)               # project switched during the run
    assert e.value.capability_id == "mi.engine.stale_context"
    ds.add_filter(FilterSpec("x", ">", -5.0))
    with pytest.raises(MIRefusal) as e:
        _run(plan, view, tmp_path / "b", ds=ds)                                  # data view changed before the run
    assert e.value.capability_id == "mi.view.stale"
