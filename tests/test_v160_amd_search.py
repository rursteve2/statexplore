"""v1.6.0 workstream V - V01 structured model discovery and V04 transfer.

Oracles (independent of the application): PF125 reference.R (native lme4 refits: logLik / df / AIC / BIC of the growth
and count rosters, committed before these runs in 702a3ae), closed-form AIC = -2 logLik + 2 k, and the roster rule
written out here. Tiers (CONTRACTS.md 0.1, fixture README): logLik OBJ (abs 1e-6), AIC / BIC CF, order / ids EXACT."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused
from statexplore.discovery import amd16 as A

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF125_amd_group_time"
REF = json.loads((FIX / "reference_r.json").read_text())
# addendum 1 (README): native count fits at the PIRLS tolerance the structured route declares (tolPwrss 1e-12)
REF_TIGHT = json.loads((FIX / "reference_addendum_r.json").read_text())["count_ranking_tight"]


def load(tmp_path, name, ids):
    p = tmp_path / name
    shutil.copyfile(FIX / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if c in ids else "continuous")
    return ds


def gauss(tmp_path):
    return load(tmp_path, "long_gauss.csv", {"subj", "trt"})


GROWTH = A.SearchSpec(roster="growth", outcome="y", subject="subj", time="time", units="visits", covariates=("trt", "w"),
                      forms=("linear", "quadratic"), random=("intercept", "linear"), method="ML", rule="AIC")
COUNT = A.SearchSpec(roster="guided", outcome="count", subject="subj", time="time", covariates=("trt",),
                     families=("poisson", "nb2"), random=("intercept", "slopes"), slopes=("time",), rule="AIC")


# ------------------------------------------------------------------------------------------------ roster (no R)

def test_V01_roster_order_is_the_declared_axis_order_and_deterministic(tmp_path):
    ds = gauss(tmp_path)
    s = A.SearchSpec(**{**GROWTH.__dict__, "residuals": (None, "ar1")})
    a, b = A.roster(ds, s), A.roster(ds, s)
    want = [(f, r, e) for f in ("linear", "quadratic") for r in ("intercept", "linear") for e in (None, "ar1")]
    assert [(c.axes["form"], c.axes["random"], c.axes["residual"]) for c in a] == want
    assert [c.idx for c in a] == list(range(1, 9))
    assert A.roster_digest(a) == A.roster_digest(b)
    assert [A.model_digest(c.model) for c in a] == [A.model_digest(c.model) for c in b]
    # the canonical identity ignores term / block order but not content
    m = a[3].model
    from dataclasses import replace
    assert A.model_digest(replace(m, fixed=tuple(reversed(m.fixed)))) == A.model_digest(m)
    assert A.model_digest(replace(m, method="REML")) != A.model_digest(m)


def test_V01_refuse_cross_engine_ranking_before_any_fit(tmp_path):
    ds = gauss(tmp_path)
    s = A.SearchSpec(**{**GROWTH.__dict__, "forms": ("linear",), "random": ("intercept", "none"),
                        "residuals": (None, "ar1")})
    c = A.roster(ds, s)
    with pytest.raises(Refused) as e:
        A.check_roster(c, s)
    assert e.value.rid == "v01.amd.incompatible_likelihood"
    assert "lme4" in e.value.detail and "mmrm" in e.value.detail and e.value.alternative
    with pytest.raises(Refused) as e:      # families that do not share one likelihood
        A.check_spec(ds, A.SearchSpec(roster="guided", outcome="y", subject="subj", covariates=("w",),
                                      families=("gaussian", "poisson")))
    assert e.value.rid == "v01.amd.incompatible_likelihood"


def test_V01_refuse_reml_for_fixed_effect_selection(tmp_path):
    ds = gauss(tmp_path)
    s = A.SearchSpec(**{**GROWTH.__dict__, "method": "REML"})            # forms differ -> fixed parts differ
    with pytest.raises(Refused) as e:
        A.check_roster(A.roster(ds, s), s)
    assert e.value.rid == "v01.amd.reml_fixed"
    ok = A.SearchSpec(**{**GROWTH.__dict__, "method": "REML", "forms": ("quadratic",)})   # random parts only
    A.check_roster(A.roster(ds, ok), ok)
    with pytest.raises(Refused) as e:
        A.check_spec(load(tmp_path, "long_count.csv", {"subj", "trt"}), A.SearchSpec(**{**COUNT.__dict__,
                                                                                         "method": "REML"}))
    assert e.value.rid == "v01.amd.reml_fixed"


def test_V01_refuse_automatic_alteration_and_keep_refused_candidates(tmp_path):
    for act in ("drop_term", "simplify", "remove_nonsignificant", "violate_hierarchy", "auto_refit"):
        with pytest.raises(Refused) as e:
            A.request_alteration(act)
        assert e.value.rid == "v01.amd.auto_alter"
    ds = gauss(tmp_path)
    s = A.SearchSpec(**{**GROWTH.__dict__, "forms": ("linear",), "random": ("intercept",),
                        "residuals": (None, "us")})
    c = A.roster(ds, s)            # random intercept + unstructured residuals: not identified -> listed refusal
    assert c[1].model is None and c[1].refusal["id"] == "l08.resid.unidentified_combo"
    assert c[0].model is not None and len(c) == 2
    rec = A.fit_candidate(None, ds, c[1])
    assert rec["status"] == "refused" and rec["refusal"]["id"] == "l08.resid.unidentified_combo"


def test_V01_ranking_refused_on_different_rows_and_ties_by_index():
    recs = [{"idx": 1, "status": "fitted", "AIC": 10.0, "rows_digest": "a"},
            {"idx": 2, "status": "fitted", "AIC": 9.0, "rows_digest": "b"}]
    r = A.rank(recs, "AIC")
    assert r["selected"] is None and r["refusal"]["id"] == "v01.amd.incompatible_likelihood"
    recs = [{"idx": 3, "status": "fitted", "AIC": 5.0, "rows_digest": "a"},
            {"idx": 1, "status": "warning", "AIC": 5.0, "rows_digest": "a"},
            {"idx": 2, "status": "failed", "rows_digest": "a"}]
    r = A.rank(recs, "AIC")
    assert r["selected"] == 1 and [o["idx"] for o in r["order"]] == [1, 3] and r["eligible"] == [3, 1]


def test_V04_causal_and_confirmatory_claims_refused():
    for k in ("causal", "confirmatory"):
        with pytest.raises(Refused) as e:
            A.claim(k)
        assert e.value.rid == "v04.causal_claim" and e.value.alternative


# ------------------------------------------------------------------------------------------------ fits (R)

@pytest.fixture(scope="module")
def growth_search(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    tmp = tmp_path_factory.mktemp("amd_growth")
    ds = load(tmp, "long_gauss.csv", {"subj", "trt"})
    res, _ = A.run_search(RSession(r_worker, tmp / "rs"), ds, GROWTH)
    return ds, res


NATIVE_GROWTH = {1: "lin_ri", 2: "lin_rs", 3: "quad_ri", 4: "quad_rs"}


@pytest.mark.r
def test_V01_growth_roster_matches_native_ranking(growth_search):
    ds, res = growth_search
    rec = res.values["search"]
    assert rec["counts"] == {"planned": 4, "fitted": 4, "warning": 0, "failed": 0, "refused": 0}
    for row in rec["roster"]:
        nat = REF["growth_ranking"][NATIVE_GROWTH[row["idx"]]]
        assert abs(row["logLik"] - nat["logLik"]) <= 1e-6, row["idx"]                    # OBJ
        assert row["k"] == nat["df"]
        assert abs(row["AIC"] - (-2 * row["logLik"] + 2 * row["k"])) <= 1e-10 * abs(row["AIC"])   # CF
        assert abs(row["AIC"] - nat["AIC"]) <= 2e-6 and abs(row["BIC"] - nat["BIC"]) <= 2e-6
        assert row["engine"] == "lmer" and row["n"] == 240
    native_order = sorted(NATIVE_GROWTH, key=lambda i: (REF["growth_ranking"][NATIVE_GROWTH[i]]["AIC"], i))
    assert [o["idx"] for o in rec["ranking"]["order"]] == native_order                    # EXACT
    assert rec["ranking"]["selected"] == native_order[0]
    assert len({r["rows_digest"] for r in rec["roster"]}) == 1


@pytest.mark.r
def test_V01_search_record_fields(growth_search):
    ds, res = growth_search
    rec = res.values["search"]
    for k in ("roster", "roster_digest", "objective", "selection_rule", "ranking", "counts", "data", "limitations",
              "seed", "order_rule"):
        assert k in rec
    assert rec["seed"] is None and "no random" in rec["rng"]
    assert rec["objective"]["method"] == "ML" and rec["objective"]["engine_group"].startswith("lme4")
    row = rec["roster"][3]
    assert row["random"] == ["re:subj:1+gl@2.5(time)"] or row["random"][0].startswith("re:subj:1+")
    assert any(f.startswith("fx:") for f in row["fixed"])
    assert any("post-selection" in x for x in rec["limitations"]) and any("causal" in x for x in rec["limitations"])
    assert {t.name for t in res.tables} >= {"Search roster", "Ranking", "Search record", "Limitations"}
    from statexplore.discovery.engine import data_signature
    assert rec["data"]["signature"] == data_signature(ds)


@pytest.mark.r
def test_V01_count_roster_poisson_nb2_matches_native(r_session, tmp_path):
    ds = load(tmp_path, "long_count.csv", {"subj", "trt"})
    res, _ = A.run_search(r_session, ds, COUNT)
    rec = res.values["search"]
    nat = {1: "poisson_ri", 2: "poisson_rs", 3: "nb2_ri", 4: "nb2_rs"}
    fitted = [r for r in rec["roster"] if r["status"] in ("fitted", "warning")]
    assert len(fitted) == 4
    for row in fitted:
        o = REF_TIGHT[nat[row["idx"]]]
        assert row["logLik"] >= REF["count_ranking"][nat[row["idx"]]]["logLik"] - 1e-6   # never below the default fit
        assert abs(row["logLik"] - o["logLik"]) <= 1e-6, (row["idx"], row["logLik"] - o["logLik"])      # OBJ
        assert row["k"] == o["df"]
        assert row["engine"] in ("glmer", "glmer.nb") and "Laplace" in row["approximation"]
    order = [o["idx"] for o in rec["ranking"]["order"]]
    nat_order = sorted(nat, key=lambda i: (REF_TIGHT[nat[i]]["AIC"], i))
    assert order == nat_order


# ------------------------------------------------------------------------------------------------ V04 transfer

@pytest.mark.r
def test_V04_transfer_record_exact_spec_and_provenance(growth_search):
    ds, res = growth_search
    before = json.dumps(res.values["search"], sort_keys=True)
    tr = A.transfer_record(res)
    assert tr["candidate"] == res.values["search"]["ranking"]["selected"] and tr["selected_by_search"]
    m = A.check_transfer(tr, ds)
    assert A.model_digest(m) == tr["model_digest"] == res.values["search"]["roster"][tr["candidate"] - 1]["model_digest"]
    assert tr["roster_digest"] == res.values["search"]["roster_digest"] and tr["seed"] is None
    assert tr["limitations"] and not tr["confirmed"]
    with pytest.raises(ValueError):
        A.load_into_builder(object(), tr, ds)                     # never without the user's confirmation
    assert json.dumps(res.values["search"], sort_keys=True) == before   # the search record is unchanged
    assert A.builder_target(m) == "Longitudinal Growth & Covariance"


@pytest.mark.r
def test_V04_stale_and_hidden_fallback_refused(growth_search):
    ds, res = growth_search
    tr = A.transfer_record(res)
    bad = dict(tr, model=dict(tr["model"], method="REML"))
    with pytest.raises(Refused) as e:
        A.check_transfer(bad, ds)
    assert e.value.rid == "v04.stale_fit"
    with pytest.raises(Refused) as e:
        A.check_transfer(dict(tr, data_signature="0" * 64), ds)
    assert e.value.rid == "v04.stale_fit"
    res2 = type(res).from_dict(res.to_dict())
    res2.values["search"]["roster"][0]["status"] = "failed"
    with pytest.raises(Refused) as e:
        A.transfer_record(res2, 1)
    assert e.value.rid == "v04.hidden_fallback"


@pytest.mark.r
def test_V04_stale_after_data_view_change(tmp_path, growth_search):
    from statexplore.core.derive import FilterSpec
    ds, res = growth_search
    tr = A.transfer_record(res)
    ds2 = load(tmp_path, "long_gauss.csv", {"subj", "trt"})
    A.check_transfer(tr, ds2)                                    # same content -> same view identity
    ds2.add_filter(FilterSpec("time", "<", 5))                  # a filter -> a different analysed view
    with pytest.raises(Refused) as e:
        A.check_transfer(tr, ds2)
    assert e.value.rid == "v04.stale_fit"


@pytest.mark.r
def test_V01_covariance_roster_mmrm_matches_native(r_session, tmp_path):
    """V01.amd.covariance: residual covariance structures ranked within the mmrm engine (ML, no random effects) vs an
    independent native mmrm call (fresh Rscript, not the application's script)."""
    import subprocess

    ds = gauss(tmp_path)
    s = A.SearchSpec(roster="growth", outcome="y", subject="subj", time="time", units="visits", covariates=("trt", "w"),
                     forms=("linear",), random=("none",), residuals=("cs", "ar1", "toep"), method="ML")
    res, _ = A.run_search(r_session, ds, s)
    rec = res.values["search"]
    assert [r["engine"] for r in rec["roster"]] == ["mmrm"] * 3 and rec["counts"]["fitted"] + rec["counts"]["warning"] == 3
    script = tmp_path / "mmrm.R"
    script.write_text(
        ".libPaths('E:/sx_v16_amd/r/library'); suppressPackageStartupMessages(library(mmrm))\n"
        f"g <- read.csv('{(FIX / 'long_gauss.csv').as_posix()}'); g$trt <- factor(g$trt); g$subj <- factor(g$subj)\n"
        "g$occ <- factor(paste0('o', g$time + 1), levels = paste0('o', 1:6))\n"
        "f <- list(cs = y ~ time + trt + w + cs(occ | subj), ar1 = y ~ time + trt + w + ar1(occ | subj),\n"
        "          toep = y ~ time + trt + w + toep(occ | subj))\n"
        "for (k in names(f)) { m <- mmrm(f[[k]], data = g, reml = FALSE)\n"
        "  cat(k, sprintf('%.17g', as.numeric(logLik(m))), attr(logLik(m), 'df'), '\\n') }\n")
    out = subprocess.run([r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe", "--vanilla", str(script)],
                         capture_output=True, text=True, timeout=600)
    nat = {ln.split()[0]: (float(ln.split()[1]), int(ln.split()[2])) for ln in out.stdout.strip().splitlines()}
    assert set(nat) == {"cs", "ar1", "toep"}, out.stderr[-500:]
    for row in rec["roster"]:
        ll, df = nat[row["axes"]["residual"]]
        assert abs(row["logLik"] - ll) <= 1e-6, (row["axes"], row["logLik"] - ll)     # OBJ
        assert row["k"] == df
    order = sorted(nat, key=lambda k: (-2 * nat[k][0] + 2 * nat[k][1], ["cs", "ar1", "toep"].index(k)))
    assert [rec["roster"][o["idx"] - 1]["axes"]["residual"] for o in rec["ranking"]["order"]] == order
