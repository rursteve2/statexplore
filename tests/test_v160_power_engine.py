"""v1.6.0 workstream H - P06 adaptive simulation engine: intervals, precision stopping (PF120 calibration), streams,
batching / worker independence, cancellation, resume, curves / search and refusals.

Oracles: statsmodels proportion_confint (independent Wilson / Clopper-Pearson), known truth (Bernoulli calibration),
the run's own replicate rows compared across schedules (identity is the claim), process lists for stray R."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest

from statexplore.core.refusals import Refused
from statexplore.design import simulate as S

PF120 = Path(__file__).parent / "fixtures" / "v160" / "PF120_planning"


def _ri(trt=0.5, arms=(6, 6)):
    g = S.DGP(structure="two_level", arms=arms, sizes=(4,), beta={"trt": trt}, G=((0.25,),), sigma=1.0)
    a = S.Analysis(fixed=(("trt",),), random=({"group": ["cluster"]},), target=("trt",))
    return S.SimSpec(g, a)


# ------------------------------------------------------------------------------------------------ intervals

@pytest.mark.parametrize("k,n", [(1, 10), (37, 100), (400, 2000), (1999, 2000), (5, 5000), (250, 400)])
def test_P06_mc_interval_wilson_matches_independent(k, n):
    from statsmodels.stats.proportion import proportion_confint

    lo, hi = proportion_confint(k, n, alpha=0.05, method="wilson")
    iv = S.interval(k, n, 0.95)
    assert iv["method"] == "Wilson score"
    assert abs(iv["low"] - lo) <= 1e-12 and abs(iv["high"] - hi) <= 1e-12


@pytest.mark.parametrize("k,n", [(0, 10), (0, 400), (400, 400), (7, 7)])
def test_P06_mc_interval_zero_or_all_successes_clopper_pearson(k, n):
    from statsmodels.stats.proportion import proportion_confint

    lo, hi = proportion_confint(k, n, alpha=0.05, method="beta")
    iv = S.interval(k, n, 0.95)
    assert iv["method"].startswith("Clopper-Pearson")
    assert abs(iv["low"] - lo) <= 1e-10 and abs(iv["high"] - hi) <= 1e-10
    assert iv["high"] - iv["low"] > 0          # zero successes is not zero uncertainty


# ------------------------------------------------------------------------------------------------ stopping rule

def test_P06_precision_stop_never_depends_on_power_target_and_respects_min_max():
    s = S.MCSettings()
    assert (s.batch, s.min_reps, s.max_reps, s.half_width) == (200, 400, 5000, 0.02)
    assert not S.adaptive_stop(0, 200, s)                        # below the minimum: never stops (even at 0 / 200)
    assert S.adaptive_stop(0, 400, s)                            # half-width of CP? Wilson at 0/400 <= 0.02 -> precision
    assert not S.adaptive_stop(200, 400, s)                      # p = 0.5 at 400: half-width ~0.049
    assert S.adaptive_stop(2500, 5000, s)                        # maximum reached
    # identical precision -> identical decision whatever the estimate's side of any target
    for k in (60, 340):                                          # 0.15 and 0.85 at n = 400 (mirror images)
        assert S.adaptive_stop(k, 400, s) == S.adaptive_stop(400 - k, 400, s)


def test_P06_refuse_stop_on_favourable_power():
    with pytest.raises(Refused) as e:
        S.validate(_ri(), S.MCSettings(stop_when_power=0.8))
    assert e.value.rid == "p06.stop_on_power"
    assert e.value.reason and e.value.alternative


def test_P06_refuse_more_than_two_processes():
    with pytest.raises(Refused) as e:
        S.validate(_ri(), S.MCSettings(workers=3))
    assert e.value.rid == "p06.too_many_processes"


def _adaptive_run(rng, p, s):
    n = k = 0
    while True:
        x = rng.random(s.batch) < p
        k += int(x.sum()); n += s.batch
        if S.adaptive_stop(k, n, s):
            return k, n


def test_P06_precision_stop_calibration_PF120_coverage():
    """PF120 (predeclared): true power in {0.05, 0.5, 0.8, 0.95}, 1000 adaptive runs each through the app's stopping
    rule and interval; coverage of the reported (descriptive) 95 % interval >= 0.93; n within [min, max]."""
    plan = json.loads((PF120 / "designs.json").read_text())["adaptive_calibration"]
    s = S.MCSettings(batch=plan["batch"], min_reps=plan["min"], max_reps=plan["max"], half_width=plan["half_width"])
    seqs = np.random.SeedSequence(plan["seed"]).spawn(plan["runs"] * len(plan["true_power"]))
    out = {}
    for j, p in enumerate(plan["true_power"]):
        cov, ns = 0, []
        for r in range(plan["runs"]):
            rng = np.random.Generator(np.random.PCG64(seqs[j * plan["runs"] + r]))
            k, n = _adaptive_run(rng, p, s)
            iv = S.interval(k, n, 0.95)
            cov += iv["low"] <= p <= iv["high"]
            ns.append(n)
            assert plan["min"] <= n <= plan["max"] and n % plan["batch"] == 0
        out[p] = (cov / plan["runs"], float(np.mean(ns)))
        assert cov / plan["runs"] >= plan["required_coverage"], (p, out[p])
    ev = Path(r"E:\sx_v160_work\power\evidence")
    if ev.is_dir():
        (ev / "P06_adaptive_calibration.json").write_text(json.dumps({str(k): v for k, v in out.items()}, indent=1))


def test_P06_curve_search_rule_smallest_lower_bound_no_monotonicity():
    pts = [{"n": 10, "power": 0.62, "low": 0.58, "final": True},
           {"n": 20, "power": 0.83, "low": 0.81, "final": True},
           {"n": 30, "power": 0.79, "low": 0.77, "final": True},          # noisy non-monotone point
           {"n": 40, "power": 0.90, "low": 0.88, "final": True}]
    r = S.search(pts, 0.8)
    assert r["n"] == 20 and r["non_monotone_estimates"]
    assert S.search(pts, 0.95)["n"] is None
    pts[1]["final"] = False                                          # a partial point never qualifies
    assert S.search(pts, 0.8)["n"] == 40


# ------------------------------------------------------------------------------------------------ R engine

def _run(spec, tmp, **kw):
    s = S.MCSettings(**{"mode": "fixed", "replicates": 12, "batch": 4, "seed": 4242, **kw.pop("settings", {})})
    return S.run(spec, tmp, s, **kw)


def test_P06_rng_streams_independent_of_batching_and_workers(tmp_path):
    a = _run(_ri(), tmp_path / "a")
    b = _run(_ri(), tmp_path / "b", settings={"batch": 6})
    c = _run(_ri(), tmp_path / "c", settings={"batch": 3, "workers": 2})
    assert a.status == b.status == c.status == "complete"
    assert a.rows == b.rows == c.rows
    assert [r["rep"] for r in a.rows] == [str(i) for i in range(1, 13)]
    assert a.info["header"]["rng_kind"] == ["L'Ecuyer-CMRG", "Inversion", "Rejection"]
    d = _run(_ri(), tmp_path / "d", settings={"seed": 4243})
    assert [r["h1"] for r in d.rows] != [r["h1"] for r in a.rows]


def test_P06_fixed_n_summary_counts_and_labels(tmp_path):
    r = _run(_ri(), tmp_path)
    sm = r.summary
    assert sm["attempts"] == 12 and sm["valid"] + sm["failed"] == 12
    k = sum(int(x["reject"]) for x in r.rows if x["status"] == "valid")
    assert sm["rejections"] == k and sm["power_unconditional"] == k / 12
    assert "failed replicates count as non-rejections" in sm["labels"]["power_unconditional"]
    assert sm["interval_unconditional"]["label"] == "fixed-n interval"


def _r_pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Rscript.exe", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True).stdout
    return {line.split('","')[1] for line in out.splitlines() if line.startswith('"Rscript')}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows process check")
def test_P06_cancel_partial_not_final_and_no_stray_r(tmp_path):
    before = _r_pids()
    cancel = threading.Event()
    seen = []

    def prog(d):
        seen.append(d["done"])
        if d["done"] >= 4:
            cancel.set()

    r = S.run(_ri(), tmp_path, S.MCSettings(mode="fixed", replicates=400, batch=4, seed=7, workers=2),
              progress=prog, cancel=cancel)
    assert r.status == "partial" and not r.final
    assert any(f["id"] == "p06.partial_result" for f in r.flags)
    assert "not final" in " ".join(r.messages)
    assert len(r.rows) >= 4 and len(r.rows) % 4 == 0
    assert [int(x["rep"]) for x in r.rows] == list(range(1, len(r.rows) + 1))
    import time

    time.sleep(1.0)
    assert _r_pids() - before == set(), "stray R processes after cancellation"


def test_P06_resume_verified_and_identical_to_uninterrupted(tmp_path):
    j = tmp_path / "journal.csv"
    s = S.MCSettings(mode="fixed", replicates=12, batch=4, seed=99)
    p1 = S.run(_ri(), tmp_path / "w1", s, journal=j, stop_after_batches=1)
    assert p1.status == "partial" and len(p1.rows) == 4
    p2 = S.run(_ri(), tmp_path / "w2", s, journal=j, resume=True)
    assert p2.status == "complete" and any("verified" in m for m in p2.messages)
    full = S.run(_ri(), tmp_path / "w3", s)
    assert p2.rows == full.rows
    _head, jrows = S.read_journal(j)
    assert jrows == full.rows


def test_P06_resume_mismatch_refused(tmp_path):
    j = tmp_path / "journal.csv"
    s = S.MCSettings(mode="fixed", replicates=8, batch=4, seed=5)
    S.run(_ri(), tmp_path / "w1", s, journal=j, stop_after_batches=1)
    with pytest.raises(Refused) as e:                     # different seed: header differs
        S.run(_ri(), tmp_path / "w2", S.MCSettings(mode="fixed", replicates=8, batch=4, seed=6), journal=j, resume=True)
    assert e.value.rid == "p06.resume_mismatch"
    # tampered stored replicate: the recomputation differs
    text = j.read_text().splitlines()
    parts = text[-1].split(",")
    parts[1] = "123.5"
    j.write_text("\n".join(text[:-1] + [",".join(parts)]) + "\n")
    with pytest.raises(Refused) as e:
        S.run(_ri(), tmp_path / "w3", s, journal=j, resume=True)
    assert e.value.rid == "p06.resume_mismatch" and "recomputed differently" in e.value.detail


def test_P06_adaptive_run_reports_stop_reason_and_descriptive_label(tmp_path):
    s = S.MCSettings(mode="adaptive", batch=10, min_reps=20, max_reps=30, half_width=0.4, seed=11)
    r = S.run(_ri(trt=3.0), tmp_path, s)
    assert r.status == "complete" and len(r.rows) == 20             # precision met at the minimum
    assert r.summary["interval_unconditional"]["label"] == S.ADAPTIVE_LABEL
    assert r.info["overrides"] == {"batch": 10, "min_reps": 20, "max_reps": 30, "half_width": 0.4, "seed": 11}
    assert r.info["seconds_per_replicate"] > 0 and r.info["resource_estimate_s"] > 0


def test_P06_curve_grid_common_random_numbers(tmp_path):
    s = S.MCSettings(mode="fixed", replicates=8, batch=8, seed=3)
    c = S.curve(_ri(trt=0.8), [3, 5], tmp_path, s, target=0.8)
    assert [p["n"] for p in c["points"]] == [3, 5] and [p["arms"] for p in c["points"]] == [[3, 3], [5, 5]]
    assert c["common_random_numbers"] and "monotonicity" in c["search"]["note"]
