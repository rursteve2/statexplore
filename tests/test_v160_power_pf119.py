"""v1.6.0 workstream H - PF119 model-refit power (P01, P02, P03): the app's simulation on the frozen designs vs the
independent native reference (identical datasets, identical decisions), Type I gates, the known-covariance control
(PF054 closed form, CF) and its MC replay (generator check), refusals.

Full replicate counts run with SX_PF119_FULL=1 (about 15 min with 2 R processes; evidence written to
E:\\sx_v160_work\\power\\evidence); the default run checks the first 40 replicates of every scenario (same streams)."""
from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path

import pytest

from statexplore.core.refusals import Refused
from statexplore.design import simulate as S

PF = Path(__file__).parent / "fixtures" / "v160" / "PF119_refit_power"
DES = json.loads((PF / "designs.json").read_text())
FULL = os.environ.get("SX_PF119_FULL") == "1"
EVID = Path(r"E:\sx_v160_work\power\evidence")
P01 = ["ri_null", "ri_alt", "ri_kr_alt", "rs_null", "rs_alt", "rs_irregular_mar", "tiny_failures", "crossed_alt",
       "nested3_alt"]
P02 = ["bin_null", "bin_alt", "pois_offset_null", "pois_offset_alt", "nb2_alt", "ordinal_alt", "gee_bin_null",
       "gee_bin_alt"]


def spec_of(sc):
    return S.SimSpec(S.DGP.from_dict(sc["dgp"]), S.Analysis.from_dict(sc["analysis"]))


def native(name):
    with (PF / f"native_{name}.csv").open() as f:
        return list(csv.DictReader(f))


def _tie(a, o, alpha):
    """Predeclared optimiser tie: p within 1e-6 of alpha, or a fit failing on one side only (optimiser difference)."""
    if a["status"] != o["status"]:
        return True
    try:
        return abs(float(a["p"]) - alpha) < 1e-6 or abs(float(o["p"]) - alpha) < 1e-6
    except ValueError:
        return False


def compare(name, tmp_path):
    sc = DES["scenarios"][name]
    R = sc["R"] if FULL else min(sc["R"], 40)
    s = S.MCSettings(mode="fixed", replicates=R, batch=min(200, R), seed=sc["seed"], workers=2)
    r = S.run(spec_of(sc), tmp_path, s)
    nat = native(name)[:R]
    assert r.status == "complete" and len(r.rows) == R == len(nat)
    ties, dec = [], 0
    for a, o in zip(r.rows, nat):
        assert (a["h1"], a["h2"], a["n_obs"]) == (o["h1"], o["h2"], o["n_obs"]), f"dataset identity, replicate {a['rep']}"
        same = a["status"] == o["status"] and a["reject"] == o["reject"]
        if not same:
            assert _tie(a, o, DES["alpha"]), (a, o)
            ties.append({"rep": a["rep"], "app": [a["status"], a["p"]], "native": [o["status"], o["p"]]})
        elif a["status"] == "valid":
            assert abs(float(a["p"]) - float(o["p"])) <= 1e-3 * max(1e-12, float(o["p"])) + 1e-8, a["rep"]
            dec += 1
    assert len(ties) <= 0.005 * R, ties
    out = {"scenario": name, "R": R, "status": r.status, "summary": r.summary, "ties": ties, "flags": r.flags,
           "native_rejections": sum(int(o["reject"]) for o in nat),
           "native_failures": sum(o["status"] != "valid" for o in nat),
           "elapsed_s": r.info["elapsed_s"], "label": r.info["label"]}
    if sc.get("gate") == "type1" and FULL:
        a = DES["alpha"]
        h = r.summary["power_unconditional"]
        mcse = math.sqrt(a * (1 - a) / R)
        out["type1"] = {"rate": h, "bound_3mcse": a + 3 * mcse, "z": (h - a) / mcse}
        assert h <= a + 4 * mcse, out["type1"]                       # > 4 MCSE: FAIL
        out["type1"]["verdict"] = "PASS" if h <= a + 3 * mcse else "REVIEW_REQUIRED"
    if FULL and EVID.is_dir():
        (EVID / f"PF119_{name}.json").write_text(json.dumps(out, indent=1, default=str))
    return r, out


@pytest.mark.parametrize("name", P01)
def test_P01_refit_power_identical_to_native(tmp_path, name):
    r, out = compare(name, tmp_path)
    if name == "tiny_failures":
        assert r.summary["failed"] + r.summary["singular"] > 0          # failures / boundary fits are counted, kept
    if FULL and DES["scenarios"][name].get("gate") == "type1":
        assert out["type1"]["verdict"] in ("PASS", "REVIEW_REQUIRED")


@pytest.mark.parametrize("name", P02)
def test_P02_glmm_gee_power_identical_to_native(tmp_path, name):
    compare(name, tmp_path)


def test_P01_failed_fits_counted_never_redrawn(tmp_path):
    sc = DES["scenarios"]["tiny_failures"]
    r = S.run(spec_of(sc), tmp_path, S.MCSettings(mode="fixed", replicates=40, batch=40, seed=sc["seed"]))
    sm = r.summary
    assert sm["attempts"] == 40 == len({x["rep"] for x in r.rows})
    assert sm["valid"] + sm["failed"] == 40
    assert sm["power_unconditional"] == sm["rejections"] / 40
    if sm["valid"]:
        assert sm["power_conditional"] == sm["rejections"] / sm["valid"]
    assert sum(sm["failures_by_reason"].values()) == sm["failed"]


# ------------------------------------------------------------------------------------------------ known covariance

@pytest.mark.parametrize("n", DES["known_cov"]["n"])
@pytest.mark.parametrize("k", DES["known_cov"]["k"])
@pytest.mark.parametrize("tag", ["between", "growth"])
def test_P01_control_known_cov_closed_form_vs_PF054(n, k, tag):
    ref = {}
    with (PF / "pf054_actual_R.csv").open() as f:
        for row in csv.DictReader(f):
            ref[row["key"]] = float(row["actual"])
    times = [i - (k - 1) / 2 for i in range(k)]
    r = S.known_cov_power(n, times, [[1.2, 0.15], [0.15, 0.3]], 0.8, 0.6 if tag == "between" else 0.25,
                          "trt" if tag == "between" else "trt:time")
    key = f"n{n}.k{k}.{tag}"
    for q in ("se", "power"):
        o = ref[f"{key}.{q}"]
        assert abs(r[q] - o) <= 1e-10 * max(1, abs(o)), (key, q, r[q], o)
    assert r["label"] == S.KNOWN_COV_LABEL


def test_P01_control_known_cov_mc_replay_matches_closed_form(tmp_path):
    """Generator check: the labelled known-covariance replay (true V, GLS z) on the simulated data rejects at the
    closed-form rate within 3 MCSE (R = 1000, n = 40, k = 4, growth effect)."""
    k = 4
    times = tuple(i - (k - 1) / 2 for i in range(k))
    g = S.DGP(arms=(20, 20), times=times, G=((1.2, 0.15), (0.15, 0.3)), sigma=0.8, beta={"trt_time": 0.25})
    a = S.Analysis(engine="known_cov", fixed=(("trt",), ("time",), ("trt", "time")), target=("trt", "time"),
                   true_variance=True)
    R = 1000
    r = S.run(S.SimSpec(g, a), tmp_path, S.MCSettings(mode="fixed", replicates=R, batch=250, seed=119100, workers=2))
    cf = S.known_cov_power(40, list(times), [[1.2, 0.15], [0.15, 0.3]], 0.8, 0.25, "trt:time")["power"]
    h = r.summary["power_unconditional"]
    assert abs(h - cf) <= 3 * math.sqrt(cf * (1 - cf) / R), (h, cf)
    assert r.info["analysis_label"] == S.KNOWN_COV_LABEL


# ------------------------------------------------------------------------------------------------ refusals

def test_P01_refuse_design_effect_substitution():
    sc = DES["scenarios"]["ri_alt"]
    a = dict(sc["analysis"], design_effect=True)
    with pytest.raises(Refused) as e:
        S.validate(S.SimSpec(S.DGP.from_dict(sc["dgp"]), S.Analysis.from_dict(a)))
    assert e.value.rid == "p01.design_effect_substitution" and e.value.alternative


def test_P01_refuse_true_variance_in_refit():
    sc = DES["scenarios"]["ri_alt"]
    a = dict(sc["analysis"], true_variance=True)
    with pytest.raises(Refused) as e:
        S.validate(S.SimSpec(S.DGP.from_dict(sc["dgp"]), S.Analysis.from_dict(a)))
    assert e.value.rid == "p01.true_variance_in_analysis"


def test_P02_refuse_rare_outcome():
    d = DES["rare_refusal"]
    with pytest.raises(Refused) as e:
        S.validate(S.SimSpec(S.DGP.from_dict(d["dgp"]), S.Analysis.from_dict(d["analysis"])))
    assert e.value.rid == d["expect"] and "expected events per cluster" in e.value.detail


def test_P01_known_cov_family_refused():
    sc = DES["scenarios"]["bin_alt"]
    a = dict(sc["analysis"], engine="known_cov", true_variance=True)
    with pytest.raises(Refused) as e:
        S.validate(S.SimSpec(S.DGP.from_dict(sc["dgp"]), S.Analysis.from_dict(a)))
    assert e.value.rid == "p01.known_cov_family"


# ------------------------------------------------------------------------------------------------ P03 design facts

def test_P03_design_counts_recruited_vs_analysable(tmp_path):
    sc = DES["scenarios"]["rs_alt"]
    r = S.run(spec_of(sc), tmp_path, S.MCSettings(mode="fixed", replicates=20, batch=20, seed=sc["seed"]))
    assert r.info["design_rows"] == 80 and r.info["recruited_units"] == {"units": 20, "per_arm": [10, 10],
                                                                        "observations": 80}
    nat = native("rs_alt")[:20]
    assert r.summary["mean_obs"] == sum(int(o["n_obs"]) for o in nat) / 20 < 80      # attrition: analysable < planned


def test_P03_unequal_allocation_with_exact_ratio(tmp_path):
    sp = S.with_units(spec_of(DES["scenarios"]["ri_alt"]), 7, ratio=1.5)
    assert sp.dgp.arms == (7, 11)                # ceil(1.5 x 7) = 11 (exact decimal)
    sp = S.with_units(spec_of(DES["scenarios"]["ri_alt"]), 10, ratio=0.3)
    assert sp.dgp.arms == (10, 3)
