"""W1.01 PROVISIONAL remainder (SX-REV4-W0W1-02 track 2): registry parity across surfaces, forward-compatible result
reading, typed records persisted alongside results, stale-export and worksheet-collision negative controls.

Evidence label: PROVISIONAL_W0_DEPENDENCY -- unaccepted W0 baseline; cannot satisfy a formal W1 gate.
Oracles: SciPy for numbers; hand-built records / raw SQLite / raw JSON for persistence; openpyxl for workbooks. Never the
application's own output as the expected value.
"""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.builders import BY_KEY, SPECS
from statexplore.analysis.framework import AnalysisInputError, run_analysis
from statexplore.core import registry as reg
from statexplore.core import typed_result as tr
from statexplore.core.importers import import_file
from statexplore.core.project import Project, ProjectError
from statexplore.export.bundle import INVENTORY
from statexplore.core.schema import SCHEMA_VERSION, AnalysisResult, EngineInfo, ResultSchemaError, Status, Table

REL = 1e-9
T_KEYS = ("t_one_sample", "t_independent", "t_welch", "t_paired")


def load(tmp_path, df, name="d.csv"):
    p = tmp_path / name
    df.to_csv(p, index=False)
    return import_file(p)


def plain_result(kind="lm", **kw) -> AnalysisResult:
    return AnalysisResult(kind=kind, title=kw.pop("title", "x"), engine=EngineInfo("R", "R version test"),
                          script="x <- 1\n", inputs={"analysis": kind, "variables": {}, "options": {}}, **kw)


def tree_digest(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


# ================================================================================ result reading (no R)

def test_from_dict_keeps_unknown_top_level_fields():
    d = plain_result().to_dict()
    d["typed_future"] = {"a": [1, 2]}                     # a later version's additive field, same result schema
    r = AnalysisResult.from_dict(d)                       # the first slice raised TypeError here
    assert r.unknown_fields == {"typed_future": {"a": [1, 2]}}
    assert r.to_dict() == d                               # written back unchanged (not dropped, not reordered away)
    assert json.loads(json.dumps(r.to_dict())) == d


def test_from_dict_known_fields_win_and_plain_results_unchanged():
    base = plain_result()
    assert base.to_dict() == AnalysisResult.from_dict(base.to_dict()).to_dict()
    assert "typed_future" not in base.to_dict() and base.unknown_fields == {}
    r = AnalysisResult.from_dict(base.to_dict())
    r.title = "changed"                                   # an edited known field is never overridden by the extras
    assert r.to_dict()["title"] == "changed"


@pytest.mark.parametrize("mutate, match", [
    (lambda d: d.update(schema_version=SCHEMA_VERSION + 1), "newer"),
    (lambda d: d.update(schema_version="1"), "invalid result schema"),
    (lambda d: d.pop("status"), "malformed"),
    (lambda d: d.update(status="exploded"), "malformed"),
    (lambda d: d["tables"].append({"name": "t", "columns": [], "rows": [], "colour": "red"}), "malformed"),
])
def test_from_dict_refuses_newer_or_malformed(mutate, match):
    d = plain_result().to_dict()
    mutate(d)
    with pytest.raises(ResultSchemaError, match=match):
        AnalysisResult.from_dict(d)


def _project(tmp_path) -> Project:
    ds = load(tmp_path, pd.DataFrame({"y": [1.0, 2.0, 4.0, 7.0], "g": list("aabb")}))
    return Project(ds)


def _rewrite_result(path: Path, fn) -> None:
    con = sqlite3.connect(path)
    (raw,) = con.execute("SELECT result FROM results WHERE seq = 0").fetchone()
    d = json.loads(raw)
    fn(d)
    con.execute("UPDATE results SET result = ? WHERE seq = 0", (json.dumps(d),))
    con.commit()
    con.close()


def test_project_with_unknown_result_field_opens_and_preserves_it(tmp_path):
    p = _project(tmp_path)
    p.add_result(plain_result())
    f = tmp_path / "p.sxp"
    p.save(f)
    _rewrite_result(f, lambda d: d.update(later_field=[1, "x"]))
    q = Project.open(f)
    assert q.results[0].unknown_fields == {"later_field": [1, "x"]}
    q.save(f)
    con = sqlite3.connect(f)
    (raw,) = con.execute("SELECT result FROM results").fetchone()
    con.close()
    assert json.loads(raw)["later_field"] == [1, "x"]


def test_project_with_newer_result_schema_fails_gracefully_and_is_not_touched(tmp_path):
    p = _project(tmp_path)
    p.add_result(plain_result())
    f = tmp_path / "p.sxp"
    p.save(f)
    _rewrite_result(f, lambda d: d.update(schema_version=SCHEMA_VERSION + 1))
    before = f.read_bytes()
    with pytest.raises(ProjectError, match="newer"):
        Project.open(f)
    assert f.read_bytes() == before


# ================================================================================ registry parity (no R)

def test_amd_destinations_match_every_single_level_surface():
    from statexplore.analysis.comparison import FAMILY_LABELS
    from statexplore.discovery.space import FAMILIES, GLM_FAMILIES

    # alpha.5 REQ-01: the four GLM discovery families open into the alpha.3 GLM analyses; Model Comparison sets keep
    # the original four families (GLM candidates are refused there explicitly, analysis.models.from_candidate)
    assert set(reg.AMD_DESTINATIONS) == set(FAMILIES) and set(FAMILY_LABELS) == set(FAMILIES) - set(GLM_FAMILIES)
    amd = {k for k, c in reg.registry().items() if c.operations["amd"]}
    assert amd == set(reg.AMD_DESTINATIONS.values()) == {"lm", "logistic", "ordinal_reg", "multinom_reg",
                                                         "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma"}
    for fam, key in reg.AMD_DESTINATIONS.items():
        assert reg.amd_destination(fam) == key
    for fam in ("lmm", "glmm", "clmm", "gee", "poisson_mixed", ""):
        with pytest.raises(reg.RegistryError):
            reg.amd_destination(fam)


def test_amd_surfaces_read_the_registry_mapping():
    """No second copy of the AMD -> production mapping in the transfer / full-analysis code (parity by construction)."""
    import inspect

    from statexplore.analysis import models
    from statexplore.discovery import detail

    for mod in (detail, models):
        src = inspect.getsource(mod)
        assert '"multinomial": "multinom_reg"' not in src
        assert '("gaussian", "binomial", "ordinal", "multinomial")' not in src
    assert "amd_destination(run.family)" in inspect.getsource(detail.full_analysis)
    assert "AMD_DESTINATIONS" in inspect.getsource(models.from_candidate)


def test_amd_transfer_refusal_for_longitudinal_families_is_unchanged():
    from types import SimpleNamespace

    from statexplore.analysis.descriptor import TransferError
    from statexplore.analysis.models import from_candidate

    run = SimpleNamespace(family="lmm", settings=SimpleNamespace(required=[], outcome="y", candidates=[], sample="own",
                                                                 treatments=[]))
    with pytest.raises(TransferError, match="Longitudinal"):
        from_candidate(run, {"focal": ["x"], "covariates": [], "kind": "focal", "idx": 1})


def test_plot_and_code_operations_match_the_builders():
    for spec in SPECS:
        ops = reg.capability(spec.key).operations
        assert ops["plot"] is (spec.n_plots > 0), spec.key
        assert ops["ordinary"] is True and ops["code"] is True, spec.key
        assert not ops["diagnostics"], spec.key
        # B2-HIST-D03: prediction exactly where the builder emits a prediction table (AUD2-09; was always False)
        assert ops["prediction"] is (spec.key in reg.PREDICTION_KEYS), spec.key
        assert ops["screening"] is (spec.key in reg.SCREENING_KEYS), spec.key     # Alpha.4 C-04
        from statexplore.analysis.approaches import GROUPS     # B-03: comparison iff a registered approach member
        assert ops["comparison"] is (spec.key in {a.key for g in GROUPS for a in g.members}), spec.key
    assert reg.capability("lm").operations["plot"] and not reg.capability("t_welch").operations["plot"]


def test_nothing_advertised_as_verified_and_legacy_stays_legacy():
    for c in reg.registry().values():
        assert c.feature_status is not reg.FeatureStatus.VERIFIED_SUPPORTED
        if c.production_key in reg.NEW_KEYS:
            assert c.feature_status is reg.FeatureStatus.IMPLEMENTED_UNVERIFIED
        elif c.production_key not in reg.TYPED_EXISTING:
            assert c.feature_status is reg.FeatureStatus.RETAINED_LEGACY


def test_config_id_is_independent_of_registry_metadata_version():
    cap = reg.capability("t_welch")
    assert cap.config_id == "C03:t_welch:cfg2" and reg.REGISTRY_VERSION not in cap.config_id


class FakeSession:
    """Counts fits: a refused configuration must cause zero R work."""

    def __init__(self, tmp):
        self.calls = 0
        self.tmp = tmp

    def new_plot_path(self):
        return self.tmp / "p.png"

    def run(self, *a, **k):
        self.calls += 1
        raise AssertionError("a refused configuration reached the R session")


@pytest.mark.parametrize("key", T_KEYS)
@pytest.mark.parametrize("bad", [{"alternative": "two-sided"}, {"alternative": "sideways"}, {"conf": 0.3},
                                 {"conf": 1.0}, {"conf": 0.9995}, {"conf": float("nan")}, {"mu": float("inf")},
                                 {"mu": float("nan")}])
def test_option_perturbation_refused_by_builder_and_registry_alike(tmp_path, key, bad):
    if "mu" in bad and key != "t_one_sample":
        pytest.skip("mu exists only for the one-sample test")
    df = pd.DataFrame({"y": [1.0, 2.5, 3.0, 4.5, 6.0, 2.0], "g": list("aaabbb"), "z": [2.0, 2.0, 4.0, 4.0, 7.0, 3.5]})
    ds = load(tmp_path, df)
    vars_ = {"t_one_sample": {"dependent": ["y"]}, "t_paired": {"first": ["y"], "second": ["z"]}}.get(
        key, {"dependent": ["y"], "group": ["g"]})
    sess = FakeSession(tmp_path)
    with pytest.raises(AnalysisInputError):
        run_analysis(sess, ds, BY_KEY[key], vars_, bad)
    assert sess.calls == 0
    with pytest.raises(reg.RegistryError):
        reg.configured(key, {**{o.key: o.default for o in BY_KEY[key].options}, **bad})


@pytest.mark.parametrize("key", T_KEYS)
def test_builder_defaults_are_a_declared_registry_configuration(tmp_path, key):
    defaults = {o.key: o.default for o in BY_KEY[key].options}
    assert reg.configured(key, defaults).production_key == key
    for conf in (0.5, 0.999):                             # the builder's own bounds are accepted by both
        assert reg.configured(key, {**defaults, "conf": conf})


def test_code_export_follows_the_registry(tmp_path, monkeypatch):
    from statexplore.export import exporters

    p = _project(tmp_path)
    p.add_result(plain_result("t_welch", title="w"))
    p.add_result(plain_result("describe_custom", title="d"))   # not a registered kind: unchanged legacy path
    caps = dict(reg.registry())
    caps["t_welch"] = dataclasses.replace(caps["t_welch"], operations=reg._ops(ordinary=True))   # code withdrawn
    monkeypatch.setattr(reg, "_REGISTRY", caps)
    out = exporters.export(p, [r.id for r in p.results], tmp_path / "out", {"R"}, include_data=False)
    root = out[-1].parent                                      # the last path is the bundle inventory
    refusal = list(root.rglob("REPRODUCTION_UNAVAILABLE.txt"))
    assert len(refusal) == 2
    texts = {f.parent.name: f.read_text(encoding="utf-8") for f in refusal}
    welch = next(v for k, v in texts.items() if k.startswith("w_"))
    assert "not an available operation for 't_welch' in the capability registry" in welch
    other = next(v for k, v in texts.items() if k.startswith("d_"))
    assert "capability registry" not in other                  # refused for its own (provenance) reason, as before


# ================================================================================ typed records (R)

@pytest.fixture
def data(tmp_path):
    rng = np.random.default_rng(20261130)
    n = 30
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, n), rng.normal(11.5, 3, n)], "g": ["a"] * n + ["b"] * n})
    return df, load(tmp_path, df)


def run(r_session, ds, key, opts=None, **vars_):
    res, art = run_analysis(r_session, ds, BY_KEY[key], {k: [v] for k, v in vars_.items()}, opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res, art


def test_identity_schema_guard(r_session, data):
    df, ds = data
    res, _ = run(r_session, ds, "t_welch", dependent="y", group="g")
    old = AnalysisResult.from_dict(res.to_dict())
    old.values["analysis_provenance"]["identity_schema"] = 3          # v1.3.6 memo-based identity: unverified
    with pytest.raises(tr.TypedResultError, match="identity schema 3"):
        tr.typed_record(old)
    rec, how = tr.resolve(old)
    assert rec is None and "unverified" in how


def test_typed_record_persisted_at_fit_and_verified_on_reopen(r_session, data, tmp_path):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    stored = proj.typed[res.id]
    assert stored["origin"] == "at_fit" and stored["schema"] == tr.TYPED_SCHEMA and stored["result_id"] == res.id
    f = tmp_path / "p.sxp"
    proj.save(f)
    con = sqlite3.connect(f)
    (raw_result,) = con.execute("SELECT result FROM results").fetchone()
    rows = con.execute("SELECT result_id, schema, record FROM typed_results").fetchall()
    con.close()
    assert json.loads(raw_result) == res.to_dict()                    # the result JSON itself is unchanged
    assert "typed" not in json.loads(raw_result) and len(rows) == 1 and rows[0][:2] == (res.id, tr.TYPED_SCHEMA)
    q = Project.open(f)
    rec, how = q.typed_record(q.results[0])
    assert how == "stored" and rec == stored
    a, b = df.y[df.g == "a"].to_numpy(), df.y[df.g == "b"].to_numpy()
    ref = st.ttest_ind(a, b, equal_var=False)                         # independent oracle after the round trip
    h = rec["hypotheses"][0]
    assert h["statistic"]["value"] == pytest.approx(ref.statistic, rel=REL)
    assert h["p_raw"] == pytest.approx(ref.pvalue, rel=REL) and h["distribution"]["df"] == pytest.approx(ref.df, rel=REL)


def test_old_project_is_migrated_on_demand_never_written(r_session, data, tmp_path):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_independent", dependent="y", group="g")
    proj.add_result(res, art)
    f = tmp_path / "old.sxp"
    proj.save(f)
    con = sqlite3.connect(f)                                          # an older file: no typed table at all
    con.execute("DROP TABLE typed_results")
    con.commit()
    con.execute("VACUUM")
    con.close()
    before = f.read_bytes()
    q = Project.open(f)
    assert q.typed == {}
    rec, how = q.typed_record(q.results[0])
    assert how == "migrated" and rec["origin"] == "migrated" and rec["test_id"] == proj.typed[res.id]["test_id"]
    assert f.read_bytes() == before                                   # opening / typing never alters the file
    assert not (_export(q, [res.id], tmp_path / "ex") / "typed_results.json").exists()                 # an older project's export is unchanged


def test_unknown_stored_schema_is_preserved_verbatim_and_refused(r_session, data, tmp_path):
    df, ds = data
    proj = Project(ds)
    res, art = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(res, art)
    future = {**proj.typed[res.id], "schema": "sx-typed-result/9.0", "new_part": {"k": 1}}
    proj.typed[res.id] = future
    f = tmp_path / "p.sxp"
    proj.save(f)
    q = Project.open(f)
    rec, how = q.typed_record(q.results[0])
    assert rec is None and "not readable by this version" in how
    q.save(f)
    assert Project.open(f).typed[res.id] == future                    # never overwritten by a re-derivation


# ---- stale-export negative controls

def _export(proj, ids, parent):
    from statexplore.export import exporters

    out = exporters.export(proj, ids, parent, {"R"}, include_data=False)
    return out[-1].parent


def test_stale_export_controls(r_session, data, tmp_path):
    df, ds = data
    proj = Project(ds)
    r1, a1 = run(r_session, ds, "t_welch", dependent="y", group="g")
    proj.add_result(r1, a1)
    parent = tmp_path / "exports"
    e1 = _export(proj, [r1.id], parent)
    snap1 = tree_digest(e1)
    doc1 = json.loads((e1 / "typed_results.json").read_text(encoding="utf-8"))
    assert doc1["result_ids"] == [r1.id] and doc1["records"][0] == proj.typed[r1.id]

    r2, a2 = run(r_session, ds, "t_independent", dependent="y", group="g")
    proj.add_result(r2, a2)
    e2 = _export(proj, [r2.id], parent)                               # same parent folder, other selection
    assert e2 != e1 and tree_digest(e1) == snap1                      # the earlier export is untouched, not reused
    doc2 = json.loads((e2 / "typed_results.json").read_text(encoding="utf-8"))
    assert doc2["result_ids"] == [r2.id]                              # nothing of r1 leaks into r2's export

    # (a) an edited number in a stored record
    good = copy.deepcopy(proj.typed[r1.id])
    proj.typed[r1.id]["hypotheses"][0]["estimate"] += 1e-6
    e3 = _export(proj, [r1.id, r2.id], parent)
    doc3 = json.loads((e3 / "typed_results.json").read_text(encoding="utf-8"))
    assert doc3["result_ids"] == [r2.id]
    notes = json.loads((e3 / INVENTORY).read_text(encoding="utf-8"))["notes"]
    assert any(r1.id in n and "differs from its result" in n for n in notes)
    # (b) r2's record filed under r1 (copied record)
    proj.typed[r1.id] = {**copy.deepcopy(proj.typed[r2.id])}
    with pytest.raises(tr.TypedResultError, match="another result"):
        tr.verify_stored(proj.typed[r1.id], r1)
    # (c) a stale record: right result id and kind, but the test ID of another request (conf 0.9)
    r1b = AnalysisResult.from_dict(r1.to_dict())
    r1b.inputs["options"]["conf"] = 0.9
    stale = copy.deepcopy(good)
    stale["test_id"] = tr.test_identity(r1b, good["config_id"])
    with pytest.raises(tr.TypedResultError, match="stale"):
        tr.verify_stored(stale, r1)
    # (d) a derived (unpersisted) record is never accepted as stored
    with pytest.raises(tr.TypedResultError, match="origin"):
        tr.verify_stored({**good, "origin": "derived"}, r1)
    proj.typed[r1.id] = good
    assert tr.verify_stored(good, r1) == good      # verified: same facts; descriptions from the current registry


# ---- worksheet-collision negative controls

def test_two_worksheets_same_shape_never_share_a_test_identity(r_session, tmp_path):
    rng = np.random.default_rng(7)
    n = 25
    s1 = pd.DataFrame({"y": rng.normal(5, 1, 2 * n), "g": ["a"] * n + ["b"] * n})
    s2 = s1.copy()
    s2.loc[3, "y"] += 0.5                                             # same n, same names, one value differs
    book = tmp_path / "book.xlsx"
    with pd.ExcelWriter(book, engine="openpyxl") as xw:
        s1.to_excel(xw, sheet_name="S1", index=False)
        s2.to_excel(xw, sheet_name="S2", index=False)
        s1.to_excel(xw, sheet_name="S3", index=False)                 # identical values to S1, another sheet
    recs = {}
    for sheet, frame in (("S1", s1), ("S2", s2), ("S3", s1)):
        ds = import_file(book, sheet=sheet)
        res, _ = run(r_session, ds, "t_welch", dependent="y", group="g")
        rec = tr.typed_record(res)
        a, b = frame.y[frame.g == "a"], frame.y[frame.g == "b"]
        assert rec["hypotheses"][0]["statistic"]["value"] == pytest.approx(st.ttest_ind(a, b, equal_var=False).statistic, rel=REL)
        recs[sheet] = (rec, res)
    ids = {k: v[0]["test_id"] for k, v in recs.items()}
    assert len(set(ids.values())) == 3                                # same workbook file, three distinct test IDs
    assert len({v[0]["source"]["content_id"] for v in recs.values()}) == 3
    assert recs["S1"][0]["hypotheses"][0]["estimate"] == recs["S3"][0]["hypotheses"][0]["estimate"]
    with pytest.raises(tr.TypedResultError):                         # S1's record never verifies against S3's result
        tr.verify_stored({**recs["S1"][0], "origin": "at_fit", "result_id": recs["S3"][1].id}, recs["S3"][1])


def test_xlsx_sheet_name_collisions_lose_no_table(tmp_path):
    from openpyxl import load_workbook

    from statexplore.export.exporters import write_xlsx

    long = "Estimated marginal means and contrasts"
    results = []
    for i in range(2):
        r = plain_result("lm", title=f"r{i}")
        r.id = "abcdefabcdef"[: 11] + str(i)                          # ids differ only in the last character
        r.tables = [Table(f"{long} {k}", ["v"], [[100 * i + k]]) for k in range(12)] + \
                   [Table(f"{long.upper()} 0", ["v"], [[-1 - i]])]   # differs only by case after truncation
        results.append(r)
    path = tmp_path / "r.xlsx"
    write_xlsx(results, path, {"Index": pd.DataFrame({"v": [1]})})   # an extra sheet named like the built-in index
    wb = load_workbook(path, read_only=True)
    names = wb.sheetnames
    assert len(names) == len({n.lower() for n in names}) and all(len(n) <= 31 for n in names)
    assert len(names) == 1 + 2 * (1 + 13 + 1) + 1
    got = sorted(ws.cell(2, 1).value for ws in (wb[n] for n in names) if ws.cell(1, 1).value == "v")
    want = sorted([100 * i + k for i in range(2) for k in range(12)] + [-1, -2] + [1])
    assert got == want                                                # every table's value is present exactly once
