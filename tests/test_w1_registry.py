"""W1.01 PROVISIONAL (SX-REV4-W0W1-01 track 2): capability registry + typed t-test records.

Evidence label: PROVISIONAL_W0_DEPENDENCY -- built on the unaccepted W0 baseline ae3db11; cannot satisfy a formal W1 gate.
The numerical oracle is SciPy (independent of the R path under test), never the application's own output.
"""
from __future__ import annotations

import copy
import json

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.builders import BY_KEY, SPECS
from statexplore.analysis.framework import run_analysis
from statexplore.core import registry as reg
from statexplore.core.importers import import_file
from statexplore.core.schema import AnalysisResult, Status
from statexplore.core.typed_result import TypedResultError, typed_record

REL = 1e-9


def load(tmp_path, df, name="d.csv"):
    p = tmp_path / name
    df.to_csv(p, index=False)
    return import_file(p)


def run(r_session, ds, key, opts=None, **vars_):
    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: [v] for k, v in vars_.items()}, opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


# ------------------------------------------------------------------------------------------------ registry (no R)

def test_registry_parity_with_production_specs():
    keys = [s.key for s in SPECS]
    assert sorted(reg.registry()) == sorted(keys)
    ids = [c.capability_id for c in reg.registry().values()]
    # one capability may have several estimand configurations, each its own production analysis: only C14 (bootstrap:
    # one-sample mean, paired mean difference, two-group mean difference) is declared so; every config_id is unique
    # W1.02: C09 likewise has two production analyses (repeated-measures and mixed-design ANOVA)
    shared = {i for i in ids if ids.count(i) > 1}
    assert shared <= {"C14", "C09", "C15"} and sorted(k for k, c in reg.registry().items() if c.capability_id == "C14") == \
        ["boot_mean", "boot_paired", "boot_two_group"]
    assert sorted(k for k, c in reg.registry().items() if c.capability_id == "C09") == ["anova_mixed", "anova_rm"]
    assert sorted(k for k, c in reg.registry().items() if c.capability_id == "C15") == ["cor_matrix", "cor_pair"]
    cfg = [c.config_id for c in reg.registry().values()]
    assert len(cfg) == len(set(cfg))
    assert {k: reg.capability(k).capability_id for k in ("t_one_sample", "t_independent", "t_welch", "t_paired")} == \
        {"t_one_sample": "C01", "t_independent": "C02", "t_welch": "C03", "t_paired": "C04"}


def test_nothing_is_verified_before_the_formal_gate():
    assert all(c.feature_status is not reg.FeatureStatus.VERIFIED_SUPPORTED for c in reg.registry().values())
    legacy = [c for c in reg.registry().values()
              if c.production_key not in reg.TYPED_EXISTING | reg.NEW_KEYS]
    assert legacy and all(c.feature_status is reg.FeatureStatus.RETAINED_LEGACY for c in legacy)
    new = [reg.registry()[k] for k in reg.NEW_KEYS]          # Alpha.3 additions: implemented, never verified yet
    assert all(c.feature_status is reg.FeatureStatus.IMPLEMENTED_UNVERIFIED for c in new)
    # W1.01 remainder (parity): operations now state the surfaces each existing analysis actually has (ordinary, code,
    # plot iff the builder draws plots, AMD iff a discovery family opens into it) -- see test_w1_01_contracts. An
    # available operation is not a verified one; no legacy key advertises an operation without an existing surface.
    from statexplore.analysis.builders import BY_KEY
    for c in legacy:
        assert dict(c.operations) == dict(reg._surfaces(BY_KEY[c.production_key]))
        assert not any(c.operations[k] for k in ("diagnostics", "prediction"))
        assert c.operations["screening"] is (c.production_key in reg.SCREENING_KEYS)   # Alpha.4 C-04
        from statexplore.analysis.approaches import GROUPS     # B-03: comparison iff a registered approach member
        assert c.operations["comparison"] is (c.production_key in {a.key for g in GROUPS for a in g.members})


def test_unknown_key_and_configuration_fail_closed():
    with pytest.raises(reg.RegistryError):
        reg.capability("t_trimmed")
    with pytest.raises(reg.RegistryError):
        reg.configured("t_welch", {"alternative": "two-sided"})       # not R's spelling: not guessed
    with pytest.raises(reg.RegistryError):
        reg.configured("t_welch", {"conf": 1.0})
    with pytest.raises(reg.RegistryError):
        reg.configured("alpha", {})                                     # retained legacy: no typed configuration
    with pytest.raises(reg.RegistryError):
        reg._ops(teleport=True)


def test_registry_is_immutable():
    cap = reg.capability("t_paired")
    with pytest.raises(Exception):
        cap.operations["amd"] = True
    with pytest.raises(Exception):
        reg.registry()["t_paired"] = cap


def test_welch_effect_interval_not_advertised_as_established():
    cap = reg.capability("t_welch")
    assert {e.ci_status for e in cap.effects} == {reg.FeatureStatus.PROPOSED}
    assert any("must not reuse the pooled" in x for x in cap.limitations)


# ------------------------------------------------------------------------------------------------ typed records (R)

@pytest.fixture
def data(tmp_path):
    rng = np.random.default_rng(20261130)
    n = 40
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, n), rng.normal(11.5, 3, n)], "g": ["a"] * n + ["b"] * n,
                       "pre": rng.normal(50, 5, 2 * n)})
    df["post"] = df["pre"] + rng.normal(1.2, 3, 2 * n)
    return df, load(tmp_path, df)


def test_typed_welch_and_student_against_scipy(r_session, data):
    df, ds = data
    a, b = df.y[df.g == "a"].to_numpy(), df.y[df.g == "b"].to_numpy()
    for key, equal in (("t_independent", True), ("t_welch", False)):
        res = run(r_session, ds, key, dependent="y", group="g")
        before = copy.deepcopy(res.to_dict())
        rec = typed_record(res)
        assert res.to_dict() == before                                  # derived view: the result is not changed
        ref = st.ttest_ind(a, b, equal_var=equal)
        h = rec["hypotheses"][0]
        assert rec["capability_id"] == ("C02" if equal else "C03") and rec["status"] == "ok"
        assert h["estimate"] == pytest.approx(a.mean() - b.mean(), rel=REL)          # first level minus second
        assert h["statistic"]["value"] == pytest.approx(ref.statistic, rel=REL)
        assert h["p_raw"] == pytest.approx(ref.pvalue, rel=REL)
        assert h["log10_p"]["value"] == pytest.approx(np.log10(ref.pvalue), rel=1e-9)
        ci = ref.confidence_interval(0.95)
        assert (h["ci"]["low"], h["ci"]["high"]) == (pytest.approx(ci.low, rel=1e-8), pytest.approx(ci.high, rel=1e-8))
        assert h["distribution"]["df"] == pytest.approx(ref.df, rel=REL)
        assert rec["estimand"]["null"] == 0.0 and rec["estimand"]["orientation"] == "first level minus second level"
        assert rec["sample"]["n_used"] == len(df)
        sd = np.sqrt((a.var(ddof=1) * (len(a) - 1) + b.var(ddof=1) * (len(b) - 1)) / (len(a) + len(b) - 2)) if equal \
            else np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        d = next(e for e in rec["effects"] if e["measure"] == "Cohen's d")
        assert d["estimate"] == pytest.approx((a.mean() - b.mean()) / sd, rel=1e-9)
        assert d["ci"]["status"] == ("implemented_unverified" if equal else "proposed")
        json.dumps(rec, allow_nan=False)                                # serialisable, no NaN


def test_typed_paired_and_one_sample_against_scipy(r_session, data):
    df, ds = data
    res = run(r_session, ds, "t_paired", first="post", second="pre")
    rec = typed_record(res)
    dlt = (df.post - df.pre).to_numpy()
    ref = st.ttest_rel(df.post, df.pre)
    h = rec["hypotheses"][0]
    assert rec["capability_id"] == "C04" and rec["sample"]["unit"] == "pairs" and rec["sample"]["n_used"] == len(df)
    assert h["estimate"] == pytest.approx(dlt.mean(), rel=REL) and h["p_raw"] == pytest.approx(ref.pvalue, rel=REL)
    dz = rec["effects"][0]
    assert dz["measure"] == "Cohen's d_z" and dz["estimate"] == pytest.approx(dlt.mean() / dlt.std(ddof=1), rel=1e-9)
    # exact noncentral-t interval (W0-Q01) against SciPy's noncentral t, by inversion
    from scipy.optimize import brentq
    n, t = len(dlt), ref.statistic
    lo = brentq(lambda nc: st.nct.cdf(t, n - 1, nc) - 0.975, t - 10, t + 10) / np.sqrt(n)
    hi = brentq(lambda nc: st.nct.cdf(t, n - 1, nc) - 0.025, t - 10, t + 10) / np.sqrt(n)
    assert (dz["ci"]["low"], dz["ci"]["high"]) == (pytest.approx(lo, abs=1e-6), pytest.approx(hi, abs=1e-6))

    res1 = run(r_session, ds, "t_one_sample", {"mu": 10.0, "alternative": "greater", "conf": 0.9}, dependent="y")
    rec1 = typed_record(res1)
    ref1 = st.ttest_1samp(df.y, 10.0, alternative="greater")
    h1 = rec1["hypotheses"][0]
    assert rec1["estimand"]["null"] == 10.0 and rec1["estimand"]["alternative"] == "greater"
    assert h1["p_raw"] == pytest.approx(ref1.pvalue, rel=REL)
    m, se = df.y.mean(), df.y.std(ddof=1) / np.sqrt(len(df))
    assert h1["ci"]["low"] == pytest.approx(m - st.t.ppf(0.9, len(df) - 1) * se, rel=1e-9)
    assert h1["ci"]["high"] is None and h1["ci"]["unbounded"] == "high"
    assert rec1["estimand"]["interval"].startswith("one-sided (greater)")


def test_test_identity_same_request_same_id_other_rows_other_id(r_session, tmp_path, data):
    df, ds = data
    r1 = typed_record(run(r_session, ds, "t_welch", dependent="y", group="g"))
    r2 = typed_record(run(r_session, ds, "t_welch", dependent="y", group="g"))
    assert r1["test_id"] == r2["test_id"] and r1["result_id"] != r2["result_id"]
    df2 = df.copy()
    df2.loc[0, "y"] += 1.0                                              # same n, different rows
    r3 = typed_record(run(r_session, load(tmp_path, df2, "d2.csv"), "t_welch", dependent="y", group="g"))
    assert r3["sample"]["n_used"] == r1["sample"]["n_used"] and r3["test_id"] != r1["test_id"]
    r4 = typed_record(run(r_session, ds, "t_welch", {"conf": 0.9}, dependent="y", group="g"))
    assert r4["test_id"] != r1["test_id"]
    r5 = typed_record(run(r_session, ds, "t_independent", dependent="y", group="g"))
    assert r5["test_id"] != r1["test_id"]                               # Student vs Welch: another configuration


def test_typed_record_fails_closed(r_session, data):
    df, ds = data
    res = run(r_session, ds, "t_welch", dependent="y", group="g")
    bad = AnalysisResult.from_dict(res.to_dict())
    bad.tables = [t for t in bad.tables if t.name != "Welch t-test"]
    with pytest.raises(TypedResultError, match="exactly one table"):
        typed_record(bad)
    bad = AnalysisResult.from_dict(res.to_dict())
    t = next(t for t in bad.tables if t.name == "Welch t-test")
    t.rows[0][t.columns.index("p")] = "0.03"                            # a string is never a number
    with pytest.raises(TypedResultError, match="not a number"):
        typed_record(bad)
    old = AnalysisResult.from_dict(res.to_dict())
    old.values.pop("analysis_provenance")                               # pre-provenance result (old project)
    with pytest.raises(TypedResultError, match="no verified data identity"):
        typed_record(old)
    other, _ = run_analysis(r_session, ds, BY_KEY["alpha"], {"items": ["y", "pre", "post"]}, {})  # untyped key
    with pytest.raises(TypedResultError, match="no typed adapter"):
        typed_record(other)


def test_failed_result_is_typed_without_numbers(r_session, data):
    df, ds = data
    res = run(r_session, ds, "t_welch", dependent="y", group="g")
    failed = AnalysisResult.from_dict(res.to_dict())
    failed.status = Status.FAILED
    rec = typed_record(failed)
    assert rec["status"] == "failed" and rec["hypotheses"] == [] and rec["test_id"] is None
