"""v1.7.0 workstream res (E03): stress - large data, repeated fits, memory, cancellation and no orphan R processes.

Measured (written to the folder SX170_EVIDENCE_RES names, as stress_<test>.json, on the development machine, else the test's tmp
folder): wall time, the R worker's working set and the Python heap (tracemalloc). Bounds are generous ceilings that
catch leaks and runaway memory on the shared ~7 GB machine, never tuned to the measurement:
* 1,000,000 x 6 synthetic continuous indicators (written in 100,000-row chunks): the ML CFA completes, analyses every
  row, converges, R worker working set < 3 GB, wall time < 900 s.
* 20 repeated fits in one session: identical estimates every time; R working set growth from fit 2 to fit 20
  < 150 MB; Python heap growth (results discarded, gc) < 25 MB.
* cancellation mid-fit (the GUI's Stop = RWorker.kill() from another thread, 1 s into an R request of the large fit):
  the fit returns or raises within 30 s,
  no R process of this test survives, the slot keeps its previous current fit, and a refit works (worker restarts,
  data reloaded by the generation check).
* after the module: no Rscript / Rterm / R process descends from the test process.
"""
from __future__ import annotations

import gc
import json
import os
import threading
import time
import tracemalloc
from pathlib import Path

import pytest

from tests import v170_res_common as C

pytestmark = [pytest.mark.r, pytest.mark.slow]
EV = Path(os.environ["SX170_EVIDENCE_RES"]) if os.environ.get("SX170_EVIDENCE_RES") else None   # review H-2


def _evidence(name: str, data: dict, tmp: Path) -> None:
    folder = EV or tmp
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"stress_{name}.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def _busy(worker) -> bool:
    """Is an R request in flight? (RWorker holds its RLock for the whole request.)"""
    if worker._lock.acquire(blocking=False):
        worker._lock.release()
        return False
    return True


def _wait_no_r(timeout: float = 20.0) -> list:
    t0 = time.time()
    left = C.r_descendants()
    while left and time.time() - t0 < timeout:
        time.sleep(0.5)
        left = C.r_descendants()
    return left


@pytest.fixture(scope="module", autouse=True)
def no_orphans_after_module():
    C.need_r()
    if os.name != "nt":
        pytest.skip("Windows process checks")
    yield
    gc.collect()
    assert _wait_no_r() == [], "R processes outlived the stress tests"


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    from statexplore.core.importers import import_file

    folder = tmp_path_factory.mktemp("res_big")
    p = folder / "big_cfa.csv"
    t0 = time.perf_counter()
    C.write_large_cfa(p, 1_000_000)
    ds = import_file(p)
    return ds, {"write_import_s": round(time.perf_counter() - t0, 2), "csv_mb": round(p.stat().st_size / 2 ** 20, 1)}


def test_RES_E03_one_million_rows_fit_time_and_memory(big, tmp_path):
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import parse

    ds, info = big
    w = C.Worker(tmp_path / "sess")
    try:
        pid = w.worker._proc.pid
        t0 = time.perf_counter()
        r, _ = E.fit(w.session, ds, parse(C.CFA))
        dt = time.perf_counter() - t0
        ws = C.working_set_mb(pid)
    finally:
        w.close()
    c = r.values["sem"]
    _evidence("one_million", {**info, "fit_wall_s": round(dt, 2), "r_working_set_mb": round(ws, 1),
                              "status": r.status.value, "analysis_n": c.get("sample", {}).get("analysis_n"),
                              "converged": (c.get("convergence") or {}).get("converged"),
                              "fit": c.get("fit")}, tmp_path)
    assert r.status.value == "ok", r.messages
    assert c["sample"]["analysis_n"] == 1_000_000 == r.n_used and c["sample"]["nobs"] == [1_000_000]
    assert c["sample"]["engine_rows_sha256"] == c["sample"]["case_rows_sha256"]
    assert c["convergence"]["converged"] and c["convergence"]["post_check"]
    ps = {(p["lhs"], p["op"], p["rhs"]): p["std_all"] for p in c["parameters"]}
    assert abs(ps[("A", "=~", "a1")] - 0.8) < 0.01 and abs(ps[("A", "~~", "B")] - 0.3) < 0.01   # generator truth
    assert dt < 900 and ws < 3072
    assert _wait_no_r() == []


def test_RES_E03_twenty_repeated_fits_do_not_leak(tmp_path):
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import parse

    ds = C.ds()
    w = C.Worker(tmp_path / "sess")
    trace = []
    try:
        pid = w.worker._proc.pid
        first = None
        tracemalloc.start()
        for i in range(20):
            r, _ = E.fit(w.session, ds, parse(C.CFA))
            assert r.status.value == "ok", r.messages
            est = [p["est"] for p in r.values["sem"]["parameters"]]
            first = first or est
            assert est == first, i                                           # deterministic
            del r
            gc.collect()
            if i in (1, 19):
                trace.append((i, C.working_set_mb(pid), tracemalloc.get_traced_memory()[0] / 2 ** 20))
        tracemalloc.stop()
        assert w.worker._proc.pid == pid                                     # one worker, no restarts
    finally:
        w.close()
    (i2, ws2, py2), (i20, ws20, py20) = trace
    _evidence("repeated_fits", {"fits": 20, "r_ws_mb_after_fit2": ws2, "r_ws_mb_after_fit20": ws20,
                                "py_heap_mb_after_fit2": py2, "py_heap_mb_after_fit20": py20}, tmp_path)
    assert ws20 - ws2 < 150 and py20 - py2 < 25
    assert _wait_no_r() == []


def test_RES_E03_cancellation_mid_fit_kills_r_keeps_previous_fit_and_recovers(big, tmp_path):
    from statexplore.analysis.sem import engine as E
    from statexplore.analysis.sem import parse
    from statexplore.analysis.sem import state as S

    ds_big, _info = big
    small = C.ds()
    w = C.Worker(tmp_path / "sess")
    try:
        prev, _ = E.fit(w.session, small, parse(C.CFA))
        slot = S.SemSlot(parse(C.CFA))
        assert slot.record_fit(prev, small)
        before = slot.fitted
        box: dict = {}

        def run():
            try:
                box["result"] = E.fit(w.session, ds_big, parse(C.CFA))[0]
            except Exception as e:  # noqa: BLE001 - the cancelled request's error is the expected outcome
                box["error"] = e

        t = threading.Thread(target=run, daemon=True)
        t.start()
        t_wait = time.perf_counter()
        while not _busy(w.worker) and t.is_alive() and time.perf_counter() - t_wait < 120:
            time.sleep(0.05)                       # wait until an R request (data load or fit) is in flight
        time.sleep(1.0)
        assert t.is_alive() and _busy(w.worker), "no R request in flight to cancel"
        pid = w.worker._proc.pid
        t_kill = time.perf_counter()
        w.worker.kill()                                                     # the Stop button
        t.join(30)
        stop_s = time.perf_counter() - t_kill
        assert not t.is_alive() and stop_s < 30
        out = box.get("result")
        assert "error" in box or out.status.value in ("failed", "invalid"), box
        assert slot.fitted == before and slot.status(small).current           # previous fit untouched
        left = _wait_no_r()
        assert left == [] and pid not in [p for p, _n in C.descendants()]
        again, _ = E.fit(w.session, small, parse(C.CFA))                      # worker restarts, data reloaded
        assert again.status.value == "ok"
        assert [p["est"] for p in again.values["sem"]["parameters"]] == [p["est"] for p in prev.values["sem"][
            "parameters"]]
    finally:
        w.close()
    _evidence("cancellation", {"cancelled_1s_into_an_r_request": True, "stopped_within_s": round(stop_s, 2),
                               "outcome": repr(box.get("error") or box.get("result").status)}, tmp_path)
    assert _wait_no_r() == []
