"""v1.6.0 workstream H - P03 recruitment, P04 reliability / agreement planning, P05 factor-recovery planning.

Oracles: PF120 native R references (`expected_p04.json` from p04_reference.R: closed forms, integrate(), pf/qt(ncp),
full multinomial enumeration for kappa; `native_factor_<case>.csv` from factor_reference.R: independent replay of the
pinned P05 draw order with psych::fa); exact rational arithmetic (fractions) for recruitment."""
from __future__ import annotations

import csv
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest

from statexplore.core.refusals import Refused
from statexplore.design import planning as PL
from statexplore.design import simulate as S

PF = Path(__file__).parent / "fixtures" / "v160" / "PF120_planning"
DES = json.loads((PF / "designs.json").read_text())
EXP = json.loads((PF / "expected_p04.json").read_text())
SF = 1e-7


def rel(a, b):
    return abs(a - b) / max(abs(b), 1e-300)


# ------------------------------------------------------------------------------------------------ P03

@pytest.mark.parametrize("arms,att,cap", [([21, 21], 0.3, 10), ([30, 45], 0.2, 8), ([7], 0.125, 3), ([100, 50], 0.0, 12)])
def test_P03_recruitment_per_arm_exact_rounding(arms, att, cap):
    r = PL.recruitment_plan(arms, att, cap)
    a = Fraction(repr(att))
    for row, n in zip(r["arms"], arms):
        rec = math.ceil(Fraction(n) / (1 - a))                 # exact rational oracle
        assert row["recruited"] == rec and row["recruited"] * (1 - a) >= n and (rec - 1) * (1 - a) < n
        assert row["clusters"] == -(-rec // cap) and row["planned_capacity"] == row["clusters"] * cap
        assert row["analysable"] == n
    assert r["total_recruited"] == sum(x["recruited"] for x in r["arms"])


def test_P03_recruitment_binary_float_boundary():
    # 21 / (1 - 0.3) is 30.000000000000004 in binary floating point: exactly 30 must be recruited (V151-C-08)
    assert PL.recruitment_plan([21], 0.3, 10)["arms"][0]["recruited"] == 30


def test_P03_capacity_exceeded_refused():
    with pytest.raises(Refused) as e:
        PL.recruitment_plan([40, 40], 0.2, 10, max_clusters=[4, 6])
    assert e.value.rid == "p03.capacity_exceeded" and "arm 0" in e.value.detail


# ------------------------------------------------------------------------------------------------ P04

@pytest.mark.parametrize("i", range(len(DES["icc_width"])))
def test_P04_icc_precision_ci_width_bonett_and_exact(i):
    c, o = DES["icc_width"][i], EXP["icc_width"][i]
    b = PL.icc_bonett_n(c["rho"], c["k"], c["w"], icc_type=c["type"])
    assert b["n"] == o["bonett_n"] and "approximation" in b["method"]
    r = PL.icc_n_for_width(c["rho"], c["k"], c["w"], icc_type=c["type"])
    assert r["n"] == o["exact_n"]
    assert rel(r["expected_width"], o["width_at_exact_n"]) <= SF
    assert r["expected_width_previous"] > c["w"] >= r["expected_width"]


@pytest.mark.parametrize("i", range(len(DES["icc_width_at_n"])))
def test_P04_icc_expected_width_quadrature_vs_native(i):
    c, o = DES["icc_width_at_n"][i], EXP["icc_width_at_n"][i]
    assert rel(PL.icc_expected_width(c["rho"], c["n"], c["k"], icc_type=c["type"]), o["expected_width"]) <= SF


def test_P04_icc_expected_width_mc_check():
    """MC check of the exact model (one-way normal data, observed F interval), MCSE criterion 3."""
    import numpy as np
    from scipy.stats import f as fd

    rho, n, k = 0.7, 40, 3
    rng = np.random.Generator(np.random.PCG64(120201))
    R = 20000
    u = rng.normal(size=(R, n, 1)) * math.sqrt(rho)
    y = u + rng.normal(size=(R, n, k)) * math.sqrt(1 - rho)
    m = y.mean(axis=2)
    msb = k * ((m - m.mean(axis=1, keepdims=True)) ** 2).sum(axis=1) / (n - 1)
    msw = ((y - m[:, :, None]) ** 2).sum(axis=(1, 2)) / (n * (k - 1))
    F = msb / msw
    FL, FU = F / fd.ppf(0.975, n - 1, n * (k - 1)), F * fd.ppf(0.975, n * (k - 1), n - 1)
    w = (FU - 1) / (FU + k - 1) - (FL - 1) / (FL + k - 1)
    e = PL.icc_expected_width(rho, n, k)
    assert abs(w.mean() - e) <= 3 * w.std(ddof=1) / math.sqrt(R)


@pytest.mark.parametrize("i", range(len(DES["icc_power"])))
def test_P04_icc_power_null_icc_walter(i):
    c, o = DES["icc_power"][i], EXP["icc_power"][i]
    p = PL.icc_power(c["rho0"], c["rho1"], c["n"], c["k"], c["alpha"], icc_type=c["type"])
    assert rel(p["power"], o["power_at_n"]) <= SF
    r = PL.icc_n_for_power(c["rho0"], c["rho1"], c["k"], c["target"], c["alpha"], icc_type=c["type"])
    assert r["n"] == o["n_for_target"] and r["power_previous"] < c["target"] <= r["power"]


def test_P04_icc_type_incompatible_refused():
    with pytest.raises(Refused) as e:
        PL.icc_bonett_n(0.7, 3, 0.2, icc_type="ICC1", analysis_type="ICC_C1")
    assert e.value.rid == "p04.icc_type_incompatible"
    with pytest.raises(Refused) as e:
        PL.icc_power(0.4, 0.6, 30, 3, icc_type="ICC_A1")
    assert e.value.rid == "p04.icc_type_incompatible" and e.value.alternative


@pytest.mark.parametrize("i", range(len(DES["alpha"])))
def test_P04_alpha_precision_bonett_and_feldt(i):
    c, o = DES["alpha"][i], EXP["alpha"][i]
    assert PL.alpha_bonett_n(c["alpha"], c["k"], c["w"])["n"] == o["bonett_n"]
    assert rel(PL.alpha_feldt_expected_width(c["alpha"], c["n"], c["k"]), o["feldt_width_at_n"]) <= SF
    assert PL.alpha_n_for_width(c["alpha"], c["k"], c["w"])["n"] == o["exact_n"]


def test_P04_alpha_feldt_width_mc_check():
    import numpy as np
    from scipy.stats import f as fd

    a, n, k, R = 0.8, 60, 6, 20000
    rho = a / (k - a * (k - 1))                     # inter-item correlation giving alpha = a (parallel items)
    rng = np.random.Generator(np.random.PCG64(120202))
    y = rng.normal(size=(R, n, 1)) * math.sqrt(rho) + rng.normal(size=(R, n, k)) * math.sqrt(1 - rho)
    tot = y.sum(axis=2).var(axis=1, ddof=1)
    ah = k / (k - 1) * (1 - y.var(axis=1, ddof=1).sum(axis=1) / tot)
    w = (1 - ah) * (fd.ppf(0.975, n - 1, (n - 1) * (k - 1)) - fd.ppf(0.025, n - 1, (n - 1) * (k - 1)))
    e = PL.alpha_feldt_expected_width(a, n, k)
    assert abs(w.mean() - e) <= 3 * w.std(ddof=1) / math.sqrt(R)


@pytest.mark.parametrize("i", range(len(DES["loa"])))
def test_P04_ba_loa_precision_exact(i):
    c, o = DES["loa"][i], EXP["loa"][i]
    assert rel(PL.loa_expected_width(c["n"], c["sigma"])["expected_width"], o["expected_width"]) <= SF


@pytest.mark.parametrize("i", range(len(DES["loa_n"])))
def test_P04_ba_loa_n_for_width(i):
    c, o = DES["loa_n"][i], EXP["loa_n"][i]
    assert PL.loa_n_for_width(c["w"], c["sigma"])["n"] == o["n"]


@pytest.mark.parametrize("i", range(len(DES["kappa"])))
def test_P04_kappa_precision_sim_vs_exact_enumeration(i):
    c, o = DES["kappa"][i], EXP["kappa"][i]
    r = PL.kappa_precision(c["prevalence"], c["kappa"], c["n"], sims=20000, seed=120300 + i)
    assert abs(r["expected_width"] - o["expected_width_defined"]) <= 3 * r["mcse"]
    pu = o["p_undefined"]
    assert abs(r["undefined"] / r["sims"] - pu) <= 3 * math.sqrt(max(pu * (1 - pu), 1e-12) / r["sims"]) + 1e-9


def test_P04_kappa_impossible_design_refused_with_reason():
    with pytest.raises(S.SimInputError):
        PL.kappa_cells(0.1, -0.5)


# ------------------------------------------------------------------------------------------------ P05

def test_P05_universal_ratio_refused():
    with pytest.raises(Refused) as e:
        PL.factor_validate(PL.FactorDesign(loadings=((0.7,),) * 6, per_item_rule=10))
    assert e.value.rid == "p05.universal_ratio" and "loadings" in e.value.alternative


def _native(case):
    with (PF / f"native_factor_{case}.csv").open() as f:
        return list(csv.DictReader(f))


@pytest.mark.parametrize("case", ["strong2", "weak2", "ordinal1"])
def test_P05_efa_recovery_replay_vs_native(tmp_path, case):
    c = DES["factor"][case]
    d = PL.FactorDesign(loadings=tuple(map(tuple, c["loadings"])), phi=tuple(map(tuple, c["phi"])), n=c["n"],
                        thresholds=tuple(c.get("thresholds", ())), fm=c["fm"], rotate=c["rotate"], pa_sims=c["pa_sims"])
    s = S.MCSettings(mode="fixed", replicates=c["R"], batch=50, seed=c["seed"], workers=2)
    r = PL.factor_run(d, s)
    nat = _native(case)
    assert r["status"] == "complete" and r["attempts"] == len(nat)
    diffs = []
    for a, o in zip(r["rows"], nat):
        assert a["h1"] == o["h1"], a["rep"]                     # identical datasets (EXACT)
        if (a["status"], a["heywood"], a["recovered"], a["retained"]) != (o["status"], o["heywood"], o["recovered"],
                                                                          o["retained"]):
            diffs.append((a["rep"], a["status"], o["status"]))
        elif a["min_congruence"] != "NA":
            assert abs(float(a["min_congruence"]) - float(o["min_congruence"])) <= 1e-4
    assert len(diffs) <= 0.005 * len(nat), diffs
    k = sum(int(o["recovered"]) for o in nat)
    assert r["recovered"] == k
    assert r["heywood"] == sum(int(o["heywood"]) for o in nat)
    if case == "strong2":
        assert r["interval_unconditional"]["low"] >= 0.95 and r["retention_correct"] / r["retention_attempts"] > 0.9
    ev = Path(r"E:\sx_v160_work\power\evidence")
    if ev.is_dir():
        (ev / f"P05_{case}.json").write_text(json.dumps({k2: v for k2, v in r.items() if k2 != "rows"}, indent=1, default=str))
