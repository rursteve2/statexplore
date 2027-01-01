"""StatExplore v1.4.0-alpha.1 (Milestone 0 corrective baseline): tests per audit finding AUD136-01 ... AUD136-04.

Oracles are independent of the code under test: values computed here from the imported frames with numpy, direct R
calls (stats::t.test on the exact CSV the worker read), a separate log-domain BH / Holm, hand-built records, controlled
fake workers for the reuse / failure paths, controlled contracts for the acceptance runner, and fresh Rscript runs of
FRESHLY exported reproduction scripts (never the archived v1.3.6 scripts). Run on v1.3.6 (9dc11b3) the finding tests
fail (red evidence in docs/v1.4.0-alpha.1/evidence); on this build they pass.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from statexplore.core.importers import import_file

ROOT = Path(__file__).resolve().parents[1]
FX4 = Path(__file__).parent / "fixtures" / "v134"
FX5 = Path(__file__).parent / "fixtures" / "v135"
FX6 = Path(__file__).parent / "fixtures" / "v136"
FXS = Path(__file__).parent / "fixtures" / "v160" / "OWN160_14_sanitized"   # SX-ACC-1.6.0-1 (OWN-160-14)
KIT = ROOT / "packaging" / "acceptance_kit"


def run_r(cwd: Path, script: str, timeout: int = 1800) -> subprocess.CompletedProcess:
    from statexplore.rbridge.locate import find_rscript

    lib = ROOT / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")
    return subprocess.run([str(find_rscript()), "--vanilla", script], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)


def _scores(tmp_path: Path, name: str = "scores.csv", values=range(1, 21)) -> Path:
    f = tmp_path / name
    f.write_bytes(("score\n" + "\n".join(map(str, values)) + "\n").encode())
    return f


def _probe_pair(tmp_path: Path):
    """The auditor's controlled probe: same content and nominal holdout (25 %, seed 1); b carries the realized mask of
    seed 2 (simulating, e.g., another numpy permutation). Training means 10.2 vs 10.8."""
    from statexplore.core.dataset import HoldoutSpec

    f = _scores(tmp_path)
    a, b, other = import_file(f), import_file(f), import_file(f)
    a.set_holdout(HoldoutSpec(0.25, 1))
    b.set_holdout(HoldoutSpec(0.25, 1))
    other.set_holdout(HoldoutSpec(0.25, 2))
    b._holdout_mask = other._holdout_mask.copy()
    return a, b


class _Worker:
    """Controlled worker: records calls; `fail_on` makes a step whose code contains the marker raise."""

    def __init__(self):
        self.alive, self.generation, self.calls, self.fail_on = True, 1, [], None

    def run(self, body, **kw):
        if self.fail_on and self.fail_on in body:
            raise RuntimeError("controlled failure")
        self.calls.append(body)
        return SimpleNamespace(versions={"r_version": "CONTROL", "packages": {}}, warnings=[], elapsed=0.0,
                               result={"n_used": 15, "n_excluded": 0, "tables": []})

    def request(self, *a, **k):
        return SimpleNamespace(result={"r_version": "CONTROL", "packages": {}})


# ==== AUD136-01: realized analysis-view identity ==========================================================================

def test_aud136_01_probe_same_nominal_spec_different_realized_mask_both_orders(tmp_path):
    from statexplore.analysis.session import RSession
    from statexplore.core.identity import content_id, view_id

    a, b = _probe_pair(tmp_path)
    assert content_id(a) == content_id(b) and a.holdout.to_dict() == b.holdout.to_dict()
    assert a.analysis_frame()["score"].mean() == pytest.approx(10.2) and b.analysis_frame()["score"].mean() == pytest.approx(10.8)
    ab = (view_id(a), view_id(b))
    ba = (view_id(b), view_id(a))
    assert ab[0] != ab[1] and (ba[1], ba[0]) == ab
    assert RSession._metadata_signature(a) != RSession._metadata_signature(b)
    assert RSession._data_signature_of(a) != RSession._data_signature_of(b)


def test_aud136_01_realized_state_is_never_memoized_across_objects(tmp_path):
    """Replacing a dataset's realized mask (same nominal spec) changes its identity immediately: there is no memo keyed
    by content + nominal specification."""
    from statexplore.core.identity import view_id

    a, b = _probe_pair(tmp_path)
    before = view_id(a)
    a._holdout_mask = b._holdout_mask.copy()
    assert view_id(a) != before and view_id(a) == view_id(b)


def test_aud136_01_worker_reload_on_other_realized_view_and_reuse_on_same(tmp_path):
    from statexplore.analysis.session import RSession

    a, b = _probe_pair(tmp_path)
    w = _Worker()
    s = RSession(w, tmp_path / "s")
    s.ensure_data(a)
    first = (len(w.calls), (tmp_path / "s" / "data.csv").read_bytes())
    s.ensure_data(a)
    assert len(w.calls) == first[0]                       # proven identical view: reused
    s.ensure_data(b)
    assert len(w.calls) == first[0] + 2 and (tmp_path / "s" / "data.csv").read_bytes() != first[1]
    lab = pd.read_csv(tmp_path / "s" / "data.csv")["sx_split"]
    assert (lab == b.holdout_labels().reset_index(drop=True)).all()
    s.ensure_data(a)                                      # and back
    assert len(w.calls) == first[0] + 4
    w.generation = 7                                      # worker restarted: reload even for the same view
    s.ensure_data(a)
    assert len(w.calls) == first[0] + 6


@pytest.mark.parametrize("step, marker", [("read", "read.csv"), ("prepare", "dat <-")])
def test_aud136_01_failed_read_or_prepare_leaves_no_signature(tmp_path, step, marker):
    from statexplore.analysis.session import RSession

    a, b = _probe_pair(tmp_path)
    w = _Worker()
    s = RSession(w, tmp_path / "s")
    s.ensure_data(a)
    w.fail_on = marker
    with pytest.raises(RuntimeError):
        s.ensure_data(b)
    assert s.bound is None and s._signature is None
    if step == "read":
        assert s._data_signature is None and s._input_sha256 == ""
    w.fail_on = None
    n = len(w.calls)
    s.ensure_data(a)                    # v1.3.6 returned early here (old prepare signature still matched a)
    assert len(w.calls) > n and s.bound["view_id"]


def test_aud136_01_provenance_is_bound_to_the_synchronized_state(tmp_path):
    from statexplore.analysis.session import RSession
    from statexplore.core.identity import view_id

    a, b = _probe_pair(tmp_path)
    s = RSession(_Worker(), tmp_path / "s")
    with pytest.raises(RuntimeError):
        s.provenance(a, "x")            # nothing synchronized yet
    s.ensure_data(a)
    p = s.provenance(a, "body")
    assert p["view_id"] == view_id(a) and p["identity_schema"] == 4 and len(p["input_sha256"]) == 64
    assert p["input_sha256"] == hashlib.sha256((tmp_path / "s" / "data.csv").read_bytes()).hexdigest()
    with pytest.raises(RuntimeError):
        s.provenance(b, "body")         # v1.3.6 recorded the live view b against a's worker input


def test_aud136_01_equivalent_reimport_same_identity_and_every_view_change_differs(tmp_path):
    from statexplore.core.dataset import HoldoutSpec
    from statexplore.core.derive import DerivedSpec, FilterSpec
    from statexplore.core.identity import content_id, view_id

    f = _scores(tmp_path)

    def mk():
        d = import_file(f)
        d.set_holdout(HoldoutSpec(0.25, 1))
        return d
    a, a2 = mk(), mk()
    assert view_id(a) == view_id(a2) == view_id(a)
    flt, der, cod, hol, nul = mk(), mk(), mk(), mk(), mk()
    flt.add_filter(FilterSpec("score", ">", 2))
    der.add_derived(DerivedSpec(name="sq", op="square", sources=["score"]))
    cod.set_variable_field("score", "measure", "ordinal")
    hol.set_holdout(HoldoutSpec(0.25, 3))
    nul.set_holdout(None)
    ids = [view_id(x) for x in (a, flt, der, cod, hol, nul)]
    assert len(set(ids)) == len(ids)
    rev = import_file(_scores(tmp_path, "rev.csv", range(20, 0, -1)))
    assert content_id(rev) != content_id(a)
    miss = import_file(_scores(tmp_path, "miss.csv", [*range(1, 20), ""]))
    assert content_id(miss) != content_id(import_file(_scores(tmp_path, "zero.csv", [*range(1, 20), 0])))
    # effective coding: the same values and metadata give the same levels; a category order change differs
    c1 = import_file(_scores(tmp_path, "cat.csv", [1, 2, 3] * 5))
    c1.set_variable_field("score", "measure", "nominal")
    c2 = import_file(_scores(tmp_path, "cat.csv", [1, 2, 3] * 5))
    c2.set_variable_field("score", "measure", "nominal")
    assert view_id(c1) == view_id(c2)
    c2.set_variable_field("score", "category_order", [3.0, 1.0, 2.0])
    assert view_id(c1) != view_id(c2)


def test_aud136_01_raw_values_are_immutable_or_reidentified(tmp_path):
    """The raw-frame immutability is ENFORCED: numpy-backed edits raise; storage replaced by pandas (e.g. Arrow text)
    changes the guard so the digest is recomputed. v1.3.6 kept a stale cached identity after an in-place edit."""
    from statexplore.core.identity import content_id, values_digest

    f = tmp_path / "mix.csv"
    f.write_bytes(b"num,txt\n1.5,a\n2.5,b\n3.5,c\n")
    d = import_file(f)
    before = content_id(d)
    with pytest.raises(ValueError):
        d.raw.iloc[0, d.raw.columns.get_loc("num")] = 9.0
    with pytest.raises(ValueError):
        d.raw["num"].to_numpy()[0] = 9.0
    assert content_id(d) == before
    try:
        d.raw.loc[0, "txt"] = "z"          # text storage: replaced (Arrow) or refused (object)
        changed = True
    except (ValueError, TypeError):
        changed = False
    if changed:
        assert content_id(d) != before and values_digest(d.raw) == values_digest(d.raw.copy())
    else:
        assert content_id(d) == before
    # an unfrozen frame (not installed in a Dataset) is never cached
    from statexplore.core import identity

    fr = pd.DataFrame({"x": [1.0, 2.0]})
    values_digest(fr)
    assert id(fr) not in identity._VALUES
    fr.iloc[0, 0] = 5.0
    assert values_digest(fr) == values_digest(pd.DataFrame({"x": [5.0, 2.0]}))


def test_aud136_01_save_reopen_and_project_resume_identity(tmp_path):
    from statexplore.core.dataset import HoldoutSpec
    from statexplore.core.identity import view_id
    from statexplore.core.project import Project

    d = import_file(FX5 / "StatExplore_Test55L_LegacyUnderflow.csv")
    d.set_holdout(HoldoutSpec(0.2, 4))
    p = Project(d)
    p.save(tmp_path / "p.sxp")
    q = Project.open(tmp_path / "p.sxp")
    assert view_id(q.dataset) == view_id(d)


def test_aud136_01_schema3_records_are_unverified_everywhere(tmp_path):
    """v1.3.6 (identity schema 3) records were identified through the removed memo: viewable, but no cache, resume,
    rebuild or runnable reproduction; 'New search from this one' starts a schema-4 search."""
    from statexplore.discovery import engine
    from statexplore.discovery.history import context
    from statexplore.discovery.space import SearchSettings

    d = import_file(FX5 / "StatExplore_Test55L_LegacyUnderflow.csv")
    s = dict(outcome="y", candidates=["x1", "x3", "x2"], family="gaussian", strategy="focal", covariate_mode="focal",
             max_predictors=2, workers=1, max_models=None, max_minutes=None)
    old = engine.create_run(d, SearchSettings(**s))
    assert old.identity_schema == 4 and old.compatibility() == ""
    old.identity_schema = 3
    old.status = "partial"
    assert "identity schema 3" in old.compatibility()
    assert context(d, old).state == "unverified"
    assert engine.cache_from(engine.create_run(d, SearchSettings(**s)), [old], d) == {}
    new = engine.restart_from(old, d)
    assert new.identity_schema == 4 and new.parent_id == old.id


def test_aud136_01_console_failed_load_leaves_no_signature(tmp_path):
    from statexplore.rbridge.console import RConsole as ConsoleSession

    a, b = _probe_pair(tmp_path)
    cs = ConsoleSession.__new__(ConsoleSession)
    cs.workdir, cs._ds, cs._loaded_sig = tmp_path, a, None

    class W:
        fail = False

        def request(self, kind, payload, timeout=0):
            if self.fail:
                raise RuntimeError("load failed")
            return SimpleNamespace(result={"rows": 20})
    w = W()
    cs._load_data(w)
    assert cs._loaded_sig == ConsoleSession._signature(a)
    cs._ds, w.fail = b, True
    with pytest.raises(RuntimeError):
        cs._load_data(w)
    assert cs._loaded_sig is None           # v1.3.6 kept a's signature although the worker's data were replaced


def test_aud136_01_identity_cost_is_bounded():
    """No blanket cache disable: the value digest stays cached per frozen revision; the realized part is computed
    directly (< 50 ms per view on 100k rows x 16 variables, warm)."""
    import time

    from statexplore.core.dataset import Dataset, HoldoutSpec, SourceInfo
    from statexplore.core.identity import content_id, values_digest, view_id
    from statexplore.core.variables import Measure, Storage, VariableMeta

    rng = np.random.default_rng(1)
    n = 100_000
    raw = pd.DataFrame({f"x{i}": rng.normal(size=n) for i in range(15)} | {"g": rng.integers(0, 5, n).astype(float)})
    metas = [VariableMeta(name=c, alias=f"v{i + 1:03d}", storage=Storage.NUMERIC,
                          measure=Measure.NOMINAL if c == "g" else Measure.CONTINUOUS) for i, c in enumerate(raw.columns)]
    d = Dataset(raw, metas, SourceInfo(path="x.csv", format="csv"))
    d.set_holdout(HoldoutSpec(0.2, 1))
    values_digest(d.raw)
    t = time.perf_counter()
    for _ in range(10):
        content_id(d)
        view_id(d)
    assert (time.perf_counter() - t) / 10 < 0.05


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(1800)
def test_aud136_01_real_r_t_on_each_realized_view_matches_independent_t_test(r_worker, tmp_path):
    """Real R one-sample t on view a, b, a (same worker): each result equals stats::t.test on the training rows of the
    exact CSV that worker read; the training row ids are the realized mask of that view; the provenance hash is that
    CSV. Retains the historical 9.7 / 10.3 test (test_v136) and adds the controlled 10.2 / 10.8 masks."""
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.analysis.session import RSession

    a, b = _probe_pair(tmp_path)
    sess = RSession(r_worker, tmp_path / "w")
    got = []
    for label, d in (("a", a), ("b", b), ("a2", a)):
        res, _ = run_analysis(sess, d, BY_KEY["t_one_sample"], {"dependent": ["score"]}, {})
        keep = tmp_path / f"{label}.csv"
        shutil.copyfile(tmp_path / "w" / "data.csv", keep)
        t = next(t for t in res.tables if t.name == "One-sample t-test")
        got.append((d, keep, dict(zip(t.columns, t.rows[0])), res.values["analysis_provenance"]))
    code = "for (f in c(" + ", ".join(f'"{k.as_posix()}"' for _, k, _, _ in got) + ")) {\n" \
           "d <- utils::read.csv(f, colClasses = 'character'); x <- as.numeric(d[[1]][d$sx_split == 'train'])   # the data column (internal alias v001)\n" \
           "tt <- stats::t.test(x)\ncat(sprintf('%.15g %.15g %.15g %.15g %.15g %d %s\\n', mean(x), tt$statistic, " \
           "tt$parameter, tt$conf.int[1], tt$conf.int[2], length(x), paste(which(d$sx_split == 'train'), collapse = '|')))}\n"
    (tmp_path / "o.R").write_text(code, encoding="utf-8")
    o = run_r(tmp_path, "o.R")
    assert o.returncode == 0, o.stderr
    ref = [ln.split() for ln in o.stdout.strip().splitlines()]
    for (d, keep, row, prov), rr in zip(got, ref):
        m, t, df, lo, hi, n = map(float, rr[:6])
        assert int(row["n"]) == int(n) == 15 and int(df) == 14
        for k, v in (("mean", m), ("t", t), ("ci_low", lo), ("ci_high", hi)):
            assert float(row[k]) == pytest.approx(v, rel=1e-12, abs=1e-12), k
        assert rr[6] == "|".join(str(i + 1) for i in np.flatnonzero(~d._holdout_mask.to_numpy()))
        assert prov["input_sha256"] == hashlib.sha256(keep.read_bytes()).hexdigest()
    assert [round(float(r[0]), 10) for r in ref] == [10.2, 10.8, 10.2]


# ==== AUD136-02: exact historical identifier verification =================================================================

def _edit(folder: Path, fname: str, fn) -> None:
    df = pd.read_csv(folder / fname, dtype=str, keep_default_na=False)
    fn(df)
    df.to_csv(folder / fname, index=False, lineterminator="\n")


def _replay(folder: Path):
    (folder / "validation_check_results.csv").unlink(missing_ok=True)
    r = run_r(folder, "validation_reproduce.R")
    p = folder / "validation_check_results.csv"
    return r, (pd.read_csv(p, dtype=str, keep_default_na=False) if p.is_file() else None)


EXACT_SPLIT = "split manifest: participant and cluster keys are the exact recorded identities (fit-time unit map)"
EXACT_DRAW = ("bootstrap draw manifest: original participant and cluster keys are the exact recorded identities "
              "(fit-time unit map)")


@pytest.mark.r
def test_aud136_02_unit_map_literal_round_trips_exactly_in_r(tmp_path):
    """The embedded fit-time map keeps text exactly: leading zeros, numeric-looking text, quotes, delimiters, Unicode,
    empty clusters, reused within-cluster ids."""
    from statexplore.discovery.validate import _r_unit_map

    units = ([{"row_id": i, "participant": str(i), "cluster": ""} for i in range(1, 40)] + [
        {"row_id": 50 + i, "participant": repr(("c", c, "id", p)), "cluster": repr(("c", c))}
        for i, (c, p) in enumerate([("Zürich, \"A\"|b", "007"), ("Zürich, \"A\"|b", "7"), ("S2", "007"),
                                    ("S2", "1.0"), ("S2", "1"), ("×", "NA"), ("×", "")])])
    (tmp_path / "m.R").write_text(_r_unit_map(units) + "\nutils::write.csv(sx_unit_map, 'm.csv', row.names = FALSE, "
                                  "fileEncoding = 'UTF-8')\n", encoding="utf-8")
    assert run_r(tmp_path, "m.R").returncode == 0
    got = pd.read_csv(tmp_path / "m.csv", dtype=str, keep_default_na=False, encoding="utf-8")
    assert got.to_dict("records") == [{k: str(v) for k, v in u.items()} for u in units]
    assert "sx_unit_map <- NULL" in _r_unit_map(None)


@pytest.fixture(scope="module")
def fresh55(tmp_path_factory, r_worker):
    """A FRESH export of the corrected application for the audit's 55L configuration (rows target, holdout + 2-fold CV
    + 3 bootstrap draws, seed 7), byte-identical manifests to the audit's archived clean replay inputs."""
    from statexplore.analysis.session import RSession
    from statexplore.discovery import engine
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings

    tmp = tmp_path_factory.mktemp("f55")
    d = import_file(FX5 / "StatExplore_Test55L_LegacyUnderflow.csv")
    run = engine.create_run(d, SearchSettings(outcome="y", candidates=["x1", "x3", "x2"], family="gaussian",
                                              strategy="focal", covariate_mode="focal", max_predictors=2, workers=1,
                                              max_models=None, max_minutes=None))
    engine.execute(run, d)
    v = V.ValidationRunner(RSession(r_worker, tmp / "rs"), d, run, V.ValidationConfig(
        target="rows", modes=["holdout", "cv", "bootstrap"], k=2, B=3, seed=7, max_fits=100_000)).execute()
    files = V.export(v, str(tmp / "export"), ds=d, include_data=True, run=run)
    base = Path(next(f for f in files if Path(f).name == "bundle_inventory.json")).parent
    return SimpleNamespace(base=base, tmp=tmp, v=v)


def _variant(fresh, name, edits):
    t = fresh.tmp / name
    shutil.copytree(fresh.base, t)
    for fname, fn in edits:
        _edit(t, fname, fn)
    return _replay(t)


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(3600)
def test_aud136_02_clean_fresh_export_passes_every_check_including_exact_identity(fresh55):
    r, chk = _variant(fresh55, "clean", [])
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert chk is not None and (chk["status"] != "FAIL").all() and not chk["check"].duplicated().any()
    for c in (EXACT_SPLIT, EXACT_DRAW, "split manifest: participant", "split manifest: cluster",
              "bootstrap draw manifest: original_participant", "bootstrap draw manifest: original_cluster",
              "unit map: one recorded key pair per analysed row, every row in the analysed data",
              "unit map: recorded participant keys identify the analysed participants in R",
              "split manifest: participant keys identify the analysed participants"):
        assert (chk.loc[chk["check"] == c, "status"] == "PASS").all() and (chk["check"] == c).sum() == 1, c
    assert "The complete validation was reproduced" in r.stdout


def _zero(col):
    return lambda df: df.__setitem__(col, ["0" + x for x in df[col]])


ID_TAMPERS = [
    ("relabel_both", [("split_manifest.csv", _zero("participant")), ("bootstrap_draws.csv", _zero("original_participant"))],
     [EXACT_SPLIT, EXACT_DRAW, "split manifest: participant", "bootstrap draw manifest: original_participant"]),
    ("relabel_split_only", [("split_manifest.csv", _zero("participant"))],
     [EXACT_SPLIT, "bootstrap draw manifest: original keys equal the split manifest's keys of the same rows"]),
    ("merge", [("split_manifest.csv", lambda df: df.__setitem__("participant", [df["participant"][1]] + list(df["participant"][1:])))],
     [EXACT_SPLIT, "split manifest: participant keys identify the analysed participants"]),
    ("one_field", [("bootstrap_draws.csv", lambda df: df.__setitem__("original_participant", [" " + df["original_participant"][0]]
                                                                     + list(df["original_participant"][1:])))],
     [EXACT_DRAW]),
    ("numeric_text", [("split_manifest.csv", lambda df: df.__setitem__("participant", [x + ".0" for x in df["participant"]]))],
     [EXACT_SPLIT]),
    ("cluster_filled", [("split_manifest.csv", lambda df: df.__setitem__("cluster", ["NA"] * len(df)))],
     [EXACT_SPLIT, "split manifest: cluster"]),
    ("missing_row", [("split_manifest.csv", lambda df: df.drop(index=3, inplace=True))], ["split manifest: same rows"]),
    ("duplicate_row", [("split_manifest.csv", lambda df: df.loc.__setitem__(len(df), df.iloc[2]))],
     ["split manifest: unique keys (app)"]),
    ("extra_row", [("bootstrap_draws.csv", lambda df: df.loc.__setitem__(len(df), ["1", "99999", "5", "d99999", "", "5", ""]))],
     ["bootstrap draw manifest: same rows"]),
]


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(7200)
@pytest.mark.parametrize("label, edits, need", ID_TAMPERS, ids=[t[0] for t in ID_TAMPERS])
def test_aud136_02_identity_tampers_fail_with_named_checks(fresh55, label, edits, need):
    """v1.3.6 accepted the consistent relabel (all 189 checks passed, exit 0). Now: nonzero exit AND a complete check
    table AND every named identity check FAILs (a crash is not a rejection)."""
    r, chk = _variant(fresh55, f"t_{label}", edits)
    assert r.returncode != 0 and chk is not None and not chk["check"].duplicated().any(), r.stderr[-2000:]
    bad = set(chk.loc[chk["status"] == "FAIL", "check"])
    assert all(n in bad for n in need), (label, sorted(bad))


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(3600)
def test_aud136_02_auditor_archived_relabel_and_merge_manifests_are_rejected(fresh55):
    """The audit's own altered manifests (archived replay_inputs: 12,000 + 18,000 labels prefixed '0'; merged ids) are
    the clean manifests with exactly those edits; transplanted into the fresh export they are rejected by name."""
    base = fresh55.base
    clean_split = pd.read_csv(base / "split_manifest.csv", dtype=str, keep_default_na=False)
    clean_draws = pd.read_csv(base / "bootstrap_draws.csv", dtype=str, keep_default_na=False)
    relabel_split = clean_split.assign(participant="0" + clean_split["participant"])
    relabel_draws = clean_draws.assign(original_participant="0" + clean_draws["original_participant"])
    assert (relabel_split["participant"] != clean_split["participant"]).sum() == 12_000
    assert (relabel_draws["original_participant"] != clean_draws["original_participant"]).sum() == 18_000
    t = fresh55.tmp / "auditor_relabel"
    shutil.copytree(base, t)
    relabel_split.to_csv(t / "split_manifest.csv", index=False, lineterminator="\n")
    relabel_draws.to_csv(t / "bootstrap_draws.csv", index=False, lineterminator="\n")
    r, chk = _replay(t)
    bad = set(chk.loc[chk["status"] == "FAIL", "check"])
    assert r.returncode != 0 and {EXACT_SPLIT, EXACT_DRAW} <= bad


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(3600)
def test_aud136_02_missing_unit_map_fails_closed(fresh55):
    """A script whose fit-time unit map is absent cannot verify exact identity: the manifest identity checks FAIL."""
    t = fresh55.tmp / "no_map"
    shutil.copytree(fresh55.base, t)
    p = t / "validation_reproduce.R"
    s = p.read_text(encoding="utf-8")
    start = s.index("sx_unit_map <- local({")
    end = s.index("\n})", start) + 3
    p.write_text(s[:start] + "sx_unit_map <- NULL" + s[end:], encoding="utf-8")
    # the data checksum guard covers the data file, not the script: the script edit itself is what is tested
    r, chk = _replay(t)
    bad = set(chk.loc[chk["status"] == "FAIL", "check"])
    assert r.returncode != 0 and EXACT_SPLIT in bad and \
        "unit map: one recorded key pair per analysed row, every row in the analysed data" in bad


def _long_ids(tmp_path: Path) -> Path:
    """Synthetic clustered longitudinal data whose ids are hostile text: leading zeros, numeric-looking text,
    Unicode, delimiters, and participant ids REUSED in different clusters (composite identity)."""
    rng = np.random.default_rng(140)
    rows = []
    clusters = ["Zürich|A", "S,2", "007"]
    pids = ["001", "1", "1.0", "Ö x", "a|b"]
    for c in clusters:
        for p in pids:
            u = rng.normal()
            for t in range(4):
                x1, x2 = rng.normal(), rng.normal()
                rows.append({"cl": c, "pid": p, "Time": t, "x1": x1, "x2": x2,
                             "y": 1 + 0.5 * t + 0.8 * x1 * x2 + u + rng.normal(scale=0.5)})
    f = tmp_path / "ids.csv"
    pd.DataFrame(rows).to_csv(f, index=False, encoding="utf-8")
    return f


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(3600)
def test_aud136_02_hostile_text_ids_and_composite_identity_round_trip(r_worker, tmp_path):
    """Clean replay of a participant-in-cluster bootstrap with hostile id text passes (exact identity of composite keys
    with reused within-cluster ids); a consistent relabel of the clusters or of within-cluster ids fails by name."""
    from statexplore.analysis.session import RSession
    from statexplore.discovery import engine
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings

    d = import_file(_long_ids(tmp_path))
    for v in ("cl", "pid"):
        d.set_variable_field(v, "measure", "nominal")
    s = SearchSettings(outcome="y", candidates=["x1", "x2"], required=["Time"], participant="pid", cluster="cl",
                       time="Time", id_policy="local", structure="ri", strategy="focal", max_predictors=3, family="gaussian", workers=1,
                       max_models=None, max_minutes=None, study="longitudinal")
    run = engine.create_run(d, s)
    engine.execute(run, d)
    assert run.status == "complete"
    v = V.ValidationRunner(RSession(r_worker, tmp_path / "rs"), d, run, V.ValidationConfig(
        target="participant", modes=["holdout", "bootstrap"], B=2, seed=3, max_fits=10_000)).execute()
    assert v["status"] in ("complete", "partial"), v.get("problems")
    base = Path(next(f for f in V.export(v, str(tmp_path / "e"), ds=d, include_data=True, run=run)
                     if Path(f).name == "bundle_inventory.json")).parent
    keys = pd.read_csv(base / "split_manifest.csv", dtype=str, keep_default_na=False)
    assert keys["participant"].nunique() == 15 and keys["cluster"].nunique() == 3
    assert any("001" in k for k in keys["participant"]) and any("Zürich|A" in k for k in keys["cluster"])
    t = tmp_path / "clean"
    shutil.copytree(base, t)
    r, chk = _replay(t)
    assert r.returncode == 0 and chk is not None and (chk["status"] != "FAIL").all(), \
        (chk.loc[chk["status"] == "FAIL"] if chk is not None else r.stderr[-3000:])
    for label, fn in (("clusters", lambda x: x.replace("('c', '", "('c', 'X")),
                      ("within_cluster_ids", lambda x: x.replace("'id', '", "'id', 'X"))):
        t2 = tmp_path / label
        shutil.copytree(base, t2)
        _edit(t2, "split_manifest.csv", lambda df: df.__setitem__("participant", [fn(x) for x in df["participant"]]))
        if label == "clusters":
            _edit(t2, "split_manifest.csv", lambda df: df.__setitem__("cluster", [fn(x) for x in df["cluster"]]))
        r2, chk2 = _replay(t2)
        bad = set(chk2.loc[chk2["status"] == "FAIL", "check"])
        assert r2.returncode != 0 and EXACT_SPLIT in bad, (label, sorted(bad))


# ==== AUD136-03: fail-closed acceptance coverage =========================================================================

def _kit_manifest(fx: Path, pins: dict) -> None:
    (fx / "fixtures_SHA256SUMS.txt").write_bytes("".join(f"{h}  {n}\n" for n, h in pins.items()).encode())


def _ctl_run(tmp_path, fns, only=None, inv=None, pins=None, env=None, measures=None, case_fx=None):
    """The real runner (preflight, coverage, packaging) with a controlled contract and controlled case functions."""
    from statexplore import acceptance as A
    from statexplore.acceptance import contract

    fx = tmp_path / "fixtures"
    pins = pins if pins is not None else {"a.csv": hashlib.sha256(b"x\n1\n").hexdigest()}
    if not fx.exists():
        fx.mkdir()
        (fx / "a.csv").write_bytes(b"x\n1\n")
        _kit_manifest(fx, pins)
    inv = inv or {"D": ["D.one"], "55": ["55.a", "55.b"]}
    e = env or {"statexplore": "t", "build": "controlled", "frozen": False}
    started = []

    def fake_env(ctx, start_r=True):
        started.append(start_r)
        return dict(e)
    with patch.object(contract, "INVENTORY", inv), patch.object(contract, "MEASUREMENTS", measures or {}), \
            patch.object(contract, "CASE_ORDER", list(inv)), \
            patch.object(contract, "CASE_FIXTURES", case_fx or {c: list(pins) for c in inv}), \
            patch.object(A, "environment", fake_env):
        z, v = A.run(fx, tmp_path / "out" / str(len(list((tmp_path / "out").glob("*"))) if (tmp_path / "out").exists()
                                                 else 0), only, pins=pins, cases_list=fns)
    return z, v, started


def _d(ctx):
    ctx.fx("a.csv")
    ctx.check("D.one", "one", 1, 1)


def _two(ctx):
    ctx.check("55.a", "a", 1, 1)
    ctx.check("55.b", "b with a dynamic detail: result 0f3a9c", 1, 1, evidence="result id 0f3a9c")


@pytest.mark.parametrize("label, fn55, only, ok", [
    ("full", _two, None, True),
    ("targeted", _two, {"D"}, True),
    ("silent_case", lambda c: None, None, False),
    ("missing_one", lambda c: c.check("55.a", "a", 1, 1), None, False),
    ("duplicate", lambda c: (_two(c), c.check("55.a", "a", 1, 1)), None, False),
    ("unexpected", lambda c: (_two(c), c.check("55.zz", "z", 1, 1)), None, False),
    ("failed", lambda c: (c.check("55.a", "a", 1, 2), c.check("55.b", "b", 1, 1)), None, False),
    ("blocked", lambda c: (c.blocked("55.a", "a", "no R"), c.check("55.b", "b", 1, 1)), None, False),
    ("crash", lambda c: 1 / 0, None, False),
    ("unknown_case", _two, {"99"}, False),
    ("empty_request", _two, {"<empty>"}, False),
])
def test_aud136_03_coverage_contract(tmp_path, label, fn55, only, ok):
    """v1.3.6 returned exit 0 for 'D PASS + 55 silent'. Now success needs every mandatory check id exactly once and
    PASS; dynamic details live in names / evidence, never in the id."""
    z, v, started = _ctl_run(tmp_path, [("D", _d), ("55", fn55)], only=only)
    assert (v["overall"] == "PASS") is ok, (label, v["errors"], v["coverage_errors"])
    assert z.is_file()
    if label == "targeted":
        assert v["mode"] == "targeted" and v["full_release_acceptance"] is False
    if label in ("unknown_case", "empty_request"):
        assert started == [False] and v["attempted"] == []


def test_aud136_03_measurements_and_main_exit_codes(tmp_path):
    from statexplore import acceptance as A

    z, v, _ = _ctl_run(tmp_path, [("D", _d), ("55", _two)], measures={"55": ["55.wall_s"]})
    assert v["overall"] == "FAIL" and any("measurement" in e for e in v["coverage_errors"])

    def timed(ctx):
        _two(ctx)
        ctx.measure("55.wall_s", "wall", 1.5, "s")
    z, v, _ = _ctl_run(tmp_path, [("D", _d), ("55", timed)], measures={"55": ["55.wall_s"]})
    assert v["overall"] == "PASS"

    def empty(ctx):
        _two(ctx)
        ctx.measure("55.wall_s", "wall", None, "s")         # recorded, but no value: not evidence
    z2, v2, _ = _ctl_run(tmp_path, [("D", _d), ("55", empty)], measures={"55": ["55.wall_s"]})
    assert v2["overall"] == "FAIL" and any("without a value" in e for e in v2["coverage_errors"])
    if sys.platform == "win32":
        from statexplore.acceptance.cases import _peak_rss_mb

        assert (_peak_rss_mb() or 0) > 1          # v1.4.0-alpha.1 build 7ce53f4 recorded None
    with patch.object(A, "run", return_value=(z, {"overall": "FAIL", "mode": "full"})):
        assert A.main(["x", "--acceptance"]) == 1
    with patch.object(A, "run", return_value=(z, {"overall": "PASS", "mode": "full"})):
        assert A.main(["x", "--acceptance"]) == 0


def test_aud136_03_evidence_zip_lists_exactly_its_files(tmp_path):
    import zipfile

    z, v, _ = _ctl_run(tmp_path, [("D", _d), ("55", _two)])
    with zipfile.ZipFile(z) as zf:
        names = set(zf.namelist())
        sums = zf.read("SHA256SUMS.txt").decode().split("\n")
        assert "\r" not in zf.read("SHA256SUMS.txt").decode()
        listed = {ln.split("  ", 1)[1] for ln in sums if ln.strip()}
        for n in listed:
            assert hashlib.sha256(zf.read(n)).hexdigest() == next(ln.split("  ")[0] for ln in sums if ln.endswith("  " + n))
        res = json.loads(zf.read("results.json"))
    assert listed | {"SHA256SUMS.txt"} == names
    assert {"results.csv", "coverage.json", "fixture_preflight.json", "measurements.csv", "summary.md"} <= names
    assert all(r["check_id"] for r in res["results"]) and res["verdict"]["contract"]


def test_aud136_03_runtime_identity(tmp_path):
    from statexplore.acceptance import runtime_problems

    exe = tmp_path / "app" / "StatExplore.exe"
    env = {"build": "1.4.0-alpha.1 (commit 5f3193c1a2b3)", "executable_sha256": "aa", "frozen": True,
           "executable": str(exe), "rscript": str(tmp_path / "app" / "R" / "bin" / "x64" / "Rscript.exe"),
           "r_library": str(tmp_path / "app" / "rlib")}
    assert runtime_problems(env, "5f3193c1a2b3", "AA") == []
    assert runtime_problems(env, "def", None) and runtime_problems(env, None, "bb")
    assert runtime_problems(env, "5f3193c", None)                     # a prefix is not the build (exact token)
    assert runtime_problems(dict(env, build="1.4.0-alpha.1 (commit 5f3193c1a2b3 + local changes)"), "5f3193c1a2b3", None)
    assert runtime_problems(dict(env, rscript="C:/Program Files/R/R-4.6.2/bin/x64/Rscript.exe"), None, None)
    assert runtime_problems(dict(env, r_library="C:/Users/x/R/library"), None, None)
    assert runtime_problems(dict(env, rscript=None), None, None)
    z, v, started = _ctl_run(tmp_path, [("D", _d), ("55", _two)],
                             env={"statexplore": "t", "build": "x", "frozen": True, "executable": str(exe)})
    assert v["overall"] == "FAIL" and v["runtime_problems"] and v["attempted"] == []


def test_aud136_03_negative_control_credit_requires_named_failure():
    from statexplore.acceptance.cases import clean_replay, rejection

    t = pd.DataFrame({"check": ["a", "b", "c"], "status": ["PASS", "FAIL", "PASS"]})
    assert rejection(1, t, ["b"])[0] and not rejection(1, t, ["a"])[0]
    assert not rejection(0, t, ["b"])[0] and not rejection(1, None, ["b"])[0]
    assert not rejection(1, pd.concat([t, t]), ["b"])[0]          # duplicate check names
    assert clean_replay(0, t.assign(status="PASS"))[0] and not clean_replay(0, t)[0] and not clean_replay(0, None)[0]


def test_aud136_03_independent_multiplicity_oracle_and_family_check():
    """The acceptance oracle (separate log-domain BH / Holm) equals statsmodels on representable p, and the family
    check fails when the adjustment ignores the test-type families (v1.3.6: `else True` bypassed it)."""
    from statsmodels.stats.multitest import multipletests

    from statexplore.acceptance.cases import adjusted_oracle_ok, oracle_log_bh, oracle_log_holm

    p = np.array([1e-8, 0.003, 0.02, 0.04, 0.2, 0.9, 0.9])
    for f, meth in ((oracle_log_bh, "fdr_bh"), (oracle_log_holm, "holm")):
        assert np.allclose(np.exp(f(list(np.log(p)))), multipletests(p, method=meth)[1], rtol=1e-12, atol=0)
    tf = pd.DataFrame({"test_type": ["overall"] * 3 + ["joint_interaction"] * 2, "in_family": True,
                       "log_p": np.log([1e-5, 0.01, 0.3, 1e-4, 0.02])})
    tf["family_size"] = tf.groupby("test_type")["log_p"].transform("size")
    tf["log_p_adj"] = [v for t in ("overall", "joint_interaction")
                       for v in oracle_log_bh(list(tf.loc[tf["test_type"] == t, "log_p"]))]
    assert adjusted_oracle_ok(tf, "BH")[0]
    pooled = tf.assign(log_p_adj=oracle_log_bh(list(tf["log_p"])), family_size=5)
    assert not adjusted_oracle_ok(pooled, "BH")[0]


def test_aud136_03_inventory_is_static_unique_and_matches_case_source():
    import inspect
    import re

    from statexplore.acceptance import cases, contract

    ids = [k for c in contract.CASE_ORDER for k in contract.INVENTORY[c]]
    v15 = {"C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151"}   # v1.5.0: SX-ACC-1.5.0-1 = SX-ACC-1.4.0-1 + 51 new checks; v1.5.1: + X151 (12)
    v16 = {"V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190"}   # v1.6.0 successor rule: SX-ACC-1.6.0-1 adds 75 checks; v1.6.1: SX-ACC-1.6.1-1 + X161 (12); v1.6.2: SX-ACC-1.6.2-1 + X162 (7); v1.6.3: SX-ACC-1.6.3-1 + X163 (7); v1.7.0: SX-ACC-1.7.0-1 + S170 (23)
    assert len(ids) == len(set(ids)) == 345 + 51 + 12 + sum(len(contract.INVENTORY[c]) for c in v16 if c in contract.INVENTORY)
    assert len(ids) in (345 + 51 + 12, 345 + 51 + 12 + 75, 345 + 51 + 12 + 75 + 12, 345 + 51 + 12 + 75 + 12 + 7, 345 + 51 + 12 + 75 + 12 + 7 + 7, 345 + 51 + 12 + 75 + 12 + 7 + 7 + 23, 345 + 51 + 12 + 75 + 12 + 7 + 7 + 23 + 19, 345 + 51 + 12 + 75 + 12 + 7 + 7 + 23 + 19 + 30, 345 + 51 + 12 + 75 + 12 + 7 + 7 + 23 + 19 + 30 + 8, 345 + 51 + 12 + 75 + 12 + 7 + 7 + 23 + 19 + 30 + 8 + 10)   # v1.8.1: + 8 (X181); v1.8.0: + 30 (X180, P180); v1.7.1: + 19 (X171); v1.5.1: + the 12 checks of X151; v1.6.0: + 75; v1.6.1: + 12 (X161); v1.6.2: + 7 (X162); v1.6.3: + 7 (X163); v1.7.0: + 23 (S170)
    v15 = v15 | v16
    assert sum(len(contract.INVENTORY[c]) for c in contract.CASE_ORDER if c not in v15) == 345   # 170 + three AUD140A1-01 checks in case I (alpha.2) + 12 in A3 (alpha.3)
    #                                                  + 24 in A5 (alpha.5) + 23 in A6 (alpha.6) + 23 in A7 (alpha.7)
    #                                                  + 21 in B1 (beta.1, pre-beta WS-KIT, intended)
    #                                                  + 31 in B2 (beta.2, WS-KIT, intended)
    #                                                  + 23 in B3 (beta.3, WS-KIT, intended)
    #                                                  + 15 in F1 (v1.4.0 final, SX-ACC-1.4.0-1, intended)
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    src = inspect.getsource(cases)
    literal = set(re.findall(r'ctx\.(?:check|close|blocked)\(\s*"([^"{]+)"', src))
    assert literal and literal <= set(ids), sorted(literal - set(ids))
    assert not any(re.search(r"[0-9a-f]{12}", k) for k in ids)          # no dynamic analysis ids in check ids
    assert all(n in contract.PINNED_FIXTURES for v in contract.CASE_FIXTURES.values() for n in v)


def test_aud136_03_check_values_must_be_real_booleans(tmp_path):
    from statexplore.acceptance import Ctx

    c = Ctx(tmp_path, tmp_path, quick=True)
    c.case = "x"
    assert c.check("x.1", "equal", 1, 1) and not c.check("x.2", "differs", 1, 2)
    assert not c.check("x.3", "string ok", 1, 1, ok="yes") and not c.check("x.4", "list ok", 1, 1, ok=[1])
    assert c.check("x.5", "numpy bool", 1, 1, ok=np.bool_(True))
    with pytest.raises(TypeError):
        c.check("x.6", "positional ok", True, False, "tolerance text")          # noqa


def _ps(args, cwd):
    return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                           str(cwd / "Run_Acceptance.ps1")] + args, capture_output=True, text=True, timeout=120,
                          encoding="utf-8", errors="replace")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows launcher")
def test_aud136_03_launcher_never_falls_back_and_refuses_wrong_builds(tmp_path):
    kit = tmp_path / "kit ü x"
    kit.mkdir()
    shutil.copy(KIT / "Run_Acceptance.ps1", kit)
    app = tmp_path / "Portable ü dir" / "StatExplore"
    app.mkdir(parents=True)
    exe = app / "StatExplore.exe"
    exe.write_bytes(b"not a real executable")
    sha = hashlib.sha256(exe.read_bytes()).hexdigest()
    (kit / "expected_build.json").write_text(json.dumps({"version": "t", "build": "b", "exe_sha256": "0" * 64}))
    r = _ps([str(tmp_path / "missing" / "StatExplore.exe")], kit)
    assert r.returncode == 2 and "no other copy is searched" in r.stdout
    r = _ps([str(exe)], kit)
    assert r.returncode == 3 and "not the executable of build b" in r.stdout and sha in r.stdout
    (kit / "expected_build.json").write_text(json.dumps({"version": "t", "build": "b", "exe_sha256": sha}))
    r = _ps([str(exe)], kit)
    assert r.returncode == 4 and "bundled R is missing" in r.stdout
    other = tmp_path / "other.exe"
    other.write_bytes(b"x")
    r = _ps([str(other)], kit)
    assert r.returncode == 2
    text = (KIT / "Run_Acceptance.ps1").read_text(encoding="utf-8")
    assert "ProgramFiles" not in text and "LOCALAPPDATA" not in text


# ==== AUD136-04: fixture integrity before execution ======================================================================

def test_aud136_04_kit_manifest_equals_the_release_pin():
    from statexplore.acceptance.contract import PINNED_FIXTURES
    from statexplore.acceptance.integrity import parse_manifest

    entries, probs = parse_manifest((KIT / "fixtures_SHA256SUMS.txt").read_text(encoding="utf-8"))
    assert probs == [] and entries == PINNED_FIXTURES
    for name, sha in PINNED_FIXTURES.items():           # the repository copies (all but the 13.7 MB 54B file)
        hits = [p for p in (FX4 / name, FX5 / name, FX6 / name, FXS / name) if p.is_file()]
        if name != "StatExplore_Test54B_100K.csv":
            assert hits and all(hashlib.sha256(h.read_bytes()).hexdigest() == sha for h in hits), name


@pytest.mark.parametrize("label, mutate, expect", [
    ("clean", None, None),
    ("changed_byte", lambda fx: (fx / "a.csv").write_bytes(b"x\n1\n2\n"), "SHA-256"),
    ("same_size", lambda fx: (fx / "a.csv").write_bytes(b"x\n9\n"), "SHA-256"),
    ("missing", lambda fx: (fx / "a.csv").unlink(), "missing"),
    ("directory", lambda fx: ((fx / "a.csv").unlink(), (fx / "a.csv").mkdir()), "not a regular file"),
    ("substituted_manifest", lambda fx: (fx / "fixtures_SHA256SUMS.txt").write_text(
        hashlib.sha256(b"x\n9\n").hexdigest() + "  a.csv\n"), "differs from the release pin"),
    ("duplicate_manifest", lambda fx: (fx / "fixtures_SHA256SUMS.txt").write_text(
        (hashlib.sha256(b"x\n1\n").hexdigest() + "  a.csv\n") * 2), "duplicate entry"),
    ("missing_manifest", lambda fx: (fx / "fixtures_SHA256SUMS.txt").unlink(), "is missing"),
    ("traversal_manifest", lambda fx: (fx / "fixtures_SHA256SUMS.txt").write_text(
        hashlib.sha256(b"x\n1\n").hexdigest() + "  a.csv\n" + "0" * 64 + "  ../a.csv\n"), "path-like"),
])
def test_aud136_04_preflight_rejects_before_any_case_or_r(tmp_path, label, mutate, expect):
    """v1.3.6 copied a fixture whose pinned hash was wrong. Now the preflight fails with a named reason, R is never
    started and no case runs (zero fits); a clean set stages verified copies only."""
    fx = tmp_path / "fixtures"
    fx.mkdir()
    (fx / "a.csv").write_bytes(b"x\n1\n")
    _kit_manifest(fx, {"a.csv": hashlib.sha256(b"x\n1\n").hexdigest()})
    (fx / "unpinned.csv").write_bytes(b"never consumed")
    if mutate:
        mutate(fx)
    ran = []
    z, v, started = _ctl_run(tmp_path, [("D", lambda c: (ran.append(1), _d(c))), ("55", _two)])
    if expect is None:
        assert v["overall"] == "PASS" and ran == [1] and started == [True]
        import zipfile

        with zipfile.ZipFile(z) as zf:
            pf = json.loads(zf.read("fixture_preflight.json"))
        assert pf["ok"] and pf["extra"] == ["unpinned.csv"] and pf["files"][0]["staged"] == pf["files"][0]["expected"]
    else:
        assert v["overall"] == "FAIL" and not v["preflight_ok"] and ran == [] and started == [False]
        assert any(expect in e for e in v["errors"]), v["errors"]


def test_aud136_04_bad_pins_and_staged_copy_changed_after_preflight(tmp_path):
    from statexplore.acceptance import Ctx
    from statexplore.acceptance.integrity import FixtureError, preflight, validate_pins

    assert validate_pins({}) and validate_pins({"../a.csv": "0" * 64}) and validate_pins({"a.csv": "xyz"})
    assert validate_pins({"A.csv": "0" * 64, "a.csv": "1" * 64})
    fx = tmp_path / "fx"
    fx.mkdir()
    (fx / "a.csv").write_bytes(b"x\n1\n")
    pins = {"a.csv": hashlib.sha256(b"x\n1\n").hexdigest()}
    _kit_manifest(fx, pins)
    rep = preflight(fx, pins, tmp_path / "stage")
    assert rep["ok"] and (tmp_path / "stage" / "a.csv").read_bytes() == b"x\n1\n"
    assert not preflight(fx, pins, tmp_path / "stage")["ok"]                  # an existing staging folder is refused
    assert not preflight(fx, pins, tmp_path / "s2", required={"b.csv": ""})["ok"]   # unknown fixture contract
    c = Ctx(fx, tmp_path, False, staged={"a.csv": tmp_path / "stage" / "a.csv"}, pins=pins)
    assert c.fx("a.csv").read_bytes() == b"x\n1\n"
    (tmp_path / "stage" / "a.csv").write_bytes(b"x\n2\n")
    with pytest.raises(FixtureError):
        c.fx("a.csv")
    with pytest.raises(FixtureError):
        c.fx("other.csv")
    assert (fx / "a.csv").read_bytes() == b"x\n1\n"                         # the original is never touched


# ==== independent review (v1.4.0-alpha.1): row ids >= 100,000 and identifier namespaces ==================================

@pytest.mark.r
def test_review_row_ids_from_1e5_are_exact_in_r(tmp_path):
    """R's as.character() of a DOUBLE writes 100000 as "1e+05": every row-id literal the app emits is integer or text,
    and every R row-id comparison goes through sx_rid (red on 5f3193c / v1.3.6: draws, folds and maps lost row 1e5)."""
    from statexplore.discovery import validate as V

    ids = [99_999, 100_000, 200_000, 1_000_000, 123_456]
    units = [{"row_id": i, "participant": str(i), "cluster": ""} for i in ids]
    rf = V._r_frame([("split", "text"), ("row_id", "int"), ("fold", "int")], [{"split": "s", "row_id": i, "fold": 1}
                                                                             for i in ids])
    lib = V.R_REPRO_CHECKS.split("sx_tol <- ")[0]
    code = (lib + "\n" + V._r_unit_map(units) + f"\nM <- {rf}\n"
            "rid <- sx_rid(M$row_id); m <- match(rid, sx_unit_map$row_id)\n"
            "writeLines(c(rid, as.character(m), sx_rid(c(100000, 1e6)), sx_rid('100000')), 'o.txt')\n")
    (tmp_path / "r.R").write_text(code, encoding="utf-8")
    r = run_r(tmp_path, "r.R")
    assert r.returncode == 0, r.stderr
    got = (tmp_path / "o.txt").read_text().split()
    assert got == [str(i) for i in ids] + ["1", "2", "3", "4", "5"] + ["100000", "1000000", "100000"]
    assert "names(sx_vfold) <- c(" in inspect_source() and "row_id = c({', '.join(f'{int(x)}L'" in inspect_source()


def inspect_source() -> str:
    import inspect

    from statexplore.discovery import validate as V

    return inspect.getsource(V)


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(3600)
def test_review_bootstrap_on_100k_rows_keeps_row_100000(r_worker, tmp_path):
    """A rows-target bootstrap draw on 100,000 rows that contains row 100,000 fits all 100,000 drawn rows (v1.3.6
    dropped every copy of row 100,000: its id was looked up as '1e+05'), and the exported replay passes."""
    from statexplore.analysis.session import RSession
    from statexplore.discovery import engine
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings

    rng = np.random.default_rng(11)
    n = 100_000
    x1, x2, x3 = rng.normal(size=(3, n))
    f = tmp_path / "big.csv"
    pd.DataFrame({"y": 1 + x1 + 0.5 * x1 * x2 + rng.normal(size=n), "x1": x1, "x2": x2, "x3": x3}).to_csv(f, index=False)
    d = import_file(f)
    run = engine.create_run(d, SearchSettings(outcome="y", candidates=["x1", "x2"], family="gaussian", strategy="focal",
                                              covariate_mode="focal", max_predictors=2, workers=1, max_models=None,
                                              max_minutes=None))
    engine.execute(run, d)
    seed = next(s for s in range(1, 50) if 100_000 in [r[0] for r in V.make_draws(
        V.unit_frame(d, run), V.ValidationConfig(target="rows", modes=["bootstrap"], B=1, seed=s))[0]["rows"]])
    v = V.ValidationRunner(RSession(r_worker, tmp_path / "rs"), d, run, V.ValidationConfig(
        target="rows", modes=["bootstrap"], B=1, seed=seed, max_fits=1000)).execute()
    assert v["status"] == "complete" and int(v["bootstrap"][0]["n"]) == n, v["bootstrap"][0]
    base = Path(next(p for p in V.export(v, str(tmp_path / "e"), ds=d, include_data=True, run=run)
                     if Path(p).name == "bundle_inventory.json")).parent
    r, chk = _replay(base)
    assert r.returncode == 0 and (chk["status"] != "FAIL").all(), chk.loc[chk["status"] == "FAIL"]


def _numeric_ids(tmp_path: Path) -> Path:
    rng = np.random.default_rng(5)
    rows = []
    for k in range(30):
        pid, u = 101 + 7 * k, rng.normal()
        for t in range(4):
            x1, x2 = rng.normal(), rng.normal()
            rows.append({"pid": pid, "Time": t, "x1": x1, "x2": x2,
                         "y": 1 + .5 * t + .8 * x1 * x2 + u + rng.normal(scale=.5)})
    f = tmp_path / "ids.csv"
    pd.DataFrame(rows).to_csv(f, index=False)
    return f


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(3600)
def test_review_identifier_namespaces_recorded_with_consent_pseudonymized_without(r_worker, tmp_path):
    """Numeric non-consecutive participant ids (101, 108, ...): with data consent the bundle carries the recorded ids
    and replays cleanly (v1.3.6 rank-replaced the ids in the data file only: 'predictions: participant' FAILED);
    without consent no original id is anywhere in the export, and the code-only script, run with the user's own data
    file, verifies the pseudonymized identities exactly; an altered pseudonym fails by name."""
    from statexplore.analysis.session import RSession
    from statexplore.discovery import engine
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings

    d = import_file(_numeric_ids(tmp_path))
    run = engine.create_run(d, SearchSettings(outcome="y", candidates=["x1", "x2"], required=["Time"], participant="pid",
                                              time="Time", structure="ri", strategy="focal", max_predictors=3,
                                              family="gaussian", workers=1, max_models=None, max_minutes=None,
                                              study="longitudinal"))
    engine.execute(run, d)
    v = V.ValidationRunner(RSession(r_worker, tmp_path / "rs"), d, run, V.ValidationConfig(
        target="participant", modes=["holdout", "bootstrap"], B=2, seed=3, max_fits=10_000)).execute()
    assert v["status"] == "complete"

    def folder(files):
        return Path(next(p for p in files if Path(p).name == "bundle_inventory.json")).parent
    yes = folder(V.export(v, str(tmp_path / "yes"), ds=d, include_data=True, run=run))
    assert json.loads((yes / "validation_manifest.json").read_text())["identifiers"]["namespace"] == "recorded"
    assert "('id', 101.0)" in (yes / "split_manifest.csv").read_text(encoding="utf-8")
    r, chk = _replay(yes)
    assert r.returncode == 0 and (chk["status"] != "FAIL").all(), chk.loc[chk["status"] == "FAIL"]
    no = folder(V.export(v, str(tmp_path / "no"), ds=d, include_data=False, run=run))
    man = json.loads((no / "validation_manifest.json").read_text())
    assert man["identifiers"]["namespace"] == "pseudonymized" and man["identifiers"]["pseudonymized_keys"] == 30
    for p in no.rglob("*"):
        if p.is_file() and p.suffix in (".csv", ".R", ".json", ".txt"):
            text = p.read_text(encoding="utf-8", errors="replace")
            assert "('id'" not in text and "101.0" not in text, p.name
    assert not list(no.glob("*_data.csv"))
    shutil.copy(yes / "validation_reproduce_data.csv", no / "validation_reproduce_data.csv")   # the user's own data
    r2, chk2 = _replay(no)
    assert r2.returncode == 0 and (chk2["status"] != "FAIL").all(), chk2.loc[chk2["status"] == "FAIL"]
    for c in (EXACT_SPLIT, EXACT_DRAW, "predictions: participant"):
        assert (chk2.loc[chk2["check"] == c, "status"] == "PASS").all() and (chk2["check"] == c).any(), c
    t = tmp_path / "no_tampered"
    shutil.copytree(no, t)
    _edit(t, "split_manifest.csv", lambda df: df.__setitem__("participant", ["P2" if x == "P1" else x
                                                                            for x in df["participant"]]))
    r3, chk3 = _replay(t)
    assert r3.returncode != 0 and EXACT_SPLIT in set(chk3.loc[chk3["status"] == "FAIL", "check"])
