"""v1.7.0 seeded bootstrap of the validated continuous ML route (workstream path; tracker C07).

References: seed replay (same seed -> bit-identical draws, in the app and in a fresh `Rscript --vanilla` run of the
recorded script); an independent R recomputation of which resamples must fail (a predictor without variance in the
resample); NumPy recomputation of the percentile limits (R type 7 = NumPy "linear") and bootstrap SEs from the
returned draws (algebra 1e-12). Bootstrap intervals have no independent oracle value: "R-replay verified only".
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import bootstrap as BS
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import state as S
from statexplore.core.importers import import_file
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
C05_SYNTAX = "m ~ a*x\ny ~ b*m + cp*x\nind := a*b\ntot := cp + a*b"


class NoR:
    def run(self, *a, **k):
        raise AssertionError("R must not run for a refused model")


def _paths_ds():
    ds = import_file(INPUTS / "paths.csv")
    return ds, tuple(n for n in ("x", "m", "y") if ds.var(n).is_categorical)


def _model(**opts):
    ds, tc = _paths_ds()
    return ds, parse(C05_SYNTAX, SemOptions(treat_continuous=tc, **opts))


# ---- refusals and option identity (no R) --------------------------------------------------------------------------

REFUSED = [
    (dict(estimator="MLR", bootstrap=100, seed=1), "sem.bootstrap.unsupported_route"),
    # v170/cfa successor edit: WLSMV without ordered indicators is refused by the estimator itself (before R)
    (dict(estimator="WLSMV", bootstrap=100, seed=1), ("sem.bootstrap.unsupported_route", "sem.options.unsupported")),
    (dict(missing="fiml", bootstrap=100, seed=1), "sem.bootstrap.unsupported_route"),
    (dict(bootstrap=100), "sem.bootstrap.seed_required"),
    (dict(bootstrap=5, seed=1), "sem.bootstrap.bad_count"),
    (dict(bootstrap=BS.MAX_B + 1, seed=1), "sem.bootstrap.bad_count"),
    (dict(bootstrap=True, seed=1), "sem.bootstrap.bad_count"),
    (dict(bootstrap=100, seed=1, boot_ci="bca"), "sem.bootstrap.bad_interval"),
]


@pytest.mark.parametrize("opts,rid", REFUSED)
def test_C07_unsupported_routes_are_refused_before_r(opts, rid):
    ds, _ = _paths_ds()
    with pytest.raises(SemRefused) as e:
        _model(**opts)
    rids = rid if isinstance(rid, tuple) else (rid,)
    assert e.value.rid in rids and e.value.alternative
    from statexplore.analysis.sem import SemModel

    m = SemModel(parse(C05_SYNTAX).params, parse(C05_SYNTAX).defined,
                 options=SemOptions(treat_continuous=_paths_ds()[1], **opts))   # unvalidated (builder / import)
    res, _ = E.fit(NoR(), ds, m)
    assert res.status.value == "invalid" and res.values["refusal"]["id"] in rids     # NoR: no R call


def test_C07_multigroup_and_ordered_bootstrap_refused():
    with pytest.raises(SemRefused) as e:
        parse("F =~ a1 + a2 + a3", SemOptions(group="g", bootstrap=100, seed=1))
    assert e.value.rid == "sem.bootstrap.unsupported_route" and "multigroup" in e.value.detail
    with pytest.raises(SemRefused) as e:
        parse("F =~ a1 + a2 + a3", SemOptions(estimator="WLSMV", ordered=("a1", "a2", "a3"), bootstrap=100, seed=1))
    assert e.value.rid == "sem.bootstrap.unsupported_route" and "ordered" in e.value.detail


def test_C07_option_fields_keep_old_model_hashes():
    m = parse(C05_SYNTAX)
    assert "bootstrap" not in m.fit_dict()["options"] and "boot_ci" not in m.fit_dict()["options"]
    assert m.with_options(bootstrap=100, seed=3).model_hash() != m.with_options(seed=3).model_hash()


# ---- R ----------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def worker():
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)
    w = RWorker()
    w.start()
    yield w
    w.stop()


@pytest.fixture(scope="module")
def sess(worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(worker, tmp_path_factory.mktemp("sem_boot"))


@pytest.fixture(scope="module")
def boot_pair(sess):
    ds, m = _model(bootstrap=200, seed=20261223)
    r1, _ = E.fit(sess, ds, m)
    r2, _ = E.fit(sess, ds, m)
    r3, _ = E.fit(sess, ds, m.with_options(seed=7))
    return r1, r2, r3


@pytest.mark.r
def test_C07_seed_replay_is_identical_and_counts_recorded(boot_pair):
    r1, r2, r3 = boot_pair
    assert r1.status.value == "ok", r1.messages
    b1, b2, b3 = (r.values["sem"]["blocks"]["bootstrap"] for r in boot_pair)
    assert b1["seed"] == 20261223 and r1.values["sem"]["seed"] == 20261223
    assert b1["attempted"] == 200 and b1["retained"] == 200 and b1["failed"] == {"total": 0, "error": 0,
                                                                                "not_converged": 0}
    assert b1["rng_kind"] == ["Mersenne-Twister", "Inversion", "Rejection"]
    assert b1["draws"] == b2["draws"] and b1["parameters"] == b2["parameters"]       # bit-identical replay
    assert b3["draws"] != b1["draws"]                                                # negative control: other seed
    keys = [(p["lhs"], p["op"], p["rhs"]) for p in b1["parameters"]]
    assert keys == [("m", "~", "x"), ("y", "~", "m"), ("y", "~", "x"), ("m", "~~", "m"), ("y", "~~", "y"),
                    ("m", "~1", ""), ("y", "~1", ""),            # v170/cfa successor edit: meanstructure = TRUE
                    ("ind", ":=", "a*b"), ("tot", ":=", "cp+a*b")]
    # the point estimates are the full-sample (delta-method) fit; the delta SEs stay the default uncertainty
    ps = {(p["lhs"], p["op"], p["rhs"]): p for p in r1.values["sem"]["parameters"]}
    for p in b1["parameters"]:
        assert p["est"] == ps[(p["lhs"], p["op"], p["rhs"])]["est"]
    assert "Bootstrap intervals" in [t.name for t in r1.tables]
    # replayed draws of each resample: product / sum identity holds draw by draw
    a, b, cp, ind, tot = (np.array(b1["draws"][i]) for i in (0, 1, 2, 7, 8))   # v170/cfa: + 2 intercepts
    assert np.max(np.abs(ind - a * b)) <= 1e-10 and np.max(np.abs(tot - (cp + a * b))) <= 1e-10


@pytest.mark.r
def test_C07_percentile_limits_and_se_recomputed(boot_pair):
    b = boot_pair[0].values["sem"]["blocks"]["bootstrap"]
    lo = (1 - b["conf"]) / 2
    for p, d in zip(b["parameters"], b["draws"]):
        d = np.asarray(d)
        assert len(d) == b["retained"]
        q = np.quantile(d, [lo, 1 - lo], method="linear")                    # = R quantile type 7
        assert abs(q[0] - p["ci_lower"]) <= 1e-12 and abs(q[1] - p["ci_upper"]) <= 1e-12
        assert abs(np.std(d, ddof=1) - p["boot_se"]) <= 1e-12
        assert p["ci_lower"] <= p["ci_upper"]   # (a percentile interval need not contain est: the residual variances
        #                                          of this designed fixture are maximal in the full sample)


@pytest.mark.r
def test_C07_recorded_script_replays_exactly_in_fresh_r(boot_pair, tmp_path):
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    res = boot_pair[0]
    script, out = tmp_path / "replay.R", tmp_path / "out.json"
    script.write_text(res.script + "\nwriteLines(jsonlite::toJSON(sx_result$blocks$bootstrap[c('draws', 'attempted', "
                      f"'retained', 'seed')], digits = I(17), na = 'null'), {json.dumps(out.as_posix())})\n",
                      encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True, text=True,
                          timeout=900)
    assert done.returncode == 0, done.stderr[-2000:]
    fresh = json.loads(out.read_text(encoding="utf-8"))
    b = res.values["sem"]["blocks"]["bootstrap"]
    assert fresh["attempted"] == [200] and fresh["seed"] == [b["seed"]]
    assert [[float(v) for v in col] for col in fresh["draws"]] == b["draws"]


def _failing_ds(tmp_path):
    """n = 30, x is 0 in 28 rows: resamples that miss both nonzero rows give x without variance -> lavaan error."""
    import pandas as pd

    rng = np.random.default_rng(170)
    x = np.array([0.0] * 28 + [1.0, -1.0])
    mm = 0.5 * x + rng.normal(size=30)
    y = 0.4 * mm + rng.normal(size=30)
    p = tmp_path / "boot_fail.csv"
    pd.DataFrame({"x": x, "m": np.round(mm, 8), "y": np.round(y, 8)}).to_csv(p, index=False)
    ds = import_file(p)
    return ds, p, tuple(n for n in ("x", "m", "y") if ds.var(n).is_categorical)


@pytest.mark.r
def test_C07_failed_resamples_are_counted_not_redrawn(sess, tmp_path):
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    ds, path, tc = _failing_ds(tmp_path)
    res, _ = E.fit(sess, ds, parse(C05_SYNTAX, SemOptions(treat_continuous=tc, bootstrap=60, seed=4242)))
    assert res.status.value in ("ok", "warning"), res.messages
    b = res.values["sem"]["blocks"]["bootstrap"]
    assert b["attempted"] == 60 and b["failed"]["error"] > 0
    assert b["retained"] + b["failed"]["total"] == b["attempted"] and len(b["draws"][0]) == b["retained"]
    assert all(f["reason"] == "error" and "variance" in f["message"] for f in b["failed_resamples"])
    assert any("failed" in n and "not" in n for n in b["notes"])
    # independent recomputation in a fresh R: same seed + draw rule -> which resamples have var(x) == 0
    chk = tmp_path / "which.R"
    out = tmp_path / "which.json"
    chk.write_text(f"d <- read.csv({json.dumps(path.as_posix())})\n"
                   "RNGkind('Mersenne-Twister', 'Inversion', 'Rejection'); set.seed(4242L)\n"
                   "idx <- matrix(sample.int(30L, 30L * 60L, replace = TRUE), nrow = 30L)\n"
                   "w <- which(apply(idx, 2, function(i) stats::var(d$x[i]) == 0))\n"
                   f"writeLines(jsonlite::toJSON(w), {json.dumps(out.as_posix())})\n", encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(chk)], env=env, capture_output=True, text=True,
                          timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    expected = json.loads(out.read_text(encoding="utf-8"))
    assert expected and [f["resample"] for f in b["failed_resamples"]] == expected


@pytest.mark.r
def test_C07_cancel_stops_r_work_and_records_nothing(sess, worker):
    ds, m = _model(bootstrap=BS.MAX_B, seed=99)               # ~ 15 min of R work if not stopped
    slot = S.SemSlot(m)
    cancel = threading.Event()
    box: dict = {}

    def run():
        box["res"] = BS.fit(sess, ds, m, cancel=cancel)[0]

    E.fit(sess, ds, m.with_options(bootstrap=0))              # data loaded: the cancelled run is inside the bootstrap
    t = threading.Thread(target=run)
    t.start()
    time.sleep(6)
    proc = worker._proc
    assert proc is not None and proc.poll() is None
    t0 = time.monotonic()
    cancel.set()
    t.join(60)
    assert not t.is_alive() and time.monotonic() - t0 < 30
    res = box["res"]
    assert res.status.value == "cancelled" and res.values["sem"]["state"] == "cancelled"
    assert "blocks" not in res.values["sem"] and not res.tables
    assert proc.poll() is not None                                          # the R process is gone
    assert slot.record_fit(res, ds) is False and slot.fitted is None        # nothing recorded
    again, _ = E.fit(sess, ds, m.with_options(bootstrap=20, seed=1))       # the worker restarts on next use
    assert again.status.value == "ok" and again.values["sem"]["blocks"]["bootstrap"]["retained"] == 20


def test_C07_cancel_before_start_runs_nothing():
    ds, m = _model(bootstrap=100, seed=1)
    ev = threading.Event()
    ev.set()
    res, _ = BS.fit(NoR(), ds, m, cancel=ev)
    assert res.status.value == "cancelled"
