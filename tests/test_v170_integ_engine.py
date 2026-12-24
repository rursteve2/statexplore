"""v1.7.0 integration (workstream integ): engine-level fixes found by the group reviews.

* data-edit race (review G / gui notes): a fit runs on a dataset SNAPSHOT taken on the GUI thread before dispatch;
  later edits of the live dataset cannot reach the fit, and the snapshot carries the identity of the request time;
* the recorded result.script itself checks the SHA-256 of its input data file (res notes P3-2): a replay on the same
  data is bit-identical, on other data it stops; portable copies replace the check with their own;
* p-values below 1e-16 (lavaan's 2 * (1 - pnorm(|z|)) precision floor) are shown as "<1e-16", never "0";
* review C leftovers: seeds outside R's integer range refused before R; the descendant-covariance refusal no longer
  claims non-identification; lowercase xwith / powers / I() / ':=' products of factors get the latent-interaction id;
  a defined effect whose component lavaan did not return is unverified, never a parse crash.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from statexplore.analysis.sem import SemModel, SemOptions, SemRefused, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem.binding import data_identity
from statexplore.core.importers import import_file

@pytest.fixture(scope="module")
def _own_worker():
    """A worker of this module only (stopped at its end): the session-wide conftest worker would outlive the module
    and count as an R descendant in the E03 stress tests' process checks."""
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    if find_rscript() is None:
        pytest.skip("R is not installed")
    w = RWorker()
    w.start()
    yield w
    w.stop()


@pytest.fixture
def r_session(_own_worker, tmp_path):
    from statexplore.analysis.session import RSession

    return RSession(_own_worker, tmp_path / "rsession")


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
C05 = "m ~ a*x\ny ~ b*m + cp*x\nind := a*b\ntot := cp + a*b"


class NoR:
    def run(self, *a, **k):
        raise AssertionError("R must not run for a refused model")


def _paths(path: Path = INPUTS / "paths.csv"):
    ds = import_file(path)
    return ds, tuple(n for n in ("x", "m", "y") if ds.var(n).is_categorical)


# ---- data snapshot (no R) -----------------------------------------------------------------------------------------

def test_INTEG_snapshot_has_request_identity_and_ignores_later_edits():
    ds = import_file(INPUTS / "continuous.csv")
    before = data_identity(ds)
    snap = E.snapshot(ds)
    assert snap is not ds and snap.raw is ds.raw                     # the frozen frame is shared, nothing else
    assert data_identity(snap) == before
    ds.set_variable_field("b3", "display_name", "B three")
    assert data_identity(ds) != before, "positive control: the edit changes the live identity"
    assert data_identity(snap) == before and snap.var("b3").display_name != "B three"


def test_INTEG_controller_dispatches_the_snapshot_not_the_live_dataset(qtbot, monkeypatch):
    """The background callable receives a snapshot taken before dispatch: editing the live dataset afterwards (while
    'R' runs) does not change what the fit reads."""
    from statexplore.core.project import Project
    from statexplore.gui.sem.controller import SemController
    from statexplore.gui.state import AppState

    state = AppState()
    state.set_project(Project(import_file(INPUTS / "continuous.csv")))
    ds = state.dataset
    ctl = SemController(state)
    assert ctl.apply(parse("A =~ a1 + a2 + a3"), "syntax")
    seen = {}
    monkeypatch.setattr(state, "run_r", lambda fn, ok, err: seen.setdefault("fn", fn))
    monkeypatch.setattr(E, "fit", lambda s, d, m, title=None: seen.setdefault("ds", d))
    ident = data_identity(ds)
    assert ctl.fit()
    ds.set_variable_field("b3", "display_name", "B three")           # edit while the fit "runs"
    seen["fn"](None)
    assert seen["ds"] is not ds and data_identity(seen["ds"]) == ident != data_identity(ds)
    state.dirty = False
    state.cleanup()


# ---- input check in the recorded script ---------------------------------------------------------------------------

def _rscript(script: Path) -> subprocess.CompletedProcess:
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    return subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True, text=True,
                          timeout=600)


@pytest.mark.r
def test_INTEG_recorded_script_checks_its_input_and_replays_bit_identically(r_session, tmp_path):
    import re

    ds, tc = _paths()
    res, _ = E.fit(r_session, ds, parse(C05, SemOptions(treat_continuous=tc)))
    assert res.status.value in ("ok", "warning"), res.messages
    sha = res.values["analysis_provenance"]["input_sha256"]
    assert E.INPUT_CHECK_HEAD in res.script and f'sx_input_sha256 <- "{sha}"' in res.script
    # the recorded script is what the worker evaluated (provenance script fingerprint unchanged)
    import hashlib

    assert hashlib.sha256(res.script.encode()).hexdigest() == res.values["analysis_provenance"]["script_sha256"]
    data_line = re.search(r'^sx_data_file <- "([^"\n]*)"$', res.script, re.M)
    src = Path(data_line.group(1))
    same, other = tmp_path / "same.csv", tmp_path / "other.csv"
    same.write_bytes(src.read_bytes())
    txt = src.read_text(encoding="utf-8").split("\n")
    cells = txt[1].split(",")
    cells[-1] = str(float(cells[-1]) + 0.5)
    txt[1] = ",".join(cells)
    other.write_text("\n".join(txt), encoding="utf-8", newline="")
    out = tmp_path / "est.json"
    for data, name in ((same, "same.R"), (other, "other.R")):
        body = res.script.replace(data_line.group(0), f'sx_data_file <- "{data.as_posix()}"')
        (tmp_path / name).write_text(body + "\nwriteLines(jsonlite::toJSON(sx_result$blocks$parameters[c('est', 'se')],"
                                     f" digits = I(17), na = 'null'), {json.dumps(out.as_posix())})\n",
                                     encoding="utf-8")
    done = _rscript(tmp_path / "same.R")
    assert done.returncode == 0, done.stderr[-2000:]
    fresh = json.loads(out.read_text(encoding="utf-8"))
    ps = res.values["sem"]["parameters"]
    assert [None if v is None else float(v) for v in fresh["est"]] == [p["est"] for p in ps]
    assert [None if v is None else float(v) for v in fresh["se"]] == [p["se"] for p in ps]
    bad = _rscript(tmp_path / "other.R")
    assert bad.returncode != 0 and "SHA-256 differs" in bad.stderr


def test_INTEG_portable_copies_replace_the_embedded_check():
    from statexplore.analysis.sem.rviews import with_data_check
    from statexplore.export.exporters import portable_text

    script = ('sx_data_file <- "C:/tmp/sess/data.csv"\nsx_raw <- utils::read.csv(sx_data_file)\n'
              "# ---- StatExplore: analysis ----\n" + E.input_check_r("a" * 64) + "sx_fit <- 1\n")
    out, _u = portable_text(script, "analysis_data.csv", 'sx_input_sha256 <- "' + "b" * 64 + '"')
    assert "a" * 64 not in out and "b" * 64 in out and E.INPUT_CHECK_HEAD not in out and "sx_fit <- 1" in out
    assert with_data_check(script, "a" * 64) == script                 # in-app view: no second check


# ---- p display ------------------------------------------------------------------------------------------------------

def test_INTEG_p_values_below_1e16_are_never_shown_as_zero():
    from statexplore.gui.sem.results import cell_text

    assert cell_text(0.0, "pvalue") == "<1e-16" and cell_text(3e-20, "pvalue") == "<1e-16"
    assert cell_text(0.0, "pvalue.scaled") == "<1e-16" and cell_text(0.0, "p") == "<1e-16"
    assert cell_text(0.0234, "pvalue") == "0.0234"
    assert cell_text(0.0, "est") == "0"                                # not a p column: the number itself


# ---- review C leftovers (no R) ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", [2 ** 31, -(2 ** 31), 2 ** 40])
def test_INTEG_seed_outside_r_integer_range_refused_before_r(seed):
    ds, tc = _paths()
    with pytest.raises(SemRefused) as e:
        parse(C05, SemOptions(treat_continuous=tc, bootstrap=100, seed=seed))
    assert e.value.rid == "sem.options.unsupported" and "integer range" in e.value.detail
    m = SemModel(parse(C05).params, parse(C05).defined, options=SemOptions(treat_continuous=tc, bootstrap=100,
                                                                             seed=seed))
    res, _ = E.fit(NoR(), ds, m)
    assert res.status.value == "invalid" and res.values["refusal"]["id"] == "sem.options.unsupported"


def test_INTEG_largest_r_integer_seed_is_accepted():
    _ds, tc = _paths()
    assert parse(C05, SemOptions(treat_continuous=tc, bootstrap=100, seed=2 ** 31 - 1)).options.seed == 2 ** 31 - 1


def test_INTEG_descendant_covariance_wording_does_not_claim_non_identification():
    with pytest.raises(SemRefused) as e:
        parse("m ~ x\ny ~ m\nx ~~ y")                                  # bow-free, identified, still refused
    assert e.value.rid == "sem.paths.disturbance_on_path"
    assert "not supported in this version" in e.value.reason and "in general not identified" not in e.value.reason


LAT = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"


@pytest.mark.parametrize("line", ["y ~ A xwith B", "y ~ A XWith B", "y ~ A^2", "y ~ I(A*B)", "int := A*B"])
def test_INTEG_C08_interaction_forms_get_the_latent_interaction_id_in_syntax(line):
    with pytest.raises(SemRefused) as e:
        parse(LAT + line + "\n")
    assert e.value.rid == "sem.model.latent_interaction" and "deferred" in e.value.reason.lower()


@pytest.mark.parametrize("name", ["A xwith B", "A^2", "I(A*B)", "I(A:B)"])
def test_INTEG_C08_stored_interaction_names_get_the_latent_interaction_id(name):
    from statexplore.analysis.sem.model import Param

    base = parse(LAT + "y ~ A")
    m = SemModel(base.params + (Param("~", "y", name),), options=base.options)
    with pytest.raises(SemRefused) as e:
        m.validate()
    assert e.value.rid == "sem.model.latent_interaction"


def test_INTEG_C08_observed_power_is_an_observed_product_not_a_latent_one():
    with pytest.raises(SemRefused) as e:
        parse("y ~ x + x^2\n")
    assert e.value.rid == "sem.model.observed_interaction"


def test_INTEG_effects_parse_missing_component_is_unverified_not_a_crash():
    from types import SimpleNamespace

    from statexplore.analysis.sem import mediation as MED

    m = parse("m ~ a*x\ny ~ b*m + cp*x\nind := a*b\ntot := cp + ind")
    back = {"x": "x", "m": "m", "y": "y"}
    ctx = SimpleNamespace(model=m, binding=SimpleNamespace(names=SimpleNamespace(from_r=back)))
    raw = {"label": ["a", "b", "cp"], "label_op": ["~", "~", "~"], "label_est": [0.5, 0.4, 0.1],
           "name": ["tot"], "est": [0.3], "se": [0.1], "z": [3.0], "pvalue": [0.01], "ci_lower": [0.1],
           "ci_upper": [0.5], "std_all": [0.2]}
    out = MED._effects_parse(raw, ctx)                                # 'ind' was not returned by lavaan
    rows = {r["name"]: r for r in out["effects"]}
    assert rows["ind"]["verified"] is False and rows["tot"]["verified"] is False and out["verified"] is False
